#!/usr/bin/env python3
"""Zero-dependency static site builder & i18n renderer for lozhechkin/aiwa-site.

Renders localized home pages from templates/home.html + i18n/{en,ru,de,zh,es,fr}.json,
generates sitemap.xml with hreflang alternates, copies static assets from src/ into
dist/ (rejecting symlinks, .env, or private keys), and writes a deterministic SHA-256
build-manifest.json compatible with AIWA's preview-before-production static deploy gate.
"""

from __future__ import annotations

import argparse
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import shutil
import stat
from typing import Any


REPO_ROOT = Path(__file__).resolve().parent
SRC_DIR = REPO_ROOT / "src"
DIST_DIR = REPO_ROOT / "dist"
I18N_DIR = REPO_ROOT / "i18n"
TEMPLATES_DIR = REPO_ROOT / "templates"
SITE_ORIGIN = "https://aiwa.build"
LOCALES = ("en", "ru", "de", "zh", "es", "fr")
FORBIDDEN_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".kdbx")
PLACEHOLDER_RE = re.compile(r"\{\{[a-z0-9_]+\}\}")


def _esc(value: str) -> str:
    return escape(value, quote=True)


def load_catalogs(i18n_dir: Path = I18N_DIR) -> dict[str, dict[str, Any]]:
    catalogs: dict[str, dict[str, Any]] = {}
    for code in LOCALES:
        path = i18n_dir / f"{code}.json"
        if not path.is_file():
            raise FileNotFoundError(f"Missing translation catalog: {path}")
        catalogs[code] = json.loads(path.read_text(encoding="utf-8"))
    return catalogs


def render_home_html(
    code: str,
    catalogs: dict[str, dict[str, Any]],
    template: str,
) -> str:
    cat = catalogs[code]
    meta = cat["meta"]
    nav = cat["nav"]
    ui = cat["ui"]
    hero = cat["hero"]
    install = cat["install"]
    demos = cat["demos"]
    arch = cat["arch"]
    why = cat["why"]
    lego = cat["lego"]
    compare = cat["compare"]
    community = cat["community"]
    form = community["form"]
    footer = cat["footer"]

    canonical_url = f"{SITE_ORIGIN}{meta['path']}"

    hreflang_lines = [
        f'  <link rel="alternate" hreflang="{_esc(catalogs[loc]["meta"]["hreflang"])}" '
        f'href="{SITE_ORIGIN}{catalogs[loc]["meta"]["path"]}">'
        for loc in LOCALES
    ]
    hreflang_lines.append(f'  <link rel="alternate" hreflang="x-default" href="{SITE_ORIGIN}/">')

    og_alt_lines = [
        f'  <meta property="og:locale:alternate" content="{_esc(catalogs[loc]["meta"]["og_locale"])}">'
        for loc in LOCALES
        if loc != code
    ]

    lang_switch_lines: list[str] = []
    for loc in LOCALES:
        loc_meta = catalogs[loc]["meta"]
        current_attr = ' aria-current="page"' if loc == code else ""
        lang_switch_lines.append(
            f'          <a href="{_esc(loc_meta["path"])}"{current_attr} '
            f'lang="{_esc(loc_meta["html_lang"])}" hreflang="{_esc(loc_meta["hreflang"])}">'
            f'{_esc(loc_meta["label"])}</a>'
        )

    hero_meta_lines = [f"            <span>{_esc(item)}</span>" for item in hero["meta_strip"]]

    install_tab_blocks: list[str] = []
    for idx, tab in enumerate(install["tabs"]):
        cls = "install-tab is-active" if idx == 0 else "install-tab"
        selected = "true" if idx == 0 else "false"
        install_tab_blocks.append(
            f'          <button class="{cls}" type="button" role="tab" '
            f'aria-selected="{selected}" data-install-tab="{_esc(tab["id"])}">{_esc(tab["label"])}</button>'
        )

    install_step_cards: list[str] = []
    for step in install["steps"]:
        install_step_cards.append(
            f'          <article class="card">\n'
            f'            <div class="card-num">{_esc(step["num"])}</div>\n'
            f'            <h3>{_esc(step["title"])}</h3>\n'
            f'            <p>{step["body_html"]}</p>\n'
            f'          </article>'
        )

    demo_tab_blocks: list[str] = []
    for tab in demos["tabs"]:
        is_default = tab["id"] == "trailer"
        cls = "demo-tab is-active" if is_default else "demo-tab"
        selected = "true" if is_default else "false"
        demo_tab_blocks.append(
            f'          <button class="{cls}" type="button" role="tab" '
            f'aria-selected="{selected}" data-demo-tab="{_esc(tab["id"])}">\n'
            f'            <span class="demo-tab-num">{_esc(tab["num"])}</span>\n'
            f'            <span class="demo-tab-title">{_esc(tab["title"])}</span>\n'
            f'            <span class="demo-tab-sub">{_esc(tab["sub"])}</span>\n'
            f'          </button>'
        )

    arch_blocks: list[str] = []
    for idx, lane in enumerate(arch["lanes"]):
        if idx > 0:
            arch_blocks.append('            <div class="arch-arrow" aria-hidden="true">⇄</div>')
        col_cls = "arch-col arch-col-core" if lane["is_core"] else "arch-col"
        items_html = "\n".join(f"                <li>{item}</li>" for item in lane["items_html"])
        arch_blocks.append(
            f'            <div class="{col_cls}">\n'
            f'              <h3>{_esc(lane["title"])}</h3>\n'
            f'              <ul class="arch-list">\n'
            f'{items_html}\n'
            f'              </ul>\n'
            f'            </div>'
        )

    why_cards: list[str] = []
    for card in why["cards"]:
        why_cards.append(
            f'          <article class="card">\n'
            f'            <div class="card-num">{_esc(card["num"])}</div>\n'
            f'            <h3>{_esc(card["title"])}</h3>\n'
            f'            <p>{card["body_html"]}</p>\n'
            f'          </article>'
        )

    lego_blocks: list[str] = []
    for mod in lego["modules"]:
        checked_attr = " checked" if mod["checked"] else ""
        lego_blocks.append(
            f'            <label class="lego-item">\n'
            f'              <input class="lego-toggle" type="checkbox" value="{_esc(mod["id"])}"{checked_attr}>\n'
            f'              <div class="lego-meta">\n'
            f'                <div class="lego-title"><span>{_esc(mod["title"])}</span>'
            f'<span class="lego-badge">{_esc(mod["badge"])}</span></div>\n'
            f'                <div class="lego-desc">{mod["desc_html"]}</div>\n'
            f'              </div>\n'
            f'            </label>'
        )

    compare_headers = "\n".join(f"                <th>{_esc(h)}</th>" for h in compare["headers"])
    compare_rows: list[str] = []
    for row in compare["rows"]:
        if row["highlight"]:
            first_cell = f'<strong>{_esc(row["name"])}</strong>'
            mem_cell = f'<strong>{_esc(row["memory"])}</strong>'
            sw_cell = f'<strong>{row["switch_html"]}</strong>'
            aud_cell = f'<strong>{_esc(row["audit"])}</strong>'
            fit_cell = f'<strong>{_esc(row["fit"])}</strong>'
        else:
            first_cell = (
                f'<strong>{_esc(row["name"])}</strong><br>'
                f'<span style="color:var(--ink-muted)">{_esc(row["sub"])}</span>'
            )
            mem_cell = _esc(row["memory"])
            sw_cell = row["switch_html"]
            aud_cell = _esc(row["audit"])
            fit_cell = _esc(row["fit"])
        compare_rows.append(
            f'              <tr>\n'
            f'                <td>{first_cell}</td>\n'
            f'                <td>{mem_cell}</td>\n'
            f'                <td>{sw_cell}</td>\n'
            f'                <td>{aud_cell}</td>\n'
            f'                <td>{fit_cell}</td>\n'
            f'              </tr>'
        )

    community_cards: list[str] = []
    for card in community["cards"]:
        community_cards.append(
            f'          <article class="card">\n'
            f'            <div class="card-num">{_esc(card["num"])}</div>\n'
            f'            <h3>{_esc(card["title"])}</h3>\n'
            f'            <p>{card["body_html"]}</p>\n'
            f'            <div class="community-card-foot">\n'
            f'              <a href="{_esc(card["link_url"])}" target="_blank" rel="noopener">{_esc(card["link_text"])}</a>\n'
            f'            </div>\n'
            f'          </article>'
        )

    lego_js_json = json.dumps(lego["js_comments"], ensure_ascii=False, sort_keys=True).replace("</", "<\\/")

    replacements = {
        "html_lang": _esc(meta["html_lang"]),
        "title": _esc(meta["title"]),
        "description": _esc(meta["description"]),
        "canonical_url": _esc(canonical_url),
        "hreflang_links": "\n".join(hreflang_lines),
        "og_locale": _esc(meta["og_locale"]),
        "og_locale_alternates": "\n".join(og_alt_lines),
        "og_title": _esc(meta["og_title"]),
        "og_description": _esc(meta["og_description"]),
        "og_image_alt": _esc(meta["og_image_alt"]),
        "twitter_title": _esc(meta["twitter_title"]),
        "twitter_description": _esc(meta["twitter_description"]),
        "fonts_extra": meta["fonts_extra"],
        "ui_copy": _esc(ui["copy"]),
        "ui_copied": _esc(ui["copied"]),
        "ui_copy_fallback": _esc(ui["copy_fallback"]),
        "ui_cc_on": _esc(ui["cc_on"]),
        "ui_cc_off": _esc(ui["cc_off"]),
        "ui_cc_title": _esc(ui["cc_title"]),
        "locale_code": _esc(code),
        "video_lang_suffix": "" if code == "en" else f".{code}",
        "locale_path": _esc(meta["path"]),
        "brand_aria": _esc(meta["brand_aria"]),
        "brand_sr": _esc(meta["brand_sr"]),
        "brand_tag": _esc(meta["brand_tag"]),
        "nav_aria_label": _esc(nav["aria_label"]),
        "nav_lang_aria_label": _esc(nav["lang_aria_label"]),
        "nav_install": _esc(nav["install"]),
        "nav_demos": _esc(nav["demos"]),
        "nav_lego": _esc(nav["lego"]),
        "nav_community": _esc(nav["community"]),
        "nav_docs": _esc(nav["docs"]),
        "nav_manifesto": _esc(nav["manifesto"]),
        "nav_github": _esc(nav["github"]),
        "nav_theme_dark": _esc(nav["theme_dark"]),
        "nav_theme_light": _esc(nav["theme_light"]),
        "lang_switch_links": "\n".join(lang_switch_lines),
        "hero_eyebrow": _esc(hero["eyebrow"]),
        "hero_h1_line1": _esc(hero["h1_line1"]),
        "hero_h1_line2": _esc(hero["h1_line2"]),
        "hero_lead_html": hero["lead_html"],
        "hero_cta_install": _esc(hero["cta_install"]),
        "hero_cta_demos": _esc(hero["cta_demos"]),
        "hero_cta_lego": _esc(hero["cta_lego"]),
        "hero_cta_docs": _esc(hero["cta_docs"]),
        "hero_meta_strip": "\n".join(hero_meta_lines),
        "hero_term_aria": _esc(hero["term_aria"]),
        "hero_term_bar": _esc(hero["term_bar"]),
        "hero_term_comment_1": _esc(hero["term_comment_1"]),
        "hero_term_comment_2": _esc(hero["term_comment_2"]),
        "install_kicker": _esc(install["kicker"]),
        "install_heading": _esc(install["heading"]),
        "install_lead": _esc(install["lead"]),
        "install_tablist_aria": _esc(install["tablist_aria"]),
        "install_tabs_html": "\n".join(install_tab_blocks),
        "install_cmd_bar_unix": _esc(install["cmd_bar_unix"]),
        "install_cmd_bar_win": _esc(install["cmd_bar_win"]),
        "install_cmd_bar_noinstall": _esc(install["cmd_bar_noinstall"]),
        "install_steps_html": "\n".join(install_step_cards),
        "install_prompt_bar": _esc(install["prompt_bar"]),
        "install_prompt_text": _esc(install["prompt_text"]),
        "demos_kicker": _esc(demos["kicker"]),
        "demos_heading": _esc(demos["heading"]),
        "demos_download_short": _esc(demos["download_short"]),
        "demos_tablist_aria": _esc(demos["tablist_aria"]),
        "demos_tabs_html": "\n".join(demo_tab_blocks),
        "demo_ident_caption_html": demos["panes"]["ident"]["caption_html"],
        "demo_ident_link_square": _esc(demos["panes"]["ident"]["link_square"]),
        "demo_ident_link_wide": _esc(demos["panes"]["ident"]["link_wide"]),
        "demo_trailer_caption_html": demos["panes"]["trailer"]["caption_html"],
        "demo_trailer_link_all": _esc(demos["panes"]["trailer"]["link_all"]),
        "demo_quickstart_caption_html": demos["panes"]["quickstart"]["caption_html"],
        "demo_quickstart_link_guide": _esc(demos["panes"]["quickstart"]["link_guide"]),
        "demo_router_caption_html": demos["panes"]["router"]["caption_html"],
        "demo_router_link_modules": _esc(demos["panes"]["router"]["link_modules"]),
        "arch_kicker": _esc(arch["kicker"]),
        "arch_heading": _esc(arch["heading"]),
        "arch_lanes_html": "\n".join(arch_blocks),
        "why_kicker": _esc(why["kicker"]),
        "why_heading": _esc(why["heading"]),
        "why_cta_manifesto": _esc(why["cta_manifesto"]),
        "why_cards_html": "\n".join(why_cards),
        "lego_kicker": _esc(lego["kicker"]),
        "lego_heading": _esc(lego["heading"]),
        "lego_group_aria": _esc(lego["group_aria"]),
        "lego_core_title": _esc(lego["core"]["title"]),
        "lego_core_badge": _esc(lego["core"]["badge"]),
        "lego_core_desc_html": lego["core"]["desc_html"],
        "lego_modules_html": "\n".join(lego_blocks),
        "lego_commands_bar": _esc(lego["commands_bar"]),
        "lego_tree_bar": _esc(lego["tree_bar"]),
        "compare_kicker": _esc(compare["kicker"]),
        "compare_heading": _esc(compare["heading"]),
        "compare_headers_html": compare_headers,
        "compare_rows_html": "\n".join(compare_rows),
        "community_kicker": _esc(community["kicker"]),
        "community_heading": _esc(community["heading"]),
        "community_cta_discussions": _esc(community["cta_discussions"]),
        "community_cards_html": "\n".join(community_cards),
        "form_aria_label": _esc(form["aria_label"]),
        "form_heading": _esc(form["heading"]),
        "form_kind_label": _esc(form["kind_label"]),
        "form_opt_idea": _esc(form["options"]["idea"]),
        "form_opt_feature": _esc(form["options"]["feature"]),
        "form_opt_bug": _esc(form["options"]["bug"]),
        "form_opt_question": _esc(form["options"]["question"]),
        "form_title_label": _esc(form["title_label"]),
        "form_title_placeholder": _esc(form["title_placeholder"]),
        "form_body_label": _esc(form["body_label"]),
        "form_body_placeholder": _esc(form["body_placeholder"]),
        "form_note": _esc(form["note"]),
        "form_submit": _esc(form["submit"]),
        "footer_copy_html": footer["copy_html"],
        "footer_core_repo": _esc(footer["core_repo"]),
        "footer_site_source": _esc(footer["site_source"]),
        "footer_docs": _esc(footer["docs"]),
        "footer_manifesto": _esc(footer["manifesto"]),
        "lego_js_json": lego_js_json,
    }

    rendered = template
    for key, val in replacements.items():
        rendered = rendered.replace("{{" + key + "}}", val)

    leftover = PLACEHOLDER_RE.findall(rendered)
    if leftover:
        raise ValueError(f"Unreplaced template placeholders in locale {code!r}: {sorted(set(leftover))}")
    return rendered


def render_sitemap_xml(catalogs: dict[str, dict[str, Any]]) -> str:
    alt_links = [
        f'    <xhtml:link rel="alternate" hreflang="{_esc(catalogs[loc]["meta"]["hreflang"])}" '
        f'href="{SITE_ORIGIN}{catalogs[loc]["meta"]["path"]}"/>'
        for loc in LOCALES
    ]
    alt_links.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE_ORIGIN}/"/>')
    alt_block = "\n".join(alt_links)

    url_entries: list[str] = []
    for loc in LOCALES:
        path = catalogs[loc]["meta"]["path"]
        priority = "1.0" if loc == "en" else "0.9"
        url_entries.append(
            f"  <url>\n"
            f"    <loc>{SITE_ORIGIN}{path}</loc>\n"
            f"{alt_block}\n"
            f"    <changefreq>weekly</changefreq>\n"
            f"    <priority>{priority}</priority>\n"
            f"  </url>"
        )

    for rel_path, freq, priority in (
        ("/docs/", "weekly", "0.9"),
        ("/manifesto/", "monthly", "0.8"),
    ):
        url_entries.append(
            f"  <url>\n"
            f"    <loc>{SITE_ORIGIN}{rel_path}</loc>\n"
            f"    <changefreq>{freq}</changefreq>\n"
            f"    <priority>{priority}</priority>\n"
            f"  </url>"
        )

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(url_entries)
        + "\n</urlset>\n"
    )


def render_generated_files(
    i18n_dir: Path = I18N_DIR,
    templates_dir: Path = TEMPLATES_DIR,
) -> dict[str, bytes]:
    template_path = templates_dir / "home.html"
    if not template_path.is_file():
        raise FileNotFoundError(f"Missing home template: {template_path}")
    template = template_path.read_text(encoding="utf-8")
    catalogs = load_catalogs(i18n_dir)

    generated: dict[str, bytes] = {}
    for code in LOCALES:
        rel_path = "index.html" if code == "en" else f"{code}/index.html"
        generated[rel_path] = render_home_html(code, catalogs, template).encode("utf-8")
    generated["sitemap.xml"] = render_sitemap_xml(catalogs).encode("utf-8")
    return generated


def sync_src(
    src: Path = SRC_DIR,
    i18n_dir: Path = I18N_DIR,
    templates_dir: Path = TEMPLATES_DIR,
) -> list[str]:
    generated = render_generated_files(i18n_dir=i18n_dir, templates_dir=templates_dir)
    written: list[str] = []
    for rel, data in sorted(generated.items()):
        target = src / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        written.append(rel)
    return written


def check_src_sync(
    src: Path = SRC_DIR,
    i18n_dir: Path = I18N_DIR,
    templates_dir: Path = TEMPLATES_DIR,
) -> list[str]:
    generated = render_generated_files(i18n_dir=i18n_dir, templates_dir=templates_dir)
    drifted: list[str] = []
    for rel, expected in sorted(generated.items()):
        target = src / rel
        if not target.is_file() or target.read_bytes() != expected:
            drifted.append(rel)
    return drifted


def build_site(
    src: Path = SRC_DIR,
    dist: Path = DIST_DIR,
    i18n_dir: Path = I18N_DIR,
    templates_dir: Path = TEMPLATES_DIR,
) -> dict[str, object]:
    if not src.is_dir():
        raise FileNotFoundError(f"Source directory missing: {src}")
    if dist.exists():
        shutil.rmtree(dist)
    dist.mkdir(parents=True, exist_ok=True)

    file_bytes: dict[str, bytes] = {}
    for path in sorted(src.rglob("*")):
        st = os.lstat(path)
        if stat.S_ISLNK(st.st_mode):
            raise ValueError(f"Refusing symlink in site source: {path}")
        if path.is_dir():
            continue
        name = path.name
        if name == ".env" or name.startswith(".env.") or name.endswith(FORBIDDEN_SUFFIXES):
            raise ValueError(f"Forbidden secret-like file in site source: {path}")
        rel = path.relative_to(src).as_posix()
        file_bytes[rel] = path.read_bytes()

    if i18n_dir.is_dir() and templates_dir.is_dir():
        generated = render_generated_files(i18n_dir=i18n_dir, templates_dir=templates_dir)
        file_bytes.update(generated)

    manifest_files: dict[str, dict[str, object]] = {}
    for rel in sorted(file_bytes):
        data = file_bytes[rel]
        target = dist / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        manifest_files[rel] = {
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }

    if "index.html" not in manifest_files:
        raise ValueError("Built site must contain index.html")

    digest_input = "\n".join(f"{k}:{v['sha256']}" for k, v in sorted(manifest_files.items())).encode("utf-8")
    build_digest = hashlib.sha256(digest_input).hexdigest()
    manifest = {
        "schema": "aiwa-site-build-v1",
        "fileCount": len(manifest_files),
        "buildDigest": build_digest,
        "files": manifest_files,
    }
    (dist / "build-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build lozhechkin/aiwa-site static bundle.")
    parser.add_argument(
        "--sync-src",
        action="store_true",
        help="Render localized pages and sitemap.xml into src/ before building dist/.",
    )
    parser.add_argument(
        "--check-sync",
        action="store_true",
        help="Exit non-zero if generated files in src/ drift from templates/ + i18n/.",
    )
    args = parser.parse_args(argv)

    if args.sync_src:
        written = sync_src()
        print(f"Synced src/: {', '.join(written)}")
    if args.check_sync:
        drifted = check_src_sync()
        if drifted:
            print(f"ERROR: src/ is out of sync with i18n/ + templates/: {', '.join(drifted)}")
            return 1
    manifest = build_site()
    print(f"Built dist/: {manifest['fileCount']} files, digest={manifest['buildDigest']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
