from __future__ import annotations

from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import sync_r2_media as r2_sync  # noqa: E402


class TestR2MediaSync(unittest.TestCase):
    def test_check_parity_passes_when_all_200_or_206(self) -> None:
        assets = [
            {"name": "00-logo-ident-16x9.mp4", "url": "https://example.invalid/a.mp4", "size": 100},
            {"name": "01-trailer-16x9.ru.mp4", "url": "https://example.invalid/b.mp4", "size": 200},
        ]
        res = r2_sync.check_parity(
            assets,
            "https://media.aiwa.build/v1/",
            prober=lambda url: 206 if url.endswith(".ru.mp4") else 200,
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["total"], 2)
        self.assertEqual(res["present"], 2)
        self.assertEqual(res["missing_count"], 0)
        self.assertEqual(res["missing"], [])

    def test_check_parity_flags_404_drift(self) -> None:
        assets = [
            {"name": "01-trailer-16x9.mp4", "url": "https://example.invalid/en.mp4", "size": 100},
            {"name": "01-trailer-16x9.ru.mp4", "url": "https://example.invalid/ru.mp4", "size": 200},
        ]
        res = r2_sync.check_parity(
            assets,
            "https://media.aiwa.build/v1",
            prober=lambda url: 206 if url.endswith("16x9.mp4") else 404,
        )
        self.assertFalse(res["ok"])
        self.assertEqual(res["present"], 1)
        self.assertEqual(res["missing_count"], 1)
        self.assertEqual(res["missing"][0]["name"], "01-trailer-16x9.ru.mp4")
        self.assertEqual(res["missing"][0]["status"], 404)

    def test_workflow_exists_and_uses_pinned_checkout(self) -> None:
        wf = (REPO_ROOT / ".github" / "workflows" / "sync-r2-media.yml").read_text(encoding="utf-8")
        self.assertIn("scripts/sync_r2_media.py", wf)
        self.assertIn("actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683", wf)
        self.assertNotIn("@gmail.com", wf.lower())
        self.assertNotIn("/home/", wf)


if __name__ == "__main__":
    unittest.main()
