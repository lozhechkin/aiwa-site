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
                "assets/aiwa-quince-ascii-mark.svg",
                "assets/aiwa-slash-wordmark.svg",
                "assets/aiwa-quince-lockup.svg",
                "assets/aiwa-quince-lockup-dark.svg",
                "assets/og-aiwa.png",
                "assets/og-aiwa-dark.png",
                "assets/aiwa-icon-512.png",
                "assets/videos/00-logo-ident-16x9-poster.webp",
                "assets/videos/01-trailer-16x9-poster.webp",
                "assets/videos/01-trailer-9x16-poster.webp",
                "assets/videos/02-quickstart-16x9-poster.webp",
                "assets/videos/03-llm-router-16x9-poster.webp",
                "assets/videos/01-trailer.vtt",
                "assets/videos/02-quickstart.vtt",
                "assets/videos/03-llm-router.vtt",
                "assets/styles.css",
                "assets/app.js",
                "robots.txt",
                "sitemap.xml",
                "_headers",
                "build-manifest.json",
            ):
                self.assertTrue((dist1 / rel).is_file(), f"Missing built artifact: {rel}")

            manifest = json.loads((dist1 / "build-manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["schema"], "aiwa-site-build-v1")

            # Verify every local href/src resolves inside dist1 and OG/canonical SEO tags exist
            for html_file in sorted(dist1.rglob("*.html")):
                text = html_file.read_text(encoding="utf-8")
                self.assertIn(
                    'property="og:image" content="https://aiwa.build/assets/og-aiwa.png"',
                    text,
                    f"Missing og:image in {html_file.relative_to(dist1)}",
                )
                self.assertIn(
                    'name="twitter:card" content="summary_large_image"',
                    text,
                    f"Missing twitter:card in {html_file.relative_to(dist1)}",
                )
                self.assertIn(
                    'rel="canonical" href="https://aiwa.build/',
                    text,
                    f"Missing canonical URL in {html_file.relative_to(dist1)}",
                )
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

            index_html = (dist1 / "index.html").read_text(encoding="utf-8")
            self.assertIn("data-cc-toggle", index_html)
            self.assertIn('id="community"', index_html)
            self.assertIn('id="idea-form"', index_html)
            self.assertIn("aiwa-quince-ascii-mark.svg", index_html)

            sitemap = (dist1 / "sitemap.xml").read_text(encoding="utf-8")
            for url in (
                "https://aiwa.build/",
                "https://aiwa.build/docs/",
                "https://aiwa.build/manifesto/",
                "https://aiwa.build/ru/",
            ):
                self.assertIn(f"<loc>{url}</loc>", sitemap)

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
