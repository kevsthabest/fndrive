# FNDRIVE — Plan

Status: spec locked 2026-12-16 (FNDRIVE v0.7, all §9 decisions ruled).
Phases gate in order; each phase's verification is SPEC §10.

## Prerequisites (before Phase 1 code)

1. **FNSTACK Phase 0 complete** (repo `kevsthabest/fnstack`): its API
   contract note is the transport this project codes against.
2. **Wire contract agreed** (SPEC §5.3): binary framing, the server-error →
   DOS-error mapping table, and the INT 2Fh ↔ D* verb mapping, written as
   one contract document shared with the FerricNet side
   (`kevsthabest/dynabook-agentd`).
3. **RC8 management re-check finished** (SPEC §6.1 server prerequisite), so
   policy bugs are not conflated with drive-session bugs.

## Phase 1 — file drive

- FNDRIVE.COM: resident core (INT 2Fh redirector, CDS letters) + transient
  front end (LOAD / MAP / UNMAP / STATUS), per SPEC §4–§6.1.
- Server: the D* drive-session verbs in the FerricNet server (offset-
  addressed, handle-based, session-scoped), workspace policy enforced
  server-side as always.
- Default letters (D1): N: = GAMES, O: = APPS, P: = FREEDOS, attached from
  FNDRIVE.CFG at profile load.
- 8.3 policy (D2): non-8.3 names hidden; names travel as counted strings in
  the framing so the planned LFN v2 is not a protocol break.
- Profile integration per SPEC §7 + ruling D6 (manual BootSafe discipline).
- Verification: SPEC §10 Phase 1 list, incl. DOOM run entirely from a
  letter and the failure drills (server killed mid-session, Wi-Fi drop and
  RECONNECT, read-only key refusals).

## Phase 2 — CD data + MSCDEX

- Server ISO presentation over the same D* verbs + the DSECTOR verb;
  MSCDEX interface incl. the AX=1510h raw-request dispatcher (SPEC §6.2).
- Verification: SPEC §10 Phase 2 list.

## Phase 3 — CD audio

- **Prerequisite:** the ALi audio PR chain in `kevsthabest/ferric-drivers`
  (#160, #199, #202, #210) merged first (SPEC §6.3).
- Server-side resampling (44.1 → 48 kHz), media channel over FNSTACK UDP
  (sequenced, silence-on-drop), software mixing (D3) in the ALi backend.
- Verification: SPEC §10 Phase 3 list, incl. ≥ 20 min sustained play and
  the THROTTLE 4 underrun check.

## Phase 4 — floppy images (optional, D4)

- Block personality + checkpoint/undo per SPEC §6.4. May be dropped
  without revisiting the lock.

## Standing constraints

- Kernel target is the pinned FreeDOS build (SPEC §6.1), not generic DOS.
- One network shape per boot (FNSTACK §4): no AGENTD concurrency in v1.
- Hardware claims require collected evidence. Never claim a physical pass
  without it.
