# FNDRIVE — Handoff

Coordination file for everyone working on this project. Claim a step here
before starting it; leave the result here when you stop.

## Current state (2026-12-16)

- Spec locked: FNDRIVE v0.7 (SPEC.md), all §9 decisions ruled:
  D1 letters N:/O:/P: = GAMES/APPS/FREEDOS · D2 hide non-8.3 in v1, LFN is
  the planned v2 · D3 software mixing for CD audio · D4 Phase 4 optional ·
  D5 separate-repo layout · D6 manual BootSafe discipline satisfies §7.
- No code yet. Prerequisites (PLAN.md): the RC8 management re-check
  **passed on physical hardware 2026-12-17** (evidence below). Still
  open: FNSTACK Phase 0 go/no-go (the owner's call) and the wire
  contract approval.
- Preparatory work done 2026-12-16: FerricNet server survey (below)
  and the wire-contract skeleton (`WIRE-CONTRACT-DRAFT.md`, DRAFT
  only). Implementation remains blocked on all three prerequisites.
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
| 2026-12-16 | FNDRIVE seat | Preparatory survey + wire-contract skeleton (no DOS code) | agent/fndrive/prep-survey-wire-draft | done 2026-12-16, see below |
| 2026-12-17 | FNDRIVE seat | RC8 management re-check — physical verification on the DynaBook (owner's direct authorization, this date) | agent/fndrive/rc8-physical-verification | done 2026-12-17, see below |

## Preparatory survey — FerricNet server source (2026-12-16)

Surveyed firsthand by reading text only: `kevsthabest/dynabook-agentd`
cloned locally to `~/workspace/projects/dynabook-agentd` (main), plus
the FNSTACK/FNDRIVE specs and the FerricNet qualification record in
memory. Findings:

1. **The FerricNet server is not in dynabook-agentd.** Main contains
   AGENTD only: `src/agentd.cpp` (one DOS-side foreground test daemon,
   mTCP, port 8023), `src/sha256.*`, `client/agentd.py`, boot snippets,
   hardware-qualification adapters. There is no FerricNet server, no
   `owner.py` / `fnet.py` / `manage.py` / `prepare.py`, no FN*.COM
   client lineage, and no workspace/role-key policy code in that repo
   — a GitHub code search for those names in the repo also returns
   nothing. This contradicts SPEC Appendix A.1's description of the
   repo; the discrepancy is recorded here, not silently worked around.
   **Proposed amendment (for the owner's / FerricNet seat's call, not
   applied):** correct Appendix A.1 to say dynabook-agentd is the
   AGENTD coordinator/test-daemon repo, and name the FerricNet
   server's actual home.
2. **Where the FerricNet server actually lives (from the record, not
   from source in hand):** versioned build kits on LAZYDOG at
   `Documents\Codex\2026-12-13\new-chat-3\` (v071–v091, rc1–rc8,
   incl. RC8OWN), with a `ferric-net\` tree (Rust DOS sources,
   `wifi\manage.py` and sibling host tooling) referenced by the RC6
   brief. The qualified build is 1.0.0-rc.8. Until that source (or at
   least its protocol/framing and policy-compiler interface) is
   available to this seat, the existing FerricNet framing cannot be
   adopted firsthand — every such place in the wire draft is marked
   ADOPT-TBD.
3. **Where the D* verbs will live:** a new long-lived **drive-session
   mode in the host-side FerricNet server**, alongside its existing
   transfer and management modes (SPEC §4.2/§5.3), developed alongside
   this project with integration by wire contract, not shared source
   (ruling D5). They do **not** live in AGENTD's `agentd.cpp`, and not
   in the DOS-side FNWIFI/FNMGMT programs. The DOS counterpart is
   FNDRIVE.COM in this repo (note: SPEC Appendix A.1 also says the DOS
   core "belongs to" ferric-drivers — that predates ruling D5/A.5's
   separate-repo layout and should be reconciled in the same
   amendment).
4. **What the existing machinery gives us for free** (FerricNet side,
   per SPEC §11 and the qualification record): the offline-compiled
   workspace policy (`owner.py`; aliases GAMES/APPS/FREEDOS/TEST/
   PUBTEST write, LOGS/TOOLS read in the RC8 Owner profile), role keys
   as the writability ceiling, the DOS/FDOS/WINDOWS/SAWIFI/AGENT and
   `C:\FNET*` hard-block lists, the audit pattern for attach/detach
   and writes, HEALTH semantics, and RC8's qualified pure-ACK retry
   behaviour. None of this needs re-inventing in the drive session;
   the session enforces it identically (SPEC §4.2/§8).
5. **What AGENTD gives us — patterns only, no code:** `agentd.cpp`'s
   `serveSession()` is a worked example of the same session discipline
   on the DOS side (AUTH-first state machine, source-IP allowlist
   before AUTH, 3-failure/60 s lockout, idle timeout, CRLF lines with
   3-digit replies, length-prefixed binary bodies, staged PUT with
   backup/rollback + HASH verification, append-only log). It is a
   useful reference for the FerricNet client's habits, but it is a
   separate protocol on mTCP, foreground and single-session — not a
   substrate for D*, and not FNSTACK.
6. **FNSTACK status:** Phase 0 is claimed in the FNSTACK repo
   (2026-12-16, `agent/fnstack/phase0-spike`, steps 1–5, hardware
   step held for the owner's go in that chat). No API contract note
   exists yet, so the wire draft's transport sections stay
   placeholders.

Deliverable from this step: `WIRE-CONTRACT-DRAFT.md` — framing
skeleton, INT 2Fh ↔ D* mapping outline, and server-error → DOS-error
mapping outline, all explicitly DRAFT with ADOPT-TBD / FNSTACK-TBD
markers. No DOS code was written; no phase gate has moved.

## RC8 management re-check — physical verification (2026-12-17)

Run on the physical DynaBook (Option 6 boot, real ATHPKT driver) at the
owner's direct instruction, after the guest-side passes on the
`agent/codex/rc8-*` branches. Client checks ran from LAZYDOG against
192.168.2.202:8023. **Verdict: PASS on every leg.**

- **Direct MGMT.BAT startup** — PASS (multiple launches, no recurrence
  of the RC6-era single-rejected-transmission startup failure; RC8's
  ACK retry holds on hardware).
- **DHCP startup** — PASS. Every role launch used `MGMT.BAT DHCP`
  (FNLEASE native lease, then `FNMGMT /DHCP`); HEALTH showed a live
  lease with zero tx errors in all four roles.
- **FNWIFI shutdown → MGMT.BAT** — PASS both directions. FNMGMT
  reader → ESC stop → standard key restored → `START.BAT` (FNWIFI):
  PUT 40/40 SHA-256-verified, LIST, GET byte-identical, DELETE clean;
  the management channel correctly refused under FNWIFI (530). FNWIFI
  → ESC stop → publisher FNMGMT started cleanly.
- **Reader** (`C:\TEST`) — PASS: INFO `reader C:\TEST` with clean
  counters; LIST/GET over the management session (PROBE.TXT 30/30,
  SHA-256 verified); write refused with 550 on the write verb itself;
  wrong (publisher) management key refused server-side with 530.
- **Publisher** (`C:\PUBTEST`) — PASS: INFO; LIST; PUT verified and
  published, GET back hash-identical, MKDIR, DELETE; diag VER refused
  550 (operator-only). Note: MKDIR left an empty `PUBDIR` in PUBTEST —
  the protocol has no rmdir verb.
- **Operator** (`C:\TEST`) — PASS: INFO with all-zero error counters;
  LIST/GET verified; PUT refused 550; diag VER, DRIVE and TICKS all
  answered.
- **Admin** (`C:\TEST`) — PASS: INFO; LIST/GET verified; PUT refused
  550 (admin file rights are the read-only base set); named jobs RUN
  CHECK (Job 1, exit 0) and RUN REPORT (Job 2, exit 0); attended EXEC
  `DIR C:\TEST` (Job 3, exit 0, console Y within the window); armed
  one-use reboot — `REBOOT --once` accepted (202, session closed
  gracefully), the machine rebooted, and `FNBOOT.OK` was verified
  consumed (absent) on the next AGENTD window.
- **Clean shutdown** — PASS: every service in the sequence stopped
  cleanly and the next started without a startup failure; the admin
  session ended by the reboot protocol's own graceful close.

Corrections to the earlier record, established by this run:

- File legs under FNMGMT ride the **management session**
  (`fnet.py --management`). The plain peer-key channel answers 530 in
  management mode by design (FNMGMT publishes no DATA workspace). The
  2026-12-15 "per-role FNKEY mismatch" diagnosis was therefore wrong;
  the per-role FNKEY copies in the POLICY sets are harmless but were
  never the operative fix.
- The reboot arm file must contain the token: `ECHO ONCE>C:\FNETRC8\FNBOOT.OK`
  (RC8 `dos/manage.rs` / qualification RC8.md). An empty arm file is
  refused with 550 — observed once during this run, then corrected.
- `FNLEASE.DAT` does not survive a clean FNMGMT stop, so repeat
  `MGMT.BAT DHCP` launches need no manual lease cleanup.

Incidents during the run, both repaired and verified in the same
AGENTD window: `FNLEASE.COM` was accidentally deleted at the console
and restored byte-identical (SHA-256 matched the LAZYDOG kit copy);
a stale `FNOUT.LOG` that would have blocked the admin EXEC was
renamed to `FNOUTOLD.LOG` during pre-flight. The machine was left in
its found state: reader policy in `C:\FNETRC8` with the standard
FNKEY restored and no `FNTASKS.CFG` in the root.

## Open items

- Wire contract document — skeleton drafted 2026-12-16
  (`WIRE-CONTRACT-DRAFT.md`); cannot be agreed until FNSTACK's API
  contract note exists **and** the FerricNet server's existing framing
  is available to adopt (survey finding 1/2).
- FerricNet server source location — SPEC Appendix A.1 discrepancy
  (survey findings 1 and 3); amendment proposed above, owner's /
  FerricNet seat's call.
- RC8 management re-check — **done**: passed on physical hardware
  2026-12-17, evidence above. (The remaining FerricNet 1.0 items —
  short-lease renewal, attended Wi-Fi loss/recovery, overnight soak —
  stay tracked with the FerricNet work, not here.)
