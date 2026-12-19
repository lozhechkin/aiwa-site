from __future__ import annotations

from pathlib import Path
import shutil
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "videos"))
import render_video as rv  # noqa: E402


class TestVideoPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self.script_path = REPO_ROOT / "videos" / "01-trailer" / "script.json"

    def test_trailer_script_validates_and_generates_deterministic_vtt(self) -> None:
        data = rv.load_script(self.script_path)
        self.assertEqual(rv.validate_script(data), [])
        vtt1 = rv.build_webvtt(data)
        vtt2 = rv.build_webvtt(data)
        self.assertEqual(vtt1, vtt2)
        self.assertTrue(vtt1.startswith("WEBVTT\n"))
        self.assertIn("00:00:00.000 --> 00:00:08.000", vtt1)

    def test_vhs_tapes_exist_and_have_no_personal_paths(self) -> None:
        for rel in ("videos/01-quickstart/demo.tape", "videos/02-llm-router/demo.tape"):
            p = REPO_ROOT / rel
            self.assertTrue(p.is_file(), f"Missing tape: {rel}")
            text = p.read_text(encoding="utf-8")
            self.assertNotIn("/home/", text)
            self.assertNotIn("@gmail.com", text.lower())

    def test_ffmpeg_smoke_render_when_installed(self) -> None:
        if not shutil.which("ffmpeg"):
            self.skipTest("ffmpeg not installed in test runner")
        data = rv.load_script(self.script_path)
        with tempfile.TemporaryDirectory() as td:
            res = rv.render_storyboard(data, Path(td), fmt="16x9", max_beats=1)
            self.assertTrue(Path(res["mp4"]).is_file())
            self.assertGreater(Path(res["mp4"]).stat().st_size, 1000)
            self.assertTrue(Path(res["poster"]).is_file())
            self.assertTrue(Path(res["vtt"]).is_file())


if __name__ == "__main__":
    unittest.main()
