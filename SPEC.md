# FNDRIVE — FerricNet Network Drive System

**Spec v0.7 — LOCKED 2026-12-16: all §9 decisions ruled by the owner. Build
authorization is per-phase and separate; this lock freezes the design.**
Revision history: v0.1 initial design (2026-12-16). v0.2 adds Appendix A
(repositories, PRs, and on-machine artefacts this design builds on). v0.3 folds
in an implementation review pass (2026-12-16): a Phase 0 feasibility gate, the
pinned FreeDOS kernel target, DFIND cleanup, the MSCDEX 1510h dispatcher,
liveness rules, server-side resampling, a UDP media channel, phase
prerequisites, and decision D6. Every change is listed in Appendix B. v0.4
restacks the architecture on the owner's direction: transport moves to
**FNSTACK**, a shared resident IP stack (companion spec FNSTACK-SPEC.md in
this folder), with the IPX-over-UDP gaming shim as its first consumer and
FNDRIVE as its second. v0.5 amends one v0.4 statement on review: the memory
gate is the **combined** resident footprint of stack + shim + FNDRIVE
together (§5.2), not the redirector delta alone. v0.6 resolves a cross-spec
contradiction: §7's AGENTD coexistence now matches FNSTACK §4 (packet-driver
exclusivity, one network shape per boot); also fixes the §6.3 throughput
figure and this document's footer.
Scope: drive letters on the DynaBook backed by FerricNet — live workspace folders,
CD images with MSCDEX and CD audio, and (optionally) floppy images — behind one
resident DOS core.

## 1. Purpose

Give DOS programs on the DynaBook network-backed drive letters that behave like
local drives:

- A **file personality**: a FerricNet workspace (a live folder on LAZYDOG) appears
  as a drive letter. Files placed in the folder from Windows are visible in DOS
  immediately, and vice versa. No transfer step.
- A **CD personality**: a disc image hosted on LAZYDOG appears as a CD-ROM drive
  through MSCDEX, including red-book audio playback through the Ferric ALi audio
  stack.
- A **floppy personality** (optional, late phase): a floppy image hosted on
  LAZYDOG mounted as a block device, for the disks that are images rather than
  files (bootable media, installers that read sectors or check labels).

## 2. Reference point and deliberate divergence

mTCP NetDrive (brutmanlabs.org/mTCP) is the reference design: a DOS block device
driver mounting a remote raw disk image over UDP, under 9 KB resident, images up
to 2 GB, checkpoint/undo on the server.

This design diverges on purpose:

- **File level first, not block level.** The primary personality serves live
  folders, because the owner's workflow is interop with LAZYDOG (staging, game
  library, tools), and FerricNet's server, workspace policy, and role keys
  already implement exactly that model. Images are supported as personalities
  (CD, floppy), not as the foundation.
- **FerricNet transport and security, not a new protocol stack.** Sessions run
  over the existing FerricNet server and inherit its compiled workspace policy
  and role keys. No second server, no second trust model.
- **No CONFIG.SYS requirement for the file and CD personalities.** NetDrive
  needs a `DEVICE=` driver because it is a block device. A redirector loads as
  a TSR from AUTOEXEC or the command line, which keeps boot-file edits inside
  the existing BootSafe discipline. (The optional floppy block personality is
  the exception; see §7.)

## 3. Non-goals

- Not an SMB/NFS client; no interop target other than the owner's FerricNet server.
- No changes to FerricNet's existing transfer-job semantics; drive sessions are
  additive (§5.3).
- No write support in the CD personality (read-only by nature).
- No concurrent multi-client write arbitration beyond FerricNet's existing
  session model; the DynaBook is the only drive client in v1.
- No booting DOS from a network image. All personalities mount after boot.
- No serial transport: the DynaBook has no serial port.

## 4. Architecture

### 4.1 DOS side

One program, **FNDRIVE.COM**, with a resident core and a transient front end:

- `FNDRIVE LOAD` — installs the resident core (once per boot).
- `FNDRIVE MAP <workspace|image> <letter>: [CD|FLOPPY]` — attaches a letter.
- `FNDRIVE UNMAP <letter>:` / `FNDRIVE STATUS` / `FNDRIVE UNLOAD` (only when no
  letters are attached).

The resident core claims:

- The DOS network redirector interface (INT 2Fh, function 11h) for file letters,
  registering each letter in the CDS array as a network drive.
- The MSCDEX redirector extensions (INT 2Fh, AX=15xx) for CD letters.
- (Phase 4 only) a block-device personality for floppy images.

### 4.2 Server side

The FerricNet server gains a **drive session** mode (§5.3, §6.2) alongside its
existing transfer and management modes. Workspace policy stays compiled offline
by the existing tooling (owner.py); the drive session enforces it identically.

### 4.3 Transport

The resident core does **not** embed its own IP stack. It is a consumer of
**FNSTACK** (companion spec, this folder): a shared resident IP stack over
the packet driver (ATHPKT in Option 6), whose first consumer is the
IPX-over-UDP gaming shim and whose second is FNDRIVE. The drive session is
one FNSTACK TCP session running the FerricNet protocol, with the protocol's
proven semantics (including the pure-ACK retry behaviour qualified in RC8);
the Phase 3 media channel is FNSTACK UDP. Letters to the same server share
the one session. FNSTACK's Phase 0 measurement gate precedes this design's
Phase 1, and FNDRIVE's memory budget (§5.2) covers only its own resident
delta on top of the stack.

## 5. Resident core contract

### 5.1 Reentrancy and safety rules

- The core switches to its own stack on entry and never calls DOS services from
  within a redirector handler except through documented safe windows.
- Every server wait is bounded. A timeout or dropped session returns a DOS
  error (surfacing as Abort/Retry/Fail through INT 24h where DOS drives it);
  the core never spins forever inside a file call. A hung network must degrade
  to an error prompt, never a frozen machine.
- Server errors map to DOS error codes deliberately (e.g. workspace read-only
  → write-protect error; file missing → file-not-found), so DOS error text
  stays truthful.

### 5.2 Memory budget

- Resident core target: **≤ 12 KB conventional memory, stretch goal ≤ 9 KB**
  (the NetDrive bar). LOADHIGH-capable; the standalone profiles run JemmEx
  with UMBs available, and the profile's memory gate (S6CHECK /M) is the
  arbiter at integration time.
- No XMS use by the core in Phases 1–2 (the audio stack's /FALIVE windows are
  the machine's XMS consumer; the drive core must not compete). Phase 3 audio
  buffering is the audio backend's budget, not the core's (§6.3).
- Per-letter state table: up to 4 letters in v1.
- **Feasibility gate (Phase 0/1, before Phase 1 commitment):** TCP lives in
  FNSTACK (v0.4), but the binding measurement is the **combined resident
  footprint** — FNSTACK + IPX shim + FNDRIVE together, each with its own
  PSP/MCB and interrupt-wrapper overhead, measured under S6CHECK /M with
  LOADHIGH in the worst configuration (IPX gaming with the game loaded
  from a mapped letter). The per-piece budget above (≤ 12 KB for this
  core) remains a design target, and the redirector delta is reported
  separately for diagnosis — but the gate is the combined number, per
  FNSTACK §4. If it does not fit, the fallback ladder is: relocate
  buffers/state out of conventional memory, split the core, or revise the
  budget on S6CHECK /M evidence. The budget is a gate, not an assumption.
- **XMS accounting:** the Phase 3 ring buffer (~350–384 KB for 1–2 s of PCM)
  is an explicit XMS allocation owned by the audio backend, budgeted
  alongside — never inside — the /FALIVE SoundFont reservation (48 MiB in
  the current Option 6 profile). The combined XMS budget is stated in the
  Phase 3 design note before that phase starts.

### 5.3 Session model

- Sessions attach **eagerly at MAP time**, so an unreachable server or a bad
  key fails at the attach command, not mid-game.
- Authentication reuses the existing FerricNet role keys unchanged. The key
  used determines the ceiling: a reader key yields read-only letters (§5.4).
- Liveness: the session uses FerricNet HEALTH on an idle cadence, driven
  **lazily** — checked on redirector entry when the idle interval has elapsed,
  optionally from the INT 28h idle hook. **Timer-tick (INT 8/1Ch) network
  transmission is forbidden**: sending TCP frames from a timer interrupt
  while arbitrary game code runs is a classic reentrancy failure. On a
  detected drop, attached letters enter a failed state: file calls return
  errors, and `FNDRIVE MAP` (or an explicit `FNDRIVE RECONNECT`)
  re-establishes the session and revives the letters. No silent retries
  inside a game's file call.
- **Wire contract first:** before implementation splits between the server
  (dynabook-agentd) and the DOS client (ferric-drivers), the exact binary
  framing, the server-error → DOS-error mapping table (INT 21h returns and
  INT 24h behaviour), and the INT 2Fh ↔ D* verb mapping are written down as
  a single agreed contract document. Both sides code against the contract,
  not against each other's implementations.

### 5.4 Read/write posture

- Letter writability is the intersection of the workspace policy and the
  session's role key, enforced **server-side** (the DOS side reflects it in
  attributes and error mapping, but the server is the authority, as with all
  FerricNet policy).

## 6. Personalities

### 6.1 File personality (Phase 1)

**Server prerequisite.** The RC8 management role re-check (the open
FerricNet qualification item, Appendix A.1) is completed before the D*
drive-session verbs land, so latent policy bugs are not conflated with new
drive-session bugs.

**Mapping.** Letter ↔ workspace alias from the existing Owner model
(GAMES, APPS, FREEDOS, TEST, PUBTEST, LOGS, TOOLS, and successors). Boot-time
attachments come from `FNDRIVE.CFG` (letter/workspace pairs) so a profile can
come up with its letters already present.

**Redirector call coverage (v1).** The standard redirector set, each mapped to
a drive-session verb:

- File: get/set attributes, open, create, truncate, read, write, seek, close,
  commit/flush, delete, rename, lock/unlock (advisory; mapped to server
  semantics or failed cleanly with a documented code).
- Directory: find first/next, create, remove, get current directory semantics
  per letter (each letter tracks its own current directory, DOS-style).
- Volume: get disk free space — server reports the host volume's free space,
  **clamped to the largest value the caller's DOS version can represent**, so
  old programs do not overflow; get volume label from the workspace name.

**Drive-session verbs (server extension).** A long-lived session distinct from
transfer jobs: `DOPEN/DCREATE/DREAD(doffset)/DWRITE/DSEEK/DCLOSE/DSTAT/
DFIND(First/Next)/DMKDIR/DRMDIR/DREN/DDEL/DATTR/DFREE`, with server-side file
handles scoped to the session. Reads and writes are offset-addressed so DOS
seeks do not imply data movement.

**Kernel target (pinned).** Redirector mechanics depend on kernel-internal
structures (SDA, SFT, CDS entry layout) that differ across DOS versions. The
implementation target is the **FreeDOS kernel shipped in
kevsthabest/dynabook-freedos** — the kernel the machine actually runs — not
generic MS-DOS assumptions. Structure layouts are taken from that kernel.

**Semantics and edge cases.**

- **Names:** DOS sees 8.3, case-insensitive. v1 policy: workspace entries whose
  names are not valid 8.3 are **not exposed** (and are counted in STATUS).
  Server-side short-name aliasing is a possible v2, explicitly out of v1.
- **Timestamps:** server converts host timestamps to FAT format (2-second
  granularity, local time) at the protocol boundary.
- **Locking:** single-client assumption documented; lock calls succeed locally
  (advisory) in v1.
- **Abandoned searches:** DOS programs routinely FindFirst and never iterate
  to completion, and DOS has no "close search" redirector call. Server-side,
  DFIND cursors live in a **bounded LRU ring per letter (4 cursors)**;
  opening a fifth search evicts the oldest, and an evicted cursor's next
  FindNext returns a clean no-more-files error the program can restart from.
  Cursors also expire with the session. Abandoned scans cannot leak server
  handles.
- **Free-space clamp:** see above; the clamp value is a per-letter constant the
  server computes from the negotiated DOS version at session start.

### 6.2 CD personality — data and MSCDEX (Phase 2)

**Server side.** An image store on LAZYDOG holding ISO 9660 images (data-only
discs). The server parses the ISO and presents it through the **same
drive-session file verbs** as §6.1, read-only, so the DOS side stays thin:
ordinary file calls against a CD letter resolve to ISO file reads. Raw sector
reads are available through a `DSECTOR` verb (2048-byte data sectors) for
programs that use MSCDEX READ LONG.

**DOS side.** The core additionally answers the MSCDEX interface for CD
letters. This includes a clean **AX=1510h dispatcher** (the "send device
driver request" function): many games bypass the high-level MSCDEX calls and
submit raw request headers — TOC reads, Q-channel, audio IOCTLs. The
dispatcher is built in this phase, with Phase 3's audio commands designed as
additional request codes in it, so audio lands without refactoring.

- MSCDEX presence/version queries (report 2.23 semantics), drive-letter and
  device-header queries DOS and games actually make.
- TOC and disc-info calls answered from the image's real table of contents
  (the server extracts it at attach time).
- Volume label from the ISO primary volume descriptor.

**Attach model.** `FNDRIVE MAP <image> <letter>: CD`. One image per letter;
image swap is UNMAP + MAP (disc change semantics: the core reports a disc
change to DOS on re-attach so caches invalidate).

### 6.3 CD personality — audio (Phase 3)

**Goal.** MSCDEX audio functions (play, stop, pause/resume, seek to position)
work for mixed-mode discs (CUE/BIN on the server), with red-book audio heard
through the DynaBook's speakers alongside game sound.

**Path.** On a play request, the server streams the track's PCM over a
FerricNet media channel; the DOS side feeds it to the Ferric ALi PCM
backend — the hardware-proven refill engine from the standalone audio
stack. **Resampling 44.1 → 48 kHz happens on the server**: it costs ~8.8%
bandwidth (176.4 → 192 KB/s) and removes a per-sample CPU cost from the
throttled DOS processor, reducing DOS-side mixing to a volume-scale and
saturating add. Playback position is tracked DOS-side against the MSCDEX
position model so games polling position get coherent answers.

**Media channel is UDP, not the control TCP session.** TCP head-of-line
blocking on a lossy Wi-Fi link turns a single retransmit backoff into an
audible stall. The media channel therefore runs as sequenced UDP datagrams
with a jitter ring buffer; a lost datagram is concealed as brief silence,
never waited on. Control (play/stop/seek, TOC, file verbs) stays on the
TCP session.

**Prerequisite.** The audio backend this phase modifies currently spans
open PRs #160, #199, #202, and #210 (Appendix A.3). That chain is merged
before Phase 3 work starts, so the phase is not built on a moving rebase
target. (The merges themselves remain the owner's call, per §9.)

**Budgets and risks (stated plainly).**

- Throughput: 192 KB/s (≈188 KiB/s, the 48 kHz stream after server-side
  resampling) sustained sits inside FerricNet's measured envelope
  (164–450 KiB/s depending on throttle) — above its worst measured rate,
  below its typical ones — so at heavy CPU throttle the margin thins. The design carries a 1–2 second ring buffer and a defined underrun
  behaviour (brief silence, stream continues; position stays truthful).
- Mixing: the M5451 has one PCM path. CD audio and game SFX are **software
  mixed** in the audio backend while a CD letter is playing; CD level is
  adjustable (`FNDRIVE CDVOL`). The alternative (CD yields when SFX plays) is
  specified as a fallback if mixing cost threatens game performance — decision
  point D3 (§9).
- This phase extends the audio stack, not just the drive core; it is specced
  here so the Phase 2 MSCDEX work does not paint it into a corner.

### 6.4 Floppy image personality (Phase 4, optional)

- A block personality sharing the core transport: sector read/write against a
  server-hosted image (360 KB–1.44 MB; 2.88 MB if ever needed), presented as a
  floppy-class drive letter. This personality is a device driver (DEVICE= or
  DEVLOAD) — the one place this spec touches that model — and it is isolated
  from the redirector core so Phases 1–3 do not depend on it.
- FORMAT is implemented as a server-side re-image (fresh blank image of the
  requested geometry), not as track writes.
- **Checkpoint/undo**, borrowed from NetDrive: the server keeps a copy-on-write
  snapshot per mount; `FNDRIVE UNDO <letter>:` discards the session's writes.
  Cheap at floppy sizes, genuinely useful for installer disks.
- Booting from a mounted image is out of scope (mounts happen after boot).

## 7. Boot and profile integration

- In Option 6, FNDRIVE loads after ATHPKT + DHCP (where the profile's network
  leg completes), driven by `FNDRIVE.CFG`. CONFIG.SYS is untouched by
  Phases 1–3.
- **CDS capacity (verified 2026-12-16):** although no `DEVICE=` driver is
  needed, drive letters come from the CDS array sized by `LASTDRIVE=`.
  Option 6's CONFIG.SYS already sets **LASTDRIVE=Z** (CONFIG.SYS sha256
  2a1a48d5…, read firsthand), so the suggested N:/O:/P: letters and any
  successors fit with no CONFIG.SYS change.
- **Failure posture (decision, with rationale):** drive attach failures at boot
  are *loud but non-fatal* — an ECHO in the profile and the boot continues
  without the letters. This deliberately differs from the profile's strict
  S6FAIL gates: the existing gates protect the machine's own subsystems, while
  drives are peripherals whose absence must not strand the machine (the same
  reasoning as the profile's power-leg soft failures).
- AGENTD coexistence: **not concurrent in v1** (aligned with FNSTACK §4).
  FNSTACK owns the packet driver exclusively while loaded, so in an
  FNSTACK boot, AGENTD and FerricNet's transient clients do not run;
  AGENTD remains available in its own boot profiles, as today. Profiles
  choose one network shape per boot. Staging work therefore happens in an
  AGENTD boot, gaming/drive work in an FNSTACK boot — never both at once.
- All profile edits follow the standing discipline: BootSafe-style numbered
  backup, byte-protection of other profiles, hash readback.

## 8. Security model

- No new credentials, no new trust surface. Drive sessions authenticate with
  the DynaBook's existing FerricNet key material and are bound by the same
  offline-compiled workspace policy as every other FerricNet mode.
- The DOS/FDOS/WINDOWS/SAWIFI/AGENT hard-block list and the `C:\FNET*` block
  from the Owner policy apply unchanged; drive letters cannot escape their
  workspace.
- Server-side audit: attach/detach and write operations are logged through the
  existing audit pattern for Owner sessions.

## 9. Decisions needed from the owner

- **D1 — Default letters. RULED (2026-12-16):** `N:` = GAMES, `O:` = APPS,
  `P:` = FREEDOS, as suggested.
- **D2 — 8.3 policy. RULED (2026-12-16):** hide-non-8.3 in v1, as specced —
  **with long file name support recorded as a wanted direction**, not a
  someday-maybe: LFN exposure is the first planned v2 feature. To keep that
  door open, the drive-session verbs carry names as counted strings from
  day one (no fixed 8.3 buffers in the framing), so LFN support later is a
  DOS-side interface addition (INT 21h 71xx semantics), not a protocol
  break. Server-side short-name aliasing remains rejected (collision risk
  against live folders).
- **D3 — CD audio contention. RULED (2026-12-16):** software mixing —
  music and effects both audible (§6.3 as written). CD-yields remains the
  documented fallback only if mixing cost threatens game performance on
  hardware evidence.
- **D4 — Phase 4. RULED (2026-12-16):** in scope as an **optional** late
  phase, as specced; the core design does not depend on it and it may be
  dropped without revisiting this lock.
- **D5 — Implementation ownership. RULED (2026-12-16):** the owner is
  indifferent between the valid arrangements; layout follows the
  separate-repo structure ruled the same day — this project lives in its
  own repository, the drive-session server extension is developed
  alongside it, and integration with the FerricNet codebase is by the
  wire contract (§5.3), not by shared source.
- **D6 — BootSafe interim ruling. RULED (2026-12-16):** agreed — the manual
  discipline (numbered backup, byte-protection, hash readback) satisfies §7
  while BootSafe 0.1 remains on HOLD pending its recovery drill. Precedent:
  the 2026-12-16 Option 6 audio edit (backup C:\AUTOEXEC.BKA, verified
  readback). Phase 1 profile integration is not blocked on BootSafe.

## 10. Verification plan (hardware proofs per phase)

**Phase 1 — file drive.**
- DIR/TYPE/COPY/XCOPY between a letter and a local folder; byte-compare both
  directions (hashes on LAZYDOG).
- Edit a file on the letter in DOS EDIT; verify content on LAZYDOG; place a
  file from Windows; verify it appears in DOS without re-attach.
- Run DOOM entirely from the letter (WAD reads under real game load).
- Resident size measured; conventional-memory headroom compared against the
  profile's S6CHECK /M baseline with a game running.
- Failure drills: server stopped mid-session → DOS error surface, no hang;
  Wi-Fi drop and return → letters fail, RECONNECT revives them; read-only key
  → writes refused with truthful DOS errors.

**Phase 2 — CD data.**
- A CD title from the owner's collection that reads files and queries MSCDEX:
  installs/plays from the letter; volume label and TOC match the image;
  `DSECTOR` spot reads byte-match the image file on LAZYDOG.

**Phase 3 — CD audio.**
- A mixed-mode title: music plays, track changes follow the game, position
  polling stays coherent; SFX and CD audio together (per D3); underrun
  behaviour observed at THROTTLE 4 (the profile's proven gaming level);
  sustained play ≥ 20 minutes without drift or drop.

**Phase 4 — floppy images (if D4 is in).**
- Installer round-trip from a mounted image; checkpoint/undo restores the
  pristine image; geometry handling for 360 KB and 1.44 MB images.

## 11. What already exists and is reused

- FerricNet server, protocol semantics (incl. RC8's qualified retry behaviour),
  Owner workspace model, offline policy compiler, role keys, audit pattern.
- FNSTACK (companion spec): the shared resident IP stack — itself a
  resident-ization of FerricNet's hardware-qualified DOS session code.
  Programme sequencing across both specs: FNSTACK Phase 0 → IPX shim →
  FNDRIVE Phase 1.
- ATHPKT packet driver and the standalone Wi-Fi stack (Option 6).
- The Ferric ALi PCM backend and its refill engine (Phase 3), plus the
  /FALIVE-era audio profile integration in C:\ALILIVE.
- BootSafe discipline for any profile edit (§7).

**New code inventory:** FNDRIVE.COM (resident core + front end), the
drive-session server extension, the ISO presentation layer (server), the
media channel + audio-backend mixing (Phase 3), the floppy block personality
(Phase 4, optional).

---

## Appendix A — Relevant repositories, PRs, and artefacts

All PRs are in **github.com/kevsthabest/ferric-drivers** unless noted. States
verified 2026-12-16. Note this project's pattern: several PRs marked OPEN are
nevertheless hardware-qualified and already live in the Option 6 profile —
qualification precedes merge here, so "open" does not mean "unproven".

### A.1 Repositories

| Repo | What FNDRIVE takes from it |
|---|---|
| `kevsthabest/ferric-drivers` | The standalone driver lineage: Wi-Fi/CardBus stack, ALi audio backend, profile tooling. The FNDRIVE DOS core belongs to this repo. |
| `kevsthabest/dynabook-agentd` | FerricNet and AGENTD: the server, the DOS clients (FN*.COM lineage), the host-side tooling (prepare.py / fnet.py / manage.py / owner.py), and the workspace/role-key policy model the drive session inherits. FerricNet's current qualified build is **1.0.0-rc.8** (transfer suite passed at THROTTLE 0 and 6; management re-check partially complete). |
| `kevsthabest/dynabook-freedos` | Reference mirror of the machine's FreeDOS tree; useful for redirector/MSCDEX interface cross-checks against the shipped DOS. |
| External: mTCP NetDrive (brutmanlabs.org/mTCP) | The block-level reference design of §2. Not a dependency. |

### A.2 Transport and profile foundation (Phases 1–3 prerequisites)

- **PR #174 (MERGED)** — standalone CardBus + ATH5K integration: the Wi-Fi
  stack and ATHPKT packet driver FNDRIVE sessions run over.
- **PR #161 (OPEN, hardware-qualified)** — ATHCONN /F fast-associate + DHCP:
  how the profile gets its lease before any session exists.
- **PR #191 (MERGED)** — S6CHECK: the profile's verification tooling,
  including the /M memory gate cited in §5.2 and §10.
- **PR #193 (OPEN, hardware-qualified, live in Option 6)** — NEC USB mouse
  attachment check: part of the current Option 6 wiring FNDRIVE slots into.

### A.3 Audio backend (Phase 3 prerequisites)

The ALi stack the CD-audio phase feeds, in dependency order:

- **PR #160 (OPEN, hardware-qualified)** — the standalone native audio
  baseline (the C:\ALIRESET build Option 6 ran until 2026-12-16).
- **PR #199 (OPEN, hardware-qualified)** — hardware-bank MIDI routing
  (the /FALINATIVE /FALIMIDI path; DOOM full-speed incl. THROTTLE 5).
- **PR #202 (OPEN, hardware-qualified)** — the PCM refill fix; the refill
  engine §6.3 names as the CD-audio playback path.
- **PR #203 (MERGED)** — direct SF2 loading (/SF:).
- **PR #205 (MERGED)** — the folder-based live loader (/FALIVE, ALIFONT),
  including the patched two-window resident startup.
- **PR #207 (MERGED)** — optional 32 MiB slots (/FALIVE32).
- **PR #210 (OPEN — conflict resolved at head a6516d3d, CI green, merge
  pending the owner's call)** — the 4,096-region bank cap. Its resolved-head
  build is the one bench-verified on 2026-12-16 and now live in Option 6 as
  C:\ALILIVE; the hardware-verified pre-resolution build is in C:\ALIM210.

### A.4 On-machine and host artefacts

- **C:\ALILIVE** (DynaBook) — the current Option 6 audio installation
  (PR #210 resolved-head build); AUTOEXEC.BAT audio leg updated 2026-12-16,
  backup at C:\AUTOEXEC.BKA.
- **C:\FNETRC8** (DynaBook) — the qualified FerricNet RC8 installation,
  including the POLICY\<ROLE> management sets.
- **C:\SF2** (DynaBook) — the SoundFont library (MT32, SC55, CT8MGM, FLOREST,
  YAMAHA, TIMGM), staged and hash-verified.
- **FerricNet kits** (LAZYDOG, `Documents\Codex\2026-12-13\new-chat-3\`) —
  the versioned FerricNet build kits (v071–v091, rc1–rc8) and outputs,
  including RC8OWN (Owner profile) and BOOTSAFE.
- **BootSafe 0.1** (LAZYDOG kit, above) — the boot-edit discipline §7 follows;
  production status HOLD pending its sacrificial-profile recovery drill.

---

## Appendix B — v0.3 review dispositions

Concerns raised in the 2026-12-16 implementation review, and where each one
landed in this spec:

| # | Concern | Disposition |
|---|---|---|
| 1a | ≤12 KB budget vs embedded TCP | Accepted as a **Phase 0 measurement gate** (§5.2); budget is a gate, not an assumption |
| 1b | Phase 3 XMS ring-buffer accounting | Accepted; explicit XMS accounting alongside /FALIVE (§5.2) |
| 2a | Pin the DOS kernel | Accepted; target pinned to the FreeDOS kernel in dynabook-freedos (§6.1) |
| 2b | LASTDRIVE= capacity | **Checked firsthand: LASTDRIVE=Z already set** — no CONFIG.SYS change needed (§7) |
| 2c | Abandoned FindFirst/FindNext | Accepted; bounded LRU cursor ring per letter (§6.1) |
| 2d | MSCDEX AX=1510h raw requests | Accepted; dispatcher built in Phase 2 (§6.2) |
| 3a | Wire framing & verb contract first | Accepted; contract precedes the implementation split (§5.3) |
| 3b | HEALTH liveness vs DOS reentrancy | Accepted; lazy/entry-driven + INT 28h only, timer transmission forbidden (§5.3) |
| 4a | Resample on the server | Accepted; 44.1→48 kHz on LAZYDOG, +8.8% bandwidth (§6.3) |
| 4b | TCP head-of-line blocking on audio | Accepted; media channel is sequenced UDP, control stays TCP (§6.3) |
| 5a | Unmerged audio PR stack before Phase 3 | Accepted as a Phase 3 prerequisite (§6.3); merges remain the owner's call |
| 5b | Finish RC8 management re-check first | Accepted as the Phase 1 server prerequisite (§6.1) |
| 5c | BootSafe HOLD clarification | Recorded as open decision **D6** (§9) — the one item in this review that is the owner's ruling to make |

---

*End of spec v0.7 (locked). All §9 decisions are ruled; everything else is
written to be buildable as stated.*

### A.5 Repository homes (ruled 2026-12-16)

Separate private repos, one per project: `kevsthabest/fnstack` (the shared
stack), `kevsthabest/fndrive` (this project), `kevsthabest/fnipx` (the IPX
gaming shim). Each repo carries its own SPEC.md, PLAN.md, and Handoff.md.
