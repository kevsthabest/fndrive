# FNDRIVE Wire Contract — DRAFT skeleton

**Status: DRAFT — NOT AGREED, NOT FOR IMPLEMENTATION.**
This skeleton exists so the FNSTACK Phase 0 report and the FerricNet
server side can fill it in, in that order. It finalizes nothing.

Pending, in order (PLAN.md prerequisites):

1. **FNSTACK Phase 0 API contract note** (repo `kevsthabest/fnstack`,
   claimed 2026-12-16, branch `agent/fnstack/phase0-spike`). Everything
   in §2 and §7 below that touches the transport — multiplex interrupt,
   TCP call shapes, timeouts, receive-window size — is a placeholder
   until that note lands.
2. **The FerricNet server's existing framing.** The survey in
   Handoff.md (2026-12-16) found that the FerricNet server and its host
   tooling (`owner.py` / `fnet.py` / `manage.py` / `prepare.py`, the
   FN*.COM client lineage) are **not in `kevsthabest/dynabook-agentd`
   on main** — that repo is AGENTD only. The existing FerricNet framing
   therefore could not be read firsthand for this draft. Where the
   FerricNet protocol already defines a frame, a session handshake, or
   an error code, this contract must adopt it, not parallel it. Those
   places are marked `ADOPT-TBD`.
3. **RC8 management re-check** (SPEC §6.1 server prerequisite, tracked
   with the FerricNet work, not here).

Settled points this draft does not re-open: no embedded TCP in FNDRIVE
(transport is FNSTACK); names travel as counted strings from day one
(D2, so LFN v2 is not a protocol break); CD resampling is server-side;
media is UDP, control is TCP; `LASTDRIVE=Z` is already set.

---

## 1. Scope

One long-lived **drive session** over one FNSTACK TCP connection,
shared by all mapped letters to the same server (SPEC §4.3, §5.3).
The session is additive to FerricNet's existing transfer and
management modes (SPEC §3 non-goal: no change to transfer-job
semantics). The Phase 3 media channel (sequenced UDP, SPEC §6.3) is
out of scope for this document except as a placeholder in §7.

## 2. Framing — SKELETON ONLY

`ADOPT-TBD` = take FerricNet's existing form verbatim once its source
is available to this project. `FNSTACK-TBD` = decided by the Phase 0
contract note.

| Element | Skeleton | Status |
|---|---|---|
| Transport | One FNSTACK TCP client session, DOS side initiates | Settled (SPEC §4.3) |
| Frame header | Magic/version, verb id, flags, sequence id, payload length — field widths and byte order **not fixed here** | ADOPT-TBD |
| Payload encoding | Binary; strings as counted strings (length + bytes, no fixed 8.3 buffers); integers in the FerricNet protocol's existing byte order | ADOPT-TBD |
| Bulk data (DREAD/DWRITE/DSECTOR bodies) | Length-prefixed raw bytes following the header, never line-terminated | Shape settled; exact prefix ADOPT-TBD |
| Max frame / chunk size | Bounded by FNSTACK's single fixed receive window and the link MTU path; DREAD/DWRITE chunking rule **not fixed here** | FNSTACK-TBD |
| Request/response pairing | One outstanding request per session in v1 (the redirector is synchronous); sequence id exists to detect a stale reply after a reconnect | Proposal, not agreed |
| Session start | Version negotiation + DOS-version report (the server computes the per-letter free-space clamp from it, SPEC §6.1) + role-key authentication using the existing FerricNet key material, unchanged | ADOPT-TBD for the handshake form |
| Liveness | Existing FerricNet HEALTH semantics, checked **lazily** on redirector entry when the idle interval has elapsed, optionally from INT 28h; timer-tick transmission is forbidden (SPEC §5.3) | Settled |
| Reconnect | No silent retry inside a file call. A dropped session puts letters in a failed state; `FNDRIVE MAP` / `FNDRIVE RECONNECT` re-establishes and revives them | Settled (SPEC §5.3) |
| Error reply form | A distinct error frame carrying a server error code from §4's table — never a successful reply with a zero length standing in for an error | Proposal, not agreed |

## 3. INT 2Fh ↔ D* verb mapping — OUTLINE

Drive-session verbs are SPEC §6.1's list, verbatim:
`DOPEN / DCREATE / DREAD / DWRITE / DSEEK / DCLOSE / DSTAT / DFIND /
DMKDIR / DRMDIR / DREN / DDEL / DATTR / DFREE`, plus `DSECTOR`
(SPEC §6.2, Phase 2). Session attach/detach and HEALTH exist in the
SPEC's model but are not named as D* verbs there; their wire names are
`ADOPT-TBD` (use FerricNet's existing session/health names if it has
them).

Redirector function numbers below are the standard INT 2Fh AX=11xx
set, listed to structure the discussion. **Every row must be checked
against the pinned FreeDOS kernel in `kevsthabest/dynabook-freedos`
(SPEC §6.1) before this table is agreed** — SDA/SFT/CDS behaviour is
kernel-specific, and this draft does not assert it.

| DOS side (INT 2Fh, fn 11h unless noted) | D* verb | Notes |
|---|---|---|
| Install check / CDS registration (per letter) | — (local) | Letter state is local; the session attach happens at MAP time, eagerly (SPEC §5.3) |
| Remove directory (1101h) | DRMDIR | |
| Create directory (1103h) | DMKDIR | |
| Change directory (1105h) | DSTAT (validate) | Per-letter current directory is tracked DOS-side (SPEC §6.1); the server call only validates existence |
| Close file (1106h) | DCLOSE | Commit/flush semantics ride here unless the kernel check shows a separate commit call — TBD |
| Commit file (1107h, where the kernel exposes it) | DCLOSE-adjacent flush | TBD against pinned kernel |
| Read file (1108h) | DREAD (offset-addressed) | DOS seek position is sent as the offset; seeks do not move data (SPEC §6.1) |
| Write file (1109h) | DWRITE (offset-addressed) | Server-side writability is authoritative (SPEC §5.4) |
| Lock / unlock region (110Ah/110Bh) | — (local, advisory) | Succeed locally in v1 (SPEC §6.1); no wire verb |
| Get disk free space (110Ch) | DFREE | Server reports host free space, clamped per letter from the negotiated DOS version |
| Get/set file attributes (110Eh/110Fh) | DATTR | Get and set are one verb with a direction flag — TBD |
| Rename file (1111h) | DREN | Both names are counted strings |
| Delete file (1113h) | DDEL | |
| Open file (1116h) | DOPEN | Returns a server-side handle scoped to the session |
| Create / truncate file (1117h) | DCREATE | Create-vs-truncate distinction carried in flags — TBD |
| Find first (111Bh) | DFIND (first) | Opens a cursor in the server's bounded LRU ring, 4 per letter (SPEC §6.1) |
| Find next (111Ch) | DFIND (next) | An evicted cursor returns the no-more-files error in §4, cleanly restartable |
| Seek from end (1121h) | DSEEK / DSTAT (size) | May resolve to DSTAT-size + local arithmetic; whether DSEEK needs to exist on the wire at all is an open question for the contract, since DREAD/DWRITE are already offset-addressed |
| Get volume label / volume info | DSTAT on the letter root | Label is the workspace name (file letters) or the ISO primary volume descriptor (CD letters, Phase 2) |
| MSCDEX presence/version, drive and device-header queries (INT 2Fh AX=15xx) | — (local + attach-time data) | TOC and disc info are fetched at CD attach time and cached DOS-side (SPEC §6.2) |
| MSCDEX AX=1510h device-driver requests: read-long | DSECTOR | 2048-byte data sectors; TOC / Q-channel / audio request codes are Phase 2/3 additions to the same dispatcher |
| MSCDEX audio play/stop/pause/seek (Phase 3) | Control verbs TBD + UDP media (§7) | Designed as additional 1510h request codes, per SPEC §6.2 |

## 4. Server-error → DOS-error mapping — OUTLINE

Principles (SPEC §5.1): the mapping is deliberate, DOS error text
stays truthful, and every server wait is bounded — a timeout or a
dropped session becomes a DOS error (Abort/Retry/Fail through INT 24h
where DOS drives it), never a hang and never a silent retry.

DOS codes below are the conventional INT 21h extended-error values,
listed as the starting point for the agreed table. **They are not
final until checked against the pinned FreeDOS kernel's redirector
error propagation.**

| Server condition | DOS error (outline) | INT 24h behaviour |
|---|---|---|
| Named file does not exist in the workspace | 02h file not found | None (ordinary return) |
| A path component does not exist | 03h path not found | None |
| Workspace policy or role key is read-only; write/create/delete attempted | 13h write-protected (attempt to write on write-protected media) — not generic access-denied, so DOS says the true thing | None |
| Policy denies the path outright (hard-block list, escape attempt) | 05h access denied | None |
| Server handle unknown / already closed / not this session's | 06h invalid handle | None |
| DFIND cursor evicted (LRU ring, SPEC §6.1) or search exhausted | 18h (12h) no more files | None |
| Host volume full on DWRITE/DCREATE | 112h-class disk-full where the kernel propagates it, else write fault — TBD | Fail |
| Name not exposable under the v1 8.3 policy | Never reaches the client as a file: non-8.3 entries are hidden server-side and counted in STATUS (SPEC §6.1) | — |
| DSECTOR outside the image / no CD letter attached | Read fault — exact code TBD | Fail |
| Session dropped / server unreachable mid-call | Device-not-ready class error — exact code TBD | Abort/Retry/Fail; Retry only re-presents the error, it does not silently re-run the call (SPEC §5.3) |
| Session idle HEALTH check fails (detected lazily) | Letters enter the failed state; the *next* file call takes the row above | As above |
| Server internal error (unclassified) | General failure (1Fh) | Fail |

## 5. Per-verb payload notes (skeleton)

- **Handles** are server-side, scoped to the session, and die with it
  (SPEC §6.1). A reconnect therefore invalidates every open handle;
  what the DOS side tells a program holding one is the invalid-handle
  row in §4 — TBD confirmation.
- **Offsets** are explicit in DREAD/DWRITE (seeking moves no data).
  Width (32-bit vs 64-bit) is ADOPT-TBD; DOS files in v1 scope fit
  32 bits, but the field width is a framing decision, not an
  assumption to bake in silently.
- **Timestamps** cross the wire in FAT format (2-second granularity,
  local time), converted server-side at the protocol boundary
  (SPEC §6.1).
- **Attributes** cross as the DOS attribute byte; host-only attributes
  have no wire existence in v1.
- **DFIND** carries the search pattern as a counted string and
  returns one entry per reply (name as a counted string, attributes,
  FAT timestamp, size). Batching multiple entries per reply is an
  open optimisation, not assumed.
- **DFREE** returns the clamped values the DOS side reports verbatim;
  the clamp is computed server-side per letter (SPEC §6.1).

## 6. What the server side must provide (from the survey)

See Handoff.md, 2026-12-16 survey entry, for the full findings. In
short: the drive session is a new session mode in the FerricNet
server on the host side, beside its transfer and management modes,
enforcing the same offline-compiled workspace policy (`owner.py`)
and role keys. Nothing in AGENTD (`src/agentd.cpp` in
`kevsthabest/dynabook-agentd`) is that server — AGENTD is a separate
DOS-side test daemon with an analogous but unrelated session model.

## 7. Open questions for the agreed contract

1. FerricNet's existing frame format, session handshake, HEALTH form,
   and error-code space — ADOPT-TBD throughout, blocked on the server
   source being available to this project (Handoff.md survey).
2. FNSTACK: multiplex interrupt assignment, TCP send/receive call
   shapes, timeout units, receive-window size, and how a blocked
   redirector call polls the stack without timer-tick transmission.
3. Does DSEEK need a wire existence (see §3)?
4. Commit/flush: separate verb, DCLOSE flag, or its own D* verb?
5. One outstanding request per session vs pipelining — v1 proposal is
   one; the media channel is the only concurrent traffic, and it is
   UDP (Phase 3, sequenced datagrams, silence-on-drop, SPEC §6.3).
6. Reconnect semantics for in-flight writes: a DWRITE whose reply was
   lost is ambiguous (applied or not). The contract must state what
   the DOS side may assume — proposal: nothing; the call fails, the
   program's own Retry re-issues it whole.
7. CD attach payload: TOC size and form, and the DSECTOR addressing
   unit (LBA vs MSF on the wire; DOS side converts).

---

*End of draft skeleton. This file becomes the agreed contract only
when the three prerequisites at the top are met and both sides —
this repo and the FerricNet server side — have signed off in their
respective Handoff files.*
