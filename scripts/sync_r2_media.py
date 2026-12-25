#!/usr/bin/env python3
"""Verify and sync AIWA video assets from GitHub Releases (media-v1) to Cloudflare R2.

Zero third-party dependencies (Python 3.9+ stdlib only).

Modes:
  --check   (default, read-only) Compare MP4 assets in GitHub Release `media-v1`
            against `https://media.aiwa.build/v1/<name>` using ranged HTTP GET
            (`Range: bytes=0-1023`). Exits 0 if all assets return 200/206, 1 otherwise.
  --upload  Upload any missing MP4 assets directly to Cloudflare R2 via the official
            Cloudflare REST API (`PUT /accounts/{id}/r2/buckets/{bucket}/objects/{key}`),
            then re-verify with `--check`. Requires `CLOUDFLARE_API_TOKEN` and
            `CLOUDFLARE_ACCOUNT_ID` environment variables.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_REPO = "lozhechkin/aiwa-site"
DEFAULT_TAG = "media-v1"
DEFAULT_MEDIA_BASE = "https://media.aiwa.build/v1"
DEFAULT_BUCKET = "aiwa-media"
DEFAULT_PREFIX = "v1/"
USER_AGENT = "aiwa-site-r2-sync/1.0"


def list_release_mp4_assets(repo: str, tag: str, *, github_token: str = "") -> list[dict[str, Any]]:
    """Fetch MP4 asset descriptors ({name, url, size}) from a GitHub Release."""
    api_url = f"https://api.github.com/repos/{repo}/releases/tags/{urllib.parse.quote(tag, safe='')}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
    }
    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"
    req = urllib.request.Request(api_url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    assets = payload.get("assets") or []
    out: list[dict[str, Any]] = []
    for item in assets:
        name = str(item.get("name") or "")
        url = str(item.get("browser_download_url") or "")
        size = int(item.get("size") or 0)
        if name.endswith(".mp4") and url.startswith("https://"):
            out.append({"name": name, "url": url, "size": size})
    out.sort(key=lambda a: a["name"])
    return out


def probe_media_url(url: str, *, timeout: int = 15) -> int:
    """Return HTTP status code for a 1 KB ranged GET against a public R2 URL."""
    req = urllib.request.Request(
        url,
        headers={"Range": "bytes=0-1023", "User-Agent": USER_AGENT},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status)
    except urllib.error.HTTPError as exc:
        return int(exc.code)


def check_parity(
    assets: list[dict[str, Any]],
    media_base: str,
    *,
    prober=probe_media_url,
) -> dict[str, Any]:
    """Compare release MP4 list against live R2 CDN URLs."""
    base = media_base.rstrip("/")
    ok_items: list[dict[str, Any]] = []
    missing_items: list[dict[str, Any]] = []
    for asset in assets:
        url = f"{base}/{asset['name']}"
        status = prober(url)
        row = {"name": asset["name"], "r2_url": url, "source_url": asset["url"], "size": asset["size"], "status": status}
        if status in (200, 206):
            ok_items.append(row)
        else:
            missing_items.append(row)
    return {
        "ok": len(missing_items) == 0,
        "total": len(assets),
        "present": len(ok_items),
        "missing_count": len(missing_items),
        "missing": missing_items,
    }


def upload_asset_to_r2(
    asset: dict[str, Any],
    *,
    account_id: str,
    api_token: str,
    bucket: str,
    prefix: str,
) -> dict[str, Any]:
    """Download an MP4 from GitHub Releases and PUT it to Cloudflare R2 REST API."""
    dl_req = urllib.request.Request(asset["url"], headers={"User-Agent": USER_AGENT}, method="GET")
    with urllib.request.urlopen(dl_req, timeout=120) as dl_resp:
        data = dl_resp.read()

    key = f"{prefix.strip('/')}/{asset['name']}" if prefix.strip("/") else asset["name"]
    encoded_key = urllib.parse.quote(key, safe="/")
    put_url = (
        f"https://api.cloudflare.com/client/v4/accounts/{urllib.parse.quote(account_id, safe='')}"
        f"/r2/buckets/{urllib.parse.quote(bucket, safe='')}/objects/{encoded_key}"
    )
    put_req = urllib.request.Request(
        put_url,
        data=data,
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "video/mp4",
            "Cache-Control": "public, max-age=31536000, immutable",
            "User-Agent": USER_AGENT,
        },
        method="PUT",
    )
    with urllib.request.urlopen(put_req, timeout=120) as put_resp:
        status = int(put_resp.status)
    return {"name": asset["name"], "key": key, "bytes": len(data), "status": status}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify/sync GitHub Release media-v1 MP4s with Cloudflare R2.")
    parser.add_argument("--repo", default=DEFAULT_REPO, help="GitHub repository (owner/name)")
    parser.add_argument("--tag", default=DEFAULT_TAG, help="GitHub release tag")
    parser.add_argument("--media-base", default=DEFAULT_MEDIA_BASE, help="Public R2 CDN base URL")
    parser.add_argument("--bucket", default=DEFAULT_BUCKET, help="Cloudflare R2 bucket name")
    parser.add_argument("--prefix", default=DEFAULT_PREFIX, help="Object key prefix inside R2 bucket")
    parser.add_argument("--upload", action="store_true", help="Upload missing MP4s to R2 (requires CF env vars)")
    parser.add_argument("--json", action="store_true", help="Emit JSON summary")
    args = parser.parse_args(argv)

    gh_token = os.environ.get("GITHUB_TOKEN", "").strip()
    assets = list_release_mp4_assets(args.repo, args.tag, github_token=gh_token)
    report = check_parity(assets, args.media_base)

    uploaded: list[dict[str, Any]] = []
    if args.upload and report["missing"]:
        account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
        api_token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
        if not account_id or not api_token:
            msg = "CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN are required for --upload"
            if args.json:
                print(json.dumps({"ok": False, "error": msg, "parity": report}, indent=2))
            else:
                print(f"ERROR: {msg}", file=sys.stderr)
            return 2
        for item in report["missing"]:
            uploaded.append(
                upload_asset_to_r2(
                    {"name": item["name"], "url": item["source_url"], "size": item["size"]},
                    account_id=account_id,
                    api_token=api_token,
                    bucket=args.bucket,
                    prefix=args.prefix,
                )
            )
        report = check_parity(assets, args.media_base)

    out = {"ok": report["ok"], "parity": report, "uploaded": uploaded}
    if args.json:
        print(json.dumps(out, indent=2))
    else:
        status = "PASS" if report["ok"] else "DRIFT"
        print(
            f"[{status}] R2 media parity ({args.repo}@{args.tag} -> {args.media_base}): "
            f"present={report['present']}/{report['total']}, missing={report['missing_count']}, uploaded={len(uploaded)}"
        )
        for m in report["missing"]:
            print(f"  - MISSING (HTTP {m['status']}): {m['r2_url']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
