#!/usr/bin/env python3
"""Playwright E2E checks for aiwa.build.

Checks key pages (/, /docs/, /manifesto/, /#compare, /faq/, /modules/, /privacy/)
and interactive controls (theme toggle, mobile menu, hero walkthrough, scenario
selector, install tabs, video demo tabs, CC toggle/language, stack builder &
roadmap filters) across desktop (1440x900) and mobile (390x844) viewports.

Enforces:
- 0 pageerror
- 0 console.error
- 0 failed HTTP responses (status >= 400 or unexpected requestfailed)
- 0 horizontal overflow on mobile viewports

Usage:
  # Build src/ to a temp directory and serve locally:
  python3 tests/e2e_playwright.py

  # Or check a live deployment:
  python3 tests/e2e_playwright.py --base-url https://aiwa.build
"""
from __future__ import annotations

import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def _start_local_server(directory: Path) -> tuple[ThreadingHTTPServer, threading.Thread, str]:
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, f"http://127.0.0.1:{port}"


def _build_temp_site(tmp_dir: Path) -> Path:
    sys.path.insert(0, str(REPO_ROOT))
    import build as site_build  # noqa: E402

    dist = tmp_dir / "dist"
    site_build.build_site(REPO_ROOT / "src", dist)
    return dist


def _check_home_interactions(page: Any, vp_name: str, errors: list[str]) -> None:
    # 1. On mobile, open the collapsible nav drawer first so #theme-toggle is visible
    menu_btn = page.locator("[data-menu-toggle]")
    nav = page.locator(".site-header .nav")
    if vp_name == "mobile":
        if menu_btn.count() != 1:
            errors.append(f"[{vp_name} /] missing [data-menu-toggle]")
        else:
            menu_btn.click()
            if menu_btn.get_attribute("aria-expanded") != "true" or "is-open" not in (nav.get_attribute("class") or ""):
                errors.append(f"[{vp_name} /] mobile menu did not open")

    # 2. Theme toggle
    theme_btn = page.locator("#theme-toggle")
    if theme_btn.count() != 1:
        errors.append(f"[{vp_name} /] missing #theme-toggle")
    else:
        before = page.evaluate("() => document.documentElement.getAttribute('data-theme')")
        theme_btn.click()
        after = page.evaluate("() => document.documentElement.getAttribute('data-theme')")
        if before == after or after not in ("dark", "light"):
            errors.append(f"[{vp_name} /] theme toggle did not flip data-theme ({before!r} -> {after!r})")
        # Restore original light theme
        theme_btn.click()

    if vp_name == "mobile" and menu_btn.count() == 1:
        menu_btn.click()
        if menu_btn.get_attribute("aria-expanded") != "false":
            errors.append(f"[{vp_name} /] mobile menu did not close")

    # 3. #compare section & rows
    compare = page.locator("#compare")
    if compare.count() != 1:
        errors.append(f"[{vp_name} /] missing #compare section")
    else:
        compare.scroll_into_view_if_needed()
        rows = compare.locator("tbody tr").count()
        if rows < 6:
            errors.append(f"[{vp_name} /] #compare expected >= 6 rows, got {rows}")

    # 4. Hero walkthrough tabs & play/pause button + zero right-edge terminal clipping
    wt_tabs = page.locator("[data-wt-step]")
    for idx in range(wt_tabs.count()):
        wt_tabs.nth(idx).click()
        if wt_tabs.nth(idx).get_attribute("aria-selected") != "true":
            errors.append(f"[{vp_name} /] hero walkthrough tab {idx + 1} did not activate")
        clipped_px = page.evaluate(
            "() => { const pre = document.querySelector('#hero-walkthrough .wt-pane.is-active pre'); "
            "return pre ? Math.max(0, pre.scrollWidth - pre.clientWidth) : -1; }"
        )
        if clipped_px != 0:
            errors.append(f"[{vp_name} /] hero walkthrough step {idx + 1} terminal clipped by {clipped_px}px")
    if wt_tabs.count():
        wt_tabs.nth(0).click()
    wt_play = page.locator("[data-wt-play]")
    if wt_play.count() == 1:
        wt_play.click()
        if "is-playing" not in (wt_play.get_attribute("class") or ""):
            errors.append(f"[{vp_name} /] walkthrough play toggle did not enter is-playing")
        wt_play.click()

    # Mobile touch-target regression check (min-height >= 40px on all visible controls)
    if vp_name == "mobile":
        too_small = page.evaluate(
            """() => {
                const bad = [];
                const sel = 'button, a.btn, select, .wt-tab, .install-tab, .demo-tab, .scenario-card, .cc-btn, .copy-btn, .menu-btn, .theme-btn';
                for (const el of document.querySelectorAll(sel)) {
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    if (s.display === 'none' || s.visibility === 'hidden' || r.width === 0 || r.height === 0) continue;
                    if (r.height < 40 || r.width < 40) {
                        bad.push(`${el.className || el.tagName}(${Math.round(r.width)}x${Math.round(r.height)})`);
                    }
                }
                return bad;
            }"""
        )
        if too_small:
            errors.append(f"[{vp_name} /] touch targets <40px: {', '.join(too_small)}")

    # 5. Scenario selector buttons
    sc_btns = page.locator("[data-scenario-btn]")
    if sc_btns.count() >= 2:
        second = sc_btns.nth(1)
        key = second.get_attribute("data-scenario-btn")
        second.click()
        if second.get_attribute("aria-selected") != "true":
            errors.append(f"[{vp_name} /] scenario button {key} did not activate")
        pane = page.locator(f'[data-scenario-pane="{key}"]')
        if pane.is_hidden():
            errors.append(f"[{vp_name} /] scenario pane {key} stayed hidden")

    # 6. Install OS method tabs
    install_tabs = page.locator("[data-install-tab]")
    if install_tabs.count() >= 2:
        unix_tab = page.locator('[data-install-tab="unix"]')
        unix_tab.click()
        if unix_tab.get_attribute("aria-selected") != "true":
            errors.append(f"[{vp_name} /] install unix tab did not activate")
        if page.locator('[data-install-pane="unix"]').is_hidden():
            errors.append(f"[{vp_name} /] install unix pane stayed hidden")

    # 7. Video demo tabs + CC toggle + CC language select
    demos = page.locator("#demos")
    if demos.count() != 1:
        errors.append(f"[{vp_name} /] missing #demos section")
        return
    demos.scroll_into_view_if_needed()

    demo_tabs = page.locator("[data-demo-tab]")
    if demo_tabs.count() < 3:
        errors.append(f"[{vp_name} /] expected >= 3 demo tabs, got {demo_tabs.count()}")
    else:
        for tab_key in ("quickstart", "router", "trailer"):
            tab = page.locator(f'[data-demo-tab="{tab_key}"]')
            if tab.count() != 1:
                errors.append(f"[{vp_name} /] missing demo tab {tab_key}")
                continue
            tab.click()
            pane = page.locator(f'[data-demo-pane="{tab_key}"]')
            if pane.is_hidden():
                errors.append(f"[{vp_name} /] demo pane {tab_key} stayed hidden")
            vid = pane.locator("video")
            if vid.count() != 1:
                errors.append(f"[{vp_name} /] demo pane {tab_key} missing <video>")
            else:
                sources = vid.locator("source").count()
                tracks = vid.locator("track").count()
                if sources < 1:
                    errors.append(f"[{vp_name} /] video {tab_key} has no <source>")
                if tracks < 6:
                    errors.append(f"[{vp_name} /] video {tab_key} expected 6 caption <track>s, got {tracks}")

    # CC toggle ON -> OFF -> ON
    cc_btn = page.locator('[data-demo-pane="trailer"] [data-cc-toggle]')
    cc_sel = page.locator('[data-demo-pane="trailer"] [data-cc-lang]')
    if cc_btn.count() != 1 or cc_sel.count() != 1:
        errors.append(f"[{vp_name} /] missing CC toggle or language selector")
    else:
        if cc_btn.get_attribute("aria-pressed") != "true":
            errors.append(f"[{vp_name} /] CC should default to ON (aria-pressed=true)")
        cc_btn.click()
        if cc_btn.get_attribute("aria-pressed") != "false":
            errors.append(f"[{vp_name} /] CC toggle did not turn OFF")
        if not cc_sel.is_disabled():
            errors.append(f"[{vp_name} /] CC language select should be disabled when CC is OFF")
        cc_btn.click()
        if cc_btn.get_attribute("aria-pressed") != "true":
            errors.append(f"[{vp_name} /] CC toggle did not turn back ON")
        cc_sel.select_option("ru")
        if cc_sel.input_value() != "ru":
            errors.append(f"[{vp_name} /] CC language switch to 'ru' failed")
        # Allow Chromium to start and finish async WebVTT subtitle fetches before navigation
        page.wait_for_timeout(300)
        page.wait_for_load_state("networkidle", timeout=10000)


def _check_modules_interactions(page: Any, vp_name: str, errors: list[str]) -> None:
    builder_tabs = page.locator("[data-builder-mode]")
    if builder_tabs.count() >= 2:
        comp_tab = page.locator('[data-builder-mode="component"]')
        comp_tab.click()
        if comp_tab.get_attribute("aria-selected") != "true":
            errors.append(f"[{vp_name} /modules/] component builder mode did not activate")
        # Toggle a custom module checkbox and verify ?mods= URL persistence across reload (QA-4 Pre-Build #2)
        first_cb = page.locator(".lego-toggle").first
        first_val = first_cb.get_attribute("value") or ""
        first_cb.click()
        if "mods=" not in page.url:
            errors.append(f"[{vp_name} /modules/] toggling custom module did not sync ?mods= to URL ({page.url})")
        # Reload and confirm component mode + selection persisted
        page.reload(wait_until="domcontentloaded")
        page.wait_for_load_state("networkidle", timeout=15000)
        if page.locator('[data-builder-mode="component"]').get_attribute("aria-selected") != "true":
            errors.append(f"[{vp_name} /modules/] reload lost component mode from ?mods= URL")
        if not page.locator('[data-builder-panel="component"]').is_visible():
            errors.append(f"[{vp_name} /modules/] component panel not visible after ?mods= reload")
        if page.locator('[data-builder-panel="scenario"]').is_visible():
            errors.append(f"[{vp_name} /modules/] scenario panel stayed visible in component mode")
        if page.locator("[data-copy-share-link]").count() != 1:
            errors.append(f"[{vp_name} /modules/] missing [data-copy-share-link] button")

        scen_tab = page.locator('[data-builder-mode="scenario"]')
        scen_tab.click()
        if scen_tab.get_attribute("aria-selected") != "true":
            errors.append(f"[{vp_name} /modules/] scenario builder mode did not reactivate")

    filters = page.locator("[data-roadmap-filter]")
    if filters.count() >= 2:
        filters.nth(1).click()
        if "is-active" not in (filters.nth(1).get_attribute("class") or ""):
            errors.append(f"[{vp_name} /modules/] roadmap filter did not activate")


def run_suite(base_url: str, *, skip_external_videos: bool = False) -> dict[str, Any]:
    from playwright.sync_api import sync_playwright

    viewports = [
        ("desktop", {"viewport": {"width": 1440, "height": 900}, "is_mobile": False, "has_touch": False}),
        ("mobile", {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True}),
    ]
    routes = ["/", "/docs/", "/manifesto/", "/faq/", "/modules/", "/agent/", "/founder/", "/privacy/", "/ru/"]

    bucket: dict[str, list[str]] = {
        "pageerrors": [],
        "console_errors": [],
        "http_failures": [],
        "assertion_errors": [],
    }
    checked_pages: list[str] = []
    started = time.monotonic()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            for vp_name, vp_opts in viewports:
                context = browser.new_context(**vp_opts)
                if skip_external_videos:
                    context.route("**/*.mp4*", lambda route: route.abort())
                page = context.new_page()
                page.set_default_timeout(15000)
                label_holder = {"label": f"{vp_name}:init"}

                def make_collector() -> None:
                    # Wrap collectors once per page using dynamic label
                    def on_pageerror(err: Any) -> None:
                        bucket["pageerrors"].append(f"[{label_holder['label']}] {err}")

                    def on_console(msg: Any) -> None:
                        if msg.type == "error":
                            bucket["console_errors"].append(f"[{label_holder['label']}] {msg.text}")

                    def on_response(resp: Any) -> None:
                        if resp.status >= 400:
                            bucket["http_failures"].append(
                                f"[{label_holder['label']}] HTTP {resp.status} {resp.url}"
                            )

                    def on_requestfailed(req: Any) -> None:
                        failure = req.failure or "unknown"
                        url = req.url or ""
                        if skip_external_videos and (".mp4" in url or req.resource_type == "media"):
                            return
                        if failure == "net::ERR_ABORTED" and (
                            req.resource_type in ("media", "font", "stylesheet", "texttrack")
                            or ".mp4" in url
                            or ".vtt" in url
                        ):
                            return
                        bucket["http_failures"].append(
                            f"[{label_holder['label']}] FAILED ({failure}) {url}"
                        )

                    page.on("pageerror", on_pageerror)
                    page.on("console", on_console)
                    page.on("response", on_response)
                    page.on("requestfailed", on_requestfailed)

                make_collector()

                for route in routes:
                    label_holder["label"] = f"{vp_name} {route}"
                    url = base_url.rstrip("/") + route
                    resp = page.goto(url, wait_until="domcontentloaded")
                    if resp is None or resp.status >= 400:
                        status = resp.status if resp else "no-response"
                        bucket["http_failures"].append(f"[{label_holder['label']}] navigation HTTP {status}")
                        continue
                    page.wait_for_load_state("networkidle", timeout=15000)

                    h1_count = page.locator("h1").count()
                    if h1_count < 1:
                        bucket["assertion_errors"].append(f"[{label_holder['label']}] missing <h1>")

                    if vp_name == "mobile":
                        overflow = page.evaluate(
                            "() => document.documentElement.scrollWidth - window.innerWidth"
                        )
                        if overflow > 2:
                            bucket["assertion_errors"].append(
                                f"[{label_holder['label']}] horizontal overflow: +{overflow}px"
                            )
                        too_small_inputs = page.evaluate(
                            """() => {
                                const bad = [];
                                for (const el of document.querySelectorAll('button, a.btn, select, input[type="text"], .menu-btn, .copy-btn, .cc-btn, .install-tab, .roadmap-filter, .wt-play-btn, .wt-tab')) {
                                    const r = el.getBoundingClientRect();
                                    const s = getComputedStyle(el);
                                    if (s.display === 'none' || s.visibility === 'hidden' || r.width === 0 || r.height === 0) continue;
                                    if (r.height < 40 || r.width < 40) {
                                        bad.push(`${el.tagName.toLowerCase()}.${el.className || el.id}(${Math.round(r.width)}x${Math.round(r.height)})`);
                                    }
                                }
                                return bad;
                            }"""
                        )
                        if too_small_inputs:
                            bucket["assertion_errors"].append(
                                f"[{label_holder['label']}] mobile touch targets <40px: {', '.join(too_small_inputs)}"
                            )

                    if route == "/":
                        _check_home_interactions(page, vp_name, bucket["assertion_errors"])
                    elif route == "/modules/":
                        _check_modules_interactions(page, vp_name, bucket["assertion_errors"])

                    checked_pages.append(label_holder["label"])

                context.close()
        finally:
            browser.close()

    elapsed_ms = int((time.monotonic() - started) * 1000)
    ok = not any(bucket.values())
    return {
        "ok": ok,
        "base_url": base_url,
        "checked_pages": checked_pages,
        "pageerrors": bucket["pageerrors"],
        "console_errors": bucket["console_errors"],
        "http_failures": bucket["http_failures"],
        "assertion_errors": bucket["assertion_errors"],
        "duration_ms": elapsed_ms,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Playwright E2E checks for aiwa-site")
    parser.add_argument("--base-url", default="", help="Live or local base URL (default: build & serve locally)")
    parser.add_argument("--skip-external-videos", action="store_true", help="Abort *.mp4 fetches (offline mode)")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args(argv)

    if args.base_url:
        result = run_suite(args.base_url, skip_external_videos=args.skip_external_videos)
    else:
        with tempfile.TemporaryDirectory(prefix="aiwa-e2e-") as td:
            dist = _build_temp_site(Path(td))
            server, _thread, url = _start_local_server(dist)
            try:
                result = run_suite(url, skip_external_videos=args.skip_external_videos)
            finally:
                server.shutdown()
                server.server_close()

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if result["ok"] else "FAIL"
        print(
            f"[{status}] Playwright E2E ({len(result['checked_pages'])} checks in {result['duration_ms']}ms) "
            f"| pageerror={len(result['pageerrors'])} "
            f"| console.error={len(result['console_errors'])} "
            f"| http_failures={len(result['http_failures'])} "
            f"| assertions={len(result['assertion_errors'])}"
        )
        for key in ("pageerrors", "console_errors", "http_failures", "assertion_errors"):
            for item in result[key]:
                print(f"  - {key}: {item}")

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
