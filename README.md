<div align="center">

# Decoding Visual Style

**Turn any video into a timestamped storyboard, then let AI break down its style.**

[![Release](https://img.shields.io/github/v/release/abhi790/decoding-visual-style)](https://github.com/abhi790/decoding-visual-style/releases/latest)
[![License](https://img.shields.io/github/license/abhi790/decoding-visual-style)](LICENSE)
![Platform](https://img.shields.io/badge/platform-Windows-blue)

[Download](https://github.com/abhi790/decoding-visual-style/releases/latest) · [Quick start](#quick-start) · [Extension](#browser-extension) · [Troubleshooting](#troubleshooting) · [Changelog](CHANGELOG.md)

</div>

![Web app](docs/images/app.png)

## How it works

**Video → frames → storyboard pages → your AI → style breakdown**

## Web app or extension?

| | Web app | Extension |
|---|---|---|
| Needs | Python, FFmpeg, Deno | Only Chrome or Firefox |
| Input | Paste a link | The video playing in your tab |
| Scene-change mode | Yes | No |
| Preview of pages | Yes | No |
| Videos that need sign-in | May fail | Usually works |

## Features

- Timestamped storyboard pages from YouTube, Shorts and Instagram Reels
- Fixed interval or scene-change capture, with start and end sliders
- Built-in AI prompt for Claude, ChatGPT or Gemini
- Browser extension with resume, cancel and recent folders

> [!NOTE]
> The AI's guesses about software and techniques are **predictions, not facts**. Still frames can't show sound or full motion.

## Quick start

1. Install [Python](https://www.python.org/downloads/) 3.10 or newer.
2. Download the ZIP from the [latest release](https://github.com/abhi790/decoding-visual-style/releases/latest) and extract it.
3. Double-click `start.bat`. It asks before installing Python libraries, [FFmpeg](https://ffmpeg.org/download.html) (5.1 or newer) or [Deno](https://deno.com/).
4. Your browser opens `http://127.0.0.1:8000`. If it asks you to run it again, close the window and do so.

## How to use

1. Paste a video link.
2. Pick **Fixed interval** or **Scene changes**. Presets: Overview (2s), Normal (1s), VFX detail (0.2s).
3. Click **Make storyboard**.
4. Click **Copy AI prompt**, then give the prompt and all pages to your AI.

Pages are saved as `photo01of03.jpg`, ... in `Downloads\Storyboards\<site>\<video id>`, or in a folder you choose.

![Sample storyboard page](docs/images/storyboard.jpg)

## Browser extension

No Python needed. It captures the video playing in your current tab, so it also works for videos that need sign-in.

<img src="docs/images/extension.png" alt="Extension popup" width="300">

<details>
<summary><b>Chrome setup</b></summary>

1. Open `chrome://extensions` and turn on **Developer mode**.
2. Click **Load unpacked** and select the `extension` folder.

</details>

<details>
<summary><b>Firefox setup (128 or newer)</b></summary>

1. Open `about:debugging#/runtime/this-firefox`.
2. Click **Load Temporary Add-on** and select `extension/manifest.json`. It is removed when Firefox closes.

</details>

Play a video, click the extension icon, then **Make storyboard**. Keep the tab open and don't scroll to another video. Pages are saved inside `Downloads`. An unfinished run can be resumed with the same settings.

## Limits

- Windows only
- Up to 200 frames per run; longer ranges get a wider gap between frames
- No live streams
- Some Instagram Reels fail in the web app; try the extension

## Your data

The web app runs on your PC and only accepts requests from its own page. It connects to YouTube or Instagram to read the video, and does not keep the video file.

Settings, the last storyboard and a frame cache (7 days, last 10 links) are stored in the `data` folder. **Clear cache** removes the last storyboard and the cache.

## Troubleshooting

| Problem | Try |
|---|---|
| A link stopped working, or error 403 | Wait a while, then update: `python -m pip install -U "yt-dlp[default]"` |
| Instagram says login or "empty media response" | Use the extension |
| "Use Chrome cookies" fails | Close Chrome fully. Windows encryption may still block it, so use the extension |
| Page does not open | Check that nothing else is using port 8000 |

## Feedback

Found a bug or have an idea? [Open an issue](https://github.com/abhi790/decoding-visual-style/issues).

## Development

Run the tests with `tests\run_tests.bat` (the frame test needs FFmpeg).

## Responsible use

Follow each site's terms and video copyright. Only capture content you have the right to use.

## License

MIT, see [LICENSE](LICENSE). FFmpeg, yt-dlp and Deno are not included and have their own licenses.
