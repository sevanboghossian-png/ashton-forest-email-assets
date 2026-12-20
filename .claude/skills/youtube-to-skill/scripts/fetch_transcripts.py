#!/usr/bin/env python3
"""Download timestamped transcripts for videos listed in videos.json (from list_videos.py).

Usage:
  python fetch_transcripts.py videos.json --out transcripts/ [--lang en]
  python fetch_transcripts.py --parse-vtt some.vtt --out transcripts/ --id VIDEOID   # parse a local file

For each video writes:
  <id>.json  {"id","title","url","source":"creator"|"auto","segments":[{"start":float,"text":str}]}
  <id>.txt   one line per caption: "[mm:ss] text"
Prefers creator-uploaded captions; falls back to auto-generated ones.
Writes _report.json listing which videos got which transcript type, and which failed.
"""
import argparse
import glob
import html
import json
import os
import re
import subprocess
import sys
import tempfile

TS = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{3})\s+-->\s+")
TAG = re.compile(r"<[^>]+>")


def to_seconds(h, m, s, ms):
    return int(h or 0) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def parse_vtt(text: str):
    """Parse WebVTT into [{start, text}], removing YouTube auto-caption rolling duplicates."""
    segments = []
    blocks = re.split(r"\n\s*\n", text.replace("\r\n", "\n"))
    for block in blocks:
        lines = block.strip().split("\n")
        start = None
        body = []
        for ln in lines:
            m = TS.search(ln)
            if m and start is None:
                start = to_seconds(*m.groups())
                continue
            if start is not None:
                body.append(ln)
        if start is None:
            continue
        cleaned = [html.unescape(TAG.sub("", b)).strip() for b in body]
        cleaned = [c for c in cleaned if c]
        if cleaned:
            segments.append({"start": start, "lines": cleaned})

    # YouTube auto-captions repeat the previous line at the top of each cue.
    # Keep only lines not already emitted as the last line seen.
    out = []
    last_lines = []
    for seg in segments:
        new = [l for l in seg["lines"] if l not in last_lines]
        last_lines = seg["lines"]
        txt = " ".join(new).strip()
        if txt:
            if out and out[-1]["text"] == txt:
                continue
            out.append({"start": round(seg["start"], 2), "text": txt})
    return out


def fmt(t: float) -> str:
    t = int(t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def write_outputs(out_dir, vid, title, url, source, segments):
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, f"{vid}.json"), "w", encoding="utf-8") as f:
        json.dump({"id": vid, "title": title, "url": url, "source": source,
                   "segments": segments}, f, indent=1, ensure_ascii=False)
    with open(os.path.join(out_dir, f"{vid}.txt"), "w", encoding="utf-8") as f:
        f.write(f"# {title}\n# {url}\n# captions: {source}\n\n")
        for s in segments:
            f.write(f"[{fmt(s['start'])}] {s['text']}\n")


def try_download(url, lang, auto, tmp):
    flag = "--write-auto-subs" if auto else "--write-subs"
    cmd = ["yt-dlp", "--skip-download", flag, "--sub-langs", f"{lang}.*,{lang}",
           "--sub-format", "vtt", "-o", os.path.join(tmp, "%(id)s.%(ext)s"), url]
    subprocess.run(cmd, capture_output=True, text=True, check=False)
    files = sorted(glob.glob(os.path.join(tmp, "*.vtt")))
    return files[0] if files else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("videos", nargs="?")
    ap.add_argument("--out", required=True)
    ap.add_argument("--lang", default="en")
    ap.add_argument("--parse-vtt")
    ap.add_argument("--id")
    ap.add_argument("--title", default="")
    a = ap.parse_args()

    if a.parse_vtt:
        vid = a.id or os.path.splitext(os.path.basename(a.parse_vtt))[0].split(".")[0]
        with open(a.parse_vtt, encoding="utf-8") as f:
            segs = parse_vtt(f.read())
        write_outputs(a.out, vid, a.title, f"https://www.youtube.com/watch?v={vid}", "local", segs)
        print(f"{vid}: {len(segs)} segments")
        return

    if not a.videos:
        sys.exit("give videos.json or --parse-vtt")
    with open(a.videos, encoding="utf-8") as f:
        videos = json.load(f)

    report = {"creator": [], "auto": [], "failed": []}
    for v in videos:
        with tempfile.TemporaryDirectory() as tmp:
            source = "creator"
            path = try_download(v["url"], a.lang, auto=False, tmp=tmp)
            if not path:
                source = "auto"
                path = try_download(v["url"], a.lang, auto=True, tmp=tmp)
            if not path:
                report["failed"].append(v["id"])
                print(f"FAIL {v['id']}  {v.get('title','')}")
                continue
            with open(path, encoding="utf-8") as f:
                segs = parse_vtt(f.read())
        if not segs:
            report["failed"].append(v["id"])
            print(f"EMPTY {v['id']}")
            continue
        write_outputs(a.out, v["id"], v.get("title", ""), v["url"], source, segs)
        report[source].append(v["id"])
        print(f"ok   {v['id']}  [{source}] {len(segs)} segs  {v.get('title','')}")

    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "_report.json"), "w") as f:
        json.dump(report, f, indent=2)
    print(f"\ncreator captions: {len(report['creator'])}, auto: {len(report['auto'])}, "
          f"failed: {len(report['failed'])}")


if __name__ == "__main__":
    main()
