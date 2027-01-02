#!/usr/bin/env python3
"""Strict rendered-DOM & Tag-Pinned CLI parity guard for lozhechkin/aiwa-site.

Catches EVERY drift class flagged by external engineering reviews:
1. Reads canonical cli_version & cli_tag from catalog/modules.json (single source of truth).
2. Blocks stale version pins (1.1.0, 1.2.0 once on 1.3.0) across llms*, install-prompt, i18n/, PROJECT.md.
3. Blocks deprecated acronym ("Artificial Intelligence Workspace Assistant") & contradictory module status.
4. Verifies RENDERED dist/index.html (not just llms-full.txt!):
   - All 6 canonical HANDOFF.md fields + `# Latest handoff` + `[path exists; use --verify-cmd to run tests]`
   - Real `aiwa start` summary output in Step 04 (`Project: demo`, `Tasks: open=`)
   - `python3 aiworkspace.py demo`, `pipx install .`, `--branch <cli_tag>`
   - Zero `# HANDOFF — demo`, zero `12 modules`, zero Arduino/Lego clash on Home
5. Verifies all 6 locales x 8 page kinds in src/sitemap.xml.
6. Optional `--verify-tag` (or `--cli-dir <path>`): clones/inspects the EXACT release tag named
   in src/llms-full.txt (`--branch <TAG>`) and verifies that `aiwa --version` matches cli_version
   and EVERY documented subcommand & flag (`demo`, `setup`, `start`, `close`, `handoff-log`,
   `doctor`, `check`, `--strict-evidence`, `--allow-external-evidence`) actually exists & executes!
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List

REPO_ROOT = Path(__file__).resolve().parents[1]
LOCALES = ("en", "ru", "de", "zh", "es", "fr")
PAGE_KINDS = ("", "modules/", "docs/", "faq/", "manifesto/", "agent/", "founder/", "privacy/")
HANDOFF_FIELDS = (
    "# Latest handoff",
    "- Date:",
    "- Last verified result:",
    "- Evidence:",
    "- Decisions:",
    "- Open questions or blockers:",
    "- Next action:",
)
DOCUMENTED_CLOSE_FLAGS = ("--strict-evidence", "--allow-external-evidence", "--dry-run", "--decision", "--evidence", "--next-action", "--task")
DOCUMENTED_SUBCOMMANDS = ("demo", "setup", "status", "start", "close", "handoff-log", "doctor", "check")


def load_catalog_meta(root: Path) -> tuple[str, str, int]:
    cat = json.loads((root / "catalog" / "modules.json").read_text(encoding="utf-8"))
    ver = str(cat["cli_version"]).lstrip("v")
    tag = str(cat.get("cli_tag", f"v{ver}"))
    opt_count = len([
        m for m in cat.get("modules", [])
        if m.get("horizon") == "available_today" and m.get("id") not in ("aiwa-core", "aiwa-eval")
    ])
    return ver, tag, opt_count


def check_parity(root: Path = REPO_ROOT) -> List[str]:
    errors: List[str] = []
    target_version, target_tag, opt_count = load_catalog_meta(root)

    # 1. Stale versions, old acronym, status contradiction across sources
    scan_paths = [
        root / "PROJECT.md",
        root / "README.md",
        root / "src" / "llms.txt",
        root / "src" / "llms-full.txt",
        root / "src" / "llms-full-ru.txt",
        root / "src" / "install-prompt.txt",
        *sorted((root / "i18n").rglob("*.json")),
    ]
    stale_ver_re = re.compile(r"\bv?1\.(?:0|1|2|3|4)\.[01]\b")
    for path in scan_paths:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(root)
        if "Artificial Intelligence Workspace Assistant" in text:
            errors.append(f"{rel}: contains deprecated acronym 'Artificial Intelligence Workspace Assistant'")
        if "COMING NEXT #1 (AI SUBSCRIPTION MANAGER)" in text:
            errors.append(f"{rel}: contradicts /modules/ status ('COMING NEXT #1')")
        for match in stale_ver_re.finditer(text):
            val = match.group(0).lstrip("v")
            if val == target_version:
                continue
            line_start = text.rfind("\n", 0, match.start()) + 1
            line_end = text.find("\n", match.end())
            line = text[line_start : len(text) if line_end == -1 else line_end]
            # Allow honest historical 1.0.0 label strictly on recorded video captions & v1.0.0 skill bundle example
            if val == "1.0.0" and ('"sub":' in line or '"caption_html":' in line or "--revision v1.0.0" in line):
                continue
            ctx = text[max(0, match.start() - 30) : match.end() + 20]
            if val in ("1.1.0", "1.2.0", "1.3.0", "1.3.1", "1.3.2", "1.3.3", "1.3.4", "1.4.0", "1.4.1") or "aiwa " in ctx.lower() or "aiwa@" in ctx.lower():
                errors.append(f"{rel}: stale version '{match.group(0)}' (expected {target_version})")

    # 2. Validate src/llms-full.txt declares target_version, target_tag, and 6-field HANDOFF.md
    llms_full = root / "src" / "llms-full.txt"
    if llms_full.is_file():
        lf_text = llms_full.read_text(encoding="utf-8")
        if f"Version: {target_version}" not in lf_text:
            errors.append(f"src/llms-full.txt: missing 'Version: {target_version}'")
        if f"--branch {target_tag}" not in lf_text:
            errors.append(f"src/llms-full.txt: missing '--branch {target_tag}'")
        for field in HANDOFF_FIELDS:
            if field not in lf_text:
                errors.append(f"src/llms-full.txt: missing canonical HANDOFF.md field '{field}'")

    # 3. Validate RENDERED Home page HTML (src/index.html & dist/index.html if built)
    home_candidates = [root / "src" / "index.html"]
    if (root / "dist" / "index.html").is_file():
        home_candidates.append(root / "dist" / "index.html")
    for home_html in home_candidates:
        htext = home_html.read_text(encoding="utf-8")
        rel = home_html.relative_to(root)
        for field in HANDOFF_FIELDS:
            if field not in htext:
                errors.append(f"{rel}: rendered Home demo missing canonical HANDOFF.md field '{field}'")
        for must_have in (
            "[path exists; use --verify-cmd to run tests]",
            "Project: demo",
            "Tasks: open=",
            "python3 aiworkspace.py demo",
            "pipx install .",
            f"--branch {target_tag}",
            f"{opt_count} optional modules available today",
        ):
            if must_have not in htext:
                errors.append(f"{rel}: rendered Home missing required parity snippet '{must_have}'")
        for must_not_have in (
            "# HANDOFF — demo",
            "12 modules available today",
            "Arduino-Style Modularity",
            "Arduino Model",
            "Модель Arduino",
            "Lego Builder",
            "Lego-конструкторе",
            "optional optional modules",
            "опциональные опциональные модули",
            "a open-source toolkit",
            "Artificial Intelligence Workspace Assistant",
        ):
            if must_not_have in htext:
                errors.append(f"{rel}: rendered Home still contains stale snippet '{must_not_have}'")

    # 3b. Validate RU Home, /founder/, /ru/founder/, /faq/, /ru/faq/, /agent/, llms.txt, and mobile footer CSS wrap
    ru_home = root / "src" / "ru" / "index.html"
    if ru_home.is_file():
        ru_text = ru_home.read_text(encoding="utf-8")
        for bad in ("Модель Arduino", "По принципу Arduino", "Lego-конструкторе", "опциональные опциональные", "Журнал 0600", "четыре команды локально"):
            if bad in ru_text:
                errors.append(f"src/ru/index.html: contains stale snippet '{bad}'")

    founder_html = root / "src" / "founder" / "index.html"
    if founder_html.is_file():
        ft = founder_html.read_text(encoding="utf-8")
        for bad in ("COMING NEXT #1", "COMING NEXT (PERSONAL AI CHIEF OF STAFF)", "COMING NEXT (VOICE TO ACTION)", "COMING NEXT (BONUS EXTRACTION)", "Priority #1 public extraction", "AVAILABLE + #1 NEXT", "# HANDOFF — example-project"):
            if bad in ft:
                errors.append(f"src/founder/index.html: contains stale snippet '{bad}'")

    ru_founder_html = root / "src" / "ru" / "founder" / "index.html"
    if ru_founder_html.is_file():
        rft = ru_founder_html.read_text(encoding="utf-8")
        for bad in ("ПРИОРИТЕТ №1", "№1 ДАЛЕЕ", "VOICE TO ACTION СКОРО", "БОНУС-КАНДИДАТ", "# HANDOFF — example-project"):
            if bad in rft:
                errors.append(f"src/ru/founder/index.html: contains stale snippet '{bad}'")

    faq_html = root / "src" / "faq" / "index.html"
    if faq_html.is_file():
        fqt = faq_html.read_text(encoding="utf-8")
        if "13 direct answers" in fqt:
            errors.append("src/faq/index.html: stale FAQ count '13 direct answers' (expected 16)")
        if "<h3>16. " not in fqt:
            errors.append("src/faq/index.html: missing numbered question '16.'")
        if "(`aiwa close --dry-run`" in fqt:
            errors.append("src/faq/index.html: raw unparsed Markdown backticks in HTML")

    ru_faq_html = root / "src" / "ru" / "faq" / "index.html"
    if ru_faq_html.is_file():
        rfqt = ru_faq_html.read_text(encoding="utf-8")
        for bad in ("как LEGO", "dry-run по умолчанию", "13 прямых ответов"):
            if bad in rfqt:
                errors.append(f"src/ru/faq/index.html: contains stale snippet '{bad}'")

    llms_txt = root / "src" / "llms.txt"
    if llms_txt.is_file() and "49 commands" in llms_txt.read_text(encoding="utf-8"):
        errors.append("src/llms.txt: stale command count '49 commands' (expected 53)")

    styles_css = root / "src" / "assets" / "styles.css"
    if styles_css.is_file() and ".site-footer .nav" not in styles_css.read_text(encoding="utf-8"):
        errors.append("src/assets/styles.css: missing '.site-footer .nav' flex-wrap rule for mobile")

    # 4. Validate src/sitemap.xml covers all 6 locales x 8 page kinds
    sitemap = root / "src" / "sitemap.xml"
    if sitemap.is_file():
        sm_text = sitemap.read_text(encoding="utf-8")
        for loc in LOCALES:
            prefix = "" if loc == "en" else f"{loc}/"
            for kind in PAGE_KINDS:
                expected_url = f"https://aiwa.build/{prefix}{kind}"
                if expected_url not in sm_text:
                    errors.append(f"src/sitemap.xml: missing URL {expected_url}")

    # 5. Global duplicate-word typo sweep across ALL rendered HTML pages (e.g. /agent/)
    for html_file in sorted((root / 'src').rglob('index.html')):
        low = html_file.read_text(encoding='utf-8').lower()
        for dup in ('optional optional', 'опциональные опциональные', 'optionale optionale'):
            if dup in low:
                errors.append(f"{html_file.relative_to(root)}: duplicate-word typo '{dup}'")
        if '&amp;amp;' in low:
            errors.append(f"{html_file.relative_to(root)}: double-escaped HTML entity '&amp;amp;'")
        if '**horizon' in low or '**горизонт' in low:
            errors.append(f"{html_file.relative_to(root)}: unrendered Markdown bold '**' in HTML")
        if 'aiwa eval --budget' in low:
            errors.append(f"{html_file.relative_to(root)}: invalid CLI command 'aiwa eval --budget' (missing 'run')")
        rel_parts = html_file.relative_to(root / 'src').parts
        if rel_parts and rel_parts[0] == 'agent' and re.search(r'\b(?:или|внутри)\b', low):
            errors.append(f"{html_file.relative_to(root)}: Cyrillic leak in EN agent page")

    return errors


def verify_cli_tag(root: Path, cli_dir: Path | None = None) -> List[str]:
    """Run a real black-box Tag-Pinned Smoke Test against the exact release tag in llms-full.txt."""
    errors: List[str] = []
    target_version, target_tag, _ = load_catalog_meta(root)
    lf_text = (root / "src" / "llms-full.txt").read_text(encoding="utf-8")
    m = re.search(r"git clone --branch (v[0-9]+\.[0-9]+\.[0-9]+)", lf_text)
    if not m:
        return ["src/llms-full.txt: could not parse pinned release tag (--branch vX.Y.Z)"]
    pinned_tag = m.group(1)
    if pinned_tag != target_tag:
        errors.append(f"Tag mismatch: catalog/modules.json has {target_tag}, llms-full.txt has {pinned_tag}")

    with tempfile.TemporaryDirectory() as tmp:
        if cli_dir is None:
            clone_dir = Path(tmp) / "aiw-tag"
            proc = subprocess.run(
                ["git", "clone", "--branch", pinned_tag, "--depth", "1", "https://github.com/lozhechkin/aiw.git", str(clone_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                return [f"Failed to clone lozhechkin/aiw at pinned tag {pinned_tag}: {proc.stderr.strip()}"]
            target_dir = clone_dir
        else:
            target_dir = cli_dir

        script = target_dir / "aiworkspace.py"
        if not script.is_file():
            return [f"Missing {script} in CLI directory"]

        # 1. Version check
        ver_proc = subprocess.run([sys.executable, str(script), "--version"], capture_output=True, text=True, check=False)
        if ver_proc.returncode != 0 or ver_proc.stdout.strip() != target_version:
            errors.append(f"CLI --version returned '{ver_proc.stdout.strip()}' (expected '{target_version}')")

        # 2. Subcommands & close flags check
        for sub in DOCUMENTED_SUBCOMMANDS:
            hp = subprocess.run([sys.executable, str(script), sub, "--help"], capture_output=True, text=True, check=False)
            if hp.returncode != 0:
                errors.append(f"Documented subcommand '{sub}' failed --help at {pinned_tag}")
            if sub == "close":
                for flag in DOCUMENTED_CLOSE_FLAGS:
                    if flag not in hp.stdout:
                        errors.append(f"Documented flag '{flag}' missing from 'aiwa close --help' at {pinned_tag}")

        # 3. Live end-to-end demo + strict-evidence close + start
        demo_proc = subprocess.run([sys.executable, str(script), "demo"], capture_output=True, text=True, check=False)
        if demo_proc.returncode != 0:
            errors.append(f"'aiwa demo' failed at {pinned_tag}: {demo_proc.stderr.strip()}")

        ws = Path(tmp) / "smoke-ws"
        env = dict(os.environ, AIWORKSPACE_STATE_HOME=str(Path(tmp) / "state"))
        for cmd in (
            ["setup", str(ws), "demo"],
            ["close", str(ws), "demo", "--result", "Smoke ok", "--evidence", "10 Projects/demo/TASKS.md", "--decision", "Test", "--next-action", "Ship", "--strict-evidence", "--json"],
            ["start", str(ws), "demo"],
            ["handoff-log", str(ws), "demo"],
        ):
            p = subprocess.run([sys.executable, str(script), *cmd], capture_output=True, text=True, env=env, check=False)
            if p.returncode != 0:
                errors.append(f"Smoke command '{' '.join(cmd[:2])}' failed at {pinned_tag}: {p.stderr.strip()}")
            if cmd[0] == "close" and p.returncode == 0:
                payload = json.loads(p.stdout)
                if payload.get("evidenceCheck", {}).get("status") != "verified_file":
                    errors.append(f"Expected evidenceCheck.status=verified_file, got {payload.get('evidenceCheck')}")

        # 4. Verify catalog/modules.json parity between aiwa-site and tagged lozhechkin/aiw + smoke-run catalog commands
        tag_cat_path = target_dir / "catalog" / "modules.json"
        if not tag_cat_path.is_file():
            errors.append(f"Missing catalog/modules.json at {pinned_tag}")
        else:
            site_cat = json.loads((root / "catalog" / "modules.json").read_text(encoding="utf-8"))
            tag_cat = json.loads(tag_cat_path.read_text(encoding="utf-8"))
            if tag_cat.get("cli_version") != target_version or tag_cat.get("catalog_version") != site_cat.get("catalog_version"):
                errors.append(
                    f"Catalog drift: site={site_cat.get('catalog_version')}/{site_cat.get('cli_version')} "
                    f"vs tag={tag_cat.get('catalog_version')}/{tag_cat.get('cli_version')}"
                )
            for mod_id, cmd in (
                ("session-hub", ["modules/session-hub/session_hub.py", "backends"]),
                ("gws-bridge", ["modules/gws-bridge/gws_bridge.py", "status"]),
                ("vault-and-secrets-guard", ["modules/vault-and-secrets-guard/vault_guard.py", "demo"]),
                ("corp-edition", ["modules/corp-edition/corp_edition.py", "hybrid-check", "--help"]),
            ):
                mp = subprocess.run([sys.executable, str(target_dir / cmd[0]), *cmd[1:]], capture_output=True, text=True, cwd=str(target_dir), check=False)
                if mod_id == "gws-bridge":
                    # status exits 0 when OAuth configured or 1 when unconfigured, always printing valid JSON (never rc=2 usage error)
                    try:
                        json.loads(mp.stdout)
                        ok_mod = mp.returncode in (0, 1)
                    except Exception:
                        ok_mod = False
                else:
                    ok_mod = mp.returncode == 0
                if not ok_mod:
                    errors.append(f"Catalog command failed for {mod_id} at {pinned_tag} (rc={mp.returncode}): {mp.stderr.strip()}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify aiwa-site rendered DOM and tag-pinned CLI parity.")
    parser.add_argument("--verify-tag", action="store_true", help="Clone pinned tag from GitHub and run live CLI smoke checks")
    parser.add_argument("--cli-dir", type=Path, help="Optional local lozhechkin/aiw checkout for offline smoke checks")
    args = parser.parse_args()

    errors = check_parity()
    if args.verify_tag or args.cli_dir:
        errors.extend(verify_cli_tag(REPO_ROOT, cli_dir=args.cli_dir))

    if errors:
        print(f"UPSTREAM PARITY FAILED ({len(errors)} issue(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("UPSTREAM PARITY OK (0 issues).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
