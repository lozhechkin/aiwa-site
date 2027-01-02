#!/usr/bin/env python3
"""Zero-dependency parity & drift guard for lozhechkin/aiwa-site.

Prevents repeat regressions caught by external reviews:
1. Stale hardcoded version pins (e.g. 1.1.0) in llms*.txt, install-prompt.txt, i18n/, PROJECT.md.
2. Old acronym expansion ("Artificial Intelligence Workspace Assistant") instead of "AI Workspace AIWA".
3. Contradictory module status (sub_manager.py marked COMING NEXT #1 on /founder/ while Beta on /modules/).
4. Canonical 6-field HANDOFF.md contract present in src/llms-full.txt.
5. All 6 locales present in src/sitemap.xml across all 8 page kinds.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import List

REPO_ROOT = Path(__file__).resolve().parents[1]
LOCALES = ("en", "ru", "de", "zh", "es", "fr")
PAGE_KINDS = ("", "modules/", "docs/", "faq/", "manifesto/", "agent/", "founder/", "privacy/")
HANDOFF_FIELDS = (
    "- Date:",
    "- Last verified result:",
    "- Evidence:",
    "- Decisions:",
    "- Open questions or blockers:",
    "- Next action:",
)


def check_parity(root: Path = REPO_ROOT, expected_version: str | None = None) -> List[str]:
    errors: List[str] = []
    target_version = (expected_version or os.environ.get("AIW_EXPECTED_VERSION") or "1.2.0").lstrip("v")

    # 1. Check stale version pins & old acronym
    scan_paths = [
        root / "PROJECT.md",
        root / "README.md",
        root / "src" / "llms.txt",
        root / "src" / "llms-full.txt",
        root / "src" / "llms-full-ru.txt",
        root / "src" / "install-prompt.txt",
        *sorted((root / "i18n").rglob("*.json")),
    ]
    stale_ver_re = re.compile(r"\bv?1\.(?:0|1)\.0\b")
    for path in scan_paths:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(root)
        if "Artificial Intelligence Workspace Assistant" in text:
            errors.append(f"{rel}: contains deprecated acronym expansion 'Artificial Intelligence Workspace Assistant'")
        if "COMING NEXT #1 (AI SUBSCRIPTION MANAGER)" in text:
            errors.append(f"{rel}: contradicts /modules/ status ('COMING NEXT #1 (AI SUBSCRIPTION MANAGER)')")
        if rel.name != "CHANGELOG.md" and "docs/launch/" not in str(rel):
            for match in stale_ver_re.finditer(text):
                # Allow 1.0.0 references strictly on historical recorded-video captions
                line_start = text.rfind("\n", 0, match.start()) + 1
                line_end = text.find("\n", match.end())
                line = text[line_start : len(text) if line_end == -1 else line_end]
                if match.group(0) == "1.0.0" and ('"sub":' in line or '"caption_html":' in line):
                    continue
                ctx = text[max(0, match.start() - 30) : match.end() + 20]
                if "1.1.0" in match.group(0) or "aiwa " in ctx.lower() or "aiwa@" in ctx.lower():
                    errors.append(f"{rel}: stale version '{match.group(0)}' (expected {target_version})")

    # 2. Ensure src/llms-full.txt declares expected version and all 6 canonical HANDOFF.md fields
    llms_full = root / "src" / "llms-full.txt"
    if llms_full.is_file():
        text = llms_full.read_text(encoding="utf-8")
        if f"Version: {target_version}" not in text:
            errors.append(f"src/llms-full.txt: missing 'Version: {target_version}'")
        for field in HANDOFF_FIELDS:
            if field not in text:
                errors.append(f"src/llms-full.txt: missing canonical HANDOFF.md field '{field}'")

    # 3. Ensure src/sitemap.xml covers all 6 locales x 8 page kinds
    sitemap = root / "src" / "sitemap.xml"
    if sitemap.is_file():
        sm_text = sitemap.read_text(encoding="utf-8")
        for loc in LOCALES:
            prefix = "" if loc == "en" else f"{loc}/"
            for kind in PAGE_KINDS:
                expected_url = f"https://aiwa.build/{prefix}{kind}"
                if expected_url not in sm_text:
                    errors.append(f"src/sitemap.xml: missing URL {expected_url}")

    return errors


def main() -> int:
    errors = check_parity()
    if errors:
        print(f"UPSTREAM PARITY FAILED ({len(errors)} issue(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("UPSTREAM PARITY OK (0 issues).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
