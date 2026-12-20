---
name: {{skill-name}}
description: {{What the role does, in one sentence}}, following the method taught by {{creator/channel}}. Use this whenever the user asks to {{concrete trigger phrases: "write a listing description", "draft a just-listed email", ...}}, even if they don't mention {{creator}} by name.
---

# {{Skill title}}

Playbook for **{{role/task}}**, built from {{N}} videos by {{creator}}
({{channel URL}}). Every rule below cites the video and minute it came from;
follow the link to check it.

## Before you start

Inputs to gather from the user (ask only for what's missing):
- {{input 1}}
- {{input 2}}

## Workflow

1. **{{Step name}}** — {{what to do}}. ([{{video}} @ mm:ss](https://www.youtube.com/watch?v=ID&t=Ns))
2. ...

## Settings and defaults

| Setting | Value | Source |
|---|---|---|
| {{setting}} | {{value}} | [{{video}} @ mm:ss](https://www.youtube.com/watch?v=ID&t=Ns) |

## Rules

<!-- One entry per rule. Keep this format: the verifier parses Source + Quote. -->

### R1. {{Actionable instruction}}
- Source: [{{video title}}](https://www.youtube.com/watch?v=ID&t=Ns) @ mm:ss
- Quote: "{{short verbatim span}}"
- Why: {{teacher's reasoning}}

<!-- If there are many rules, move the full entries to references/rules.md and
     keep only the checklist below in this file. -->

## Self-check loop (run after every piece of work, before handing it back)

1. Go through the checklist. Mark each rule **pass / fail / n.a.** with one line
   of evidence pointing at the exact part of your output.
2. Fix every **fail**. Re-check only what changed.
3. Repeat at most 3 rounds. If a rule still fails, stop and tell the user which
   one and why — don't call the work done.
4. Return the work plus a compact checklist (failures and n.a. listed; passes
   can be summarized as a count).

Checklist:
- [ ] R1 — {{one-line test}}
- [ ] R2 — ...

## Sources

- {{N}} videos used; {{M}} skipped ({{reasons}}).
- Transcripts: {{creator captions / auto captions / mixed}}. Auto-caption numbers
  were {{double-checked / not double-checked}}.
- On-screen content: {{included for videos X, Y / not included — rules are speech-only}}.
- Conflicts between videos: {{list and resolution, or "none found"}}.
- Rules dropped as out of scope for this role: {{count}}.
- Not covered by the channel (gaps — ask the user rather than guessing): {{list}}.
