# FNDRIVE — Handoff

Coordination file for everyone working on this project. Claim a step here
before starting it; leave the result here when you stop.

## Current state (2026-12-17)

- Spec locked: FNDRIVE v0.7 (SPEC.md), all §9 decisions ruled:
  D1 letters N:/O:/P: = GAMES/APPS/FREEDOS · D2 hide non-8.3 in v1, LFN is
  the planned v2 · D3 software mixing for CD audio · D4 Phase 4 optional ·
  D5 separate-repo layout · D6 manual BootSafe discipline satisfies §7.
- RC8 management qualification **PASS** on physical Option 6.
  The full FNDRIVE seat account is preserved below.
- [FNSTACK 0.5c](https://github.com/kevsthabest/fnstack/blob/b1681b53f16fbac85452b9af117924f07ca7a6cb/Handoff.md)
  records **GO** for the shared stack and FNUPPER. This is the technical
  decision on the phase0 branch. Final combined acceptance is on hold.
  No separate owner authorization for integration is inferred.
- [Joint wire candidate 2](WIRE-CONTRACT-DRAFT.md) supersedes both drafts.
  **Signed by the owner 2026-12-17, with a GO for Phase 1** (the owner's
  direct ruling in the FNDRIVE seat chat). D5 is unchanged. Source
  location is parked. Earlier open lists below are historical and
  superseded by this summary.
- **Phase 1 (file drive) is underway** on
  `agent/fndrive/phase1-file-drive`. Final three-resident memory
  acceptance stays on hold until FNDRIVE exists and can be measured
  alongside FNSTACK and FNIPX (per FNSTACK 0.5c and the owner's GO).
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
| 2026-12-17 | Codex | timeout and safety audit | agent/codex/timeout-audit | released |
| 2026-12-16 | Codex | RC8 binary role checks and kernel evidence | agent/codex/rc8-role-check | released |
| 2026-12-16 | Codex | Pinned FreeDOS data layout evidence | agent/codex/kernel-layout | released |
| 2026-12-16 | Codex | Booted FreeDOS prerequisite probe | agent/codex/guest-probe | released |
| 2026-12-16 | Codex | RC8 roles under booted FreeDOS | agent/codex/rc8-guest | released |
| 2026-12-16 | Codex | Post-FNWIFI management guest recheck | agent/codex/rc8-relaunch | released |
| 2026-12-17 | Codex | RC8 FreeCOM batch startup | agent/codex/rc8-freecom | released |
| 2026-12-17 | Codex | RC8 FreeCOM management DHCP | agent/codex/rc8-dhcp | released |
| 2026-12-17 | FNDRIVE seat | RC8 management re-check — physical verification on the DynaBook (owner's direct authorization, this date) | agent/fndrive/rc8-physical-verification | done 2026-12-17, see below |
| 2026-12-17 | Codex | Joint wire candidate and physical evidence | agent/codex/wire-reconciliation | released |
| 2026-12-16 | Codex | Wire candidate, transport checks and RC8 review | agent/codex/wire-review | released |
| 2026-12-16 | FNDRIVE seat | Preparatory survey + wire-contract skeleton (no DOS code) | agent/fndrive/prep-survey-wire-draft | done 2026-12-16, see below |
| 2026-12-17 | FNDRIVE seat | Phase 1 — file drive (redirector + D* drive-session server), per PLAN Phase 1 and the signed wire contract candidate 2 | agent/fndrive/phase1-file-drive | claimed 2026-12-17 |
| 2026-12-17 | FNDRIVE seat | QEMU guest integration stage (owner's typed go, this date): real build 2046 kernel + FNSTACK + FNDRIVE.COM against the real server | agent/fndrive/phase1-file-drive | claimed 2026-12-17 |
| 2026-12-17 | FNDRIVE seat | Hardware qualification preparation: runbook, staging list, batch files, server config under hardware/ — prepared only; the hardware run itself awaits the owner's own go | agent/fndrive/phase1-file-drive | prepared 2026-12-17 |
| 2026-12-17 | FNDRIVE seat | 64 KiB SFT position wrap fix (owner's go, this date): dword position advance in w_read/w_write, DTA pointer normalization, >64 KiB regression test, server TCP_NODELAY | agent/fndrive/phase1-file-drive | claimed 2026-12-17 |
| 2026-12-17 | FNDRIVE seat | Review follow-ups to 31b1ebe (owner's typed yes, this date): chunk clamp at the DTA segment boundary, SFT size correction on zero-write truncation, non-repeating large-file patterns + straddle test; frame-size amendment proposal withdrawn pending latency measurement | agent/fndrive/phase1-file-drive | claimed 2026-12-17 |
| 2026-12-17 | FNDRIVE seat | Review follow-up to e55440e (owner's go, this date): canonicalize the DTA pointer per chunk (FNSTACK rejects off+cap reaching 0x10000, equality included); mock enforces the real boundary rule; write-straddle test added | agent/fndrive/phase1-file-drive | claimed 2026-12-17 |
| 2026-12-17 | FNDRIVE seat | Bench stage on the bulk-copy truncation (owner's ruling "Amend", this date): contract amendment to the read-side short-count rule, w_read fix, fault-injection test, last-error retention in STATUS, per-DREAD server logging, 5 MB guest sustained transfer | agent/fndrive/phase1-file-drive | claimed 2026-12-17 |
| 2026-12-17 | Codex | Pinned SDA search mask correction | agent/codex/find-mask | released |
| 2026-12-17 | Codex | Slice 1a counted-string interoperability | agent/codex/counted-strings | released |
| 2026-12-17 | Codex | CP437 and CP850 names | agent/codex/oem-names | released |
| 2026-12-17 | Codex | Host file I/O and D7 boundary tests | agent/codex/file-io | released |
| 2026-12-17 | Luna (FNDRIVE seat) | Coordinated timeout-audit staging to DynaBook via AGENTD | agent/codex/timeout-audit | released |

## 2026-12-17 — Codex — slice 1a interoperability correction

On agent/codex/counted-strings, the server and independent client now
encode S and P lengths as little-endian u16 per candidate 2 §4.
Previously both used one byte, so the independent suite missed the
incompatibility with the literal ATTACH vector. The socket suite now
sends that exact frame, checks the returned label and rejects invalid
counts, trailing bytes and I/O ranges crossing the u32 limit.
The refusal test requires 530 and accepts Windows abort/reset or EOF
afterward. 19 socket tests and 6 offline wire tests passed on LAZYDOG.
No guest or hardware run. The Phase 1 claim stays with the FNDRIVE seat.

Historical note, superseded by the OEM correction below. Extended OEM paths
still need attention. The server accepts 437/850 in negotiation but
its current path and name codecs use ASCII. Do not infer extended
character support from the handshake.

## 2026-12-17 — Codex — CP437 and CP850 server names

Built on 2a075c5, including its u16 counted-string correction.
Negotiated OEM handling now covers path reads, lookups, mutations,
wildcards, DFIND replies and visibility counts. Aliases remain ASCII.
Case folding preserves a byte when uppercase would expand or leave
the page. Hidden collisions also block creation with 05h.

LAZYDOG host tests passed 22/22 plus 6/6 wire fixtures. Two concurrent
connections resolved 9Bh as cent and o-slash respectively. Accented
directory and file operations passed. Mock directory entries exercised
case collisions on Windows. DOS country-table equivalence awaits the
separately authorized guest stage. No guest or hardware runs.
The FNDRIVE seat retains its Phase 1 claim.

## 2026-12-17 — Codex — host I/O contract checks

Branch agent/codex/file-io includes both prior corrections (u16 strings
and OEM names). The FNDRIVE seat retains its Phase 1 claim.

- DREAD on a write-only handle now returns 05h. The original socket
  test returned file bytes. DSEEK now uses the open descriptor and
  returns 19h for positions outside the unsigned 32-bit range.
- Unbuffered host file operations expose short counts directly.
  No-space errors now map to 70h, with other write faults at 1Dh.
  Metadata refuses sizes beyond u32 and bounds the FAT year.
- LAZYDOG verification passed 26 server tests and 6 wire fixtures.
  A 502-byte write (528-byte frame) and read passed with client socket
  calls capped at 256 bytes. EOF, short reads, zero-count truncation
  and extension, flush, seek and close passed. Short writes, no-space
  errors and seek bounds used test doubles. This is a host transport
  check only. No D7 guest or hardware execution.

## Owner ruling — wire contract signed, Phase 1 GO (2026-12-17)

The owner signed joint wire candidate 2 (`WIRE-CONTRACT-DRAFT.md` at
db960f3) and authorized Phase 1 in the FNDRIVE seat chat on
2026-12-17 ("Sign candidate 2 and GO for Phase 1"). Scope notes:

- All three PLAN prerequisites are now met: FNSTACK Phase 0 technical
  GO (0.5c), wire contract agreed (this signature), RC8 management
  re-check passed on hardware (evidence below).
- The four calls the reconciliation left open are decided as they come
  up during Phase 1, not pre-ruled: host endpoint as written in the
  contract (dedicated mode, TCP 8023 on LAZYDOG), HEALTH counter
  sources, the 502-byte DREAD/DWRITE chunk question, and the role
  profile that authenticates a drive session.
- Server source location remains parked under D5; the drive-session
  server is developed alongside this repo and integrates by the wire
  contract, not shared source.
- No merge to `main` is implied by this ruling; branch discipline
  stands.

## Phase 1 slice 1a — host drive-session server (2026-12-17)

Built by the FNDRIVE seat directly (the runtime execution-risk flag
for this script-bearing stage was cleared by the owner's typed yes in
the seat chat; a first subagent dispatch stopped on that flag before
writing anything, and its prepared design was adopted).

Deliverables on this branch:

- `server/drive_server.py` — stdlib-only, cross-platform host server
  implementing the signed contract exactly: dedicated drive banner
  and line phase (single AUTH attempt against configured RC8-style
  role profiles, ROLE, DRIVE 1 binary transition), 16-byte framing
  with sequenced request IDs and close-on-framing-error, and all
  Phase 1 verbs (ATTACH/DETACH/HEALTH, DOPEN/DCREATE/DREAD/DWRITE/
  DSEEK/DCLOSE/DSTAT/DFIND/DMKDIR/DRMDIR/DREN/DDEL/DATTR/DFREE).
  Policy is enforced server-side per SPEC §5.4: source allowlist
  before AUTH, per-alias role grants, publisher-only mutation ceiling
  intersected with workspace mode and recomputed on every mutation
  (13h), policy-blocked paths 05h, traversal/device/absolute names
  rejected, symlink escapes confined, invalid-8.3 and case-colliding
  names hidden and counted (ATTACH snapshot), audit log for
  attach/detach/writes with no key material. HEALTH returns the exact
  125-byte RC8 line under the contract's host convention (rx/tx =
  application frames modulo 65536 sampled before the reply, zeros for
  unavailable measurements).
- `server/workspaces.example.json` + `server/README.md` — Owner-style
  configuration (alias → folder + mode + grants).
- `tests/test_drive_server.py` — 17 socket-level tests through an
  independent contract client: session transition and wrong-key
  refusal with no second attempt, attach of all three aliases with
  hidden count, ungranted alias 05h, HEALTH shape (125 bytes, 13
  uppercase hex words), full verb round-trip incl. create taken=2,
  seek-from-end, flush-then-close, stale handle 06h, find exhaustion
  12h, reader mutation 13h, read-only workspace refusing publisher,
  traversal/device paths 05h, missing file 02h, detach-with-live-
  handle refusal, DATTR get/set, framing-error connection close, and
  audit-log contents (asserting the key never appears in it).

Verification: `python -m unittest discover -s tests` — 17 passed;
the pre-existing `tests/wire_review.py` fixtures also pass (6).
Nothing DOS-side yet; no hardware touched.

Contract ambiguities flagged (choices made, open for review — none
silently widened):

1. DRIVE 1 acceptance set is unspecified in the contract; the server
   accepts code pages 437/850 and DOS major 7.
2. ATTACH `hidden` count scope: implemented as a bounded whole-tree
   snapshot at attach (STATUS language supports the snapshot reading).
3. DFREE geometry: synthesized 512-byte sectors × 8, cluster counts
   clamped to the u16 fields with free ≤ total; the contract's
   per-version clamp question stays open.
4. DATTR set fidelity: only the read-only bit has a host
   representation (mode bits); the resulting attribute is recomputed
   from host state (archive reported for regular files), per the
   contract's reply shape.
5. DFIND attribute filtering: DOS find semantics — entries carrying
   hidden/system/directory bits surface only when the search attr
   requests that class.

Next slice: 1b, the DOS redirector (FNDRIVE.COM) against FNSTACK's
D7 contract and the pinned build-2046 kernel; its guest and hardware
stages return to the owner for a go as they arise.

### Slice 1a corrections incorporated (2026-12-17, Codex rounds)

Three correction rounds by the Codex seat were fast-forwarded into
this branch (tip 30a5caf), each verified firsthand by the FNDRIVE
seat before incorporation — contract text re-read, diffs inspected,
suites re-run on the merged tip (26/26 server tests, 6/6 wire
fixtures):

1. **Counted strings are u16** (`agent/codex/counted-strings`,
   2a075c5). Slice 1a's server and its test client both encoded the
   S/P length prefix in one byte; the signed contract §4 defines
   S = u (16-bit) count. The shared mistake is exactly why the
   original tests passed — the lesson is recorded: a client written
   from the same reading as the server cannot catch a framing
   misreading; the wire fixtures are the independent check.
2. **OEM filenames** (`agent/codex/oem-names`, b574ee6). Paths are
   decoded/encoded with the session's negotiated code page (CP437 /
   CP850) instead of ASCII; accented names and directories work,
   and case-fold collisions under the active code page are hidden
   and overwrite-protected.
3. **File I/O semantics** (`agent/codex/file-io`, 30a5caf).
   Write-only handles no longer permit reads (access enforced at
   open and per verb), disk-full returns 70h, and end-relative
   DSEEK resolves against the open handle rather than the pathname.
   The suite now also covers a 502-byte transfer across a simulated
   256-byte transport window.

Still open from these rounds: FreeDOS country-table compatibility
of the OEM handling — a guest-stage verification item, carried into
slice 1b's test list.

## Phase 1 slice 1b — DOS redirector FNDRIVE.COM (claimed 2026-12-17)

Claimed by the FNDRIVE seat on this branch, on the owner's typed yes
in the seat chat (the runtime execution-risk flag for this stage was
cleared there; the work runs directly from that chat). Scope:
`src/fndrive.asm` (NASM, FNIPX lineage) — transient front end
(LOAD / MAP / UNMAP / STATUS / UNLOAD / RECONNECT), resident INT 2Fh
AH=11h redirector implementing the signed contract §5 routing table
against the pinned build-2046 kernel conventions proven by
`docs/prerequisite-checks.md` (live registers on entry, filename at
SDA+9Eh, DTA far pointer at SDA+0Ch, SFT in ES:DI with size +11h /
position +15h / flags +05h, CDS stride 88 with flags at +43h
published as C000h), FNSTACK D7 session engine with the contract §2
timeout discipline, and Unicorn emulator tests in the FNIPX pattern
whose mock FNSTACK bridges to the real `server/drive_server.py` over
a localhost socket. The QEMU guest stage (booted kernel, real CDS
publication, SDA find-data offset confirmation) remains a separate
stage requiring the owner's go.

### Slice 1b result (2026-12-17)

**Built and emulator-verified.** `src/fndrive.asm` (~4,100 lines,
pure NASM, FNIPX lineage) assembles via `build.py` to FNDRIVE.COM
(14,161 bytes; resident image 9,569 bytes — inside the SPEC §5.2
12 KB budget). SHA-256 of the verified build:
`222dfd9a17468fe1fcacd2cc3070ce595e5cbce16e152eecc6d1efad720bca86`.

Tests: `tests/test_fndrive.py` (Unicorn; the mock FNSTACK bridges
TCP to the real slice-1a server on a localhost socket) — **9/9
pass**, and the full repo suite is green with them: **26/26 server
tests, 6/6 wire fixtures**. Covered: LOAD goes resident within
budget and publishes CDS N:/P: (flags C000h, paths "N:\"/"P:\")
with ATTACH in the server audit log; open/read/seek/close through
INT 2Fh against the live server (SFT size/flags/position, short
EOF read, end-relative seek, close drops the SFT refcount);
create/write/read-back/delete; DFREE in both 110Ch and 11A3h forms
(AH kept clear on 110Ch); find first/next incl. the locally served
volume label; a read-only workspace refusing create with 13h; a
killed transport failing reads with 15h and the session staying
failed; MAP succeeding from a second invocation after the server
comes up; and the stock FerricNet banner refused with no credential
sent.

Bugs found by the harness and fixed in this slice (each cost a
real failure first): the entry stub pushed DS/ES before PUSHA while
the FR_* frame offsets assumed the reverse order (private calls
read the wrong frame slots); the saved frame is now captured into a
resident copy at entry and written back at exit, because the
caller's SS is usually a foreign segment and [SS:BX] addressing
from the private stack read the wrong memory; `tcp_recv_exact`
computed its chunk size in DX before calling `budget_remaining`,
which clobbers DX; the front end stored the SDA pointer with
DS-relative stores immediately after INT 21h 5D06h returned the
SDA segment in DS (the pointer landed inside the SDA — CS overrides
added); `fill_sft` stored the flags word after loading the metadata
words into AX, publishing the FAT date's low byte as the drive
index; `io_total` was a word but is added into a 32-bit offset,
pulling `io_chunk` into the high half (now a dword); `w_seek`
loaded the reply position into EAX before calling `sft_ptr`, which
reloads AX with the SFT segment; the SFT verbs passed their handle
record to `xact_simple`, which reads the frame mapping byte from a
map record — they now go through `xact_handle`; `w_close`/`w_flush`
never set the DCLOSE body length (CX), so the frame copy loop ran
away with a stale count; the CFG parser's letter store computed its
entry index in AX, destroying the letter in AL; the front end's
verb dispatch consumed SI, and MAP/UNMAP now resume the command
tail from a saved pointer, with MAP additionally preserving the
tail across its alias copy; `pv_map` fetched FR_SI after loading
the caller's DS, reading the frame from the caller's segment.

## 2026-12-17 — Codex — build 2046 search mask

The original 90f8eef fixture and assembly both used 2AAh. Build 2046
stores BL at DS:056Dh before AX=111Bh. Its DTA store at DS:032Ch
anchors SDA at DS:0320h, placing SAttr at +24Dh. DosRename passes
DS:03BEh and DS:043Eh as source and destination, confirming +9Eh and
+11Eh. Reference kernel.asm lines 815–831 and dosfns.c lines 1077–1087
agree. The fixture now sets opposite search classes at the old offset.

Static check: python tests/check_sda.py PATH_TO_KERNEL.SYS. The original
constant failed and the corrected three constants passed. Rebuild and
rerun the redirector tests before relying on the new image. The prior
COM hash and 9/9 result apply to the original code only.

Still guest-stage items: verify actual find and rename calls, FreeDOS country-table
compatibility of the OEM filename handling; real-kernel CDS
publication and INT 24h retry behaviour. Next stage is the QEMU
guest integration, which needs the owner's go.

## 2026-12-17 — FNDRIVE seat — find-mask correction incorporated

Fast-forwarded `agent/fndrive/phase1-file-drive` from 90f8eef to
4a26786 (Codex `agent/codex/find-mask`) after firsthand review: the
only assembly change is SDA_FINDATTR 2AAh → 24Dh plus header
comments; the fixture now poisons the old offset with the opposite
search class so the test discriminates; `tests/check_sda.py` pins
the three SDA offsets against the build 2046 KERNEL.SYS hash.

Rebuilt and re-verified in this seat (Codex had no local NASM):
FNDRIVE.COM 14,161 bytes, SHA-256
244cd3f159ab70aab8e5c97f9ad9a5ba072154a340c61a9d052559cc88de060a
(size unchanged — a constant swap; the 90f8eef hash is superseded).
Full suite green on the merged tip: 35/35 pytest (9 redirector +
26 server) and 6/6 wire fixtures. The guest-stage item list in the
Codex section above is unchanged; QEMU still needs the owner's go.

## 2026-12-17 — FNDRIVE seat — QEMU guest integration stage PASS

Owner's typed go ("Yes — run the QEMU guest integration stage",
2026-12-17 13:29 AST). Harness: `guest/run_guest.py` boots the pinned
build-2046 KERNEL.SYS (hash-checked at image build) under QEMU i386
with an ISA NE2000 + Crynwr driver, FNSTACK configured for QEMU
user networking (guest 10.0.2.15, peer 10.0.2.2), and the real
`server/drive_server.py` on the host. FNDRIVE.COM 14,261 bytes,
SHA-256 74860e6d371ced9d2863461e41fb1d2c70914b61d7537aec7ffcf6832cbcc5da.
Full suite on this tip: 36/36 pytest, 6/6 wire fixtures.

Result: **GUEST RUN PASS, 17/17 checks**, reproducible across runs.
Letters N: (GAMES, writable) and P: (FREEDOS, read-only) attach at
LOAD and publish in the real kernel's CDS. Verified end-to-end in
the guest: DIR with correct names/sizes/dates and volume labels,
subdirectory find, TYPE of a CP437 accented name (CAFÉ.TXT), shell
redirect write, REN, DEL, small COPY and a 5,000-byte COPY with
byte-identical content confirmed on the server side, read-only
letter reads. Live find (SDA+24Dh) and rename (SDA+11Eh) are
confirmed against the real kernel — the guest-stage items from the
search-mask section above are closed for find/rename and CDS
publication.

Three defects were found and fixed during the stage, each invisible
to the emulator fixture for the same shared-assumption reason as
the earlier u16 and SAttr catches:

1. Server DFIND treated the kernel's expanded pattern
   `????????.???` as a dotted regex, so no name ever matched and
   every DIR failed. The server now matches on true 11-byte FCB
   forms (`*` fills its part with `?`). The fixture had written
   `*.TXT` into the SDA itself, skipping kernel canonicalization.
2. Find results were written in the MS-DOS user-DTA layout at the
   SDA buffer; build 2046's kernel reads a dirent immediately after
   the 21-byte search record (name at DTA+21, attr +32, time +43,
   date +45, size +49). Proven with a pattern-fill diagnostic in
   the guest (each byte written as its own offset). `fill_dta_entry`
   now writes that layout and bounds the counted name by its length
   — the reply buffer is reused, so an unbounded copy picked up the
   previous entry's tail (a DIR showed SUBDIR with a stale TXT
   extension).
3. FreeCOM COPY failed to any network target with "disc full".
   COPY pre-sizes its target via lseek + a zero-count write
   (copy.c sizeChanged block); `w_write` swallowed CX=0 locally, so
   the DWRITE-0 truncate never reached the server, and its finish
   path returned the new SFT position in CX instead of the byte
   count. Both fixed; a zero-count write now sends one DWRITE with
   count 0 (the contract's set-length form) and reports 0. The
   first fix attempt hung the guest: the data-copy loop ran with
   CX=0 and `loop` wrapped to 64K, smearing the resident image;
   the loop now skips on zero. Regression test:
   `test_zero_write_truncates_and_write_reports_count`.

Two suspected defects were investigated and cleared with evidence:
- Extended open (112Eh): a probe set 6C00h's registers MS-DOS-style
  (action in CX) and got action 0. Ground truth from the booted
  kernel: 6C00h takes the action in DX and the create attribute in
  CX (stored at SDA+2DFh with the archive bit set); with the
  correct registers the SDA words at +2DDh/+2DFh/+2E1h hold exactly
  (action, attr, mode). `w_xopen` was never wrong.
- Seeks: the booted kernel emits no redirector call for INT 21h
  42h — position is kernel-local in the SFT and read/write carry
  it. The 1121h wrapper exists but the full 42h path does not use
  it for these SFTs.

Still open after this stage: INT 24h retry behaviour (never
triggered; the redirector returns errors directly per contract §5
and the session-failure path is covered by the fixture's 15h
test), and country-table case folding beyond CP437 (the guest ran
code page 437; the accented-name round trip passed there). DOOM
from a network letter and the failure drills remain hardware-stage
items, needing the owner's go.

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


## 2026-12-17 — Codex — joint candidate 2

Integrated physical evidence from ea0d578 with the guest work at
5bbaa0d. Both parents remain in Git history. The single wire draft
resolves the skeleton's Phase 1 placeholders and explicitly defers
the CD and media extensions. Six offline wire checks passed, including
new seek, flush/close and error vectors. No Phase 1 code, deployment,
owner approval or FerricNet signature included.

## 2026-12-17 — FNDRIVE seat — hardware qualification STAGED (run pending)

The owner gave the GO in his own words this date: "GO for FNDRIVE
Phase 1 controlled hardware qualification using commit 37be5aa.
Stage and verify the candidate, prepare the test batches, and
proceed through the hardware verification plan. Preserve all
existing boot profiles and defaults. No permanent installation or
merge. Record results in Handoff.md."

Staged via AGENTD (192.168.2.202:8023) into fresh folders, every
file hash-verified on arrival against the staging copies:

- `C:\FNDRIVE\FNDRIVE.COM` — 14,261 B, sha256 74860e6d… (the
  37be5aa candidate, rebuilt byte-identical before staging)
- `C:\FNDRIVE\FNDRIVE.CFG` (SERVER 192.168.2.148, PORT 18023,
  MAP GAMES N, MAP FREEDOS P), `KEY.TXT` (publisher role key,
  copied LAZYDOG-side from the RC8 mgmt profile; never in the repo),
  `FILEOPS.BAT`, `DOOMN.BAT`
- `C:\FNDTEST\` fixtures: BIG.BIN (5,000-byte pattern), SMALL.TXT,
  TREE\A.TXT, TREE\SUB\B.TXT

Already on the machine, verified present by AGENTD stat:
`C:\S6TOOLS\S6CHECK.COM` (on the Option 6 PATH),
`C:\FNTEST\FNUBENCH.COM` (the FNUPPER build, 19,893 B),
`C:\FNTEST\FNIPX.COM`, `C:\FNTEST\FNIPXNP.COM`.

LAZYDOG side prepared: workspaces `C:\Users\kevst\fndrive-hw\`
(GAMES write: HELLO.TXT, BIG.BIN, BIG600.BIN, DOOM\ — the
fnipx-dosbox build, DOOM.EXE + DOOM1.WAD shareware 1.9, chosen
because it is byte-identical to the DOSBox netplay peer; the
runbook's eXoDOS registered suggestion yields to that), FREEDOS
read: FD.TXT), per-role profile keys from the RC8 mgmt profiles,
server listening on 0.0.0.0:18023 (allow 192.168.2.60 +
192.168.2.202), audit log in the same folder.

No boot profile, AUTOEXEC or CONFIG.SYS was changed. The
qualification run itself is attended (Option 6 console steps in
hardware/RUNBOOK.md) and its results land here when it completes.

## 2026-12-17 — FNDRIVE seat — hardware qualification: interim results and the 64 KiB position wrap

Attended Option 6 run against the staged 37be5aa candidate, server
on LAZYDOG :18023. Interim verdicts:

- Step 1 (memory baseline): S6CHECK readings not yet collected.
- Step 2 (file operations): **PASS.** DIR/TYPE/COPY/XCOPY/EDIT on
  both letters; every server-side write hash-verified against the
  C: originals from LAZYDOG.
- Step 3 (live synchronization): **PASS.** Create, rename and
  delete performed in the LAZYDOG workspace appeared on N: on the
  next DIR with no remap.
- Step 4 (DOOM from N:): **FAIL, root-caused** — see below.
- Step 5 (failure drills): **partially proven unplanned.** The TCP
  connection died during an inactive stretch (server stayed up, no
  DETACH was ever sent); STATUS showed the session FAILED with the
  letters intact, and `FNDRIVE RECONNECT` re-attached both mappings
  and revived the drives. Server-kill and read-only drills still
  owed. The idle drop itself is an open observation, not yet
  attributed (FNSTACK idle TCP behaviour is one candidate).
- First MAP after LOAD failed once with error 15h (session not
  ready) on a cold stack; the immediate retry mapped cleanly.
  Recorded as a cold-start transient; if it recurs it deserves its
  own look.

**The 64 KiB wrap.** DOOM GPF'd bit-identically on every launch
(DOS/4GW error [35] at 008F:4C3E, same registers, THROTTLE 0 or
not), XCOPY copied only the 771-byte DEFAULT.CFG out of the DOOM
folder, and long COPYs re-read the same blocks forever. One defect
explains all three: `w_read` and `w_write` advanced the SFT file
position with a **16-bit add against the 32-bit position**, so the
carry into the high word was lost and any sequential transfer
wrapped at 64 KiB. The guest stage missed it because its largest
file was 5,000 bytes — the same shared-assumption species as the
u16 and SDA catches, this time a size assumption.

Fix (owner's go, this date, including a transfer-speed look):
- `w_read`/`w_write` finish: dword position advance.
- DTA seg:off targets normalized per chunk in both verbs (the same
  wrap species on the buffer pointer).
- Server: TCP_NODELAY on accepted sockets (one request in flight,
  answered at once; Nagle can only add delay).
- Regression test `test_large_file_crosses_64k_boundary` (200,000
  bytes each way in 8192-byte calls) — failed before the fix,
  passes after. Guest stage extended with a 200,000-byte COPY,
  host-verified: **19/19 PASS**. Full suite **37/37 + 6/6 wire
  fixtures**. New build: FNDRIVE.COM 14,299 bytes, sha256
  98572c4fc4a77e7e75fa53f49e4cd6f9c3e44df7aa9411e0a18bad5aa4544530.

**Speed, honestly scoped.** The DOS transport loops already block
inside FNSTACK per call (no poll tax), frames go out as single
sends on both sides, and reads land DTA-direct. The structural
limit is the contract itself: one outstanding request carrying at
most 502 body bytes, so throughput is bounded by frame round trips
(~10 KB/s observed on hardware). **Proposed amendment for the
owner's and the FerricNet seat's consideration, not implemented:**
raise the frame body cap (502 → 4096) in a contract revision;
FNSTACK moves the bytes in 256-byte calls either way, so the win
is 8x fewer turnarounds. Server and redirector changes are small;
it needs a re-sign because the frame format is the contract.

Restaging the fixed build awaits an AGENTD window (the owner will
open one when back at the machine). After restage: DOOM from N:
retest, the two remaining drills, step 1 readings, then step 6.

## 2026-12-17 — FNDRIVE seat — review follow-ups to 31b1ebe

An external source-level review of 31b1ebe raised three findings;
each was verified firsthand against the source and FNSTACK's API
contract before being acted on, and all three were real:

1. **DTA straddle (was: incomplete).** FNSTACK's contract states
   "No segment wrap" for data buffers. The 31b1ebe normalization
   fixed each chunk's base, but a chunk could still cross the
   segment end mid-transfer. Both verbs now clamp the chunk at
   the DTA segment boundary; the loop continues at the normalized
   base. New test `test_read_with_dta_near_segment_end` places the
   DTA 512 bytes before a segment end and asserts both the bytes
   and that no recorded FNSTACK call wraps its segment. (Its first
   run also exposed a harness artifact: the fixture segments sit
   one paragraph apart, so the normalized DTA landed on the SFT
   page; the test now uses a scratch segment.)
2. **Truncation bookkeeping.** The SFT size only ever grew, so a
   zero-count write that shortened a file left a stale size DOS
   would trust (seek-from-end past the real EOF). A set-length
   write now sets the size to the position, shrink or grow. The
   zero-write regression test asserts the SFT size directly.
3. **Test patterns.** The 200,000-byte fixtures used a pattern
   with a 256-byte period, which makes data replayed from 64 KiB
   earlier byte-identical — blind to the exact bug class. Both
   the pytest and guest patterns now derive each byte from the
   high address bits ((i>>9)^i), and the guest host-side compare
   stays decisive.

Both new/changed tests fail against the 31b1ebe binary and pass
against the fixed one. Full suite **38/38 + 6/6 wire fixtures**;
guest stage **19/19 PASS** (the run also needed the system QEMU:
the extracted local 8.2.2 now aborts on the VM image's newer
system modules, so run_guest.py accepts a FNDRIVE_QEMU override).
New build: FNDRIVE.COM 14,361 bytes, sha256
3e3fa23437141da07dc50d4967a7bc6a271b794748b159921f62c2a93ade72d7.

**Frame-size amendment: withdrawn.** The review's performance
objection stands — 502-byte frames bound throughput by round
trips, but the observed ~49 ms per frame is not yet attributed:
if it is spent per transport exchange inside FNSTACK (256-byte
buffers, one outstanding payload), larger frames would buy
little, and a naive enlargement does not fit the 12 KB resident
budget in any case. The signed contract stays unchanged. Next
performance step is measurement (per-frame vs per-exchange
latency on hardware), not a bigger frame.

## 2026-12-17 — FNDRIVE seat — review follow-up to e55440e: the boundary is exclusive

A second external review confirmed the position fix, the
truncation bookkeeping and the new patterns, and caught one
remaining discrepancy in the segment clamp — verified firsthand
in FNSTACK's tcp.S before acting:

```
movw 16(%si),%ax     ; capacity
addw 12(%si),%ax     ; + data offset
jc   invalid_stream  ; carry -> invalid argument
```

FNSTACK rejects any buffer whose offset + capacity **carries**
out of 16 bits — a buffer ending exactly at 0x10000 (FFF6h + 10)
is refused, and the redirector treats that refusal as fatal to
the session. The e55440e clamp allowed exactly that case, and
the test mock shared the assumption (its assert permitted
off + cap == 0x10000).

Fix (owner's go, this date), per the review's recommendation:
- Both verbs now hand FNSTACK a **canonical** DTA pointer per
  chunk — segment advanced by the offset's whole paragraphs,
  offset in 0..15 — so no call can come within hundreds of
  bytes of the line. The clamp and the earlier normalization
  are gone; one mechanism replaces both. The build shrank
  42 bytes in the exchange.
- The test mock now enforces FNSTACK's real rule (capacity 0,
  or offset + capacity reaching 0x10000, returns FF03) and the
  straddle assert is strict. A write-side straddle test joins
  the read-side one. The read straddle test fails against the
  e55440e binary under the corrected mock and passes now.

Full suite **39/39 + 6/6 wire fixtures**; guest stage **19/19
PASS**. New build: FNDRIVE.COM 14,319 bytes, sha256
5c2c81b1d4d111f086916af30e68b25abe6f91762f6282f2de13837267ecf77e.
This is the restage candidate; it supersedes 74860e6d, 98572c4f
and 3e3fa234.

## 2026-12-17 — FNDRIVE seat — bdce903 restaged to hardware

Owner's go in chat this date, following the external review's
PASS on bdce903. Via AGENTD: the on-machine FNDRIVE.COM was
hash-confirmed as the old build (74860e6d…), copied to
C:\FNDRIVE\FNDRIVE.BAK, and replaced; the new file hash-verified
on the machine as 5c2c81b1d4d111f086916af30e68b25abe6f91762f6282f2
de13837267ecf77e. The LAZYDOG drive server was restarted on the
current code (adds TCP_NODELAY; the process from the first
staging predated it): pid 40004, listening on :18023, error log
empty. Nothing else on either machine changed.

Awaiting the attended Option 6 run: S6CHECK readings (step 1),
DOOM from N: (step 4 retest), server-kill and read-only drills
(step 5 remainder), combined IPX step (step 6).

## 2026-12-17 — FNDRIVE seat — hardware run, step 4 retest: further, new failure

With bdce903 staged, DOOM from N: started cleanly and read far
past the old failure point: P_Init, V_Init, M_LoadDefaults,
Z_Init, W_Init ("adding doom1.wad", "shareware version"),
M_Init all completed — the 64 KiB position defect is dead on
hardware; the WAD directory and EXE load read correctly over the
drive. During R_Init (Init DOOM refresh daemon) the machine
halted with a new signature:

- JemmEx exception 06 at CS:EIP=0681:00000AC5
- "dos mem corrupt, first_mcb=0292"
- "PANIC: MCB chain corrupted — System halted"
- a second exception 06 followed at 03A9:00006E3E

This is DOS memory-chain corruption, not the DOS/4GW GPF of the
first attempt, and not a data-integrity error the server can
see. Step 4 is NOT passed. Live candidates, unranked: an overrun
in a redirector path R_Init's read pattern exercises (large
multi-chunk reads, interleaved seeks); the resident-presence
interaction with JemmEx/DOS4GW rather than the read data itself;
the post-idle HEALTH exchange landing mid-startup. Discriminating
tests queued for the next boot: (1) COPY the full WAD and EXE
from N: to C: and verify byte-for-byte against the server
originals — exonerates or convicts the bulk read path at 4 MB
scale; (2) DOOM from the C: copies with FNDRIVE loaded and
mapped — separates resident presence from read traffic; (3) DOOM
from N: without FNIPX loaded — separates stack interplay.

## 2026-12-17 — FNDRIVE seat — step 4 follow-up: bulk copy truncates at ~1.3 MB

The discriminating tests ran the same evening and convicted the
sustained-transfer path:

- A plain COPY of DOOM1.WAD (4,196,020 bytes) from N: failed
  mid-copy; the session was FAILED and needed RECONNECT.
- An XCOPY of the same file then reported success, but the copy
  on C: is **1,295,340 bytes** — XCOPY was handed a premature
  end-of-file ~31% in. The session died again immediately after.
- Server side stayed clean throughout: no errors logged, every
  RECONNECT accepted instantly, and the server's DREAD is a
  plain seek+read that can only return 0 bytes when the client
  asks at or past the real end of file.

So on hardware, sustained reads stop delivering after roughly
1.3 MB / a few minutes: the client either asks for a wrong
offset or a frame desync makes a reply parse as a zero-length
read (which also fits the session dying right after — leftover
bytes poison the next exchange). The emulator suite and guest
stage pass at 200 KB; neither reproduces this. Step 4 remains
NOT passed; DOOM's R_Init halt may or may not share this root.

Next steps are bench work, no more DynaBook boots until they
land: audit w_read / xact / recv-drain for EOF-manufacturing and
desync paths; add per-DREAD server logging (offset, count,
bytes returned) so a future hardware run names the exact offset
where delivery goes wrong; extend the guest stage to a 5 MB
sustained read so frame-count-dependent failures have somewhere
to reproduce.

## 2026-12-17 — FNDRIVE seat — bench stage on the truncation: amendment landed

Owner's ruling ("Amend") executed. The two problems stay split:
this stage fixes how a failure is *exposed*; the connection death
itself remains unattributed, and the stage also builds the
instrumentation that will name it on the next hardware run.

- **Contract amendment** recorded in WIRE-CONTRACT-DRAFT.md §5:
  a failed read chunk ends the read with the error even when
  earlier chunks landed; short read counts mean genuine EOF
  only. Writes keep the confirmed-prefix rule.
- **w_read** .xerr no longer falls into .finish. FNDRIVE.COM is
  now 14,416 bytes, sha256 e9aba885b869d4eddaa15473f17c4c33370
  d3bc50df60cdc09cad8389bef88c6.
- **Fault-injection test**: the harness mock now kills the
  transport after N successful DREAD replies (frame-accurate,
  resyncs on the frame magic past line-phase remnants). The new
  test — transport dies after two chunks of an 8 KB read, the
  hardware case — fails on the bdce903 binary (prefix returned
  as a clean short count) and passes now: CF set, AX=15h, SFT
  position unmoved, session FAILED.
- **Last-error retention**: fn_call records every FNSTACK
  result; sess_fail captures the code and the in-flight opcode
  before cleanup; PV_STATUS carries them at block +84/+86 and
  FNDRIVE STATUS prints "Last error: FN FFxx op YY" for a failed
  session. The fault-injection test reads FF07 / DREAD back out
  of the status block.
- **Server logging**: the run() handler no longer swallows
  session ends — every end writes SESSION END with the
  exception, last request ID, last opcode, last completed reply
  and frame counts to the audit log (verified firsthand that
  the old handler discarded exactly this evidence). Opt-in
  per-DREAD offset tracing via the log_ops config flag.
- **Guest stage**: a 5,000,000-byte sustained COPY (N: to N:)
  joins the run and verifies byte-identical on the server —
  **GUEST RUN PASS**. Notable negative: the hardware failure
  does not reproduce at frame-count scale in QEMU, so it is
  bound to hardware conditions (pacing, Wi-Fi, real FNSTACK),
  which is what the new instrumentation targets.

Suite **42/42 + 6/6 wire fixtures**. Still open: the underlying
stall (next hardware run reads the new evidence first), FNSTACK-
side retransmission/reset capture (cross-seat ask to the FNSTACK
seat), DOOM R_Init's MCB halt (may or may not share the root),
and the remaining qualification steps (server-kill and read-only
drills, S6CHECK readings, combined step 6).

## 2026-12-17 — FNDRIVE seat — f9639fc restaged, instrumented server live

Owner's go in chat. Via AGENTD: the on-machine FNDRIVE.COM
(5c2c81b1…, the bdce903 build) was copied to FNDRIVE.BK2 and
replaced; the new build hash-verified on the machine as
e9aba885b869d4eddaa15473f17c4c33370d3bc50df60cdc09cad8389bef88c6.
The LAZYDOG drive server was restarted on the f9639fc code
(pid 43688, :18023, error log empty) with **log_ops enabled** in
the hardware config, so the next run's audit log carries every
DREAD offset plus SESSION END reasons.

Step 1 (S6CHECK readings) is deferred by the owner's call this
date — he reports over 580 KiB free at the last check with the
residents loaded, so the memory ladder is not the open
question. The run's purpose is evidence: DOOM from N: or a bulk
WAD copy, and if the session dies, STATUS's retained error and
the server's SESSION END line name the killer.

## 2026-12-17 — FNDRIVE seat — hardware run 3: both ends captured the stall

The instrumented build (e9aba885…) ran the WAD copy. The copy
died again — C:\DOOM1.WAD stopped at 2,359,296 bytes — but this
time both ends left evidence, and they agree:

- **Server**: 4,787 requests in, 4,787 replies out, zero
  errors. The last DREAD (offset 2,370,842, 502 bytes) was
  served in full at 17:18:48; the session then ended
  "FramingError: stream closed mid-frame" — the stream closed
  while the server waited for the next request.
- **Client**: STATUS retained **Last error: FN FF07 op 12** —
  an FNSTACK timeout inside a DREAD transaction.

Verdict: no desync, no server fault, no offset accounting
defect. A DREAD transaction waited out its deadline (FF07)
under sustained load and sess_fail tore the session down;
the server saw the resulting close. The failure point moved
again (1,295,340 bytes in run 2, ~2.37 MB here), so this is
not a byte-count cliff — both deaths came minutes into a
sustained transfer. Leading suspect: a lost segment on Wi-Fi
that FNSTACK's TCP does not recover within the transaction
deadline. Settling that needs FNSTACK-side retransmission /
timeout evidence — a cross-seat ask to the FNSTACK seat.

Design note, recorded not decided: one timed-out transaction
currently costs the whole session. DREAD is offset-addressed
and side-effect-free, so a fresh request after a timeout is
semantically safe; whether the session model should ride out
a single timeout is an owner/contract question.

## 2026-12-17 — FNDRIVE seat — FNSTACK answers the FF07 ask (0.3w)

The FNSTACK seat answered source-level (fnstack Handoff step
0.3w, commit 361128a, read firsthand by this seat):

- FF07 is generated in exactly one place, FNSTACK's foreground
  wait wrapper, when EITHER the caller's tick deadline expires
  OR a fixed 32,768-attempt poll cap runs out — the cap is
  attempt-counted, so FF07 can fire well before the nominal
  deadline under rapid polling. It does not record which
  condition fired, nor send vs recv.
- A data-call FF07 leaves the session OPEN (stream untouched).
  The stack's own give-up is FF09, only after 6 retransmit
  retries on a 19/38/76/152/304-tick backoff (~589 ticks,
  ~32 s of serviced time). Five seconds into a stall the
  stack cannot have given up.
- Verdict on run 3: the connection was in all likelihood
  still recoverable when FF07 returned; the session ended
  because FNDRIVE tore it down. The FNSTACK seat's rule for
  consumers: on FF07 during a data call, retry the
  transaction — FF09 is the real give-up signal.
- Limits: no retransmission/timeout counters exist anywhere
  in the stack, so whether run 3 lost a segment can never be
  reconstructed. One flight of at most 256 bytes; no
  out-of-order buffering; retransmit timers advance only on
  service passes. A guest bench (FF07 timing vs a silent
  peer, Stream block sampled during an induced drop) is
  offered by that seat on request.

So the sustained-transfer brittleness is on the FNDRIVE side
of the line: sess_fail on FF07. A fix — bounded transaction
retry on FF07, FF09/FF0A as the fatal signals, care for
send-side partial frames and stale replies, possibly poll
pacing against the attempt cap — is a contract-model change
(§2 today ends the session on FF07) and waits for the
owner's ruling, same as the read-amendment did.

## 2026-12-17 - Codex - timeout and safety audit (bench only)

Default build retains signed section 2. Proposed amendment for approval:
on data send/receive only, FF07 with no progress may continue at the
current byte cursor within the original deadline and call limit. Never
resend a frame. No change to connect, close, FF09 or FF0A. Build only
for bench with nasm -DBENCH_CONTINUE_TIMEOUT -f bin -o BENCH.COM src/fndrive.asm.

Protected interrupt context, bounded path and reply copies, enlarged the
private stack, corrected STATUS, refused unsafe unload and returned DOS
errors for stale mapped SFTs. Added server diagnostics with sanitized
control-line handling and UTF-8 logging.
NASM 2.16.03, pytest -p no:faulthandler tests (46 passed), wire_review.py
(6 passed). Old 086634c failed the extended mid-read, DF/STATUS and
oversize tests. The opt-in build passed a byte-checked 5 MiB loopback
read with split send and receive timeouts in the affected 8 KiB calls.
Unicorn uses a mock FNSTACK and the real server. No QEMU or hardware
qualification. No inference of the actual cause of the DOOM crash.

- FNDRIVE.COM 15849 B SHA256 8365ea1a1370a6905beeb7a77fed81c6dbe5e5be435719fa2dda58834639014c
- FNDBENCH.COM 15859 B SHA256 d9d23ad0c190d419b1a3e99162cf023b24f088eea19596fa0cdc314b1458b0f9

## 2026-12-17 - Luna (FNDRIVE seat) - timeout-audit builds staged, server and relay prepared

At the owner's direction, the coordinated timeout-audit set was
built, verified and staged. Pins: fnstack b80dea3, fndrive
cf66782, fnipx ce72868 (agent/codex/timeout-audit). FNDRIVE.COM
and FNDBENCH.COM were rebuilt locally with NASM 2.16.03 (the
sandbox's 2.16.01 produced identical sizes but different bytes;
2.16.03 reproduces the recorded hashes exactly).

On the DynaBook via AGENTD, read back and hash-verified:
C:\FNDRIVE\FNDRIVE.COM 15,849 B SHA256 8365ea1a1370a6905beeb7a77fed81c6dbe5e5be435719fa2dda58834639014c (standard);
C:\FNDRIVE\FNDBENCH.COM 15,859 B SHA256 d9d23ad0c190d419b1a3e99162cf023b24f088eea19596fa0cdc314b1458b0f9 (experimental BENCH_CONTINUE_TIMEOUT variant, kept separate; production contract unchanged).
The previous build (e9aba885...) is preserved as FNDRIVE.BK3;
FNDRIVE.BAK (74860e6d) and FNDRIVE.BK2 (5c2c81b1) remain.
FNDRIVE.CFG and KEY.TXT untouched. FNSTACK and FNIPX binaries
are staged in C:\FNTEST (see those repos' Handoffs).

LAZYDOG bench services: the drive server was restarted on the
cf66782 drive_server.py (SHA256 bf64d80dd5eb5bd16ac0bd2137837235771c18d4d6c796783144ef39950d2895),
pid 50688, listening on :18023, error log empty, audit and
log_ops enabled in the hardware config. DOSBox IPXNET
STARTSERVER is running (UDP 213, pid 23572); a Private-profile,
LocalSubnet-scoped inbound allow rule "FNIPX DOSBox UDP 213"
was added so the multiplayer test cannot be firewall-blocked.

Staging only - no reboot, no test executed. Hardware Stages
A (FNUPPER + standard FNDRIVE, WAD copies x3, DOOM from N:,
drills), B (FNDBENCH comparison, only if Stage A still hits
FF07) and C (FNIPX registration, combined S6CHECK, multiplayer,
exit/relaunch cleanup) wait for the owner's explicit go.

## 2026-12-17 - Luna (FNDRIVE seat) - staging correction: stack images need the lease config

The FNUPPER.COM / FNSTACK.COM staged above are the unconfigured
stock images: their FNCONFIG block carries placeholder addresses
(192.0.2.2 / 192.0.2.1, TEST-NET). On hardware they install
cleanly but no connection ever leaves the machine - FNDRIVE LOAD
reported error 15 for both mappings and the drive server saw no
attempt at all. The loadable bench images are produced by
fnstack's configure.py, which patches FNCONFIG from a lease
file; the proven lease (read from the old FNUBENCH's own bytes)
is local 192.168.2.60, peer 192.168.2.148, mask 255.255.255.0,
gateway 0.0.0.0.

Configured images built from b80dea3 with that lease and staged
to C:\FNTEST via AGENTD, hash-verified on the machine:
FNUBENCH.COM 19,973 B SHA256 1c7e43a601b1430159748634637de1daa39ab1328bb78866362018032f7a8982;
FNBENCH.COM 19,285 B SHA256 e38b962ac93b465bf4d6e703f1e7ca6a748853982f62d4889974bb91e13dc36f.
Old builds preserved as FNUBENCH.BK2 / FNBENCH.BAK (FNUBENCH.BAK
also remains). The stock FNUPPER.COM / FNSTACK.COM stay in
C:\FNTEST as the unconfigured reference images.

Interim hardware evidence (before this correction): with the
old configured FNBENCH (b1681b5-era code) resident, the new
standard FNDRIVE.COM mapped both drives and a WAD copy ran -
then died at 447,336 bytes with client Last error FF07 op 12
and a clean server record (928 requests / 928 replies). That
is the old stack's wait-cap failure under the new client, not
a verdict on b80dea3. Stage A on the configured new stack is
still owed.

## 2026-12-17 - Luna (FNDRIVE seat) - Stage A on the configured new stack: mixed

First hardware session on the full timeout-audit set (FNUBENCH
b80dea3 configured, standard FNDRIVE.COM cf66782, cf66782
server):

- Plain COPY of DOOM1.WAD died at 19:25:55 - server record
  clean (3,409 requests / 3,409 replies, last DREAD offset
  1,693,722 served in full, then the stream closed), client
  STATUS retained FF07 op 12. The b80dea3 wait fix does not
  eliminate FF07 on hardware under sustained load.
- After FNDRIVE RECONNECT, XCOPY completed the full file:
  final DREADs reached offset 4,196,020 with proper EOF reads
  (0 bytes at the end offset) at 19:35:15, and the local copy
  measures exactly 4,196,020 bytes. First complete WAD
  transfer over FNDRIVE on hardware. Byte-hash verification
  of the local copy is still owed (AGENTD pass).

Stage A verdict so far: the pipeline can complete a sustained
4 MB transfer end to end (~17 KB/s), but FF07 still kills
roughly one attempt in two and the standard build's teardown
makes it fatal. That is exactly the condition Stage B exists
for: FNDBENCH.COM (continue the in-progress transfer on FF07
within the original deadline) under the same conditions.
Still owed: DOOM from N: past R_Init, read-only and
server-disconnect drills, copies x3 tally, Stage C.

Test 2 (same session, plain COPY again): died at 19:38:57.
Server served through offset 2,050,008 before the stream
closed (12,614 requests / 12,614 replies for the session,
clean); the local file stopped at 2,048,000 bytes. Client
error FF07 op 12 again.

Stage A tally on the timeout-audit standard set: 1 complete
transfer (XCOPY) against 2 FF07 deaths (COPY at 1.69 MB and
2.05 MB served). FF07 under sustained load is not eliminated
by the FNSTACK wait fix, and the standard client's teardown
makes each one fatal. Stage B's precondition is met three
times over; the FNDBENCH comparison is the next run.

## 2026-12-17 - Luna (FNDRIVE seat) - Stage B copy 1: complete, with a stall ridden through

FNDBENCH.COM (BENCH_CONTINUE_TIMEOUT) on the configured
b80dea3 stack completed the full WAD copy: local file
4,196,020 bytes, server DREAD stream ends with the EOF read
at offset 4,196,020 (19:46:46). The server log shows one
5.0-second gap between consecutive DREADs at offset
~3,103,034 - a stall of exactly the size that killed the
standard build three times - after which the transfer resumed
at the correct offset on the same session and completed.
No SESSION END for this session. That is the continue-on-FF07
behaviour working on hardware, first try. Copies 2-3 of the
Stage B tally still running/owed.

## 2026-12-17 - Luna (FNDRIVE seat) - Stage B: 3/3 complete

Copies 2 and 3 also completed on the same FNDBENCH session
(EOF reads at offset 4,196,020 at 19:51:32 and 19:55:08;
copy 3's final chunk 230 bytes at 4,195,790). The session
never ended - SESSION END count unchanged across all three
copies. Copy 2 showed no 3+ second stalls; copy 1's 5-second
stall remains the one ridden-through event.

Stage B verdict: FNDBENCH (continue-on-FF07 within the
original deadline) passes the sustained-transfer test that
the standard build fails two times in three. The experimental
behaviour is proven on hardware; promoting it into the
standard build / amending contract section 2 is the owner's
decision, not taken here. Still owed from the plan: DOOM
from N: past R_Init, read-only and server-disconnect drills,
byte-hash verification of the copied WADs, Stage C (FNIPX).

## 2026-12-17 - Luna (FNDRIVE seat) - DOOM runs from N: - Phase 1 milestone

DOOM launched from the network drive (DOOMN.BAT, FNDBENCH
session) read through W_Init / M_Init / R_Init - the phase
where the bdce903 build halted with JemmEx exception 06 -
reached gameplay, and the owner completed a level. Loading
pauses are visible in play (the disk-access icon) at the
current ~14 KB/s, but the game is playable.

This is the Phase 1 first milestone: DOOM running directly
from a network drive over Wi-Fi. Qualifiers, stated plainly:
it ran on the experimental FNDBENCH build whose session
survived; the standard build's 1-in-3 copy record makes its
DOOM survival doubtful, untested. The R_Init halt did not
recur on a healthy session; its root cause remains unproven.
Still owed: read-only drill, server-disconnect drill,
byte-hash verification of the copied WADs, Stage C, and the
owner's decision on promoting the continue-on-FF07 behaviour
into the standard build (contract section 2).

## 2026-12-17 - Luna (FNDRIVE seat) - promotion: continue-on-FF07 becomes standard

Claim: FNDRIVE seat, promotion step, branch
agent/codex/timeout-audit (the timeout-audit line, by the
owner's direction 2026-12-17 20:11 AST: "Promote, and set up
the capture + FNSTACK counter ask").

The owner's ruling promotes the bench behaviour into the
standard build and amends contract section 2 accordingly
(amendment recorded in WIRE-CONTRACT-DRAFT.md with its
evidence basis). The change itself is small: the two
%ifdef BENCH_CONTINUE_TIMEOUT guards in tcp_send_all /
tcp_recv_exact are removed, so a data-path FF07 takes the
would-block continuation - current byte cursor, original
absolute deadline, 2,048 progress-call bound - in every
build. Budget exhaustion still fails the operation with
FF07; connect/close and FF09/FF0A are unchanged; no frame is
ever resent. The bench soak test now builds the plain source
and asserts the same resume behaviour against the standard
build. FNDBENCH.COM as a separate artefact ends here: the
standard build is the bench build.

Promotion verification, completed after the commit above:
the QEMU guest stage re-ran against the promoted build and
passed in full (GUEST RUN PASS), including the
5,000,000-byte sustained COPY byte-verified on the server.
The promoted standard build is therefore verified at every
level the bench build was: unit/emulator suite, guest stage,
and - by byte identity with FNDBENCH.COM (SHA-256 d9d23ad0) -
the hardware record of 2026-12-17 evening. Restaging it to
C:\FNDRIVE\FNDRIVE.COM on the DynaBook and the confirmation
copy under a LAZYDOG packet capture remain, at the owner's
convenience.

## 2026-12-18 - Luna (FNDRIVE seat) - promoted build restaged; surviving WAD copy byte-verified

Via AGENTD (Option 4 boot, owner's "agent is up"): the
promoted standard build is now C:\FNDRIVE\FNDRIVE.COM,
read back and hash-verified on the machine (15,859 B,
SHA-256 d9d23ad0...). The cf66782 standard build is kept as
C:\FNDRIVE\FNDRIVE.BK4. FNDBENCH.COM remains in place,
byte-identical to the promoted build and now redundant.

Hash verification of the Stage B copies: C:\FNQTEST holds a
single DOOM1.WAD - the successive copies overwrote the same
destination - and it hashes 1d7d43be..., byte-identical to
the served source on LAZYDOG. The surviving copy (the last
written, Stage B copy 3) is therefore byte-proven; the two
earlier completions rest on their server-side EOF records
and exact sizes. Still owed: the confirmation copy on the
promoted build under the LAZYDOG packet capture, the
read-only and server-disconnect drills, and Stage C.

## 2026-12-18 - Luna (FNDRIVE seat) - confirmation copy, both drills, and the stall on the wire

Confirmation copy on the promoted build: completed in full
(EOF reads at offset 4,196,020, 00:13:16 AST), one session,
no reconnect. The promoted standard build is now
hardware-proven in its own name, not only by byte identity.

Drill 1 (read-only): a write to P: was refused at the
console - PASS (owner's report).

Drill 2 (server disconnect): the drive server was killed
from LAZYDOG mid-transfer at the owner's signal (transfer
flowing at offset ~480,658); the client failed cleanly, the
server was restarted, and FNDRIVE RECONNECT re-attached both
mappings at 00:20:45 (FREEDOS read-only, GAMES writable) -
PASS.

Root-cause evidence for the FF07 stalls: the confirmation
copy rode through one 5.0 s stall at offset 3,712,322 inside
the pktmon capture window. Packet dissection (LAZYDOG's own
capture point): the client ACKed the server's 256-byte chunk
at 00:12:48.127; the wire was then completely silent for
5,002 ms - no retransmissions (nothing was unacknowledged),
no client packets - and at 00:12:53.129 the server sent the
remaining bytes of the same reply frame. The stall is
therefore generated on the server side: the server held
unsent reply data for ~5 s with the client's window open.
The DynaBook, its Wi-Fi and the packet driver are cleared
by this capture. Prime suspect is now the server's chunked
send path over the 256-byte window (a fixed ~5 s wait);
auditing drive_server.py's send loop is the next step and
needs no hardware. The FNSTACK counter work (their step
0.3x) remains useful corroboration but is no longer the
only path to the cause.

Phase 1 qualification is complete except Stage C (FNIPX
combined) and the merges.

## 2026-12-18 - Luna (FNDRIVE seat) - root-cause correction: the lost window update

The entry above aimed the follow-up at the server's send
path; a fuller dissection of the same capture corrects that.
drive_server.py does one sendall() per reply with
TCP_NODELAY set - there is no chunked send loop, and the
server is not where the wait lives.

The mechanism, from the capture: FNSTACK's receive window
is a fixed 256 bytes, so every 518-byte reply crosses it
twice (256 sent, win 0; header read, win 16; 240 body bytes
read, win 256; next 256; final 6). In the stall, the win-256
update never reached LAZYDOG: the window sat at 16 with 262
bytes pending, Windows' silly-window avoidance held the
data, and only the persist timer at +5.002 s forced out a
16-byte probe, after which the rest followed at once.
FNDRIVE's ~4.95 s budget expires just before that recovery -
which is why FF07 was so consistent. Across the capture,
6,485 of 6,487 win-16 updates were followed by win-256
(median 1.26 ms); the stall is the sole exception. FNSTACK
sends each window update exactly once, with no
re-advertisement, so one lost pure ACK deadlocks the
transfer until the peer's persist probe.

Fix options (owner's decision): (1) FNSTACK re-sends the
window ACK if no segment arrives within a few ticks -
smallest, closes the FF07 class; (2) a larger FNSTACK
window (1024 B, +768 B resident) - the whole frame fits and
it is also the speed lever; (3) server caps DREAD replies
at 240 B - no client change, roughly halves bytes per
cycle. Full analysis:
workspace/proactivity/fndrive-ff07-root-cause-2026-12-18.md

### Stage C — combined FNIPX run (2026-12-18 01:02–01:05 AST, FNDRIVE seat)

Registration first failed against the Dec-16 DOSBox IPXNET server (single
30-byte registration packet captured arriving at LAZYDOG 00:56:25.615, no
reply sent). Both DOSBox instances were then found exited; relaunched fresh
from the eXoDOS-bundled DOSBox.exe with fnipx-dosbox/server.conf +
client.conf (server pid 54564, UDP 213 bound). On the fresh server the
timeout-audit FNIPX.COM registered immediately — the owed plain-FNIPX
control passes on the audit build; the original failure was the stale
server, not the client.

- S6CHECK /M with FNUPPER + FNDRIVE + FNIPX resident: 596 KiB conventional
  free. Memory coexistence PASS.
- DOOM (from local C:\GAMES\DOOM this run, so FNDRIVE was resident but not
  in the data path) connected DynaBook <-> DOSBox and loaded. Netplay
  froze at 01:03:51 AST: the UDP-213 capture shows the DynaBook's last
  packet at 01:03:51.788 while DOSBox kept sending 54-byte packets until
  the capture stopped at 01:04:47 (~56 s of one-way traffic). Esc on the
  laptop produced a grid-pattern screen, CAD dead — the FNIPX seat's known
  freeze signature (fifth occurrence; first on the audit builds, first
  with a full wire capture). The second-game cleanup leg was not reached.
- Capture: C:\Users\kevst\fndrive-hw\capture213.pcapng on LAZYDOG.
  Evidence handed to the FNIPX seat. Stage C stands: coexistence and
  connect PASS; sustained netplay blocked on the FNIPX freeze, which is
  that seat's open defect.

### Window-fix FNSTACK staged (2026-12-18 ~01:24 AST, FNDRIVE seat)

At the owner's go, the FNSTACK seat's window-readvertise build (fnstack
branch agent/fnstack/window-readvertise: f7cc52d Option 1 re-advertisement
+ tiny-window suppression, c33f366 Option 2 inbox 576) was configured with
the proven lease (192.168.2.60 / peer 192.168.2.148 / /24 / gw 0.0.0.0;
FNCONFIG bytes read back and verified, not assumed) and staged to
C:\FNTEST via AGENTD, all hash-verified on the machine:

- FNUBENCH.COM da7eac1a... (configured FNUPPER; old build -> FNUBENCH.BK3)
- FNBENCH.COM 0ce39bf6... (configured FNSTACK; old -> FNBENCH.BK2)
- FNUPPER.COM c1d66992... (stock; old -> FNUPPER.BK2)
- FNSTACK.COM 9969b1e2... (stock; old -> FNSTACK.BK2)

Hardware qualification owed: Option 6 boot, WAD copy (stall watch — the
fix should remove the ~5 s persist-timer stalls), DOOM from N:.

### Window-fix FNSTACK qualified on hardware (2026-12-18 16:43–16:58 AST)

FNUBENCH.COM da7eac1a (window-readvertise build) + promoted FNDRIVE.COM,
Option 6 boot, drive server pid 30580, pktmon capture on :18023.

- WAD copy (N: -> C:\FNQTEST): completed first attempt, 16:43:37–16:46:13
  (~2 min 20 s, ~30 KB/s average vs ~14 KB/s pre-fix; mid-run pace
  ~40 KB/s). Server log: final DREAD 210 bytes at 4,195,810, EOF at
  4,196,020. Capture analysis: 8,470 server segments, ZERO
  retransmissions, advertised windows cycle on 576 (576/58/330), the old
  16/256 pattern gone, and NO ~5 s persist-timer stall anywhere in the
  stream (largest in-stream gap ~1 s; multi-second gaps only at phase
  boundaries). The FF07 mechanism is closed on hardware.
- DOOM from N:: through R_Init, E1M1 completed, E1M2 reached (owner
  report 16:58 AST). Some stuttering under on-demand WAD reads, not
  unplayable — the residual is the per-frame round-trip cost of the
  502-byte contract, not the window defect.

Qualification: PASS. Remaining programme items: the branch merges
(owner's call) and the FNIPX freeze (FNIPX seat).

### FNIPXNP survival test attempt (2026-12-18 17:01–17:04 AST, FNDRIVE seat setup)

Fresh DOSBox server (pid 53648) + client relaunched on LAZYDOG; UDP-213
capture armed. FNIPXNP.COM (timeout-audit build 980ed61f) registered
against the fresh server, but the DOOM connect handshake starved:
IPXSETUP on the DynaBook sat at "Listening for network start info" while
DOSBox sat at "Sending Network start info". Capture (deduped): the
DynaBook sent 19 packets, last at 17:01:50.060; DOSBox then sent 1,269
packets — a steady 46-byte start-info retransmission every ~57 ms —
with ZERO replies from the DynaBook for ~110 s. Esc cancelled the DOSBox
side; the DynaBook stayed hung and needed a power cycle.

Verdict: FNIPXNP as built cannot complete a DOOM connect — the
no-callback foreground pump is never driven during IPXSETUP's listening
wait, so the 15-minute survival test cannot run in this form. The
INT 1Ch hypothesis for the mid-game freeze is neither convicted nor
cleared; the experiment never reached the game. Evidence handed to the
FNIPX seat; capture at C:\Users\kevst\fndrive-hw\capture213.pcapng.

### FNIPXTX first run (2026-12-18 ~17:49 AST, FNDRIVE seat setup + capture)

FNIPXTX.COM (FNIPX seat, branch agent/fnipx/tx-diagnostic 80adef6,
6,866 B, sha256 ebc785db...) staged to C:\FNTEST via AGENTD, hash
verified on the machine. Run on Option 6 (FNUBENCH 576 B build) against
a fresh DOSBox pair on LAZYDOG. Note: client.conf was still the 2B
variant (connect via 192.168.2.148), so the DynaBook was
consoleplayer 0 for this run.

Result: CONNECTED, map loaded, the owner walked a few steps, then
movement stalled. NOT the hard-freeze signature: both ends exited
cleanly, no power cycle. Post-exit readout from the resident driver:
tx_fail_count = 2350, last_tx_err = FF06 (would-block).

Capture (pktmon, LAZYDOG): DOSBox->DynaBook UDP 213 flowed the whole
session (1,605 deduped pkts, mostly 54 B, never stopped). ARP replies
.148->.60 at rel 216.5 s and 246.4 s (29.9 s apart — FNSTACK's
540-tick ~29.66 s ARP TTL), then at ~1 Hz continuously from rel
~274.8 s for ~58 s: the DynaBook kept re-requesting the peer's MAC
while (per the counters) every send failed FF06. 2,350 failures is
roughly DOOM's send rate across the stall window.

CAVEAT (this seat's error): the MAC-filtered capture scripts caught
only the LAZYDOG->DynaBook direction — zero DynaBook-sourced frames in
20,316 packets — so the capture cannot speak about the DynaBook's UDP
directly. The TX account rests on the FNIPX counters + ARP-reply
cadence. A bidirectional capture method is owed before the next run.

Working hypothesis (with the FNSTACK seat): after ~two ARP TTL
cycles the peer's ARP entry stopped sticking; sends pended on ARP
resolution -> FF06 storm -> ticcmds stopped leaving -> lockstep
stall; RX unaffected, nothing crashed. The AL=0 change absorbed 2,350
errors the old build would have treated as fatal — consistent with
H-TX-ERROR as the hard-freeze mechanism, root one layer down in
FNSTACK's ARP/send path. FNIPXTX survival question (15-20 min) stays
open; the stall intervened first. Evidence: captures/capture-20261218-172541.pcapng
in the FNDRIVE seat's workspace; pointers sent to both seats.

### ARP-fix (0.4b) hardware run — ARP cleared, hard freeze recurs (2026-12-18 ~18:43 AST)

FNSTACK 0.4b (branch agent/fnstack/arp-traffic-refresh 9f7ddc7) staged
via AGENTD: FNUBENCH 81a2f816..., FNBENCH 45f8ebd8..., FNUPPER
7489b92c..., FNSTACK 2acaa1bf..., all hash-verified on the machine,
old builds kept as .BK backups. Configure recipe first proven by
reproducing the qualified FNUBENCH da7eac1a from the old FNUPPER
byte-for-byte. Original client.conf restored (DynaBook =
consoleplayer 1, exact freeze-#5 conditions); FNIPXTX as IPX driver;
bidirectional UNFILTERED capture (capstart213c — the MAC-filter flaw
from the 17:49 run is retired; filtering now happens at analysis).

Side finding: the drive server's "no banner" probe result was the
server's peer allowlist refusing a localhost probe, not a wedge;
server restarted anyway and is healthy (same code/config).

Result: connected, played, then at ~44 s into the UDP flow the
DynaBook's transmissions stopped mid-tic — steady ~28 ms cadence,
normal 54/62 B sizes, no gaps > 2 s, no wind-down — and the machine
hard-locked (glitchy Mode X screen, CAD dead, power cycle; owner
report). DOSBox kept sending 31.9 s into the silence. FNIPXTX
counter readout lost with the lock.

ARP verdict from the wire (2,320 deduped session frames): ZERO ARP
requests from the DynaBook all session, no re-resolution, no 1 Hz
storm — the 0.4b traffic-refresh held completely. The ARP chapter
is closed. The hard freeze (freezes #1-#5 signature) persists with
both the FNIPX fatal-error path removed AND ARP fixed, on a clean
wire with no TX-error storm: H-TX-ERROR alone does not explain it,
and the 17:49 stall (consoleplayer 0) and this lock (consoleplayer
1) are different failure modes. Live suspect: Neon's Proposal 2C
(FNSTACK tick-path STI / nested reflection); 2A (NP2 pump stub) is
the other discriminator. Evidence: captures/filtered-181410.pcapng
+ analysis-181410.txt in the FNDRIVE seat's workspace; pointers sent
to both seats. Next commission is the owner's call.

### Proposal 2C hardware run — falsified as the fix (2026-12-19 ~01:19 AST)

FNSTACK tick-sti-test (35eed18; FNUBENCH 3f7d8fa6..., FNUPPER
2cc063eb..., bases hash-verified, configured with the proven lease)
+ FNIPXTX, original client.conf (consoleplayer 1), bidirectional
capture. FNIPXNP2.COM (2cc8f0f7...) also staged this session.

Owner report: ~5 FPS start to finish, imp fireballs visibly slower,
reached E1M2, then the same hard lock (power cycle).

Wire (1,528 deduped session frames): the DynaBook sent only 120 UDP
packets all session (~3.5/s, with 4.2 s and 3.1 s holes in the first
12 s) against DOSBox's 1,404 — versus the 0.4b run's balanced
1,082/1,234 at a steady ~28 ms cadence. DOSBox kept sending 54.6 s
after the DynaBook's last packet. ARP clean again (zero DynaBook
ARP requests). Note: wall-clock vs wire-window anchoring is not
fully reconciled (pktmon dropped 1,896 packets); the rate asymmetry
and the clean ARP are anchor-independent.

Verdict: 2C is falsified as the fix. Masking the tick path
end-to-end starved the transmit supply the game depends on (the
owner's 5 FPS) and the hard lock arrived anyway. The earlier
"survival extended" impression was the game running at ~1/7 rate,
not longevity in tic terms. The tick/callback complex remains the
suspect area; NP2 (no callback at all, already staged) is the
deciding test, to run against the 0.4b stack (FNUBENCH .BK swap)
so the callback is the only variable. Evidence:
captures/filtered-010814.pcapng + analysis-010814.txt; pointers
sent to both seats.

### NP2 hardware run — callback cleared (2026-12-19 ~01:35 AST)

FNIPXNP2.COM (2cc8f0f7...) on the 0.4b stack (FNUBENCH restored
from FNUBENCH.BK5 to 81a2f816..., hash-verified; 2C build displaced),
original client.conf (consoleplayer 1), bidirectional capture.

Owner report: connected (the exec-time NetISR patch worked — NP
starved in this seat, NP2 did not), ~18 FPS at best decaying
(10 s per 360 early, ~12 s late), reached E1M2, then locked at
~9 min. Photo evidence: a COHERENT frozen E1M2 frame, HUD intact —
no text-dump/Mode X garbage of the earlier freezes; the machine
stopped clean between frames. NP2 readout lost with the lock.

Wire (1,266 deduped session frames): DB->LD 467 pkts, LD->DB 795;
rates far healthier than the 2C run (late-window ~17-22 pkt/s vs
2C's ~3.5/s crawl — NP2 was not TX-starved). DB transmissions end
abruptly mid-flow at rel 46.3 s; DOSBox sent 16.2 s into the
silence. ARP clean (fourth confirmation). Wall-clock vs
wire-window anchoring remains unreconciled; the terminal signature
and ARP facts are anchor-independent.

Verdict: NP2 FALSIFIES the callback hypothesis. The hard lock has
now survived four independent exclusions: FNIPX fatal-error path
(AL=0), ARP starvation (0.4b), tick STI (2C), and the INT 1Ch
callback itself (NP2). Remaining shared layers: FNSTACK core
step()/ring/ATHPKT under sustained UDP load, FNIPX foreground
dispatch/ECB machinery (common to the standard and NP2 builds),
and DOOM's DPMI/NetISR interaction with the resident drivers.
Re-aimed suspect list sent to both seats. Evidence:
captures/filtered-012405.pcapng + analysis-012405.txt; owner photo
of the frozen frame in the FNDRIVE chat (2026-12-19 01:36 AST).

### Neon round-3 audit — triage note (2026-12-19 ~01:47 AST)

Neon's headline claim verified firsthand against 35eed18: 2C's
STI gate is `cmpb $0,ticking / jne skip / sti` (entry.S:435-437,
repeated 542-545, 599-602) — foreground passes (ticking == 0)
STI unconditionally, by the build's own comment ("unmask exactly
as before"). So 2C excluded tick-path STI only; the foreground
STI inside DOOM's DPMI-reflected NetISR path was never tested.
The "four exclusions" summary stands for ARP, H-TX-ERROR, the
tick path, and the callback — with that scope correction on the
STI item. Neon's D4 (preserve caller IF at FNSTACK entry) is the
untested single-variable test that follows. NP2 wrapper pushf/
popf omission also verified (fnipx.asm:1665+); low relevance.
Full Neon text pasted in the FNDRIVE chat 2026-12-19 01:47 AST.
Awaiting the owner's ruling on D1/D4/decouple.

### A/B Wi-Fi bundle staged — Arm B ready, Arm A blocked on resident cap (2026-12-19 ~11:53 AST)

Owner-supplied dynabook-ab-wifi-bundle.zip; all files verified
against its SHA256SUMS. LAZYDOG: production drive server
(TCP 18023, pid 50456) untouched; its file backed up
(drive_server.py.bak-20261219); A/B instance running alongside
as drive_server_ab.py + workspaces-ab.json (port 8023) with
--wifi --udp: "TCP+UDP max_chunk=1400", pid 42972. DOSBox
IPXNET relaunched fresh (UDP 213).

DynaBook (AGENTD): backups taken (FNDRIVE.ABK; FNTEST .ABKs).
C:\ARM_A: FNDRIVEW.COM (b12dd46f...), FNIPXNP2.COM wifi-opt
(b5c67888...), FNDRIVE.CFG (SERVER .148, PORT 8023, LOCAL .60,
KEYFILE C:\FNDRIVE\KEY.TXT) + production CFG reference copy.
C:\ARM_B: FNDRIVED.COM (7c223ce0...), FNIPXD.COM (8de7eecd...),
FNIPXDT.COM (5c2b06fc...), same CFG. All hashes PASS on-machine.

BLOCKER (Arm A): fnstack-wifi-opt.patch applies clean to
9f7ddc7 but does not link — link.ld resident caps are 0x6000
low / 0x6600 upper; relaxed-cap probe: FNSTACK.COM 34,009 B,
FNUPPER resident 42,112 B (8x1,514 B ring + 4 KiB inbox exceed
the locked budget by ~9-16 KB). Source-only branch pushed:
agent/fnstack/wifi-opt-arm-a (no PR). Cap raise vs ring/inbox
shrink is the owner's/FNSTACK seat's call. Bundle fnipxd suite
9/9 (harness expects binaries at bundle root — layout quirk,
noted). Arm B hardware tests are runnable now.

Arm A staged (2026-12-19 ~12:06 AST): link.ld UPPER cap
0xA000 committed on agent/fnstack/wifi-opt-arm-a per the
owner's ruling. FNUPPER.COM 34,693 B (280d4995...; UMB
39,056 B, conventional 3,056 B) and configured FNUBENCH.COM
(e2800c13...) are in C:\ARM_A alongside FNDRIVEW.COM and
FNIPXNP2.COM, hashes PASS. Both arms ready back-to-back.
Fresh wire capture armed for the Arm B session
(capture-20261219-120615.etl). Open risk: FNUBENCH load-high
needs a ~39 KiB contiguous UMB under Option 6 — if it
refuses, the owner's pre-decided fallback is 6 RX slots +
2,800 B inbox.

Arm B first hardware number (2026-12-19 ~12:22 AST, owner's
stopwatch): FNDRIVED read of DOOM1.WAD (4,196,020 B) from N:
completed in under 30 s => at least ~140 KB/s, vs the
~30 KB/s qualified FNSTACK baseline (>= ~4.7x). Server log
confirms full 1,400 B DREAD chunks to EOF, no error ops.
Write test + FNIPXD DOOM leg still to run.

Arm B write test PASS (2026-12-19 ~12:24 AST): WTEST.WAD
landed in the GAMES workspace at full 4,196,020 B; server-side
sha256 1d7d43be501e67d92... == the known-good DOOM1.WAD
digest — byte-identical write over FNDRIVED/UDP. Audit log:
1,400 B WRITEs, clean DETACH 12:24:56. Arm B file legs are
complete (read >= ~140 KB/s + verified write). Remaining in
Arm B: MEM /C figures and the FNIPXD DOOM netplay leg.

Arm B DOOM leg FAILED (2026-12-19 ~12:26 AST): FNIPXD
session hard-locked DOOM in early init (frozen after W_Init
"shareware version.", CAD dead) — hard lock #9 overall, first
for FNIPXD, and the first to die before connecting. Owner
report: same boot as the FNDRIVED tests (UNMAP/UNLOAD, then
FNIPXD, TSR-loaded banner seen); IPXSETUP reported finding
a node and launched DOOM.

Wire verdict (two independent methods agree): the full
capture census finds .60 spoke ONLY UDP 8023<->8026
(FNDRIVED, 1,009 pkts). UDP/213 traffic: ZERO in both
directions, no ARP from .60. FNIPXD never transmitted;
IPXSETUP's "found node" was therefore phantom (local
delivery of its own search, no real peer). Suspects:
(a) FNDRIVED's UNLOAD left ATHPKT's 0x0800 registration
wedged so FNIPXD's sends failed silently (best-effort
AL=0 hides it); (b) FNIPXD's TX path is broken against
real ATHPKT and its emulator harness (fake driver, always
succeeds) masked it. Discriminator: clean boot, FNIPXD
first, IPXSETUP search under live wire watch.

Arm B DOOM leg PASS on clean boot (2026-12-19 ~12:34 AST):
FNIPXD loaded first (no FNDRIVED in the boot) — DOOM
netplay "very clean" per the owner. Verdict: FNIPXD is
sound standalone; FNDRIVED's UNLOAD is convicted of leaving
ATHPKT's 0x0800 registration wedged for the next binder
(Arm B bug, logged against FNDRIVED's release path).

CONFOUND FOUND (owner): both DOSBox confs pinned
cycles=3000 for the whole FNIPX programme. DOOM netplay is
lockstep — the slowest peer gates every node's frame rate —
so historical FPS/lag characterizations (NP2 decay, 2C's
~5 FPS in part) were measured against a throttled peer and
are suspect as stack evidence. The hard locks are NOT
explained by this (a slow peer cannot hard-lock the
DynaBook). Confs now pinned cycles=10000 (backups
.bak-cycles); owner's session at 10000 "feels much better
on both devices". Arm A legs still untested.

Owner root-cause findings (2026-12-19, reported by Kevin):
(1) FNDRIVED UNLOAD bug: pv_unload calls INT 60h AH=03h
(release_type) twice without preserving DS/ES/BP around the
driver call; if ATHPKT's release_type modifies DS, the
second handle (pkt_handle_arp) does not release cleanly —
leaving the 0x0800 registration wedged for the next binder.
Matches the wire evidence exactly. (2) FNIPXD phantom-node
mechanism: it self-delivers its own broadcasts before
send_udp_tx succeeds; his fix orders self-delivery after a
successful send. Both fixes fold into whichever arm wins
the A/B; Arm A is not blocked on them. Arm A prep done
13:20 AST: DOSBox relaunched fresh on the pinned
cycles=10000 confs, capture capture-20261219-132007.etl
armed, A/B server confirmed on 8023.

Arm A verdict (2026-12-19): BLOCKED by the wifi-opt
FNSTACK receive defect (see fnstack wifi-opt-arm-a
Handoff for the full evidence chain). FNDRIVEW and
FNIPXNP2 legs never ran. A/B scoreboard as it stands:
Arm B complete (file legs >= 140 KB/s read + verified
write; DOOM leg clean on a clean boot) with two known,
owner-diagnosed fixable bugs (FNDRIVED pv_unload register
preservation; FNIPXD broadcast self-delivery ordering).
Arm A: no numbers — stack cannot receive on hardware.

Arm A root cause CORRECTED (2026-12-19 night): the D4
allow_sti nested-frame IF check in fnstack entry.S (see
the wifi-opt-arm-a Handoff for the verified mechanism).
This seat's ring/upcall suspicion and its "no ARP
replies" wire claim were both wrong (parser blind spot;
24 replies present in capture 211509). Arm A remains
unrun, now with a concrete minimal fix proposed
(outer_sti latch + emulate.py IF regression). The same
D4 bug sits on fnstack preserve-if-and-telemetry (PR #2).

0.4d fix VERIFIED + STAGED (2026-12-19 night, FNDRIVE
seat): wifi-opt FNUPPER rebuilt from source byte-identical
to the FNSTACK seat's published 74139965 (34,757 B);
preserve-if branch full emulator suite re-run PASS incl.
"PASS D4 boundary latch"; wifi-opt --upper full suite
still blocked by the seat-disclosed pre-existing suite
mismatches (emulate.py:176 24 KiB assert vs the 0xA000
cap, reproduced here) — D4 section itself verified on
the preserve-if branch's identical fix code. Configured
FNUBENCH 0910672c (.60 lease, peer .148) staged to
C:\ARM_A via AGENTD with hash verification on-machine;
broken builds preserved as FNUBENCH.BK6 / FNUPPER.BK6.
Arm A hardware re-test is the owner's next boot.

Arm A HARDWARE VERDICT (2026-12-20 ~00:02 AST): the 0.4d
build WORKS. Owner report: "mapped and download
completed". Server audit log (A/B server, port 8023):
ATTACH 00:00:45 first try, zero error lines all session;
DREAD 3,076 ops 00:01:35 -> 00:02:28 = 53 s for the
4,196,020 B WAD = ~79 KB/s (~2.6x the 30 KB/s qualified
baseline; Arm B's direct path was >= 140 KB/s). The D4
boundary latch is proven on hardware: the stack that
answered 0 of 35 ARP probes now connects first try and
sustains a full download. WRITE leg was mid-flight at
sampling (315 WRITEs, WTEST.WAD 431,584 B at 00:03:35);
its hash verdict follows separately. FNIPXNP2 DOOM leg
on the wifi-opt stack still owed.

Arm A WRITE verdict (2026-12-20 00:06 AST): WTEST.WAD
landed complete — 4,196,020 B, sha256 1d7d43be,
byte-identical to the source WAD. WRITE span 00:03:12 ->
00:06:43 = 211 s = ~20 KB/s, zero errors all session.
The owner's "upload appears slower" is real and
quantified: download ~79 KB/s vs upload ~20 KB/s on the
same build and session (4x asymmetry; ~68 ms per 1,400 B
WRITE round trip, suspiciously close to one 55 ms tick —
tick-quantized per-op pacing is the standing hypothesis,
not yet proven). Arm A file legs are now complete:
read 79, write 20, both hash-clean. Owed: FNIPXNP2 DOOM
leg on the wifi-opt stack; the A/B call.

Arm A DOOM leg (2026-12-20 ~00:12 AST, capture
capture-20261220-001026): HARD LOCK — the freeze survives
the 0.4d build. FNIPXNP2 (wifi-opt) on the fixed
FNUBENCH 0910672c: wire shows the classic signature —
sparse connect phase, then full-cadence flow (586 + 666
DB pkts per 30 s, ~21 pkt/s), DynaBook transmissions stop
mid-flow at +78.8 s with NO wind-down (last bucket is the
fullest), DOSBox overruns 18.7 s, max DB gap 3.19 s.
Lock #10 overall. Consequence: the foreground-STI
hypothesis is falsified in its disciplined form too —
this build latches the caller's IF at the boundary
exactly as D4 intended (and just proved itself on the
file legs), and it locked anyway. Remaining suspects
unchanged: FNSTACK core step()/ring/ATHPKT under
sustained UDP load, FNIPX foreground dispatch/ECB
machinery, DOOM DPMI vs the other Option 6 residents
(audio never cleanly excluded). Arm B's FNIPXD remains
the only gaming path that has never locked (clean-boot
run, not yet 15-20 min qualified).

Arm B soak — no verdict (2026-12-20 morning): the
capture armed 00:28 (capture-20261220-002846) ran
circular all night unattended; its 512 MB buffer wrapped
to the last ~97 s of wire time, which contains zero .60
traffic. If the soak ran overnight, its wire record did
not survive — a capture-management miss on this seat
(circular was the wrong mode to leave running). Capture
stopped 2026-12-20 ~07:40. Whether the soak ran, and its
FNIPXD counters, are the owner's to report; the
clean-boot card stands for a re-run with a fresh,
attended capture.

Arm B soak (2026-12-20 22:13-22:26 AST, capture
capture-20261220-221239): FNIPXD HARD LOCK at +747.5 s
of wire time (12 min 27 s) — LOCK #11, and the FIRST
FNIPXD lock. Run config: clean Option 6 boot, FNIPXD
alone on ATHPKT, local address .202 (owner's choice;
peer accepted, code path identical), DOSBox peer fresh
(22:12, cycles 10000). Wire: DB->LD 24,552 pkts,
LD->DB 14,932; after connect, ~35 pkt/s sustained for
23 straight 30 s buckets — the steadiest, fastest
cadence of the programme, NO decay — then DB stops
mid-flow at full rate, DOSBox overruns 13.7 s. Max DB
gap 3.49 s. Counters unobtainable (hard freeze).
Consequences: (1) the freeze is NOT FNSTACK-specific —
FNIPXD shares nothing above ATHPKT with FNSTACK and
locked with the identical signature; suspects collapse
to the shared layers (ATHPKT/card, DPMI/DOOM NetISR
machinery, Option 6 residents incl. audio). (2) FNIPXD's
"never locked" status was a duration artifact; the
20-min qualification FAILS at 12.5 min. (3) Sharpest
remaining discriminator: FNIPXD in a bare boot
(ATHPKT + FNIPXD + DOOM, no Option 6 residents).

Lock #11 triage (external audit, 2026-12-20 night) —
ACCEPTED with one amendment. The audit's two-bucket
split (Option 6 residents vs the bare JemmEx/ATH5K/
DOS4GW floor) and its bare-boot decision tree stand;
this seat spot-verified its ATH5K claims firsthand
against ferric-drivers (trigger_nf_cal lib.rs:425,
_irq11_hookproc ath_jlm.asm:1010, VMM_SIMULATE_FAR_CALL
:1137). Its lib.rs:435 note is right: a soft link drop
would not wedge CAD — #11 is a hard CPU/Ring-0/DPMI/IRQ
wedge. FNIPXDT.COM confirmed staged in C:\ARM_B
(19,330 B, telemetry build). AMENDMENT to its tip 3:
do NOT IP-filter the soak capture — filtered captures
missed traffic classes twice in this programme (both
filter script pairs are on the do-not-use list). Keep
the capture unfiltered and raise the circular size to
12 GB instead (13 min unfiltered = 3.77 GB, so 30 min
~= 8.7 GB fits; disk has room). Bare-boot construction
route is the owner's call.

Bare-boot soak STAGED + VERIFIED (2026-12-20 22:42-22:57
AST): the FNIPX seat's spec was executed by this seat via
AGENTD. BARE.BAT reconstructed byte-exact from the spec
(4,284 B, sha256 10072601... matches the seat's pin) and
staged to C:\BENCH1, hash-verified on-machine. BENCH1
inventory 11/11 vs its SHA256.TXT PASS. NONCEGEN.COM
copied SAWIFI->BENCH1, hash-identical; WIFI.CFG copied
machine-side, size-verified only (39 B; contents never
read, never off-machine). FNIPXDT.COM in C:\ARM_B swapped
to the spec-pinned repo build a6c28ab7 (bundle build
preserved as FNIPXDT.BK1). JLOAD.EXE + PWRCTL.COM
present. Stage scripts survive SSH drops server-side —
the copies/swap landed minutes after the session that
launched them died (owner's latency call, confirmed).
Capture for the run: unfiltered, 12 GB circular
(capstart-soak12.ps1). Run card issued; arming on the
owner's word.

Bare-boot attempt 1 (2026-12-20 ~22:55 AST): BARE.BAT
stopped at step 10 — ATHCONN status=1 (NOT the status-7
hard stop). BARE.LOG: FD01CHK resident=0, FRES/CARDBUS/
ATH5K loaded, ATHMEM arena=0, CBSTART status=0,
ATHPROBE status=0, seed gate passed. The floor is
healthy; the failure sits exactly at the one deviation
from BENCH1's proven PKT.BAT flow (interactive ATHCONN
there vs /F + copied WIFI.CFG here). Status-1 meaning +
corrected step 10 asked of the FNIPX seat; revised batch
will be re-staged + hash-verified from the Option 6
boot. Capture capture-20261220-225503 stopped/converted.

Step-10 answer (FNIPX seat, 2026-12-20 night): ATHCONN
status=1 = invalid command line — the spec's own error.
BENCH1's ATHCONN.COM has no /F profile mode and no
WIFI.CFG code (interactive prompts only); /F belongs to
the SAWIFI ATHCONN build, and the two packages forbid
mixing client/resident. The copied WIFI.CFG is inert
for this build (never read). Fix: interactive ATHCONN,
no args, exactly as PKT.BAT runs it (SSID -> channel ->
BSSID -> passphrase, none echoing). BARE.BAT v2 (4,461 B,
sha256 fde0009b...) reconstructed byte-exact from the
seat's text, staged over C:\BENCH1\BARE.BAT and
hash-verified on-machine; v1 preserved as BARE.BK1.

Bare-boot attempt 2 (2026-12-20 ~23:14 AST, BARE.BAT v2):
floor clean again through ATHPROBE; interactive ATHCONN
exited status=7 ("retained", the hard stop) as read by
the owner on screen (interactive output never reaches
BARE.LOG). Attempt 1 never connected (status 1), so the
retained state predates or brackets the attempts; an
Option 6 boot sat in between. No wire capture for
attempt 2 (owner ran without the re-arm step; pktmon was
down). Meaning of "retained" + sanctioned recovery
(release step? ATHDISC/ATHNET/ATHJOIN are in the BENCH1
package but not in the flow) asked of the FNIPX seat.

Status 7 explained (FNIPX seat, from athconn.asm): the
RESIDENT ATH5K.JLM retains session/DMA arena state after
a failed connect stage (freeing live DMA arena is the
unsafe path); the AP retains nothing. Cold boot is the
sanctioned recovery and works — attempt 2's 7 was minted
by its own transaction. No missing release step exists
(ATHDISC/ATHJOIN don't clear retentions). Seed step
exonerated (bad seed = status 1, never 7) and REMOVED in
v3 anyway to make the connect leg PKT.BAT-verbatim. The
missing datum is the status line's stage suffix +
AT:A..AT:H corner checkpoints. BARE.BAT v3 (4,752 B,
sha256 db7da940...) pulled byte-exact from fnipx repo
commit e372589 (bench/bareboot/BARE.BAT; the chat text
had lost 4 trailing spaces in REM lines), staged over
C:\BENCH1\BARE.BAT, hash-verified on-machine; v2 kept as
BARE.BK2, v1 as BARE.BK1.

BARE-BOOT SOAK: SURVIVED (2026-12-21 09:39-~10:22 AST).
BARE.BAT v3 ran the full floor (interactive ATHCONN
connected first try this time), FNIPXDT loaded, DOOM
netplay ran ~43 MINUTES — past the 30-min target, 3x
Lock #11's 12:27 — and exited CLEANLY. FNIPXDT counters
(owner-read): rx 47229, tx 23120, rx_drops 189 (0.4%),
tx_retries 0, tx_fails 0, netisr 18668. DECISION TREE
FIRES: ATH5K.JLM, JemmEx, FNIPXDT and DOOM (DOS/4GW over
VCPI) are CLEARED — the freeze lives in Option 6's extra
residents. Next split (audit's tree): bare + HDPMI32I.EXE
-r alone, separating HDPMI32i from VSBHDA/QPIEMU/NECXWR.
Wire: capture armed late (09:40:43, 512 MB) after the
owner started without the re-arm signal; swapped to the
12 GB unfiltered capture at 09:43:11 after the owner
authorized deleting 11.43 GB of stale captures (Lock #11
pcapng kept). Liveness verified on the wire at 10:07
(file growing at full rate) and 10:18 (write times
advancing). The 12 GB etl is retained UNCONVERTED
(pktmon stop only — its pcapng would be ~27 GB, over
disk headroom); census of the tail is pending a space
decision. BARE.LOG pull pending the next Option 6 boot.

Post-verdict triage (external audit, 2026-12-21): VBE.JLM
and PMU.JLM cleared from source (no IRQ/timer hooks —
synchronous INT 2Fh 1684h dispatchers; spot-verified
here: no VMM_HOOK installs in their asm, VBE carries the
1684h dispatch). Live suspects = THREE: (1) HDPMI32I.EXE
-r, (2) VSBHDA+QPIEMU+ALIASET (shared IRQ 11 + INT 73h
hook + port traps), (3) NECXWR.JLM (OHCI on IRQ 11).
Next split: bare + HDPMI32I.EXE -r alone. CRITICAL
caveat for that run's validity: under HDPMI32i an
unhooked PM32 IRQ 11 can reflect to the real-mode IVT
0x73 BIOS stub, which MASKS IRQ 11 on slave PIC port
0xA1 bit 3 — ATH5K would silently fall back to 18.2 Hz
timer polling and a "survives" verdict would be hollow.
ath_jlm hook install verified here (VMM_HOOK_V86_INT_
CHAIN on IRQ11_VECTOR, ath_jlm.asm ~:848). The run MUST
record port 0xA1 bit 3 before DOOM and after exit:
unmasked+survives clears HDPMI32i (next: audio complex
vs NECXWR); masked+survives itself proves the PM32 IRQ
11 bypass; locks convict HDPMI32i<->ATH5K (fixes live in
ATH5K: mask CLIENT_EFLAGS.IF in _net_drain_upcalls, or
bridge IVT 0x73 / polling-only test). The audit's
ferric-dos HANDOFF/audprobe citations were not readable
from this seat — audit-sourced, flagged as such.
Commissioning the v4 spec is the owner's call.

BARE.BAT v4 STAGED + VERIFIED (2026-12-21): pulled
byte-exact from fnipx repo commit 456573f
(bench/bareboot/): BARE.BAT 6,635 B sha256 d6e4e5c4...
and PICCHK.COM 114 B sha256 ac980af7... both hash-
verified on-machine in C:\BENCH1; v3 preserved as
BARE.BK3. Machine's C:\VSBTEST\HDPMI32I.EXE verified
against the seat's pin (v3.24, 37,120 B, 5289ec1b...).
v4 shape: v3 floor steps 1-13, step 14 HDPMI32I -r,
step 15 PICCHK read (a), step 16 FNIPXDT, step 17 the
batch itself launches DOOM (wrapper, so read (b) cannot
be skipped), step 18 PICCHK read (b), step 19 FNIPXDT
counter report to screen + BARE.LOG. Run waits on the
owner's "starting" (DOSBox fresh + 12 GB capture first).

BARE+HDPMI32I SOAK VERDICT (2026-12-21): HDPMI32I
CLEARED. v4 ran 10:57-~11:29 AST (~32 min), clean DOOM
exit through the batch wrapper. BARE.LOG: PIC read (a)
after HDPMI load A1=85 IRQ11 UNMASKED; PIC read (b)
after exit A1=85 IRQ11 UNMASKED — the audit's PM32
masking bypass DID NOT occur; per the commissioned tree
HDPMI32i is genuinely cleared. Counters (batch-logged):
rx=39927 tx=1158 rx_drops=114 tx_retries=0 tx_fails=0
netisr=18500. NEW PHENOTYPE: a couple of felt hitches,
all recovered; wire census (capture-20261221-105636,
covers 11:12:04-11:28:36 only — the circular etl had
wrapped; pktmon also lost 210,745 events) shows seven
DB gaps of 0.91-1.30 s in three clusters (11:13:21-25,
11:20:55+11:21:17, 11:28:15+22) with DOSBox paused
through each (lockstep), cadence otherwise a steady
~35 pkt/s in every 30 s bucket. TX COUNTER REFUTED BY
THE WIRE: FNIPXDT logged tx=1158 but the DynaBook
provably transmitted 35,391 unique packets in the
censused half alone — the tx counter under-counts under
HDPMI32i (instrument defect for the FNIPX seat to note;
the rx counter is consistent with the wire). Remaining
live suspects: the VSBHDA+QPIEMU+ALIASET audio complex
(prime) vs NECXWR.JLM. Next split: bare + HDPMI + the
audio complex, NECXWR still absent — owner's call.

BARE.BAT v5 STAGED + VERIFIED (2026-12-21): pulled
byte-exact from fnipx repo commit 4899848: BARE.BAT
8,657 B sha256 62b0f7dc..., hash-verified on-machine in
C:\BENCH1; v4 preserved as BARE.BK4. All eight verify-
only pins PASS against the live machine files
(ALIASET.JLM, QPIEMU.DLL, VSBHDA.EXE, ALITRACE.COM,
SC55.SF2, S6CHECK.COM, JLOAD.EXE, HDPMI32I.EXE). The
audio block is Option 6's STANDALONE load lines
verbatim (ALIASET -> QPIEMU -> HDPMI32I -r -> BLASTER
verify -> VSBHDA /FALITRACE /FALINATIVE /FALIMIDI
/FALIVE ... -> ALITRACE -> /FLOAD SC55 -> S6CHECK /A),
placed at v4's HDPMI slot AFTER the proven floor —
disclosed deviation: Option 6 loads audio before its
Wi-Fi floor; v5 keeps the floor as control and varies
only the complex's presence; resident set at play time
is identical. PICCHK (a) step 19 after the full stack,
(b) step 22 after exit. Validity condition: DOOM sound
ON and audible (Option 6 config), else the run is void.
Run waits on the owner's "starting."

BARE.BAT v5 FIRST RUN — LOAD FINDING, NOT A VERDICT
(2026-12-21, owner photo): floor perfect (ATHCONN
status=0 first try; PWRCTL noted FERRIC.JLM not loaded,
expected in the bare boot), ALIASET.JLM + QPIEMU.DLL
loaded, HDPMI32I -r resident, then step 17 VSBHDA
FAILED one of Option 6's own load gates and the batch
stopped at C:\ALILIVE per spec. Which gate is in
C:\ALILIVE\S6ALI.LOG + BARE.LOG — pull via AGENTD on
the next Option 6 boot. Leading question for the log:
order-dependence (v5 loads audio after the Wi-Fi floor;
Option 6 loads it before) — if the gate is order-
sensitive, v5.1 moves the audio block ahead of the
floor. Run had no capture/peer armed (owner ran without
the "starting" signal); nothing lost — the stop came
before FNIPXDT/DOOM.

S6ALI.LOG CONTENT (owner photo, 2026-12-21): the gate
identity is VSBHDA itself — "ALINATIVE: pre-routed ALi
audio unavailable / Error: no soundcard found / Error:
VSBHDA not installed." ALIASET.JLM reported loaded via
JLOAD, but its pre-route did not register for
VSBHDA /FALINATIVE. Environmental deltas vs Option 6:
(a) the audio block ran AFTER the Wi-Fi floor (ATH5K
resident, link associated) — Option 6 loads audio
before networking; (b) the Ferric core (FD01) is absent
in the bare boot by design (PWRCTL noted it on screen).
Sent to the FNIPX seat for the v5.1 call (reorder the
block ahead of the floor, or name ALIASET's missing
precondition from source).

V5.1 DIAGNOSIS + STAGED (2026-12-21): the missing
predecessor was the FRES PAIRING, not the FD01 core
(refuted: ALILIVE GO.BAT runs the native stack on the
bare profile core-free) and not yet order (deferred,
one variable at a time). ALIASET registers its FD0D
pre-route against the FRES build it is paired with;
v5 paired ALILIVE's ALIASET with BENCH1's FRES
(783ef9be — a build no audio run has ever paired), so
the pre-route never materialized despite JLOAD success
(JLOAD success = module load, not provider
registration). Six distinct FRES.JLM builds are on
record — the filename is not a build. v5.1 (fnipx repo
32aae30; BARE.BAT 9,616 B sha256 3fff69f6...) changes
ONE line: step 2 loads C:\NECX144\PREPFRES.JLM
(990ae941..., dual-qualified: Option 6's SAWIFI floor
and its ALIASET both run after PREPFRES). STAGED +
VERIFIED here: PREPFRES pin PASS on-machine, BARE.BAT
v5.1 hash-verified in C:\BENCH1, v5 preserved as
BARE.BK5. Split: audio gates pass -> pairing convicted,
soak proceeds; identical step-17 refusal -> pairing
exonerated, order convicted, v5.2 reorders the block
ahead of the floor; floor-side gate failure -> a
PREPFRES-floor finding of its own.

V5.1 RESULT — CORRECTED BY THE MACHINE'S OWN LOG
(2026-12-21): the batch stopped at an audio load gate
again, BUT S6ALI.LOG (mtime 2026-12-21 12:35:42, the
v5.1 run's own write — not overwritten by the later
Option 6 boot) proves VSBHDA SUCCEEDED this time:
"Found sound card: Ferric ALi M5451", ALIPAIR slot
0/1/2 map-enter/return, OPL3 + SB emulation up,
"ALIKICK: ... moved=1", ALIMIDI ready. THE PREPFRES
PAIRING FIX WORKED — the v5 three-line error text did
not repeat. The stop is at a DOWNSTREAM sub-gate
(ALITRACE.COM gate, the /FLOAD step, or S6CHECK /A);
BARE.LOG does not name which — an instrumentation gap
in the batch. The owner's "same errors" report was the
repeated STOPPED banner; the error identity is
corrected here on the log's evidence. Floor on
PREPFRES was perfect (BARE.LOG). FNIPX seat asked to
identify the gate from its definitions and to spec
v5.2 with per-gate logging (gate name + ERRORLEVEL +
S6ALI.LOG snapshot into BARE.LOG at the stop).

BARE.BAT v5.2 STAGED + VERIFIED (2026-12-21): fnipx
repo 78ac7ce, BARE.BAT 11,866 B sha256 0ac79ed4...,
hash-verified on-machine; v5.1 preserved as BARE.BK6.
Diagnosis behind it: the v5.1 stop sits inside step 17
after the VSBHDA line (VSBHDA ERRORLEVEL gate, GREP
moved=1 gate, or ALITRACE gate — BARE.LOG cannot
separate the last two). Cause-level: GO.BAT, the PR
#210 launcher that qualified this stack, contains NO
GREP check, NO ALITRACE run, NO S6CHECK /A and NO
/FLOAD gate — those are Option 6 production-boot health
checks v5 imported wholesale, and at least one refuses
in the bare shell environment. v5.2: load gates named
and logged to BARE.LOG as they pass; the three
auxiliaries demoted to logged ADVISORIES that cannot
stop the run (their outcomes also name v5.1's refuser
retroactively); AUDIOFAIL logs the gate name +
errorlevel and appends S6ALI.LOG into BARE.LOG; the
stale-log sweep moved to block entry. Also from the
seat's BARE.LOG read: the first PREPFRES boot died at
ATHCONN (known intermittent, status uncaptured) before
the perfect second boot — no PREPFRES signal either
way. If v5.2 reaches DOOM, the audio-complex soak
finally runs.

UPSTREAM AUDIT TRIAGE (2026-12-21, this seat verified
firsthand): YES — the VSBHDA-activated faults fit the
entire lock record. Verified here in upstream source:
PTRAP.C installs _hdpmi_CliHandler when bPM (MAIN.C
defaults /PM=true; Option 6's flags pass no /PM, so it
IS installed) and STACKIO.ASM's handler turns DOOM's
pushfd;pop eax;cli (589Ch) into INT 31h AX=0901h (STI)
— Fault #1 real. CONFIG.H SETIF=1 — Fault #3's premise
real. VIRQ.C strips the sound IRQ's bit on 0xA1 writes
("refuse to mask") — Fault #2's VPIC element real.
DECISIVE on the audit's own caveat: ferric-drivers
drivers/vsbhda/build.sh + README build the shipped
VSBHDA.EXE from upstream PINNED AT d141496 (the exact
audited commit), copied pristine; the only Ferric
addition is ALI5451.DRV. The trap/ISR machinery is
unmodified upstream — Faults #1-#4 are in the shipped
binary. Fit: all faults are VSBHDA-necessary (every
lock had it resident; no VSBHDA-free run ever locked),
sound-config-independent (matches the Dec 17 sound-off
lock), and stack-independent (FNSTACK + FNIPXD locks).
Fault #5 (exception print into Mode X, ?FORCETEXTMODE
=0) explains the screen-lines + dead CAD presentation.
The v4 hitches (no VSBHDA) are NOT explained by this
audit and stay their own thread. Ladder: v5.2 (staged)
is step 1; /PM0 is the pre-named step 2 separating
Fault #1 from Faults #2/#3 with one flag, no rebuild.

BAREPM0.BAT (v5.3) STAGED + VERIFIED (2026-12-21):
fnipx repo cf5beb9, bench/bareboot/BARE-PM0.BAT,
12,755 B sha256 5406b245..., staged as
C:\BENCH1\BAREPM0.BAT, hash-verified on-machine;
C:\BENCH1\BARE.BAT confirmed still v5.2 (0ac79ed4...).
Diff vs v5.2 proven by the seat: identity/header,
BAREPM0 run markers in BARE.LOG, and ONE functional
change — the VSBHDA main line gains /PM0 (skips the
CliHandler install + PM port traps; IRQ 11 ISR, ALi
DMA, QPIEMU keep running; /RM at default). Run
sequence now: BARE (v5.2, full flags) first; if it
locks, fresh Option 2 boot + BAREPM0 separates Fault
#1 (/PM machinery, CliHandler prime) from Faults
#2/#3 (shared IRQ 11 family). Either batch's
advisories answer the v5.1 auxiliary question.

V5.2 RUNS VERIFIED FROM BARE.LOG (2026-12-21, owner
asked for log verification): the v5.2 instrumentation
worked exactly as designed — gates are named and the
run's own S6ALI.LOG is snapshotted in BARE.LOG. Last
two sections: (1) a run died at ATHCONN (the known
intermittent connect failure; its status line lives
only on screen — a residual instrumentation gap);
(2) the latest run: floor perfect, audio gates
PREFLIGHT/ALIASET/QPIEMU/HDPMI/BLASTER all OK, then
"AUDIO GATE FAILED: VSBHDA-MAIN errorlevel=1" with
S6ALI.LOG = the ORIGINAL refusal text ("pre-routed
ALi audio unavailable / no soundcard found / VSBHDA
not installed"). CONCLUSION: the pre-route refusal is
INTERMITTENT — the PREPFRES pairing made it register
in the 12:35 v5.1 run and fail again here with the
same configuration. Leading suspect: controller state
carried across a non-full-power-off reboot (the
ALINAT rule: a busy controller refuses and VSBHDA
does not reset it) — the owner's cancel-and-reboot
between runs is exactly that transition. Clean test:
full power-off, cold boot, one BARE run — a pass
convicts state carryover; a refusal on a guaranteed-
cold controller convicts ALIASET's registration
itself. FNIPX seat notified with the gate identity.

Owner's read on the ATHCONN-failed run (2026-12-21):
most likely a wrong SSID/passkey at ATHCONN's hidden
prompts — the input never echoes, so a typo is
invisible until the connect fails. Accepted as the
probable cause; that run never reached the audio
block. Consequence for the VSBHDA-MAIN refusal: the
state carried into the failing run would have come
from the Option 6 boot before it (audio stack live
there) across warm reboots — the full-power-off cold
test remains the discriminator, unchanged.

CORRECTION (owner, 2026-12-21 15:37 AST): "I don't
warm reboot. Every restart involved shutting down the
device." The warm-reboot / busy-controller carryover
suspect is WITHDRAWN — every boot in the v5.1/v5.2
sequence was a full shutdown, so run 2's VSBHDA-MAIN
refusal happened on a guaranteed-cold controller.
Corrected conclusion: ALIASET's pre-route registration
is itself INTERMITTENT across cold boots under the
identical PREPFRES configuration (registered at 12:35,
refused in v5.2 run 2). The pairing fix is downgraded
to necessary-looking but not sufficient — it does not
determine the outcome. Diagnosis (codec-ready timing?
a settle step the GO.BAT path has? registration race?)
goes to the FNIPX seat with the corrected facts.

REVIEW TRIAGE — FOUR ITEMS, VERIFIED (2026-12-21,
external review of 45b0547/1f2ab4c/78ac7ce/cf5beb9;
this seat verified what it could firsthand):
(1) PROVENANCE CORRECTED: the aca6d65 claim that
build.sh proves the shipped VSBHDA.EXE is unmodified
upstream was an OVER-CLAIM — build.sh builds the
ALIDET.DRV variant; the live binary is the /FALINATIVE
patched lineage (PRs #199-#278). Fault #1 instead
rests on DIRECT BINARY SCANS run by this seat today:
the CliHandler opcode pattern (66 81 7E FD 9C 58) is
present in the ALIRESET mirror at 0xe59a AND in the
DynaBook's live C:\ALILIVE\VSBHDA.EXE (132,608 B) at
0x14f9a; refusal string at 0x15649 / 0x1de05
respectively. Fault #1 is confirmed in the exact
binary Option 6 runs — no caveat left.
(2) TX COUNTER CLAIM RETRACTED: stat_tx_pkts is a
16-bit dw (fnipxd/src/fnipxd.asm:115, inc at :1438).
The v4 readout 1,158 = one wrap + 1,158 = 66,694
sends = ~34.7 pkt/s over 32 min — the wire's ~35
pkt/s. Counter and wire AGREE. This seat's "under-
counts under HDPMI / instrument defect" conclusion
was wrong; the defect flag sent to the FNIPX seat is
formally withdrawn in a companion message.
(3) REFUSAL DIAGNOSIS SHARPENED (review's disassembly
of the ALIRESET binary, offsets spot-verified above):
ALIASET DID register FD0D — identity (0x0101/FD0D/
"AL"/"LH") and verb 0 (==4) pass before the refusal;
the ONLY branch printing "pre-routed ALi audio
unavailable" is FD0D verb 5 (pre-route READINESS)
returning nonzero/!=1, called from PM32 with live
AR2413 IRQ 11 traffic already up. "Registration
intermittent" is superseded by "verb-5 readiness
intermittent, ATH5K-live being the untested variable"
— which is what v5.4 (audio before the floor) tests.
(4) PM0 VALIDITY TRAP ACCEPTED: BARE-PM0.BAT copied
v5.2's "audible or void" banner, but /PM0 disables
the PM port traps, so PM32 DOOM is silent by design —
a clean /PM0 run would be falsely voided. Validity
for /PM0 = S6ALI.LOG moved=1 + streaming state. Fix
commissioned to the FNIPX seat (PM0 banner reword;
BARE.BAT banner re-based on S6ALI.LOG likewise).

STAGED v5.4 + PM0 banner fix (AGENTD stage33,
2026-12-21, owner-approved): C:\BENCH1\BARE.BAT =
v5.4 banner-fixed build 13,358 B sha 23ff672f
(audio block BEFORE the Wi-Fi floor; CONNFAIL now
logs ATHCONN's errorlevel); v5.2 preserved as
BARE.BK7. C:\BENCH1\BAREPM0.BAT = banner-fixed build
13,033 B sha db11596b (validity = S6ALI.LOG moved=1;
audibility not required under /PM0); v5.3 preserved
as BAREPM0.BK1. Both hash-verified on-machine.
BARE.LOG baseline pulled (13,403 B). Run pending
owner's "starting" (DOSBox + 12 GB capture arm).
Split: audio gates all OK -> soak proceeds, freeze
ladder live; VSBHDA-MAIN refusal under the quiet
arrangement -> correlation dies, next step is a
Brocolli-side ALIASET registration instrument;
lock in play -> BAREPM0 next boot; clean 25-30 min
-> audio complex cleared, NECXWR by elimination.

v5.4 RUN (2026-12-21 15:57-16:11 AST): AUDIO LOADED
under the quiet arrangement (order fix WORKS for the
load; MIDI played). In play the machine DEGRADED
progressively instead of locking: MIDI starved to
silence, framerate sub-1 FPS, owner exited DOOM
cleanly through the wrapper. Counters preserved:
rx=14126 tx=10277 rx_drops=5532 (28% — healthy is
0.4%) tx_retries=0 tx_fails=0 netisr=24752.
PICCHK (b): A1=8D — IRQ11 MASKED at exit (v4 no-audio
run read 85h at both ends). PICCHK (a) is in BARE.LOG,
pull pending an Option 6 boot. Capture
20261221-155804 stopped + conversion launched; wire
census of the decay still owed. READING: the audio
complex is convicted of the in-play strangle; in the
bare environment it degraded rather than wedged.

BAREPM0 RUN (2026-12-21 ~16:14 AST): VOID as a
discriminator — VSBHDA died at LOAD with Exception 0D
(GPF) under /PM0, S6ALI.LOG first line an ALIFONT
config note ("/FALIVE needs hardware MIDI, RM+PM base
220h, no /FSALT"), then the HDPMI register dump
(EAX=00000009 EIP=00126620 CS=00AF EFL=00010246
LPMS=0087(01) RMS=CE2E:0200 CR2=00000167). Not the
verb-5 refusal — a crash in the /PM0 init path, a
path Option 6 never exercises. Fault #1 is neither
convicted nor cleared. BARE.LOG holds the gate +
snapshot; pull pending Option 6. Discriminator
vehicle is the FNIPX seat's call (routed).

BARE.LOG PULLED + READ (2026-12-21, 18,486 B, staged
as BARE-V54PM0.LOG on LAZYDOG). DECISIVE CORRECTION
to the v5.4 reading: PIC read (a) — after the full
stack, BEFORE DOOM — was already A1=8D IRQ11 MASKED;
read (b) 8D likewise. The mask is set during the
AUDIO LOAD, not during play: ATH5K ran the whole
session on its timer fallback (28% ring drops at
netplay cadence = the strangle). v4 (HDPMI only)
read 85h at both ends; the v5.2-lineage full run in
the same log also read (a) 8D. The masker is in the
audio complex's load. The audit's 0xA1 caveat fired
in the audio runs — its product here was degradation,
not a hollow survival. ALSO LOG-VERIFIED: v5.4
attempt 1 loaded audio fully (quiet arrangement
holds) then died at ATHCONN errorlevel=7 (retention;
the new CONNFAIL logging caught it); attempt 2 is
the degraded run. PM0 section confirms errorlevel
255 + the Exception 0D snapshot verbatim. Routed to
the FNIPX seat: (1) who masks IRQ11 during the audio
load (VSBHDA install? QPIEMU trap emulation?
ALIASET?), (2) the /PM0 vehicle ruling. Wire census
of capture-20261221-155804 still owed (conversion
status unconfirmed at pull time).

FNIPX SEAT RULING (commit ba0f699, 2026-12-21):
(1) /PM0 as specced is RETIRED — structurally
self-defeating: the crash was inside the main
invocation's ALIFONT init (it demands "RM+PM base
220h"; /PM0 removes the PM side that requirement
names; the FF 1D fault is consistent with an entry
the skipped PM install would have filled — that
step labelled inference by the seat). Do not re-run.
(2) No replacement batch: the discriminator's
question was answered from the other side — PICCHK
convicted Faults #2/#3 on machine evidence (now
load-anchored: read (a) 8D before DOOM).
(3) Next rung = the audit's three fixes (mask
CLIENT_EFLAGS.IF in _net_drain_upcalls; SETIF=0 /
mask IF before EOI; IVT 0x73 bridge or ATH5K
polling-only) on the ATH5K/VSBHDA side, then a
full-flags v5.4 re-run as the verification (staged,
23ff672f). (4) If the strangle persists with the
mask fixed, Fault #1 goes prime and the vehicle is
/PM0 minus /FALIVE, specced then.

ASK 1 RULED BY THE FNIPX SEAT (commit 3c92cf1,
from the pinned binaries): ALIASET.JLM CLEARED as
the mask writer (only READS A1h — route-verification
sampling at file 0x1726/0x1E4B + ELCR; no out-to-A1h
encoding in the module). QPIEMU.DLL CLEARED (2,560 B,
no PIC-port code at all). The masker is VSBHDA.EXE's
own VIRQ/trap layer at install/start — the only one
of the three that writes PIC mask state (trampoline
at file 0x14C00: physical master-mask restore, INT
31h AX=0901h, DX-addressed slave write nearby). Two
sub-paths, not separable from the binaries: (i) it
programs the physical slave mask from its virtual
mask image on the install/start path (the strip-
bit-3 rule covers game-originated trapped writes,
not this path), or (ii) it leaves standing a mask
set by the BIOS IVT 0x73 stub reflection when the
fresh engine's first IRQ 11s arrived before the PM
hook was fully armed. Fix surface: audit family #3
(SETIF/EOI + mask handling) + the IVT 0x73 bridge
for sub-path (ii); first look = the VIRQ layer's
install-time mask image. Seat also extended the
record: a SECOND 8D/8D pair exists in BARE.LOG (the
v5.2-order completed run, rx=1 — mask at read (a)
there too): the mask is a load event in BOTH orders,
v4's 85/85 the control.

CRITICAL CORRECTION (external review, verified
firsthand by this seat against upstream VSBHDA
d141496 source, 2026-12-21): PICCHK's A1=8D in every
audio run is VSBHDA's VIRTUAL SHADOW, not the
physical slave PIC. PICCHK runs in V86; its in-A1h
is trapped to VPIC_Read, which returns vpic.Mask[1]
(VIRQ.C:117 — never hardware). VPIC_Init snapshots
the cold A1 (0x8D) at MAIN.C:544 BEFORE
PIC_UnmaskIRQ(11) writes 0x85 to the real PIC via
UntrappedIO_OUT at MAIN.C:607 — the shadow is never
updated (VIRQ.C:168-169; a trapped write also caches
the caller's 0x8D at VIRQ.C:54 before stripping bit
3 for hardware at :61). PHYSICAL A1 WAS 0x85,
UNMASKED, all along — proven in-record: MIDI played
and ALIKICK moved=1, both impossible without live
hardware IRQ 11 service. CONSEQUENCES:
- The "IRQ11 masked at load -> ATH5K polling ->
strangle" mechanism is FALSIFIED. The degradation
phenomenon stands; its mechanism is the audit's
Fault #2 in full form: level-triggered IRQ 11 in
PM32 -> SwitchStackISR chains via HDPMI to the BIOS
INT 73h stub (bypassing ATH5K's V86 chain hook) ->
BIOS A1 access traps through QPIEMU -> VPIC round
trip -> PISR never cleared -> line re-fires
immediately: a PM32<->V86 livelock storm per RX
frame. Explains sub-1 FPS, MIDI starvation, 28%
drops, rx=1, and Option 6's escalation to hard lock.
Fault #2 conviction STANDS, re-based and stronger.
- The FNIPX seat's 3c92cf1 physical claim (VIRQ
layer wrote the mask at install) is falsified with
it — it owns the shadow PICCHK read, not a physical
write. ALIASET/QPIEMU writer clearances stand.
- THE VERIFICATION CRITERION IS FALSIFIED: V86
PICCHK will print 8D on a VSBHDA-resident run even
with all fixes working. Fourth fix, critical:
replace the criterion (Ring-0 A1 read via ATH5K, or
make VPIC_Init/PIC_UnmaskIRQ update vpic.Mask[1]).
- /PM0 crash root cause is now EXACT: MAIN.C:254
upstream typo PTRAP_Uninstall_PortTraps(gvars.rm,
gvars.rm) passes rm as bPM; under /PM0,
PTRAP_DetectHDPMI was skipped (MAIN.C:491) leaving
HDPMIAPI_Entry null; ALIFONT refusal -> errexit ->
_hdpmi_set_cli_handler(NULL): mov ax,9 (EAX=9) +
FF 1D call through the null pointer = Exception 0D.
Byte-exact. Fix the typo while VSBHDA is open; a
build switch skipping the CliHandler install is the
clean Fault #1 vehicle (keeps /FALIVE + sound).
- Fix order per the review: (iii) first (IVT 73h
bridge — mind HDPMI's 512 B real-mode stack — or
(iii-b) polling-only as the 1-line proof), (i)
mandatory regardless, (ii) with the SETIF jitter
caution. Run 1 cleared neither Fault #1 nor
NECXWR; the post-fix soak decides both.
This seat's part, owned: read (a) was called
"decisive" and a conviction was load-anchored on a
shadow register; the MIDI-played contradiction was
in evidence already held and was missed here.

RE-STAGED (AGENTD stage35, 2026-12-21, owner-
approved): C:\BENCH1\BARE.BAT = PICCHK-text-corrected
build 13,840 B sha 7f8cee90 (fnipx c316364; reads
now state the VPIC-shadow scope, no verdict rests on
them as physical mask state); previous build kept as
BARE.BK8. C:\BENCH1\BAREPM0.BAT = corrected build
13,515 B sha 4c58e30e; previous kept as BAREPM0.BK2.
Both hash-verified on-machine. The bench now carries
no batch asserting "PICCHK 85h = pass". Awaiting the
fix builds (iii)/(i)/(ii) from the driver side; the
verification batch gets specced against the
replacement criterion (Ring-0 read or shadow fix).

DELTA REVIEW CLOSES QUESTION 2 (2026-12-21, verified
firsthand here at d141496): both sub-paths of the
seat's mask attribution are REFUTED from source.
The 0x14C00 trampoline is STACKISR.ASM:85-92 — the
/CF4 CF_MASKPIT master-PIC PIT restore (CONFIG.H:76;
touches port 21h only, inactive unless /CF4). The
install sequence (MAIN.C :544 VPIC_Init -> :591
SNDISR_Init hooks PM32 INT 73h -> :597 port traps
armed -> :607 PIC_UnmaskIRQ -> :608 AU_start) only
reads A1 and then CLEARS bit 3; hook + strip are
armed before IRQ 11 is unmasked or DMA starts.
Nobody writes a physical A1 mask at install, ever.
Interleaved V86 PICCHK is USELESS post-VSBHDA
(trapped reads return the shadow) — no boot will be
spent on it; the verification instrument is a Ring-0
A1 read (ATH5K-side). The v5.2 floor-first shadow
8D is also explained: the first Fault-#2 fall-through
to the BIOS stub stores 0x8D into vpic.Mask[1] at
VIRQ.C:54. Verdict unchanged: Fault #2 livelock
stands; fixes (iii)/(i)/(ii) + MAIN.C:254 + the
Ring-0 criterion are the rung.

WORK ORDER DRAFTED (2026-12-21, owner request): ~/workspace/proactivity/fnipx-freeze-fix-work-order-2026-12-21.md — the driver-side fix commission: (iii) IVT 73h bridge or polling-only, (i) CLIENT_EFLAGS.IF mask, (ii) SETIF/EOI, (iv) MAIN.C:254 typo, (v) CliHandler-skip switch as the Fault #1 vehicle; verification section carries the falsified-PICCHK warning, the Ring-0 criterion, the 25-30 min v5.4 soak, and the #1/NECXWR branch rules. Awaiting the owners word on who builds.

ROUTING SETTLED BY THE OWNER (2026-12-21 17:45 AST): Neon is doing the driver-side fix work from the work order. This seats role reverts to bench verification when builds land: verify hashes/provenance against the live pins (ATH5K.JLM 47c1ea79 lineage, VSBHDA.EXE 22b5185d), stage, and run the v5.4 full-flags 25-30 min soak gated on the Ring-0 A1 criterion (never V86 PICCHK).

FIX BRANCHES DELIVERED BY NEON (2026-12-21, source-
only, local worktrees on LAZYDOG, NOT pushed, NOT
compiled): (1) ferric-drivers fix/ath5k-irq11-
polling-and-if-mask @ 3381968 (base main a27933c):
Fix (i) IF mask in _net_drain_upcalls, Fix (iii-b)
polling-only (IRQ11 hook skipped, set_irq_rx false),
S4 Ring-0 A1 via ATHPKT verb 0x2c ("a1=XX").
(2) fix/vsbhda-eoi-race-pm0-and-nocli @ cdef7a0
(base ali-soundfont-folder 57cd4db — the intake's
open base question, answered by the builder):
patch_guarded_loader.py gains Fix (ii) surgical
pre-EOI, Fix (iv) MAIN.C:254 gvars.pm, Fix (v)
/FNOCLI, behind SHA-256 preimage guards.
THIS SEAT VERIFIED FIRSTHAND: branch files pulled
from the worktrees and read here — all five items
present at the cited lines (ath_jlm.asm:1111,
lib.rs set_irq_rx(false), athpkt.asm msg_a1,
patcher :816/:810/:912); AND scripts/test_athpkt.py
run here (pinned NASM 2.16.03 + unicorn venv):
9/9 PASS — closing the builder's "not verified"
item for that suite. REMAINING GATES: push (owner
call), compile (CI or builder env; hashes then
checked), then this seat stages + runs the v5.4
soak on the ATHPKT a1= criterion.

PUSHED (2026-12-21, owner "Go"): both Neon fix branches are on origin — fix/ath5k-irq11-polling-and-if-mask @ 3381968 and fix/vsbhda-eoi-race-pm0-and-nocli @ cdef7a0 (verified via gh api). LAZYDOG-side push failed on the HTTPS credential prompt from the SSH logon (same family as the Docker law); routed around it via git bundles from the worktrees into a local clone here and pushed with this VMs authenticated git. CI did NOT trigger on the pushes (repo workflows fire on the brocolli-branch/PR pattern) — compile gate still open: draft PRs or a builder env are the remaining routes.

DRAFT PRs OPEN + CI (2026-12-21, owner-approved):
PR #274 = fix/ath5k-irq11-polling-and-if-mask ->
main; PR #275 = fix/vsbhda-eoi-race-pm0-and-nocli ->
agent/brocolli/ali-soundfont-folder. CI triggered on
both. ATH5K branch: Standalone Wi-Fi preview SUCCESS
+ attended recovery review SUCCESS (automatic
foreground review still running at last check). The
preview artifact is a full bench package built from
the FIXED source, downloaded and hashed here:
ATH5K.JLM 3bf95091 (new; live BENCH1 is 47c1ea79),
ATHPKT.COM c70b966a (new, carries the a1= readout;
live is d2ca9f7a); every other floor file matches
the BENCH1 pins EXCEPT ATHCONN (package cd199d8c vs
BENCH1 0b411acb) — swap ONLY the two fixed binaries
into BENCH1, never the whole package. VSBHDA branch:
ALi codec review checks still running; whether CI
yields a built VSBHDA.EXE is open.

STAGED — FIX BINARIES LIVE (AGENTD stage36,
2026-12-21, owner-approved; session dropped mid-run,
recheck confirmed completion server-side): swap-only,
backups first, all hash-verified on-machine:
C:\BENCH1\ATH5K.JLM = 3bf95091 (fixed; old kept as
ATH5K.BK1 = 47c1ea79), C:\BENCH1\ATHPKT.COM =
c70b966a (fixed, a1= readout; old ATHPKT.BK1 =
d2ca9f7a), C:\ALILIVE\VSBHDA.EXE = a9104a48 (fixed,
provenance cdef7a0/d141496; old VSBHDA.BK1 =
22b5185d). Nothing else touched — BENCH1 floor and
ALILIVE paired files remain the live set. The v5.4
verification soak is armed-ready: BARE.BAT 7f8cee90,
criterion = ATHPKT a1= (Ring-0), 25-30 min, branches
per the work order (lock at full cadence -> Fault #1
prime via the /FNOCLI build already in this VSBHDA;
clean 30 min -> NECXWR last).

FIX-SOAK #1 VERDICT: FAIL (2026-12-21 evening).
Fixed builds (ATH5K 3bf95091, ATHPKT c70b966a,
VSBHDA a9104a48) ran the v5.4 verification: audio
load perfect; ATHPKT printed status=0 a1=85 — the
Ring-0 criterion WORKS, physical IRQ11 unmasked
with all fixes resident. Play: ~3 min rock-steady
~36 pkt/s, then progressive degradation (MIDI out
on E1M2, FPS near-unresponsive), owner exited
cleanly at ~7 min — NO hard lock (first degraded
run that stayed exitable); drops 306 (~4% vs 28%
unfixed); netisr 56548 (~135/s vs ~7-10 healthy).
Census (capture-20261221-181431): buckets steady
1080-1100 x6, then 931/941/collapse; first >0.9 s
DB gap at +196 s; stall clusters with the peer
still sending into them (RX-starvation shape).
Fixes softened/delayed the failure; phenotype
unchanged. Next rungs in order: (1) /FNOCLI
discriminator — switch compiled in, NOT passed
this run; bench-only BARENC variant convicts or
clears Fault #1. (2) (iii-a) IVT 73h bridge — the
residual storm path survives (iii-b) structurally
(card still asserts, HDPMI still reflects to the
BIOS stub, PISR cleared only at 55 ms drains).
Evidence pack: ~/workspace/proactivity/
fnipx-freeze-fix-soak1-results-2026-12-21.md

BARENC STAGED (AGENTD stage38, 2026-12-21, owner-approved): C:\BENCH1\BARENC.BAT = c05b1f2f (13,848 B; BARE.BAT + /FNOCLI on the VSBHDA line only), hash-verified on-machine; BARE.BAT confirmed untouched (7f8cee90). The /FNOCLI discriminator is armed-ready. (Context: PRs #274/#275 were merged in the owners ferric-drivers cleanup sweep this evening — the fix code is now in main / ali-soundfont-folder; the staged binaries are unchanged.)

/FNOCLI DISCRIMINATOR: INVALID VEHICLE (2026-12-21 22:39). BARENC ran clean through setup (audio gates OK with /FNOCLI active, ATHPKT a1=85, SETUP DONE per BARE.LOG) — then DOOM hung at I_StartupTimer() in its own init, power-cycled, no counters. One-variable delta vs the run that played: the CliHandler is load-bearing for DOOMs timer init under this stack. /FNOCLI retired as a vehicle (cf. /PM0). Fault #1 UNTESTED — a future probe must narrow the conversion, not remove the handler. Next build rung: (iii-a) IVT 73h bridge. Addendum appended to the soak-1 evidence pack.

FIX-SOAK #2 STAGED (stage40, 2026-12-21, owner work order). All CI green: PR #276 ALi run 50966789423 success (test_native incl. midi_oneshot_drop); PR #277 runs 50966801825/859/891 success; FNIPXD PR #3 rebuilt on pinned NASM 2.16.03, suite 13/13, binaries committed 2bd8524. Pins: VSBHDA.EXE 132,608 B 34d21b73 (PR #276 @ 9d65f55; Gate 1 SETIF=0 + MIDI one-shot fix + live A1 read); ATH5K.JLM 58,368 B 088e8c4b (PR #277 @ 883ebb5; PIT0 read-back delay, 15 ms TX cap, verb 0x30 demand-poll); FNIPXDT.COM 19,577 B 560b02bd (PR #3 rebuild; demand-poll client, 32-bit counters, reg retry, ESR IF fix). ATHPKT.COM unchanged c70b966a - NOT swapped. Swap-only with backups: BENCH1 ATH5K.BK2=3bf95091, ALILIVE VSBHDA.BK2=a9104a48, ARM_B FNIPXDT.BK2=a6c28ab7. ATHCONN + BARE.BAT (7f8cee90, no /FNOCLI) verified untouched. Run pending owners cold boot.

FIX-SOAK #2 VERDICT: PASS (2026-12-22). Gate 1 VSBHDA 34d21b73 + ATH5K 088e8c4b + FNIPXDT 560b02bd ran ~29 min clean: A1=85 at BOTH PIC reads (live-port read retired the shadow), counters rx 36043 tx 59527 drops 47 (0.13 percent), wire flat ~35 pkt/s across forty 30-s buckets with no decay (soak #1 collapsed at +196 s), clean exit. Owner: no slowdowns, some stutters, MIDI imperfect — matches the nine recovered 0.9-1.26 s hitch stalls in three wire clusters (the v4 phenotype, predates the audio split, carried as a separate open item). Freeze/degradation mechanism cured on this evidence. Remaining: NECXWR re-introduction, then Option 6 qualification (owners call).

FOLLOW-UP STAGED (2026-12-22, owner work order): FNIPXD PR #3 divider build rebuilt on pinned NASM (b9b2c40 + rebuild e668033), suite 14/14 incl. the 1-in-64 throttle test. FNIPXDT.COM 19,589 B 926d8a8b swapped swap-only into C:\ARM_B (soak-2 build kept as FNIPXDT.BK3); soak-2 pins verified untouched (VSBHDA 34d21b73, ATH5K 088e8c4b, ATHPKT c70b966a, BARE.BAT 7f8cee90). BARENEC.BAT authored from the machine-pulled BARE.BAT (7f8cee90): one change - Step 2b JLOADs C:\NECX193\NECXWR.JLM (dbccc61d, Option 6s own build) after PREPFRES, gated + logged; 14,227 B faa0f628, staged C:\BENCH1 + hash-verified. Run A (NECXWR discriminator) ready on owners cold boot. Offline hitch-gap analysis of capture-20261222-001104 running on LAZYDOG.

RUN A (NECXWR DISCRIMINATOR) VERDICT: PASS (2026-12-22). BARENEC.BAT (BARE + NECX193 NECXWR.JLM dbccc61d after PREPFRES) + divider FNIPXDT 926d8a8b ran ~20 min (owner accepted the shorter window): gate NECXWR OK per BARE.LOG, ATHPKT a1=85, PIC reads 85/85, DOOM EXITED clean, counters rx 22439 tx 36574 drops 33 (0.15%) retries 1313 fails 8 netisr 61576455. NECXWR.JLM EXONERATED - the resident-by-resident board is fully split; the freeze belonged to the audio/IRQ interaction fixed by Gate 1 + demand-poll. Flag: tx_retries ~73/min vs soak-2 ~13/min (divider + NECXWR confounded in this run; cost nothing measurable - watch in Run B). Owner feel: relatively okay, occasional mild audio slowdown possibly at level loads. Wire census of capture-20261222-112621 pending conversion. Run B (Option 6 qualification) unlocked.

RUN B STAGED (2026-12-22, stage47): the verified quartet is in the real Option 6 (:STANDALONE) profile. C:\SAWIFI\ATH5K.JLM -> 088e8c4b (PR #277; backup ATH5K.BK9 = ac1bab01, the profile old build); C:\SAWIFI\ATHPKT.COM -> c70b966a (backup ATHPKT.BK9 = d2ca9f7a); C:\ALILIVE\VSBHDA.EXE already 34d21b73 (PR #276); game sessions load C:\ARM_B\FNIPXDT.COM 926d8a8b (divider telemetry build - recorded choice; AUTOEXEC loads no IPX TSR). Profile ATHCONN (SAWIFI /F build cf6e4d77) untouched by design. The running boot still holds the old JLM in memory; the swap takes effect at the Run B cold boot. Run B also formally clears NECXWR.COM /M (loads in the real profile). Neon review of Run A: PASS, green light; retries answer verified firsthand at fnipxd.asm:1567.

RUN A WIRE CENSUS (capture-20261222-112621.pcapng, correct file after the first attempt re-ran the v4 capture): DB flow 11:26:37-11:41:47 AST, span 910.4 s; 31 buckets FLAT ~1,060-1,095/30 s (~35 pkt/s), no decay, no collapse - the 1,313 retries did not cluster. Six recovered ~1 s stalls in two clusters (+114-118 s, +492-510 s) plus the startup cluster: the hitch phenotype persists, unchanged in character.
RUN B (OPTION 6 QUALIFICATION) VERDICT: PASS with notes (2026-12-22). Real :STANDALONE profile, quartet as staged, ~30 min DOOM: no freeze, clean exit; S6ALI.LOG confirms ALIKICK moved=1, ALIMIDI/ALIFONT ready in the real profile; counters rx 35416 tx 63696 drops 97 (0.27%) retries 2468 fails 43 netisr 109314191. NECXWR.COM /M formally cleared (resident all run). Notes: (1) owner reported audio slowdowns during gameplay (game itself fine) - stability qualification passes, audio feel in the full profile is imperfect, cause open; (2) retries/fails at the midday class for the second run running (Run A 73/min, Run B ~82/min vs midnight soak ~13/min) with flat cadence - RF-environment reading strengthened; (3) the profile PMU section never lands: S6THR.LOG/S6BAT.LOG do not exist after the boot (owner suspicion confirmed by pull) - THROTTLE 1 is never applied, CPU at full clock, throttle excluded from the audio question; the PMU branch failure is its own small open item; (4) second-game leg NOT RUN - no second IPX game available (owner), waived, not a failure. Run B wire census appended when it lands.

RUN B WIRE CENSUS (capture-20261222-131045.pcapng): DB flow 13:10:54-13:41:55 AST, span 1860.8 s (31 min); 63 buckets FLAT ~1,050-1,090/30 s, no decay, no collapse; gaps = startup cluster (+3..+24 s, boot/connect) plus exactly ONE in-session hitch cluster (+342-346 s, three ~1 s stalls) - the fewest hitches of any long run (soak-2: nine, Run A: six). The owner-reported audio slowdowns do NOT map to wire stalls, so they are local audio-path contention, not network. Qualification record closed: the quartet (PR #276 VSBHDA 34d21b73, PR #277 ATH5K 088e8c4b + ATHPKT c70b966a, fnipx PR #3 divider FNIPXDT 926d8a8b) is the live Option 6 configuration.

### Claim: Phase 2 CD personality — server ISO 9660 + proposed wire amendment (Neon, 2026-12-23)

- Branch `feat/phase2-cd-server-and-mscdex` (draft PR #2): implements the
  server side of `SPEC.md §6.2` (`server/iso9660.py`, `IsoWorkspace` in
  `server/drive_server.py`, offline unit/TCP tests in `tests/test_iso9660.py`).
  `FNDRIVE.COM` is untouched in this PR.
- **Wire amendment (owner-ratified 2026-12-23, on the PR #2 re-review PASS):**
  - `OP_DSECTOR` (`0x1E`, authorized by `SPEC.md §6.2`): reads `1..502` raw
    bytes at `offset` within 2048-byte sector `lba` (`offset + count <= 2048`).
  - `OP_DCDINFO` (`0x1F`, proposed new opcode for `SPEC.md §6.2` disc geometry
    and TOC readout): returns `total_sectors`, `first_track`, `last_track`,
    `leadout_lba`, and per-track `(track_no, adr_ctrl, start_lba)`.
- Review hardening applied on PR #2: visited-set + directory cap in
  `IsoWorkspace.count_hidden`, `IsoFormatError(OSError)` mapped to
  `ERR_READ_FAULT` in `Session.dispatch`, extent bounds/size validation +
  bounded LRU directory cache in `IsoImage`, lazy `bind()` on `ATTACH` (bad
  ISO config never kills server startup and supports UNMAP+MAP image swap),
  full stripped 32-byte PVD volume label, separator/control-byte screening on
  ISO identifiers, and loader-independent `iso9660.py` sibling import.

### Real-image protocol qualification — PQSWAT1.iso (2026-12-23)

- Merged server code (main `00805d4`) probed against a real disc image,
  `PQSWAT1.iso` (Police Quest SWAT CD 1, 641,280,000 B) on the host, using
  an in-process `DriveServer` + wire client (`C:\Users\kevst\fndrive-p2-test\`
  on the host; production server untouched). **12/12 checks PASS.**
- Disc facts: PVD volume id `VOLUME_ID`, 312,750 PVD sectors vs 313,125
  file sectors (375 trailing pad sectors; the min-clamp handled it),
  62 root entries, all 8.3-clean (ATTACH hidden=0, label=`VOLUME_ID`,
  writable=0).
- Wire evidence: DCDINFO geometry/track exact; DSECTOR byte-exact
  reconstruction of sector 16 (PVD) and sector 718 (RESOURCE.AUD head);
  out-of-range LBA -> ERR_SEEK, oversize slice -> ERR_INVALID; DFIND
  returned all 62 root names; full DREAD of SIERRAH.EXE (836,040 B)
  sha256-exact vs the raw extent; RESOURCE.AUD (100,826,901 B) head/mid/
  tail DREAD slices byte-exact; DCREATE -> ERR_WRITE_PROTECTED.
- Remaining for Phase 2: the DOS-side MSCDEX personality (Part 2) — the
  DynaBook end-to-end CD test waits on it.

### Phase 2 Part 2 — DOS-side MSCDEX built and offline-verified (Neon, 2026-12-23)

- Branch `feat/phase2-dos-mscdex` (draft PR #3): implements the DOS-side
  MSCDEX personality (`SPEC.md §6.2`) in `src/fndrive.asm` against the
  ratified `0x1E DSECTOR` / `0x1F DCDINFO` wire contract:
  - `FNDRIVE MAP <alias> <letter>: CD` (`PV_MAP_CD` `0xF6`, keeping `PV_MAP`
    `0xF1` 10-byte ABI unchanged): attaches via `OP_ATTACH`, fetches and caches
    disc geometry/TOC via `OP_DCDINFO` (`0x1F`), cleanly detaches if the alias
    is not a CD workspace, and refreshes CD metadata on `PV_RECONNECT`.
  - `INT 2Fh AH=15h`: `1500h` (count + first CD letter), `1501h` (device list
    pointing to synthetic `FNCD0001` header), `1508h` (absolute 2048-byte
    sector read via `OP_DSECTOR` in `502 B` chunks with paragraph
    normalization), `150Bh` (is-CD check, `BX=ADADh`), `150Ch` (version `2.23`
    / `BX=0217h`), `150Dh` (drive letters), and `1510h` raw device-driver
    request dispatcher:
    - `03h` IOCTL Input: `00h` (dev hdr), `01h` (head HSG/MSF), `06h` (status
      `0200h`), `07h` (sector size `2048`), `08h` (volume size), `09h` (media
      changed `0FFh` -> `01h`, re-armed on `UNMAP`+`MAP`), `0Ah` (TOC header),
      `0Bh` (track info), `0Ch` (Q-channel).
    - `80h` READ LONG (HSG + Red Book MSF, cooked 2048 B), `82h` PREFETCH,
      `83h` SEEK (HSG + MSF), plus `84h`/`85h`/`88h` Phase 3 audio hook stubs
      returning `8103h`.
  - Private stack trimmed from `1,536 -> 896 B` (still >4x the `<200 B` max
    chain) so the combined Phase 1+2 resident image stays inside the `12 KB`
    budget (`FNDRIVE.COM` `16,968 B`, resident `<= 12,288 B`; local NASM
    2.16.01 build SHA-256 `a81caa330258048ecdfe2563e1b519f98bdb6769ed9eaafb28afa8938d2d852f`;
    pinned NASM 2.16.03 staging hash, recorded by the pinned 2.16.03 seat
    at the PR #3 re-review PASS (2026-12-23): `FNDRIVE.COM` `16,968 B`,
    SHA-256 `3996493719f91592a8867babeb563ac831256a0fb98b5ee9f0a0cdcfa20075e1`
    — pre-fix `5a1e469` was `f9e7d0cafffd925d...` under 2.16.03 vs
    `4824df33...` under 2.16.01).
- Review fix pass applied on PR #3:
  1. Q-channel IOCTL `0Ch` now encodes track number and relative/absolute
     MSF fields in Red Book packed BCD (`byte_to_bcd` via `AAM`); test oracle
     in `tests/test_mscdex.py` updated to assert BCD at LBA 20 (`00:02:20` ->
     `0x20`) and LBA 925 (`00:14:25` -> `0x00, 0x14, 0x25`).
  2. `pv_reconnect` now treats `attach_cd_info` failure as non-fatal once
     `attach_one` succeeds, zeroing stale `cd_table[slot]` and still asserting
     `MAP_FLAG_CHG` so IOCTL `09h` reports media changed (`0FFh`).
  3. Dropped unused `MAP_FLAG_CDS` constant.
- Accepted risks / Phase 2 design decisions (logged from PR #3 review):
  - `1500h`/`150Bh`/`150Ch`/`150Dh` deliberately chain onward while `cd_count == 0`
    to protect any real MSCDEX chained below (MSCDEX becomes visible on first CD MAP).
  - `1508h`/`1510h` for a non-CD letter chain onward rather than synthesizing
    CF/error or writing a done bit when no handler sits below.
  - `1501h` writes the map-slot index as subunit while the shared `FNCD0001`
    header reports `units = 1`.
  - IOCTL `06h` omits the prefetch capability bit (`0080h`) even though `82h`
    PREFETCH succeeds; IOCTL `07h` raw-mode (mode 1) returns `8103h`.
  - Session-down during `80h` READ LONG maps to `810Bh` (read fault) rather
    than `8102h` (drive not ready).
  - Q-channel relative MSF equals absolute MSF (valid for track 1 at LBA 0;
    must subtract track start in Phase 3 multi-track).
  - `stack_area` `896 B` rests on instruction-level estimate (~80–120 B); add
    a Unicorn high-water canary before Phase 3 deepens the call chain.
  - `AH=15h` chain paths reach the previous handler with `IF=0` (inherited
    `AH=11h` pattern).
- Offline verification (each suite run standalone, zero order-dependence):
  `test_iso9660.py` 5/5, `test_drive_server.py` 29/29, `test_mscdex.py` 2/2
  (end-to-end MSCDEX + >=10 s BCD Q-channel + non-fatal RECONNECT CD refresh),
  `test_fndrive.py` 17/17 — **53/53 PASS**. Hardware DynaBook qualification
  (Phase 2 CD title install/play from letter) remains next.
- **PHASE 2 HARDWARE-QUALIFIED (2026-12-23, owner at the console).** PR #3
  merged (`5f4e834`); merged server deployed to production on LAZYDOG
  (Phase 1 copy kept as `drive_server.py.bak-phase1-20261223`, config as
  `workspaces.json.bak-p2`) with workspace `SWATCD` (type iso ->
  PQSWAT1.iso, all-profile grants); new client staged through the share
  itself (`FNDRV_P2.COM`, on-machine SHA-256 = pinned `39964937...`) and
  swapped in at the console (old binary kept as `FNDRIVE.BK5`). Owner ran:
  RECONNECT -> swap -> UNLOAD -> LOAD -> `MAP SWATCD Q: CD` -> DIR/TYPE
  PASS -> **Police Quest: SWAT installed from Q: and the game loaded**.
  Server audit: `2026-12-23T17:13:15 ATTACH role=publisher alias=SWATCD
  mapping=3 writable=0 cd=1`, followed by sustained DREAD traffic on
  mapping 3 (file-path reads of the disc). **Phase 2 is complete end to
  end.** Known cosmetic gap: the server's per-op audit tracing covers
  DREAD only — DSECTOR/DCDINFO emit no audit lines (ATTACH/DETACH do);
  add op tracing there if Phase 3 audio work needs the visibility.
- **Bulk transfer amendment ratified (owner, 2026-12-23).** Hardware
  measurement after the SWAT run: CD file reads sustained ~19 KB/s
  (10,308 DREADs, 92% at the 502-byte cap, ~25 ms per round trip);
  file workspaces in the same session ran the same pace, while bulk
  clients on the same stack stream 104–126 KB/s — the per-request cap,
  not the stack, is the ceiling. The owner chose multi-frame bulk over
  raising the frame cap (which would have grown the resident buffer
  ~3.6 KB and broken the SPEC §5.2 12 KB budget). Contract text landed
  in `WIRE-CONTRACT-DRAFT.md` §3/§4: CAPS (op 04) negotiation, MORE
  flag at header byte 14, DREAD/DWRITE counts to 32768 as frame
  sequences under one request ID, mid-sequence error rule, framing-error
  closes; frame bodies stay ≤512 and no classic-sized buffer changes.
  Implementation claimed for the DOS/server build seat on branch
  `feat/bulk-transfer` (server CAPS + bulk DREAD/DWRITE; client CAPS
  negotiation with classic fallback + streaming bulk read/write;
  conformance fixtures + suites). Review and hardware re-measurement
  (same SWAT read pattern, target: sustained reads well above the
  23–26 KB/s band) gate the merge.


- **Bulk GPF investigation — programme-level correction (2026-12-23
  evening).** Four SWAT launches on the DynaBook, every session verified
  against the server audit log on LAZYDOG:
  1. ~17:59 — original bulk client `b838c27d` + bulk server: DOS/4GW
     exception 0Dh at CS:IP `BF:000074F6` (photo). Session: bulk
     negotiated, 195 DREADs, 337,180 B.
  2. ~18:58 — size-neutral diagnostic client `7b9e47a3` (read path
     register-clean under the full sentinel sweep) + bulk server:
     JemmEx exception 06 (V86). Session: 102 DREADs, zero writes, bulk
     active.
  3. ~19:36 — same diagnostic client + server with CAPS returning 0
     (classic negotiation, verified in the log: 482 DREADs, max count
     502, zero bulk frames): JemmEx exception 06 at `0068:0000008E`,
     "dos mem corrupt, first_mcb=0292", "PANIC: MCB chain corrupted -
     System halted" (photos). DS=ES=0684; the MCB at 0683 is destroyed.
  4. ~19:42 — classic Phase 2 client (BK6, `39964937`) + restored
     Phase 2 server, the exact configuration that installed SWAT and
     played it at ~17:13 the same day: DOS/4GW exception 0Dh at
     `BF:000074F6` again (photo; register fingerprint ESP 6F8 /
     ESI 132 / EDI 7310 / EBP 100 matches run 1's photo — two
     independent photos, so the fault site is deterministic across
     clients). Session: 190 DREADs, 63,591 B, all <=502.
  **Conclusion: PR #4 (bulk client and bulk server) is EXONERATED as
  the cause of the SWAT crashes** — run 4 reproduces the crash with
  neither present, at a fault address identical to the bulk build's;
  run 3 separately exonerates bulk execution itself. The EDX/ECX
  upper-half register defects found in the bulk engines remain real
  and must still be fixed before any merge, but they are not the SWAT
  crash cause. PR #4 stays unmerged pending (a) the production
  register fix and (b) a working bulk speed re-measurement once the
  actual crash cause is found. Live suspects are now machine/game
  state changed after the successful 17:13 run (installed-game state
  on C:\SIERRA is the first check) and the resident environment.
  Note: the Dec 17 precedent (JemmEx exception 06 + MCB corruption,
  first_mcb=0292) matches run 3's signature exactly.
- **Bulk GPF investigation — follow-up, run 5 (2026-12-23 evening).**
  Classic BK6 client + restored Phase 2 server again, this time with
  the installed game's only post-config state file renamed away via
  FNAGENTD beforehand: `C:\SIERRA\SWATDOS\SWAT.DAT` (6 bytes
  `00 00 00 00 01 00`, written 17:16 during the successful first play)
  is now `SWAT.DA0`. SWAT crashed the same way. Audit log: 209
  DREADs, 72,787 B, all <=502, died ~5 s into loading while streaming
  the same resource file, reads stopping at offset ~2,915,653 (run 4
  stopped at ~2,906,457 — the load dies at a consistent point across
  builds). Directory inspection adds two exclusions: no game file was
  modified by any crashed launch, and `RESOURCE.CFG` (17:15,
  installer-written: VESA.DRV, MIDNONE.DRV, DACBLAST.DRV, all
  resources on Q:) predates the successful play, so the config is not
  the delta either. **Conclusion: installed-game file state is now
  also excluded.** Every FNDRIVE-side and game-side variable has been
  excluded with evidence; the remaining suspects are the resident
  environment of the evening boots vs the afternoon boot, and the
  DOS/4GW-init arena corruption pattern whose Dec 17 precedent
  (JemmEx 06 + MCB chain corruption, first_mcb=0292) matches run 3
  exactly. Next discriminators on record: (1) boot-lottery check —
  one more cold boot, unchanged BK6 setup, launch SWAT (the Dec 17
  incident was intermittent); (2) if it crashes again, a bare-profile
  resident split in the FNIPX-proven style.
- **Bulk GPF investigation — follow-up, run 6 (2026-12-23 evening).**
  At the owner's direction the whole `C:\SIERRA` tree was deleted
  (via FNAGENTD DELTREE, verified gone), the bulk pair was restaged
  (server restored to the bulk build `3447dccc`; client FNDRIVE.COM
  restored to `b838c27d` from the on-machine backup — which DOS had
  stored as `FNDRIVE.BUL`, the 8.3 truncation of `.BULK`;
  hash-verified), SWAT was reinstalled fresh from Q:, and launched.
  It crashed again, on the fresh install's first launch. Audit log:
  one session from 19:59:45, bulk negotiated (276 DREADs >502, max
  count 32768), 3,535,948 B read across install + launch; launch
  traffic ends 20:01:56 amid the same small reads in the ~29 MB
  resource region as run 1. **Conclusion: installed-game state is
  now excluded at the wholesale level** — a fresh install's first
  launch crashes too. Every FNDRIVE-side variable (bulk protocol,
  bulk client, bulk server, PR #4 shared code, register clobbers,
  the classic pair) and every game-side variable (config, SWAT.DAT,
  full reinstall) has now been excluded with evidence. The
  remaining suspect class is the resident environment of the
  evening boots vs the one successful afternoon boot — the same
  arena-corruption pattern as the Dec 17 precedent. Next
  discriminator on record: a bare-profile resident split (stack +
  FNDRIVE only, then add residents back in halves), the method that
  resolved the FNIPX freeze. PR #4 remains unmerged, now solely
  pending (a) the production EDX/ECX register fix and (b) a bulk
  speed re-measurement once SWAT can run at all.
- **Bulk GPF investigation — memory-map evidence (2026-12-23
  ~23:30 AST).** Captured via FNAGENTD from a live profile-4 boot
  (MEM /C and MEM /D), FNDRIVE not yet loaded. Resident map
  (conventional segments): 0292 DOS system data; 0294/02A1 FILES;
  0319 LASTDRV; 03A9 STACKS data area (2,048 B); 0429-052B 4DOS;
  0564 HDPMI32I program (plus 8,192 B data in upper memory at
  CDCC); 05EF ATHINIT environment; 060E VSBHDA program stub (plus
  512 B data upper at CFCD); 061F ATHINIT program; 0662 ATHINIT
  data area (512 B); 0683 FNUPPER data area (3,056 B; FNUPPER
  program 61,264 B in upper memory at D009); 0743/075D FNAGENTD
  (43,824 B total). Correlations: (1) the exception-06 crash
  window 0681-0684 (Dec 17: CS:EIP 0681:00000AC5; run 3: execution
  at 0684 with its MCB destroyed) coincides with FNUPPER's
  conventional data area (0683 in this boot; the window shifts
  slightly per boot with layout), and run 3's JemmEx dump showed
  the prev MCB at 0662 containing the ASCII string "IRQ
  progres..." — 0662 in this boot is ATHINIT's data area. (2) Run
  3's SS:ESP=03A9:00002D0A and Dec 17's second exception at
  03A9:00006E3E both land in the DOS STACKS= data area (segment
  03A9) — execution was on a DOS hardware-interrupt stack when the
  fault surfaced. (3) first_mcb=0292 in the panic messages is
  simply the DOS system data segment, a fixed landmark, not a
  suspect. **This is correlation, not conviction:** the crash
  window sits in the FNSTACK/ATH low-data neighborhood in a
  same-profile map; it does not by itself convict FNUPPER, and
  layout varies per boot. But it is the first address-level
  evidence of the investigation, and it points away from FNDRIVE
  (which loads above FNAGENTD) and away from the game. Also
  recorded: RUNFN2.BAT in this boot logged FN2_FAIL stage=LOAD
  because FNUPPER was already resident (loaded by profile 4's own
  AUTOEXEC) — a double-load artifact, not a stack failure; the
  stack was live (FNAGENTD answering at .213). And the current
  boot is NOT a bare environment — VSBHDA and HDPMI32I are
  resident via the profile, so a SWAT launch in this boot would be
  another control run, not the resident split. The split still
  requires a boot whose AUTOEXEC never loads the audio stack
  (VSBHDA + HDPMI32I), then RUNFN2 + FNDRIVE LOAD + MAP + launch.
- **Bulk GPF investigation — precision note on boot type
  (2026-12-23 23:30 AST).** The owner corrected a possible
  misreading of the entries above: every boot in this
  investigation — the successful 17:13 run and all six crash
  runs — was a full cold boot of the same profile 4, the device
  powered off between runs (his standing practice: he never
  warm-reboots). The success-vs-crash difference is therefore
  NOT a resident-set difference and NOT a boot-type difference:
  the fault is intermittent within an identical software set,
  matching the Dec 17 precedent (DOOM crashed with the same
  arena signature, then passed later the same day). The per-boot
  layout shift in the crash window (0681 on Dec 17 vs 0684 in
  run 3, FNUPPER data at 0683 in the mapped boot) is consistent
  with a corruption that fires on load but only sometimes lands
  somewhere fatal. The resident split remains the planned
  discriminator, because removing VSBHDA + HDPMI32I changes both
  the layout and the interrupt-context actor set.
- **Boot menu option 8 added — "FNSTACK v2 NO AUDIO split test"
  (2026-12-23 ~23:50 AST).** New infrastructure, set up at the
  owner's request (single-stepping AUTOEXEC was not working for
  him): a dedicated boot option to run the resident split
  without F8-stepping. Option 8 is a profile-4 twin with the
  audio stack skipped. Implementation: CONFIG.SYS gained a
  MENU 8 line and an 8? block mirroring 4? exactly (JEMMEX
  NOEMS D=64, DOS=HIGH,UMB, NANSI high, 4DOS shell).
  AUTOEXEC.BAT gained a CONFIG=8 dispatch (sets FN2BOOT=1 and
  NOAUDIO=1, enters the shared STANDALONE body) plus three
  NOAUDIO guards: the whole ALILIVE block (ALIASET.JLM,
  QPIEMU.DLL, HDPMI32I.EXE -r, VSBHDA.EXE + SC55 bank load,
  ALITRACE) is jumped over after the VBE load, and the two
  S6CHECK /A audio gates (post-DHCP and throttle-level-1) are
  bypassed; mouse, VBE, CardBus/ATH, FNUPPER/FNDHCP,
  S6CHECK /M and the PMU sections run identically to profile 4.
  Profiles 1-7 and 9 are behaviorally untouched (the guards
  fire only when NOAUDIO=1). MENUDEFAULT remains 4,3.
  Verification: originals backed up on-machine as
  C:\CONFIG.SV8 (sha256 9bbef968...) and C:\AUTOEXEC.SV8
  (d208b3b5...); the new files were PUT as .NEW, hash-verified
  on-machine (CONFIG.SYS a192ff32..., AUTOEXEC.BAT
  25a96c59...), copied over the live files, and the live files
  re-hashed identical. Files were pulled and edited via the
  legacy AGENTD at 192.168.2.202 (the owner had booted
  profile 6). Pending: the owner's cold boot into option 8,
  FNDRIVE LOAD, MAP SWATCD Q:, SWAT launch — the resident-split
  discriminator for the crash investigation. Note for the test:
  no Sound Blaster exists in profile 8, so SWAT may complain
  about audio or run silent; the load behaviour is the datum.
- **Runs 7-8 — resident split: SWAT reaches its main menu
  without the audio stack (2026-12-23 late evening).** Run 7
  (~23:51 AST, profile 8 NO AUDIO + stock RESOURCE.CFG):
  RECONNECT/MAP succeeded after the drive server on LAZYDOG
  was found dead and restarted (it had exited silently after
  the 20:01 session; bulk build restored, pid verified — an
  ops note, not a test factor). SWAT launch: 3 DREADs,
  7,174 B, then silence and a black screen; no keyboard/mouse
  response; the owner power-cycled. Reading: the game hung at
  its Sound Blaster probe — with no VSBHDA present and no
  BLASTER variable, DACBLAST.DRV waits indefinitely. The hang
  point (~7 KB in) is exactly where every profile-4 run had
  streamed megabytes past, because VSBHDA answered the probe
  there. Vehicle fix: RESOURCE.CFG audioDrv changed
  DACBLAST.DRV -> NONE via FNAGENTD (original backed up
  on-machine as RESOURCE.SV8; rest of the file
  byte-identical), so the game skips DAC detection in the
  no-audio profile. Run 8 (~23:56 AST, profile 8 + audioDrv
  NONE): SWAT reached its MAIN MENU — the first successful
  launch since 17:13. Audit log: 648 DREADs, 2,960,335 B
  streamed in ~65 s (~45 KB/s, bulk negotiated: 409 reads
  >502, max 8192), passing the ~2.9 MB stream region where
  runs 4/5 died, ending in small menu-asset reads.
  Interpretation, carefully: the implicated unit is the audio
  complex as a whole — VSBHDA/HDPMI32I resident plus the
  game's DAC use of it. Two variables changed together
  (resident stack removed AND game DAC init disabled), so
  this does not yet separate "VSBHDA resident alone" from
  "game driving VSBHDA". The fault was intermittent (1
  success in 7 with audio), so one clean launch is a strong
  signal, not a conviction. Next discriminators on record:
  (a) sustained play in this profile (mission/FMV streaming)
  plus a relaunch; (b) the refinement run — profile 4 (audio
  stack resident) with audioDrv still NONE: if that plays,
  the trigger is the game's interaction with VSBHDA, not its
  mere presence; if it crashes, resident presence suffices.
  Preliminary bulk datum: the run-8 load averaged ~45 KB/s vs
  the classic 19-26 KB/s band (mixed read sizes; not a pure
  streaming benchmark).
- **Run 8 outcome — menu and FMV reached, then a crash on
  FMV skip with a DISTINCT signature (2026-12-23 ~23:58
  AST).** Run 8 did not end cleanly. After reaching the
  main menu, SWAT played FMV for over a minute (session
  total 1,188 DREADs, 4,481,475 B streamed); the owner
  pressed a key to skip the FMV and the game crashed.
  Server log: last read 23:58:32 — the FMV file's final
  chunk returned short at EOF (8192 -> 4446), followed by
  one fresh 8192 read at offset 0 (the skip transition
  beginning), then silence. Crash signature as reported
  by the owner: DOS/4GW exception 0Eh (page fault), with
  a fragment "170" from the dump; the full CS:EIP / fault
  address was not captured. This signature is DISTINCT
  from the profile-4 load-crash family (exception 0Dh at
  BF:000074F6 with a fixed register fingerprint, and the
  JemmEx exception-06 / MCB-corruption variant) — it is
  not another sample of that family. Readings on record:
  (a) the split verdict for the LOAD crashes stands —
  removing the audio complex let the game complete the
  entire load + menu + sustained FMV that profile 4
  survived only once in seven attempts; (b) the skip
  crash is a separate thread — candidates are a game-side
  VMD skip-path bug or a rarer expression of the same
  corruption. Discriminator: a run-8 repeat — a
  deterministic crash on skip means a discrete skip-path
  bug; an intermittent one means the same family at a
  lower rate.
- **Run 8 crash dump — full text from the owner's photo of
  the crash screen (2026-12-24 ~00:00 AST).** One
  artifact, one reading: the "page fault at 170 / 0Eh"
  fragments relayed earlier were transcriptions of this
  same screen, not a second sample. First dump —
  DOS/4GW Professional error (2001), exception 0Eh (page
  fault) at 170:00000010. TSF32 prev 67E8. SS/DS/ES/GS=170,
  FS=0. EAX=0, EBX=BBAD5C, ECX=2000, EDX=AACF10,
  ESI=FFFFFF9C, EDI=BBB0A4, EBP=F8E1, ESP=50AAAA. CS:IP
  170:00000010, ID 0E, COD 0, FLG 10202. CR2=FFFFFF9C,
  CR3=D167. Below the returned C:\SIERRA> prompt, a second
  dump: JemmEx exception 06 at CS:EIP=0000:00000017,
  SS:ESP=03A9:00007B0 (the DOS STACKS segment again),
  EBP=0, EFL=00033002, EAX=1, EBX=00BB0000, ECX=137,
  EDX=1E1, ESI=FF10, DS=CD0B, ES=0000, FS=9177, GS=0060;
  bytes at CS:IP F0 12 00 00 CC 6F EF 00 (garbage), with
  the SWAT title graphic still on screen. Reading:
  EIP=0x10 means execution had already jumped through a
  near-null pointer before faulting, and CR2 equals ESI =
  FFFFFFF9C (-100 signed) — a null-base-plus-negative-
  offset dereference. ESP=50AAAA is itself
  garbage-flavoured. This is a dead-pointer call on the
  FMV skip path, a different shape from the BF:74F6 0Dh
  family; the trailing JemmEx 06 at 03A9 is the familiar
  second-stage garbage execution seen in the variant
  runs. Leading hypothesis: under audioDrv=NONE the movie
  player's audio callback was never initialised, and the
  SKIP path (unlike natural end) dereferences it during
  movie teardown. Discriminator: profile 8 again, let the
  FMV end NATURALLY without skipping — a clean transition
  convicts the skip x NONE-audio interaction as a
  game/config artifact, leaving the load-crash split
  verdict (audio complex) untouched; a crash on natural
  end reopens the wider reading.
- **DOS/32A substitution staged — FreeDOS-compatibility
  research, run 9 (inert file swap), and the SB rebind
  (2026-12-24 ~00:05-00:11 AST).** The owner asked
  whether the crashes could be a FreeDOS compatibility
  issue. Research findings: SWAT was crash-prone on
  period MS-DOS — SierraVault quotes a 1995 review
  reporting it crashed under DOS repeatedly, including
  when interrupting the opening briefing — and the
  FreeDOS stack has a documented weak point: DOS/4GW
  clashing with modern XMS/VCPI hosts and JEMM386/
  JemmEx exceptions with DOS games (freedos-user
  thread), for which DOS/32A substitution is the
  community's standard cure. There is NO blanket
  SWAT-on-FreeDOS incompatibility: the game installed,
  played, and streamed FMV in this environment.
  Run 9 (~00:07 AST, same profile/boot as run 8's
  FNAGENTD session, audioDrv still NONE): a file-level
  swap was staged first — DOS/32A 9.1.2 (official
  dos32a-912-bin.zip, 215,399 B; DOS32A.EXE 27,504 B,
  sha256 d189be60) installed as the game dir's
  DOS4GW.EXE, the original backed up as DOS4GW.SV8.
  SWAT launched via C:\SIERRA\SWAT.BAT, streamed bulk
  reads into the ~2.95 MB resource region, and crashed;
  the session ended by timeout at 00:08:32 after 258
  requests. The crash carried the DOS/4GW banner —
  proving the swap was INERT: SIERRAH.EXE does not load
  the external DOS4GW.EXE. The real substitution is
  the SB rebind: the DOS/32A Bind Utility (SB.EXE
  9.1.2), run on the DynaBook via FNAGENTD, reported
  SIERRAH.EXE as "DOS/4G DOS Extender bound to LE-style
  file format" — the bound model confirmed by the tool
  itself. It unbound the LE application (673,532 B) and
  rebound it with the DOS32A stub: new SIERRAH.EXE =
  701,068 B, sha256
  19fd8a88f09fce0e7f633e3bd106d5eb717eda8c94fadeba8b02
  8fa2422cc4d8. The original is preserved on-machine
  as SIERRAH.SV8 (836,040 B); the unbound SIERRAH.le
  intermediate also remains in the game dir. (A DOSBox
  attempt on LAZYDOG to do the same rebind produced no
  output file and left its copy untouched,
  hash-verified — the on-machine route was used
  instead.) Next: relaunch under DOS/32A, one variable
  changed from run 9; the extender banner at startup/
  crash is the in-band confirmation.
- **Run 10 — SWAT under the DOS/32A-rebound
  SIERRAH.EXE dies at birth; the DOS/32A axis is
  CLOSED as a test route (2026-12-24 ~00:12 AST).**
  Run 10 = the DOS/32A-rebound SIERRAH.EXE (701,068 B)
  from the staging entry above, same boot profile
  family (FNAGENTD session, fresh ATTACH 00:12:00/
  00:12:08), audioDrv still NONE, bulk pair. Wire
  record: exactly three DREADs at 00:12:19 — off 0
  count 6937; off 2164112 count 13; off 2164125 count
  224, the same opening trio every launch makes —
  then silence. Screen (owner photo): the text-mode
  display filled with structured garbage glyphs in
  repeating rows — game/interpreter data rendered as
  text — with no legible banner or error. Reading:
  DOS/32A in default configuration breaks this
  interpreter at birth; it never reached the load.
  This matches the documented caveat that some
  programs rely on undocumented DOS/4GW behaviour
  DOS/32A does not reproduce (the Open Watcom piece
  said as much; SIERRAH's DOS/4GW Professional TSF32
  frames are a plausible instance). Verdict: the
  DOS/32A axis is CLOSED as a test route — it changes
  the extender's memory/DPMI behaviour so
  fundamentally that the patient dies for unrelated
  reasons, so it can neither convict nor clear the
  DOS/4GW x JemmEx interaction theory. Rollback is
  staged and ready: SIERRAH.SV8 (the original
  DOS/4GW-bound build) and DOS4GW.SV8 are both
  on-machine; restore is two COPYs. Standing results
  unchanged: the load crashes implicate the audio
  complex (profile 8 completed load + menu + FMV),
  the skip crash is a separate thread (dead-pointer
  0Eh), and the natural-end FMV test in profile 8 is
  still the pending discriminator.
- **DOS/32A rollback completed — with a correction
  to the run 10 entry (2026-12-24 ~00:14-00:17
  AST).** The restore was NOT the clean "two COPYs"
  the run 10 entry promised. The first attempt
  chained both COPYs with & in a single FNAGENTD
  EXEC line; the 4DOS job shell mangled the chain
  and CONCATENATED SIERRAH.SV8 + SIERRAH.EXE +
  DOS4GW.SV8 into DOS4GW.EXE ("3 files copied"),
  leaving SIERRAH.EXE unrestored and DOS4GW.EXE
  corrupt. No harm to the backups: the SV8 files
  were only ever read, never written, and were
  hash-verified intact. Lesson, recorded so it
  sticks: one command per FNAGENTD EXEC job —
  never &-chain. The same mangling had garbled a
  chained DIR probe earlier that night and should
  have been heeded then. The fix ran the COPYs as
  separate jobs. Final verified state: SIERRAH.EXE
  = 836,040 B, sha256 2596e729 (the original,
  1995-11-22 timestamp); DOS4GW.EXE = 265,420 B,
  sha256 dd9f4f34 (the original, 1994-09-01
  timestamp); the DOS32A.EXE leftover is deleted
  and SIERRAH.LE is absent. The game is back to
  its exact stock binaries. Deliberately NOT
  restored: RESOURCE.CFG still carries
  audioDrv=NONE (the profile-8 test configuration;
  RESOURCE.SV8 holds the DACBLAST original),
  because the natural-end FMV discriminator is
  still pending in that profile.
- **>2 GB (DVD-class) image support
  hardware-verified (2026-12-24 ~11:52-12:10
  AST).** Raised during the mTCP NetCD review:
  could FNDRIVE serve >1 GB / DVD images, and
  Joliet? Code check first: iso9660.py parses
  every LBA/size as unsigned 32-bit and does
  byte-offset math in unbounded Python ints;
  the wire's DREAD offset and DSECTOR LBA are
  32-bit dwords — no image-size limit below
  ~8.8 TB exists anywhere in the stack; the
  4 GB per-file ceiling is DOS's, not ours.
  Joliet assessed and declined: DOS can only
  display 8.3 names, every Joliet disc carries
  the primary tree we already serve, and
  invented 8.3 aliases would break installers
  that hard-code primary-tree names. Test:
  antiX-26.1_386-full.iso on LAZYDOG
  (2,260,729,856 B, Rock Ridge/Joliet, volume
  antiX-Live) pre-validated with the production
  parser (1,103,760 sectors; 1,015 files;
  largest file LINUXFS 2,187,743,232 B ending
  at byte 2,222,870,528; reads at the 2 GiB
  boundary sector and the final sector clean),
  registered as workspace ANTIX on the
  production server (config backup
  workspaces.json.bak-antix; server restarted,
  pid 2524). The owner mapped it on the
  DynaBook: audit ATTACH 2026-12-24T12:09:27
  mapping=3 cd=1; TYPE Q:\VERSION printed
  "antiX-26.1_386" — a 52-byte file whose data
  sits at byte ~2.258 billion in the image
  (audit DREAD map=3 off=0 -> 52, off=52 -> 0).
  Verdict: DVD-sized ISO 9660 images work
  unmodified. Known limits, unchanged:
  UDF-only images do not parse (no ISO PVD at
  sector 16); single files >4 GB
  (multi-extent records) serve truncated at
  the first extent — both are don't-cares for
  DOS clients.
