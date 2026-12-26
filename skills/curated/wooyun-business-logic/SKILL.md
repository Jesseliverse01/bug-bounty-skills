---
name: wooyun-business-logic
description: Use for web business-logic hunting (WooYun corpus).
---

# WooYun Business Logic Methodology (22,132 real cases)

Full skill: `/root/recon/library/wooyun-legacy/plugins/wooyun-legacy/skills/wooyun-legacy/SKILL.md`
Knowledge base: `/root/recon/library/wooyun-legacy/knowledge/` (logic-flaws, unauthorized-access, info-disclosure, sql-injection, xss, file-upload, file-traversal, command-execution)
Case corpus: `/root/recon/library/wooyun-legacy/categories/` (72MB)

## Severity-ranked classes (by % high-severity — hunt these first)
1. Password reset — 777 cases, 88.0% high
2. Arbitrary account (authz) — 86.4%
3. Withdrawal — 83.1%
4. Amount tampering — 83.0%
5. Balance tampering — 77.9%
6. Logic flaws — 74.8%
7. Order tampering (1,227) — 74.2%
8. Payment bypass (1,056) — 68.7%

Core principle: business-logic bugs live in the gap between developer intent and what the app actually allows. Think like the developer who wrote it, attack like the user who abuses it. Scanners never find these — param tampering, replay, race, enumeration.

Maps directly to BEXC differential-authz plan and exchange-class targets (withdrawal, amounts, orders).