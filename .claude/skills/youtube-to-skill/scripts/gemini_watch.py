#!/usr/bin/env python3
"""Ask Gemini to watch YouTube videos and write down what is SHOWN on screen, with timestamps.

Gemini's API can take a public YouTube URL directly as video input, so nothing is downloaded.

Usage:
  export GEMINI_API_KEY=...            # from Google AI Studio (aistudio.google.com) -> API keys
  python gemini_watch.py videos.json --out WORK/onscreen [--role "write MLS listing descriptions"]
  python gemini_watch.py --url https://www.youtube.com/watch?v=ID --out WORK/onscreen
Options:
  --model A,B,...      Gemini model(s) to try in order; the next is used when one is overloaded
                       (503) or retired (404). Default: $GEMINI_MODEL or
                       gemini-flash-latest,gemini-3.5-flash-lite. Model names change: list the
                       ones your key can use with --list-models.
  --chunk-minutes N    Split long videos into N-minute windows (default 20; 0 = whole video).
                       Uses duration_s from videos.json; ignored when the duration is unknown.
  --only ID,ID         Only these video ids from videos.json.
  --list-models        Print the models this key can call, then exit.

Writes <id>.txt per video: header lines, then one observation per line:
  [mm:ss] [on screen] <what is visible: setting name = value, menu path, slide text, ...>
These are MODEL OUTPUT, not ground truth: spot-check any rule built on them.
Uses only the Python standard library. The key is read from the environment and never printed.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

PROMPT = """You are watching a teaching video{window}. Write down ONLY what is visibly shown on screen
that a person would need to repeat the teacher's method{role}: settings and their values, menu
paths, button names, tool names, numbers, on-screen text/slides, templates, checklists, and
before/after examples shown.

Output rules:
- One observation per line, in this exact format:  [mm:ss] [on screen] <observation>
- Timestamps are positions in the FULL video (not relative to any clip window).
- Copy on-screen text exactly as shown; if text is unreadable, say "unreadable" rather than guessing.
- Do not include what is only said aloud, opinions, or descriptions of the speaker.
- If nothing instructional is shown in this part, output exactly: NONE
"""

TS = re.compile(r"^\[(?:(\d+):)?(\d+):(\d+)\]")


def secs(line):
    h, m, s_ = TS.match(line).groups()
    return int(h or 0) * 3600 + int(m) * 60 + int(s_)


def list_models(key):
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
        headers={"x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=60) as r:
        for m in json.load(r).get("models", []):
            if "generateContent" in m.get("supportedGenerationMethods", []):
                print(m["name"].split("/", 1)[-1])


LINE = re.compile(r"^\[(\d{1,2}:)?\d{1,2}:\d{2}\]\s*\[on screen\]\s*\S")


def call_gemini(key, model, url, prompt, start=None, end=None, retries=3):
    part = {"file_data": {"file_uri": url}}
    if start is not None:
        part["video_metadata"] = {"start_offset": f"{int(start)}s", "end_offset": f"{int(end)}s"}
    body = json.dumps({
        "contents": [{"parts": [part, {"text": prompt}]}],
        "generationConfig": {"temperature": 0.1},
    }).encode()
    req = urllib.request.Request(API.format(model=model), data=body, method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                data = json.load(r)
            parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            return "".join(p.get("text", "") for p in parts), None
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            try:
                msg = json.loads(raw)["error"]["message"]
            except (ValueError, KeyError, TypeError):
                msg = " ".join(raw.split())
            msg = msg[:400]
            if e.code in (429, 500, 503) and attempt < retries - 1:
                time.sleep(10 * (attempt + 1))
                continue
            return None, f"HTTP {e.code}: {msg}"
        except urllib.error.URLError as e:
            return None, f"network error: {e.reason}"
    return None, "gave up after retries"


def call_with_fallback(key, models, url, prompt, start, end):
    """Try each model in turn; move on when one is overloaded or retired."""
    err = None
    for model in models:
        text, err = call_gemini(key, model, url, prompt, start, end)
        if text is not None:
            return text, model, None
        if not (err.startswith("HTTP 503") or err.startswith("HTTP 404") or err.startswith("HTTP 429")):
            break  # bad key, bad request, private video...: another model won't help
    return None, None, err


def windows(duration, chunk_min):
    if not duration or chunk_min <= 0:
        return [(None, None)]
    step = int(chunk_min * 60)
    return [(s, min(s + step, duration)) for s in range(0, int(duration), step)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("videos", nargs="?")
    ap.add_argument("--url")
    ap.add_argument("--out", required=True)
    ap.add_argument("--role", default="")
    ap.add_argument("--model", default=os.environ.get("GEMINI_MODEL", "gemini-flash-latest,gemini-3.5-flash-lite"))
    ap.add_argument("--list-models", action="store_true")
    ap.add_argument("--chunk-minutes", type=float, default=20)
    ap.add_argument("--only", default="")
    a = ap.parse_args()

    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        sys.exit("Set GEMINI_API_KEY (create one in Google AI Studio -> API keys).")
    if a.list_models:
        list_models(key)
        return
    models = [m.strip() for m in a.model.split(",") if m.strip()]

    if a.url:
        m = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{6,})", a.url)
        videos = [{"id": m.group(1) if m else "video", "title": "", "url": a.url, "duration_s": None}]
    elif a.videos:
        with open(a.videos, encoding="utf-8") as f:
            videos = json.load(f)
    else:
        sys.exit("give videos.json or --url")
    if a.only:
        keep = set(a.only.split(","))
        videos = [v for v in videos if v["id"] in keep]

    os.makedirs(a.out, exist_ok=True)
    role = f" (the goal: {a.role})" if a.role else ""
    failed = []
    for v in videos:
        lines, errors, used = [], [], set()
        for start, end in windows(v.get("duration_s"), a.chunk_minutes):
            win = "" if start is None else f" (you are seeing only {start//60}:{start%60:02d}-{end//60}:{end%60:02d} of it)"
            text, model, err = call_with_fallback(key, models, v["url"], PROMPT.format(window=win, role=role), start, end)
            if err:
                errors.append(err if start is None else f"{start}-{end}s: {err}")
                continue
            used.add(model)
            lines += [ln.strip() for ln in text.splitlines() if LINE.match(ln.strip())]
        if errors and not lines:
            failed.append(v["id"])
            print(f"FAIL {v['id']}  {errors[0]}")
            continue
        # A timestamp earlier than the one before it is a sign Gemini mis-timed that line.
        backwards = [lines[i] for i in range(1, len(lines)) if secs(lines[i]) < secs(lines[i - 1])]
        with open(os.path.join(a.out, f"{v['id']}.txt"), "w", encoding="utf-8") as f:
            f.write(f"# {v.get('title','')}\n# {v['url']}\n# on-screen notes by Gemini ({', '.join(sorted(used))}); "
                    f"model output, spot-check before relying on it\n")
            for b in backwards:
                f.write(f"# SUSPECT TIMESTAMP (earlier than the line before it): {b[:100]}\n")
            if errors:
                f.write(f"# WARNING: some windows failed: {'; '.join(errors)}\n")
            f.write("\n" + "\n".join(lines) + "\n")
        print(f"ok   {v['id']}  {len(lines)} observations via {', '.join(sorted(used))}"
              + (f", {len(backwards)} suspect timestamps" if backwards else "")
              + (f" ({len(errors)} windows failed)" if errors else ""))
    if failed:
        print(f"\nfailed: {', '.join(failed)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
