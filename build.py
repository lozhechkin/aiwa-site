#!/usr/bin/env python3
"""Zero-dependency static site builder for lozhechkin/aiwa-site.

Copies src/ cleanly into dist/ (rejecting symlinks, .env, or private keys) and
writes a deterministic SHA-256 build-manifest.json compatible with AIWA's
preview-before-production static deploy gate (`aiwa deploy-preview`).
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys


REPO_ROOT = Path(__file__).resolve().parent
SRC_DIR = REPO_ROOT / "src"
DIST_DIR = REPO_ROOT / "dist"
FORBIDDEN_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".kdbx")


def build_site(src: Path = SRC_DIR, dist: Path = DIST_DIR) -> dict[str, object]:
    if not src.is_dir():
        raise FileNotFoundError(f"Source directory missing: {src}")
    if dist.exists():
        shutil.rmtree(dist)
    dist.mkdir(parents=True, exist_ok=True)

    manifest_files: dict[str, dict[str, object]] = {}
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
        target = dist / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        data = path.read_bytes()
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


def main() -> int:
    manifest = build_site()
    print(f"Built dist/: {manifest['fileCount']} files, digest={manifest['buildDigest']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
