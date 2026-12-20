from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
import build as site_build  # noqa: E402


EXPECTED_LOCALES = {
    "en": ("index.html", "en", "en", "en_US", "https://aiwa.build/"),
    "ru": ("ru/index.html", "ru", "ru", "ru_RU", "https://aiwa.build/ru/"),
    "de": ("de/index.html", "de", "de", "de_DE", "https://aiwa.build/de/"),
    "zh": ("zh/index.html", "zh-Hans", "zh-Hans", "zh_CN", "https://aiwa.build/zh/"),
    "es": ("es/index.html", "es", "es", "es_ES", "https://aiwa.build/es/"),
    "fr": ("fr/index.html", "fr", "fr", "fr_FR", "https://aiwa.build/fr/"),
}


def _assert_schema_parity(
    tc: unittest.TestCase,
    base: object,
    other: object,
    path: str,
    locale: str,
) -> None:
    tc.assertIs(type(base), type(other), f"Type mismatch at {locale}:{path}")
    if isinstance(base, dict):
        tc.assertEqual(
            set(base.keys()),
            set(other.keys()),
            f"Key mismatch at {locale}:{path}",
        )
        for key in sorted(base.keys()):
            _assert_schema_parity(tc, base[key], other[key], f"{path}.{key}" if path else key, locale)
    elif isinstance(base, list):
        tc.assertEqual(len(base), len(other), f"List length mismatch at {locale}:{path}")
        for idx, (b_item, o_item) in enumerate(zip(base, other)):
            _assert_schema_parity(tc, b_item, o_item, f"{path}[{idx}]", locale)
    elif isinstance(base, str):
        if base != "":
            tc.assertTrue(other.strip(), f"Empty string at {locale}:{path}")
        tc.assertNotIn("{{", other, f"Unresolved placeholder token at {locale}:{path}")
        tc.assertNotIn("}}", other, f"Unresolved placeholder token at {locale}:{path}")
        if path.endswith("_html") or "items_html" in path:
            lowered = other.lower()
            tc.assertNotIn("<script", lowered, f"Disallowed script tag at {locale}:{path}")
            tc.assertNotIn("javascript:", lowered, f"Disallowed javascript: URI at {locale}:{path}")
            tc.assertIsNone(re.search(r"\bon[a-z]+\s*=", lowered), f"Disallowed event handler at {locale}:{path}")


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
                "ru/index.html",
                "de/index.html",
                "zh/index.html",
                "es/index.html",
                "fr/index.html",
                "docs/index.html",
                "manifesto/index.html",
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

            # Verify every HTML page has valid internal links, OG/canonical tags, v6 logo, and language switcher
            for html_file in sorted(dist1.rglob("*.html")):
                rel_name = html_file.relative_to(dist1).as_posix()
                text = html_file.read_text(encoding="utf-8")
                self.assertIn(
                    'property="og:image" content="https://aiwa.build/assets/og-aiwa.png"',
                    text,
                    f"Missing og:image in {rel_name}",
                )
                self.assertIn(
                    'name="twitter:card" content="summary_large_image"',
                    text,
                    f"Missing twitter:card in {rel_name}",
                )
                self.assertIn(
                    'rel="canonical" href="https://aiwa.build/',
                    text,
                    f"Missing canonical URL in {rel_name}",
                )
                self.assertIn("aiwa-quince-mark.svg", text, f"Missing light v6 quince mark in {rel_name}")
                self.assertIn("aiwa-quince-ascii-mark.svg", text, f"Missing dark ASCII quince mark in {rel_name}")
                self.assertIn('class="lang-switch"', text, f"Missing language switcher in {rel_name}")
                for loc_href in ("/", "/ru/", "/de/", "/zh/", "/es/", "/fr/"):
                    self.assertIn(f'href="{loc_href}"', text, f"Missing locale link {loc_href} in {rel_name}")
                self.assertNotIn("1.0.0rc1", text, f"Pre-release 1.0.0rc1 still present in {rel_name}")
                self.assertIsNone(re.search(r"\{\{[a-z0-9_]+\}\}", text), f"Unreplaced placeholder in {rel_name}")

                for attr_val in re.findall(r'(?:href|src)="(/[^"#?]*)"', text):
                    rel_path = attr_val.lstrip("/")
                    if not rel_path or rel_path.endswith("/"):
                        target = dist1 / rel_path / "index.html"
                    else:
                        target = dist1 / rel_path
                    self.assertTrue(
                        target.is_file(),
                        f"Broken internal link {attr_val!r} in {rel_name}",
                    )

            # Verify 100% feature parity, hreflang, and metadata across all 6 localized landing pages
            for code, (rel_html, html_lang, hreflang, og_locale, canonical_url) in EXPECTED_LOCALES.items():
                page = (dist1 / rel_html).read_text(encoding="utf-8")
                self.assertIn(f'<html lang="{html_lang}">', page)
                self.assertIn(f'<link rel="canonical" href="{canonical_url}">', page)
                self.assertIn(f'<meta property="og:locale" content="{og_locale}">', page)
                self.assertIn('<link rel="alternate" hreflang="x-default" href="https://aiwa.build/">', page)
                for _, (_, _, alt_hreflang, _, alt_url) in EXPECTED_LOCALES.items():
                    self.assertIn(
                        f'<link rel="alternate" hreflang="{alt_hreflang}" href="{alt_url}">',
                        page,
                        f"Missing hreflang={alt_hreflang} in {rel_html}",
                    )
                self.assertIn(
                    f'href="{canonical_url.removeprefix("https://aiwa.build")}" aria-current="page"',
                    page,
                    f"Active locale missing aria-current in {rel_html}",
                )
                for required_id in (
                    'id="install"',
                    'id="install-prompt"',
                    'data-install-tab="unix"',
                    'data-install-tab="win"',
                    'data-install-tab="noinstall"',
                    'id="demos"',
                    'id="why"',
                    'id="lego"',
                    'id="community"',
                    'id="idea-form"',
                    'id="lego-commands"',
                    'id="lego-tree"',
                    'data-cc-toggle',
                    'data-cc-lang',
                    f'data-locale="{code}"',
                    'data-demo-tab="ident"',
                    'data-demo-tab="trailer"',
                    'data-demo-tab="quickstart"',
                    'data-demo-tab="router"',
                    'aiwa 1.0.0',
                ):
                    self.assertIn(required_id, page, f"Missing {required_id!r} in {rel_html}")
                self.assertIsNone(
                    re.search(r"<track\b[^>]*\bdefault\b", page),
                    f"Disallowed <track default> (breaks CC OFF toggle) in {rel_html}",
                )
                for slug in ("01-trailer", "02-quickstart", "03-llm-router"):
                    for lang in ("ru", "de", "zh", "es", "fr"):
                        vtt_rel = f"assets/videos/{slug}.{lang}.vtt"
                        self.assertTrue((dist1 / vtt_rel).is_file(), f"Missing localized VTT: {vtt_rel}")
                        self.assertTrue(
                            (dist1 / vtt_rel).read_text(encoding="utf-8").startswith("WEBVTT"),
                            f"Invalid VTT header: {vtt_rel}",
                        )
                self.assertEqual(
                    len(re.findall(r'class="lego-toggle"', page)),
                    6,
                    f"Expected 6 optional Lego module toggles in {rel_html}",
                )
                lego_json_match = re.search(
                    r'<script id="aiwa-i18n-lego" type="application/json">(.*?)</script>',
                    page,
                )
                self.assertIsNotNone(lego_json_match, f"Missing aiwa-i18n-lego JSON in {rel_html}")
                parsed_lego = json.loads(lego_json_match.group(1))
                self.assertIn("clone_header", parsed_lego)
                self.assertIn("mod_llm_router", parsed_lego)

            # Verify CJK font support for zh
            zh_page = (dist1 / "zh/index.html").read_text(encoding="utf-8")
            self.assertIn("Noto+Sans+SC", zh_page)

            # Verify valid sitemap.xml containing all 6 localized URLs + hreflang x-default
            sitemap_text = (dist1 / "sitemap.xml").read_text(encoding="utf-8")
            ET.fromstring(sitemap_text)
            for url in (
                "https://aiwa.build/",
                "https://aiwa.build/ru/",
                "https://aiwa.build/de/",
                "https://aiwa.build/zh/",
                "https://aiwa.build/es/",
                "https://aiwa.build/fr/",
                "https://aiwa.build/docs/",
                "https://aiwa.build/manifesto/",
            ):
                self.assertIn(f"<loc>{url}</loc>", sitemap_text)
            self.assertIn('hreflang="zh-Hans"', sitemap_text)
            self.assertIn('hreflang="x-default"', sitemap_text)

    def test_i18n_catalogs_key_parity_and_translations(self) -> None:
        catalogs = site_build.load_catalogs(REPO_ROOT / "i18n")
        self.assertEqual(tuple(catalogs.keys()), site_build.LOCALES)
        en = catalogs["en"]
        for code in site_build.LOCALES:
            cat = catalogs[code]
            _assert_schema_parity(self, en, cat, "", code)
            if code != "en":
                self.assertNotEqual(cat["meta"]["title"], en["meta"]["title"], f"Untranslated title in {code}")
                self.assertNotEqual(cat["hero"]["h1_line1"], en["hero"]["h1_line1"], f"Untranslated hero in {code}")
                self.assertNotEqual(cat["lego"]["heading"], en["lego"]["heading"], f"Untranslated lego heading in {code}")
                self.assertNotEqual(
                    cat["community"]["heading"],
                    en["community"]["heading"],
                    f"Untranslated community heading in {code}",
                )

    def test_src_generated_files_in_sync_with_builder(self) -> None:
        drifted = site_build.check_src_sync(
            src=REPO_ROOT / "src",
            i18n_dir=REPO_ROOT / "i18n",
            templates_dir=REPO_ROOT / "templates",
        )
        self.assertEqual(
            drifted,
            [],
            f"src/ generated files are out of sync (run `python3 build.py --sync-src`): {drifted}",
        )

    def test_anti_slop_and_hygiene_invariants(self) -> None:
        css = (REPO_ROOT / "src" / "assets" / "styles.css").read_text(encoding="utf-8")
        self.assertNotIn("linear-gradient", css)
        self.assertNotIn("radial-gradient", css)
        self.assertNotIn("backdrop-filter", css)
        self.assertIn('lang="zh-Hans"', css)
        self.assertIn("video.cc-off::cue", css)
        self.assertIn("Noto Sans SC", css)
        self.assertIn("PingFang SC", css)

        scan_roots = (REPO_ROOT / "src", REPO_ROOT / "i18n", REPO_ROOT / "templates")
        for root in scan_roots:
            for path in sorted(root.rglob("*")):
                if path.is_dir():
                    continue
                text = path.read_text(encoding="utf-8", errors="ignore")
                self.assertNotIn("@gmail.com", text.lower(), f"Personal email leaked in {path}")
                self.assertNotIn("/home/", text, f"Local Linux home path leaked in {path}")
                self.assertNotIn("/Users/", text, f"Local macOS home path leaked in {path}")
                self.assertNotIn("1.0.0rc1", text, f"Stale 1.0.0rc1 version string in {path}")


if __name__ == "__main__":
    unittest.main()
