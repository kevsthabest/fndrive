# Offline prerequisite evidence, 2026-12-16

Run from the repository root with Python 3.12 and Unicorn 2.1.4.
Supply local copies of the two inputs. Both scripts check SHA-256
before emulation and require assertions enabled.

```text
python tests/rc8_roles.py PATH_TO_FNMGMT.COM
python tests/kernel_wrapper.py PATH_TO_KERNEL.SYS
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
