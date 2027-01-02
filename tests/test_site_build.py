from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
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
        if "_html" in path:
            lowered = other.lower()
            tc.assertNotIn("<script", lowered, f"Disallowed script tag at {locale}:{path}")
            tc.assertNotIn("javascript:", lowered, f"Disallowed javascript: URI at {locale}:{path}")
            tc.assertIsNone(re.search(r"\bon[a-z]+\s*=", lowered), f"Disallowed event handler at {locale}:{path}")


class TestAiwaSiteBuild(unittest.TestCase):
    def test_deterministic_build_all_30_pages_assets_and_internal_links(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            dist1 = Path(td) / "dist1"
            dist2 = Path(td) / "dist2"
            m1 = site_build.build_site(REPO_ROOT / "src", dist1)
            m2 = site_build.build_site(REPO_ROOT / "src", dist2)
            self.assertEqual(m1["buildDigest"], m2["buildDigest"])

            # All 48 localized HTML pages (6 locales x 8 page kinds)
            expected_html_files = [
                site_build.page_rel_file(code, kind)
                for code in site_build.LOCALES
                for kind in site_build.PAGE_KINDS
            ]
            self.assertEqual(len(expected_html_files), 48)

            for rel in (
                *expected_html_files,
                "catalog/modules.json",
                "llms.txt",
                "llms-full.txt",
                "llms-full-ru.txt",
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

            # Verify catalog/modules.json integrity & parity
            catalog = json.loads((dist1 / "catalog/modules.json").read_text(encoding="utf-8"))
            self.assertEqual(catalog["schema"], "aiwa-modules-catalog-v1")
            self.assertEqual(len(catalog["modules"]), 21)
            self.assertEqual(len(catalog["presets"]), 6)
            self.assertEqual(len(catalog["scenarios"]), 8)
            founder_anchors = {
                m["founder_section_anchor"]
                for m in catalog["modules"]
                if m.get("founder_section_anchor")
            }
            for mod in catalog["modules"]:
                if mod["status"] == "research":
                    self.assertFalse(
                        mod["running_in_founder_workspace"],
                        f"Research module {mod['id']} must not claim running_in_founder_workspace",
                    )

            # Verify agent-friendly machine-readable endpoints
            llms_txt = (dist1 / "llms.txt").read_text(encoding="utf-8")
            llms_full = (dist1 / "llms-full.txt").read_text(encoding="utf-8")
            install_prompt = (dist1 / "install-prompt.txt").read_text(encoding="utf-8")
            self.assertIn("https://aiwa.build/llms-full.txt", llms_txt)
            self.assertIn("https://aiwa.build/install-prompt.txt", llms_txt)
            self.assertIn("https://aiwa.build/catalog/modules.json", llms_txt)
            self.assertIn("https://aiwa.build/founder/", llms_txt)
            self.assertIn("python3 -m pip install --no-deps .", llms_full)
            self.assertIn("--result", llms_full)
            self.assertIn("--evidence", llms_full)
            self.assertIn("--next-action", llms_full)
            self.assertIn("aiwa doctor", install_prompt)

            # Verify every built HTML page (exact 48 files)
            built_htmls = sorted(dist1.rglob("*.html"))
            self.assertEqual(len(built_htmls), 48)

            for code in site_build.LOCALES:
                html_lang, hreflang, og_locale = EXPECTED_LOCALES[code]
                modules_path = site_build.page_url_path(code, "modules")
                docs_path = site_build.page_url_path(code, "docs")
                faq_path = site_build.page_url_path(code, "faq")
                manifesto_path = site_build.page_url_path(code, "manifesto")
                agent_path = site_build.page_url_path(code, "agent")
                founder_path = site_build.page_url_path(code, "founder")
                privacy_path = site_build.page_url_path(code, "privacy")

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

                    # Every page links to localized Modules, Docs, FAQ, Manifesto, Agent, and Founder pages
                    self.assertIn(f'href="{modules_path}"', text, f"Missing localized modules link in {rel_name}")
                    self.assertIn(f'href="{docs_path}"', text, f"Missing localized docs link in {rel_name}")
                    self.assertIn(f'href="{faq_path}"', text, f"Missing localized faq link in {rel_name}")
                    self.assertIn(f'href="{manifesto_path}"', text, f"Missing localized manifesto link in {rel_name}")
                    self.assertIn(f'href="{agent_path}"', text, f"Missing localized agent link in {rel_name}")
                    self.assertIn(f'href="{founder_path}"', text, f"Missing localized founder link in {rel_name}")
                    self.assertIn(f'href="{privacy_path}"', text, f"Missing localized privacy link in {rel_name}")

                    # Non-EN pages must NEVER link to English subpages outside language switcher
                    if code != "en":
                        nav_without_lang = re.sub(
                            r'<span class="lang-switch"[\s\S]*?</span>', "", text
                        )
                        for en_only in ('href="/modules/"', 'href="/docs/"', 'href="/faq/"', 'href="/manifesto/"', 'href="/agent/"', 'href="/founder/"', 'href="/privacy/"'):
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
                    'id="hero-walkthrough"',
                    'data-wt-play',
                    'id="scenarios"',
                    'id="scenario-detail"',
                    'id="install"',
                    'id="install-prompt"',
                    'data-install-tab="agent"',
                    'data-install-pane="agent"',
                    'id="install-cmd-agent"',
                    'data-install-tab="unix"',
                    'data-install-tab="win"',
                    'data-install-tab="noinstall"',
                    'id="demos"',
                    'id="compare"',
                    'id="modules-teaser"',
                    'class="section section-layer2"',
                    'id="community"',
                    'id="idea-form"',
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
                    'Basic Memory',
                    'Mem0',
                    'Letta',
                    'scenario-group-core',
                    'scenario-group-ext',
                    'compare-ritual-box',
                ):
                    self.assertIn(required_id, home_html, f"Missing {required_id!r} in {home_rel}")

                self.assertEqual(
                    len(re.findall(r'data-scenario-btn="[^"]+"', home_html)),
                    8,
                    f"Expected 8 scenario cards in {home_rel}",
                )
                # Comparison table must stay high on the home page (right below #scenarios, before #install)
                pos_scenarios = home_html.index('id="scenarios"')
                pos_compare = home_html.index('id="compare"')
                pos_install = home_html.index('id="install"')
                self.assertTrue(
                    pos_scenarios < pos_compare < pos_install,
                    f"Expected #compare between #scenarios and #install in {home_rel}",
                )
                self.assertIn(
                    f'href="{faq_path}#vs-ecosystem"',
                    home_html,
                    f"Missing localized ecosystem FAQ link in {home_rel}",
                )

                modules_rel = f"{modules_path.lstrip('/')}index.html"
                modules_html = (dist1 / modules_rel).read_text(encoding="utf-8")
                for mod_marker in (
                    'id="lego"',
                    'data-builder-mode="scenario"',
                    'data-builder-mode="component"',
                    'id="lego-agent-prompt"',
                    'id="lego-commands"',
                    'id="lego-tree"',
                    'id="roadmap"',
                    'data-roadmap-filter="all"',
                    'data-roadmap-filter="founder"',
                    'class="layer-callout"',
                ):
                    self.assertIn(mod_marker, modules_html, f"Missing {mod_marker!r} in {modules_rel}")
                self.assertEqual(
                    len(re.findall(r'data-preset-id="[^"]+"', modules_html)),
                    6,
                    f"Expected 6 starter-kit presets in {modules_rel}",
                )
                self.assertEqual(
                    len(re.findall(r'class="roadmap-card"', modules_html)),
                    21,
                    f"Expected 21 roadmap cards in {modules_rel}",
                )
                faq_rel = f"{faq_path.lstrip('/')}index.html"
                faq_html = (dist1 / faq_rel).read_text(encoding="utf-8")
                for marker in (
                    'id="vs-ecosystem"',
                    'id="faq"',
                    "OpenCode",
                    "oh-my-pi",
                    "Herdr",
                    "Hermes Agent",
                    "OpenClaw",
                    "JetBrains Air",
                    "Agent-Blind Hub",
                    "vault check-expiry",
                ):
                    self.assertIn(
                        marker,
                        faq_html,
                        f"Missing ecosystem comparison marker {marker!r} in {faq_rel}",
                    )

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
                    len(re.findall(r'class="lego-toggle"', modules_html)),
                    6,
                    f"Expected 6 optional Lego module toggles in {modules_rel}",
                )
                lego_json_match = re.search(
                    r'<script id="aiwa-i18n-lego" type="application/json">(.*?)</script>',
                    modules_html,
                )
                self.assertIsNotNone(lego_json_match, f"Missing aiwa-i18n-lego JSON in {modules_rel}")
                parsed_lego = json.loads(lego_json_match.group(1))
                self.assertIn("clone_header", parsed_lego)
                self.assertIn("mod_llm_router", parsed_lego)

                presets_json_match = re.search(
                    r'<script id="aiwa-builder-presets" type="application/json">(.*?)</script>',
                    modules_html,
                )
                self.assertIsNotNone(presets_json_match, f"Missing aiwa-builder-presets JSON in {modules_rel}")
                parsed_presets = json.loads(presets_json_match.group(1))
                self.assertEqual(len(parsed_presets), 6)

                # Docs page 4-row file-roles table parity across all 6 locales
                docs_rel = site_build.page_rel_file(code, "docs")
                docs_html = (dist1 / docs_rel).read_text(encoding="utf-8")
                roles_match = re.search(
                    r'<div id="file-roles"[\s\S]*?<tbody>([\s\S]*?)</tbody>',
                    docs_html,
                )
                self.assertIsNotNone(roles_match, f"Missing #file-roles tbody in {docs_rel}")
                roles_tbody = roles_match.group(1)
                self.assertEqual(
                    len(re.findall(r"<tr>", roles_tbody)),
                    4,
                    f"Expected exactly 4 rows in #file-roles of {docs_rel}",
                )
                for fname in ("AGENTS.md", "PROJECT.md", "TASKS.md", "HANDOFF.md"):
                    self.assertIn(f"<td><code>{fname}</code></td>", roles_tbody, f"Missing {fname} row in {docs_rel}")

                # Founder's OS page invariants across all 6 locales
                founder_rel = site_build.page_rel_file(code, "founder")
                founder_html = (dist1 / founder_rel).read_text(encoding="utf-8")
                self.assertIn('id="founder-matrix"', founder_html, f"Missing matrix in {founder_rel}")
                for anchor in sorted(founder_anchors):
                    self.assertIn(
                        f'id="{anchor}"',
                        founder_html,
                        f"Missing founder section anchor #{anchor} in {founder_rel}",
                    )

                privacy_rel = site_build.page_rel_file(code, "privacy")
                privacy_html = (dist1 / privacy_rel).read_text(encoding="utf-8")
                self.assertIn('id="privacy-policy"', privacy_html, f"Missing privacy section in {privacy_rel}")
                self.assertIn("Data Not Collected", privacy_html, f"Missing App Store label in {privacy_rel}")
                self.assertIn("aiwa://pair", privacy_html, f"Missing pairing URI mention in {privacy_rel}")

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

            # Verify CJK font support across all 5 zh pages
            for kind in site_build.PAGE_KINDS:
                zh_page = (dist1 / site_build.page_rel_file("zh", kind)).read_text(encoding="utf-8")
                self.assertIn("Noto+Sans+SC", zh_page)

            # Verify valid sitemap.xml containing all 30 localized URLs + hreflang x-default
            sitemap_text = (dist1 / "sitemap.xml").read_text(encoding="utf-8")
            ET.fromstring(sitemap_text)
            for code in site_build.LOCALES:
                for kind in site_build.PAGE_KINDS:
                    url = f"https://aiwa.build{site_build.page_url_path(code, kind)}"
                    self.assertIn(f"<loc>{url}</loc>", sitemap_text)
            self.assertIn('hreflang="zh-Hans"', sitemap_text)
            self.assertIn('hreflang="x-default"', sitemap_text)

    def test_copyable_aiwa_close_cli_commands_match_real_cli(self) -> None:
        """Every copyable `aiwa close` command on the site must include required flags and run cleanly."""
        with tempfile.TemporaryDirectory() as td:
            dist = Path(td) / "dist"
            site_build.build_site(REPO_ROOT / "src", dist)

            checked_blocks = 0
            for html_file in sorted(dist.rglob("*.html")):
                text = html_file.read_text(encoding="utf-8")
                for pre_body in re.findall(r"<pre[^>]*>([\s\S]*?)</pre>", text):
                    if re.search(r"\baiwa close\s+(?:~/|\"|')", pre_body):
                        checked_blocks += 1
                        self.assertIn("--result", pre_body, f"Missing --result in aiwa close block of {html_file.name}")
                        self.assertIn("--evidence", pre_body, f"Missing --evidence in aiwa close block of {html_file.name}")
                        self.assertIn("--next-action", pre_body, f"Missing --next-action in aiwa close block of {html_file.name}")
            self.assertGreaterEqual(checked_blocks, 12, "Expected at least 12 aiwa close blocks across 6 locales")

            # Execute real CLI walkthrough end-to-end when sibling lozhechkin/aiw checkout exists
            aiw_cli = REPO_ROOT.parent / "aiw" / "aiworkspace.py"
            if aiw_cli.is_file():
                ws = Path(td) / "AIWorkspace"
                cmds = [
                    [sys.executable, str(aiw_cli), "setup", str(ws), "demo"],
                    [
                        sys.executable,
                        str(aiw_cli),
                        "close",
                        str(ws),
                        "demo",
                        "--result",
                        "API spec drafted and reviewed",
                        "--evidence",
                        "10 Projects/demo/TASKS.md",
                        "--next-action",
                        "Implement unit tests in Codex or local Ollama",
                    ],
                    [sys.executable, str(aiw_cli), "start", str(ws), "demo"],
                    [sys.executable, str(aiw_cli), "check", str(ws)],
                ]
                for cmd in cmds:
                    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
                    self.assertEqual(
                        res.returncode,
                        0,
                        f"Real CLI command failed ({cmd}): stdout={res.stdout} stderr={res.stderr}",
                    )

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
                    pcat["docs"]["s1_roles_title"],
                    en_pages["docs"]["s1_roles_title"],
                    f"Untranslated docs s1_roles_title in {code}",
                )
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
                self.assertNotEqual(
                    pcat["privacy"]["h1"],
                    en_pages["privacy"]["h1"],
                    f"Untranslated privacy h1 in {code}",
                )

        platform_catalogs = site_build.load_platform_catalogs(REPO_ROOT / "i18n")
        self.assertEqual(tuple(platform_catalogs.keys()), site_build.LOCALES)
        en_plat = platform_catalogs["en"]
        for code in site_build.LOCALES:
            pl = platform_catalogs[code]
            _assert_schema_parity(self, en_plat, pl, "platform", code)
            if code != "en":
                self.assertNotEqual(pl["hero"]["h1_line1"], en_plat["hero"]["h1_line1"], f"Untranslated platform hero in {code}")
                self.assertNotEqual(
                    pl["scenarios_section"]["heading"],
                    en_plat["scenarios_section"]["heading"],
                    f"Untranslated scenarios heading in {code}",
                )
                self.assertNotEqual(
                    pl["roadmap_section"]["heading"],
                    en_plat["roadmap_section"]["heading"],
                    f"Untranslated roadmap heading in {code}",
                )
                self.assertNotEqual(
                    pl["founder_page"]["h1"],
                    en_plat["founder_page"]["h1"],
                    f"Untranslated founder h1 in {code}",
                )

    def test_src_generated_files_in_sync_with_builder(self) -> None:
        drifted = site_build.check_src_sync(
            src=REPO_ROOT / "src",
            i18n_dir=REPO_ROOT / "i18n",
            templates_dir=REPO_ROOT / "templates",
            catalog_path=REPO_ROOT / "catalog" / "modules.json",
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
        self.assertNotIn("var(--font-sans)", css)
        self.assertIn(".scenario-grid", css)
        self.assertIn(".roadmap-grid", css)
        # Fresh-Eyes UX Audit regressions: hero terminal wraps cleanly & mobile touch targets >= 40px
        self.assertIn(".walkthrough .term pre", css)
        self.assertIn("white-space: pre-wrap;", css)
        self.assertIn("overflow-wrap: anywhere;", css)
        self.assertIn("min-height: 40px;", css)
        self.assertIn("min-height: 44px;", css)
        # Regression (QA-4 Cold-Start UX): [hidden] must override display:flex panels and anchor targets clear sticky header
        self.assertIn("[hidden] { display: none !important; }", css)
        self.assertIn("scroll-margin-top:", css)
        # Ensure .term pre wraps globally across /modules/, /docs/, /agent/, and /
        term_pre_match = re.search(r"\.term pre\s*\{[^}]+\}", css)
        self.assertIsNotNone(term_pre_match)
        self.assertIn("white-space: pre-wrap;", term_pre_match.group(0))
        # Ensure machine-readable endpoints and PROJECT.md match catalog/modules.json cli_version
        cli_ver = json.loads((REPO_ROOT / "catalog" / "modules.json").read_text(encoding="utf-8"))["cli_version"]
        self.assertIn(cli_ver, (REPO_ROOT / "PROJECT.md").read_text(encoding="utf-8"))
        self.assertIn(f"v{cli_ver}", (REPO_ROOT / "src" / "llms.txt").read_text(encoding="utf-8"))
        self.assertIn(cli_ver, (REPO_ROOT / "src" / "llms-full.txt").read_text(encoding="utf-8"))
        self.assertIn(cli_ver, (REPO_ROOT / "src" / "llms-full-ru.txt").read_text(encoding="utf-8"))
        # Regression (QA-4 Pre-Build #2 & #6): shareable stack URL support & zero stale "AIWA 1.0" in titles/prompts
        js = (REPO_ROOT / "src" / "assets" / "app.js").read_text(encoding="utf-8")
        self.assertIn("data-copy-share-link", js)
        self.assertIn("syncStackUrl", js)
        for p in sorted((REPO_ROOT / "i18n").rglob("*.json")):
            self.assertNotIn("AIWA 1.0", p.read_text(encoding="utf-8"), f"Stale 'AIWA 1.0' found in {p}")
        # Regression (Proactive PO v2 §4.6.2): primary header nav must respect <= 5 links complexity budget
        for tmpl_path in sorted((REPO_ROOT / "templates").glob("*.html")):
            tmpl = tmpl_path.read_text(encoding="utf-8")
            nav_m = re.search(r'<nav class="nav"[^>]*>(.*?)</nav>', tmpl, re.S)
            self.assertIsNotNone(nav_m, f"Missing primary nav in {tmpl_path.name}")
            nav_without_lang = re.sub(r'<span class="lang-switch".*?</span>', "", nav_m.group(1), flags=re.S)
            top_links = re.findall(r"<a\b", nav_without_lang)
            self.assertLessEqual(
                len(top_links),
                5,
                f"Primary nav complexity budget exceeded in {tmpl_path.name}: {len(top_links)} > 5",
            )

        scan_roots = (REPO_ROOT / "src", REPO_ROOT / "i18n", REPO_ROOT / "templates", REPO_ROOT / "catalog")
        for root in scan_roots:
            for path in sorted(root.rglob("*")):
                if path.is_dir():
                    continue
                text = path.read_text(encoding="utf-8", errors="ignore")
                self.assertNotIn("@gmail.com", text.lower(), f"Personal email leaked in {path}")
                self.assertNotIn("/home/", text, f"Local Linux home path leaked in {path}")
                self.assertNotIn("/Users/", text, f"Local macOS home path leaked in {path}")
                self.assertNotIn("1.0.0rc1", text, f"Stale 1.0.0rc1 version string in {path}")
                # Guard against private founder hostnames/domains and internal script names
                self.assertNotIn("lozhechkin.me", text.lower(), f"Private domain leaked in {path}")
                self.assertNotIn("agy-us", text.lower(), f"Private hostname leaked in {path}")
                self.assertNotIn("nl-vm", text.lower(), f"Private hostname leaked in {path}")
                if path.suffix.lower() not in {".png", ".webp", ".jpg", ".jpeg", ".gif", ".ico", ".mp4", ".woff", ".woff2"}:
                    self.assertIsNone(
                        re.search(r"\bwp\d{2,}\b", text, re.IGNORECASE),
                        f"Internal work-package ID leaked in {path}",
                    )
                    self.assertIsNone(
                        re.search(r"\bad-\d+\b", text, re.IGNORECASE),
                        f"Internal decision ID leaked in {path}",
                    )
                    self.assertIsNone(
                        re.search(r"\bt-\d{3,}\b", text, re.IGNORECASE),
                        f"Internal task ID leaked in {path}",
                    )
                self.assertNotIn("aiwa-panel", text.lower(), f"Internal daemon name leaked in {path}")
                self.assertNotIn("aiwa-llm-gateway", text.lower(), f"Internal daemon name leaked in {path}")
                self.assertNotIn("aiwa doctor --hints", text, f"Incomplete aiwa doctor --hints (missing --root) in {path}")

    def test_r2_cdn_video_mirrors_present_for_all_locales(self) -> None:
        # All 26 MP4s (ident + 6 locales) are mirrored to Cloudflare R2 (media.aiwa.build/v1/).
        for code in ("en", "ru", "de", "es", "fr", "zh"):
            suffix = "" if code == "en" else f".{code}"
            html_path = (REPO_ROOT / "src" / "index.html") if code == "en" else (REPO_ROOT / "src" / code / "index.html")
            text = html_path.read_text(encoding="utf-8")
            self.assertIn("https://media.aiwa.build/v1/00-logo-ident-16x9.mp4", text)
            for name in ("01-trailer-16x9", "02-quickstart-16x9", "03-llm-router-16x9"):
                self.assertIn(f"https://media.aiwa.build/v1/{name}{suffix}.mp4?v=7", text)


if __name__ == "__main__":
    unittest.main()
