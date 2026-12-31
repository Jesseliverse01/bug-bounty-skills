#!/usr/bin/env python3
"""Self-learning loop for humanized draft writing. Stdlib only.

DESIGN.md says how a draft should read. This module makes the
standard compound: every edit, lint run, and report outcome becomes
a masked lesson in an append-only ledger, recall ranks those
lessons before the next draft, and lessons that keep recurring get
promoted as proposals for DESIGN.md or the lint list. Promotion is
a proposal, never an auto-edit; the owner merges it.

Three feeds, one ledger (JSONL, caller-supplied path):

- record_edit(before, after): what the humanizer pass or the owner
  changed. Lint findings that disappeared become pattern lessons,
  findings introduced become warnings, and protected material
  (numbers, code spans, quotations, claimed severity) that moved
  is flagged, never learned as a style win.
- record_lint(text): one lint run as data, clean or not, so the
  clean rate has a denominator instead of a vibe.
- record_outcome(draft, outcome, feedback): what the program did
  with the report. Pending is excluded from the denominator,
  bounced is never-submitted, same semantics as outcome_ledger.

Lessons are masked before storage (hosts, emails, IPs, tokens,
cookies, keys) and a lesson still carrying a secret pattern after
masking is refused, same rule as evidence_verifier lessons.

Usage:
  humanize_learn.py record-edit LEDGER before.md after.md
  humanize_learn.py record-lint LEDGER draft.md
  humanize_learn.py record-outcome LEDGER draft.md accepted
  humanize_learn.py recall LEDGER "report web2 idor"
  humanize_learn.py stats LEDGER
  humanize_learn.py promote LEDGER
"""
import argparse
import difflib
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

try:  # repo layout with the machine modules present
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import ai_slop_lint  # noqa: E402
    import evidence_verifier  # noqa: E402
except ImportError:  # standalone drop-in: embedded fallbacks
    class _Lint:
        STOCK = ["delve", "tapestry", "pivotal", "landscape",
                 "leverage", "utilize", "furthermore", "moreover",
                 "notably", "crucial", "robust", "seamless",
                 "comprehensive", "in conclusion"]
        OPENERS = [r"^\s*in today'?s\b", r"^\s*when it comes to\b",
                   r"^\s*let'?s (?:dive|explore|unpack)\b"]

        @staticmethod
        def lint(text):
            prose = re.sub(r"```.*?```", "", text, flags=re.S)
            out = []
            for i, line in enumerate(prose.splitlines(), 1):
                low = line.lower()
                if re.search(r"\bnot (?:just |only )?[^.,;]{2,60},? but\b", low):
                    out.append({"line": i, "rule": "not-x-but-y",
                                "text": line.strip()[:100]})
                if "\u2014" in line:
                    out.append({"line": i, "rule": "em-dash",
                                "text": line.strip()[:100]})
                if re.match(r"\s*[-*]\s+\*\*[^*]{2,40}:\*\*", line):
                    out.append({"line": i, "rule": "bold-label",
                                "text": line.strip()[:100]})
                for pat in _Lint.OPENERS:
                    if re.search(pat, low):
                        out.append({"line": i, "rule": "staged-opener",
                                    "text": line.strip()[:100]})
                for w in _Lint.STOCK:
                    if re.search(r"\b" + re.escape(w) + r"\b", low):
                        out.append({"line": i,
                                    "rule": "stock-word:" + w,
                                    "text": line.strip()[:100]})
            return out

    class _Mask:
        SECRET_LEFT = re.compile(
            r"(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{16,}|"
            r"AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY)")

        @staticmethod
        def mask_text(text, extra_secrets=None):
            text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "<email>", text)
            text = re.sub(r"https?://[^\s)]+", "<url>", text)
            text = re.sub(r"\b\d{1,3}(\.\d{1,3}){3}\b", "<ip>", text)
            text = re.sub(r"\b[A-Za-z0-9_\-]{32,}\b", "<token>", text)
            return text

    ai_slop_lint = _Lint
    evidence_verifier = _Mask

OUTCOMES = ("accepted", "paid", "duplicate", "closed-known",
            "needs-info", "rejected", "bounced", "pending")
# Pending and bounced never enter the outcome denominator.
DECIDED = ("accepted", "paid", "duplicate", "closed-known",
           "needs-info", "rejected")
SEVERITIES = ("critical", "high", "medium", "low", "informational")
PROMOTE_AT = 3


def _hash(obj):
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _protected(text):
    """Material DESIGN.md says never moves in a style pass."""
    return {
        "numbers": sorted(re.findall(r"\b\d[\d.,]*\b", text)),
        "code": sorted(re.findall(r"`[^`]+`", text)),
        "quotes": sorted(re.findall(r'"[^"]{4,}"', text)),
        "severity": sorted({s for s in SEVERITIES
                            if re.search(r"\b" + s + r"\b",
                                         text.lower())}),
    }


def _mask_or_refuse(text):
    masked = evidence_verifier.mask_text(text or "")
    if evidence_verifier.SECRET_LEFT.search(masked):
        return None
    return masked


def _lesson(kind, signal, detail, context=""):
    body = {"kind": kind, "signal": signal, "detail": detail,
            "context": context}
    body["fingerprint"] = _hash(body)
    return body


def edit_lessons(before, after, context=""):
    """Lessons from one before/after pair. Pure, no storage."""
    lessons, warnings = [], []
    lint_before = Counter(f["rule"] for f in ai_slop_lint.lint(before))
    lint_after = Counter(f["rule"] for f in ai_slop_lint.lint(after))
    for rule, count in sorted(lint_before.items()):
        gone = count - lint_after.get(rule, 0)
        if gone > 0:
            lessons.append(_lesson(
                "pattern-cut", rule,
                f"edit removed {gone} {rule} finding(s); "
                f"cut this pattern before lint", context))
    for rule, count in sorted(lint_after.items()):
        added = count - lint_before.get(rule, 0)
        if added > 0:
            warnings.append(_lesson(
                "pattern-added", rule,
                f"edit introduced {added} {rule} finding(s); "
                f"the pass made prose worse here", context))
    prot_before, prot_after = _protected(before), _protected(after)
    moved = [k for k in prot_before
             if prot_before[k] != prot_after[k]]
    if moved:
        warnings.append(_lesson(
            "protected-moved", ",".join(moved),
            "protected material changed in a style pass: "
            + ", ".join(moved)
            + "; fix facts in the open, never learn this as style",
            context))
    diff = [ln for ln in difflib.unified_diff(
        before.splitlines(), after.splitlines(), lineterm="")
        if ln[:1] in "+-" and ln[:2] not in ("++", "--")]
    if diff and not lessons and not warnings:
        lessons.append(_lesson(
            "edit-kept", "plain-edit",
            f"{len(diff)} changed line(s) kept lint clean and "
            f"protected material intact", context))
    return {"lessons": lessons, "warnings": warnings,
            "lint_before": dict(lint_before),
            "lint_after": dict(lint_after),
            "protected_moved": moved,
            "changed_lines": len(diff)}


def load_ledger(path):
    p = Path(path)
    if not p.exists():
        return []
    rows = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def append_ledger(path, rows):
    """Append masked rows; refuse rows still carrying secrets."""
    stored, refused = [], 0
    existing = {r.get("fingerprint") for r in load_ledger(path)}
    with Path(path).open("a", encoding="utf-8") as fh:
        for row in rows:
            masked = _mask_or_refuse(json.dumps(row, ensure_ascii=False))
            if masked is None:
                refused += 1
                continue
            row = json.loads(masked)
            row.setdefault("fingerprint", _hash(row))
            if row["fingerprint"] in existing:
                row = dict(row, repeat=True)
            existing.add(row["fingerprint"])
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            stored.append(row)
    return {"stored": len(stored), "refused": refused,
            "rows": stored}


def record_edit(path, before, after, context=""):
    result = edit_lessons(before, after, context)
    rows = []
    for tag, group in (("lesson", result["lessons"]),
                       ("warning", result["warnings"])):
        for x in group:
            row = dict(x)
            row["lesson_kind"] = row.pop("kind")
            row["tag"] = tag
            row["record"] = "edit"
            rows.append(row)
    stored = append_ledger(path, rows)
    return {**result, "stored": stored["stored"],
            "refused": stored["refused"]}


def record_lint(path, text, context=""):
    findings = ai_slop_lint.lint(text)
    row = {"record": "lint", "clean": not findings,
           "rules": dict(Counter(f["rule"] for f in findings)),
           "context": context,
           "fingerprint": _hash({"t": text, "c": context})}
    stored = append_ledger(path, [row])
    return {"clean": row["clean"], "rules": row["rules"],
            "stored": stored["stored"]}


def record_outcome(path, draft, outcome, feedback="", context=""):
    if outcome not in OUTCOMES:
        return {"ok": False,
                "error": f"outcome must be one of {OUTCOMES}"}
    findings = ai_slop_lint.lint(draft)
    row = {"record": "outcome", "outcome": outcome,
           "lint_clean_at_submit": not findings,
           "rules_at_submit": dict(Counter(f["rule"]
                                           for f in findings)),
           "feedback": feedback, "context": context,
           "fingerprint": _hash({"d": draft, "o": outcome})}
    lessons = []
    if outcome in ("accepted", "paid") and not findings:
        lessons.append(_lesson(
            "outcome-win", "lint-clean-accepted",
            "lint-clean draft was accepted; keep this shape",
            context))
    if outcome == "needs-info":
        lessons.append(_lesson(
            "outcome-gap", "needs-info",
            "triager asked for more; repro or evidence section "
            "was thin: " + (feedback or "no feedback recorded"),
            context))
    stored = append_ledger(
        path, [row] + [dict(record="edit", lesson_kind=x.pop("kind"), **x) for x in lessons])
    return {"ok": True, "outcome": outcome,
            "decided": outcome in DECIDED,
            "lessons": lessons, "stored": stored["stored"],
            "refused": stored["refused"]}


def recall(path, context="", limit=5):
    """Rank lessons for the next draft: frequency, then context."""
    rows = [r for r in load_ledger(path) if r.get("record") == "edit"]
    counts = Counter(r.get("fingerprint") for r in rows)
    terms = set(re.findall(r"\w+", (context or "").lower()))
    best = {}
    for row in rows:
        fp = row.get("fingerprint")
        overlap = len(terms & set(re.findall(
            r"\w+", (row.get("context") or "").lower())))
        score = counts[fp] * 2 + overlap
        if fp not in best or score > best[fp]["score"]:
            best[fp] = {**row, "score": score,
                        "seen": counts[fp]}
    ranked = sorted(best.values(), key=lambda r: -r["score"])
    return {"lessons": ranked[:limit],
            "denominator": len(rows),
            "distinct": len(best)}


def stats(path):
    rows = load_ledger(path)
    lints = [r for r in rows if r.get("record") == "lint"]
    outcomes = [r for r in rows if r.get("record") == "outcome"]
    decided = [r for r in outcomes if r["outcome"] in DECIDED]
    clean_decided = [r for r in decided
                     if r.get("lint_clean_at_submit")]
    accepted = [r for r in decided
                if r["outcome"] in ("accepted", "paid")]
    return {
        "records": len(rows),
        "lint_runs": len(lints),
        "lint_clean": sum(1 for r in lints if r.get("clean")),
        "lint_clean_rate": (round(
            sum(1 for r in lints if r.get("clean")) / len(lints), 3)
            if lints else None),
        "outcomes": dict(Counter(r["outcome"] for r in outcomes)),
        "decided_denominator": len(decided),
        "pending_excluded": sum(1 for r in outcomes
                                if r["outcome"] == "pending"),
        "accepted_of_decided": (round(len(accepted) / len(decided), 3)
                                if decided else None),
        "lint_clean_of_decided": (round(
            len(clean_decided) / len(decided), 3) if decided else None),
        "top_rules": Counter(
            rule for r in lints for rule in r.get("rules", {})
        ).most_common(5),
    }


def promote(path, threshold=PROMOTE_AT):
    """Recurring lessons become DESIGN.md / lint proposals.

    A proposal is text for the owner to merge. Nothing here edits
    DESIGN.md or the lint list by itself.
    """
    rows = [r for r in load_ledger(path) if r.get("record") == "edit"]
    counts = Counter(r.get("fingerprint") for r in rows)
    proposals, seen = [], set()
    for row in rows:
        fp = row.get("fingerprint")
        if fp in seen or counts[fp] < threshold:
            continue
        seen.add(fp)
        target = ("machine/ai_slop_lint.py stock/rule list"
                  if row.get("lesson_kind") == "pattern-cut"
                  else "DESIGN.md patterns to cut")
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
    path = bundle.get("ledger") or "humanize-ledger.jsonl"
    out = {"ledger": path}
    if bundle.get("before") is not None and bundle.get("after"):
        out["edit"] = record_edit(path, bundle["before"],
                                  bundle["after"],
                                  bundle.get("context", ""))
    if bundle.get("draft"):
        out["lint"] = record_lint(path, bundle["draft"],
                                  bundle.get("context", ""))
    if bundle.get("outcome"):
        out["outcome"] = record_outcome(
            path, bundle.get("draft", ""), bundle["outcome"],
            bundle.get("feedback", ""), bundle.get("context", ""))
    out["recall"] = recall(path, bundle.get("context", ""))
    out["stats"] = stats(path)
    out["promote"] = promote(path)
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("record-edit", "record-lint", "record-outcome",
                 "recall", "stats", "promote"):
        sp = sub.add_parser(name)
        sp.add_argument("ledger")
        sp.add_argument("args", nargs="*")
        sp.add_argument("--context", default="")
    a = p.parse_args(argv)
    read = lambda f: Path(f).read_text(encoding="utf-8",  # noqa: E731
                                       errors="replace")
    if a.cmd == "record-edit":
        out = record_edit(a.ledger, read(a.args[0]), read(a.args[1]),
                          a.context)
    elif a.cmd == "record-lint":
        out = record_lint(a.ledger, read(a.args[0]), a.context)
    elif a.cmd == "record-outcome":
        out = record_outcome(a.ledger, read(a.args[0]), a.args[1],
                             a.args[2] if len(a.args) > 2 else "",
                             a.context)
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
