// Runs inside the page; keeps going after the popup closes.
async function capture(interval, start, end, root) {
  const MAX = 200, BOX = 640, GAP = 4, LABEL = 24;
  // Claude high-resolution image limits: long edge and 28px-patch tokens.
  const EDGE = 2576, TOKENS = 4784;
  if (window.__sbBusy) return;

  const box = document.createElement("div");
  box.style.cssText = "position:fixed;top:12px;right:12px;z-index:2147483647;background:#111;color:#fff;padding:10px 14px;border-radius:8px;font:14px system-ui;max-width:320px";
  document.body.appendChild(box);
  const done = (text) => { box.textContent = text; setTimeout(() => box.remove(), 6000); };

  const area = (v) => {
    const r = v.getBoundingClientRect();
    return Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0)) *
           Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0));
  };
  const video = [...document.querySelectorAll("video")]
    .filter((v) => v.videoWidth && area(v) > 0)
    .sort((a, b) => area(b) - area(a))[0];
  if (!video) return done("No video found. Play the video, then try again.");
  const adShowing = () => !!video.closest(".ad-showing");
  if (adShowing()) return done("An ad is playing. Run again after it ends.");
  const duration = video.duration;
  if (!isFinite(duration) || duration <= 0) return done("This video has no fixed length.");

  window.__sbBusy = true;
  window.__sbCancel = false;
  const wasPaused = video.paused, startAt = video.currentTime;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const seek = async (t) => {
    video.pause();
    if (Math.abs(video.currentTime - t) > 0.001) video.currentTime = t;
    // Slow networks: wait up to 30 sec for the frame to load.
    const deadline = Date.now() + 30000;
    while (video.seeking || video.readyState < 2) {
      if (Date.now() > deadline) throw new Error("Seek timed out. Keep this tab open and retry.");
      await sleep(50);
    }
    await sleep(120);
  };

  try {
    const from = Math.max(0, Math.min(start, duration - 0.1));
    const length = Math.min(end, duration) - from;
    const step = Math.max(interval, length / MAX);
    const count = Math.min(MAX, Math.max(1, Math.ceil(length / step - 0.001)));
    const scale = Math.min(1, BOX / Math.max(video.videoWidth, video.videoHeight));
    const w = Math.round(video.videoWidth * scale), h = Math.round(video.videoHeight * scale);
    // Grid that fits the most frames on one page without being downscaled.
    let cols = 1, rows = 1;
    for (let c = 1; c <= 12; c++) {
      for (let r = 1; r <= 12; r++) {
        const W = c * (w + GAP) + GAP, H = r * (h + LABEL + GAP) + GAP;
        const fits = W <= EDGE && H <= EDGE && Math.ceil(W / 28) * Math.ceil(H / 28) <= TOKENS;
        if (fits && c * r > cols * rows) { cols = c; rows = r; }
      }
    }
    const perPage = cols * rows, pages = Math.ceil(count / perPage);

    const h0 = location.hostname;
    const site = h0.includes("instagram") ? "instagram" : h0.includes("youtu") ? "youtube" : "other";
    const parts = location.pathname.split("/").filter(Boolean);
    const id = new URLSearchParams(location.search).get("v") || parts.pop() || "video";
    // A part of the video gets its own folder, so it never mixes with the full run's pages.
    const part = from > 0 || end < duration - 0.05 ? `_${Math.round(from)}-${Math.round(from + length)}s` : "";
    const folder = `${root}/${site}/${id.replace(/[^A-Za-z0-9_-]/g, "_")}${part}`;
    const two = (n) => String(n).padStart(2, "0");

    // Pages already saved by an unfinished run with the same settings are skipped.
    const key = `resume:${folder}:${step}:${from}:${count}:${w}x${h}`;
    const saved = (await chrome.storage.local.get(key))[key] || 0;
    // Shown by the popup until the run finishes.
    const task = { key, root, title: document.title, url: location.href, interval, start: from, end: from + length, count, pages, saved };
    await chrome.storage.local.set({ unfinished: task });
    const began = Date.now();

    for (let page = saved; page < pages; page++) {
      const first = page * perPage, n = Math.min(perPage, count - first);
      const canvas = document.createElement("canvas");
      canvas.width = Math.min(cols, n) * (w + GAP) + GAP;
      canvas.height = Math.ceil(n / cols) * (h + LABEL + GAP) + GAP;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#000";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.font = "bold 18px system-ui";
      ctx.textBaseline = "middle";

      for (let i = 0; i < n; i++) {
        if (window.__sbCancel) throw new Error("Cancelled.");
        const t = from + (first + i) * step;
        const made = first + i - saved * perPage; // frames captured in this run
        const left = made ? Math.round((Date.now() - began) / 1000 / made * (count - first - i)) : null;
        box.textContent = `Storyboard: ${first + i + 1} / ${count}` + (left === null ? "" : `, about ${left}s left`);
        await seek(t);
        if (!video.isConnected) throw new Error("The video changed. Do not scroll while capturing.");
        if (adShowing()) throw new Error("An ad started. Run again after it ends.");
        const x = GAP + (i % cols) * (w + GAP), y = GAP + Math.floor(i / cols) * (h + LABEL + GAP);
        ctx.fillStyle = "#fff";
        const s = Math.round(t * 10) / 10; // round first, so 59.97 shows 1:00.0, not 0:60.0
        ctx.fillText(`${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, "0")}`, x + 4, y + LABEL / 2);
        ctx.drawImage(video, x, y + LABEL, w, h);
      }

      const name = `${folder}/photo${two(page + 1)}of${two(pages)}.jpg`;
      const res = await chrome.runtime.sendMessage({ url: canvas.toDataURL("image/jpeg", 0.92), name });
      if (res?.error) throw new Error(res.error);
      await chrome.storage.local.set({ [key]: page + 1, unfinished: { ...task, saved: page + 1 } });
    }
    await chrome.storage.local.remove([key, "unfinished"]);
    done(`Saved ${pages} image(s) in Downloads/${folder}`);
  } catch (e) {
    done(e.name === "SecurityError" ? "This site blocks frame capture for this video." : `${e.message} Run again to resume.`);
  } finally {
    video.currentTime = startAt;
    if (!wasPaused) video.play().catch(() => {});
    window.__sbBusy = false;
  }
}

// Runs in YouTube's own context: ask the player for 720p and wait until it arrives.
// Uses the player's unofficial methods; on other sites it does nothing.
async function sharpen() {
  const player = document.querySelector(location.pathname.startsWith("/shorts") ? "#shorts-player" : "#movie_player");
  const levels = player?.getAvailableQualityLevels?.() || [];
  const pick = ["hd720", "large", "medium"].find((q) => levels.includes(q));
  if (!pick) return;
  player.setPlaybackQualityRange(pick, pick);
  const want = { hd720: 720, large: 480, medium: 360 }[pick];
  const video = player.querySelector("video");
  for (let i = 0; i < 40 && video && Math.min(video.videoWidth, video.videoHeight) < want; i++) {
    await new Promise((r) => setTimeout(r, 200));
  }
}

// Runs inside the page: length and size of the same video that capture() will pick.
function videoInfo() {
  const area = (v) => {
    const r = v.getBoundingClientRect();
    return Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0)) *
           Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0));
  };
  const video = [...document.querySelectorAll("video")]
    .filter((v) => v.videoWidth && area(v) > 0)
    .sort((a, b) => area(b) - area(a))[0];
  if (!video || video.closest(".ad-showing") || !isFinite(video.duration)) return null;
  return { duration: video.duration, width: video.videoWidth, height: video.videoHeight };
}

const $ = (id) => document.getElementById(id);
const clock = (t) => {
  const s = Math.round(t * 10) / 10;
  return `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, "0")}`;
};
const showRange = () => {
  $("startText").textContent = clock(Number($("start").value));
  $("endText").textContent = clock(Number($("end").value));
  showCount();
};

// Same maths as capture(), shown before anything is captured.
let info = null;
function showCount() {
  if (!info) return;
  const interval = Math.max(0.1, Number($("step").value) || 1);
  const from = Math.max(0, Math.min(Number($("start").value), info.duration - 0.1));
  const length = Math.min(Number($("end").value), info.duration) - from;
  const step = Math.max(interval, length / 200);
  const count = Math.min(200, Math.max(1, Math.ceil(length / step - 0.001)));
  const scale = 640 / Math.max(info.width, info.height);
  const w = Math.round(info.width * scale), h = Math.round(info.height * scale);
  let perPage = 1;
  for (let c = 1; c <= 12; c++) {
    for (let r = 1; r <= 12; r++) {
      const W = c * (w + 4) + 4, H = r * (h + 28) + 4;
      if (W <= 2576 && H <= 2576 && Math.ceil(W / 28) * Math.ceil(H / 28) <= 4784) perPage = Math.max(perPage, c * r);
    }
  }
  const pages = Math.ceil(count / perPage);
  const limit = step > interval ? ` (limit 200, every ${step.toFixed(1)} sec)` : "";
  $("count").textContent = `${count} frames, ${pages} image(s)${limit}`;
}
$("step").oninput = showCount;
// Keep at least 0.5 sec between the two sliders.
$("start").oninput = () => {
  $("start").value = Math.max(0, Math.min(Number($("start").value), Number($("end").value) - 0.5));
  showRange();
};
$("end").oninput = () => {
  $("end").value = Math.max(Number($("end").value), Number($("start").value) + 0.5);
  showRange();
};

// Shows the last unfinished run; on the same video, puts its settings back.
async function showUnfinished(tab) {
  const { unfinished: task } = await chrome.storage.local.get("unfinished");
  if (!task) return;
  const videoId = (u) => new URL(u).searchParams.get("v") || new URL(u).pathname;
  const same = tab.url && videoId(tab.url) === videoId(task.url);
  $("pendingText").textContent =
    `Unfinished: ${task.title}. ${task.count} frames, every ${task.interval} sec, ` +
    `${clock(task.start)} to ${clock(task.end)}, ${task.saved} of ${task.pages} image(s) saved.` +
    (same ? " Settings filled in. Press Make storyboard." : "");
  $("pending").hidden = false;
  $("open").hidden = same;
  $("open").onclick = async () => {
    await chrome.tabs.update(tab.id, { url: task.url });
    window.close();
  };
  $("discard").onclick = async () => {
    await chrome.storage.local.remove([task.key, "unfinished"]);
    $("pending").hidden = true;
  };
  if (!same) return;
  $("step").value = task.interval;
  $("folder").value = task.root || "";
  if (info) {
    $("start").value = task.start;
    $("end").value = task.end;
    showRange();
  }
}

// Sliders stay hidden (= full video) if the length cannot be read.
(async () => {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    try {
      const [{ result }] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: videoInfo });
      if (result) {
        info = result;
        const max = Math.ceil(result.duration * 10) / 10;
        $("start").max = $("end").max = max;
        $("start").value = 0;
        $("end").value = max;
        $("range").hidden = false;
        showRange();
      }
    } catch (e) {
      $("msg").textContent = e.message;
    }
    await showUnfinished(tab);
    const [{ result: busy }] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: () => !!window.__sbBusy });
    if (busy) {
      $("go").disabled = true;
      $("pending").hidden = true;
      $("cancel").hidden = false;
      $("cancel").onclick = async () => {
        await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: () => { window.__sbCancel = true; } });
        window.close();
      };
    }
  } catch (e) {
    $("msg").textContent = e.message;
  }
})();

// Same prompt as the web app.
const PROMPT = `The attached images are storyboard pages from one video. Read the pages in order, and each page left to right, top to bottom. The timestamp above each frame is its time in the video.

My goal is to recreate this video's style.

1. Summary: the video's format, visual style, colour palette and pacing, in 3-4 lines.
2. Shot table: start time, end time, what is on screen, framing, likely camera movement, transition into the next shot.
3. Effects table: every VFX, motion graphic and text animation, with timestamps, and how to recreate each one.
4. The 3 techniques that matter most for this look.
5. Likely tools table: for each effect or technique, the software, tools or AI generators probably used, the visual clue behind the guess, and confidence (low / medium / high). Creators rarely disclose tools, so these are predictions, not facts. Write "cannot tell" where the frames give no clue.

These are stills taken at intervals, so motion, timing and sound between frames are unknown. Mark inferences as "guess" and do not invent audio. If any page is missing or unreadable, say so first.`;
$("prompt").onclick = () => navigator.clipboard.writeText(PROMPT)
  .then(() => ($("prompt").textContent = "Prompt copied"))
  .catch((e) => ($("msg").textContent = "Copy failed: " + e.message));

$("downloads").onclick = () => chrome.downloads.showDefaultFolder();
document.querySelectorAll("[data-step]").forEach((b) => (b.onclick = () => {
  $("step").value = b.dataset.step;
  showCount();
}));

// Folder names only: the browser can save nowhere outside Downloads.
const cleanFolder = (name) =>
  name.split(/[\\/]/).map((p) => p.replace(/[<>:"|?*~]/g, "").trim().replace(/^\.+|\.+$/g, ""))
    .filter(Boolean).join("/");
$("recent").onchange = () => { if ($("recent").value) $("folder").value = $("recent").value; };
(async () => {
  const { recent = [] } = await chrome.storage.local.get("recent");
  if (!recent.length) return;
  $("recent").replaceChildren(new Option("Choose a recent folder...", ""), ...recent.map((f) => new Option(f, f)));
  $("recent").hidden = false;
  if (!$("folder").value) $("folder").value = recent[0];
})();

document.getElementById("go").onclick = async () => {
  const interval = Math.max(0.1, Number(document.getElementById("step").value) || 1);
  const start = $("range").hidden ? 0 : Number($("start").value);
  const end = $("range").hidden ? 1e9 : Number($("end").value);
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  try {
    document.getElementById("go").disabled = true;
    document.getElementById("go").textContent = "Setting quality...";
    const root = cleanFolder($("folder").value) || "Storyboards";
    const { recent = [] } = await chrome.storage.local.get("recent");
    await chrome.storage.local.set({ recent: [root, ...recent.filter((f) => f !== root)].slice(0, 5) });
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, world: "MAIN", func: sharpen });
    chrome.scripting.executeScript({ target: { tabId: tab.id }, func: capture, args: [interval, start, end, root] })
      .catch((e) => (document.getElementById("msg").textContent = e.message));
    setTimeout(() => window.close(), 500);
  } catch (e) {
    document.getElementById("msg").textContent = e.message;
  }
};
