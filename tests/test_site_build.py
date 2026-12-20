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
    "en": ("en", "en", "en_US"),
    "ru": ("ru", "ru", "ru_RU"),
    "de": ("de", "de", "de_DE"),
    "zh": ("zh-Hans", "zh-Hans", "zh_CN"),
    "es": ("es", "es", "es_ES"),
    "fr": ("fr", "fr", "fr_FR"),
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
    def test_deterministic_build_all_24_pages_assets_and_internal_links(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            dist1 = Path(td) / "dist1"
            dist2 = Path(td) / "dist2"
            m1 = site_build.build_site(REPO_ROOT / "src", dist1)
            m2 = site_build.build_site(REPO_ROOT / "src", dist2)
            self.assertEqual(m1["buildDigest"], m2["buildDigest"])

            # All 24 localized HTML pages (6 locales x 4 page kinds)
            expected_html_files = [
                site_build.page_rel_file(code, kind)
                for code in site_build.LOCALES
                for kind in site_build.PAGE_KINDS
            ]
            self.assertEqual(len(expected_html_files), 24)

            for rel in (
                *expected_html_files,
                "llms.txt",
                "llms-full.txt",
                "install-prompt.txt",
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
                "_redirects",
                "build-manifest.json",
            ):
                self.assertTrue((dist1 / rel).is_file(), f"Missing built artifact: {rel}")

            manifest = json.loads((dist1 / "build-manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["schema"], "aiwa-site-build-v1")

            # Verify agent-friendly machine-readable endpoints
            llms_txt = (dist1 / "llms.txt").read_text(encoding="utf-8")
            llms_full = (dist1 / "llms-full.txt").read_text(encoding="utf-8")
            install_prompt = (dist1 / "install-prompt.txt").read_text(encoding="utf-8")
            self.assertIn("https://aiwa.build/llms-full.txt", llms_txt)
            self.assertIn("https://aiwa.build/install-prompt.txt", llms_txt)
            self.assertIn("python3 -m pip install --no-deps .", llms_full)
            self.assertIn("aiwa doctor", install_prompt)

            # Verify every built HTML page (exact 24 files)
            built_htmls = sorted(dist1.rglob("*.html"))
            self.assertEqual(len(built_htmls), 24)

            for code in site_build.LOCALES:
                html_lang, hreflang, og_locale = EXPECTED_LOCALES[code]
                docs_path = site_build.page_url_path(code, "docs")
                manifesto_path = site_build.page_url_path(code, "manifesto")
                agent_path = site_build.page_url_path(code, "agent")

                for kind in site_build.PAGE_KINDS:
                    rel_name = site_build.page_rel_file(code, kind)
                    current_path = site_build.page_url_path(code, kind)
                    canonical_url = f"https://aiwa.build{current_path}"
                    default_url = f"https://aiwa.build{site_build.page_url_path('en', kind)}"
                    text = (dist1 / rel_name).read_text(encoding="utf-8")

                    self.assertIn(f'<html lang="{html_lang}">', text, f"Wrong html lang in {rel_name}")
                    self.assertIn(f'<link rel="canonical" href="{canonical_url}">', text, f"Wrong canonical in {rel_name}")
                    self.assertIn(f'<meta property="og:locale" content="{og_locale}">', text, f"Wrong og:locale in {rel_name}")
                    self.assertIn(
                        '<link rel="alternate" type="text/plain" title="LLMs.txt" href="https://aiwa.build/llms.txt">',
                        text,
                        f"Missing llms.txt discovery link in {rel_name}",
                    )
                    self.assertIn(
                        f'<link rel="alternate" hreflang="x-default" href="{default_url}">',
                        text,
                        f"Missing x-default hreflang in {rel_name}",
                    )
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
                    self.assertIn("aiwa-quince-mark.svg", text, f"Missing light quince mark in {rel_name}")
                    self.assertIn("aiwa-quince-ascii-mark.svg", text, f"Missing dark ASCII mark in {rel_name}")
                    self.assertIn('data-menu-toggle', text, f"Missing mobile menu button in {rel_name}")
                    self.assertIn('class="lang-switch"', text, f"Missing language switcher in {rel_name}")

                    # Context-preserving language switcher & hreflang alternates for exact page kind
                    for alt_code in site_build.LOCALES:
                        alt_path = site_build.page_url_path(alt_code, kind)
                        alt_hreflang = EXPECTED_LOCALES[alt_code][1]
                        self.assertIn(
                            f'<link rel="alternate" hreflang="{alt_hreflang}" href="https://aiwa.build{alt_path}">',
                            text,
                            f"Missing hreflang={alt_hreflang} in {rel_name}",
                        )
                        self.assertIn(
                            f'href="{alt_path}"',
                            text,
                            f"Missing context-preserving switcher link {alt_path} in {rel_name}",
                        )
                    self.assertIn(
                        f'href="{current_path}" aria-current="page"',
                        text,
                        f"Active locale missing aria-current in {rel_name}",
                    )

                    # Every page links to localized Docs, Manifesto, and Agent pages
                    self.assertIn(f'href="{docs_path}"', text, f"Missing localized docs link in {rel_name}")
                    self.assertIn(f'href="{manifesto_path}"', text, f"Missing localized manifesto link in {rel_name}")
                    self.assertIn(f'href="{agent_path}"', text, f"Missing localized agent link in {rel_name}")

                    # Non-EN pages must NEVER link to English /docs/, /manifesto/, or /agent/ outside language switcher
                    if code != "en":
                        nav_without_lang = re.sub(
                            r'<span class="lang-switch"[\s\S]*?</span>', "", text
                        )
                        for en_only in ('href="/docs/"', 'href="/manifesto/"', 'href="/agent/"'):
                            self.assertNotIn(
                                en_only,
                                nav_without_lang,
                                f"Non-EN page {rel_name} leaked English link {en_only}",
                            )

                    self.assertNotIn("1.0.0rc1", text, f"Pre-release 1.0.0rc1 in {rel_name}")
                    self.assertIsNone(re.search(r"\{\{[a-z0-9_]+\}\}", text), f"Unreplaced placeholder in {rel_name}")

                    # Validate every internal relative link resolves to a built file (including ?v= hash query)
                    for attr_val in re.findall(r'(?:href|src)="(/[^"#?]*)(?:[?#][^"]*)?"', text):
                        rel_path = attr_val.lstrip("/")
                        if not rel_path or rel_path.endswith("/"):
                            target = dist1 / rel_path / "index.html"
                        else:
                            target = dist1 / rel_path
                        self.assertTrue(
                            target.is_file(),
                            f"Broken internal link {attr_val!r} in {rel_name}",
                        )

                # Home-specific feature parity across all 6 locales
                home_rel = site_build.page_rel_file(code, "home")
                home_html = (dist1 / home_rel).read_text(encoding="utf-8")
                for required_id in (
                    'id="install"',
                    'id="install-prompt"',
                    'data-install-tab="agent"',
                    'data-install-pane="agent"',
                    'id="install-cmd-agent"',
                    'data-install-tab="unix"',
                    'data-install-tab="win"',
                    'data-install-tab="noinstall"',
                    'id="demos"',
                    'id="why"',
                    'id="compare"',
                    'id="lego"',
                    'class="section section-layer2"',
                    'class="layer-callout"',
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
                    'AGENTS.md',
                    'Cline Memory Bank',
                    'Mem0',
                ):
                    self.assertIn(required_id, home_html, f"Missing {required_id!r} in {home_rel}")

                # Clean Hero invariant: no Cydonia/Quince, 49 CLI commands, OAuth 2.1, or FinOps noise in Hero
                hero_match = re.search(r'<section class="hero">[\s\S]*?</section>', home_html)
                self.assertIsNotNone(hero_match, f"Missing hero section in {home_rel}")
                hero_html = hero_match.group(0)
                for noisy in ("Cydonia", "Quince", "49 CLI", "OAuth 2.1", "92%", "FinOps"):
                    self.assertNotIn(noisy, hero_html, f"Noisy term {noisy!r} leaked into Hero of {home_rel}")

                # No placeholder Telegram "opening soon" stub in Community
                self.assertNotIn("opening soon", home_html.lower(), f"Placeholder stub leaked into {home_rel}")
                self.assertNotIn("скоро появится", home_html.lower(), f"RU placeholder stub leaked into {home_rel}")
                self.assertIsNone(
                    re.search(r"<track\b[^>]*\bdefault\b", home_html),
                    f"Disallowed <track default> (breaks CC OFF toggle) in {home_rel}",
                )
                # Strict localized video invariant: non-EN voiced videos must NEVER fall back to English MP4
                if code != "en":
                    for slug in ("01-trailer", "02-quickstart", "03-llm-router"):
                        self.assertIn(
                            f"{slug}-16x9.{code}.mp4",
                            home_html,
                            f"Missing localized {code} video {slug} in {home_rel}",
                        )
                        self.assertNotIn(
                            f"{slug}-16x9.mp4",
                            home_html,
                            f"Non-EN page {home_rel} must not include English fallback {slug}-16x9.mp4",
                        )
                self.assertEqual(
                    len(re.findall(r'class="lego-toggle"', home_html)),
                    6,
                    f"Expected 6 optional Lego module toggles in {home_rel}",
                )
                lego_json_match = re.search(
                    r'<script id="aiwa-i18n-lego" type="application/json">(.*?)</script>',
                    home_html,
                )
                self.assertIsNotNone(lego_json_match, f"Missing aiwa-i18n-lego JSON in {home_rel}")
                parsed_lego = json.loads(lego_json_match.group(1))
                self.assertIn("clone_header", parsed_lego)
                self.assertIn("mod_llm_router", parsed_lego)

                # Agent-page interactive prompt builder parity across all 6 locales
                agent_rel = site_build.page_rel_file(code, "agent")
                agent_html = (dist1 / agent_rel).read_text(encoding="utf-8")
                for required_agent in (
                    'id="agent-quick-prompt"',
                    'id="agent-builder"',
                    'id="agent-workspace-path"',
                    'id="agent-project-slug"',
                    'id="agent-sync-mode"',
                    'id="agent-deploy-prompt"',
                    'href="/llms.txt"',
                    'href="/llms-full.txt"',
                    'href="/install-prompt.txt"',
                ):
                    self.assertIn(required_agent, agent_html, f"Missing {required_agent!r} in {agent_rel}")
                self.assertEqual(
                    len(re.findall(r'class="agent-mod-toggle"', agent_html)),
                    6,
                    f"Expected 6 optional agent module toggles in {agent_rel}",
                )
                agent_json_match = re.search(
                    r'<script id="aiwa-i18n-agent" type="application/json">(.*?)</script>',
                    agent_html,
                )
                self.assertIsNotNone(agent_json_match, f"Missing aiwa-i18n-agent JSON in {agent_rel}")
                parsed_agent = json.loads(agent_json_match.group(1))
                self.assertIn("p_intro", parsed_agent)
                self.assertIn("p_r1", parsed_agent)

            # Verify localized VTT tracks exist & are valid WebVTT
            for slug in ("01-trailer", "02-quickstart", "03-llm-router"):
                for lang in ("ru", "de", "zh", "es", "fr"):
                    vtt_rel = f"assets/videos/{slug}.{lang}.vtt"
                    self.assertTrue((dist1 / vtt_rel).is_file(), f"Missing localized VTT: {vtt_rel}")
                    self.assertTrue(
                        (dist1 / vtt_rel).read_text(encoding="utf-8").startswith("WEBVTT"),
                        f"Invalid VTT header: {vtt_rel}",
                    )

            # Verify CJK font support across all 4 zh pages
            for kind in site_build.PAGE_KINDS:
                zh_page = (dist1 / site_build.page_rel_file("zh", kind)).read_text(encoding="utf-8")
                self.assertIn("Noto+Sans+SC", zh_page)

            # Verify valid sitemap.xml containing all 24 localized URLs + hreflang x-default
            sitemap_text = (dist1 / "sitemap.xml").read_text(encoding="utf-8")
            ET.fromstring(sitemap_text)
            for code in site_build.LOCALES:
                for kind in site_build.PAGE_KINDS:
                    url = f"https://aiwa.build{site_build.page_url_path(code, kind)}"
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

        page_catalogs = site_build.load_page_catalogs(REPO_ROOT / "i18n")
        self.assertEqual(tuple(page_catalogs.keys()), site_build.LOCALES)
        en_pages = page_catalogs["en"]
        for code in site_build.LOCALES:
            pcat = page_catalogs[code]
            _assert_schema_parity(self, en_pages, pcat, "pages", code)
            if code != "en":
                self.assertNotEqual(pcat["docs"]["h1"], en_pages["docs"]["h1"], f"Untranslated docs h1 in {code}")
                self.assertNotEqual(
                    pcat["manifesto"]["h1"],
                    en_pages["manifesto"]["h1"],
                    f"Untranslated manifesto h1 in {code}",
                )
                self.assertNotEqual(
                    pcat["agent"]["h1"],
                    en_pages["agent"]["h1"],
                    f"Untranslated agent h1 in {code}",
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

    def test_anti_slop_mobile_and_hygiene_invariants(self) -> None:
        css = (REPO_ROOT / "src" / "assets" / "styles.css").read_text(encoding="utf-8")
        self.assertNotIn("linear-gradient", css)
        self.assertNotIn("radial-gradient", css)
        self.assertNotIn("backdrop-filter", css)
        self.assertIn('lang="zh-Hans"', css)
        self.assertIn("video.cc-off::cue", css)
        self.assertIn("Noto Sans SC", css)
        self.assertIn("PingFang SC", css)
        # Mobile iPhone responsive layout invariants
        self.assertIn("overflow-x: clip", css)
        self.assertIn("min-width: 0", css)
        self.assertIn(".menu-btn", css)
        self.assertIn(".site-header .nav.is-open", css)
        self.assertIn(".agent-builder-grid", css)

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
