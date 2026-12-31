# Draft writing design

How drafts written from this corpus should read, so a finding
report, a README change, or a message to a program sounds like
the hunter wrote it. The rules follow the humanizer skill kept
in the successor repo vulnexgg at `skills/curated/humanizer/`
(blader/humanizer v5.0.2, MIT). This file is the short operating
version for this repo. When the two disagree, the skill wins for
English prose. Indonesian drafts follow the same shape with the
owner's register on top.

This repo is a training and duplicate-check corpus. Most skill
text here is upstream writing kept verbatim under its own
license, and the pass in this file never rewrites that. It
governs new writing: curated skills, notes, drafts, and reports
built from the corpus.

## What the pass is for

A triager reads hundreds of reports. Ours should sound like an
engineer who ran the test and is telling another engineer what
happened. Plain sentences, facts in the order they were
observed, no sales pitch. The pass changes how the draft reads.
It never changes what the draft claims.

This is a writing standard. It does not promise that any
detector will score the text one way or the other, and nobody
should write toward a detector. Write toward the reader.

## What never changes in the pass

Copy these exactly, character for character:

- Code, commands, paths, URLs, and payloads.
- Numbers, dates, amounts, block heights, and version strings.
- Direct quotations, including their punctuation.
- Names of people, programs, contracts, and files.
- The claimed severity and the strength of the conclusion.
- Requests, deadlines, and exceptions the reader must act on.
- The line between a cause and a correlation, a plan and a
  promise, an attempt and a result.

If a sentence is wrong on the facts, fix the facts in the open
and say so in the handoff. A style pass is the wrong place to
quietly move a claim. A gate may flag severity and ask for more
evidence beside the claim. It never overwrites the claimed
severity.

## Draft shape for a finding report

1. Title that names the bug and the surface, in plain words.
2. One line on how it was found, with own test accounts where
   that is true.
3. What happens, in observed order.
4. Impact, measured where it can be measured.
5. Reproduction steps a triager can run without guessing.
6. Negative control, showing the same path behaving normally.
7. Evidence list, hashes and files, nothing decorative.
8. Severity basis in the program's own language.

A finding without a reproduction is a note, and the draft says
so plainly instead of dressing the note up as a report. Stop at
the draft. Sending, replying, and closing stay with the owner.

## Voice

Write to one reader. A report goes to a triager. A curated skill
goes to the next hunter who clones the repo. A message to the
owner goes in the owner's register, short and direct.

Keep the writer's real reactions where they carry information.
Frustration after a long repro is information. So is
uncertainty. Cutting both makes the text sound generated even
when every fact is right.

Odd details stay. The endpoint that only breaks on Tuesdays,
the error string nobody documented, the step that needed two
tries. Those details are how a reader knows a person was there.

## Patterns to cut on sight

- Contrast staging. Delete the half nobody argued against and
  state the point once.
- One-line closers that repeat the paragraph as a verdict.
- Staged openers that announce the topic before saying anything.
- Forced triads where two items, or four, would be honest.
- Em dashes as decoration. Use a comma, a period, or brackets.
- Bold labels starting every bullet. Headings and plain bullets
  carry structure fine on their own.
- Inflated claims. If the proof shows one account, the draft
  says one account.
- Stock filler words. The lint list in `tools/humanize_learn.py`
  names the usual ones.
- Chatbot residue at the edges of the text, greetings and sign
  offs the writer never typed.
- Hedging stacked on hedging. One honest qualifier beats three.

Keep a pattern when it is doing real work. A true correction
needs both halves. A deliberate short sentence after a long one
is rhythm. The rule is to notice, then decide.

## The pass, step by step

1. Read the whole draft before touching a line. Find the point
   and the paragraphs that make the same move twice.
2. Mark the protected material listed above. It does not move.
3. Rewrite the passages that sound staged. Merge, split, or
   reorder where the order fights the reader.
4. Read the result aloud, or close enough. If the writer would
   not say it to this reader, rewrite it again.
5. Compare against the original. Quotations, numbers, severity,
   and the conclusion must match exactly.
6. Run the lint through the loop tool and record the run. Fix
   what it flags or write down why a flag stays.

```bash
python3 tools/humanize_learn.py record-lint /tmp/humanize.jsonl draft.md
```

The lint is a gate with a denominator. A draft that never ran
it is labelled NOT RUN in the handoff. A clean lint means the
known tells are absent. It says nothing about whether the
finding is real. Reproduction and scope decide that, earlier.

## Indonesian drafts

Same shape, owner's register. Short sentences. Technical terms
stay in English where that is how hunters here talk. Slang from
the owner stays when the owner wrote it, and stays out when the
reader is a program team. Numbers and code follow the same
protection rules.

## The loop that keeps learning

This file is not static. `tools/humanize_learn.py` turns every
draft cycle into masked lessons in an append-only ledger, so
the standard compounds instead of resetting each session. The
same loop runs in vulnexgg and attack-tools. Here it ships
standalone, stdlib only, with its lint and masking built in:

1. Before drafting, recall: `humanize_learn.py recall LEDGER
   "report web2"` ranks lessons from past edits and outcomes
   for this kind of draft. Read them before the first line.
2. After the pass, record the edit: `record-edit LEDGER
   before.md after.md`. Lint patterns the edit removed become
   pattern lessons. Protected material that moved becomes a
   warning, never a style win.
3. Record the lint run either way: `record-lint LEDGER
   draft.md`. Clean rate needs a denominator.
4. When the program answers, record it: `record-outcome LEDGER
   draft.md accepted`. Pending stays out of the denominator,
   bounced is never-submitted, needs-info becomes a gap lesson
   with the triager feedback attached.
5. Lessons seen three times or more get promoted as proposals
   for this file or the lint list: `promote LEDGER`. A proposal
   is text for the owner to merge. Nothing auto-edits this
   file.

Lessons are masked before storage, hosts, emails, IPs, tokens,
cookies, and keys, and a lesson still carrying a secret pattern
after masking is refused. The ledger lives outside the repo
with the hunt records, never in this public tree. The loop
learns from what gets recorded, so recording each cycle is
part of the pass, not an extra chore after it.
