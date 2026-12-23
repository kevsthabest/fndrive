#!/usr/bin/env python3
"""Full register-preservation sweep for the bulk read/write engines.

WHY: the EDX-only guard (test_register_preservation.py) proved the
original bulk read engine zeroed EDX bits 31-16, and the size-neutral
diagnostic build (554c336) fixed exactly that. On hardware the
diagnostic still crashed the test game on its first launch, in a
session the server audit shows was reads-only (102 DREADs, zero
writes) — so either another register leaks somewhere in the bulk
path, or the crash cause is not register damage at all. This sweep
is the findings pass that discriminates those: it seeds EVERY
general-purpose 32-bit register with a distinctive sentinel whose
upper half is nonzero, runs bulk-sized reads and writes, and
compares the full 32 bits afterwards, across three builds:

  bulk    52f2bbe  b838c27d...  the original bulk client
  diag    554c336  7b9e47a3...  EDX-preserving diagnostic
  classic 738574b  39964937...  pre-bulk control

The handler's outer frame preserves EAX in full via a memory slot
but the other registers only via PUSHA/POPA (16-bit), so any engine
that writes a 32-bit register leaks the damage to the caller. The
legitimate return channels are: CX low half = bytes transferred,
AX low half = return slot, CF = success/failure. Everything else —
including every upper half — must come back bit-identical.

Segment registers and SS:ESP are excluded: the harness's call stub
owns them (CS/DS/SS = game segment, ES:DI = SFT pointer in), exactly
as a DOS caller's INT instruction owns the stack frame. EFLAGS is
checked for the direction flag, which the private-status test
already proved this redirector preserves (a caller may rely on DF
across a DOS call); CF is asserted clear as the success signal.

The three binaries are rebuilt from their commits with the pinned
NASM (2.16.03 — a different assembler produces different bytes and
the hash assert below will say so) so the sweep always measures the
exact builds named above, not whatever FNDRIVE.COM is lying around.
"""
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest
from unicorn.x86_const import (
    UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
    UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP, UC_X86_REG_EFLAGS,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_fndrive as tf  # noqa: F401  (fixtures + helpers)
from test_fndrive import (  # noqa: F401
    Dos, workspace, lin, set_sda_name, reset_sft, SFT_SEG, DTA_SEG,
)
from test_bulk_regression import PATTERN

BUILDS = {
    "bulk": ("52f2bbe",
             "b838c27daddf5fa282747fdf72e58f8f77cd01396ee96a3dde6d001cc8875283"),
    "diag": ("554c336",
             "7b9e47a3f346cbe21033aa16547ff6797297ef6e59e8898821802963e4ce7342"),
    "classic": ("738574b",
                "3996493719f91592a8867babeb563ac831256a0fb98b5ee9f0a0cdcfa20075e1"),
}

REG32 = {"EAX": UC_X86_REG_EAX, "EBX": UC_X86_REG_EBX,
         "ECX": UC_X86_REG_ECX, "EDX": UC_X86_REG_EDX,
         "ESI": UC_X86_REG_ESI, "EDI": UC_X86_REG_EDI,
         "EBP": UC_X86_REG_EBP}


def _seed(dos, fn, count):
    """Distinctive sentinels; low halves carry the call's own inputs
    where the setup legitimately writes them (AX = function,
    CX = count, DI = SFT offset 0)."""
    seeds = {
        "EAX": 0x5A5A0000 | fn,
        "EBX": 0xBBBB1357,
        "ECX": 0xFACE0000 | count,
        "EDX": 0xDEAD006C,
        "ESI": 0x51512468,
        "EDI": 0xD1D10000,
        "EBP": 0xEB0B2468,
    }
    for name, value in seeds.items():
        dos.uc.reg_write(REG32[name], value)
    flags = dos.uc.reg_read(UC_X86_REG_EFLAGS)
    dos.uc.reg_write(UC_X86_REG_EFLAGS, flags | 0x400)   # DF set
    return seeds


def _check(dos, seeds, count):
    """Return (row, findings). Row records every register's fate;
    findings lists only what the contract does not allow."""
    row, findings = {}, []
    for name, seed in seeds.items():
        got = dos.uc.reg_read(REG32[name])
        row[name] = got
        if name == "EAX":
            # Low half is a legitimate return slot; the upper half
            # is not — the handler restores EAX from a memory slot
            # precisely so the full register survives.
            if got >> 16 != seed >> 16:
                findings.append(
                    f"EAX upper: seeded {seed:08X} got {got:08X}")
        elif name == "ECX":
            if got != (0xFACE0000 | count):
                findings.append(
                    f"ECX: seeded {seed:08X} got {got:08X} "
                    f"(expected FACE{count:04X})")
        elif got != seed:
            findings.append(f"{name}: seeded {seed:08X} got {got:08X}")
    flags = dos.uc.reg_read(UC_X86_REG_EFLAGS)
    row["EFLAGS"] = flags
    if flags & 1:
        findings.append("CF set on a successful call")
    if not flags & 0x400:
        findings.append(f"DF cleared: EFLAGS {flags:08X}")
    return row, findings


def _record(build, op, count, row, findings):
    out = os.environ.get("SWEEP_OUT")
    if out:
        with open(out, "a", encoding="ascii") as fh:
            fh.write(json.dumps({
                "build": build, "op": op, "count": count,
                "regs": {k: f"{v:08X}" for k, v in row.items()},
                "findings": findings}) + "\n")
    print(f"SWEEP {build} {op} {count}: "
          + " ".join(f"{k}={v:08X}" for k, v in row.items())
          + (" | CLEAN" if not findings else " | " + "; ".join(findings)))


@pytest.fixture(scope="module")
def built_coms(tmp_path_factory):
    if shutil.which("nasm") is None or shutil.which("git") is None:
        pytest.skip("pinned nasm and git are required to rebuild "
                    "the three sweep binaries from their commits")
    base = tmp_path_factory.mktemp("sweep-builds")
    coms = {}
    for name, (commit, want_hash) in BUILDS.items():
        asm = subprocess.run(
            ["git", "show", f"{commit}:src/fndrive.asm"],
            cwd=tf.ROOT, capture_output=True, check=True).stdout
        src = base / f"{name}.asm"
        src.write_bytes(asm)
        out = base / f"{name}.COM"
        subprocess.run(["nasm", "-f", "bin", "-o", str(out), str(src)],
                       check=True, capture_output=True)
        digest = hashlib.sha256(out.read_bytes()).hexdigest()
        assert digest == want_hash, (
            f"{name} build from {commit} hashes {digest}, expected "
            f"{want_hash} — wrong assembler or source drift")
        coms[name] = out
    return coms


@pytest.fixture()
def booted_build(request, workspace, built_coms, monkeypatch):
    monkeypatch.setattr(tf, "COM", built_coms[request.param])
    server = tf.start_server(workspace)
    dos = Dos(server.port, tf.cfg_files(server.port))
    dos.run_program(tf.TSR_SEG, " LOAD")
    assert dos.tsr_paragraphs is not None, "LOAD did not go resident"
    yield dos, server, workspace, request.param
    server.stop()


@pytest.mark.parametrize("booted_build", list(BUILDS), indirect=True)
@pytest.mark.parametrize("count", [503, 8192, 32768])
def test_sweep_read(booted_build, count):
    dos, server, workspace, build = booted_build
    (workspace["games"] / "SWEEP.BIN").write_bytes(PATTERN)
    set_sda_name(dos, "N:\\SWEEP.BIN")
    reset_sft(dos, mode=0)
    dos.call_redirector(0x1116, es=SFT_SEG, di=0)
    assert dos.get("EFLAGS") & 1 == 0, "open failed"
    seeds = _seed(dos, 0x1108, count)
    dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=count)
    assert dos.get("EFLAGS") & 1 == 0, "read failed"
    assert dos.get("CX") == count, "short read on a full file"
    got = bytes(dos.uc.mem_read(lin(DTA_SEG, 0), count))
    assert got == PATTERN[:count], "read bytes wrong"
    row, findings = _check(dos, seeds, count)
    _record(build, "read1108", count, row, findings)
    dos.call_redirector(0x1106, es=SFT_SEG, di=0)
    assert not findings, "; ".join(findings)


@pytest.mark.parametrize("booted_build", list(BUILDS), indirect=True)
@pytest.mark.parametrize("count", [503, 8192])
def test_sweep_write(booted_build, count):
    dos, server, workspace, build = booted_build
    dos.uc.mem_write(lin(DTA_SEG, 0), PATTERN[:count])
    set_sda_name(dos, "N:\\SWEEPW.BIN")
    reset_sft(dos, mode=2)
    dos.call_redirector(0x1117, es=SFT_SEG, di=0, cx=0)
    assert dos.get("EFLAGS") & 1 == 0, "create failed"
    seeds = _seed(dos, 0x1109, count)
    dos.call_redirector(0x1109, es=SFT_SEG, di=0, cx=count)
    assert dos.get("EFLAGS") & 1 == 0, "write failed"
    assert dos.get("CX") == count, "short write"
    row, findings = _check(dos, seeds, count)
    _record(build, "write1109", count, row, findings)
    dos.call_redirector(0x1106, es=SFT_SEG, di=0)
    assert (workspace["games"] / "SWEEPW.BIN").read_bytes() == \
        PATTERN[:count], "written bytes wrong"
    dos.call_redirector(0x1113)                 # leave workspace clean
    assert dos.get("EFLAGS") & 1 == 0
    assert not findings, "; ".join(findings)
