# Decoding Visual Style

[Latest release](https://github.com/abhi790/decoding-visual-style/releases/latest) · [Changelog](CHANGELOG.md)

Understand the visual style of a video. Paste a YouTube video, Short or Instagram Reel link and get a detailed, timestamped visual storyboard, made with FFmpeg and yt-dlp.

Give the storyboard pages and the built-in AI prompt to Claude, ChatGPT or Gemini. The AI looks at the frames and predicts the software, tools and techniques that may have been used.

**These are predictions, not facts.** Creators usually don't disclose their tools, and still frames can't show sound or full motion.

Currently supported: **Windows, with Google Chrome**. The extension also works in Firefox 128 or newer.

## Two ways to use it

| | Web app | Chrome extension |
|---|---|---|
| Input | A video link | The video playing in your current tab |
| Needs | Python, FFmpeg, Deno | Only Chrome |
| Scene change mode | Yes | No |
| Videos that need sign-in | May fail | Use this |

## Web app setup

The app uses these:

1. [Python](https://www.python.org/downloads/) 3.10 or newer
2. [FFmpeg](https://ffmpeg.org/download.html) 5.1 or newer, available on `PATH`
3. [Deno](https://deno.com/) (yt-dlp needs it for YouTube)

Only Python is required beforehand. Then double-click `start.bat`. It asks before installing missing Python libraries, FFmpeg or Deno (the last two with `winget`), and checks for a yt-dlp update once a day. If it asks you to, close the window and run it again.

Your browser opens `http://127.0.0.1:8000`.

To run the automated tests (FFmpeg needed for the frame test): `tests\run_tests.bat`

## How to use the web app

1. Paste a link.
2. Choose **Fixed interval** or **Scene changes**. Presets: Overview (2s), Normal (1s), VFX detail (0.2s).
3. Optionally limit the video with the **Start** and **End** sliders.
4. Click **Make storyboard**.
5. Click **Copy AI prompt**, then give the prompt and all pages to your AI.

Pages are saved as `photo01of03.jpg`, ... in `Downloads\Storyboards\<site>\<video id>`, or in a folder you choose.

## Chrome extension setup

1. Open `chrome://extensions`
2. Turn on **Developer mode**
3. Click **Load unpacked** and select the `extension` folder
4. Play a video, click the extension icon, then **Make storyboard**

Keep the tab open while it captures, and don't scroll to another video. Pages are saved in `Downloads/Storyboards`, or another folder inside Downloads. An unfinished run can be resumed with the same settings.

**Firefox:** open `about:debugging#/runtime/this-firefox`, click **Load Temporary Add-on** and select `extension/manifest.json`. It is removed when Firefox closes.

## Instagram videos that need sign-in

Some Instagram videos require sign-in. For these, log in to Instagram in Chrome, play the video, and use the extension.

## Limits

- Up to 200 frames per run. Longer ranges get a wider gap between frames.
- Live streams are not supported.
- The video file is not saved. Frame images are cached for 7 days (last 10 links).

## Your data

The web app runs on your PC and only accepts requests from its own page. It connects to YouTube or Instagram to read the video.

It stores `config.json` (your save folders), `last.json` (last storyboard) and `cache/` in the `data` folder. **Clear cache** removes `last.json` and `cache/`.

## Troubleshooting

| Problem | Try |
|---|---|
| A link stopped working, or error 403 | Wait a while, then update: `python -m pip install -U "yt-dlp[default]"` |
| Instagram says login or "empty media response" | Use the extension |
| "Use Chrome cookies" fails | Close Chrome fully. Windows encryption may still block it, so use the extension |
| Page does not open | Check that nothing else is using port 8000 |

## Responsible use

You are responsible for following each site's terms and the copyright of the videos you process. Only capture content you have the right to use.

## License

MIT, see [LICENSE](LICENSE). FFmpeg, yt-dlp and Deno are not included and have their own licenses.
