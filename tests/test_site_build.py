from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
import build as site_build  # noqa: E402


class TestAiwaSiteBuild(unittest.TestCase):
    def test_deterministic_build_pages_assets_and_internal_links(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            dist1 = Path(td) / "dist1"
            dist2 = Path(td) / "dist2"
            m1 = site_build.build_site(REPO_ROOT / "src", dist1)
            m2 = site_build.build_site(REPO_ROOT / "src", dist2)
            self.assertEqual(m1["buildDigest"], m2["buildDigest"])

            for rel in (
                "index.html",
                "docs/index.html",
                "manifesto/index.html",
                "ru/index.html",
                "assets/aiwa-quince-mark.svg",
                "assets/aiwa-quince-lockup.svg",
                "assets/styles.css",
                "assets/app.js",
                "build-manifest.json",
            ):
                self.assertTrue((dist1 / rel).is_file(), f"Missing built artifact: {rel}")

            manifest = json.loads((dist1 / "build-manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["schema"], "aiwa-site-build-v1")

            # Verify every local href/src resolves inside dist1
            for html_file in sorted(dist1.rglob("*.html")):
                text = html_file.read_text(encoding="utf-8")
                for attr_val in re.findall(r'(?:href|src)="(/[^"#?]*)"', text):
                    rel_path = attr_val.lstrip("/")
                    if not rel_path or rel_path.endswith("/"):
                        target = dist1 / rel_path / "index.html"
                    else:
                        target = dist1 / rel_path
                    self.assertTrue(
                        target.is_file(),
                        f"Broken internal link {attr_val!r} in {html_file.relative_to(dist1)}",
                    )

    def test_anti_slop_and_hygiene_invariants(self) -> None:
        css = (REPO_ROOT / "src" / "assets" / "styles.css").read_text(encoding="utf-8")
        self.assertNotIn("linear-gradient", css)
        self.assertNotIn("radial-gradient", css)
        self.assertNotIn("backdrop-filter", css)

        for path in sorted((REPO_ROOT / "src").rglob("*")):
            if path.is_dir():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            self.assertNotIn("@gmail.com", text.lower(), f"Personal email leaked in {path}")
            self.assertNotIn("/home/", text, f"Local Linux home path leaked in {path}")


if __name__ == "__main__":
    unittest.main()
