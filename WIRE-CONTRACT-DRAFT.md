# FNDRIVE file-session contract · joint review candidate 2

**Proposed, awaiting agreement.** This is a prerequisite for Phase 1.
It describes a new host drive mode. Neither stock FNWIFI nor FNOWNER
implements these frames. [SPEC v0.7](SPEC.md) remains authoritative.
The fixtures in [tests/wire_review.py](tests/wire_review.py) exercise
the proposal offline. They are not a server or redirector.

This text supersedes the [FNDRIVE skeleton](https://github.com/kevsthabest/fndrive/blob/ea0d578/WIRE-CONTRACT-DRAFT.md)
and [candidate 1](https://github.com/kevsthabest/fndrive/blob/5bbaa0d/WIRE-CONTRACT-DRAFT.md).
The [physical RC8 run](https://github.com/kevsthabest/fndrive/blob/ea0d578/Handoff.md)
closes the management prerequisite. It tested existing services only.
D5 stands unchanged. Source placement is outside this agreement.

## 1. Interoperability boundary

The reviewed RC8 and Owner kits put the listener on DOS and the client
on the PC. Here LAZYDOG must serve the PC folders and DOS initiates TCP.
The Owner client selects one alias with WORK per connection. Repeating
WORK would change the context of outstanding handles on other letters.
Use explicit mapping IDs instead. Never translate drive writes into
transfer jobs. Keep existing transfer and management modes unchanged.

Preserve the isolated LAN, source allowlist before authentication,
existing role keys, offline workspace policy and audit. The RC8 login
is plaintext. Do not expose the listener beyond this trusted bench,
log keys or fall back to a different session type. No command, job,
staging or management verbs are available in drive mode.

### Proposed session transition

1. The first MAP connects to the configured FNSTACK peer. Proposed TCP
   port 8023 in a dedicated mode with no other listener on that endpoint.
   Require the exact ASCII line `220 FERRICNET DRIVE 1` before login.
   Lines here end in CRLF and may contain at most 160 bytes including
   CRLF. Refuse a stock transfer banner before sending any credential.
2. Reuse RC8 `AUTH test <key>` and `200 Accepted`, with the existing
   32 hex characters from the selected role profile. ROLE returns
   `200 <role>`. Reject a mismatch, denial or malformed line. No
   second authentication attempt. Keys never appear in frame fixtures.
3. Send `DRIVE 1 <major> <minor> <codepage>` using canonical unsigned
   decimal DOS version bytes and OEM code page number. The host must
   support that code page and DOS version or refuse. The exact reply
   `200 DRIVE 1` switches both directions to binary after its CRLF.
   No further line parsing. This transition and banner are new proposals.
4. Attach one alias per MAP. Publish its CDS entry only after successful
   attach. Default N = GAMES, O = APPS, P = FREEDOS, four slots maximum.
   A failed additional attach leaves existing letters unchanged unless
   the connection itself fails. Refuse UNMAP with live handles.
   Detach the last mapping before closing TCP.

## 2. Transport and limits

Use [FNSTACK's D7 contract](https://github.com/kevsthabest/fnstack/blob/b1681b53/docs/api-contract.md).
D700 must return AX=D7FFh, BX=4E46h, CX=5453h and DX=0100h.
Check D701 capabilities mask 0009h. D702 with CX=2 returns the token
in BX. Never assume token 2. Reuse one connection across letters.
D720 returns the stream handle in CX. D721 sends, D722 receives,
D723 closes. D703 unregisters after resource release at unload or
aborted installation. Neither acquire the packet driver nor take
FNIPX's UDP socket. No XMS in Phases 1–2.

DS:SI addresses a writable 24-byte request. Use little-endian words,
size at +0, timeout ticks +2, peer port +6, network-order IPv4 +8,
far offset/segment +12/+14, capacity +16 and actual bytes +18. Zero
unused fields. No overlapping or segment-wrapping buffers. The TCP
window is 256 bytes. It is not a message boundary. Advance only by
the successful actual count, never assume that acceptance means ACK.
Read exactly the missing header or body bytes, with at most 256 requested
per call. Do not allocate a whole file or large reply in the TSR.

Proposed limits: 180 approximate BIOS ticks for the complete initial
attach, 90 for a subsequent transaction, 18 for cleanup. Check one
absolute elapsed budget across every short transfer, including midnight
wrap at 1800B0h. Set each call timeout to the remaining budget, never
zero. Bound successful progress calls too (2,048 per transaction).
FNSTACK may expire after 32,768 attempts even with ticks frozen.
FF06h permits a bounded continuation of the pending operation only.
FF07h ends that operation. Timed-out connect/close retires the stream,
data timeout requires bounded close. FF09h/FF0Ah fail the session.
Never replay a frame. On a bad connection invalidate the local
generation before cleanup, even if close fails.

**Amendment (owner's ruling, 2026-12-17):** on a data send or
receive, FF07h no longer ends the operation by itself. The
client continues the in-progress byte-stream transfer at the
current cursor — never resending a frame — while the
transaction's absolute tick budget and the 2,048 progress-call
bound remain. Exhausting that budget still ends the operation
with FF07h, and a timed-out connect or close still retires the
stream. FF09h/FF0Ah still fail the session. Basis: on hardware
the standard behaviour completed 1 of 3 sustained 4 MB
transfers (FF07 at wandering offsets, server clean every
time), while the continue behaviour completed 3 of 3 on one
session, rode through a 5.0 s stall, and ran DOOM from the
drive to a completed level.

Use a private stack, interrupts enabled for foreground FNSTACK calls,
no DOS services in handler context. After 540 idle ticks check HEALTH
on the next redirector entry within the same operation deadline. No
timer TX. A failed health check fails that call and all attached letters.
Explicit MAP or RECONNECT establishes a fresh session. Old handles and
searches never cross generations. No implicit write replay after a
lost response. Report the outcome as unknown, including on close.

## 3. Binary grammar

All binary integers unsigned little-endian unless marked signed. A
frame is exactly 16 header bytes followed by length bytes, without
padding. Max body 512 bytes. A 528-byte frame can span three or more
FNSTACK transfers. One outstanding request globally.

| Offset | Width | Field |
|---|---:|---|
| 0 | 2 | ASCII FD |
| 2 | 1 | Version 1 |
| 3 | 1 | Opcode from §4, hexadecimal |
| 4 | 1 | Kind 0 request, 1 success, 2 error |
| 5 | 1 | Mapping ID 1–4, zero for session and attach |
| 6 | 2 | Status zero except error, then §5 code |
| 8 | 4 | Request ID, starts at 1, increments by 1, no wrap |
| 12 | 2 | Body length 0–512 |
| 14 | 1 | Flags: zero in classic mode; bulk amendment bit 0 = MORE, bits 1–7 zero |
| 15 | 1 | Reserved zero |

Reply echoes opcode, mapping ID and request ID. Attach returns its
new ID in the body. Reset numbering only on a fresh authenticated
stream. Discard the previous stream and buffered bytes on reconnect.
Reject wrong IDs, unknown versions, invalid lengths, truncated frames,
reserved bits, trailing fields and impossible reply counts. Close on
framing errors. All errors have empty bodies. Empty read success means
EOF, never denial. No unsolicited frames.

**Bulk transfer amendment (owner-ratified 2026-12-23):** a session may
negotiate multi-frame bulk transfer for DREAD and DWRITE. After the
DRIVE transition and before the first ATTACH, the client may send CAPS
(op 04, session scope, empty body). A success reply carries caps:d;
bit 0 (BULK) means the server accepts bulk sequences this session.
Any other outcome — error reply, close, timeout — means classic mode:
header byte 14 stays zero and every rule below stays off. In bulk mode
byte 14 is Flags (bit 0 = MORE, bits 1–7 zero); byte 15 stays reserved
zero. A bulk DREAD (count 1–32768) is answered by a sequence of success
frames echoing opcode, mapping and request ID: every frame but the
last has MORE set and carries exactly 512 data bytes; the last has
MORE clear and carries the remainder, 0–512 bytes. A short read ends
the sequence early under the same rule, and an empty MORE-clear frame
is EOF exactly as in classic mode. A bulk DWRITE sends its data the
same way — request frames with MORE set but the last — and the server
replies once (written:u, the total committed) after the final frame;
delivered bytes must equal the declared count. An error frame bearing
the sequence's request ID may replace the remainder of a bulk reply at
any point; the client discards the partial transfer and returns that
error, per the §5 read rule. MORE on any other opcode, MORE without
negotiated BULK, a non-final bulk frame that is not exactly 512 data
bytes, or a write sequence whose delivered bytes differ from its
declared count is a framing error and closes the stream. A bulk
sequence is the single outstanding request. Frame bodies never exceed
512 bytes, and no buffer sized by the classic limits changes. DSECTOR
is not bulk-eligible under this amendment. Basis: hardware measurement
2026-12-23 — CD file reads sustained ~19 KB/s (10,308 DREADs, 92% at
the 502-byte cap, ~25 ms per round trip) while the same stack streams
104–126 KB/s for bulk clients; the cap, not the stack, is the ceiling.

## 4. Operations

Notation: b/u/d = 8/16/32 bits. S = u byte count then OEM bytes,
no terminator. P = S with at most 126 bytes, relative to the alias,
backslash-separated. Empty P denotes the root only for stat and
enumeration. DOS resolves relative names against each letter's current
directory. The host independently rejects absolute names, traversal,
device names, embedded NUL, illegal components and link escapes. Only
DFIND's final pattern permits wildcards. Hide invalid 8.3 names and
case-fold collisions, count hidden entries, never invent aliases.
Metadata M = attributes:b, FAT time:u, FAT date:u, size:d using
server-local time at two-second resolution. Empty success is written –.
Handles h:d and cursors c:d are nonzero and scoped to mapping and
session. Offsets are bytes. Reject overflow before touching data.

| Op | Operation | Request | Success |
|---|---|---|---|
| 01 | ATTACH | alias:S | id:b, writable:b, hidden:d, label:S |
| 02 | DETACH | – | – |
| 03 | HEALTH | – | exact 125-byte RC8 200 H1 line including CRLF |
| 04 | CAPS | – | caps:d (bulk amendment, §3) |
| 10 | DOPEN | access:b, P | h, M |
| 11 | DCREATE | access:b, action:b, attr:b, P | h, M, taken:b |
| 12 | DREAD | h, offset:d, count:u | 0..count raw bytes |
| 13 | DWRITE | h, offset:d, count:u, count raw bytes | written:u |
| 14 | DSEEK | h, signed displacement:d from end | absolute position:d |
| 15 | DCLOSE | h, mode:b | – |
| 16 | DSTAT | P | M |
| 17 | DFIND | c, attr:b, pattern:P | c, M, name:S |
| 18 | DMKDIR | P | – |
| 19 | DRMDIR | P | – |
| 1A | DREN | old:P, new:P | – |
| 1B | DDEL | P | – |
| 1C | DATTR | mode:b, attr:b, P | resulting attr:b |
| 1D | DFREE | – | sectors per cluster:u, free clusters:u, bytes per sector:u, total clusters:u |
| 1E | DSECTOR | lba:d, offset:u, count:u | count raw bytes (2048-byte sector slice; Phase 2 CD only) |
| 1F | DCDINFO | – | total_sectors:d, first_track:b, last_track:b, leadout_lba:d, num_tracks:b, tracks:(track_no:b, adr_ctrl:b, start_lba:d)* (Phase 2 CD only) |

**Phase 2 CD amendment (owner-ratified 2026-12-23):**
an alias configured with `"type": "iso"` presents a read-only ISO 9660 image
through the same read-only `D*` verbs (`ATTACH` returns `writable=0`, hidden
non-8.3 count, and the full stripped 32-byte ISO Primary Volume Descriptor
volume identifier as `label`, falling back to the alias if blank; mutations
return `ERR_WRITE_PROTECTED`). `DSECTOR` (`0x1E`, authorized by `SPEC §6.2`)
reads `1..502` raw bytes at `offset` within 2048-byte sector `lba`
(`offset + count <= 2048`, out-of-range `lba` returns `ERR_SEEK`). `DCDINFO`
(`0x1F`, new opcode supplying `SPEC §6.2` disc geometry and TOC
metadata) returns total sectors, first/last track, lead-out LBA, and per-track
`(track_no, adr_ctrl, start_lba)` entries (Mode 1 data track `adr_ctrl=0x14`,
`start_lba=0` for data-only ISOs; extensible to multi-track CUE/BIN in Phase 3).
Both verbs return `ERR_INVALID` on non-CD mappings.

HEALTH uses mapping 0. Validate exactly 13 eight-digit uppercase hex
words with RC8 bounds. Fields in order are offers, rx, tx, arp, drops, full,
peak, nested, txerr, retx, badseq, stackfree and lease_ticks.
The first nine and stackfree fit u16, peak <= 16 and lease_ticks
<= 777600. retx and badseq fit u32. Proposed host convention: count received and transmitted application frames
in rx and tx modulo 65536, sampled before the HEALTH reply. Report zero
for unavailable driver, TCP, stack and lease measurements. Zero in these
fields makes no claim about link quality. A denied check is not a healthy response.

Alias is 1–8 uppercase ASCII letters/digits, label is the alias.
Effective write permission is the intersection of the role ceiling and
workspace mode. Never infer write permission from a role name alone.
Proposed ceiling for the four tested management roles: only publisher
may mutate. Reader, operator and admin are read-only in drive mode.
Require an explicit grant for each alias. Reject an unknown role or
ungranted alias. RC8 management rights grant no drive access by themselves.
Use the selected profile's credential, never the plain transfer key as
a fallback. The hardware trial confirmed separate channels.
Repeat enforcement on every mutation, including truncation. Apply
Owner root exclusions and audit attach, detach and writes. STATUS can
use the last attachment's hidden count, explicitly a snapshot.

Access 0 read, 1 write, 2 read/write. DCREATE action uses DOS extended
open bits: low nibble 0 fail, 1 open, 2 truncate if present, high
nibble 0 fail or 1 create if absent. Reject other bits and impossible
actions. Taken 1 opened, 2 created, 3 replaced. DREAD count 1–502.
DWRITE count 0–502. In bulk mode (bulk amendment, §3) DREAD count is
1–32768 and a nonzero DWRITE count is 1–32768; a zero-count DWRITE
keeps its classic meaning and never carries MORE. Zero means set length to offset, including extension
with zeroes. A nonzero short write returns its actual committed prefix.
No-progress disk full returns an error. Each chunk is independent.
After earlier completed chunks report only confirmed progress. Retry
of uncertain bytes is never automatic. DCLOSE mode 0 closes, 1 flushes
without invalidating the handle. DATTR 0 gets with attr zero, 1 sets.
DSEEK does not change a server cursor. Caller maintains SFT position.
DFIND first uses cursor zero and returns one entry per success. Next supplies the returned cursor with
zero attr and empty pattern. Four cursors per letter, evict least
recently used. DFREE reports values clamped by the server against the
negotiated DOS limits. Require free <= total and nonzero sector geometry.

## 5. DOS boundary

Reference: [pinned mirror](https://github.com/kevsthabest/dynabook-freedos/blob/12275ce/KERNEL.SYS),
Git blob e5787acc884610f4b0c91e7e9db54937d7bdf5e6, 71,897 bytes.
Embedded banner identifies build 2046, OEM FDh, compiled 2026-11-22.
The revision-46 reference tree's hdr/network.h, kernel/dosfns.c,
kernel/proto.h and kernel/int2f.asm inform this table. The pinned
binary at file offset 14453 contains the carry/read-write wrapper
signature F9 CD 2F 72 04 31 D2 EB C0 F7 D8 99. This is not verification
of every SDA, SFT, stack or CDS offset. Those require a kernel probe.

| AX hex | Proposed routing |
|---|---|
| 1100 | Installation check, chain unowned requests |
| 1101 / 1103 / 1105 | DRMDIR / DMKDIR / DSTAT directory before local chdir |
| 1106 / 1107 | DCLOSE close on last reference / flush only |
| 1108 / 1109 | DREAD / DWRITE, success CF clear and CX count |
| 110A / 110B | Local advisory success. Reference kernel also passes unlock through 110A's parameter block |
| 110C | DFREE, AL sectors/cluster, AH=0 on build 2046, BX total clusters, CX bytes/sector, DX free clusters |
| 110E / 110F | DATTR **set** / **get** respectively |
| 1111 / 1113 | DREN / DDEL, reject cross-letter rename locally |
| 1116 / 1117 / 112E | DOPEN / DCREATE / extended open with action and taken |
| 111B / 111C | DFIND first / next, local volume label from attach |
| 111D / 1120 / 1122 | Close all / flush all / process end, scope by owner and references |
| 1121 / 1123 | DSEEK end relative / local canonicalization for owned paths |
| 11A3 | DFREE, AX:BX total sectors, CX:DX free sectors, SI bytes/sector. Booted 2046 fixture passed |

See [offline prerequisite checks](docs/prerequisite-checks.md) for
the pinned wrapper results. In particular, 110Fh returns attributes
in AX and does not initialize DI as an SFT offset.

For 1108h/1109h use the current DTA as the transfer buffer. Advance
the SFT position by the confirmed byte count on success, including
short transfers. Leave it unchanged on error. The tested kernel
restores the DTA but does not advance the position for us.

On build 2046 a failed 11A3h falls back to 110Ch and consumes all
of AX as sectors per cluster. A media byte of F8h turns 8 into
63496 here. Keep the high byte clear. The booted 1Ch query returned
media byte zero. Check application compatibility before sign-off.

Error status is a positive DOS code in hex. Set CF and AX, never
return the reference kernel's internal negative value directly.

| Status | Meaning |
|---|---|
| 02 / 03 | Missing file / path |
| 04 / 05 / 06 | Handle exhaustion / denied path or policy / stale handle |
| 10 / 11 / 12 | Current directory / different device / exhausted or evicted search |
| 13 / 15 | Write-protected workspace or key / session unavailable |
| 19 / 1D / 1E / 1F | Seek error / write fault / read fault / general failure |
| 50 / 57 / 70 | Already exists / invalid parameter / disk full |

Ordinary errors return directly. For critical failures let DOS own
INT 24h if invoked. The redirector never calls it directly. The booted
2046 probe passed a short write and propagated 02h, 13h, 15h and 70h
through INT 21h without INT 24h. Retry remains unverified. A failed session stays failed until explicit reattachment.

### Error and retry rules

The status field carries a DOS number, never an ASCII transfer reply.
Use 12h (18 decimal) for exhausted or evicted searches and 70h
(112 decimal) for disk full with no progress. Unknown host failures
map to 1Fh. Hide unrepresentable directory entries before enumeration.
A policy-blocked path returns 05h. An otherwise valid mutation refused
by a read-only mapping returns 13h.

If the transport dies, return 15h locally on the failing call unless
earlier chunks require a short count. Fail further file calls with
15h until explicit reattachment.

**Amendment (owner's ruling, 2026-12-17):** the short-count
exception above no longer applies to reads. A read chunk that
fails — transport death or a server error reply — ends the read
with the error (15h for transport death), even when earlier
chunks of the same call landed. A short count on a read now
means exactly one thing: the server's reply was genuinely short,
i.e. end of file. Reason, from the hardware qualification: DOS
callers cannot distinguish a short read from EOF, and after a
transport failure the session is dead and its handles invalid,
so a confirmed prefix can never be followed up — returning it
as success only manufactures a false EOF (XCOPY filed a
1,295,340-byte prefix of a 4,196,020-byte file as a complete
copy). Writes keep the confirmed-prefix rule: a committed write
prefix is real, followable state, and short write counts are
the conventional disk-full signal. After reattachment old handles return
06h and old searches return 12h. Neither a DOS Retry nor a new connection
authorizes replay of an unacknowledged mutation. A new application call
is a separate request. A lost close or write reply proves no outcome.

## 6. Joint review and scope

The skeleton's framing and transport questions are addressed in §§1–3.
For Phase 1, use one outstanding request, 32-bit byte offsets, an
explicit end-relative DSEEK and two DCLOSE modes. The volume label
comes from ATTACH. FAT timestamps and DOS attributes are the only
metadata representation. The offline check covers byte examples and
pairing. It does not demonstrate interoperability with a host.

Review the following together before signing.


- Confirm the drive-specific endpoint, greeting and binary transition,
  the proposed role ceiling, and HEALTH counter sources. The reviewed
  kits have no existing multi-letter binary drive framing to adopt.
- Confirm supported OEM case tables and per-version geometry clamps.
  Build 2046 guest evidence covers extended open action 1, disk-space
  conversion and selected errors. Keep create/replace, media-byte
  compatibility and INT 24h Retry on the integration test list.
- Reserve MSCDEX, TOC encoding, DSECTOR addressing and 2048-byte sector
  chunking for Phase 2. Phase 3 UDP audio must resolve coexistence with
  FNIPX before concurrent operation is promised. No CD or audio opcode
  is assigned here.

Both seats must record agreement on the same document revision in
their respective handoffs. A change to the proposed bytes or semantics
requires renewed review. Neither the hardware PASS nor this reconciliation
constitutes signature.

| Reviewer | Status |
|---|---|
| FNDRIVE | Pending |
| FerricNet | Pending |
