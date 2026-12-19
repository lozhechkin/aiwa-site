#!/usr/bin/env python3
"""AIWA Video-as-Code validator, WebVTT subtitle generator, and FFmpeg storyboard renderer.

Pure Python 3.9+ standard library + optional system `ffmpeg` binary.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any


RESOLUTIONS = {
    "16x9": (1280, 720),
    "9x16": (720, 1280),
}


def load_script(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Script root must be a JSON object")
    return data


def validate_script(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if data.get("schema") != "aiwa-video-script-v1":
        errors.append("schema must be 'aiwa-video-script-v1'")
    for key in ("slug", "title", "language", "beats"):
        if not data.get(key):
            errors.append(f"missing required top-level field: {key}")
    beats = data.get("beats")
    if not isinstance(beats, list) or not beats:
        errors.append("beats must be a non-empty list")
        return errors
    seen: set[str] = set()
    for idx, beat in enumerate(beats, 1):
        if not isinstance(beat, dict):
            errors.append(f"beat {idx}: must be an object")
            continue
        bid = str(beat.get("id") or "")
        if not bid:
            errors.append(f"beat {idx}: missing id")
        elif bid in seen:
            errors.append(f"beat {bid}: duplicate id")
        seen.add(bid)
        dur = beat.get("duration_sec")
        if not isinstance(dur, (int, float)) or dur <= 0 or dur > 60:
            errors.append(f"beat {bid or idx}: duration_sec must be in (0, 60]")
        for req in ("headline", "narration"):
            if not str(beat.get(req) or "").strip():
                errors.append(f"beat {bid or idx}: missing {req}")
    return errors


def _fmt_vtt_ts(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    hours, rem = divmod(ms, 3600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


def build_webvtt(data: dict[str, Any]) -> str:
    lines = ["WEBVTT", ""]
    cursor = 0.0
    for idx, beat in enumerate(data["beats"], 1):
        dur = float(beat["duration_sec"])
        start = _fmt_vtt_ts(cursor)
        end = _fmt_vtt_ts(cursor + dur)
        lines.append(str(idx))
        lines.append(f"{start} --> {end}")
        lines.append(str(beat["narration"]).strip())
        lines.append("")
        cursor += dur
    return "\n".join(lines)


def _escape_drawtext(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\u2019")
        .replace("%", "\\%")
        .replace("\n", " ")
    )


def render_storyboard(data: dict[str, Any], out_dir: Path, fmt: str = "16x9", max_beats: int | None = None) -> dict[str, Any]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg binary not found in PATH")
    if fmt not in RESOLUTIONS:
        raise ValueError(f"Unsupported format: {fmt}")

    width, height = RESOLUTIONS[fmt]
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = str(data["slug"])
    theme = data.get("theme") or {}
    bg = str(theme.get("bg_hex") or "141513")
    ink = str(theme.get("ink_hex") or "EFECE4")
    accent = str(theme.get("accent_hex") or "E6C229")

    beats = list(data["beats"])
    if max_beats is not None:
        beats = beats[:max_beats]

    total_sec = sum(float(b["duration_sec"]) for b in beats)
    filters: list[str] = []
    cursor = 0.0
    for beat in beats:
        dur = float(beat["duration_sec"])
        t0, t1 = cursor, cursor + dur
        enable = f"between(t\\,{t0:.2f}\\,{t1:.2f})"
        kicker = _escape_drawtext(str(beat.get("kicker") or ""))
        headline = _escape_drawtext(str(beat.get("headline") or ""))
        term = _escape_drawtext(str(beat.get("terminal") or ""))
        if kicker:
            filters.append(
                f"drawtext=text='{kicker}':fontcolor=0x{accent}:fontsize=24:x=72:y={int(height*0.24)}:enable='{enable}'"
            )
        filters.append(
            f"drawtext=text='{headline}':fontcolor=0x{ink}:fontsize=44:x=72:y={int(height*0.33)}:enable='{enable}'"
        )
        if term:
            filters.append(
                f"drawtext=text='{term}':fontcolor=0x6E9B7D:fontsize=22:x=72:y={int(height*0.56)}:enable='{enable}'"
            )
        cursor = t1

    mp4_path = out_dir / f"{slug}-{fmt}.mp4"
    poster_path = out_dir / f"{slug}-{fmt}-poster.webp"
    vtt_path = out_dir / f"{slug}.vtt"
    vtt_path.write_text(build_webvtt({"beats": beats}), encoding="utf-8")

    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x{bg}:s={width}x{height}:r=24:d={total_sec:.2f}",
            "-vf",
            ",".join(filters),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(mp4_path),
        ],
        check=True,
        capture_output=True,
    )

    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-ss",
            f"{min(1.0, total_sec / 2.0):.2f}",
            "-i",
            str(mp4_path),
            "-vframes",
            "1",
            "-c:v",
            "libwebp",
            "-quality",
            "85",
            str(poster_path),
        ],
        check=True,
        capture_output=True,
    )

    return {
        "mp4": str(mp4_path),
        "poster": str(poster_path),
        "vtt": str(vtt_path),
        "duration_sec": total_sec,
        "format": fmt,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AIWA Video-as-Code CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate", help="Validate a video script.json file")
    p_val.add_argument("script", type=Path)

    p_sub = sub.add_parser("subtitles", help="Generate deterministic WebVTT subtitles")
    p_sub.add_argument("script", type=Path)
    p_sub.add_argument("--out", type=Path, default=None)

    p_ren = sub.add_parser("render", help="Render flat editorial storyboard MP4 + WebP poster + VTT")
    p_ren.add_argument("script", type=Path)
    p_ren.add_argument("--out-dir", type=Path, required=True)
    p_ren.add_argument("--format", default="16x9", choices=tuple(RESOLUTIONS))
    p_ren.add_argument("--max-beats", type=int, default=None)

    args = parser.parse_args(argv)
    data = load_script(args.script)
    errs = validate_script(data)
    if errs:
        for e in errs:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    if args.cmd == "validate":
        total = sum(float(b["duration_sec"]) for b in data["beats"])
        print(f"OK: {len(data['beats'])} beats, {total:.1f}s ({args.script})")
        return 0

    if args.cmd == "subtitles":
        vtt = build_webvtt(data)
        if args.out is not None:
            args.out.write_text(vtt, encoding="utf-8")
            print(f"Wrote {args.out}")
        else:
            print(vtt, end="")
        return 0

    res = render_storyboard(data, args.out_dir, fmt=args.format, max_beats=args.max_beats)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
