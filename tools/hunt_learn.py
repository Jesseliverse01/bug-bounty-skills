#!/usr/bin/env python3
"""Self-learning loop for hunting. Stdlib only.

QUALITY.md says what a good agent run looks like in this corpus.
This module makes hunts compound: every hunt outcome, duplicate
check, and owner correction becomes a masked lesson in an
append-only ledger, recall ranks those lessons before the next
hunt, and lessons that keep recurring get promoted as proposals
for QUALITY.md or AGENTS.md. Promotion is a proposal, never an
auto-edit; the owner merges it.

Three feeds, one ledger (JSONL, caller-supplied path, kept
outside this public repo with the hunt records):

- record_hunt(...): what the program did with a finding, plus
  whether the duplicate check ran before and after, whether a
  reproduction and a negative control exist. Claimed severity
  is stored verbatim; nothing here caps or downgrades it.
  Pending stays out of the decided denominator, bounced is
  never-submitted.
- record_dupe(...): one duplicate check and its verdict, so
  the pre-hunt and post-finding checks have a denominator.
- record_correction(...): an owner correction, stored masked,
  so the same miss gets recalled before it repeats.

Lessons are masked before storage (hosts, emails, IPs, tokens,
keys) and a lesson still carrying a secret pattern after
masking is refused, same rule as humanize_learn.

Usage:
  hunt_learn.py record-hunt LEDGER accepted --bug-class idor \
      --severity high --dupe-pre --dupe-post --proof --negctl
  hunt_learn.py record-dupe LEDGER pre clean --context "web2 idor"
  hunt_learn.py record-correction LEDGER "check session storage first"
  hunt_learn.py recall LEDGER "web2 idor session"
  hunt_learn.py stats LEDGER
  hunt_learn.py promote LEDGER
"""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

OUTCOMES = ("accepted", "paid", "duplicate", "closed-known",
            "needs-info", "rejected", "bounced", "pending")
DECIDED = ("accepted", "paid", "duplicate", "closed-known",
           "needs-info", "rejected")
DUPE_PHASES = ("pre", "post")
DUPE_VERDICTS = ("clean", "related", "duplicate", "unchecked")
PROMOTE_AT = 3
SECRET_LEFT = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{16,}|"
    r"AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY)")


def _hash(obj):
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def mask_text(text):
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "<email>", text or "")
    text = re.sub(r"https?://[^\s)]+", "<url>", text)
    text = re.sub(r"\b\d{1,3}(\.\d{1,3}){3}\b", "<ip>", text)
    text = re.sub(r"\b[A-Za-z0-9_\-]{32,}\b", "<token>", text)
    return text


def _lesson(kind, signal, detail, context=""):
    body = {"kind": kind, "signal": signal, "detail": detail,
            "context": context}
    body["fingerprint"] = _hash(body)
    return body


def load_ledger(path):
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(ln) for ln in
            p.read_text(encoding="utf-8").splitlines() if ln.strip()]


def append_ledger(path, rows):
    """Append masked rows; refuse rows still carrying secrets."""
    stored, refused = [], 0
    existing = {r.get("fingerprint") for r in load_ledger(path)}
    with Path(path).open("a", encoding="utf-8") as fh:
        for row in rows:
            masked = mask_text(json.dumps(row, ensure_ascii=False))
            if SECRET_LEFT.search(masked):
                refused += 1
                continue
            row = json.loads(masked)
            row.setdefault("fingerprint", _hash(row))
            if row["fingerprint"] in existing:
                row = dict(row, repeat=True)
            existing.add(row["fingerprint"])
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            stored.append(row)
    return {"stored": len(stored), "refused": refused, "rows": stored}


def _lesson_rows(lessons):
    rows = []
    for x in lessons:
        row = dict(x)
        row["lesson_kind"] = row.pop("kind")
        row["record"] = "lesson"
        rows.append(row)
    return rows


def hunt_lessons(outcome, bug_class="", dupe_pre=False,
                 dupe_post=False, proof=False, negctl=False,
                 feedback="", context=""):
    lessons = []
    where = bug_class or "this bug class"
    if outcome in ("accepted", "paid") and proof and dupe_pre \
            and dupe_post:
        lessons.append(_lesson(
            "hunt-win", "proven-first-accepted",
            f"{where} accepted with reproduction, negative "
            f"control, and duplicate checks on both sides; "
            f"keep this shape", context))
    if outcome == "duplicate":
        lessons.append(_lesson(
            "dupe-gap", "duplicate-outcome",
            f"{where} closed duplicate; the pre-hunt check "
            f"missed a known home, widen it before hunting "
            f"this class again", context))
    if outcome == "closed-known":
        lessons.append(_lesson(
            "dupe-gap", "closed-known",
            f"{where} was already known to the program; "
            f"record the known area and hunt elsewhere",
            context))
    if outcome == "needs-info":
        lessons.append(_lesson(
            "proof-gap", "needs-info",
            "triager asked for more; reproduction or evidence "
            "was thin: " + (feedback or "no feedback recorded"),
            context))
    if outcome == "rejected" and not proof:
        lessons.append(_lesson(
            "proof-gap", "rejected-without-proof",
            f"{where} rejected without a reproduction on "
            f"record; proof first, draft second", context))
    if outcome in DECIDED and not dupe_pre:
        lessons.append(_lesson(
            "dupe-gap", "no-pre-check",
            "hunt ran without a recorded pre-hunt duplicate "
            "check; unchecked is incomplete, never clean",
            context))
    if outcome in DECIDED and proof and not negctl:
        lessons.append(_lesson(
            "proof-gap", "no-negative-control",
            "reproduction had no negative control; show the "
            "normal path beside the bug", context))
    return lessons


def record_hunt(path, outcome, bug_class="", severity="",
                dupe_pre=False, dupe_post=False, proof=False,
                negctl=False, feedback="", context=""):
    if outcome not in OUTCOMES:
        return {"ok": False,
                "error": f"outcome must be one of {OUTCOMES}"}
    row = {"record": "hunt", "outcome": outcome,
           "bug_class": bug_class,
           "severity_claimed": severity,
           "dupe_pre": bool(dupe_pre), "dupe_post": bool(dupe_post),
           "proof": bool(proof), "negative_control": bool(negctl),
           "feedback": feedback, "context": context,
           "fingerprint": _hash({"o": outcome, "b": bug_class,
                                 "c": context, "f": feedback})}
    lessons = hunt_lessons(outcome, bug_class, dupe_pre, dupe_post,
                           proof, negctl, feedback, context)
    stored = append_ledger(path, [row] + _lesson_rows(lessons))
    return {"ok": True, "outcome": outcome,
            "decided": outcome in DECIDED,
            "severity_claimed": severity,
            "lessons": lessons, "stored": stored["stored"],
            "refused": stored["refused"]}


def record_dupe(path, phase, verdict, context=""):
    if phase not in DUPE_PHASES:
        return {"ok": False,
                "error": f"phase must be one of {DUPE_PHASES}"}
    if verdict not in DUPE_VERDICTS:
        return {"ok": False,
                "error": f"verdict must be one of {DUPE_VERDICTS}"}
    row = {"record": "dupe", "phase": phase, "verdict": verdict,
           "context": context,
           "fingerprint": _hash({"p": phase, "v": verdict,
                                 "c": context})}
    lessons = []
    if verdict == "unchecked":
        lessons.append(_lesson(
            "dupe-gap", f"unchecked-{phase}",
            f"{phase}-hunt duplicate check left unchecked; "
            f"an unchecked corpus is incomplete, never clean",
            context))
    if verdict == "duplicate" and phase == "post":
        lessons.append(_lesson(
            "dupe-gap", "found-at-post-check",
            "duplicate surfaced only at the post-finding "
            "check; the pre-hunt check needs this home",
            context))
    stored = append_ledger(path, [row] + _lesson_rows(lessons))
    return {"ok": True, "phase": phase, "verdict": verdict,
            "lessons": lessons, "stored": stored["stored"],
            "refused": stored["refused"]}


def record_correction(path, text, context=""):
    lesson = _lesson("owner-correction", "correction",
                     text.strip(), context)
    stored = append_ledger(path, _lesson_rows([lesson]))
    return {"ok": stored["refused"] == 0,
            "lessons": [lesson] if stored["stored"] else [],
            "stored": stored["stored"],
            "refused": stored["refused"]}


def recall(path, context="", limit=5):
    """Rank lessons for the next hunt: frequency, then context."""
    rows = [r for r in load_ledger(path)
            if r.get("record") == "lesson"]
    counts = Counter(r.get("fingerprint") for r in rows)
    terms = set(re.findall(r"\w+", (context or "").lower()))
    best = {}
    for row in rows:
        fp = row.get("fingerprint")
        hay = (row.get("context") or "") + " " + \
            (row.get("detail") or "")
        overlap = len(terms & set(re.findall(r"\w+", hay.lower())))
        score = counts[fp] * 2 + overlap
        if fp not in best or score > best[fp]["score"]:
            best[fp] = {**row, "score": score, "seen": counts[fp]}
    ranked = sorted(best.values(), key=lambda r: -r["score"])
    return {"lessons": ranked[:limit],
            "denominator": len(rows), "distinct": len(best)}


def stats(path):
    rows = load_ledger(path)
    hunts = [r for r in rows if r.get("record") == "hunt"]
    dupes = [r for r in rows if r.get("record") == "dupe"]
    decided = [r for r in hunts if r["outcome"] in DECIDED]
    accepted = [r for r in decided
                if r["outcome"] in ("accepted", "paid")]
    dup_out = [r for r in decided
               if r["outcome"] in ("duplicate", "closed-known")]
    return {
        "records": len(rows),
        "hunts": len(hunts),
        "outcomes": dict(Counter(r["outcome"] for r in hunts)),
        "decided_denominator": len(decided),
        "pending_excluded": sum(1 for r in hunts
                                if r["outcome"] == "pending"),
        "bounced_never_submitted": sum(
            1 for r in hunts if r["outcome"] == "bounced"),
        "accepted_of_decided": (round(len(accepted) / len(decided), 3)
                                if decided else None),
        "duplicate_of_decided": (round(len(dup_out) / len(decided), 3)
                                 if decided else None),
        "proof_of_decided": (round(
            sum(1 for r in decided if r.get("proof"))
            / len(decided), 3) if decided else None),
        "dupe_checks": dict(Counter(
            f"{r['phase']}:{r['verdict']}" for r in dupes)),
        "lessons": sum(1 for r in rows
                       if r.get("record") == "lesson"),
    }


def promote(path, threshold=PROMOTE_AT):
    """Recurring lessons become QUALITY.md / AGENTS.md proposals.

    A proposal is text for the owner to merge. Nothing here edits
    QUALITY.md or AGENTS.md by itself.
    """
    rows = [r for r in load_ledger(path)
            if r.get("record") == "lesson"]
    counts = Counter(r.get("fingerprint") for r in rows)
    proposals, seen = [], set()
    for row in rows:
        fp = row.get("fingerprint")
        if fp in seen or counts[fp] < threshold:
            continue
        seen.add(fp)
        target = ("AGENTS.md gates"
                  if row.get("lesson_kind") == "dupe-gap"
                  else "QUALITY.md self-learning")
        proposals.append({
            "signal": row.get("signal"), "seen": counts[fp],
            "target": target,
            "proposal": f"- {row.get('detail')} "
                        f"(seen {counts[fp]}x in the ledger)",
            "merge": "owner decision, never auto-applied"})
    return {"proposals": proposals, "threshold": threshold,
            "denominator": len(rows)}


def auto_pipeline(bundle):
    """One call: feed what happened, get lessons for what is next."""
    bundle = bundle or {}
    path = bundle.get("ledger") or "hunt-ledger.jsonl"
    out = {"ledger": path}
    if bundle.get("outcome"):
        out["hunt"] = record_hunt(
            path, bundle["outcome"], bundle.get("bug_class", ""),
            bundle.get("severity", ""), bundle.get("dupe_pre", False),
            bundle.get("dupe_post", False), bundle.get("proof", False),
            bundle.get("negative_control", False),
            bundle.get("feedback", ""), bundle.get("context", ""))
    if bundle.get("dupe_phase"):
        out["dupe"] = record_dupe(
            path, bundle["dupe_phase"],
            bundle.get("dupe_verdict", "unchecked"),
            bundle.get("context", ""))
    if bundle.get("correction"):
        out["correction"] = record_correction(
            path, bundle["correction"], bundle.get("context", ""))
    out["recall"] = recall(path, bundle.get("context", ""))
    out["stats"] = stats(path)
    out["promote"] = promote(path)
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("record-hunt")
    sp.add_argument("ledger")
    sp.add_argument("outcome")
    sp.add_argument("--bug-class", default="")
    sp.add_argument("--severity", default="")
    sp.add_argument("--dupe-pre", action="store_true")
    sp.add_argument("--dupe-post", action="store_true")
    sp.add_argument("--proof", action="store_true")
    sp.add_argument("--negctl", action="store_true")
    sp.add_argument("--feedback", default="")
    sp.add_argument("--context", default="")
    sp = sub.add_parser("record-dupe")
    sp.add_argument("ledger")
    sp.add_argument("phase")
    sp.add_argument("verdict")
    sp.add_argument("--context", default="")
    sp = sub.add_parser("record-correction")
    sp.add_argument("ledger")
    sp.add_argument("text")
    sp.add_argument("--context", default="")
    for name in ("recall", "stats", "promote"):
        sp = sub.add_parser(name)
        sp.add_argument("ledger")
        sp.add_argument("args", nargs="*")
        sp.add_argument("--context", default="")
    a = p.parse_args(argv)
    if a.cmd == "record-hunt":
        out = record_hunt(a.ledger, a.outcome, a.bug_class,
                          a.severity, a.dupe_pre, a.dupe_post,
                          a.proof, a.negctl, a.feedback, a.context)
    elif a.cmd == "record-dupe":
        out = record_dupe(a.ledger, a.phase, a.verdict, a.context)
    elif a.cmd == "record-correction":
        out = record_correction(a.ledger, a.text, a.context)
    elif a.cmd == "recall":
        out = recall(a.ledger, " ".join(a.args) or a.context)
    elif a.cmd == "stats":
        out = stats(a.ledger)
    else:
        out = promote(a.ledger)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
