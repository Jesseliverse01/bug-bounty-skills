---
name: web3-audit-kill-signals
description: Use when picking a DeFi/Web3 bounty target to hunt.
---

# Web3 Audit — Pre-Dive Kill Signals & Bug Classes

Source: bountyforge (Gabson0x), full playbook at `/root/recon/library/bountyforge/skills/web3-audit/SKILL.md` — grep patterns per class + Immunefi paid examples.

## PRE-DIVE KILL SIGNALS (check BEFORE any code review)

> Zksync lesson: $322M TVL + OZ audit + 750K LOC + 5 sessions = 0 findings. Large well-audited bridges are extremely hard.

1. **TVL < $500K** → max payout capped too low for effort
2. **2+ top-tier audits** (Halborn, ToB, Cyfrin, OZ) on simple protocol → bugs already found
3. **Protocol < 500 lines, single A→B→C flow** → minimal attack surface
4. Fork of heavily-audited protocol with no novel logic → dupe floor too high
5. Inactive repo / no recent commits → likely dead program

## 10 BUG CLASSES
accounting desync · access control · incomplete path · off-by-one · oracle · ERC4626 vault · reentrancy · flash loan · signature replay · proxy/upgradeable

## POLICY KILL SIGNALS (read the FULL out-of-scope section before dispatching any audit round)

- Read the out-of-scope list to the END — the killer clauses are usually after the reward table, not before it. A whole finding class can be ineligible: custody/role-key observations ("issues that require a privileged role, a compromised key, or observations about how a role's key is held") are excluded even when the misconfig is real and on-chain; web/app scope is often Critical-only with lower tiers ineligible.
- Map each planned audit lane against the OOS clauses BEFORE dispatching robots — an audit round on an out-of-scope lane is wasted effort even if it finds something.
- Program submission mechanics are also gates: AI-agent reports may REQUIRE a subject prefix identifying the agent; findings may be required batched into ONE email (per-finding emails treated as dupes); a loss-of-funds/liveliness triage bar means only quantified PoC losses get read, and repeated misses get the reporter address blocked.

## PoC discipline (house rule)
Scan output = hypothesis. Verdict = executed Foundry fork PoC against deployed bytecode. No severity padding. Local fork only — zero mainnet tx.