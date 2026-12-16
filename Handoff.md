# FNDRIVE — Handoff

Coordination file for everyone working on this project. Claim a step here
before starting it; leave the result here when you stop.

## Current state (2026-12-16)

- Spec locked: FNDRIVE v0.7 (SPEC.md), all §9 decisions ruled:
  D1 letters N:/O:/P: = GAMES/APPS/FREEDOS · D2 hide non-8.3 in v1, LFN is
  the planned v2 · D3 software mixing for CD audio · D4 Phase 4 optional ·
  D5 separate-repo layout · D6 manual BootSafe discipline satisfies §7.
- No code yet. Blocked on prerequisites (PLAN.md): FNSTACK Phase 0, the
  wire contract, and the RC8 management re-check.
- Sibling repos: `kevsthabest/fnstack`, `kevsthabest/fnipx`. FerricNet
  server: `kevsthabest/dynabook-agentd`. Audio chain: PRs #160/#199/#202/
  #210 in `kevsthabest/ferric-drivers`.

## Do not redo / do not re-derive

- No embedded TCP in FNDRIVE — transport is FNSTACK (settled v0.4).
- CD audio resampling happens on the server; media is UDP, control is TCP
  (settled v0.3 review).
- LASTDRIVE=Z is already set in Option 6's CONFIG.SYS (verified firsthand
  2026-12-16) — no CONFIG.SYS change is needed for drive letters.
- Server-side short-name aliasing was considered and rejected (D2).

## Claim log

| Date | Who | Step claimed | Branch | State |
|---|---|---|---|---|
| — | — | (prerequisites unclaimed) | — | open |

## Open items

- Wire contract document — first deliverable once FNSTACK's API contract
  note exists.
- RC8 management re-check — tracked with the FerricNet work, not here.
