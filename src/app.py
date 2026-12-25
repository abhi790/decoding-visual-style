import base64
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qs, urlparse

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

app = FastAPI()
BASE = Path(__file__).parent  # code and index.html
DATA = BASE.parent / "data"  # settings, last run and cache
YTDLP = [sys.executable, "-m", "yt_dlp", "--no-playlist", "--no-warnings"]
# "res" is the smaller side, so vertical Reels and Shorts also get enough pixels.
FORMAT = ["-S", "res:480,vcodec:h264", "-f", "bv*/b"]
MAX_FRAMES, BOX, TIMEOUT = 200, 640, 600
HOSTS = ("youtube.com", "youtu.be", "instagram.com")
DEFAULT_FOLDER = Path.home() / "Downloads" / "Storyboards"
PROGRESS = Path(tempfile.gettempdir()) / "storyboarder_progress.txt"  # ffmpeg writes here
job = {"length": 0, "total": 0}
info_cache = {}  # (url, cookies) -> (time read, yt-dlp info)


@app.middleware("http")
async def local_only(request: Request, call_next):
    """Refuse other host names (DNS rebinding) and requests sent by other websites."""
    host = request.headers.get("host", "")
    origin = request.headers.get("origin")
    if host.split(":")[0] not in ("127.0.0.1", "localhost") or (origin and origin != f"http://{host}"):
        return PlainTextResponse("Forbidden", status_code=403)
    return await call_next(request)


@app.get("/progress")
def progress():
    """Percent of the video processed and frames captured so far."""
    try:
        text = PROGRESS.read_text(errors="ignore")
    except OSError:
        text = ""
    times = re.findall(r"out_time_us=(\d+)", text)
    frames = re.findall(r"^frame=\s*(\d+)", text, re.M)
    percent = None
    if times and job["length"]:
        done = job.get("before", 0) + int(times[-1]) / 1_000_000
        percent = min(100, round(done * 100 / job["length"]))
    frame = job.get("before_frames", 0) + (int(frames[-1]) if frames else 0)
    total = job["total"]
    return {"percent": percent, "frame": min(frame, total) if total else frame,
            "total": total, "cached": job.get("cached", 0)}


class Link(BaseModel):
    url: str
    cookies: bool = False


class Req(Link):
    mode: Literal["interval", "scene"] = "interval"
    step: float = Field(1.0, ge=0.1, le=3600)
    start: float = Field(0.0, ge=0)
    end: float | None = Field(None, gt=0)


class Save(BaseModel):
    folder: str = ""
    sub: str
    pages: list[str] = Field(min_length=1, max_length=MAX_FRAMES)


@app.get("/")
def index():
    return FileResponse(BASE / "index.html")


def load_config() -> dict:
    try:
        data = json.loads((DATA / "config.json").read_text(encoding="utf-8"))
        folder = data.get("folder", "")
        recent = data.get("recent") or ([folder] if folder else [])
    except (OSError, ValueError, AttributeError):
        folder, recent = "", []
    return {"folder": folder, "recent": recent}


def remember(folder: str):
    recent = load_config()["recent"]
    if folder:
        recent = [folder] + [f for f in recent if f != folder]
    DATA.mkdir(exist_ok=True)
    (DATA / "config.json").write_text(
        json.dumps({"folder": folder, "recent": recent[:8]}), encoding="utf-8")


class Folder(BaseModel):
    folder: str = ""


@app.post("/folder")
def set_folder(req: Folder):
    """Remember the folder as soon as it is typed or picked."""
    folder = req.folder.strip().strip('"')
    if folder and not Path(folder).expanduser().is_absolute():
        raise HTTPException(400, "Give a full folder path.")
    try:
        remember(folder)
    except OSError as e:
        raise HTTPException(500, str(e))
    return config()


@app.get("/config")
def config():
    return {**load_config(), "default": str(DEFAULT_FOLDER)}


@app.post("/save")
def save(req: Save):
    """Save the pages as <folder>/<site>/<video id>/photoNNofMM.jpg."""
    if not re.fullmatch(r"(instagram|youtube)/[A-Za-z0-9_-]+", req.sub):
        raise HTTPException(400, "Bad video folder name.")
    folder = req.folder.strip().strip('"')
    root = Path(folder).expanduser() if folder else DEFAULT_FOLDER
    if not root.is_absolute():
        raise HTTPException(400, "Give a full folder path.")
    try:
        remember(folder)
        target = root / req.sub
        target.mkdir(parents=True, exist_ok=True)
        total = len(req.pages)
        for i, data in enumerate(req.pages, 1):
            (target / f"photo{i:02d}of{total:02d}.jpg").write_bytes(base64.b64decode(data))
    except (OSError, ValueError) as e:
        raise HTTPException(500, str(e))
    job["saved"] = str(target)
    return {"path": str(target)}


@app.post("/open-folder")
def open_folder():
    """Open the last saved storyboard folder in Explorer. Takes no path from the page."""
    path = job.get("saved")
    if not path or not Path(path).is_dir():
        raise HTTPException(404, "No saved folder yet. Make a storyboard first.")
    if not hasattr(os, "startfile"):
        raise HTTPException(501, "Open folder works on Windows only.")
    os.startfile(path)
    return {"ok": True}


def explain(err: str) -> str:
    low = err.lower()
    if "cookie" in low and any(w in low for w in ("could not copy", "decrypt", "dpapi", "database")):
        msg = "Chrome cookies could not be read. Close Chrome fully and retry; Windows encryption may still block it."
    elif any(w in low for w in ("private", "log in", "login", "sign in", "rate-limit", "empty media response")):
        msg = "This video may be private or need a login. The Chrome extension may work for it."
    elif "403" in low or "forbidden" in low:
        msg = "The site blocked the request (403). Try updating yt-dlp."
    elif "unavailable" in low or "404" in low:
        msg = "This video is unavailable or was removed."
    else:
        msg = "Could not process this video."
    lines = [l for l in err.splitlines() if l.strip()]
    errors = [l for l in lines if "ERROR" in l] or lines
    return f"{msg}\n{errors[-1][:300]}" if errors else msg


def check_url(url: str) -> str:
    url = url.strip()
    u = urlparse(url)
    host = (u.hostname or "").lower()
    if u.scheme not in ("http", "https") or not any(host == h or host.endswith("." + h) for h in HOSTS):
        raise HTTPException(400, "Paste a full YouTube or Instagram link starting with https://")
    return url


def cookie_args(req: Link) -> list[str]:
    return ["--cookies-from-browser", "chrome"] if req.cookies else []


def get_info(req: Link) -> dict:
    url = check_url(req.url)
    key = (url, req.cookies)
    saved = info_cache.get(key)
    if saved and time.time() - saved[0] < 600:  # reuse what /info just read
        return saved[1]
    try:
        meta = subprocess.run(YTDLP + cookie_args(req) + ["-J", *FORMAT, "--", url],
                              capture_output=True, encoding="utf-8", errors="replace", timeout=120)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Timed out reading the link.")
    if meta.returncode:
        raise HTTPException(422, explain(meta.stderr))
    info = json.loads(meta.stdout)
    if info.get("entries"):
        info = info["entries"][0]
    if info.get("is_live"):
        raise HTTPException(400, "Live streams are not supported.")
    info_cache[key] = (time.time(), info)
    return info


def subfolder(url: str) -> str:
    """Same naming as the extension: site/video id."""
    u = urlparse(url)
    site = "instagram" if "instagram" in (u.hostname or "") else "youtube"
    parts = [p for p in u.path.split("/") if p]
    vid = parse_qs(u.query).get("v", [None])[0] or (parts[-1] if parts else "video")
    return f"{site}/{re.sub(r'[^A-Za-z0-9_-]', '_', vid)}"


def ffmpeg_frames(source, req: Req, step, length, headers=None, stdin=None):
    """Return [(seconds from the start of the video, jpg bytes)]."""
    if req.mode == "interval":
        # round=up picks the frame on screen at 0, step, 2*step ...
        pick = f"fps={1 / step:.8f}:start_time=0:round=up"
    else:
        pick = "select='eq(n,0)+gt(scene,0.3)',showinfo"
    vf = (f"{pick},scale='min({BOX},iw)':'min({BOX},ih)':force_original_aspect_ratio=decrease:"
          "force_divisible_by=2:out_range=pc,format=yuvj420p")
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-progress", str(PROGRESS),
           "-loglevel", "error" if req.mode == "interval" else "info"]
    if stdin is None:
        cmd += ["-rw_timeout", "30000000", "-reconnect", "1",
                "-reconnect_streamed", "1", "-reconnect_delay_max", "5"]
        if headers:
            cmd += ["-headers", "".join(f"{k}: {v}\r\n" for k, v in headers.items())]
    if req.start:
        cmd += ["-ss", str(req.start)]
    if length:
        cmd += ["-t", str(length)]
    cmd += ["-i", source, "-an", "-vf", vf, "-fps_mode", "vfr",
            "-c:v", "mjpeg", "-q:v", "3", "-f", "image2pipe", "pipe:1"]
    p = subprocess.Popen(cmd, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    procs.append(p)
    try:
        out, errors = p.communicate(timeout=TIMEOUT)
    finally:
        procs.remove(p)
        if p.poll() is None:
            p.kill()
    err = errors.decode(errors="replace")
    if p.returncode or not out:
        raise RuntimeError(err[-2000:] or "ffmpeg produced no frames")
    mark = b"\xff\xd8\xff"
    jpgs = [mark + part for part in out.split(mark)[1:]]
    if req.mode == "interval":
        if length:
            jpgs = jpgs[:max(1, math.ceil(length / step - 0.001))]
        times = [i * step for i in range(len(jpgs))]
    else:
        times = [float(t) for t in re.findall(r"pts_time:\s*(-?[\d.]+)", err)]
    frames = [(req.start + max(0, t), j) for t, j in zip(times, jpgs)]
    if len(frames) > MAX_FRAMES:  # sample evenly across the whole range
        frames = [frames[i * len(frames) // MAX_FRAMES] for i in range(MAX_FRAMES)]
    return frames


def piped_frames(req: Req, step, length):
    with tempfile.TemporaryFile() as log:  # error text only, never video
        dl = subprocess.Popen(
            YTDLP + cookie_args(req) + ["--quiet", *FORMAT, "-o", "-", "--", req.url.strip()],
            stdout=subprocess.PIPE, stderr=log)
        procs.append(dl)
        try:
            frames = ffmpeg_frames("pipe:0", req, step, length, stdin=dl.stdout)
            dl.stdout.close()
            # With an end time ffmpeg stops early on purpose, so the downloader may fail.
            if req.end is None and dl.wait(timeout=30):
                raise RuntimeError("download stopped early")
            return frames
        except RuntimeError as e:
            dl.kill()
            dl.wait()
            log.seek(0)
            raise RuntimeError(f"{e}\n{log.read().decode(errors='replace')}")
        finally:
            procs.remove(dl)
            if dl.poll() is None:
                dl.kill()


CACHE = DATA / "cache"  # frame images only, never video
KEEP_DAYS, KEEP_LINKS = 7, 10


def digest(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()[:12]


def prune():
    """Drop links unused for 7 days, and all but the 10 most recent."""
    links = []
    for f in sorted(CACHE.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True):
        link = f.name.split("_")[0]
        if link not in links:
            links.append(link)
        if time.time() - f.stat().st_mtime > KEEP_DAYS * 86400 or links.index(link) >= KEEP_LINKS:
            f.unlink(missing_ok=True)


procs = []  # running ffmpeg / yt-dlp processes, so Cancel can stop them


@app.post("/cancel")
def cancel():
    job["cancel"] = True
    for p in list(procs):
        p.kill()
    return {"ok": True}


def check_cancel():
    if job.get("cancel"):
        raise HTTPException(409, "Cancelled.")


def capture(req, meta, step, length):
    check_cancel()
    try:
        if not meta.get("url"):
            raise RuntimeError("no direct stream URL")
        return "direct", ffmpeg_frames(meta["url"], req, step, length, headers=meta.get("http_headers"))
    except RuntimeError:
        check_cancel()  # a killed ffmpeg must not start the fallback
    try:
        return "pipe", piped_frames(req, step, length)
    except RuntimeError:
        check_cancel()
        raise


@app.post("/info")
def info(req: Link):
    return {"duration": get_info(req).get("duration") or 0}


@app.post("/storyboard")
def storyboard(req: Req):
    job.update(length=0, total=0, before=0, before_frames=0, cached=0, cancel=False)
    try:
        PROGRESS.unlink(missing_ok=True)  # drop the previous run's progress
    except OSError:
        pass
    meta = get_info(req)
    duration = meta.get("duration") or 0
    start, end = req.start, req.end
    if duration:
        start = min(start, max(0, duration - 0.1))
        end = min(end or duration, duration)
    if end is not None and end <= start:
        raise HTTPException(400, "End must be after start.")
    length = end - start if end is not None else 0
    step = max(req.step, length / MAX_FRAMES)
    partial = start > 0 or bool(duration and end < duration - 0.05)
    req.start = start
    req.end = end if partial else None

    # Interval frames sit on a fixed time grid (0, step, 2*step ...), so runs can share them.
    grid = req.mode == "interval" and duration and length / req.step <= MAX_FRAMES
    if grid:
        step = req.step
    url = req.url.strip()
    settings = f"{req.mode}|{step}|{req.cookies}" + ("" if grid else f"|{start}|{end}")
    file = CACHE / f"{digest(url)}_{digest(settings)}.json"
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        prune()
        store = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        store = {}

    method, new = "cache", 0
    try:
        if grid:
            first = math.floor(start / step + 1e-6)
            stop = max(first + 1, math.ceil(end / step - 0.001))
            stop = min(stop, first + MAX_FRAMES)
            runs, missing = [], [k for k in range(first, stop) if str(k) not in store]
            for k in missing:
                if runs and runs[-1][-1] == k - 1:
                    runs[-1].append(k)
                else:
                    runs.append([k])
            new = len(missing)
            job.update(length=new * step, total=new, cached=stop - first - new)
            for run in runs:
                try:
                    PROGRESS.unlink(missing_ok=True)
                except OSError:
                    pass
                a, b = run[0] * step, min((run[-1] + 1) * step, duration)
                part = req.model_copy(update={"start": a, "end": b if b < duration - 0.05 else None})
                method, got = capture(part, meta, step, b - a)
                got = {round(t / step): j for t, j in got}
                for k in run:  # None marks "tried, no frame here"
                    store[str(k)] = [k * step, base64.b64encode(got[k]).decode()] if k in got else None
                job["before"] += len(run) * step
                job["before_frames"] += len(run)
            picked = [store[str(k)] for k in range(first, stop) if store[str(k)]]
        else:
            if not store:
                job["length"] = length
                method, got = capture(req, meta, step, length)
                store = {str(i): [t, base64.b64encode(j).decode()] for i, (t, j) in enumerate(got)}
                new = len(store)
            picked = [store[str(i)] for i in range(len(store))]
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Timed out. Try a shorter video.")
    except RuntimeError as e:
        raise HTTPException(422, explain(str(e)))
    if not picked:
        raise HTTPException(422, "No frames in this range.")
    try:
        file.write_text(json.dumps(store), encoding="utf-8")  # also marks it as recently used
    except OSError:
        pass

    sub = subfolder(req.url.strip())
    if partial:
        sub += f"_{round(start)}-{round(end if end is not None else picked[-1][0])}s"
    result = {"sub": sub, "method": method, "new": new, "cached": max(0, len(picked) - new),
              "frames": [{"t": t, "data": data} for t, data in picked]}
    try:  # lets a page refresh restore this run without contacting the site
        (DATA / "last.json").write_text(json.dumps(
            {"request": req.model_dump(), "duration": duration, "result": result}), encoding="utf-8")
    except OSError:
        pass
    return result


@app.get("/last")
def last_run():
    try:
        data = json.loads((DATA / "last.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {**data, "saved": bool(job.get("saved"))}


@app.post("/clear-cache")
def clear_cache():
    info_cache.clear()
    for f in [*CACHE.glob("*.json"), DATA / "last.json"]:
        try:
            f.unlink(missing_ok=True)
        except OSError as e:
            raise HTTPException(500, str(e))
    return {"ok": True}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
