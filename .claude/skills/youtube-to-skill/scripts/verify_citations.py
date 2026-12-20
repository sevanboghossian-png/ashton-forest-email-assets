#!/usr/bin/env python3
"""Check that every rule's quote really appears in the cited video near the cited time.

Usage:
  python verify_citations.py <notes-dir-or-skill-dir-or-file.md> --transcripts transcripts/ [--onscreen onscreen/] [--window 45]

Parses entries of the form:
  - Source: [Title](https://www.youtube.com/watch?v=VIDEOID&t=754s) @ 12:34
  - Quote: "verbatim words"
(youtu.be/VIDEOID?t=754 links also work.) Several Source/Quote pairs may follow one heading;
each Quote is checked against the Source line immediately before it.

Transcripts are the <id>.json files from fetch_transcripts.py, or <id>.txt files
with "[mm:ss] text" lines (e.g. pasted by the user or saved from an MCP tool).

Quotes starting with "[on screen]" are checked against the Gemini notes in --onscreen
(<id>.txt from gemini_watch.py), if given. A match only proves the rule agrees with Gemini's
notes, which are model output: those rules still need a human spot-check.

Exit code 1 if any citation fails.
"""
import argparse
import glob
import json
import os
import re
import sys
from difflib import SequenceMatcher

SRC = re.compile(r"Source:.*?(?:[?&]v=|youtu\.be/)([A-Za-z0-9_-]{6,})[^)\s]*?[?&]t=(\d+)s?")
QUOTE = re.compile(r"Quote:\s*(.+)$")
TXT_LINE = re.compile(r"^\[(?:(\d+):)?(\d{1,2}):(\d{2})\]\s*(.*)$")


def norm(s):
    s = s.lower().replace("’", "'")
    s = re.sub(r"[^a-z0-9' ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def load_transcript(tdir, vid):
    j = os.path.join(tdir, f"{vid}.json")
    if os.path.exists(j):
        with open(j, encoding="utf-8") as f:
            return [(s["start"], s["text"]) for s in json.load(f)["segments"]]
    t = os.path.join(tdir, f"{vid}.txt")
    if os.path.exists(t):
        segs = []
        with open(t, encoding="utf-8") as f:
            for ln in f:
                m = TXT_LINE.match(ln.strip())
                if m:
                    h, mm, ss, txt = m.groups()
                    segs.append((int(h or 0) * 3600 + int(mm) * 60 + int(ss), txt))
        return segs
    return None


def found_near(segs, quote, t, window):
    q = norm(quote)
    if not q:
        return False, 0.0
    lo, hi = t - window, t + window
    # Captions split sentences, so search a rolling text built from segments in the window
    # (plus a little after, since a quote can run past its start segment).
    texts = [norm(txt) for start, txt in segs if lo <= start <= hi + 20]
    blob = " ".join(texts)
    if q in blob:
        return True, 1.0
    # fuzzy: best match of quote-length slices of the blob
    words, qw = blob.split(), q.split()
    n = len(qw)
    best = 0.0
    for i in range(0, max(1, len(words) - n + 1)):
        r = SequenceMatcher(None, q, " ".join(words[i:i + n])).ratio()
        if r > best:
            best = r
    return best >= 0.85, best


def iter_md(path):
    if os.path.isfile(path):
        yield path
    else:
        yield from sorted(glob.glob(os.path.join(path, "**", "*.md"), recursive=True))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--transcripts", required=True)
    ap.add_argument("--onscreen", help="dir of gemini_watch.py notes")
    ap.add_argument("--window", type=int, default=45, help="seconds either side of t=")
    a = ap.parse_args()

    ok = fail = onscreen = onscreen_ok = 0
    failures = []
    for md in iter_md(a.path):
        cur = None
        with open(md, encoding="utf-8") as f:
            for lineno, ln in enumerate(f, 1):
                m = SRC.search(ln)
                if m:
                    cur = (m.group(1), int(m.group(2)), lineno)
                    continue
                q = QUOTE.search(ln)
                if not q:
                    continue
                raw = q.group(1).strip()
                where = f"{os.path.relpath(md)}:{lineno}"
                if raw.lower().startswith("[on screen]"):
                    if not a.onscreen or cur is None:
                        onscreen += 1
                        continue
                    vid, t, _ = cur
                    segs = load_transcript(a.onscreen, vid)
                    obs = raw[len("[on screen]"):].strip().strip('"“”\'')
                    if segs is None:
                        fail += 1
                        failures.append(f"{where}  no on-screen notes for video {vid}")
                        continue
                    segs = [(st, re.sub(r"^\[on screen\]\s*", "", tx, flags=re.I)) for st, tx in segs]
                    good, score = found_near(segs, obs, t, a.window)
                    if good:
                        onscreen_ok += 1
                    else:
                        fail += 1
                        failures.append(f"{where}  {vid}@{t}s not in Gemini notes (best {score:.2f}): \"{obs[:80]}\"")
                    continue
                quote = raw.strip('"“”\'')
                if cur is None:
                    fail += 1
                    failures.append(f"{where}  Quote has no Source line before it")
                    continue
                vid, t, _ = cur
                segs = load_transcript(a.transcripts, vid)
                if segs is None:
                    fail += 1
                    failures.append(f"{where}  no transcript for video {vid}")
                    continue
                good, score = found_near(segs, quote, t, a.window)
                if good:
                    ok += 1
                else:
                    # is it elsewhere in the video? helps fix wrong timestamps
                    anywhere, _ = found_near(segs, quote, 0, 10**7)
                    hint = " (found elsewhere in video: timestamp is wrong)" if anywhere else ""
                    fail += 1
                    failures.append(f"{where}  {vid}@{t}s best match {score:.2f}{hint}: \"{quote[:80]}\"")

    for f_ in failures:
        print("FAIL", f_)
    print(f"\nverified {ok}, failed {fail}, on-screen matching Gemini notes {onscreen_ok} "
          f"(spot-check these), on-screen unchecked {onscreen}")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
