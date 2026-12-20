#!/usr/bin/env python3
"""List a channel's / playlist's videos with yt-dlp, filtered by minimum length.

Usage:
  python list_videos.py <channel-or-playlist-url> [--min-minutes 8] [--limit 200] --out videos.json

A bare channel URL (https://www.youtube.com/@handle) is pointed at its /videos tab,
which excludes Shorts and live streams.

Output: JSON list of {id, title, url, duration_s, upload_date}, newest first.
Videos with unknown duration are kept and marked so you can decide manually.
"""
import argparse
import json
import re
import subprocess
import sys


def normalize_channel_url(url: str) -> str:
    url = url.strip()
    if "list=" in url or "/playlist" in url or "watch?v=" in url:
        return url
    if re.search(r"youtube\.com/(@[^/]+|channel/[^/]+|c/[^/]+|user/[^/]+)/?$", url):
        return url.rstrip("/") + "/videos"
    return url


def run(url: str, limit: int):
    cmd = ["yt-dlp", "--flat-playlist", "--dump-json", "--ignore-errors",
           "--playlist-end", str(limit), url]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        sys.exit("yt-dlp not found. Install it with: pip install yt-dlp")
    if proc.returncode != 0 and not proc.stdout.strip():
        sys.exit(f"yt-dlp failed:\n{proc.stderr.strip()[-2000:]}")
    entries = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--min-minutes", type=float, default=8.0)
    ap.add_argument("--limit", type=int, default=200, help="max entries to scan")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    entries = run(normalize_channel_url(a.url), a.limit)
    min_s = a.min_minutes * 60
    videos, short, unknown = [], 0, 0
    for e in entries:
        vid = e.get("id")
        if not vid:
            continue
        dur = e.get("duration")
        if dur is not None and dur < min_s:
            short += 1
            continue
        if dur is None:
            unknown += 1
        videos.append({
            "id": vid,
            "title": e.get("title") or "",
            "url": f"https://www.youtube.com/watch?v={vid}",
            "duration_s": int(dur) if dur is not None else None,
            "upload_date": e.get("upload_date"),
        })

    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(videos, f, indent=2, ensure_ascii=False)
    print(f"scanned {len(entries)} entries; kept {len(videos)} "
          f"(dropped {short} under {a.min_minutes:g} min; {unknown} with unknown length kept) -> {a.out}")


if __name__ == "__main__":
    main()
