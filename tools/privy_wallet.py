#!/usr/bin/env python3
"""Privy connect-wallet lane: plan and validate only. Stdlib only.

Some hunts need a wallet connected through Privy before the
surface under test opens up. This module writes the plan for
that connect step and checks a plan against the repo gates
before anyone runs it. It opens no network connection, loads
no Privy SDK, and signs nothing. A live connect stays labelled
NOT RUN here; the owner runs it with an own test account when
the plan says the gates pass.

Three flows, one plan shape:

- embedded-email-otp: Privy creates an embedded wallet after
  the owner enters a one-time code sent to an own test email.
  The code goes into the Privy prompt only. It never lands in
  chat, in this repo, or in a ledger.
- external-wallet: the owner connects an own test wallet from
  a wallet app. No seed phrase and no private key gets typed
  anywhere for this lane.
- session-signer: a scoped signer acts for the test wallet
  for a short window, limited to named actions, then gets
  revoked. Least privilege is a plan field, checked here.

Gates, same as AGENTS.md: program scope confirmed first, own
test accounts only, CAPTCHA, phone, KYC, and payment stop for
the owner, credentials referenced by env var name only, and
value-bearing signing stops for owner approval. Evidence
records carry the wallet address and live outside this public
repo with the hunt records.

Usage:
  privy_wallet.py plan --flow embedded-email-otp \
      --program example-program --target app.example.com \
      --scope-confirmed --test-account --env PRIVY_APP_ID
  privy_wallet.py plan --flow session-signer \
      --program example-program --target app.example.com \
      --scope-confirmed --test-account \
      --wallet-address 0x0000000000000000000000000000000000000001 \
      --action sign-message --signer-scope sign-message \
      --signer-expiry-minutes 60
  privy_wallet.py validate plan.json
  privy_wallet.py evidence --plan plan.json \
      --wallet-address 0x0000000000000000000000000000000000000001 \
      --ledger /tmp/privy-evidence.jsonl
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

FLOWS = ("embedded-email-otp", "external-wallet", "session-signer")
ACTIONS = ("connect", "sign-message", "sign-typed-data",
           "send-transaction", "session-signer-create",
           "session-signer-revoke")
HARD_STOPS = ("captcha", "phone", "kyc", "payment")
ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")
WALLET_ADDRESS = re.compile(r"^0x[0-9a-fA-F]{40}$")
TX_HASH = re.compile(r"^0x[0-9a-fA-F]{64}$")
SECRET_LEFT = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{16,}|"
    r"AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|"
    r"\b0x[0-9a-fA-F]{64}\b|\b[0-9a-fA-F]{64}\b)")
SECRET_WORDS = re.compile(
    r"(?i)\b(private[ _-]?key|seed[ _-]?phrase|mnemonic|"
    r"otp[ _-]?code|password|app[ _-]?secret)\s*[:=]")
SECRET_FIELDS = ("private_key", "seed_phrase", "mnemonic",
                 "otp_code", "password", "secret_value",
                 "token_value", "key_value")
DEFAULT_ENV = {
    "embedded-email-otp": ["PRIVY_APP_ID"],
    "external-wallet": [],
    "session-signer": ["PRIVY_APP_ID", "PRIVY_APP_SECRET"],
}
FLOW_STEPS = {
    "embedded-email-otp": [
        "confirm the target sits inside the published program scope",
        "open the target with an own test account",
        "start Privy login with the own test email",
        "owner types the one-time code into the Privy prompt only",
        "record the embedded wallet address in the evidence record",
        "run only the planned actions, then log out",
    ],
    "external-wallet": [
        "confirm the target sits inside the published program scope",
        "open the target with an own test account",
        "owner connects an own test wallet from the wallet app",
        "check the connected address matches the evidence record",
        "run only the planned actions, then disconnect",
    ],
    "session-signer": [
        "confirm the target sits inside the published program scope",
        "connect the own test wallet through Privy",
        "create the session signer with the planned scope and expiry",
        "run only the planned actions inside that scope",
        "revoke the session signer and record the revocation",
        "record the wallet address in the evidence record",
    ],
}
MAX_SIGNER_MINUTES = 1440


def _hash(obj):
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def secret_problems(obj, path="plan"):
    """Refuse secret values anywhere in a plan or record.

    Env var names pass. Values fail. A transaction hash field
    is the one 64-hex string allowed, named as a hash.
    """
    problems = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            low = str(key).lower()
            if low in SECRET_FIELDS:
                problems.append(
                    f"{path}.{key}: secret field refused, "
                    "reference an env var name only")
                continue
            if low in ("tx_hash", "transaction_hash"):
                if value and not TX_HASH.match(str(value)):
                    problems.append(
                        f"{path}.{key}: not a transaction hash")
                continue
            problems.extend(secret_problems(value, f"{path}.{key}"))
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            problems.extend(secret_problems(value, f"{path}[{i}]"))
    elif isinstance(obj, str):
        if SECRET_LEFT.search(obj) or SECRET_WORDS.search(obj):
            problems.append(
                f"{path}: secret pattern refused, values never "
                "enter a plan, chat, or this repo")
        if "=" in obj and ENV_NAME.match(obj.split("=", 1)[0]):
            problems.append(
                f"{path}: env var value refused, name only")
    return problems


def build_plan(flow, program="", target="", chain="",
               scope_confirmed=False, test_account=False,
               wallet_address="", env_names=None, actions=None,
               value_bearing=False, owner_approved_value=False,
               blockers=None, signer_scope=None,
               signer_expiry_minutes=0):
    env_names = list(env_names or DEFAULT_ENV.get(flow, []))
    actions = list(actions or ["connect"])
    blockers = list(blockers or [])
    signer_scope = list(signer_scope or [])
    value_bearing = bool(value_bearing
                         or "send-transaction" in actions)
    plan = {
        "record": "privy-connect-plan",
        "flow": flow,
        "program": program,
        "target": target,
        "chain": chain,
        "scope_confirmed": bool(scope_confirmed),
        "test_account": bool(test_account),
        "wallet_address": wallet_address,
        "env_var_names": env_names,
        "actions": actions,
        "value_bearing": value_bearing,
        "owner_approved_value": bool(owner_approved_value),
        "hard_stop_blockers": blockers,
        "signer_scope": signer_scope,
        "signer_expiry_minutes": int(signer_expiry_minutes or 0),
        "steps": FLOW_STEPS.get(flow, []),
        "live_connect": "NOT RUN",
        "evidence": {
            "wallet_address": wallet_address,
            "ledger": "outside this public repo",
            "live_connect": "NOT RUN",
        },
    }
    plan["fingerprint"] = _hash(
        {k: v for k, v in plan.items() if k != "steps"})
    verdict = validate_plan(plan)
    plan["status"] = verdict["status"]
    plan["problems"] = verdict["problems"]
    plan["stops"] = verdict["stops"]
    return plan


def validate_plan(plan):
    """Check a plan dict against the lane gates. No network."""
    problems, stops = [], []
    if not isinstance(plan, dict):
        return {"ok": False, "status": "INVALID",
                "problems": ["plan must be a JSON object"],
                "stops": [], "live_connect": "NOT RUN"}
    problems.extend(secret_problems(plan))
    flow = plan.get("flow", "")
    if flow not in FLOWS:
        problems.append(f"flow must be one of {FLOWS}")
    if not str(plan.get("program", "")).strip():
        problems.append("program is required")
    if not str(plan.get("target", "")).strip():
        problems.append("target is required")
    if not plan.get("scope_confirmed"):
        problems.append(
            "scope gate: scope_confirmed must be true, the "
            "target sits inside a published program scope")
    if not plan.get("test_account"):
        problems.append(
            "own test account required, test_account must "
            "be true")
    address = str(plan.get("wallet_address", "") or "")
    if address and not WALLET_ADDRESS.match(address):
        problems.append(
            "wallet_address must be 0x plus 40 hex characters")
    if flow == "session-signer" and not address:
        problems.append(
            "session-signer flow needs the test wallet address")
    for name in plan.get("env_var_names", []) or []:
        if not ENV_NAME.match(str(name)):
            problems.append(
                f"env_var_names entry {name!r} is not an env "
                "var name, names only, never values")
    actions = plan.get("actions", []) or []
    if not actions:
        problems.append("actions must name at least connect")
    for action in actions:
        if action not in ACTIONS:
            problems.append(f"unknown action {action!r}")
    for blocker in plan.get("hard_stop_blockers", []) or []:
        if blocker not in HARD_STOPS:
            problems.append(f"unknown hard stop {blocker!r}")
        else:
            stops.append(
                f"hard stop: {blocker} stops for the owner, "
                "never solved or bypassed")
    value_bearing = bool(plan.get("value_bearing")
                         or "send-transaction" in actions)
    if value_bearing and not plan.get("owner_approved_value"):
        stops.append(
            "value-bearing signing stops for owner approval "
            "before any signature")
    if flow == "session-signer":
        scope = plan.get("signer_scope", []) or []
        if not scope:
            problems.append(
                "session signer needs a named signer_scope, "
                "least privilege")
        for item in scope:
            if item not in ACTIONS:
                problems.append(f"unknown signer scope {item!r}")
            if item == "send-transaction" and not value_bearing:
                problems.append(
                    "signer scope allows send-transaction, so "
                    "the plan is value-bearing")
        outside = [a for a in actions
                   if a not in scope
                   and a not in ("connect", "session-signer-create",
                                 "session-signer-revoke")]
        if outside:
            problems.append(
                "actions outside signer_scope: "
                + ", ".join(outside))
        minutes = plan.get("signer_expiry_minutes", 0) or 0
        if not isinstance(minutes, int) or minutes <= 0:
            problems.append(
                "signer_expiry_minutes must be a positive "
                "number of minutes")
        elif minutes > MAX_SIGNER_MINUTES:
            problems.append(
                f"signer_expiry_minutes over {MAX_SIGNER_MINUTES}, "
                "shorten the signer window")
    if plan.get("live_connect") not in (None, "NOT RUN"):
        problems.append(
            "live_connect stays NOT RUN in a plan, this tool "
            "dials nothing")
    if problems:
        status = "INVALID"
    elif stops:
        status = "BLOCKED"
    else:
        status = "READY"
    return {"ok": status == "READY", "status": status,
            "problems": problems, "stops": stops,
            "live_connect": "NOT RUN",
            "flow": flow,
            "fingerprint": plan.get("fingerprint", "")}


def build_evidence(plan, wallet_address="", tx_hash="",
                   live_owner_run=False, note=""):
    """Evidence record for a planned connect. Ledger stays out.

    The record carries the wallet address. A live connect the
    owner ran outside this tool can be marked as such; the
    default stays NOT RUN because this tool dialled nothing.
    """
    verdict = validate_plan(plan)
    problems = list(verdict["problems"])
    address = wallet_address or str(
        plan.get("wallet_address", "") or "")
    if not WALLET_ADDRESS.match(address):
        problems.append(
            "evidence needs a wallet address, 0x plus 40 hex")
    record = {
        "record": "privy-connect-evidence",
        "flow": plan.get("flow", ""),
        "program": plan.get("program", ""),
        "target": plan.get("target", ""),
        "chain": plan.get("chain", ""),
        "wallet_address": address,
        "actions": plan.get("actions", []),
        "value_bearing": bool(plan.get("value_bearing")),
        "tx_hash": tx_hash,
        "note": note,
        "plan_fingerprint": plan.get("fingerprint", ""),
        "plan_status": verdict["status"],
        "live_connect": ("OWNER RUN, tool dialled nothing"
                         if live_owner_run else "NOT RUN"),
    }
    problems.extend(secret_problems(
        {k: v for k, v in record.items() if k != "tx_hash"},
        "evidence"))
    if tx_hash and not TX_HASH.match(tx_hash):
        problems.append("tx_hash must be 0x plus 64 hex")
    record["fingerprint"] = _hash(record)
    return {"ok": not problems, "problems": problems,
            "stops": verdict["stops"], "evidence": record}


def append_evidence(ledger, record):
    """Append one evidence record outside this public repo."""
    repo_root = Path(__file__).resolve().parent.parent
    path = Path(ledger).expanduser()
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path.absolute()
    if resolved == repo_root or repo_root in resolved.parents:
        return {"ok": False, "stored": 0,
                "error": "ledger lives outside this public repo"}
    problems = secret_problems(record, "evidence")
    if problems:
        return {"ok": False, "stored": 0, "problems": problems}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {"ok": True, "stored": 1, "ledger": str(path)}


def main(argv=None):
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("plan")
    sp.add_argument("--flow", required=True, choices=FLOWS)
    sp.add_argument("--program", default="")
    sp.add_argument("--target", default="")
    sp.add_argument("--chain", default="")
    sp.add_argument("--scope-confirmed", action="store_true")
    sp.add_argument("--test-account", action="store_true")
    sp.add_argument("--wallet-address", default="")
    sp.add_argument("--env", action="append", dest="env_names")
    sp.add_argument("--action", action="append", dest="actions")
    sp.add_argument("--value-bearing", action="store_true")
    sp.add_argument("--owner-approved-value", action="store_true")
    sp.add_argument("--blocker", action="append", dest="blockers",
                    choices=HARD_STOPS)
    sp.add_argument("--signer-scope", action="append",
                    dest="signer_scope")
    sp.add_argument("--signer-expiry-minutes", type=int, default=0)
    sp.add_argument("--out", default="")
    sp = sub.add_parser("validate")
    sp.add_argument("plan")
    sp = sub.add_parser("evidence")
    sp.add_argument("--plan", required=True)
    sp.add_argument("--wallet-address", default="")
    sp.add_argument("--tx-hash", default="")
    sp.add_argument("--live-owner-run", action="store_true")
    sp.add_argument("--note", default="")
    sp.add_argument("--ledger", default="")
    a = p.parse_args(argv)
    if a.cmd == "plan":
        out = build_plan(
            a.flow, a.program, a.target, a.chain,
            a.scope_confirmed, a.test_account, a.wallet_address,
            a.env_names, a.actions, a.value_bearing,
            a.owner_approved_value, a.blockers, a.signer_scope,
            a.signer_expiry_minutes)
        if a.out:
            Path(a.out).write_text(
                json.dumps(out, indent=2, ensure_ascii=False)
                + "\n", encoding="utf-8")
            out = dict(out, written=a.out)
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0 if out["status"] == "READY" else 2
    if a.cmd == "validate":
        try:
            plan = json.loads(
                Path(a.plan).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(json.dumps(
                {"ok": False, "status": "INVALID",
                 "problems": [f"cannot read plan: {exc}"],
                 "live_connect": "NOT RUN"}, indent=2))
            return 2
        out = validate_plan(plan)
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0 if out["ok"] else 2
    try:
        plan = json.loads(
            Path(a.plan).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(json.dumps(
            {"ok": False,
             "problems": [f"cannot read plan: {exc}"],
             "live_connect": "NOT RUN"}, indent=2))
        return 2
    out = build_evidence(plan, a.wallet_address, a.tx_hash,
                         a.live_owner_run, a.note)
    if out["ok"] and a.ledger:
        stored = append_evidence(a.ledger, out["evidence"])
        out["ledger"] = stored
        out["ok"] = bool(stored.get("ok"))
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
