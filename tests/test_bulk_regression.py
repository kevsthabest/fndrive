#!/usr/bin/env python3
"""Regression guards from the bulk-transfer hardware GPF hunt.

On 2026-12-23 the bulk client ran SWAT on the DynaBook: bulk reads
flowed cleanly (31 reads of count 8192, session healthy in the
server audit), then the DOS/4GW game died with a general protection
fault ~20 s after the last bulk read. The classic build had run the
same game an hour earlier. Two client-side suspects were named:

1. The bulk read engine's streaming into the caller's buffer —
   paragraph normalization across frame boundaries could misplace
   bytes or write outside the destination at hostile DTA positions.
   The tests below place the DTA at segment-end-exact, odd, and
   16-bytes-before-the-end positions, at the 32768 maximum, and
   check canaries on both sides of the destination: delivery must
   be byte-exact and nothing outside the span may change.

2. Private-stack depth — stack_area is 896 bytes and was an
   unmeasured estimate; the bulk engine deepens the call chain.
   The high-water canary at the bottom fills stack_area with a
   pattern before the deepest bulk read/write and a classic read,
   then measures the disturbed prefix-from-the-top. Measured on
   this build: 50 of 896 bytes used on every path (846 bytes of
   headroom), bulk no deeper than classic. Note the harness's
   FNSTACK is a Python hook that consumes no guest stack; on
   hardware FNSTACK's INT 2Fh service and IRQ nesting also ride
   this stack, as they already did in classic mode.

Verdict of the hunt: neither suspect reproduces in the harness;
these tests stand as the regression guards for both.
"""
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_fndrive as tf
from test_fndrive import (  # noqa: F401  (fixtures + helpers)
    Dos, booted, workspace, lin, set_sda_name, reset_sft,
    SDA_SEG, SFT_SEG, TSR_SEG,
)

CANARY = 0xA5
PATTERN = bytes((((i >> 9) ^ i) & 0xFF) for i in range(300_000))


def _place_dta(dos, seg, off):
    dos.uc.mem_write(lin(SDA_SEG, 0x0C), struct.pack("<HH", off, seg))


def _open(dos, name):
    set_sda_name(dos, name)
    reset_sft(dos, mode=0)
    dos.call_redirector(0x1116, es=SFT_SEG, di=0)
    assert dos.get("EFLAGS") & 1 == 0, "open failed"


def _close(dos):
    dos.call_redirector(0x1106, es=SFT_SEG, di=0)


def _canary_check(dos, lo, hi, spans):
    """Every byte in [lo, hi) outside the given spans must be CANARY."""
    region = bytes(dos.uc.mem_read(lo, hi - lo))
    pos = 0
    for start, end in sorted(spans):
        s, e = start - lo, end - lo
        assert region[pos:s] == bytes([CANARY]) * (s - pos), \
            f"canary disturbed before offset {lo + pos:#x}"
        pos = e
    assert region[pos:] == bytes([CANARY]) * (len(region) - pos), \
        f"canary disturbed after offset {lo + pos:#x}"


@pytest.mark.parametrize("seg,off,count", [
    (0x8000, 0xE000, 8192),    # dest ends exactly at linear 0x90000
    (0x8000, 0xF3, 8192),      # odd offset, crosses into next segment
    (0x8000, 0xFFF0, 8192),    # starts 16 B before segment offset end
    (0x8000, 0x8000, 32768),   # max bulk, ends exactly at 0x90000
    (0x8000, 0x0001, 32768),   # max bulk, odd base
    (0x8000, 0xFE00, 502),     # classic-size control at a known spot
])
def test_bulk_read_hostile_dta(booted, seg, off, count):
    dos, server, workspace = booted
    (workspace["games"] / "HUNT.BIN").write_bytes(PATTERN)
    dest = lin(seg, off)
    lo = dest - 0x800
    hi = dest + count + 0x800
    dos.uc.mem_write(lo, bytes([CANARY]) * (hi - lo))
    _place_dta(dos, seg, off)
    _open(dos, "N:\\HUNT.BIN")
    dos.fn_calls.clear()
    dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=count)
    assert dos.get("EFLAGS") & 1 == 0
    assert dos.get("CX") == count
    got = bytes(dos.uc.mem_read(dest, count))
    assert got == PATTERN[:count], "bulk read bytes wrong"
    _canary_check(dos, lo, hi, [(dest, dest + count)])
    for fn, fseg, foff, cap in dos.fn_calls:
        assert foff + cap < 0x10000, (fn, fseg, foff, cap)
    _close(dos)


def test_bulk_read_eof_mid_sequence_hostile_dta(booted):
    # A bulk read that runs into EOF mid-sequence ends on a short
    # MORE-clear frame; at a hostile DTA the delivered prefix must
    # be exact and nothing past it may be touched.
    dos, server, workspace = booted
    data = PATTERN[:5000]
    (workspace["games"] / "SHORT.BIN").write_bytes(data)
    seg, off, count = 0x8000, 0xFFF0, 8192
    dest = lin(seg, off)
    lo = dest - 0x800
    hi = dest + count + 0x800
    dos.uc.mem_write(lo, bytes([CANARY]) * (hi - lo))
    _place_dta(dos, seg, off)
    _open(dos, "N:\\SHORT.BIN")
    dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=count)
    assert dos.get("EFLAGS") & 1 == 0
    assert dos.get("CX") == 5000
    assert bytes(dos.uc.mem_read(dest, 5000)) == data
    _canary_check(dos, lo, hi, [(dest, dest + 5000)])
    _close(dos)


def test_bulk_write_hostile_dta(booted):
    dos, server, workspace = booted
    seg, off, count = 0x8000, 0xFE00, 8192
    src = lin(seg, off)
    lo = src - 0x800
    hi = src + count + 0x800
    dos.uc.mem_write(lo, bytes([CANARY]) * (hi - lo))
    dos.uc.mem_write(src, PATTERN[:count])
    _place_dta(dos, seg, off)
    set_sda_name(dos, "N:\\HUNTW.BIN")
    reset_sft(dos, mode=2)
    dos.call_redirector(0x1117, es=SFT_SEG, di=0, cx=0)
    assert dos.get("EFLAGS") & 1 == 0, "create failed"
    dos.fn_calls.clear()
    dos.call_redirector(0x1109, es=SFT_SEG, di=0, cx=count)
    assert dos.get("EFLAGS") & 1 == 0
    assert dos.get("CX") == count
    _close(dos)
    assert (workspace["games"] / "HUNTW.BIN").read_bytes() == \
        PATTERN[:count]
    # source region untouched outside the source span itself
    _canary_check(dos, lo, hi, [(src, src + count)])
    for fn, fseg, foff, cap in dos.fn_calls:
        assert foff + cap < 0x10000, (fn, fseg, foff, cap)


# ---------------------------------------------------------------------------
# Suspect 2: stack high-water canary
# ---------------------------------------------------------------------------

def _stack_area():
    """(offset, size) of stack_area in the loaded image, from a listing.

    The NASM listing's address column is the file offset; the runtime
    offset in the loaded segment is the listing address plus the org
    (the stub's assembled `mov sp, stack_top` immediate, 0x9B4, is
    stack_area + org + size — verified against FNDRIVE.COM bytes).
    """
    nasm = shutil.which("nasm")
    if nasm is None:
        pytest.skip("nasm not on PATH")
    src = tf.ROOT / "src" / "fndrive.asm"
    org = 0x100
    m = re.search(r"^\s*org\s+([0-9A-Fa-f]+)h", src.read_text(),
                  re.MULTILINE)
    if m:
        org = int(m.group(1), 16)
    lst = Path("/tmp/fndrive-hunt.lst")
    subprocess.run([nasm, "-f", "bin", "-o", "/dev/null", "-l", str(lst),
                    str(src)], check=True, capture_output=True)
    for line in lst.read_text(errors="replace").splitlines():
        m = re.match(r"\s*\d+\s+([0-9A-F]{8})\s+.*?stack_area\s+"
                     r"times\s+(\d+)", line)
        if m:
            return int(m.group(1), 16) + org, int(m.group(2))
    raise AssertionError("stack_area not found in listing")


def _fill_stack(dos):
    off, size = _stack_area()
    dos.uc.mem_write(lin(TSR_SEG, off), bytes([0xC3]) * size)
    return off, size


def _stack_used(dos, off, size):
    data = bytes(dos.uc.mem_read(lin(TSR_SEG, off), size))
    untouched = 0
    for b in data:
        if b != 0xC3:
            break
        untouched += 1
    return size - untouched, untouched


def test_stack_high_water_bulk_paths(booted):
    dos, server, workspace = booted
    (workspace["games"] / "HUNT.BIN").write_bytes(PATTERN)
    results = {}

    off, size = _fill_stack(dos)
    _open(dos, "N:\\HUNT.BIN")
    dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=32768)
    assert dos.get("EFLAGS") & 1 == 0 and dos.get("CX") == 32768
    _close(dos)
    results["bulk_read_32768"] = _stack_used(dos, off, size)

    off, size = _fill_stack(dos)
    set_sda_name(dos, "N:\\HUNTW2.BIN")
    reset_sft(dos, mode=2)
    dos.call_redirector(0x1117, es=SFT_SEG, di=0, cx=0)
    assert dos.get("EFLAGS") & 1 == 0
    dos.uc.mem_write(lin(tf.DTA_SEG, 0), PATTERN[:32768])
    dos.call_redirector(0x1109, es=SFT_SEG, di=0, cx=32768)
    assert dos.get("EFLAGS") & 1 == 0 and dos.get("CX") == 32768
    _close(dos)
    results["bulk_write_32768"] = _stack_used(dos, off, size)

    off, size = _fill_stack(dos)
    _open(dos, "N:\\HUNT.BIN")
    dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=502)
    assert dos.get("EFLAGS") & 1 == 0 and dos.get("CX") == 502
    _close(dos)
    results["classic_read_502"] = _stack_used(dos, off, size)

    for name, (used, headroom) in results.items():
        print(f"STACK {name}: used={used} headroom={headroom} "
              f"of {size}")
    worst = max(u for u, _ in results.values())
    assert worst < size, f"stack overflow: {worst} >= {size}"
