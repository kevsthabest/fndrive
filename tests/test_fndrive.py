#!/usr/bin/env python3
"""Unicorn-based tests for FNDRIVE.COM (Phase 1 slice 1b).

The harness loads FNDRIVE.COM as a DOS .COM and mocks the services
around it:

- INT 21h: console output, DOS version / code page, the SDA and
  List-of-Lists pointers, interrupt vector get/set, TSR and exit,
  and just enough file I/O to serve FNDRIVE.CFG and the key file
  from fixtures.
- INT 2Fh AH=D7h: a mock FNSTACK (query, capabilities, register,
  TCP connect/send/receive/close) whose stream is a real localhost
  socket to the project's own server/drive_server.py, so the
  emulated redirector is tested against the real server code, not
  a reimplementation.
- INT 2Fh AH=11h: dispatched through the emulated IVT, exactly as
  DOS would — after LOAD that is the resident FNDRIVE handler.

Redirector calls are issued by a two-instruction stub (INT 2Fh;
INT 0FEh) in a "game" segment, with the SDA / SFT / CDS / DTA
fixtures laid out per the build 2046 conventions proven in
docs/prerequisite-checks.md.

Run:  .venv/bin/python -m pytest tests/test_fndrive.py -q
"""
import importlib.util
import socket
import struct
import sys
import tempfile
import threading
from pathlib import Path

import pytest

unicorn = pytest.importorskip("unicorn")
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INTR
from unicorn.x86_const import (
    UC_X86_REG_AX, UC_X86_REG_BX, UC_X86_REG_CX, UC_X86_REG_DX,
    UC_X86_REG_SI, UC_X86_REG_DI, UC_X86_REG_BP, UC_X86_REG_SP,
    UC_X86_REG_IP, UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES,
    UC_X86_REG_SS, UC_X86_REG_EFLAGS,
)

ROOT = Path(__file__).resolve().parent.parent
COM = ROOT / "FNDRIVE.COM"

TSR_SEG = 0x1000
PROG2_SEG = 0x7000
GAME_SEG = 0x6000
SDA_SEG = 0x2000
DTA_SEG = 0x3000
SFT_SEG = 0x4000
CDS_SEG = 0x5000
LOL_SEG = 0x0800
IRET_SEG = 0x0900           # a lone IRET lives here (chain target)

KEY = "AB" * 16             # 32 hex chars, a throwaway fixture key

REGS = {n: getattr(sys.modules["unicorn.x86_const"],
                   "UC_X86_REG_" + n)
        for n in "AX BX CX DX SI DI BP SP IP CS DS ES SS EFLAGS".split()}


def lin(seg, off):
    return (seg << 4) + off


def load_server_module():
    spec = importlib.util.spec_from_file_location(
        "drive_server", ROOT / "server" / "drive_server.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Dos:
    """One emulated machine: memory, fixtures, mocks, and the hooks."""

    def __init__(self, server_port, files):
        self.uc = Uc(UC_ARCH_X86, UC_MODE_16)
        self.uc.mem_map(0, 1024 * 1024)
        self.files = files              # name -> bytes (INT 21h reads)
        self.handles = {}               # handle -> [bytes, pos]
        self.next_handle = 0x81
        self.output = bytearray()
        self.tsr_paragraphs = None
        self.exit_code = None
        self.server_port = server_port
        self.sock = None
        self.fn_calls = []              # (fn, seg, off, capacity)
        # Fault injection: after this many successful DREAD replies
        # the transport dies (every later send/recv returns FF07),
        # reproducing a mid-read connection failure on hardware.
        self.fail_dread_after = None
        self._send_stream = bytearray()
        self._recv_stream = bytearray()
        self._dread_replies = 0
        self._transport_dead = False
        self.fn_token = 0x4242          # deliberately not the ID 2
        self._setup_memory()
        self.uc.hook_add(UC_HOOK_INTR, self._interrupt)

    # -- fixture memory ------------------------------------------------
    def _setup_memory(self):
        uc = self.uc
        uc.mem_write(lin(IRET_SEG, 0), b"\xcf")          # IRET
        # IVT: INT 2Fh -> the lone IRET until LOAD replaces it
        uc.mem_write(0x2F * 4, struct.pack("<HH", 0, IRET_SEG))
        # List of Lists: CDS array pointer at +16h, LASTDRIVE at +21h
        uc.mem_write(lin(LOL_SEG, 0x16), struct.pack("<HH", 0, CDS_SEG))
        uc.mem_write(lin(LOL_SEG, 0x21), bytes([26]))
        # SDA: DTA pointer at +0Ch, current PSP at +10h, SFT at +27Eh
        uc.mem_write(lin(SDA_SEG, 0x0C), struct.pack("<HH", 0, DTA_SEG))
        uc.mem_write(lin(SDA_SEG, 0x10), struct.pack("<H", TSR_SEG))
        uc.mem_write(lin(SDA_SEG, 0x27E),
                     struct.pack("<HH", 0, SFT_SEG))

    def load_program(self, seg, cmdline):
        image = COM.read_bytes()
        base = lin(seg, 0)
        uc = self.uc
        uc.mem_write(base + 0x100, image)
        uc.mem_write(base + 0x00, b"\xcd\x20")           # INT 20h
        uc.mem_write(base + 0x2C, struct.pack("<H", seg))  # env seg
        tail = cmdline.encode("ascii") + b"\r"
        uc.mem_write(base + 0x80, bytes([len(tail) - 1]) + tail)

    # -- register helpers ----------------------------------------------
    def get(self, name):
        return self.uc.reg_read(REGS[name])

    def put(self, name, value):
        self.uc.reg_write(REGS[name], value & 0xFFFF)

    def set_cf(self, on):
        flags = self.get("EFLAGS")
        self.put("EFLAGS", (flags | 1) if on else (flags & ~1))

    # -- running ---------------------------------------------------------
    def run_program(self, seg, cmdline, count=4_000_000):
        self.load_program(seg, cmdline)
        self.tsr_paragraphs = None
        self.exit_code = None
        for name in ("CS", "DS", "ES", "SS"):
            self.put(name, seg)
        self.put("IP", 0x100)
        self.put("SP", 0xFFFE)
        self.uc.emu_start(lin(seg, 0x100), 0, count=count)
        return self

    def kill_transport(self):
        """Sever the mock FNSTACK stream, as a dead server would."""
        if self.sock is not None:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.sock.close()
            self.sock = None

    def call_redirector(self, ax, es=None, di=None, cx=None, dx=None,
                        count=4_000_000):
        """Run the game stub: INT 2Fh with the given registers."""
        uc = self.uc
        uc.mem_write(lin(GAME_SEG, 0), b"\xcd\x2f\xcd\xfe")
        for name in ("CS", "DS", "SS"):
            self.put(name, GAME_SEG)
        self.put("IP", 0)
        self.put("SP", 0x8000)
        self.put("AX", ax)
        if es is not None:
            self.put("ES", es)
        if di is not None:
            self.put("DI", di)
        if cx is not None:
            self.put("CX", cx)
        if dx is not None:
            self.put("DX", dx)
        uc.emu_start(lin(GAME_SEG, 0), 0, count=count)
        return self

    # -- interrupt dispatch ----------------------------------------------
    def _interrupt(self, uc, intno, _):
        if intno == 0xFE:
            uc.emu_stop()
            return
        if intno == 0x21:
            self._int21()
            return
        if intno == 0x2F:
            ah = (self.get("AX") >> 8) & 0xFF
            if ah == 0xD7:
                self._fnstack()
                return
            if ah in (0x11, 0x15):
                self._dispatch_via_ivt(0x2F)
                return
            raise AssertionError(f"unmocked INT 2Fh AH={ah:02X}")
        raise AssertionError(f"unmocked interrupt {intno:02X}")

    def _dispatch_via_ivt(self, intno):
        """Simulate a real INT: push FLAGS/CS/return IP and jump to
        the handler the IVT names. The handler's IRET lands back on
        the instruction after the INT."""
        uc = self.uc
        off, seg = struct.unpack("<HH", bytes(uc.mem_read(intno * 4, 4)))
        # Unicorn's interrupt hook fires with IP already past the
        # INT instruction, so the return address is IP itself.
        ret_ip = self.get("IP")
        sp = (self.get("SP") - 6) & 0xFFFF
        ss = self.get("SS")
        uc.mem_write(lin(ss, sp), struct.pack(
            "<HHH", ret_ip, self.get("CS"), self.get("EFLAGS")))
        self.put("SP", sp)
        self.put("CS", seg)
        self.put("IP", off)

    # -- INT 21h mock ------------------------------------------------------
    def _int21(self):
        uc = self.uc
        ax = self.get("AX")
        ah = (ax >> 8) & 0xFF
        if ah == 0x02:                              # write character
            self.output.append(self.get("DX") & 0xFF)
            return
        if ah == 0x09:                              # write $ string
            addr = lin(self.get("DS"), self.get("DX"))
            data = bytes(uc.mem_read(addr, 256))
            self.output += data.split(b"$")[0]
            return
        if ah == 0x30:                              # DOS version 7.0
            self.put("AX", 0x0007)
            self.put("BX", 0)
            return
        if ax == 0x6601:                            # global code page
            self.put("BX", 437)
            self.put("DX", 437)
            self.set_cf(False)
            return
        if ax == 0x5D06:                            # SDA pointer
            self.put("DS", SDA_SEG)
            self.put("SI", 0)
            return
        if ah == 0x52:                              # List of Lists
            self.put("ES", LOL_SEG)
            self.put("BX", 0)
            return
        if ah == 0x35:                              # get vector 2Fh
            off, seg = struct.unpack(
                "<HH", bytes(uc.mem_read(0x2F * 4, 4)))
            self.put("ES", seg)
            self.put("BX", off)
            return
        if ah == 0x25:                              # set vector 2Fh
            uc.mem_write(0x2F * 4, struct.pack(
                "<HH", self.get("DX"), self.get("DS")))
            return
        if ah == 0x31:                              # go resident
            self.tsr_paragraphs = self.get("DX")
            uc.emu_stop()
            return
        if ah == 0x4C:                              # exit
            self.exit_code = ax & 0xFF
            uc.emu_stop()
            return
        if ah == 0x3D:                              # open file
            addr = lin(self.get("DS"), self.get("DX"))
            raw = bytes(uc.mem_read(addr, 64))
            name = raw.split(b"\0")[0].decode("ascii")
            if name not in self.files:
                self.put("AX", 2)
                self.set_cf(True)
                return
            handle = self.next_handle
            self.next_handle += 1
            self.handles[handle] = [self.files[name], 0]
            self.put("AX", handle)
            self.set_cf(False)
            return
        if ah == 0x3F:                              # read file
            entry = self.handles[self.get("BX")]
            data, pos = entry
            want = self.get("CX")
            chunk = data[pos:pos + want]
            addr = lin(self.get("DS"), self.get("DX"))
            uc.mem_write(addr, chunk)
            entry[1] = pos + len(chunk)
            self.put("AX", len(chunk))
            self.set_cf(False)
            return
        if ah == 0x3E:                              # close file
            self.handles.pop(self.get("BX"), None)
            self.set_cf(False)
            return
        if ah == 0x19:                              # current drive C:
            self.put("AX", (ax & 0xFF00) | 2)
            return
        raise AssertionError(f"unmocked INT 21h AX={ax:04X}")

    # -- FNSTACK mock ------------------------------------------------------
    def _req(self):
        addr = lin(self.get("DS"), self.get("SI"))
        return addr, struct.unpack("<HHHH4BHHHHHH",
                                   bytes(self.uc.mem_read(addr, 24)))

    def _fnstack(self):
        uc = self.uc
        al = self.get("AX") & 0xFF
        if al == 0x00:                              # query
            self.put("AX", 0xD7FF)
            self.put("BX", 0x4E46)
            self.put("CX", 0x5453)
            self.put("DX", 0x0100)
            return
        if al == 0x01:                              # capabilities
            self.put("AX", 0)
            self.put("BX", 0x000F)
            return
        if al == 0x02:                              # register
            self.put("AX", 0)
            self.put("BX", self.fn_token)
            return
        if al == 0x03:                              # unregister
            self.put("AX", 0)
            return
        if al in (0x21, 0x22) and self.sock is None:
            self.put("AX", 0xFF09)                  # peer closed
            return
        if al in (0x21, 0x22) and self._transport_dead:
            self.put("AX", 0xFF07)                  # injected timeout
            return
        addr, req = self._req()
        (_size, _timeout, _lport, pport, ip1, ip2, ip3, ip4,
         data_off, data_seg, capacity, _actual, _cb_off, _cb_seg) = req
        if 0x20 <= al <= 0x23:
            assert self.get("BX") == self.fn_token and _size == 24
            assert 0 <= _timeout <= 32767
            if al != 0x20:
                assert self.get("CX") == 7
        if al in (0x21, 0x22):
            assert _timeout > 0
            # FNSTACK tcp.S validates the data pointer with a
            # 16-bit add and rejects on carry: capacity 0, or
            # offset + capacity reaching 0x10000 (equality
            # included), is an invalid argument. The mock must
            # enforce the same line or it accepts buffers the
            # real stack refuses.
            self.fn_calls.append((al, data_seg, data_off, capacity))
            if capacity == 0 or data_off + capacity >= 0x10000:
                self.put("AX", 0xFF03)              # invalid argument
                return
        if al in getattr(self, "split_timeout", {}):
            if self.split_timeout[al]:
                del self.split_timeout[al]
                self.put("AX", 0xFF07)
                return
            self.split_timeout[al] = True
            capacity = min(capacity, 3)
        if al == 0x20:                              # TCP connect
            self._send_stream.clear()
            self._recv_stream.clear()
            self._dread_replies = 0
            self._transport_dead = False
            try:
                self.sock = socket.create_connection(
                    (f"{ip1}.{ip2}.{ip3}.{ip4}", pport), timeout=2)
                self.sock.settimeout(0.3)
            except OSError:
                self.put("AX", 0xFF0A)              # link failure
                return
            self.put("AX", 0)
            self.put("CX", 7)                       # stream handle
            return
        if al == 0x21:                              # TCP send
            assert capacity <= 256, "FNSTACK send cap is 256 bytes"
            data = bytes(uc.mem_read(lin(data_seg, data_off), capacity))
            try:
                self.sock.sendall(data)
            except OSError:
                self.put("AX", 0xFF0A)              # link failure
                return
            uc.mem_write(addr + 18, struct.pack("<H", len(data)))
            self.put("AX", 0)
            if data.startswith(b"DRIVE"):
                # The line phase ends here; everything after is
                # binary frames. The banner and 200-lines would
                # otherwise desync the reply-frame counter below.
                self._recv_stream.clear()
                self._dread_replies = 0
            return
        if al == 0x22:                              # TCP receive
            try:
                data = self.sock.recv(capacity)
            except socket.timeout:
                self.put("AX", 0xFF06)              # would block
                return
            except OSError:
                self.put("AX", 0xFF09)              # peer closed
                return
            if not data:
                self.put("AX", 0xFF09)              # peer closed
                return
            uc.mem_write(lin(data_seg, data_off), data)
            uc.mem_write(addr + 18, struct.pack("<H", len(data)))
            self.put("AX", 0)
            # Fault-injection bookkeeping: count completed DREAD
            # reply frames in the receive stream; reaching the
            # knob kills the transport for the NEXT chunk. The
            # stream also carries line-phase remnants (the DRIVE
            # reply, HEALTH lines), so the parser resyncs on the
            # frame magic at every boundary.
            self._recv_stream += data
            while True:
                while len(self._recv_stream) >= 2 and \
                        bytes(self._recv_stream[:2]) != b"FD":
                    del self._recv_stream[:1]
                if len(self._recv_stream) < 16:
                    break
                if self._recv_stream[2] != 1 or \
                        self._recv_stream[4] not in (0, 1, 2):
                    del self._recv_stream[:1]
                    continue
                bodylen = struct.unpack_from("<H", self._recv_stream,
                                             12)[0]
                if len(self._recv_stream) < 16 + bodylen:
                    break
                opcode = self._recv_stream[3]
                del self._recv_stream[:16 + bodylen]
                if opcode == 0x12:                  # DREAD reply
                    self._dread_replies += 1
                    if (self.fail_dread_after is not None
                            and self._dread_replies
                            >= self.fail_dread_after):
                        self._transport_dead = True
            return
        if al == 0x23:                              # TCP close
            if self.sock is not None:
                self.sock.close()
                self.sock = None
            self.put("AX", 0)
            return
        raise AssertionError(f"unmocked FNSTACK function {al:02X}")


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def workspace(tmp_path_factory):
    base = tmp_path_factory.mktemp("fndrive-ws")
    games = base / "games"
    games.mkdir()
    (games / "HELLO.TXT").write_bytes(b"Hello, FerricNet!\n")
    (games / "SUB").mkdir()
    (games / "SUB" / "INNER.TXT").write_bytes(b"inner\n")
    freedos = base / "freedos"
    freedos.mkdir()
    (freedos / "KERNEL.TXT").write_bytes(b"kernel\n")
    key_file = base / "drive.key"
    key_file.write_text(KEY + "\n", encoding="ascii")
    audit = base / "audit.log"
    return {"base": base, "games": games, "freedos": freedos,
            "key_file": key_file, "audit": audit}


def start_server(workspace, port=0):
    module = load_server_module()
    config = {
        "listen": "127.0.0.1",
        "port": port,
        "allow": ["127.0.0.1"],
        "profiles": {"publisher": str(workspace["key_file"])},
        "workspaces": {
            "GAMES": {"path": str(workspace["games"]), "mode": "write",
                      "grants": ["publisher"]},
            "FREEDOS": {"path": str(workspace["freedos"]), "mode": "read",
                        "grants": ["publisher"]},
        },
        "audit_log": str(workspace["audit"]),
    }
    server = module.DriveServer(config).start()
    server.session_class = module.Session
    return server


def cfg_files(port):
    cfg = (f"SERVER 127.0.0.1\r\nPORT {port}\r\nKEYFILE KEY.TXT\r\n"
           f"MAP GAMES N\r\nMAP FREEDOS P\r\n").encode("ascii")
    return {"FNDRIVE.CFG": cfg, "KEY.TXT": (KEY + "\r\n").encode("ascii")}


def cds_entry(dos, letter_index):
    addr = lin(CDS_SEG, letter_index * 88)
    return bytes(dos.uc.mem_read(addr, 88))


def set_sda_name(dos, name, slot=0x9E):
    dos.uc.mem_write(lin(SDA_SEG, slot), name.encode("ascii") + b"\0")


def reset_sft(dos, mode=0):
    dos.uc.mem_write(lin(SFT_SEG, 0), bytes(0x3B))
    dos.uc.mem_write(lin(SFT_SEG, 0), struct.pack("<H", 1))   # refcount
    dos.uc.mem_write(lin(SFT_SEG, 2), struct.pack("<H", mode))


@pytest.fixture()
def booted(workspace):
    server = start_server(workspace)
    dos = Dos(server.port, cfg_files(server.port))
    dos.run_program(TSR_SEG, " LOAD")
    yield dos, server, workspace
    server.stop()


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_load_maps_letters_within_budget(booted):
    dos, server, workspace = booted
    assert dos.tsr_paragraphs is not None, "LOAD did not go resident"
    resident_bytes = dos.tsr_paragraphs * 16
    assert resident_bytes <= 12 * 1024, resident_bytes
    for letter in (13, 15):                     # N: and P:
        entry = cds_entry(dos, letter)
        assert entry[0:3] == bytes([ord("A") + letter, ord(":"), ord("\\")])
        flags = struct.unpack_from("<H", entry, 0x43)[0]
        assert flags == 0xC000, hex(flags)
    audit = workspace["audit"].read_text("ascii")
    assert "alias=GAMES" in audit and "alias=FREEDOS" in audit


def test_open_read_seek_close(booted):
    dos, server, workspace = booted
    set_sda_name(dos, "N:\\HELLO.TXT")
    reset_sft(dos, mode=0)
    dos.call_redirector(0x1116, es=SFT_SEG, di=0)
    assert dos.get("EFLAGS") & 1 == 0, "open failed"
    size = struct.unpack_from("<I", bytes(dos.uc.mem_read(lin(SFT_SEG, 0x11), 4)))[0]
    assert size == len(b"Hello, FerricNet!\n")
    flags = struct.unpack_from("<H", bytes(dos.uc.mem_read(lin(SFT_SEG, 5), 2)))[0]
    assert flags == 0x8000 | 13
    # read all
    dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=100)
    assert dos.get("EFLAGS") & 1 == 0
    assert dos.get("CX") == 18
    data = bytes(dos.uc.mem_read(lin(DTA_SEG, 0), 18))
    assert data == b"Hello, FerricNet!\n"
    pos = struct.unpack_from("<I", bytes(dos.uc.mem_read(lin(SFT_SEG, 0x15), 4)))[0]
    assert pos == 18
    # EOF read
    dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=100)
    assert dos.get("CX") == 0
    # seek back to start (displacement -18 from end, in CX:DX)
    dos.call_redirector(0x1121, es=SFT_SEG, di=0, cx=0xFFFF, dx=(-18) & 0xFFFF)
    assert dos.get("EFLAGS") & 1 == 0
    assert (dos.get("DX") << 16 | dos.get("AX")) == 0
    # close: refcount drops to zero
    dos.call_redirector(0x1106, es=SFT_SEG, di=0)
    refcount = struct.unpack_from("<H", bytes(dos.uc.mem_read(lin(SFT_SEG, 0), 2)))[0]
    assert refcount == 0


def test_create_write_readback_delete(booted):
    dos, server, workspace = booted
    set_sda_name(dos, "N:\\NEW.TXT")
    reset_sft(dos, mode=2)
    dos.call_redirector(0x1117, es=SFT_SEG, di=0, cx=0)
    assert dos.get("EFLAGS") & 1 == 0, "create failed"
    dos.uc.mem_write(lin(DTA_SEG, 0), b"abc")
    dos.call_redirector(0x1109, es=SFT_SEG, di=0, cx=3)
    assert dos.get("EFLAGS") & 1 == 0
    assert dos.get("CX") == 3
    dos.call_redirector(0x1106, es=SFT_SEG, di=0)
    assert (workspace["games"] / "NEW.TXT").read_bytes() == b"abc"
    # delete it through the redirector
    dos.call_redirector(0x1113)
    assert dos.get("EFLAGS") & 1 == 0
    assert not (workspace["games"] / "NEW.TXT").exists()


def test_zero_write_truncates_and_write_reports_count(booted):
    # Regression (guest stage, 2026-12-17): FreeCOM COPY pre-sizes its
    # target with a zero-count write at the seeked position. The
    # redirector used to swallow it locally (no DWRITE frame, so no
    # truncation) and to return the new SFT position instead of the
    # byte count, which made every COPY to a network drive fail.
    dos, server, workspace = booted
    set_sda_name(dos, "N:\\TRUNC.TXT")
    reset_sft(dos, mode=2)
    dos.call_redirector(0x1117, es=SFT_SEG, di=0, cx=0)
    assert dos.get("EFLAGS") & 1 == 0, "create failed"
    dos.uc.mem_write(lin(DTA_SEG, 0), b"abc")
    dos.call_redirector(0x1109, es=SFT_SEG, di=0, cx=3)
    assert dos.get("CX") == 3
    # seek to position 1 (end-relative -2), then truncate there
    dos.call_redirector(0x1121, es=SFT_SEG, di=0, cx=0xFFFF, dx=(-2) & 0xFFFF)
    assert (dos.get("DX") << 16 | dos.get("AX")) == 1
    dos.call_redirector(0x1109, es=SFT_SEG, di=0, cx=0)
    assert dos.get("EFLAGS") & 1 == 0
    assert dos.get("CX") == 0, "zero write must report zero bytes"
    # the SFT size must follow the truncation down: DOS trusts the
    # SFT size (seek-from-end lands by it), so a stale size of 3
    # here would put EOF two bytes past the real end
    sft_size = struct.unpack_from(
        "<I", bytes(dos.uc.mem_read(lin(SFT_SEG, 0x11), 4)))[0]
    assert sft_size == 1, "SFT size must shrink with the truncation"
    # write at a nonzero position must report the count, not position
    dos.uc.mem_write(lin(DTA_SEG, 0), b"xy")
    dos.call_redirector(0x1109, es=SFT_SEG, di=0, cx=2)
    assert dos.get("CX") == 2
    dos.call_redirector(0x1106, es=SFT_SEG, di=0)
    assert (workspace["games"] / "TRUNC.TXT").read_bytes() == b"axy"
    # the workspace fixture is module-scoped: leave it as found, or
    # the find test's enumeration gains an unexpected second entry
    dos.call_redirector(0x1113)
    assert dos.get("EFLAGS") & 1 == 0
    assert not (workspace["games"] / "TRUNC.TXT").exists()


def test_dfree_both_forms(booted):
    dos, server, workspace = booted
    dos.call_redirector(0x110C, es=CDS_SEG, di=13 * 88)
    assert dos.get("EFLAGS") & 1 == 0
    assert dos.get("AX") == 8                   # sectors/cluster, AH=0
    assert dos.get("CX") == 512                 # bytes/sector
    total, free = dos.get("BX"), dos.get("DX")
    assert 0 < free <= total
    dos.call_redirector(0x11A3, es=CDS_SEG, di=13 * 88)
    assert dos.get("SI") == 512
    assert (dos.get("AX") << 16 | dos.get("BX")) == total * 8
    assert (dos.get("CX") << 16 | dos.get("DX")) == free * 8


def test_find_first_next_and_label(booted):
    dos, server, workspace = booted
    # Poison the old assumed offset with the opposite search class.
    dos.uc.mem_write(lin(SDA_SEG, 0x2AA), bytes([0x08]))
    dos.uc.mem_write(lin(SDA_SEG, 0x24D), bytes([0x16]))
    set_sda_name(dos, "N:\\*.TXT")
    dos.call_redirector(0x111B)
    assert dos.get("EFLAGS") & 1 == 0, "find first failed"
    # The kernel reads the entry from the dirent right after the
    # 21-byte search record (DTA+21): FCB name, attr at +11.
    fcb = bytes(dos.uc.mem_read(lin(DTA_SEG, 21), 11))
    name1 = fcb[:8].rstrip(b" ") + b"." + fcb[8:].rstrip(b" ")
    assert name1 == b"HELLO.TXT"
    dos.call_redirector(0x111C)
    assert dos.get("EFLAGS") & 1 == 1, "second find should exhaust"
    assert dos.get("AX") == 0x12
    # volume label comes from ATTACH, served locally
    dos.uc.mem_write(lin(SDA_SEG, 0x2AA), bytes([0x16]))
    dos.uc.mem_write(lin(SDA_SEG, 0x24D), bytes([0x08]))
    set_sda_name(dos, "N:\\*.*")
    dos.call_redirector(0x111B)
    assert dos.get("EFLAGS") & 1 == 0
    fcb = bytes(dos.uc.mem_read(lin(DTA_SEG, 21), 11))
    label = fcb.rstrip(b" ")
    assert label == b"GAMES"
    attr = bytes(dos.uc.mem_read(lin(DTA_SEG, 21 + 11), 1))[0]
    assert attr == 0x08


def test_readonly_letter_refuses_create(booted):
    dos, server, workspace = booted
    set_sda_name(dos, "P:\\NOPE.TXT")
    reset_sft(dos, mode=2)
    dos.call_redirector(0x1117, es=SFT_SEG, di=0, cx=0)
    assert dos.get("EFLAGS") & 1 == 1
    assert dos.get("AX") == 0x13                # write-protected


def test_session_failure_maps_to_15h(booted):
    dos, server, workspace = booted
    set_sda_name(dos, "N:\\HELLO.TXT")
    reset_sft(dos, mode=0)
    dos.call_redirector(0x1116, es=SFT_SEG, di=0)
    assert dos.get("EFLAGS") & 1 == 0
    dos.kill_transport()                        # the transport dies
    dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=10)
    assert dos.get("EFLAGS") & 1 == 1
    assert dos.get("AX") == 0x15                # drive not ready


def test_map_after_server_starts(workspace):
    # Reserve a port, then close it: nothing listens during LOAD.
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    dos = Dos(port, cfg_files(port))
    dos.run_program(TSR_SEG, " LOAD")
    assert dos.tsr_paragraphs is not None
    entry = cds_entry(dos, 13)
    assert struct.unpack_from("<H", entry, 0x43)[0] == 0   # unpublished
    server = start_server(workspace, port=port)
    try:
        dos.run_program(PROG2_SEG, " MAP GAMES N")
        assert dos.exit_code == 0, dos.output
        entry = cds_entry(dos, 13)
        assert struct.unpack_from("<H", entry, 0x43)[0] == 0xC000
    finally:
        server.stop()


def test_stock_banner_is_refused(workspace):
    received = []
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]

    def fake_server():
        conn, _ = listener.accept()
        conn.sendall(b"220 FERRICNET 1\r\n")    # stock transfer banner
        conn.settimeout(1.5)
        try:
            while True:
                data = conn.recv(256)
                if not data:
                    break
                received.append(data)
        except socket.timeout:
            pass
        conn.close()
        listener.close()

    thread = threading.Thread(target=fake_server, daemon=True)
    thread.start()
    dos = Dos(port, cfg_files(port))
    dos.run_program(TSR_SEG, " LOAD")
    thread.join(timeout=3)
    assert dos.tsr_paragraphs is not None
    entry = cds_entry(dos, 13)
    assert struct.unpack_from("<H", entry, 0x43)[0] == 0
    assert received == [], "no credential may follow a refused banner"


def test_large_file_crosses_64k_boundary(booted):
    # Regression (hardware qualification, 2026-12-17): w_read and
    # w_write advanced the SFT position with a 16-bit add, dropping
    # the carry into the high word, so any sequential transfer
    # crossing 64 KiB wrapped to early offsets. DOOM.EXE loaded
    # corrupt past 64 KiB and GPF'd deterministically, XCOPY skipped
    # every large file, and big COPYs re-read the same blocks. The
    # guest stage's largest file was 5,000 bytes, so nothing caught
    # it. This test moves 200,000 bytes each way in 8192-byte calls.
    dos, server, workspace = booted
    # The pattern's byte must depend on the high address bits: a
    # pattern with a 256-byte period (like (i*7+3)&0xFF) makes data
    # replayed from 65,536 bytes earlier byte-identical, blinding
    # the content comparison to exactly this bug. (i>>9)^i flips
    # bit 7 of the byte at every 64 KiB repetition.
    pattern = bytes((((i >> 9) ^ i) & 0xFF) for i in range(200_000))
    (workspace["games"] / "BIG64K.BIN").write_bytes(pattern)
    set_sda_name(dos, "N:\\BIG64K.BIN")
    reset_sft(dos, mode=0)
    dos.call_redirector(0x1116, es=SFT_SEG, di=0)
    assert dos.get("EFLAGS") & 1 == 0, "open failed"
    got = bytearray()
    for _ in range(40):
        dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=8192)
        assert dos.get("EFLAGS") & 1 == 0
        n = dos.get("CX")
        got += dos.uc.mem_read(lin(DTA_SEG, 0), n)
        if n < 8192:
            break
    else:
        raise AssertionError("read never reached EOF")
    assert bytes(got) == pattern
    pos = struct.unpack_from(
        "<I", bytes(dos.uc.mem_read(lin(SFT_SEG, 0x15), 4)))[0]
    assert pos == 200_000
    dos.call_redirector(0x1106, es=SFT_SEG, di=0)
    # write path: same pattern out in 8192-byte calls
    set_sda_name(dos, "N:\\BIGW.BIN")
    reset_sft(dos, mode=2)
    dos.call_redirector(0x1117, es=SFT_SEG, di=0, cx=0)
    assert dos.get("EFLAGS") & 1 == 0, "create failed"
    off = 0
    while off < len(pattern):
        chunk = pattern[off:off + 8192]
        dos.uc.mem_write(lin(DTA_SEG, 0), chunk)
        dos.call_redirector(0x1109, es=SFT_SEG, di=0, cx=len(chunk))
        assert dos.get("EFLAGS") & 1 == 0
        assert dos.get("CX") == len(chunk)
        off += len(chunk)
    size = struct.unpack_from(
        "<I", bytes(dos.uc.mem_read(lin(SFT_SEG, 0x11), 4)))[0]
    assert size == 200_000
    dos.call_redirector(0x1106, es=SFT_SEG, di=0)
    assert (workspace["games"] / "BIGW.BIN").read_bytes() == pattern


def test_read_with_dta_near_segment_end(booted):
    # FNSTACK's contract forbids segment-wrapping buffers. With
    # the DTA placed 512 bytes before the end of its segment, an
    # unclamped chunk sequence wraps the receive pointer to the
    # segment base mid-transfer. Every recorded FNSTACK data call
    # must lie inside one segment, and the bytes must land
    # linearly correct across the boundary.
    dos, server, workspace = booted
    pattern = bytes((((i >> 9) ^ i) & 0xFF) for i in range(200_000))
    (workspace["games"] / "BIG64K.BIN").write_bytes(pattern)
    # SDA+0Ch holds the DTA far pointer: move it near the end of
    # a scratch segment (the fixture segments sit one paragraph
    # apart, so a normalized DTA at DTA_SEG would land its second
    # half on the SFT page — a harness artifact, not a wrap)
    dos.uc.mem_write(lin(SDA_SEG, 0x0C),
                     struct.pack("<HH", 0xFE00, 0x8000))
    set_sda_name(dos, "N:\\BIG64K.BIN")
    reset_sft(dos, mode=0)
    dos.call_redirector(0x1116, es=SFT_SEG, di=0)
    assert dos.get("EFLAGS") & 1 == 0, "open failed"
    dos.fn_calls.clear()
    dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=8192)
    assert dos.get("EFLAGS") & 1 == 0
    assert dos.get("CX") == 8192
    got = bytes(dos.uc.mem_read(lin(0x8000, 0xFE00), 8192))
    assert got == pattern[:8192]
    for fn, seg, off, cap in dos.fn_calls:
        assert off + cap < 0x10000, \
            f"FNSTACK rejects this buffer: off={off:#x} cap={cap}"
    dos.call_redirector(0x1106, es=SFT_SEG, di=0)


def test_write_with_dta_near_segment_end(booted):
    # Write-side mirror of the read straddle test: the chunk copy
    # walks the DTA source with a 16-bit offset, and the pointer
    # arithmetic must carry the source across the segment end
    # instead of wrapping to the segment base.
    dos, server, workspace = booted
    pattern = bytes((((i >> 9) ^ i) & 0xFF) for i in range(200_000))
    dos.uc.mem_write(lin(SDA_SEG, 0x0C),
                     struct.pack("<HH", 0xFE00, 0x8000))
    dos.uc.mem_write(lin(0x8000, 0xFE00), pattern[:8192])
    set_sda_name(dos, "N:\\STRADW.BIN")
    reset_sft(dos, mode=2)
    dos.call_redirector(0x1117, es=SFT_SEG, di=0, cx=0)
    assert dos.get("EFLAGS") & 1 == 0, "create failed"
    dos.fn_calls.clear()
    dos.call_redirector(0x1109, es=SFT_SEG, di=0, cx=8192)
    assert dos.get("EFLAGS") & 1 == 0
    assert dos.get("CX") == 8192
    dos.call_redirector(0x1106, es=SFT_SEG, di=0)
    assert (workspace["games"] / "STRADW.BIN").read_bytes() == \
        pattern[:8192]
    for fn, seg, off, cap in dos.fn_calls:
        assert off + cap < 0x10000, \
            f"FNSTACK rejects this buffer: off={off:#x} cap={cap}"
    # leave the module-scoped workspace as found
    set_sda_name(dos, "N:\\STRADW.BIN")
    dos.call_redirector(0x1113)
    assert dos.get("EFLAGS") & 1 == 0


def test_mid_read_transport_failure_returns_error(booted):
    # Contract amendment (owner's ruling, 2026-12-17): a read chunk
    # that fails mid-call ends the read with the error, even when
    # earlier chunks landed. The old confirmed-prefix rule returned
    # the prefix as a short count, which DOS callers cannot tell
    # from EOF — on hardware XCOPY filed a 1,295,340-byte prefix
    # of a 4,196,020-byte WAD as a complete copy. This injects the
    # hardware case: transport dies after two chunks of an 8 KB
    # read (158 whole 8 KB reads plus two chunks is exactly the
    # truncated size the DynaBook produced).
    dos, server, workspace = booted
    pattern = bytes((((i >> 9) ^ i) & 0xFF) for i in range(200_000))
    (workspace["games"] / "MIDFAIL.BIN").write_bytes(pattern)
    set_sda_name(dos, "N:\\MIDFAIL.BIN")
    reset_sft(dos, mode=0)
    dos.call_redirector(0x1116, es=SFT_SEG, di=0)       # open
    assert dos.get("EFLAGS") & 1 == 0, "open failed"
    dos.fail_dread_after = 2
    try:
        dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=8192)
    finally:
        dos.fail_dread_after = None
    assert dos.get("EFLAGS") & 1 == 1, \
        "mid-read failure must return an error, not a short count"
    assert dos.get("AX") == 0x15                # drive not ready
    # The failed call advances nothing: the handle is dead anyway,
    # and a short-count position would bless the fake EOF.
    pos = struct.unpack("<I", dos.uc.mem_read(lin(SFT_SEG, 0x15), 4))[0]
    assert pos == 0
    # Session state FAILED, and STATUS retains why: the FNSTACK
    # code and the opcode in flight when the session died.
    dos.uc.mem_write(lin(0x8000, 0), bytes(96))
    dos.put("BX", 0x4644)                       # PV signature 'FD'
    dos.call_redirector(0x11F3, es=0x8000, di=0, cx=0x5256)
    block = dos.uc.mem_read(lin(0x8000, 0), 88)
    assert block[0] == 2                        # session FAILED
    le_fn, le_op = struct.unpack_from("<HB", block, 84)
    assert le_fn == 0xFF07 and le_op == 0x12    # timeout, on DREAD

    dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=1)
    assert dos.get("EFLAGS") & 1 and dos.get("AX") == 0x15


def test_status_preserves_df_eax_and_counts_both_maps(booted):
    dos, _, _ = booted
    from unicorn.x86_const import UC_X86_REG_EAX
    dos.uc.reg_write(UC_X86_REG_EAX, 0xABC00000)
    dos.put("EFLAGS", dos.get("EFLAGS") | 0x400)
    dos.put("BX", 0x4644)
    dos.call_redirector(0x11F3, es=0x8000, di=0, cx=0x5256)
    assert dos.uc.reg_read(UC_X86_REG_EAX) >> 16 == 0xABC0
    assert dos.get("EFLAGS") & 0x400
    block = dos.uc.mem_read(lin(0x8000, 0), 88)
    assert block[1] == 2 and block[12:18] == b"GAMES\0"


def test_read_rejects_oversized_reply_before_dta_write(booted, monkeypatch):
    dos, server, _ = booted
    set_sda_name(dos, r"N:\HELLO.TXT")
    reset_sft(dos, mode=0)
    dos.call_redirector(0x1116, es=SFT_SEG, di=0)
    monkeypatch.setattr(server.session_class, "op_dread", lambda *args: b"ab")
    dos.uc.mem_write(lin(DTA_SEG, 0), b"--")
    dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=1)
    assert dos.get("EFLAGS") & 1 and dos.get("AX") == 0x1F  # framing error
    assert dos.uc.mem_read(lin(DTA_SEG, 0), 2) == b"--"


def test_bulk_transfer_one_request_per_call(booted):
    # Bulk amendment (contract section 3): with CAPS negotiated at
    # LOAD, a 20,000-byte redirector read is ONE DREAD request of
    # count 20000 whose reply frames stream into the DTA, and a
    # 20,000-byte write is ONE DWRITE sequence — not forty 502-byte
    # round trips each. The counters wrap the real server's verbs,
    # so the counts below are the wire truth, not a client claim.
    dos, server, workspace = booted
    pattern = bytes((((i >> 9) ^ i) & 0xFF) for i in range(70_000))
    (workspace["games"] / "BULK.BIN").write_bytes(pattern)
    calls = []
    orig_read = server.session_class.op_dread
    orig_write = server.session_class.op_dwrite

    def counting_read(self, mapping_id, body):
        calls.append(("R", struct.unpack_from("<H", body, 8)[0]))
        return orig_read(self, mapping_id, body)

    def counting_write(self, mapping_id, body):
        calls.append(("W", struct.unpack_from("<H", body, 8)[0]))
        return orig_write(self, mapping_id, body)

    server.session_class.op_dread = counting_read
    server.session_class.op_dwrite = counting_write
    try:
        set_sda_name(dos, "N:\\BULK.BIN")
        reset_sft(dos, mode=0)
        dos.call_redirector(0x1116, es=SFT_SEG, di=0)
        assert dos.get("EFLAGS") & 1 == 0, "open failed"
        dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=20000)
        assert dos.get("EFLAGS") & 1 == 0
        assert dos.get("CX") == 20000
        assert bytes(dos.uc.mem_read(lin(DTA_SEG, 0), 20000)) == \
            pattern[:20000]
        pos = struct.unpack_from(
            "<I", bytes(dos.uc.mem_read(lin(SFT_SEG, 0x15), 4)))[0]
        assert pos == 20000
        dos.call_redirector(0x1106, es=SFT_SEG, di=0)
        set_sda_name(dos, "N:\\BULKW.BIN")
        reset_sft(dos, mode=2)
        dos.call_redirector(0x1117, es=SFT_SEG, di=0, cx=0)
        assert dos.get("EFLAGS") & 1 == 0, "create failed"
        dos.uc.mem_write(lin(DTA_SEG, 0), pattern[10000:30000])
        dos.call_redirector(0x1109, es=SFT_SEG, di=0, cx=20000)
        assert dos.get("EFLAGS") & 1 == 0
        assert dos.get("CX") == 20000
        dos.call_redirector(0x1106, es=SFT_SEG, di=0)
    finally:
        server.session_class.op_dread = orig_read
        server.session_class.op_dwrite = orig_write
    assert (workspace["games"] / "BULKW.BIN").read_bytes() == \
        pattern[10000:30000]
    assert [n for op, n in calls if op == "R"] == [20000]
    assert [n for op, n in calls if op == "W"] == [20000]


def test_caps_refusal_falls_back_to_classic(booted, monkeypatch):
    # The deployed Phase 1 server answers CAPS with an error reply
    # (an opcode it does not know). The client must read that as
    # classic mode: the session comes up, and a large read still
    # works — as a run of <=502-byte requests, exactly as before.
    dos, server, workspace = booted
    pattern = bytes((((i >> 9) ^ i) & 0xFF) for i in range(70_000))
    (workspace["games"] / "BULK.BIN").write_bytes(pattern)
    DriveError = server.session_class.op_caps.__globals__["DriveError"]

    def refuse_caps(self, mapping_id, body):
        raise DriveError(0x57)

    counts = []
    orig_read = server.session_class.op_dread

    def counting_read(self, mapping_id, body):
        counts.append(struct.unpack_from("<H", body, 8)[0])
        return orig_read(self, mapping_id, body)

    monkeypatch.setattr(server.session_class, "op_caps", refuse_caps)
    monkeypatch.setattr(server.session_class, "op_dread", counting_read)
    dos.run_program(PROG2_SEG, " RECONNECT")
    assert dos.exit_code == 0, dos.output
    set_sda_name(dos, "N:\\BULK.BIN")
    reset_sft(dos, mode=0)
    dos.call_redirector(0x1116, es=SFT_SEG, di=0)
    assert dos.get("EFLAGS") & 1 == 0, "open failed after fallback"
    dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=5000)
    assert dos.get("EFLAGS") & 1 == 0
    assert dos.get("CX") == 5000
    assert bytes(dos.uc.mem_read(lin(DTA_SEG, 0), 5000)) == pattern[:5000]
    dos.call_redirector(0x1106, es=SFT_SEG, di=0)
    assert len(counts) > 1 and all(n <= 502 for n in counts), counts


def test_bulk_mid_sequence_error_returns_status(workspace):
    # A scripted peer answers a bulk DREAD with one full MORE frame
    # and then an error frame. Per the section 5 read rule the
    # redirector surfaces the error and advances nothing — the 512
    # bytes that already landed do not become a fake short read.
    header = struct.Struct("<2sBBBBHIHH")
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]
    attach_ids = []

    def send_frame(conn, op, mapping, rid, body=b"", kind=1, status=0,
                   flags=0):
        conn.sendall(header.pack(b"FD", 1, op, kind, mapping, status,
                                 rid, len(body), flags) + body)

    def fake_server():
        conn, _ = listener.accept()
        stream = conn.makefile("rb")

        def read_exact(count):
            data = b""
            while len(data) < count:
                chunk = stream.read(count - len(data))
                if not chunk:
                    raise ConnectionError("client closed")
                data += chunk
            return data

        conn.sendall(b"220 FERRICNET DRIVE 1\r\n")
        while True:
            line = stream.readline()
            if line.startswith(b"AUTH"):
                conn.sendall(b"200 Accepted\r\n")
            elif line.startswith(b"ROLE"):
                conn.sendall(b"200 publisher\r\n")
            elif line.startswith(b"DRIVE"):
                conn.sendall(b"200 DRIVE 1\r\n")
                break
        while True:
            try:
                raw = read_exact(header.size)
            except ConnectionError:
                break
            _m, _v, op, _k, mapping, _s, rid, blen, _r = \
                header.unpack(raw)
            body = read_exact(blen) if blen else b""
            if op == 0x04:                      # CAPS -> BULK
                send_frame(conn, op, 0, rid, struct.pack("<I", 1))
            elif op == 0x01:                    # ATTACH
                name_len, = struct.unpack_from("<H", body, 0)
                alias = body[2:2 + name_len]
                attach_ids.append(1)
                reply = struct.pack("<BBI", len(attach_ids), 1, 0)
                reply += struct.pack("<H", len(alias)) + alias
                send_frame(conn, op, 0, rid, reply)
            elif op == 0x10:                    # DOPEN
                reply = struct.pack("<I", 7)
                reply += struct.pack("<BHHI", 0x20, 0, 0, 100_000)
                send_frame(conn, op, mapping, rid, reply)
            elif op == 0x12:                    # DREAD: MORE, then error
                send_frame(conn, op, mapping, rid, bytes(512), flags=1)
                send_frame(conn, op, mapping, rid, b"", kind=2,
                           status=0x1E)
            else:
                send_frame(conn, op, mapping, rid)
        conn.close()
        listener.close()

    thread = threading.Thread(target=fake_server, daemon=True)
    thread.start()
    dos = Dos(port, cfg_files(port))
    dos.run_program(TSR_SEG, " LOAD")
    assert dos.tsr_paragraphs is not None
    entry = cds_entry(dos, 13)
    assert struct.unpack_from("<H", entry, 0x43)[0] == 0xC000
    set_sda_name(dos, "N:\\HELLO.TXT")
    reset_sft(dos, mode=0)
    dos.call_redirector(0x1116, es=SFT_SEG, di=0)
    assert dos.get("EFLAGS") & 1 == 0, "open failed"
    dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=8192)
    assert dos.get("EFLAGS") & 1 == 1, \
        "mid-sequence error must fail the read, not shorten it"
    assert dos.get("AX") == 0x1E                # the server's status
    pos = struct.unpack_from(
        "<I", bytes(dos.uc.mem_read(lin(SFT_SEG, 0x15), 4)))[0]
    assert pos == 0
    thread.join(timeout=3)


def test_timeout_resumes_partial_frame(workspace, monkeypatch, tmp_path):
    # The continue-on-timeout behaviour was promoted into the
    # standard build (contract section 2, as amended 2026-12-17);
    # this builds the plain source, no define.
    import subprocess
    out = tmp_path / "BENCH.COM"
    subprocess.run(["nasm", "-f", "bin",
                    "-o", out, ROOT / "src" / "fndrive.asm"], check=True)
    monkeypatch.setitem(globals(), "COM", out)
    server = start_server(workspace)
    try:
        dos = Dos(server.port, cfg_files(server.port))
        dos.run_program(TSR_SEG, " LOAD")
        set_sda_name(dos, r"N:\HELLO.TXT")
        reset_sft(dos)
        dos.call_redirector(0x1116, es=SFT_SEG, di=0)
        dos.split_timeout = {0x21: False, 0x22: False}
        dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=100)
        assert not dos.split_timeout
        assert not dos.get("EFLAGS") & 1
        assert dos.uc.mem_read(lin(DTA_SEG, 0), 18) == b"Hello, FerricNet!\n"

        # Cross both hardware failure offsets with a non-repeating file.
        import random
        pattern = random.Random(2046).randbytes(5 * 1024 * 1024)
        (workspace["games"] / "SOAK.BIN").write_bytes(pattern)
        dos.call_redirector(0x1106, es=SFT_SEG, di=0)
        set_sda_name(dos, r"N:\SOAK.BIN")
        reset_sft(dos)
        dos.call_redirector(0x1116, es=SFT_SEG, di=0)
        for offset in range(0, len(pattern), 8192):
            if offset in (158 * 8192, 288 * 8192):
                dos.split_timeout = {0x21: False, 0x22: False}
            dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=8192)
            assert not dos.get("EFLAGS") & 1 and dos.get("CX") == 8192
            assert not dos.split_timeout
            assert dos.uc.mem_read(lin(DTA_SEG, 0), 8192) == pattern[offset:offset+8192]
        dos.call_redirector(0x1108, es=SFT_SEG, di=0, cx=8192)
        assert not dos.get("EFLAGS") & 1 and dos.get("CX") == 0
    finally:
        server.stop()
