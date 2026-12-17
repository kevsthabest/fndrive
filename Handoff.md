# FNDRIVE — Handoff

Coordination file for everyone working on this project. Claim a step here
before starting it; leave the result here when you stop.

## Current state (2026-12-16)

- Spec locked: FNDRIVE v0.7 (SPEC.md), all §9 decisions ruled:
  D1 letters N:/O:/P: = GAMES/APPS/FREEDOS · D2 hide non-8.3 in v1, LFN is
  the planned v2 · D3 software mixing for CD audio · D4 Phase 4 optional ·
  D5 separate-repo layout · D6 manual BootSafe discipline satisfies §7.
- Wire candidate 1 is ready for joint review. Offline fixtures only.
  Phase 1 waits for agreement and the RC8 management re-check. See
  the updated prerequisite record below the historical survey.
- Preparatory work done 2026-12-16: FerricNet server survey (below)
  and the wire-contract skeleton (`WIRE-CONTRACT-DRAFT.md`, DRAFT
  only). See the latest prerequisite evidence at the end of this file.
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
| 2026-12-16 | Codex | RC8 binary role checks and kernel evidence | agent/codex/rc8-role-check | released |
| 2026-12-16 | Codex | Pinned FreeDOS data layout evidence | agent/codex/kernel-layout | released |
| 2026-12-16 | Codex | Booted FreeDOS prerequisite probe | agent/codex/guest-probe | released |
| 2026-12-16 | Codex | RC8 roles under booted FreeDOS | agent/codex/rc8-guest | released |
| 2026-12-16 | Codex | Post-FNWIFI management guest recheck | agent/codex/rc8-relaunch | released |
| 2026-12-17 | Codex | RC8 FreeCOM batch startup | agent/codex/rc8-freecom | released |
| 2026-12-17 | Codex | RC8 FreeCOM management DHCP | agent/codex/rc8-dhcp | released |
| 2026-12-17 | Codex | Joint wire candidate and physical evidence | agent/codex/wire-reconciliation | claimed |
| 2026-12-16 | Codex | Wire candidate, transport checks and RC8 review | agent/codex/wire-review | released |
| 2026-12-16 | FNDRIVE seat | Preparatory survey + wire-contract skeleton (no DOS code) | agent/fndrive/prep-survey-wire-draft | done 2026-12-16, see below |

## Historical preparatory survey — FerricNet server source (2026-12-16)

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

## Prerequisite update · 2026-12-16

[FNSTACK 0.5c](https://github.com/kevsthabest/fnstack/blob/b1681b53/Handoff.md)
recommends integration. The owner requested FNDRIVE work. Use FNUPPER
and D7 registration 2. The measured 602 KiB largest free block was
a two-TSR boot only. Final three-TSR evidence remains due under §5.2.
No combined-size pass or redirector delta is inferred.

[Wire candidate 1](WIRE-CONTRACT-DRAFT.md) replaces the skeleton on this
branch. It pins transport call shapes, proposes binary file operations
and distinguishes the DOS RC8 listener from the new PC-hosted drive
mode. Local RC8 and Owner sources were found in the 2026-12-13 kit
trees rc8/ferric-net and owner8/ferric-net. Reviewed src/agent.rs,
dos/transfer.rs, dos/manage.rs and wifi/{fnet,owner,manage,dashboard}.py.
The existing WORK selection is single-alias. The PC needs an explicit
mapping per letter. Do not point a drive client at stock FNWIFI.
The earlier survey's source-location amendment remains open.

Pinned KERNEL.SYS was read at dynabook-freedos 12275ce. Verified build
2046 and the remote_rw carry/return sequence against the revision-46
reference under D:\ferric-dos\vendor\ref\freedos-kernel. This is partial
ABI evidence, not proof of all layouts. Corrected the proposed attribute
directions, added extended open, and separated flush from close.

### Verification

- python tests/wire_review.py -v: 4/4 offline fixture tests passed.
  Literal wire bytes, 1–256 byte progress, coalesced boundaries,
  truncation, mismatched replies, EOF and malformed lengths covered.
- RC8 Owner kit: python -m unittest test_manage test_owner passed 8/8
  in a temporary workspace. RC8 dashboard.health decoded all 13
  counters in the test fixture. No real credentials or network used.
  These results do not complete the live management role re-check.

### Open items

1. FerricNet side: confirm the host source destination, review §6 of
   the candidate, and record the RC8 role evidence and wire sign-off.
2. DOS side: verify pinned layouts, extended-open, free-space and
   critical error behavior. Record agreement here before Phase 1 code.
3. Preserve the four-letter, no-XMS core limits. Measure the FNDRIVE
   delta and all three TSRs with LOADHIGH when integration is available.
   No changes to locked SPEC, boot files, server or live equipment.

## 2026-12-16 — Codex — RC8 roles and FreeDOS wrapper

[Reproduction and input hashes](docs/prerequisite-checks.md).
The RC8 management binary passed all four simulated role cases.
Only publisher could MKDIR SAMPLE. Admin received 550 Denied.
The pinned FreeDOS 2046 wrapper passed the transfer, lock, seek,
attribute, extended-open and disk-space checks. Corrected the DFREE
mapping in the draft and documented the 110Fh DI exception. Wire
fixtures passed 4/4.

Next steps are live RC8 role verification, host endpoint selection,
joint contract approval and booted DOS verification. No live profiles,
boot files or locked spec changed. Phase 1 remains pending.

## 2026-12-16 — Codex — pinned FreeDOS caller paths

23/23 offline caller cases passed. See [layout evidence](docs/prerequisite-checks.md).
DOS restores the DTA but the redirector must advance the SFT position.
The 11A3h fallback uses all of AX from 110Ch. AH=F8h reproduced a
cluster size of 63496 instead of 8. Draft now requires AH=0 on 2046.
Wrapper checks, four wire tests and four RC8 offline roles passed again.

Still needed in a booted guest are legacy media queries, real SDA/CDS
discovery, INT 21h and critical-error behavior. Live RC8 verification
and joint host/wire decisions remain open. No Phase 1 code or deployment.

## 2026-12-16 — Codex — FreeDOS 2046 boot probe PASS

[Procedure and trace](docs/prerequisite-checks.md). Booted the pinned
kernel from an in-memory FAT12 floppy under Unicorn. Actual INT 21h
dispatch passed discovery, local file control, N: geometry including
fallback, short transfers, EOF, seek, extended open, close and four
errors. BIOS and network responses were simulated. No INT 24h occurred.
Caller, wrapper, wire and offline RC8 checks passed again.

Still open are live RC8 management verification, host endpoint and
joint contract approval. Keep INT 24h retry and media-byte application
compatibility on the integration checklist. No Phase 1 implementation.

## 2026-12-16 — Codex — RC8 four-boot guest checks PASS

[Procedure and trace](docs/prerequisite-checks.md). Four independent
FreeDOS 2046 boots ran the pinned FNMGMT.COM through DOS EXEC with
a simulated packet driver. Authentication, ROLE, PWD and HEALTH format
passed. Only publisher created C:\TEST\SAMPLE, verified on the virtual
FAT12 disk. Launch with C: selected and C:\FNETRC8\DATA present.
Prior guest trace matched exactly. Caller, wrapper, wire and isolated
role suites passed again.

The live FerricNet qualification, host endpoint and joint wire sign-off
remain open. No Phase 1 code or deployment.

## 2026-12-16 — Codex — post-FNWIFI guest sequence PASS

[Procedure and trace](docs/prerequisite-checks.md). Eight paired and
four direct boots passed. All 20 child processes released both simulated
packet handles, printed STOPPED and returned zero. FNWIFI HEALTH gave
550 without FNJOBS.CFG and 200 H1 with DIAG. FNMGMT passed the four
role cases in both configurations. Prior offline suites passed again.

No reproduction of the launch failure under DOS EXEC with a simulated
packet driver. Physical ATHPKT and batch startup remain unverified.
Live RC8 sign-off and host/wire decisions remain pending.

## 2026-12-17 — Codex — stock RC8 batch startup PASS in FreeCOM

[Reproduction and trace](docs/prerequisite-checks.md). FreeCOM 0.86
ran MGMT.BAT directly and after START.BAT for all four roles, 8/8.
Both launchers passed the expected lease argument and stopped before
service EXEC when the ATHPKT fixture returned 1. No reproduction under
the static lease guest setup. Prior suites passed again.

Physical RC8 role and post-FNWIFI confirmation with real ATHPKT
remain open. No hardware changes, host decision or wire sign-off.

## 2026-12-17 — Codex — RC8 management DHCP guest recheck

[Procedure, finding and proposed patch](docs/prerequisite-checks.md).
All four roles passed stock MGMT.BAT DHCP in FreeCOM 0.86. Existing
FNLEASE.DAT preserved. When FNLEASE.COM was missing, FreeCOM still
launched FNMGMT, which stopped before READY. Inserting IF NOT EXIST
FNLEASE.COM GOTO FAIL before the lease-file check prevented that
launch and preserved successful reader startup in two guest trials.
FerricNet should review the one-line guard. No RC8 kit changes.

Static batch, relaunch, direct, role, kernel and wire regressions passed.
Physical RC8 qualification, host endpoint and joint sign-off remain open.
