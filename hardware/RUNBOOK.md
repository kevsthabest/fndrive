# FNDRIVE Phase 1 — controlled hardware qualification runbook

Candidate: commit 37be5aa, FNDRIVE.COM 14,261 bytes,
SHA-256 74860e6d371ced9d2863461e41fb1d2c70914b61d7537aec7ffcf6832cbcc5da
(rebuilt byte-identical from the branch tip before writing this).

Scope guardrails: no permanent boot-profile changes, no AUTOEXEC or
CONFIG.SYS edits, no merge to main. Everything loads by hand at the
Option 6 console from a staging folder. The machine is left in its
found state when the run ends.

## Staging (AGENTD boot, before the qualification boot)

Stage into a fresh `C:\FNDRIVE\` on the DynaBook, hash-verified on
arrival, via AGENTD in its own boot (AGENTD and Option 6 never share
a boot — packet-driver ownership):

- `FNDRIVE.COM` (hash above)
- `FNDRIVE.CFG` — from `hardware/FNDRIVE.CFG` in this repo, with the
  DynaBook's current DHCP address for LAZYDOG substituted if it has
  moved from 192.168.2.148.
- `KEY.TXT` — the RC8 publisher profile's key, copied on LAZYDOG
  from the profile folder into the staging transfer. The value never
  enters this repo, a log, or a chat.
- The two batch files from `hardware/` (FILEOPS.BAT, DOOMN.BAT).
  Step 1's memory readings are taken by hand at the console;
  S6CHECK /M does not script usefully.
- FNSTACK's FNUPPER build and FNIPX.COM must already be on the
  machine from their own stages; verify presence and hashes against
  their Handoffs, do not restage them from here.
- A `C:\FNDTEST\` fixture tree for step 2's comparisons: HELLO.TXT,
  BIG.BIN (the guest stage's 5,000-byte pattern file), a ~600 KB
  BIG600.BIN, SMALL.TXT, FD.TXT, and a TREE\ subtree — originals
  stay on C:, copies move over the wire.

Server side (LAZYDOG): clone of this repo at 37be5aa, run
`server/drive_server.py` with `hardware/workspaces.hardware.json`
(adjust the two workspace paths). GAMES points at a folder holding
the DOOM build and the file-ops test files; FREEDOS at a read-only
folder. The config's `allow` list takes exact IPs: put the address
the DynaBook actually leased in this boot (192.168.2.202 at RC8
verification time; check, don't assume). The `profiles/*.key` files
hold each role's 32-hex key; publisher's must match the KEY.TXT
staged on the DynaBook. DOOM build choice: use the eXoDOS
registered 1.9 build for both the DOOM-from-N: step and the
combined IPX step, so the WAD matches the DOSBox side — the
DynaBook's shareware build will not pair for netplay (FNIPX stage
finding, 2026-12-16). Confirm LAZYDOG:18023 is free before starting
the server; the CFG and the server config must agree on the port.

## Step 1 — memory baseline (closes the three-resident acceptance)

At the Option 6 console, `S6CHECK /M` after each line, record the
largest free conventional block:

1. Clean Option 6 boot (expected baseline ≈ 611 KiB).
2. `LH FNUBENCH.COM` from `C:\FNTEST\` — the FNUPPER build's binary
   name on the machine (19,893 bytes, staged by the FNSTACK seat).
   Plain `LH FNSTACK.COM` is known not to install (ATHPKT linear
   checks); FNUPPER is the FNSTACK 0.5c preferred Option 6 build.
3. `LH FNIPX.COM` with its usual relay parameters.
4. `LH FNDRIVE.COM LOAD` from `C:\FNDRIVE\`.

Pass: all three resident together, FNDRIVE's conventional delta
consistent with its 9,569-byte resident image plus the FNUPPER I/O
block, and enough conventional memory left for DOOM (≥ 550 KiB
largest block is comfortable; DOOM needs ~430 KiB).

## Step 2 — file operations

Run `FILEOPS.BAT` (DIR, TYPE, COPY both directions, XCOPY of the
test tree, EDIT create-and-save), then byte-verify: FC the DOS-side
copies against the C: originals, and hash-compare the LAZYDOG-side
copies of everything DOS wrote. Pass: zero mismatches, no hangs,
XCOPY of the 5,000-byte and ~600 KB test files included so the
502-byte chunking runs at length.

## Step 3 — live synchronization

With N: mapped, create/rename/delete files in the GAMES workspace
from Windows. In DOS: DIR shows each change with no remap and no
reboot. Pass: all three change kinds visible on the next DIR
(listings are resolved per request server-side; only the ATTACH
hidden count is a snapshot).

## Step 4 — DOOM from N:

`DOOMN.BAT`: PWRCTL THROTTLE 0 first (standing Option 6 rule), then
`N:` / `CD \DOOM` / `DOOM.EXE`. Pass: title screen, demo loop
playing, a level startable, sound per the Option 6 audio stack.
Nothing of DOOM is copied to C: — executable and WAD stream over
Wi-Fi.

## Step 5 — failure drills

- Server interruption: start TYPE of the ~600 KB file, stop the
  server on LAZYDOG mid-read. Expect a DOS error (never a hang);
  letters stay failed after the server returns until
  `FNDRIVE RECONNECT`, then operations resume.
- Wi-Fi loss: drop the link (FNWIFI stop on a second console pass
  or AP power), expect the same failed-until-RECONNECT behaviour.
- Read-only enforcement: `FNDRIVE UNMAP P` is not needed — P: is a
  read-mode workspace; attempt COPY onto P: and a create on P:,
  expect DOS write-protect (13h) errors, and confirm the LAZYDOG
  folder is untouched. Then repeat the mutation attempt with a
  reader-role KEY.TXT variant staged as a second CFG to prove the
  role ceiling, not just the workspace mode.

## Step 6 — combined qualification

With all three residents loaded (Step 1 state) and DOOM on N:,
run the FNIPX DOOM netplay pairing against DOSBox on LAZYDOG
(matching registered WADs, per staging note). Pass: DOOM loaded
from the network drive and netplay up at the same time. Known open
risk carried in from FNIPX: the INT 1Ch deferred-path freeze —
FNIPXNP.COM (no-callback pump build) is the staged diagnostic if a
freeze with that signature appears; do not use FNIPXNC.COM.

## Record

Fill the results table (per-step PASS/FAIL, S6CHECK numbers, COM
hash as staged, server commit) into Handoff.md on this branch.
CP850 country-table folding and INT 24h retry behaviour stay
documented as open; neither blocks this qualification.
