# Bug bounty skills

> Status: training and duplicate-check corpus, plus curated additions. The bulk of this repo is kept complete on purpose as reference material; active machine development lives in its successor, vulnexgg, and selected curated skills land in both places.

A collection of skills for learning bug bounty hunting, gathered from open-source repos and put in one place with notes on the recon tools that go with them. It is a library and a set of notes, not a scanner and not a submit button.

## What is inside

946 skills, in nine groups:

- skills/anthropic-cybersecurity/ holds 818 structured cybersecurity skills across 29 domains, mapped to MITRE ATT&CK, NIST CSF 2.0, MITRE ATLAS, D3FEND, NIST AI RMF, and MITRE F3. This is the reference shelf. When a hunt touches a specific domain, the playbook for it is usually already written here.
- skills/claude-bughunter/ holds 83 skills for bug hunting and external red-team work, with 681 disclosed-report patterns across 24 vulnerability classes, plus an overview folder with the usage guide. This is the set to reach for first when hunting.
- skills/agentic-bug-hunter/ holds 26 skills for the end-to-end workflow, from recon to report, plus an overview folder with the master workflow. This is the set that ties the rest together.
- skills/strix/ holds 9 skills for web, API, code, and OWASP testing, plus CI scanning and fixing.
- skills/shannon/ holds 1 pointer skill for the Shannon autonomous pentester, with its reference docs.
- skills/osmedeus-expert/ holds 1 skill for driving the Osmedeus recon engine.
- skills/securitytesting/ holds 1 skill: the web-application hunting checklist from The-XSS-Rat/SecurityTesting, 18 sections from strategy and recon through XSS, SQLi, SSRF, and chaining. Use it to plan coverage before a hunt.
- skills/bitsec/ holds 2 skills from Bitsec-AI: web3-audit-corpus, the open dataset of 12,767 public audits and 175,640 findings (2015–2026) to use as a reference library before a hunt, and scabench, the benchmark for scoring AI audit agents on 31 real contest projects with the Nethermind AuditAgent scoring algorithm. The Bittensor and subnet repos from the same org were skipped.
- skills/curated/ holds 5 original skills written from live hunt lessons (start with idor-critical-chain: the IDOR-to-Critical upgrade playbook; browser-agent-hunting is the Playwright-pattern exploration playbook, with its runnable lane in vulnexgg). INDEX.md lists every skill with its description.



Every skill folder keeps its own license file and an audit verdict file from the review done when the skills were saved. The verdicts say what was checked and what to be careful about.

## How to use it

Work the phases in order: quiet recon, fingerprinting, hunting, validating, reporting. Pick a skill by phase, not by name, using INDEX.md. Run the recon tools first and read what they return before touching anything else.

Agents start at AGENTS.md for routing and gates, SOUL.md for voice and stance. Drafts follow DESIGN.md, the humanized writing standard. QUALITY.md holds the agent quality standard and the self-learning loop: tools/humanize_learn.py records masked edit, lint, and outcome lessons, tools/hunt_learn.py records hunt outcomes, duplicate checks, and owner corrections, both in ledgers outside this repo. tools/privy_wallet.py plans and validates Privy connect-wallet flows for hunts that need one, embedded email one-time code, external wallet, or a scoped session signer, with own test accounts inside program scope. It dials nothing on its own; live connect stays labelled NOT RUN until the owner runs it, and evidence records with the wallet address stay outside this repo.

The rules that matter most are short. Only test targets you are authorized to test, inside a published program scope. A finding without a reproduction is a note, not a report. Nothing here files a report for you; reports go through your own account on the bounty platform.

## Sources

Nine of the upstream repos are forked under the same account, as source references. The skills themselves are already in this repo either way.

Forked so far:

- github.com/Jesseliverse01/strix (usestrix/strix)
- github.com/Jesseliverse01/shannon (KeygraphHQ/shannon)
- github.com/Jesseliverse01/Anthropic-Cybersecurity-Skills (mukul975/Anthropic-Cybersecurity-Skills)
- github.com/Jesseliverse01/pentagi (vxcontrol/pentagi)
- github.com/Jesseliverse01/PentestGPT (GreyDGL/PentestGPT)
- github.com/Jesseliverse01/DeepAudit (lintsinghua/DeepAudit)
- github.com/Jesseliverse01/Agentic-Bug-Hunter (awarexone/Agentic-Bug-Hunter)
- github.com/Jesseliverse01/Claude-BugHunter (elementalsouls/Claude-BugHunter)
- github.com/Jesseliverse01/spiderfoot (smicallef/spiderfoot)

## Licensing

The writing in this repo is MIT, and it covers only that writing. Each skill keeps its own license, listed in LICENSES.md. No AGPL or GPL code is vendored here.
