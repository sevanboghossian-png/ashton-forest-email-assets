---
name: youtube-to-skill
description: Turn a YouTube channel (or playlist, or a hand-picked list of videos) into a Claude Code skill — a step-by-step playbook built from the teacher's own steps, settings and rules, where every rule cites the video and minute it came from, plus a self-check loop that grades each run against those rules. Use this whenever the user pastes a YouTube channel/playlist link and wants Claude to "learn from", "train on", "copy the method of", "turn into an agent/skill/playbook", or "do it the way [creator] does it", or wants a role-specific agent (e.g. listing copywriter, video editor, bookkeeper) built from YouTube teachers they trust — even if they don't say the word "skill".
---

# YouTube → Skill

Build a Claude Code skill from the teaching in a YouTube channel. The output is a
new skill folder whose rules are **traceable**: each one links to the exact video
and timestamp it came from, so the user can check any rule in seconds.

The whole value of this skill is that trust. A rule with a wrong or invented
citation is worse than no rule, because it looks verified. So the guiding
principle throughout: **no transcript quote → no rule.**

## Workflow at a glance

1. Scope — get the channel, the role/task, and the limits
2. Collect — list the long videos and pull timestamped transcripts
3. (Optional) On-screen — capture what's shown, not just said
4. Extract — per video, write down every step, setting and rule with a quote + timestamp
5. Verify — machine-check every citation against the transcripts
6. Compile — merge into one playbook skill with a self-check loop
7. Test — run it on one real task from the user's business
8. Install

Work in a scratch workspace (e.g. `./yt-skill-work/<skill-name>/`), not inside
the final skill folder: transcripts and notes are raw material and should not
ship with the skill.

---

## 1. Scope

Ask for (in one message, with sensible defaults offered):

- **Channel / playlist / video URLs.**
- **The role or task** the skill is for ("write MLS listing descriptions",
  "edit short-form real-estate reels"). This drives which videos matter and what
  counts as a rule. A channel teaches many things; the skill should do one job.
- **How many videos** — default: long videos (≥ 8 min) most relevant to the
  role, capped at ~25. More videos means more cost and more contradictions to
  reconcile; offer to start small.
- **Skill name** (kebab-case) and **install location** (see step 8).

If the user gave only a link, propose the role yourself from the channel's
titles and confirm before pulling anything.

## 2. Collect videos and transcripts

Pick the first route that works in this environment, and tell the user which
one you used.

**Route A — yt-dlp (free, local).** Requires `yt-dlp` (`pip install yt-dlp`)
and network access to youtube.com.

```bash
python scripts/list_videos.py "<channel-or-playlist-url>" --min-minutes 8 --out WORK/videos.json
# review/trim videos.json with the user (relevance to the role), then:
python scripts/fetch_transcripts.py WORK/videos.json --out WORK/transcripts
```

`fetch_transcripts.py` writes, per video, `<id>.json` (segments with start
seconds) and `<id>.txt` (readable, one line per caption with `[mm:ss]`). It
prefers creator-uploaded captions over auto-captions and records which it got —
auto-captions mishear jargon and numbers, so treat exact figures from them with
suspicion and say so in the rule if it matters.

**Route B — vidIQ MCP tools** (if `vidiq_channel_videos` / `vidiq_video_transcript`
are available). These cost credits: quote the total and get a yes first. Save
results into the same `transcripts/<id>.txt` format (`[mm:ss] text` lines) so
the later scripts work unchanged.

**Route C — user-supplied.** If neither works (e.g. network blocks YouTube),
ask the user to paste or upload transcripts (YouTube's "Show transcript" panel
copies with timestamps). Don't fabricate content from memory of the creator —
your recollection of what someone said is not a citable source.

Skip videos that have no transcript and list them in the final report.

## 3. (Optional) What's shown on screen

Transcripts miss what the teacher *shows*: settings panels, menu paths,
templates, numbers on a slide. For software- or settings-heavy channels this is
often where the real rules live. Ask the user which videos are demo-heavy and
consider doing only those. Then pick a route:

**Option 1 — Gemini (recommended when the user has a key).** Gemini's API accepts
a public YouTube URL as video input, so nothing is downloaded. The user creates
an API key in Google AI Studio (aistudio.google.com → API keys); Google has
offered a free tier, but its limits change, so don't promise "free" or a quota —
point the user to Google's current pricing page if they ask.

```bash
export GEMINI_API_KEY=...   # the user sets this; never ask them to paste it in chat
python scripts/gemini_watch.py WORK/videos.json --out WORK/onscreen --role "<the role>"
```

It writes `WORK/onscreen/<id>.txt` with lines like
`[14:02] [on screen] Settings > Export > Format = JPG`. Long videos are sent in
20-minute windows (`--chunk-minutes`) when their length is known from
`videos.json`; a single `--url` is sent whole (a 75-minute video worked in
testing). Model names change and models get overloaded or retired: `--model`
takes a comma-separated list tried in order, and `--list-models` shows what the
key can call. Only public videos work.

Lines whose timestamp is earlier than the line before are flagged
`# SUSPECT TIMESTAMP` at the top of the file — in testing, Gemini put one answer
at 6:03 that belonged near 7:03. Fix or drop those before citing them.

These notes are **model output, not ground truth**: Gemini can misread small
text or invent a plausible value. Use them to find candidate rules, then
spot-check any rule whose value matters (a number, a setting) by opening the
video at that timestamp, or by grabbing a frame (Option 3). Tell the user which
on-screen rules you spot-checked and which you didn't.

**Option 2 — vidIQ** `vidiq_video_watch` (credits; quote first) for a written
walkthrough of visuals.

**Option 3 — frames, by hand.**
- Download low-res video and grab frames at the timestamps where the speaker
  says things like "click", "set this to", "as you can see":
  `yt-dlp -f "worst[height>=360]" -o WORK/video/%(id)s.%(ext)s <url>` then
  `ffmpeg -ss <sec> -i <file> -frames:v 1 WORK/frames/<id>_<sec>.jpg`, and read
  the images.

On-screen-sourced rules use `Quote: [on screen] <what is visible>` and still
carry a timestamp. If you skipped this step, say so in the generated skill's
Sources section so the user knows the rules are speech-only.

## 4. Extract (one notes file per video)

For each transcript, write `WORK/notes/<id>.md`. Read the whole transcript;
don't skim — the best rules are often asides ("the mistake everyone makes is…").

Capture every:

- **Step** — an ordered action in the teacher's process
- **Setting** — a specific value, default, tool, or configuration
- **Rule** — a do/don't, threshold, or quality bar
- **Warning** — a common mistake and why it fails
- **Example** — a worked before/after the teacher endorses

Use exactly this entry format (the verifier parses it):

```markdown
### R3. Lead the description with the single strongest feature, not the bedroom count
- Type: rule
- Source: [How I Write Listings That Sell](https://www.youtube.com/watch?v=VIDEOID&t=754s) @ 12:34
- Quote: "never open with three bed two bath, open with the one thing they'll remember"
- Why (teacher's reasoning): buyers scroll past spec lists; a hook earns the click
```

Rules for entries:
- The quote is copied verbatim from the transcript (a short span, ≤ 25 words —
  enough to verify, not a reproduction of the video).
- The `t=` value is the caption's start second, rounded down. Timestamp and
  quote must agree; the verifier checks this.
- The heading is *your* paraphrase as an actionable instruction.
- Record the teacher's reasoning when given — it lets the final skill apply the
  rule sensibly to cases the video never covered.
- Don't add rules from your own knowledge here. If you think something
  important is missing, note it separately under "Gaps" for the user.

## 5. Verify citations

```bash
python scripts/verify_citations.py WORK/notes --transcripts WORK/transcripts --onscreen WORK/onscreen
```

It checks each entry's quote appears in that video's transcript within ±45 s
of the cited time (fuzzy, punctuation/case-insensitive). Fix every failure —
correct the timestamp, correct the quote, or delete the entry. Re-run until it
reports 0 failures.

`[on screen]` quotes are checked against the Gemini notes when `--onscreen` is
given (leave it out if you didn't use Gemini). A match only shows the rule agrees
with Gemini's notes, which are themselves model output, so the spot-check from
step 3 still applies. Without `--onscreen`, they're reported as unchecked; check
those yourself.

## 6. Compile the playbook skill

Merge all notes into one skill using `assets/skill_template.md` as the skeleton.

- **Deduplicate**: when several videos teach the same rule, keep one rule with
  all its citations (more citations = stronger signal; mention the count).
- **Conflicts**: when videos disagree (often older vs newer videos), keep the
  newer position by default, mention the older one, and cite both. Don't
  silently pick.
- **Order** steps into the actual workflow the teacher follows, start to finish.
- **Number rules** `R1…Rn` — the self-check loop refers to them by number.
- **Prune to the role.** Drop rules irrelevant to the chosen job; keep a count of
  what was dropped in Sources.
- Keep the generated SKILL.md under ~400 lines. If there are many rules, put the
  full cited list in `references/rules.md` and keep the workflow plus a
  one-line-per-rule checklist in SKILL.md.
- Write the description "pushy" with concrete trigger phrases for the role, so
  the skill actually gets used.

Then re-run the verifier on the compiled files (it accepts any `.md` files):

```bash
python scripts/verify_citations.py OUT/<skill-name> --transcripts WORK/transcripts
```

### The self-check loop (required in every generated skill)

The template includes it; keep it. After producing the work, the generated
skill must:

1. Go through the rule checklist and mark each rule **pass / fail / n.a.**, with
   one line of evidence pointing to the specific part of the output.
2. Fix every fail, then re-check only what changed.
3. Stop after 3 rounds. Report any rule still failing, and why, instead of
   claiming success.
4. Show the user the final checklist (compactly) alongside the work.

Honest n.a. beats a fake pass: a rule that doesn't apply to this task is n.a.

## 7. Test on one real task

Ask the user for one real task from their business (a real listing, a real
email, a real clip). Run the generated skill on it end to end, including the
self-check loop. Show the output and the checklist, and ask what's off.

Common fixes after the test:
- A rule fired where it shouldn't → add the condition the teacher implied.
- Output ignored a rule → move it from references into the SKILL.md checklist.
- Output is generic → the extraction missed examples; pull 2–3 of the teacher's
  worked examples into `references/examples.md` (paraphrased, cited).

One task is a smoke test, not proof. Say that, and suggest a second task of a
different kind if the user wants more confidence.

## 8. Install

Ask where, if not stated:

- **This project only**: `.claude/skills/<skill-name>/` in the repo (commit it
  if the user wants it shared with the repo).
- **All the user's projects**: `~/.claude/skills/<skill-name>/`.
- **Claude.ai / desktop app**: package as a `.skill` file (zip of the folder)
  and give it to the user to upload in their skill settings.

The installed folder contains only: `SKILL.md`, `references/` (cited rules,
examples). Not the raw transcripts, frames or notes.

## Final report to the user

- Videos used (count), videos skipped and why, transcript type (creator vs auto)
- Whether on-screen content was included, by which route, and which on-screen rules you spot-checked
- Rule count, citation verification result (n verified / n total)
- Conflicts found and how they were resolved
- Gaps you noticed that the channel doesn't cover (not filled in by you)
- Test result and the checklist
- Where it's installed and how to invoke it

## A note on the creator's content

Transcripts are the creator's work. Short verbatim quotes for citation plus
paraphrased rules is the intended use; don't copy long passages into the skill,
and keep the skill for the user's own use unless they have the creator's
permission. (This is a cautious default, not legal advice.)
