# Offline prerequisite evidence, 2026-12-16

Run from the repository root with Python 3.12 and Unicorn 2.1.4.
Supply local copies of the two inputs. Both kernel scripts and the role script check SHA-256
before emulation and require assertions enabled.

```text
python tests/rc8_roles.py PATH_TO_FNMGMT.COM
python tests/kernel_wrapper.py PATH_TO_KERNEL.SYS
python tests/kernel_callers.py PATH_TO_KERNEL.SYS
python tests/wire_review.py -v
```

## FerricNet RC8 management

FNMGMT.COM SHA-256 `1aeae1e4b91175c3012269a102bd89c726161bfcf52cdcb814405044d4cd338e`

Each role started a fresh copy of the RC8 program under emulation.
DOS services, credentials, filesystem and packet driver were fixtures.
All four authenticated, returned the expected ROLE and PWD (C:\TEST),
and produced an H1 HEALTH reply of the expected length. This check
covers the header and length only.

| Role | MKDIR SAMPLE | Simulated DOS directories created |
|---|---|---|
| reader | 550 Denied | 0 |
| publisher | 200 Created | 1 |
| operator | 550 Denied | 0 |
| admin | 550 Denied | 0 |

Do not infer a write hierarchy from role names. This test covers one
operation on the DOS listener. The LAZYDOG drive service still needs
an explicit mapping of roles to allowed operations and workspace modes.
Live RC8 management verification remains open.

## FreeDOS build 2046

dynabook-freedos 12275ce KERNEL.SYS SHA-256
`abb91e548200f8d58ab91fd5f3c0edb94f5c631dba128f6fcd269d4eb1696237`

The harness executes the pinned network_redirector_mx wrapper at
file offset 37F8h with a synthetic INT 2Fh responder. It checks stack
cleanup, saved registers and results. The revision 46 kernel source
in dosfns.c supplies the interpretation of the disk-space fields.

| Call | Observed wrapper behavior |
|---|---|
| 1108h / 1109h | CX holds the request. Zero, short and full successful counts return in DX:AX. Carry with positive AX becomes a negative signed result. |
| 110Ah | BL distinguishes lock (0) from unlock (1), CX is one and DX is the parameter offset. |
| 110Fh | AX returns the attributes. This path skips DI initialization, so ES:DI cannot be assumed to point at an SFT. |
| 1121h | Signed displacement arrives in CX:DX and the result returns in DX:AX. |
| 112Eh | Successful CX actions 1, 2 and 3 reach the caller in AX. Error 50h becomes FFB0h in AX. |
| 110Ch / 11A3h | The wrapper copies AX, BX, CX, DX and SI in order. On failure it returns FFFFh and leaves the test buffer untouched. |

For the draft DFREE tuple (8 sectors per cluster, 30000 free clusters,
512 bytes per sector, 50000 total clusters), 110Ch needs AL=8,
BX=50000, CX=512 and DX=30000. AH is the media byte, zero in this
fixture. For 11A3h the same geometry gives 400000 total sectors
in AX:BX, 240000 available sectors in CX:DX and SI=512. The test
converts the draft tuple and checks the resulting buffer against
independent literal values. It exercises both high words.

All wrapper groups and four wire fixtures passed. Still verify the
SDA, SFT and CDS layouts, DOS version handling, real INT 21h calls,
partial writes and INT 24h retry behavior in a booted guest. Neither
harness installs FNDRIVE or establishes joint wire approval.

## Build 2046 caller tests, 2026-12-16

The caller harness runs selected KERNEL.SYS machine code with synthetic
DOS data and INT 2Fh responses. Addresses below are hexadecimal. File
offsets identify test entry points only. The SDA base at DS:0320 in
this fixture follows kernel.asm and the observed data references.
Obtain the actual SDA from INT 21h AX=5D06h during initialization.

| Entry | Cases | Observations |
|---|---:|---|
| 4A82 | 10 | Read and write each exercised zero request, zero result, short count, full count and error 15h. |
| 4F78 | 10 | Open actions 01, 02, 10, 11 and 12 with initial reference counts 0 and 2. |
| 54B6 | 3 | Extended geometry, legacy fallback and fallback with a nonzero media byte. |

**Transfers.** The SFT chain pointer at DS:002A led to the second
entry after a six-byte header with stride 3Bh. The fixture supplied
a live reference at +00, mode at +02, network flag 8000h at +05
and a 32-bit position at +15. On entry to INT 2Fh, ES:DI and
SDA+27E pointed to this SFT. SDA+2AE held the original position.
SDA+0C pointed at the transfer buffer and returned to its previous
value after success and failure. With a passive responder, the SFT
position never advanced, even on a full transfer.

**Extended open.** At 112Eh, SDA+2DD, +2DF and +2E1 held action,
attribute and mode words. With CX=1 on success the caller promoted
a zero reference count to one and left two unchanged. This test starts
after path resolution and does not exercise creation or replacement.

**Disk space.** Network bit 8000h at CDS+43 selected 11A3h. The
result buffer held 1 sector/cluster, 512 bytes/sector, 240000 free
and 400000 total clusters. On carry the kernel requested 110Ch.
With AH=0 it stored 8, 512, 30000 and 50000, preserving capacity.
With AH=F8h it stored F808h (63496) sectors/cluster. The fallback
copies AX in full, consistent with dosfns.c. Keep AH zero on this
target and check legacy media queries in a guest.

These tests stop at the transfer return or the open/geometry join
points. Full INT 21h dispatch, INT 24h, boot-time pointers, path
handling and installation remain unverified.

## Booted FreeDOS 2046 probe, 2026-12-16

[Captured interrupt trace](../tests/evidence/guest-2046.txt)

```text
python tests/guest_probe.py PATH_TO_KERNEL.SYS PATH_TO_FERRIC-DOS-PXE.IMG
```

Python 3.12 and Unicorn 2.1.4. Use the pinned kernel above. Only
the first sector of ferric-dos-pxe.img is read, SHA-256
`da658ac4655224c058a75dbd9b810816ae617a6e4dccbb4c04f8e4836dd9cfa1`.
No input files are modified. The script constructs a blank FAT12
floppy in memory with that boot sector, KERNEL.SYS, CONFIG.SYS,
a six-byte test shell and a local file. Execution starts at 7C00h.
The BIOS is simulated. The shell issues actual INT 21h instructions.
A Python fixture supplies INT 2Fh responses for a synthetic N: after
the local A: control. No FNDRIVE TSR, FNSTACK or host service runs.

| Check | Observed result |
|---|---|
| 5D06h and 52h | Discovered the SDA and List of Lists. Checked current PSP, LASTDRIVE=Z and an unused N: entry at CDS stride 88. Addresses in the trace apply only to this run. |
| Local control | Opened, read all 12 known bytes and closed A:\CHECK.TXT. |
| 36h and 1Ch | 8 sectors per cluster, 512 bytes per sector, 50000 clusters. The legacy media byte was zero. |
| 7303h | 11A3h success and 110Ch fallback both represented 400000 sectors total and 240000 free. |
| 3Dh, 3Fh, 42h, 40h | Short read of 7, current position 7, EOF, then a short write of 3 out of 7. The fixture updated the SFT position. |
| 6C00h and 3Eh | Extended open returned action 1. Closing released the reference. |
| Failure paths | Read 15h, write 13h and 70h, open 02h returned carry and the exact error to the application. Transfer errors preserved position 10 and restored the DTA. |

The responder declined 1123h so DOS canonicalized the test path.
No software INT 24h occurred for these four responses. This does
not establish critical-error retry behavior. Real network I/O,
an installed redirector, other DOS versions and application
compatibility with media byte zero remain untested.

## RC8 management on booted FreeDOS 2046

[Four-boot trace](../tests/evidence/rc8-guest-2046.txt)

```text
python tests/rc8_guest.py PATH_TO_KERNEL.SYS PATH_TO_FERRIC-DOS-PXE.IMG PATH_TO_FNMGMT.COM
```

Use the three pinned inputs above with Python 3.12 and Unicorn 2.1.4.
Each role gets a clean FAT12 floppy and a disposable, partitioned
C: drive. The shell selects C: and uses DOS EXEC to launch the
unmodified management binary from A: with C:\FNETRC8\LEASE.CFG.
RC8 requires the C: default drive and C:\FNETRC8\DATA. The guest
reads the profile from C:\FNETRC8 and selects C:\TEST. The previous
DOS stub stripped directories, so it could not check these details.

Each run reached READY, accepted the synthetic test login, returned
the expected ROLE and PWD and produced 13 eight-digit hexadecimal
HEALTH fields. The test checks their format only. The packet driver,
Ethernet peer, BIOS and launcher are fixtures. DOS file calls run
inside FreeDOS. The test records directory requests and separately
checks the resulting FAT12 directory entries.

| Role | MKDIR SAMPLE | C:\TEST after the request |
|---|---|---|
| reader | 550 Denied | empty |
| publisher | 200 Created | SAMPLE directory present |
| operator | 550 Denied | empty |
| admin | 550 Denied | empty |

Only this one directory operation was tested. No shell commands,
host network, real credentials or physical media were used. This
does not close FerricNet's live management qualification or define
rights for future drive verbs. After extracting the shared BIOS
fixture, guest_probe.py reproduced the prior interrupt trace exactly.

## RC8 FNWIFI to FNMGMT in one boot

[Eight paired runs](../tests/evidence/rc8-relaunch-2046.txt)

```text
python tests/rc8_guest.py KERNEL.SYS FERRIC-DOS-PXE.IMG FNMGMT.COM FNWIFI.COM
```

Use the inputs above plus FNWIFI.COM SHA-256
`6d08e9fa8f6726196b4b05d3c724a7527bafe669f7ea3602d57f88e80fab8082`.
Omit the final argument for the direct management control.

Each boot launches FNWIFI by DOS EXEC, authenticates with a synthetic
transfer profile, requests HEALTH and injects Escape through the BIOS
keyboard fixture. The harness requires STOPPED, both packet handles
released, successful EXEC and a normal zero DOS child status. It then
runs FNMGMT in the same DOS instance with a distinct synthetic management
profile. It checks new packet registrations, the role and directory
tests above, and the same shutdown conditions. The guest retains DOS
memory and disk state between programs. The harness discards Unicorn
translations before DOS reuses the program segment.

| FNWIFI profile | FNWIFI HEALTH | Subsequent FNMGMT result |
|---|---|---|
| No FNJOBS.CFG | 550 Denied after successful authentication | 4/4 roles passed |
| FNJOBS.CFG containing DIAG | 200 H1 with 13 hex fields | 4/4 roles passed |

The four direct controls passed too. Across these 12 boots, all 20
program exits passed the release and status checks. HEALTH denial on
the first transfer profile is expected. It does not indicate a launch
failure. This result is specific to the pinned RC8 images.

The guest uses a simulated packet driver and a static test lease.
It does not execute MGMT.BAT, invoke ATHPKT, or model radio timing.
For physical qualification record the direct and post-FNWIFI outcomes
separately. Note the active profile, READY, role, root, HEALTH result,
STOPPED, and any TX or guard event. Keep keys and private profiles out
of the report. No physical qualification is claimed here.

## FreeCOM 0.86 batch startup, 2026-12-17

[Guest trace](../tests/evidence/rc8-freecom-2046.txt)

```text
python tests/rc8_batch.py KERNEL.SYS FERRIC-DOS-PXE.IMG RC8_FERRIC_NET_DIR
```

Use the pinned kernel and PXE image from the boot probe. The kit
directory contains dos/FNWIFI.COM, dos/FNMGMT.COM and the two BATs
under wifi. The script pins both COMs as above and checks these inputs
by SHA-256 before boot.

| Input | SHA-256 |
|---|---|
| COMMAND.COM, 85684 bytes at image offset 89088 | fc74a98b51fc10119ea2e52554915d6a405eebdb58f44b03109b952f10835c21 |
| START.BAT | 1cf07131c276ce13713b3b0ef67b66bfec41ed5137a9a5027848628477996c1c |
| MGMT.BAT | 1f8d5e8c910434aed1a038e6d5ab5f8a80e8dc90cc1f2d8019d602bd5f239a07 |

FreeCOM executes an in-memory AUTOEXEC.BAT on A: with MTCPCFG set
to C:\FNETRC8\LEASE.CFG. It calls the stock batch files on C:.
A marker COM signals each return to AUTOEXEC. The test checks the
actual EXEC parameter block for exactly one leading space and the
lease path, with no trailing bytes. The harness flushes Unicorn's
translated instruction cache at EXEC boundaries because the BIOS
fixture writes over previously executed memory when DOS reuses a
child segment. The DOS instance persists through each pair.

- Four direct MGMT launches and four START then MGMT sequences
  passed, one per role in each group. FNWIFI used DIAG. Both
  services reached READY and released their two packet handles on
  Escape. Their batch files printed the expected success messages.
- Only publisher created SAMPLE. The test verifies the FAT12 result
  separately from the server reply.
- A ninth boot provided ATHPKT exit status 1. Each batch file printed
  its stop message. Neither service was executed.
- The earlier direct EXEC, role, kernel and wire suites also passed.
  The original boot probe trace matched byte for byte after LF normalization.

The five-byte ATHPKT stand-in returns a controlled status. The INT 60h
packet driver and network peer remain simulated. The test covers the
static lease launch path only. It does not exercise DHCP, the actual
ATHPKT status utility, hardware callbacks or the DynaBook profile.
The earlier startup failure did not reproduce under these conditions.

## RC8 management DHCP in FreeCOM, 2026-12-17

[Guest results](../tests/evidence/rc8-dhcp-2046.txt)

```text
python tests/rc8_dhcp.py KERNEL.SYS FERRIC-DOS-PXE.IMG RC8_FERRIC_NET_DIR
```

Use the same inputs as the static FreeCOM trial, plus dos/FNLEASE.COM
SHA-256 `29ac072a90adf475d7c68c79bc4daa44302b607a058b098f1ecd0de8535099ee`.
The guest has neither MTCPCFG nor LEASE.CFG. The fixture answers
DISCOVER and REQUEST in memory with an OFFER and ACK on the test
subnet. No packets leave the emulator. Each normal boot checks
that FNLEASE relinquishes the packet handles and leaves a nonempty
FNLEASE.DAT before FNMGMT executes with the /DHCP tail. FNMGMT
must consume that file before READY and release both handles on exit.

All four roles passed the stock batch path, including the authenticated
checks and MKDIR policy. A separate boot with an existing FNLEASE.DAT
stopped before either executable ran and preserved its contents.

### Missing helper finding for FerricNet

With FNLEASE.COM deliberately omitted, FreeCOM 0.86 printed a bad
command message, then executed FNMGMT.COM despite the batch file's
ERRORLEVEL check. FNMGMT refused startup and released the handles.
This case never reached READY. It does not explain a failure after READY.

Proposed FerricNet change inside MGMT.BAT after the DHCP label,
immediately before the existing FNLEASE.DAT check.

```bat
IF NOT EXIST FNLEASE.COM GOTO FAIL
```

Two guest-only trials added that line in memory. The missing-helper
case went to FAIL before either executable ran. The complete reader
profile still reached READY and shut down normally. No release files
were edited. The real ATHPKT driver, access point and live management
qualification remain outside these tests.
