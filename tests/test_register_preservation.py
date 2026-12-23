#!/usr/bin/env python3
"""Register-preservation guard: the bulk read engine must not leak
32-bit register damage to redirector callers.

The redirector handler's outer frame preserves EAX in full (it is
saved to and restored from a memory slot) but only the 16-bit halves
of the other registers, via PUSHA/POPA. Any engine that writes a
32-bit register therefore leaks the zeroed or shifted upper half to
the DOS caller on return. The classic engines never write a 32-bit
register other than EAX; the bulk read engine at 52f2bbe did:

    xact_bulk_read saved only DX (push dx / pop dx) but executed
    `movzx edx, word [io_chunk]` and `movzx edx, word
    [rx_target_off]`, zeroing EDX bits 31-16 on every bulk read.

These tests seed EDX with a sentinel whose upper half is nonzero
(0xDEAD in bits 31-16, a plausible caller low word in DX) before
INT 2Fh AX=1108h reads at and around the bulk activation threshold
(CHUNK = 502: the first bulk size is 503) and assert the full 32-bit
EDX survives, with byte-exact data. On the defective build the
assertions fail at exactly 503 and above; at 502 and below (classic
engine) they pass.

The DOS/4GW relevance: DOS extenders run 32-bit code that calls
INT 21h file services through the real-mode redirector interface;
an upper-half clobber the redirector wrapper propagates is register
corruption in the extender's caller, delivered with a success
return and correct data — invisible to every data-path check.
"""
import struct
import sys
from pathlib import Path

import pytest
from unicorn.x86_const import UC_X86_REG_EDX

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_fndrive as tf  # noqa: F401  (fixtures + helpers)
from test_fndrive import (  # noqa: F401
    booted, workspace, lin, set_sda_name, reset_sft, SFT_SEG,
)
from test_bulk_regression import PATTERN, _place_dta, _open, _close

SENTINEL_EDX = 0xDEAD006C
DTA_SEG, DTA_OFF = 0x8000, 0x1000


def _seed_edx(dos, value):
    dos.uc.reg_write(UC_X86_REG_EDX, value)


def _edx(dos):
    return dos.uc.reg_read(UC_X86_REG_EDX)


@pytest.mark.parametrize("count", [1, 13, 502, 503, 8192, 32768])
def test_read_preserves_edx_upper_half(booted, count):
    dos, server, workspace = booted
    (workspace["games"] / "REG.BIN").write_bytes(PATTERN)
    _place_dta(dos, DTA_SEG, DTA_OFF)
    _open(dos, "N:\\REG.BIN")
    _seed_edx(dos, SENTINEL_EDX)
    dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=count)
    assert dos.get("EFLAGS") & 1 == 0, "read failed"
    assert dos.get("CX") == count, "short read on a full file"
    got = bytes(dos.uc.mem_read(lin(DTA_SEG, DTA_OFF), count))
    assert got == PATTERN[:count], "read bytes wrong"
    assert _edx(dos) == SENTINEL_EDX, (
        f"EDX clobbered by read of {count}: "
        f"{_edx(dos):08X} != {SENTINEL_EDX:08X}")
    _close(dos)


def test_sequential_mixed_reads_preserve_edx(booted):
    # The hardware launch sequence mixed small probes with large
    # transfers in one session; preservation must hold across the
    # whole sequence, not just per isolated call.
    dos, server, workspace = booted
    (workspace["games"] / "REG.BIN").write_bytes(PATTERN)
    _place_dta(dos, DTA_SEG, DTA_OFF)
    _open(dos, "N:\\REG.BIN")
    total = 0
    for count in (1, 13, 502, 503, 8192, 32768, 13, 502):
        _seed_edx(dos, SENTINEL_EDX)
        dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=count)
        assert dos.get("EFLAGS") & 1 == 0, f"read of {count} failed"
        assert dos.get("CX") == count
        assert _edx(dos) == SENTINEL_EDX, (
            f"EDX clobbered by sequential read of {count}: "
            f"{_edx(dos):08X} != {SENTINEL_EDX:08X}")
        total += count
    # The DTA now holds the final read's bytes (each read rewrites
    # it from offset 0 while the SFT position advances).
    got = bytes(dos.uc.mem_read(lin(DTA_SEG, DTA_OFF), 502))
    assert got == PATTERN[total - 502:total], "final read bytes wrong"
    _close(dos)
