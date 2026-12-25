"""First-run setup: install what is missing and update yt-dlp once a day.
Run with --dry-run to only show what would be installed."""
import importlib.util
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
STAMP = ROOT / "data" / ".last_update"
MODULES = ("fastapi", "uvicorn", "pydantic", "yt_dlp")
TOOLS = {"ffmpeg": "Gyan.FFmpeg", "deno": "DenoLand.Deno"}
PIP = [sys.executable, "-m", "pip", "install"]


def missing_modules():
    return [m for m in MODULES if importlib.util.find_spec(m) is None]


def missing_tools():
    return [t for t in TOOLS if shutil.which(t) is None]


def ask(question, dry):
    if dry:
        return True
    try:
        return input(f"{question} [Y/N]: ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


def run(cmd, dry):
    if dry:
        print("[dry-run] would run:", " ".join(cmd))
        return 0
    try:
        return subprocess.run(cmd).returncode
    except OSError as e:
        print(e)
        return 1


def update_ytdlp(dry):
    """Once a day. A failure (for example no internet) never stops the app."""
    try:
        if time.time() - STAMP.stat().st_mtime < 86400:
            return
    except OSError:
        pass
    print("Checking for a yt-dlp update...")
    code = run(PIP + ["-q", "-U", "--timeout", "10", "--retries", "1", "yt-dlp[default]"], dry)
    if code == 0 and not dry:
        try:
            STAMP.parent.mkdir(exist_ok=True)
            STAMP.touch()
        except OSError:
            pass


def main(argv):
    dry = "--dry-run" in argv
    modules = missing_modules()
    if modules:
        print("Missing Python libraries:", ", ".join(modules))
        if not ask("Install them now?", dry) or run(PIP + ["-r", str(ROOT / "requirements.txt")], dry):
            print("Cannot start without these libraries.")
            return 1

    tools = missing_tools()
    if tools:
        print("Missing tools:", ", ".join(tools))
        if shutil.which("winget") is None:
            print("winget was not found. Install the tools yourself, see README.md.")
        else:
            for tool in tools:
                if ask(f"Install {tool} with winget?", dry):
                    run(["winget", "install", "--id", TOOLS[tool], "-e"], dry)
        if not dry:
            left = missing_tools()
            if "ffmpeg" in left:
                print("FFmpeg is still not found. If you just installed it, close this window "
                      "and run start.bat again.")
                return 1
            if "deno" in left:
                print("Deno is not found, so YouTube links may fail.")

    if not modules:
        update_ytdlp(dry)
    print("Setup check finished.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
