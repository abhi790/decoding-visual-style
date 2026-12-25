import base64
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import app  # noqa: E402
import setup_check  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

PAGE = base64.b64encode(b"test").decode()


class Base(unittest.TestCase):
    """Every test works in a temporary folder, so your real data is not touched."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        for name, value in (("DATA", self.tmp), ("CACHE", self.tmp / "cache")):
            patch = mock.patch.object(app, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.client = TestClient(app.app, base_url="http://127.0.0.1:8000")


class Security(Base):
    def test_own_page_is_allowed(self):
        self.assertEqual(self.client.get("/config").status_code, 200)

    def test_fake_host_is_refused(self):
        self.assertEqual(self.client.get("/config", headers={"host": "evil.com"}).status_code, 403)

    def test_other_website_is_refused(self):
        r = self.client.get("/config", headers={"origin": "https://evil.com"})
        self.assertEqual(r.status_code, 403)


class Links(Base):
    def test_only_youtube_and_instagram(self):
        app.check_url("https://www.youtube.com/watch?v=abc")
        app.check_url("https://www.instagram.com/reels/abc/")
        for bad in ("https://evil.com/x", "file:///c:/x", "https://youtube.com.evil.com/x"):
            with self.assertRaises(HTTPException):
                app.check_url(bad)

    def test_folder_name(self):
        self.assertEqual(app.subfolder("https://www.youtube.com/watch?v=abc"), "youtube/abc")
        self.assertEqual(app.subfolder("https://www.instagram.com/reels/xy_z/"), "instagram/xy_z")


class Files(Base):
    def test_save_pages(self):
        body = {"folder": str(self.tmp / "out"), "sub": "youtube/abc", "pages": [PAGE, PAGE]}
        self.assertEqual(self.client.post("/save", json=body).status_code, 200)
        names = sorted(p.name for p in (self.tmp / "out" / "youtube" / "abc").iterdir())
        self.assertEqual(names, ["photo01of02.jpg", "photo02of02.jpg"])

    def test_save_refuses_bad_folder_name(self):
        body = {"folder": str(self.tmp), "sub": "../secret", "pages": [PAGE]}
        self.assertEqual(self.client.post("/save", json=body).status_code, 400)

    def test_clear_cache(self):
        (self.tmp / "cache").mkdir()
        (self.tmp / "cache" / "a_b.json").write_text("{}")
        (self.tmp / "last.json").write_text("{}")
        self.assertEqual(self.client.post("/clear-cache").status_code, 200)
        self.assertFalse((self.tmp / "cache" / "a_b.json").exists())
        self.assertFalse((self.tmp / "last.json").exists())


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not found")
class Frames(Base):
    def test_one_frame_per_second(self):
        video = self.tmp / "test.mkv"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                        "testsrc=duration=3:size=320x240:rate=10", "-c:v", "mpeg4", str(video)],
                       check=True)
        req = app.Req(url="https://www.youtube.com/watch?v=abc", step=1)
        with mock.patch.object(app, "PROGRESS", self.tmp / "progress.txt"), video.open("rb") as f:
            frames = app.ffmpeg_frames("pipe:0", req, 1, 0, stdin=f)
        self.assertEqual([t for t, _ in frames], [0, 1, 2])


class Setup(unittest.TestCase):
    def test_reports_missing_tools(self):
        with mock.patch.object(shutil, "which", return_value=None):
            self.assertEqual(setup_check.missing_tools(), ["ffmpeg", "deno"])

    def test_dry_run_installs_nothing(self):
        with mock.patch.object(subprocess, "run") as real, mock.patch("builtins.print"), \
             mock.patch.object(shutil, "which", side_effect=lambda t: "x" if t == "winget" else None):
            self.assertEqual(setup_check.main(["--dry-run"]), 0)
        real.assert_not_called()


if __name__ == "__main__":
    unittest.main()
