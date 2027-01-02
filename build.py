#!/usr/bin/env python3
"""Zero-dependency static site builder & i18n renderer for lozhechkin/aiwa-site.

Renders all 30 localized pages (6 locales x 5 page kinds: home, docs, manifesto, agent, founder)
from templates/{home,docs,manifesto,agent,founder}.html + i18n/{code}.json + i18n/pages/{code}.json
+ i18n/platform/{code}.json + catalog/modules.json, generates sitemap.xml with per-page hreflang
alternates, copies catalog/modules.json into src/catalog/modules.json and static assets (including
llms.txt, llms-full.txt, install-prompt.txt) from src/ into dist/ (rejecting symlinks, .env, or
private keys), and writes a deterministic SHA-256 build-manifest.json compatible with AIWA's
preview-before-production static deploy gate.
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
CATALOG_PATH = REPO_ROOT / "catalog" / "modules.json"
SITE_ORIGIN = "https://aiwa.build"
LOCALES = ("en", "ru", "de", "zh", "es", "fr")
PAGE_KINDS = ("home", "modules", "docs", "faq", "manifesto", "agent", "founder", "privacy")
FORBIDDEN_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".kdbx")
PLACEHOLDER_RE = re.compile(r"\{\{[a-z0-9_]+\}\}")
BACKTICK_RE = re.compile(r"`([^`]+)`")


def _esc(value: str) -> str:
    return escape(value, quote=True)


def _format_backticks(value: str) -> str:
    return BACKTICK_RE.sub(r"<code>\1</code>", _esc(value))


def page_url_path(code: str, kind: str) -> str:
    if kind == "home":
        return "/" if code == "en" else f"/{code}/"
    if code == "en":
        return f"/{kind}/"
    return f"/{code}/{kind}/"


def page_rel_file(code: str, kind: str) -> str:
    if kind == "home":
        return "index.html" if code == "en" else f"{code}/index.html"
    if code == "en":
        return f"{kind}/index.html"
    return f"{code}/{kind}/index.html"


def load_catalogs(i18n_dir: Path = I18N_DIR) -> dict[str, dict[str, Any]]:
    catalogs: dict[str, dict[str, Any]] = {}
    for code in LOCALES:
        path = i18n_dir / f"{code}.json"
        if not path.is_file():
            raise FileNotFoundError(f"Missing translation catalog: {path}")
        catalogs[code] = json.loads(path.read_text(encoding="utf-8"))
    return catalogs


def load_page_catalogs(i18n_dir: Path = I18N_DIR) -> dict[str, dict[str, Any]]:
    pages_dir = i18n_dir / "pages"
    catalogs: dict[str, dict[str, Any]] = {}
    for code in LOCALES:
        path = pages_dir / f"{code}.json"
        if not path.is_file():
            raise FileNotFoundError(f"Missing subpage translation catalog: {path}")
        catalogs[code] = json.loads(path.read_text(encoding="utf-8"))
    return catalogs


def load_platform_catalogs(i18n_dir: Path = I18N_DIR) -> dict[str, dict[str, Any]]:
    platform_dir = i18n_dir / "platform"
    catalogs: dict[str, dict[str, Any]] = {}
    for code in LOCALES:
        path = platform_dir / f"{code}.json"
        if not path.is_file():
            raise FileNotFoundError(f"Missing platform translation catalog: {path}")
        catalogs[code] = json.loads(path.read_text(encoding="utf-8"))
    return catalogs


def load_modules_catalog(catalog_path: Path = CATALOG_PATH) -> dict[str, Any]:
    if not catalog_path.is_file():
        raise FileNotFoundError(f"Missing modules catalog: {catalog_path}")
    return json.loads(catalog_path.read_text(encoding="utf-8"))


def _apply_template(template: str, replacements: dict[str, str], label: str) -> str:
    rendered = template
    for key, val in replacements.items():
        rendered = rendered.replace("{{" + key + "}}", val)
    leftover = PLACEHOLDER_RE.findall(rendered)
    if leftover:
        raise ValueError(f"Unreplaced template placeholders in {label}: {sorted(set(leftover))}")
    return rendered


def _asset_version(src_dir: Path, rel_path: str) -> str:
    target = src_dir / rel_path
    if not target.is_file():
        return "0"
    return hashlib.sha256(target.read_bytes()).hexdigest()[:8]


def _common_replacements(
    code: str,
    kind: str,
    catalogs: dict[str, dict[str, Any]],
    *,
    title: str,
    description: str,
    brand_tag: str,
    css_ver: str,
    js_ver: str,
) -> dict[str, str]:
    cat = catalogs[code]
    meta = cat["meta"]
    nav = cat["nav"]
    ui = cat["ui"]
    footer = cat["footer"]

    current_path = page_url_path(code, kind)
    canonical_url = f"{SITE_ORIGIN}{current_path}"
    default_url = f"{SITE_ORIGIN}{page_url_path('en', kind)}"

    hreflang_lines = [
        f'  <link rel="alternate" hreflang="{_esc(catalogs[loc]["meta"]["hreflang"])}" '
        f'href="{SITE_ORIGIN}{page_url_path(loc, kind)}">'
        for loc in LOCALES
    ]
    hreflang_lines.append(f'  <link rel="alternate" hreflang="x-default" href="{default_url}">')

    og_alt_lines = [
        f'  <meta property="og:locale:alternate" content="{_esc(catalogs[loc]["meta"]["og_locale"])}">'
        for loc in LOCALES
        if loc != code
    ]

    lang_switch_lines: list[str] = []
    for loc in LOCALES:
        loc_meta = catalogs[loc]["meta"]
        loc_href = page_url_path(loc, kind)
        current_attr = ' aria-current="page"' if loc == code else ""
        lang_switch_lines.append(
            f'          <a href="{_esc(loc_href)}"{current_attr} '
            f'lang="{_esc(loc_meta["html_lang"])}" hreflang="{_esc(loc_meta["hreflang"])}">'
            f'{_esc(loc_meta["label"])}</a>'
        )

    return {
        "html_lang": _esc(meta["html_lang"]),
        "title": _esc(title),
        "description": _esc(description),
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
        "css_ver": css_ver,
        "js_ver": js_ver,
        "ui_copy": _esc(ui["copy"]),
        "ui_share_link": _esc(ui["share_link"]),
        "ui_copied": _esc(ui["copied"]),
        "ui_copy_fallback": _esc(ui["copy_fallback"]),
        "ui_cc_on": _esc(ui["cc_on"]),
        "ui_cc_off": _esc(ui["cc_off"]),
        "ui_cc_title": _esc(ui["cc_title"]),
        "locale_code": _esc(code),
        "video_lang_suffix": "" if code == "en" else f".{code}",
        "locale_path": _esc(page_url_path(code, "home")),
        "modules_path": _esc(page_url_path(code, "modules")),
        "docs_path": _esc(page_url_path(code, "docs")),
        "faq_path": _esc(page_url_path(code, "faq")),
        "manifesto_path": _esc(page_url_path(code, "manifesto")),
        "agent_path": _esc(page_url_path(code, "agent")),
        "founder_path": _esc(page_url_path(code, "founder")),
        "privacy_path": _esc(page_url_path(code, "privacy")),
        "brand_aria": _esc(meta["brand_aria"]),
        "brand_sr": _esc(meta["brand_sr"]),
        "brand_tag": _esc(brand_tag),
        "nav_aria_label": _esc(nav["aria_label"]),
        "nav_lang_aria_label": _esc(nav["lang_aria_label"]),
        "nav_menu_open": _esc(nav["menu_open"]),
        "nav_menu_close": _esc(nav["menu_close"]),
        "nav_scenarios": _esc(nav["scenarios"]),
        "nav_install": _esc(nav["install"]),
        "nav_demos": _esc(nav["demos"]),
        "nav_lego": _esc(nav["lego"]),
        "nav_roadmap": _esc(nav["roadmap"]),
        "nav_founder": _esc(nav["founder"]),
        "nav_community": _esc(nav["community"]),
        "nav_docs": _esc(nav["docs"]),
        "nav_modules": _esc(nav["modules"]),
        "nav_faq": _esc(nav["faq"]),
        "nav_manifesto": _esc(nav["manifesto"]),
        "nav_agent": _esc(nav["agent"]),
        "nav_github": _esc(nav["github"]),
        "nav_theme_dark": _esc(nav["theme_dark"]),
        "nav_theme_light": _esc(nav["theme_light"]),
        "lang_switch_links": "\n".join(lang_switch_lines),
        "footer_copy_html": footer["copy_html"],
        "footer_core_repo": _esc(footer["core_repo"]),
        "footer_site_source": _esc(footer["site_source"]),
        "footer_docs": _esc(footer["docs"]),
        "footer_manifesto": _esc(footer["manifesto"]),
        "footer_privacy": _esc(footer["privacy"]),
    }


def render_home_html(
    code: str,
    catalogs: dict[str, dict[str, Any]],
    page_catalogs: dict[str, dict[str, Any]],
    platform_catalogs: dict[str, dict[str, Any]],
    modules_catalog: dict[str, Any],
    template: str,
    css_ver: str = "0",
    js_ver: str = "0",
) -> str:
    cat = catalogs[code]
    pages_mod = page_catalogs[code]["modules"]
    plat = platform_catalogs[code]
    meta = cat["meta"]
    hero_old = cat["hero"]
    hero = plat["hero"]
    install = cat["install"]
    demos = cat["demos"]
    compare = cat["compare"]
    community = cat["community"]
    form = community["form"]
    scenarios_sec = plat["scenarios_section"]
    roadmap_sec = plat["roadmap_section"]
    founder_teaser = plat["founder_teaser"]
    ui = cat["ui"]
    modules_path = page_url_path(code, "modules")

    # Index catalog metadata
    modules_by_id = {m["id"]: m for m in modules_catalog["modules"]}
    presets_by_id = {p["id"]: p for p in modules_catalog["presets"]}
    scenarios_meta_by_id = {s["id"]: s for s in modules_catalog["scenarios"]}
    mod_copy = roadmap_sec["module_copy"]

    def _mod_name(mod_id: str) -> str:
        if mod_id in mod_copy and mod_copy[mod_id].get("name"):
            return mod_copy[mod_id]["name"]
        return modules_by_id[mod_id]["name"]

    # Hero meta strip & 4-step interactive walkthrough
    hero_meta_lines = [f"            <span>{_esc(item)}</span>" for item in hero["meta_strip"]]

    wt_tabs: list[str] = []
    wt_panes: list[str] = []
    for idx, step in enumerate(hero["walkthrough_steps"]):
        is_active = idx == 0
        tab_cls = "wt-tab is-active" if is_active else "wt-tab"
        pane_cls = "wt-pane is-active" if is_active else "wt-pane"
        sel = "true" if is_active else "false"
        hidden_attr = "" if is_active else " hidden"
        pre_id = f"hero-wt-code-{idx}"
        wt_tabs.append(
            f'            <button class="{tab_cls}" type="button" role="tab" '
            f'aria-selected="{sel}" data-wt-step="{idx}">\n'
            f'              <span class="wt-tab-num">{_esc(step["num"])}</span>\n'
            f'              <span class="wt-tab-label">{_esc(step["title"])}</span>\n'
            f'            </button>'
        )
        copy_btn = (
            f'<button class="copy-btn" type="button" data-copy-target="{pre_id}">{_esc(ui["copy"])}</button>'
            if step["copyable"]
            else ""
        )
        wt_panes.append(
            f'            <div class="{pane_cls}" data-wt-pane="{idx}"{hidden_attr}>\n'
            f'              <div class="wt-caption">{_esc(step["caption"])}</div>\n'
            f'              <div class="term">\n'
            f'                <div class="term-bar">\n'
            f'                  <span>{_esc(step["num"])} · {_esc(step["title"])} — {_esc(step["badge"])}</span>\n'
            f'                  {copy_btn}\n'
            f'                </div>\n'
            f'                <pre id="{pre_id}">{_esc(step["code"])}</pre>\n'
            f'              </div>\n'
            f'            </div>'
        )

    # 8 User Scenarios ("What do you want to do?") split into Core (01-04) & Optional Extensions (05-08)
    scenario_cards_core: list[str] = []
    scenario_cards_ext: list[str] = []
    scenario_panes: list[str] = []
    for idx, sc in enumerate(scenarios_sec["items"]):
        sc_id = sc["id"]
        sc_meta = scenarios_meta_by_id[sc_id]
        is_active = idx == 0
        btn_cls = "scenario-card is-active" if is_active else "scenario-card"
        pane_cls = "scenario-pane is-active" if is_active else "scenario-pane"
        sel = "true" if is_active else "false"
        hidden_attr = "" if is_active else " hidden"
        st_key = sc["status"]
        st_label = scenarios_sec["status_labels"][st_key]
        st_cls = f"status-pill status-{st_key}"
        founder_pill = (
            f'<span class="badge-founder">{_esc(scenarios_sec["founder_badge"])}</span>'
            if sc.get("founder_running")
            else ""
        )

        card_html = (
            f'              <button class="{btn_cls}" type="button" role="tab" '
            f'aria-selected="{sel}" data-scenario-btn="{_esc(sc_id)}">\n'
            f'                <div class="scenario-card-top">\n'
            f'                  <span class="card-num">{_esc(sc["num"])}</span>\n'
            f'                  <span class="{st_cls}">{_esc(st_label)}</span>\n'
            f'                </div>\n'
            f'                <div class="scenario-card-title">{_esc(sc["title"])}</div>\n'
            f'                <div class="scenario-card-short">{_esc(sc["short"])}</div>\n'
            f'              </button>'
        )
        if idx < 4:
            scenario_cards_core.append(card_html)
        else:
            scenario_cards_ext.append(card_html)

        cur_chips = "".join(
            f'<span class="mod-chip mod-chip-live">{_esc(_mod_name(mid))}</span>'
            for mid in sc_meta["modules"]
        )
        up_chips = "".join(
            f'<span class="mod-chip mod-chip-next">{_esc(_mod_name(mid))}</span>'
            for mid in sc_meta["upcoming_modules"]
        )
        up_block = (
            f'              <div class="scenario-meta-row">\n'
            f'                <span class="scenario-meta-lbl">{_esc(scenarios_sec["lbl_upcoming"])}</span>\n'
            f'                <div class="chip-row">{up_chips}</div>\n'
            f'              </div>\n'
            if up_chips
            else ""
        )
        prompt_id = f"scenario-prompt-{sc_id}"
        preset_id = sc_meta["preset_id"]
        scenario_panes.append(
            f'          <article class="{pane_cls}" data-scenario-pane="{_esc(sc_id)}"{hidden_attr}>\n'
            f'            <div class="scenario-pane-head">\n'
            f'              <div>\n'
            f'                <div class="scenario-badges">\n'
            f'                  <span class="{st_cls}">{_esc(st_label)}</span>\n'
            f'                  {founder_pill}\n'
            f'                  <span class="badge-meta">{_esc(sc["difficulty"])} · {_esc(sc["setup_time"])}</span>\n'
            f'                </div>\n'
            f'                <h3>{_esc(sc["num"])}. {_esc(sc["title"])}</h3>\n'
            f'              </div>\n'
            f'              <div class="scenario-head-actions">\n'
            f'                <a class="btn btn-primary" href="{_esc(modules_path)}?preset={_esc(preset_id)}#lego">{_esc(scenarios_sec["lbl_open_builder"])}</a>\n'
            f'                <a class="btn btn-secondary" href="{_esc(modules_path)}#roadmap">{_esc(scenarios_sec["lbl_view_roadmap"])}</a>\n'
            f'              </div>\n'
            f'            </div>\n'
            f'            <div class="scenario-pane-grid">\n'
            f'              <div class="scenario-copy">\n'
            f'                <div class="scenario-meta-row">\n'
            f'                  <span class="scenario-meta-lbl">{_esc(scenarios_sec["lbl_problem"])}</span>\n'
            f'                  <p>{_format_backticks(sc["problem"])}</p>\n'
            f'                </div>\n'
            f'                <div class="scenario-meta-row">\n'
            f'                  <span class="scenario-meta-lbl">{_esc(scenarios_sec["lbl_outcome"])}</span>\n'
            f'                  <p>{_format_backticks(sc["outcome"])}</p>\n'
            f'                </div>\n'
            f'                <div class="scenario-meta-row">\n'
            f'                  <span class="scenario-meta-lbl">{_esc(scenarios_sec["lbl_modules"])}</span>\n'
            f'                  <div class="chip-row">{cur_chips}</div>\n'
            f'                </div>\n'
            f'{up_block}'
            f'                <div class="scenario-meta-row">\n'
            f'                  <span class="scenario-meta-lbl">{_esc(scenarios_sec["lbl_prereqs"])}</span>\n'
            f'                  <p>{_format_backticks(sc["prereqs"])}</p>\n'
            f'                </div>\n'
            f'              </div>\n'
            f'              <div class="scenario-code-col">\n'
            f'                <div class="term">\n'
            f'                  <div class="term-bar"><span>{_esc(scenarios_sec["lbl_example"])}</span></div>\n'
            f'                  <pre>{_esc(sc["example"])}</pre>\n'
            f'                </div>\n'
            f'                <div class="term">\n'
            f'                  <div class="term-bar">\n'
            f'                    <span>{_esc(scenarios_sec["lbl_prompt"])}</span>\n'
            f'                    <button class="copy-btn" type="button" data-copy-target="{_esc(prompt_id)}">{_esc(ui["copy"])}</button>\n'
            f'                  </div>\n'
            f'                  <pre id="{_esc(prompt_id)}" class="install-prompt-pre">{_esc(sc["prompt"])}</pre>\n'
            f'                </div>\n'
            f'              </div>\n'
            f'            </div>\n'
            f'          </article>'
        )

    # Install tabs & steps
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

    # Demo tabs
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

    # Comparison table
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

    # Community cards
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

    replacements = _common_replacements(
        code,
        "home",
        catalogs,
        title=meta["title"],
        description=meta["description"],
        brand_tag=meta["brand_tag"],
        css_ver=css_ver,
        js_ver=js_ver,
    )
    replacements.update({
        "hero_eyebrow": _esc(hero["eyebrow"]),
        "hero_h1_line1": _esc(hero["h1_line1"]),
        "hero_h1_line2": _esc(hero["h1_line2"]),
        "hero_subhook": _esc(hero["subhook"]),
        "hero_lead_html": hero["lead_html"],
        "hero_cta_try": _esc(hero["cta_try"]),
        "hero_cta_explore": _esc(hero["cta_explore"]),
        "hero_cta_docs": _esc(hero_old["cta_docs"]),
        "hero_meta_strip": "\n".join(hero_meta_lines),
        "hero_walkthrough_title": _esc(hero["walkthrough_title"]),
        "hero_walkthrough_play": _esc(hero["walkthrough_play"]),
        "hero_walkthrough_pause": _esc(hero["walkthrough_pause"]),
        "hero_walkthrough_note": _esc(hero["walkthrough_note"]),
        "hero_wt_tabs_html": "\n".join(wt_tabs),
        "hero_wt_panes_html": "\n".join(wt_panes),
        "scenarios_kicker": _esc(scenarios_sec["kicker"]),
        "scenarios_heading": _esc(scenarios_sec["heading"]),
        "scenarios_lead": _esc(scenarios_sec["lead"]),
        "scenarios_group_core_title": _esc(scenarios_sec["group_core_title"]),
        "scenarios_group_core_sub": _esc(scenarios_sec["group_core_sub"]),
        "scenarios_group_ext_title": _esc(scenarios_sec["group_ext_title"]),
        "scenarios_group_ext_sub": _esc(scenarios_sec["group_ext_sub"]),
        "scenario_cards_core_html": "\n".join(scenario_cards_core),
        "scenario_cards_ext_html": "\n".join(scenario_cards_ext),
        "scenario_panes_html": "\n".join(scenario_panes),
        "install_kicker": _esc(install["kicker"]),
        "install_heading": _esc(install["heading"]),
        "install_lead": _esc(install["lead"]),
        "install_tablist_aria": _esc(install["tablist_aria"]),
        "install_tabs_html": "\n".join(install_tab_blocks),
        "install_cmd_bar_agent": _esc(install["cmd_bar_agent"]),
        "install_agent_prompt_short": _esc(install["agent_prompt_short"]),
        "install_agent_builder_link": _esc(install["agent_builder_link"]),
        "install_cmd_bar_unix": _esc(install["cmd_bar_unix"]),
        "install_cmd_bar_win": _esc(install["cmd_bar_win"]),
        "install_cmd_bar_noinstall": _esc(install["cmd_bar_noinstall"]),
        "install_steps_html": "\n".join(install_step_cards),
        "install_prompt_bar": _esc(install["prompt_bar"]),
        "install_prompt_text": _esc(install["prompt_text"]),
        "modules_teaser_kicker": _esc(pages_mod["teaser_kicker"]),
        "cli_version": _esc(modules_catalog.get("cli_version", "1.3.0")),
        "cli_tag": _esc(modules_catalog.get("cli_tag", "v1.3.0")),
        "optional_module_count": str(len([m for m in modules_catalog.get("modules", []) if m.get("horizon") == "available_today" and m.get("id") not in ("aiwa-core", "aiwa-eval")])),
        "install_tracks_html": install.get("tracks_html", ""),
        "modules_teaser_heading": _esc(pages_mod["teaser_heading"].replace("{module_count}", str(len([m for m in modules_catalog.get("modules", []) if m.get("horizon") == "available_today" and m.get("id") not in ("aiwa-core", "aiwa-eval")])))),
        "modules_teaser_body": _esc(pages_mod["teaser_body"].replace("{module_count}", str(len([m for m in modules_catalog.get("modules", []) if m.get("horizon") == "available_today" and m.get("id") not in ("aiwa-core", "aiwa-eval")])))),
        "modules_teaser_cta": _esc(pages_mod["teaser_cta"]),
        "modules_teaser_roadmap_cta": _esc(pages_mod["teaser_roadmap_cta"]),
        "founder_teaser_kicker": _esc(founder_teaser["kicker"]),
        "founder_teaser_heading": _esc(founder_teaser["heading"]),
        "founder_teaser_body": _esc(founder_teaser["body"]),
        "founder_teaser_cta": _esc(founder_teaser["cta"]),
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
        "compare_kicker": _esc(compare["kicker"]),
        "compare_heading": _esc(compare["heading"]),
        "compare_headers_html": compare_headers,
        "compare_rows_html": "\n".join(compare_rows),
        "compare_ritual_html": compare["ritual_html"],
        "compare_ecosystem_html": (
            f'{compare["ecosystem_html"]} '
            f'<a href="{_esc(page_url_path(code, "faq"))}#vs-ecosystem">'
            f'{_esc(compare["ecosystem_link_label"])} →</a>'
        ),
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
    })

    return _apply_template(template, replacements, f"home:{code}")


def render_modules_html(
    code: str,
    catalogs: dict[str, dict[str, Any]],
    page_catalogs: dict[str, dict[str, Any]],
    platform_catalogs: dict[str, dict[str, Any]],
    modules_catalog: dict[str, Any],
    template: str,
    css_ver: str = "0",
    js_ver: str = "0",
) -> str:
    cat = catalogs[code]
    pages_mod = page_catalogs[code]["modules"]
    plat = platform_catalogs[code]
    lego = cat["lego"]
    builder_sec = plat["builder_section"]
    roadmap_sec = plat["roadmap_section"]
    founder_path = page_url_path(code, "founder")

    modules_by_id = {m["id"]: m for m in modules_catalog["modules"]}
    presets_by_id = {p["id"]: p for p in modules_catalog["presets"]}
    mod_copy = roadmap_sec["module_copy"]

    def _mod_name(mod_id: str) -> str:
        if mod_id in mod_copy and mod_copy[mod_id].get("name"):
            return mod_copy[mod_id]["name"]
        return modules_by_id[mod_id]["name"]

    preset_cards: list[str] = []
    preset_js_map: dict[str, dict[str, Any]] = {}
    for idx, pr in enumerate(builder_sec["presets"]):
        pr_id = pr["id"]
        pr_meta = presets_by_id[pr_id]
        is_active = idx == 0
        cls = "preset-card is-active" if is_active else "preset-card"
        opt_mods = [m for m in pr_meta["modules"] if m != "aiwa-core"]
        upcoming_names = [_mod_name(m) for m in pr_meta["upcoming_modules"]]
        preset_js_map[pr_id] = {
            "name": pr["name"],
            "modules": opt_mods,
            "upcoming": upcoming_names,
            "status": pr_meta["status"],
        }
        chips_html = "".join(
            f'<span class="mod-chip mod-chip-live">{_esc(_mod_name(m))}</span>'
            for m in pr_meta["modules"]
        )
        upcoming_html = (
            f'<div class="preset-upcoming">{_esc(builder_sec["upcoming_prefix"])} '
            + ", ".join(_esc(n) for n in upcoming_names)
            + "</div>"
            if upcoming_names
            else ""
        )
        preset_cards.append(
            f'              <button class="{cls}" type="button" data-preset-id="{_esc(pr_id)}">\n'
            f'                <div class="preset-head">\n'
            f'                  <span class="preset-name">{_esc(pr["name"])}</span>\n'
            f'                  <span class="lego-badge">{_esc(pr["badge"])}</span>\n'
            f'                </div>\n'
            f'                <div class="preset-summary">{_format_backticks(pr["summary"])}</div>\n'
            f'                <div class="chip-row">{chips_html}</div>\n'
            f'                {upcoming_html}\n'
            f'              </button>'
        )

    lego_blocks: list[str] = []
    for mod in lego["modules"]:
        checked_attr = " checked" if mod["checked"] else ""
        lego_blocks.append(
            f'              <label class="lego-item">\n'
            f'                <input class="lego-toggle" type="checkbox" value="{_esc(mod["id"])}"{checked_attr}>\n'
            f'                <div class="lego-meta">\n'
            f'                  <div class="lego-title"><span>{_esc(mod["title"])}</span>'
            f'<span class="lego-badge">{_esc(mod["badge"])}</span></div>\n'
            f'                  <div class="lego-desc">{mod["desc_html"]}</div>\n'
            f'                </div>\n'
            f'              </label>'
        )

    roadmap_cards: list[str] = []
    for m in modules_catalog["modules"]:
        mid = m["id"]
        mc = mod_copy[mid]
        horizon = m["horizon"]
        status = m["status"]
        maturity = m["maturity"]
        founder_running = bool(m["running_in_founder_workspace"])
        status_label = roadmap_sec["status_badges"][status]
        maturity_label = roadmap_sec["maturity_badges"][maturity]
        deps_text = (
            ", ".join(_mod_name(d) for d in m["dependencies"])
            if m["dependencies"]
            else roadmap_sec["none_deps"]
        )
        founder_badge_html = (
            f'<span class="badge-founder">{_esc(roadmap_sec["founder_badge"])}</span>'
            if founder_running
            else ""
        )
        founder_link_html = (
            f'<a href="{_esc(founder_path)}#{_esc(m["founder_section_anchor"])}">{_esc(roadmap_sec["lbl_founder_link"])}</a>'
            if m.get("founder_section_anchor")
            else ""
        )
        roadmap_cards.append(
            f'          <details class="roadmap-card roadmap-accordion" data-horizon="{_esc(horizon)}" data-founder="{"true" if founder_running else "false"}" id="mod-{_esc(mid)}">\n'
            f'            <summary class="roadmap-summary-row">\n'
            f'              <div class="roadmap-summary-main">\n'
            f'                <div class="roadmap-badges">\n'
            f'                  <span class="status-pill status-{_esc(status)}">{_esc(status_label)}</span>\n'
            f'                  <span class="badge-meta">{_esc(maturity_label)}</span>\n'
            f'                  {founder_badge_html}\n'
            f'                </div>\n'
            f'                <h3>{_esc(mc["name"])}</h3>\n'
            f'                <p class="roadmap-summary">{_format_backticks(mc["summary"])}</p>\n'
            f'              </div>\n'
            f'            </summary>\n'
            f'            <div class="roadmap-details-body">\n'
            f'              <dl class="roadmap-dl">\n'
            f'                <div><dt>{_esc(roadmap_sec["lbl_problem"])}</dt><dd>{_format_backticks(mc["user_problem"])}</dd></div>\n'
            f'                <div><dt>{_esc(roadmap_sec["lbl_outcome"])}</dt><dd>{_format_backticks(mc["demonstrable_outcome"])}</dd></div>\n'
            f'                <div><dt>{_esc(roadmap_sec["lbl_deps"])}</dt><dd>{_esc(deps_text)}</dd></div>\n'
            f'                <div><dt>{_esc(roadmap_sec["lbl_runtime"])}</dt><dd>{_format_backticks(m["runtime_requirements"])}</dd></div>\n'
            f'              </dl>\n'
            f'              <div class="roadmap-founder-note">{_format_backticks(mc["founder_notes"])}</div>\n'
            f'              <div class="roadmap-foot">\n'
            f'                <div class="roadmap-links">\n'
            f'                  <a href="{_esc(m["code_url"])}" target="_blank" rel="noopener">{_esc(roadmap_sec["lbl_code"])}</a>\n'
            f'                  {founder_link_html}\n'
            f'                  <a href="{_esc(m["discussions_url"])}" target="_blank" rel="noopener">{_esc(roadmap_sec["lbl_vote"])}</a>\n'
            f'                  <a href="{_esc(m["issues_url"])}" target="_blank" rel="noopener">{_esc(roadmap_sec["lbl_issue"])}</a>\n'
            f'                </div>\n'
            f'                <span class="roadmap-verified">{_esc(roadmap_sec["lbl_verified"])}: {_esc(m["last_verified"])}</span>\n'
            f'              </div>\n'
            f'            </div>\n'
            f'          </details>'
        )

    lego_js_json = json.dumps(lego["js_comments"], ensure_ascii=False, sort_keys=True).replace("</", "<\\/")
    builder_presets_json = json.dumps(preset_js_map, ensure_ascii=False, sort_keys=True).replace("</", "<\\/")

    replacements = _common_replacements(
        code,
        "modules",
        catalogs,
        title=pages_mod["title"],
        description=pages_mod["description"],
        brand_tag=pages_mod["brand_tag"],
        css_ver=css_ver,
        js_ver=js_ver,
    )
    coming_next_count = sum(1 for m in modules_catalog["modules"] if m.get("horizon") == "coming_next")
    roadmap_filter_next_btn = (
        f'<button class="roadmap-filter" type="button" data-roadmap-filter="coming_next">{_esc(roadmap_sec["filter_next"])}</button>'
        if coming_next_count > 0
        else ""
    )
    replacements.update({
        "builder_kicker": _esc(builder_sec["kicker"]),
        "builder_heading": _esc(builder_sec["heading"]),
        "builder_callout_html": builder_sec["callout_html"],
        "builder_mode_scenario": _esc(builder_sec["mode_scenario"]),
        "builder_mode_component": _esc(builder_sec["mode_component"]),
        "builder_presets_html": "\n".join(preset_cards),
        "builder_agent_prompt_bar": _esc(builder_sec["agent_prompt_bar"]),
        "lego_group_aria": _esc(lego["group_aria"]),
        "lego_core_title": _esc(lego["core"]["title"]),
        "lego_core_badge": _esc(lego["core"]["badge"]),
        "lego_core_desc_html": lego["core"]["desc_html"],
        "lego_modules_html": "\n".join(lego_blocks),
        "lego_commands_bar": _esc(lego["commands_bar"]),
        "lego_tree_bar": _esc(lego["tree_bar"]),
        "roadmap_kicker": _esc(roadmap_sec["kicker"]),
        "roadmap_heading": _esc(roadmap_sec["heading"]),
        "roadmap_lead": _esc(roadmap_sec["lead"]),
        "roadmap_filter_all": _esc(roadmap_sec["filter_all"]),
        "roadmap_filter_available": _esc(roadmap_sec["filter_available"]),
        "roadmap_filter_next_btn": roadmap_filter_next_btn,
        "roadmap_filter_horizon": _esc(roadmap_sec["filter_horizon"]),
        "roadmap_filter_founder": _esc(roadmap_sec["filter_founder"]),
        "roadmap_cards_html": "\n".join(roadmap_cards),
        "roadmap_community_title": _esc(roadmap_sec["community_box_title"]),
        "roadmap_community_body": _esc(roadmap_sec["community_box_body"]),
        "roadmap_cta_catalog": _esc(roadmap_sec["community_cta_catalog"]),
        "roadmap_cta_backlog": _esc(roadmap_sec["community_cta_backlog"]),
        "roadmap_cta_contributing": _esc(roadmap_sec["community_cta_contributing"]),
        "lego_js_json": lego_js_json,
        "builder_presets_json": builder_presets_json,
    })
    return _apply_template(template, replacements, f"modules:{code}")


def render_founder_html(
    code: str,
    catalogs: dict[str, dict[str, Any]],
    platform_catalogs: dict[str, dict[str, Any]],
    template: str,
    css_ver: str = "0",
    js_ver: str = "0",
) -> str:
    fp = platform_catalogs[code]["founder_page"]
    replacements = _common_replacements(
        code,
        "founder",
        catalogs,
        title=fp["title"],
        description=fp["description"],
        brand_tag=fp["brand_tag"],
        css_ver=css_ver,
        js_ver=js_ver,
    )

    arch_cards: list[str] = []
    for layer in fp["arch_layers"]:
        items_html = "\n".join(f"              <li>{_format_backticks(item)}</li>" for item in layer["items"])
        arch_cards.append(
            f'          <article class="card">\n'
            f'            <div class="card-num">{_esc(layer["num"])}</div>\n'
            f'            <h3>{_esc(layer["title"])}</h3>\n'
            f'            <ul class="arch-list">\n'
            f'{items_html}\n'
            f'            </ul>\n'
            f'          </article>'
        )

    section_blocks: list[str] = []
    for sec in fp["sections"]:
        section_blocks.append(
            f'          <article class="founder-block" id="{_esc(sec["id"])}">\n'
            f'            <div class="founder-block-head">\n'
            f'              <div>\n'
            f'                <div class="section-kicker">{_esc(sec["kicker"])}</div>\n'
            f'                <h3>{_esc(sec["title"])}</h3>\n'
            f'              </div>\n'
            f'              <span class="badge-founder">{_esc(sec["status_badge"])}</span>\n'
            f'            </div>\n'
            f'            <p>{_format_backticks(sec["body"])}</p>\n'
            f'            <div class="term">\n'
            f'              <div class="term-bar"><span>{_esc(sec["sample_bar"])}</span></div>\n'
            f'              <pre>{_esc(sec["sample"])}</pre>\n'
            f'            </div>\n'
            f'          </article>'
        )

    matrix_headers = "\n".join(f"                <th>{_esc(h)}</th>" for h in fp["matrix_headers"])
    matrix_rows: list[str] = []
    for row in fp["matrix_rows"]:
        cells = "\n".join(
            f"                <td><strong>{_esc(cell)}</strong></td>"
            if idx == 0
            else f"                <td>{_format_backticks(cell)}</td>"
            for idx, cell in enumerate(row)
        )
        matrix_rows.append(f"              <tr>\n{cells}\n              </tr>")

    replacements.update({
        "founder_eyebrow": _esc(fp["eyebrow"]),
        "founder_h1": _esc(fp["h1"]),
        "founder_lead": _esc(fp["lead"]),
        "founder_disclaimer_html": fp["disclaimer_html"],
        "founder_arch_h": _esc(fp["arch_h"]),
        "founder_arch_layers_html": "\n".join(arch_cards),
        "founder_sections_html": "\n".join(section_blocks),
        "founder_matrix_h": _esc(fp["matrix_h"]),
        "founder_matrix_headers_html": matrix_headers,
        "founder_matrix_rows_html": "\n".join(matrix_rows),
    })
    return _apply_template(template, replacements, f"founder:{code}")


def render_docs_html(
    code: str,
    catalogs: dict[str, dict[str, Any]],
    page_catalogs: dict[str, dict[str, Any]],
    modules_catalog: dict[str, Any],
    template: str,
    css_ver: str = "0",
    js_ver: str = "0",
) -> str:
    d = page_catalogs[code]["docs"]
    d_en = page_catalogs["en"]["docs"]
    cli_tag = modules_catalog.get("cli_tag", "v1.3.3")
    replacements = _common_replacements(
        code,
        "docs",
        catalogs,
        title=d["title"],
        description=d["description"],
        brand_tag=d["brand_tag"],
        css_ver=css_ver,
        js_ver=js_ver,
    )

    s1_h = d["s1_roles_headers"]
    s1_roles_headers = "\n".join(f"                <th>{_esc(h)}</th>" for h in s1_h)
    s1_roles_rows: list[str] = []
    for file_name, role_text, when_text in d["s1_roles_rows"]:
        s1_roles_rows.append(
            f"              <tr>\n"
            f'                <td data-label="{_esc(s1_h[0])}"><code>{_esc(file_name)}</code></td>\n'
            f'                <td data-label="{_esc(s1_h[1])}">{_esc(role_text)}</td>\n'
            f'                <td data-label="{_esc(s1_h[2])}">{_format_backticks(when_text)}</td>\n'
            f"              </tr>"
        )
    s3_items = "\n".join(f"          <li>{item}</li>" for item in d["s3_items_html"])
    s4_h = d["s4_headers"]
    s4_headers = "\n".join(f"                <th>{_esc(h)}</th>" for h in s4_h)
    s4_rows: list[str] = []
    for mod_name, purpose_html, mod_path in d["s4_rows"]:
        mod_href = f"https://github.com/lozhechkin/aiw/tree/main/{mod_path}"
        s4_rows.append(
            f"              <tr>\n"
            f'                <td data-label="{_esc(s4_h[0])}"><strong>{_esc(mod_name)}</strong></td>\n'
            f'                <td data-label="{_esc(s4_h[1])}">{purpose_html}</td>\n'
            f'                <td data-label="{_esc(s4_h[2])}"><a href="{_esc(mod_href)}" target="_blank" rel="noopener"><code>{_esc(mod_path)}/</code></a></td>\n'
            f"              </tr>"
        )
    s5_items = "\n".join(f"          <li>{item}</li>" for item in d["s5_items_html"])
    if code == "ru":
        s2_code = (
            f"git clone --branch {cli_tag} --depth 1 https://github.com/lozhechkin/aiw.git ~/Projects/aiw\n"
            "cd ~/Projects/aiw\n"
            "python3 aiworkspace.py demo            # 10-секундное офлайн-демо (без постоянных файлов)\n"
            "pipx install .                         # или: python3 -m pip install --no-deps . внутри venv\n\n"
            "aiwa setup ~/AIWorkspace demo          # добавьте --github <url> --checkout ~/Projects/demo для своего репо\n"
            "aiwa doctor --root ~/AIWorkspace --hints\n"
            "aiwa check ~/AIWorkspace"
        )
    else:
        s2_code = (
            f"git clone --branch {cli_tag} --depth 1 https://github.com/lozhechkin/aiw.git ~/Projects/aiw\n"
            "cd ~/Projects/aiw\n"
            "python3 aiworkspace.py demo            # 10-second offline walkthrough (zero persistent files)\n"
            "pipx install .                         # or: python3 -m pip install --no-deps . inside a venv\n\n"
            "aiwa setup ~/AIWorkspace demo          # add --github <url> --checkout ~/Projects/demo for an existing repo\n"
            "aiwa doctor --root ~/AIWorkspace --hints\n"
            "aiwa check ~/AIWorkspace"
        )
    s6_h = d.get("s6_headers", d_en["s6_headers"])
    s6_headers = "\n".join(f"                <th>{_esc(h)}</th>" for h in s6_h)
    s6_rows: list[str] = []
    for row in d.get("s6_rows", d_en["s6_rows"]):
        cells = "\n".join(
            f'                <td data-label="{_esc(s6_h[idx])}"><strong>{_esc(cell)}</strong></td>'
            if idx == 0
            else f'                <td data-label="{_esc(s6_h[idx])}">{cell}</td>'
            for idx, cell in enumerate(row)
        )
        s6_rows.append(f"              <tr>\n{cells}\n              </tr>")

    s7_h = d.get("s7_headers", d_en["s7_headers"])
    s7_headers = "\n".join(f"                <th>{_esc(h)}</th>" for h in s7_h)
    s7_rows: list[str] = []
    for row in d.get("s7_rows", d_en["s7_rows"]):
        cells = "\n".join(
            f'                <td data-label="{_esc(s7_h[idx])}"><strong>{_esc(cell)}</strong></td>'
            if idx == 0
            else f'                <td data-label="{_esc(s7_h[idx])}">{cell}</td>'
            for idx, cell in enumerate(row)
        )
        s7_rows.append(f"              <tr>\n{cells}\n              </tr>")

    s8_items = "\n".join(f"          <li>{item}</li>" for item in d.get("s8_items_html", d_en["s8_items_html"]))

    replacements.update({
        "docs_eyebrow": _esc(d["eyebrow"]),
        "docs_h1": _esc(d["h1"]),
        "docs_lead_html": d["lead_html"],
        "docs_s1_title": _esc(d["s1_title"]),
        "docs_s1_bar": _esc(d["s1_bar"]),
        "docs_s1_tree": _esc(d["s1_tree"]),
        "docs_s1_roles_title": _esc(d["s1_roles_title"]),
        "docs_s1_roles_headers_html": s1_roles_headers,
        "docs_s1_roles_rows_html": "\n".join(s1_roles_rows),
        "docs_s2_title": _esc(d["s2_title"]),
        "docs_s2_bar": _esc(d["s2_bar"]),
        "docs_s2_code": _esc(s2_code),
        "docs_s2_links_html": d["s2_links_html"],
        "docs_s3_title": _esc(d["s3_title"]),
        "docs_s3_intro": _esc(d["s3_intro"]),
        "docs_s3_items_html": s3_items,
        "docs_s4_title": _esc(d["s4_title"]),
        "docs_s4_headers_html": s4_headers,
        "docs_s4_rows_html": "\n".join(s4_rows),
        "docs_s5_title": _esc(d["s5_title"]),
        "docs_s5_items_html": s5_items,
        "docs_s6_title": _esc(d.get("s6_title", d_en["s6_title"])),
        "docs_s6_intro_html": d.get("s6_intro_html", d_en["s6_intro_html"]),
        "docs_s6_headers_html": s6_headers,
        "docs_s6_rows_html": "\n".join(s6_rows),
        "docs_s7_title": _esc(d.get("s7_title", d_en["s7_title"])),
        "docs_s7_intro_html": d.get("s7_intro_html", d_en["s7_intro_html"]),
        "docs_s7_headers_html": s7_headers,
        "docs_s7_rows_html": "\n".join(s7_rows),
        "docs_s7_exit_title": _esc(d.get("s7_exit_title", d_en["s7_exit_title"])),
        "docs_s7_exit_html": d.get("s7_exit_html", d_en["s7_exit_html"]),
        "docs_s8_title": _esc(d.get("s8_title", d_en["s8_title"])),
        "docs_s8_intro_html": d.get("s8_intro_html", d_en["s8_intro_html"]),
        "docs_s8_bar": _esc(d.get("s8_bar", d_en["s8_bar"])),
        "docs_s8_code": _esc(d.get("s8_code", d_en["s8_code"])),
        "docs_s8_items_html": s8_items,
    })
    return _apply_template(template, replacements, f"docs:{code}")


def render_manifesto_html(
    code: str,
    catalogs: dict[str, dict[str, Any]],
    page_catalogs: dict[str, dict[str, Any]],
    template: str,
    css_ver: str = "0",
    js_ver: str = "0",
) -> str:
    m = page_catalogs[code]["manifesto"]
    f = page_catalogs[code]["faq"]
    replacements = _common_replacements(
        code,
        "manifesto",
        catalogs,
        title=m["title"],
        description=m["description"],
        brand_tag=m["brand_tag"],
        css_ver=css_ver,
        js_ver=js_ver,
    )

    replacements.update({
        "manifesto_eyebrow": _esc(m["eyebrow"]),
        "manifesto_h1": _esc(m["h1"]),
        "manifesto_lead": _esc(m["lead"]),
        "manifesto_problem_h": _esc(m["problem_h"]),
        "manifesto_problem_p": _esc(m["problem_p"]),
        "manifesto_inversion_h": _esc(m["inversion_h"]),
        "manifesto_inversion_p_html": m["inversion_p_html"],
        "manifesto_quote_html": m["quote_html"],
        "manifesto_faq_cta_note": _esc(f["faq_cta_note"]),
        "manifesto_faq_cta_link_label": _esc(f["faq_cta_link_label"]),
    })
    return _apply_template(template, replacements, f"manifesto:{code}")


def render_faq_html(
    code: str,
    catalogs: dict[str, dict[str, Any]],
    page_catalogs: dict[str, dict[str, Any]],
    template: str,
    css_ver: str = "0",
    js_ver: str = "0",
) -> str:
    m = page_catalogs[code]["manifesto"]
    f = page_catalogs[code]["faq"]
    replacements = _common_replacements(
        code,
        "faq",
        catalogs,
        title=f["title"],
        description=f["description"],
        brand_tag=f["brand_tag"],
        css_ver=css_ver,
        js_ver=js_ver,
    )

    eco = m["ecosystem"]
    eco_headers = "\n".join(f"                <th>{_esc(h)}</th>" for h in eco["headers"])
    eco_rows: list[str] = []
    for row in eco["rows"]:
        eco_rows.append(
            "              <tr>\n"
            f"                <td><strong>{_esc(row['category'])}</strong><br><span class=\"table-sub\">{_esc(row['tools'])}</span></td>\n"
            f"                <td>{_esc(row['what_it_is'])}</td>\n"
            f"                <td>{row['why_not_html']}</td>\n"
            f"                <td>{row['pairing_html']}</td>\n"
            "              </tr>"
        )

    faq_blocks: list[str] = []
    for question, answer_html in m["faqs"]:
        faq_blocks.append(f"        <h3>{_esc(question)}</h3>\n        <p>{answer_html}</p>")

    replacements.update({
        "faq_eyebrow": _esc(f["eyebrow"]),
        "faq_h1": _esc(f["h1"]),
        "faq_lead": _esc(f["lead"]),
        "faq_manifesto_note": _esc(f["manifesto_note"]),
        "faq_manifesto_link_label": _esc(f["manifesto_link_label"]),
        "faq_eco_kicker": _esc(eco["kicker"]),
        "faq_eco_h": _esc(eco["heading"]),
        "faq_eco_lead": _esc(eco["lead"]),
        "faq_eco_headers_html": eco_headers,
        "faq_eco_rows_html": "\n".join(eco_rows),
        "faq_section_h": _esc(m["faq_h"]),
        "faq_items_html": "\n\n".join(faq_blocks),
    })
    return _apply_template(template, replacements, f"faq:{code}")


def render_agent_html(
    code: str,
    catalogs: dict[str, dict[str, Any]],
    page_catalogs: dict[str, dict[str, Any]],
    template: str,
    css_ver: str = "0",
    js_ver: str = "0",
) -> str:
    a = page_catalogs[code]["agent"]
    replacements = _common_replacements(
        code,
        "agent",
        catalogs,
        title=a["title"],
        description=a["description"],
        brand_tag=a["brand_tag"],
        css_ver=css_ver,
        js_ver=js_ver,
    )

    endpoint_cards: list[str] = []
    for badge, href_path, desc, link_label in a["endpoints"]:
        endpoint_cards.append(
            f'          <article class="card">\n'
            f'            <div class="card-num">{_esc(badge)}</div>\n'
            f'            <h3><code>{_esc(href_path)}</code></h3>\n'
            f'            <p>{_esc(desc)}</p>\n'
            f'            <div class="community-card-foot">\n'
            f'              <a href="{_esc(href_path)}">{_esc(link_label)}</a>\n'
            f'            </div>\n'
            f'          </article>'
        )

    sync_opts = "\n".join(
        f'                <option value="{_esc(val)}">{_esc(label)}</option>'
        for val, label in a["sync_opts"]
    )

    contract_headers = "\n".join(f"                <th>{_esc(h)}</th>" for h in a["contract_headers"])
    contract_rows = "\n".join(
        f"              <tr>\n"
        f"                <td><strong>{_esc(inv)}</strong></td>\n"
        f"                <td>{_format_backticks(behavior)}</td>\n"
        f"              </tr>"
        for inv, behavior in a["contract_rows"]
    )

    agent_js_json = json.dumps(a["js"], ensure_ascii=False, sort_keys=True).replace("</", "<\\/")

    replacements.update({
        "agent_eyebrow": _esc(a["eyebrow"]),
        "agent_h1": _esc(a["h1"]),
        "agent_lead": _esc(a["lead"]),
        "agent_endpoints_h": _esc(a["endpoints_h"]),
        "agent_endpoints_html": "\n".join(endpoint_cards),
        "agent_quick_h": _esc(a["quick_h"]),
        "agent_quick_bar": _esc(a["quick_bar"]),
        "agent_quick_prompt": _esc(a["quick_prompt"]),
        "agent_builder_h": _esc(a["builder_h"]),
        "agent_builder_lead": _esc(a["builder_lead"]),
        "agent_lbl_ws": _esc(a["lbl_ws"]),
        "agent_lbl_slug": _esc(a["lbl_slug"]),
        "agent_lbl_sync": _esc(a["lbl_sync"]),
        "agent_sync_opts_html": sync_opts,
        "agent_lbl_mods": _esc(a["lbl_mods"]),
        "agent_builder_bar": _esc(a["builder_bar"]),
        "agent_contract_h": _esc(a["contract_h"]),
        "agent_contract_headers_html": contract_headers,
        "agent_contract_rows_html": contract_rows,
        "agent_js_json": agent_js_json,
    })
    return _apply_template(template, replacements, f"agent:{code}")


def render_privacy_html(
    code: str,
    catalogs: dict[str, dict[str, Any]],
    page_catalogs: dict[str, dict[str, Any]],
    template: str,
    css_ver: str = "0",
    js_ver: str = "0",
) -> str:
    p = page_catalogs[code]["privacy"]
    replacements = _common_replacements(
        code,
        "privacy",
        catalogs,
        title=p["title"],
        description=p["description"],
        brand_tag=p["brand_tag"],
        css_ver=css_ver,
        js_ver=js_ver,
    )
    headers_html = "\n".join(f"                <th>{_esc(h)}</th>" for h in p["table_headers"])
    rows_html: list[str] = []
    for label, status, detail in p["table_rows"]:
        rows_html.append(
            "              <tr>\n"
            f"                <td><strong>{_esc(label)}</strong></td>\n"
            f"                <td><code>{_esc(status)}</code></td>\n"
            f"                <td>{_format_backticks(detail)}</td>\n"
            "              </tr>"
        )
    sections_html: list[str] = []
    for heading, body_html in p["sections"]:
        sections_html.append(f"        <h2>{_esc(heading)}</h2>\n        <p>{body_html}</p>")

    replacements.update({
        "privacy_eyebrow": _esc(p["eyebrow"]),
        "privacy_h1": _esc(p["h1"]),
        "privacy_lead": _esc(p["lead"]),
        "privacy_summary_html": p["summary_html"],
        "privacy_table_h": _esc(p["table_h"]),
        "privacy_table_headers_html": headers_html,
        "privacy_table_rows_html": "\n".join(rows_html),
        "privacy_sections_html": "\n\n".join(sections_html),
    })
    return _apply_template(template, replacements, f"privacy:{code}")


def render_sitemap_xml(catalogs: dict[str, dict[str, Any]]) -> str:
    url_entries: list[str] = []
    kind_meta = {
        "home": ("weekly", "1.0", "0.9"),
        "modules": ("weekly", "0.9", "0.8"),
        "docs": ("weekly", "0.9", "0.8"),
        "faq": ("weekly", "0.9", "0.8"),
        "manifesto": ("monthly", "0.8", "0.7"),
        "agent": ("weekly", "0.9", "0.8"),
        "founder": ("weekly", "0.9", "0.8"),
        "privacy": ("monthly", "0.7", "0.6"),
    }
    for kind in PAGE_KINDS:
        freq, prio_en, prio_other = kind_meta[kind]
        alt_links = [
            f'    <xhtml:link rel="alternate" hreflang="{_esc(catalogs[loc]["meta"]["hreflang"])}" '
            f'href="{SITE_ORIGIN}{page_url_path(loc, kind)}"/>'
            for loc in LOCALES
        ]
        alt_links.append(
            f'    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE_ORIGIN}{page_url_path("en", kind)}"/>'
        )
        alt_block = "\n".join(alt_links)
        for loc in LOCALES:
            path = page_url_path(loc, kind)
            priority = prio_en if loc == "en" else prio_other
            url_entries.append(
                f"  <url>\n"
                f"    <loc>{SITE_ORIGIN}{path}</loc>\n"
                f"{alt_block}\n"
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
    src_dir: Path = SRC_DIR,
    catalog_path: Path = CATALOG_PATH,
) -> dict[str, bytes]:
    templates: dict[str, str] = {}
    for kind in PAGE_KINDS:
        path = templates_dir / f"{kind}.html"
        if not path.is_file():
            raise FileNotFoundError(f"Missing page template: {path}")
        templates[kind] = path.read_text(encoding="utf-8")

    catalogs = load_catalogs(i18n_dir)
    page_catalogs = load_page_catalogs(i18n_dir)
    platform_catalogs = load_platform_catalogs(i18n_dir)
    modules_catalog = load_modules_catalog(catalog_path)
    css_ver = _asset_version(src_dir, "assets/styles.css")
    js_ver = _asset_version(src_dir, "assets/app.js")

    generated: dict[str, bytes] = {}
    for code in LOCALES:
        generated[page_rel_file(code, "home")] = render_home_html(
            code,
            catalogs,
            page_catalogs,
            platform_catalogs,
            modules_catalog,
            templates["home"],
            css_ver=css_ver,
            js_ver=js_ver,
        ).encode("utf-8")
        generated[page_rel_file(code, "modules")] = render_modules_html(
            code,
            catalogs,
            page_catalogs,
            platform_catalogs,
            modules_catalog,
            templates["modules"],
            css_ver=css_ver,
            js_ver=js_ver,
        ).encode("utf-8")
        generated[page_rel_file(code, "docs")] = render_docs_html(
            code, catalogs, page_catalogs, modules_catalog, templates["docs"], css_ver=css_ver, js_ver=js_ver
        ).encode("utf-8")
        generated[page_rel_file(code, "faq")] = render_faq_html(
            code, catalogs, page_catalogs, templates["faq"], css_ver=css_ver, js_ver=js_ver
        ).encode("utf-8")
        generated[page_rel_file(code, "manifesto")] = render_manifesto_html(
            code, catalogs, page_catalogs, templates["manifesto"], css_ver=css_ver, js_ver=js_ver
        ).encode("utf-8")
        generated[page_rel_file(code, "agent")] = render_agent_html(
            code, catalogs, page_catalogs, templates["agent"], css_ver=css_ver, js_ver=js_ver
        ).encode("utf-8")
        generated[page_rel_file(code, "founder")] = render_founder_html(
            code, catalogs, platform_catalogs, templates["founder"], css_ver=css_ver, js_ver=js_ver
        ).encode("utf-8")
        generated[page_rel_file(code, "privacy")] = render_privacy_html(
            code, catalogs, page_catalogs, templates["privacy"], css_ver=css_ver, js_ver=js_ver
        ).encode("utf-8")

    generated["sitemap.xml"] = render_sitemap_xml(catalogs).encode("utf-8")
    generated["catalog/modules.json"] = catalog_path.read_bytes()
    return generated


def sync_src(
    src: Path = SRC_DIR,
    i18n_dir: Path = I18N_DIR,
    templates_dir: Path = TEMPLATES_DIR,
    catalog_path: Path = CATALOG_PATH,
) -> list[str]:
    generated = render_generated_files(
        i18n_dir=i18n_dir,
        templates_dir=templates_dir,
        src_dir=src,
        catalog_path=catalog_path,
    )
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
    catalog_path: Path = CATALOG_PATH,
) -> list[str]:
    generated = render_generated_files(
        i18n_dir=i18n_dir,
        templates_dir=templates_dir,
        src_dir=src,
        catalog_path=catalog_path,
    )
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
    catalog_path: Path = CATALOG_PATH,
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
        generated = render_generated_files(
            i18n_dir=i18n_dir,
            templates_dir=templates_dir,
            src_dir=src,
            catalog_path=catalog_path,
        )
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
        help="Render all 30 localized pages, catalog/modules.json, and sitemap.xml into src/ before building dist/.",
    )
    parser.add_argument(
        "--check-sync",
        action="store_true",
        help="Exit non-zero if generated files in src/ drift from templates/, catalog/, or i18n/.",
    )
    args = parser.parse_args(argv)

    if args.sync_src:
        written = sync_src()
        print(f"Synced src/ ({len(written)} files): {', '.join(written)}")
    if args.check_sync:
        drifted = check_src_sync()
        if drifted:
            print(f"ERROR: src/ is out of sync with i18n/ + templates/ + catalog/: {', '.join(drifted)}")
            return 1
    manifest = build_site()
    print(f"Built dist/: {manifest['fileCount']} files, digest={manifest['buildDigest']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
