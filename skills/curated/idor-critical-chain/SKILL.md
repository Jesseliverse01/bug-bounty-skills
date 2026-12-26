---
name: idor-critical-chain
description: Use when hunting IDOR/authz bugs or upgrading IDOR severity.
---

# IDOR → Critical chain playbook

IDOR as "fetch another user's object" is usually Low/Medium. The report only crosses the
Critical/High bar when the OBJECT CLASS × ACTION chains into fund/PII/access impact. Hunt in
this order:

## 1. Object-class triage (which IDs are worth chasing)
- **Money-adjacent first**: order id, payout id, invoice, withdrawal id, ticket id, transfer id.
- **Identity/PII second**: user_id vs account_id distinction (user_id often guessable/sequential;
  account_id often UUID — test BOTH on every endpoint that accepts either).
- **Access-carrier third**: session id, api key id, invite id, tenant id, org id, webhook secret id.
- Skip IDs the program documents as public-by-design (read the exclusions FIRST). Recording this
  as excluded-negative saves rounds.

## 2. Permission-model probes (before any exploit chain)
- Two accounts A/B: flat-diff responses; swap every client-supplied identifier.
- 200-with-empty vs 403 on unfunded/guest objects is INCONCLUSIVE — get one REAL victim object id
  from public data (leaderboard, marketplace listing, ticket template) before calling a verdict.
- Method matrix: IDOR often exists on PUT/DELETE while GET is enforced. Test all methods on the
  same object path.
- Guessable-ID classes: sequential ints, timestamp-prefixed, base62/base64 of small ints,
  UUIDv1 (mac-derived, time-ordered), short slugs (small brute space), GraphQL relay global IDs
  (decode base64 → often raw int — forge).

## 3. Upgrade chains (what makes it Critical/High)
- IDOR + state-changing action = High: claim/accept/cancel/pay ANOTHER user's object.
- IDOR + PII bulk = High: enumerate + quantify ("N accounts, K fields"); a working enumeration
  loop beats one fetch. Count reproducibly, cap requests politely.
- IDOR + fund movement = Critical: payout objects where the victim id selects the SOURCE but the
  attacker controls the destination field — trace which field the server trusts.
- IDOR + privilege grant = Critical: invite/role/webhook objects writing access into orgs.
- Signed-ID IDOR: refs signed with static/weak secret, JWT `alg:none`, key confusion, missing
  audience/owner binding — decode and re-sign.
- Mass-assignment into authz: PATCH accepting `owner_id`/`role`/`tenant_id` — diff accepted field
  set vs documented schema.
- Multi-tenant: cross-tenant fetch via query param; the program's own multi-tenant policy text
  makes it in-scope.

## 4. Evidence bar
- Repro with two accounts you control; PoC carries no identity.
- Quantify reachability (objects reachable in 24h at 1 rps) + fields per object.
- Business Impact section MANDATORY with a real incident precedent class.
- Severity honest: single object read with no chain = say so; no padding to Critical without the
  chain demonstrated end-to-end.

## 5. Tooling notes
- Flat diff in Python is enough; no proxy needed.
- GraphQL: introspect node types, forge global IDs. REST: test canonical AND legacy path shapes
  (`/v1/users/:id/...` vs `/v1/me/...` handlers often differ in authz).
- Key-tier APIs: the finding is the FAMILY inconsistency (one sibling open while mates 401), and
  verify the open sibling returns real third-party data before reporting.
