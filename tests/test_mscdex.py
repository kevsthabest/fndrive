#!/usr/bin/env python3
"""End-to-end Unicorn tests for FNDRIVE Phase 2 DOS MSCDEX (INT 2Fh AH=15h & AX=1510h).

Runs the real compiled FNDRIVE.COM against the real DriveServer serving a
spec-compliant ISO 9660 fixture (`build_test_iso`), verifying:
- `FNDRIVE MAP <alias> <letter>: CD` (and refusal on a folder workspace)
- MSCDEX 2.23 queries: 1500h, 1501h, 150Bh, 150Ch, 150Dh
- 1508h Absolute Disk Read (multi-sector 2048-byte reads via OP_DSECTOR)
- 1510h raw device driver request dispatcher:
  - 03h IOCTL Input: 00h (dev hdr), 01h (head HSG/MSF), 06h (status),
    07h (sector size 2048), 08h (volume size), 09h (media changed -> unchanged),
    0Ah (TOC header), 0Bh (track 1 info + invalid track error), 0Ch (Q-channel)
  - 80h READ LONG in HSG (0) and Red Book MSF (1) addressing modes + OOB error
  - 82h READ LONG PREFETCH, 83h SEEK (HSG & MSF + OOB error)
  - 84h/85h/88h Phase 3 audio stubs return 8103h cleanly
- Regular DOS file redirector (INT 2Fh 1116h/1108h/1106h) reading files off the CD letter.
"""

import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_fndrive as tf
from test_iso9660 import ISO_SECTOR_SIZE, build_test_iso

BUF_SEG = 0x8000  # scratch segment for MSCDEX request headers and sector buffers


def to_bcd(n):
    assert 0 <= n <= 99
    return ((n // 10) << 4) | (n % 10)


def lba_to_msf(lba):
    frames = lba + 150
    f = frames % 75
    secs = frames // 75
    s = secs % 60
    m = secs // 60
    return (m << 16) | (s << 8) | f


def call_2f(dos, ax, *, bx=0, cx=0, dx=0, si=0, di=0, es=BUF_SEG):
    uc = dos.uc
    uc.mem_write(tf.lin(tf.GAME_SEG, 0), b"\xcd\x2f\xcd\xfe")
    for name in ("CS", "DS", "SS"):
        dos.put(name, tf.GAME_SEG)
    dos.put("IP", 0)
    dos.put("SP", 0x8000)
    dos.put("AX", ax)
    dos.put("BX", bx)
    dos.put("CX", cx)
    dos.put("DX", dx)
    dos.put("SI", si)
    dos.put("DI", di)
    dos.put("ES", es)
    dos.set_cf(False)
    uc.emu_start(tf.lin(tf.GAME_SEG, 0), 0, count=8_000_000)
    return dos


def send_1510(dos, drive, req_bytes, req_off=0x0100):
    dos.uc.mem_write(tf.lin(BUF_SEG, req_off), req_bytes)
    call_2f(dos, 0x1510, bx=req_off, cx=drive, es=BUF_SEG)
    hdr = bytes(dos.uc.mem_read(tf.lin(BUF_SEG, req_off), len(req_bytes)))
    status = struct.unpack_from("<H", hdr, 3)[0]
    return status, hdr


@pytest.fixture
def cd_env(tmp_path):
    iso_path = tmp_path / "doom.iso"
    fixture = build_test_iso(iso_path, volume_id="DOOMCD")
    games_dir = tmp_path / "games"
    games_dir.mkdir()
    freedos_dir = tmp_path / "freedos"
    freedos_dir.mkdir()
    key_file = tmp_path / "pub.key"
    key_file.write_text(tf.KEY + "\n", encoding="ascii")

    mod = tf.load_server_module()
    server = mod.DriveServer(
        {
            "listen": "127.0.0.1",
            "port": 0,
            "allow": ["127.0.0.1"],
            "profiles": {"publisher": str(key_file)},
            "workspaces": {
                "GAMES": {
                    "type": "dir",
                    "path": str(games_dir),
                    "mode": "write",
                    "grants": ["publisher"],
                },
                "FREEDOS": {
                    "type": "dir",
                    "path": str(freedos_dir),
                    "mode": "read",
                    "grants": ["publisher"],
                },
                "CDROM": {
                    "type": "iso",
                    "path": str(iso_path),
                    "grants": ["publisher"],
                },
            },
        }
    )
    server.start()
    port = server._sock.getsockname()[1]
    try:
        dos = tf.Dos(port, tf.cfg_files(port))
        dos.run_program(tf.TSR_SEG, "LOAD")
        assert dos.tsr_paragraphs is not None, dos.output.decode("ascii", "replace")
        assert dos.tsr_paragraphs * 16 <= 12 * 1024, dos.tsr_paragraphs * 16
        yield dos, server, fixture
    finally:
        if "dos" in locals() and dos.sock is not None:
            dos.sock.close()
        server.stop()


def test_mscdex_end_to_end(cd_env):
    dos, _server, fixture = cd_env
    cd_drive = ord("Q") - ord("A")  # 16
    dir_drive = ord("N") - ord("A")  # 13

    # 1. Before any CD is mapped, 1500h chains untouched (BX stays 0).
    call_2f(dos, 0x1500, bx=0)
    assert dos.get("BX") == 0

    # 2. MAP GAMES Q: CD against a folder workspace is refused (and does not leak a mapping).
    dos.output.clear()
    dos.run_program(tf.PROG2_SEG, "MAP GAMES Q: CD")
    assert dos.exit_code != 0
    call_2f(dos, 0x1500, bx=0)
    assert dos.get("BX") == 0

    # 3. MAP CDROM Q: CD succeeds.
    dos.output.clear()
    dos.run_program(tf.PROG2_SEG, "MAP CDROM Q: CD")
    assert dos.exit_code == 0, dos.output.decode("ascii", "replace")

    # 4. 1500h installation check -> 1 CD drive, first drive = Q: (16).
    call_2f(dos, 0x1500, bx=0)
    assert dos.get("BX") == 1
    assert dos.get("CX") == cd_drive

    # 5. 150Ch MSCDEX version -> 2.23 (0x0217).
    call_2f(dos, 0x150C, bx=0)
    assert dos.get("BX") == 0x0217

    # 6. 150Bh drive check -> ADADh for Q:, 0 for N:.
    call_2f(dos, 0x150B, cx=cd_drive)
    assert dos.get("BX") == 0xADAD
    assert dos.get("AX") == 0xADAD
    call_2f(dos, 0x150B, cx=dir_drive)
    assert dos.get("BX") == 0xADAD
    assert dos.get("AX") == 0

    # 7. 150Dh drive letters -> [16].
    call_2f(dos, 0x150D, bx=0x0040, es=BUF_SEG)
    assert bytes(dos.uc.mem_read(tf.lin(BUF_SEG, 0x0040), 1)) == bytes([cd_drive])

    # 8. 1501h device list -> points to FNCD0001 header.
    call_2f(dos, 0x1501, bx=0x0050, es=BUF_SEG)
    sub, hdr_off, hdr_seg = struct.unpack("<BHH", dos.uc.mem_read(tf.lin(BUF_SEG, 0x0050), 5))
    assert sub == 2  # slot 0 = N: GAMES, slot 1 = P: FREEDOS, slot 2 = Q: CDROM
    dev_name = bytes(dos.uc.mem_read(tf.lin(hdr_seg, hdr_off + 10), 8))
    assert dev_name == b"FNCD0001"

    # 9. 1508h Absolute Disk Read: 2 sectors starting at LBA 16 (PVD + Terminator = 4096 B).
    call_2f(dos, 0x1508, bx=0x1000, cx=cd_drive, dx=2, si=0, di=16, es=BUF_SEG)
    assert (dos.get("EFLAGS") & 1) == 0
    got_1508 = bytes(dos.uc.mem_read(tf.lin(BUF_SEG, 0x1000), 2 * ISO_SECTOR_SIZE))
    assert got_1508 == fixture["raw"][16 * ISO_SECTOR_SIZE : 18 * ISO_SECTOR_SIZE]

    # 10. 1510h IOCTL Input subfunctions.
    def ioctl(subfn, extra=b"", reply_len=16):
        cb_off = 0x0200
        dos.uc.mem_write(tf.lin(BUF_SEG, cb_off), bytes([subfn]) + extra + bytes(reply_len))
        req = bytearray(26)
        req[0] = 26
        req[2] = 0x03  # IOCTL Input
        struct.pack_into("<HH", req, 0x0E, cb_off, BUF_SEG)
        struct.pack_into("<H", req, 0x12, reply_len)
        st, _ = send_1510(dos, cd_drive, bytes(req))
        return st, bytes(dos.uc.mem_read(tf.lin(BUF_SEG, cb_off), reply_len))

    # 00h device header
    st, cb = ioctl(0x00, reply_len=5)
    assert st == 0x0100
    d_off, d_seg = struct.unpack_from("<HH", cb, 1)
    assert bytes(dos.uc.mem_read(tf.lin(d_seg, d_off + 10), 8)) == b"FNCD0001"

    # 06h device status (bit 9 = HSG + Red Book)
    st, cb = ioctl(0x06, reply_len=5)
    assert st == 0x0100
    assert struct.unpack_from("<I", cb, 1)[0] == 0x00000200

    # 07h sector size (mode 0 = 2048)
    st, cb = ioctl(0x07, extra=b"\x00", reply_len=4)
    assert st == 0x0100
    assert struct.unpack_from("<H", cb, 2)[0] == 2048

    # 08h volume size
    st, cb = ioctl(0x08, reply_len=5)
    assert st == 0x0100
    assert struct.unpack_from("<I", cb, 1)[0] == fixture["total_sectors"]

    # 09h media changed: 0xFF first, then 0x01 unchanged
    st, cb = ioctl(0x09, reply_len=2)
    assert (st, cb[1]) == (0x0100, 0xFF)
    st, cb = ioctl(0x09, reply_len=2)
    assert (st, cb[1]) == (0x0100, 0x01)

    # 0Ah audio disc info (TOC header)
    st, cb = ioctl(0x0A, reply_len=7)
    assert st == 0x0100
    first_t, last_t, leadout_msf = struct.unpack_from("<BBI", cb, 1)
    assert (first_t, last_t, leadout_msf) == (1, 1, lba_to_msf(fixture["total_sectors"]))

    # 0Bh track info (track 1 valid, track 2 invalid)
    st, cb = ioctl(0x0B, extra=b"\x01", reply_len=7)
    assert st == 0x0100
    t1_msf, t1_adr = struct.unpack_from("<IB", cb, 2)
    assert (t1_msf, t1_adr) == (lba_to_msf(0), 0x14)
    st, _ = ioctl(0x0B, extra=b"\x02", reply_len=7)
    assert st == 0x8108

    # 11. 1510h cmd 83h SEEK (HSG LBA 20) + IOCTL 01h (HSG & MSF) + IOCTL 0Ch (Q-channel)
    seek_req = bytearray(24)
    seek_req[0] = 24
    seek_req[2] = 0x83
    seek_req[0x0D] = 0  # HSG
    struct.pack_into("<I", seek_req, 0x14, 20)
    st, _ = send_1510(dos, cd_drive, bytes(seek_req))
    assert st == 0x0100

    st, cb = ioctl(0x01, extra=b"\x00", reply_len=6)
    assert st == 0x0100 and struct.unpack_from("<I", cb, 2)[0] == 20
    st, cb = ioctl(0x01, extra=b"\x01", reply_len=6)
    assert st == 0x0100 and struct.unpack_from("<I", cb, 2)[0] == lba_to_msf(20)

    st, cb = ioctl(0x0C, reply_len=11)
    assert st == 0x0100
    assert (cb[1], cb[2], cb[3]) == (0x14, 0x01, 0x01)
    # LBA 20 -> 170 frames = 00:02:20 -> BCD (0x00, 0x02, 0x20), NOT binary 0x14.
    expected_msf = lba_to_msf(20)
    exp_m = to_bcd((expected_msf >> 16) & 0xFF)
    exp_s = to_bcd((expected_msf >> 8) & 0xFF)
    exp_f = to_bcd(expected_msf & 0xFF)
    assert (cb[4], cb[5], cb[6]) == (exp_m, exp_s, exp_f)
    assert (cb[8], cb[9], cb[10]) == (exp_m, exp_s, exp_f)
    assert cb[6] == 0x20  # explicitly diverges from binary 20 (0x14)

    # 12. 1510h cmd 80h READ LONG — Red Book MSF mode (LBA 21..22 = BIG.BIN sectors 0..1)
    rl_req = bytearray(27)
    rl_req[0] = 27
    rl_req[2] = 0x80
    rl_req[0x0D] = 1  # Red Book MSF
    struct.pack_into("<HH", rl_req, 0x0E, 0x3000, BUF_SEG)
    struct.pack_into("<H", rl_req, 0x12, 2)
    struct.pack_into("<I", rl_req, 0x14, lba_to_msf(21))
    rl_req[0x18] = 0  # cooked 2048 B
    st, _ = send_1510(dos, cd_drive, bytes(rl_req))
    assert st == 0x0100
    got_rl = bytes(dos.uc.mem_read(tf.lin(BUF_SEG, 0x3000), 2 * ISO_SECTOR_SIZE))
    assert got_rl == fixture["raw"][21 * ISO_SECTOR_SIZE : 23 * ISO_SECTOR_SIZE]

    # Out-of-range READ LONG -> 8108h (Sector not found)
    struct.pack_into("<I", rl_req, 0x14, lba_to_msf(fixture["total_sectors"] + 5))
    struct.pack_into("<H", rl_req, 0x12, 1)
    st, _ = send_1510(dos, cd_drive, bytes(rl_req))
    assert st == 0x8108

    # 13. 1510h cmd 82h PREFETCH -> OK; Phase 3 audio hooks (84h/85h/88h) -> 8103h
    pf_req = bytearray(24)
    pf_req[0] = 24
    pf_req[2] = 0x82
    st, _ = send_1510(dos, cd_drive, bytes(pf_req))
    assert st == 0x0100
    for audio_cmd in (0x84, 0x85, 0x88):
        pf_req[2] = audio_cmd
        st, _ = send_1510(dos, cd_drive, bytes(pf_req))
        assert st == 0x8103

    # 14. Ordinary DOS file redirector (INT 2Fh 1116h/1108h/1106h) reads Q:\README.TXT cleanly.
    tf.set_sda_name(dos, "Q:\\README.TXT")
    tf.reset_sft(dos, mode=0)
    dos.call_redirector(0x1116, es=tf.SFT_SEG, di=0)
    assert (dos.get("EFLAGS") & 1) == 0
    dos.call_redirector(0x1108, es=tf.SFT_SEG, di=0, cx=64)
    assert (dos.get("EFLAGS") & 1) == 0
    got_len = dos.get("CX")
    assert got_len == len(fixture["readme"])
    assert bytes(dos.uc.mem_read(tf.lin(tf.DTA_SEG, 0), got_len)) == fixture["readme"]
    dos.call_redirector(0x1106, es=tf.SFT_SEG, di=0)
    assert (dos.get("EFLAGS") & 1) == 0

    # 15. UNMAP Q: clears MSCDEX presence; re-MAP CDROM Q: CD re-arms media-changed (0xFF).
    dos.output.clear()
    dos.run_program(tf.PROG2_SEG, "UNMAP Q:")
    assert dos.exit_code == 0
    call_2f(dos, 0x1500, bx=0)
    assert dos.get("BX") == 0

    dos.output.clear()
    dos.run_program(tf.PROG2_SEG, "MAP CDROM Q: CD")
    assert dos.exit_code == 0
    st, cb = ioctl(0x09, reply_len=2)
    assert (st, cb[1]) == (0x0100, 0xFF)
    st, cb = ioctl(0x09, reply_len=2)
    assert (st, cb[1]) == (0x0100, 0x01)


def test_qchannel_bcd_past_10s_and_reconnect_cd_refresh_nonfatal(tmp_path, monkeypatch):
    """Verify Q-channel BCD past 10 s (S=14 -> 0x14, F=25 -> 0x25) and non-fatal RECONNECT CD refresh."""
    iso_path = tmp_path / "long.iso"
    build_test_iso(iso_path, volume_id="LONGCD")
    # Extend ISO PVD volume_space_size to 1000 sectors (~13.3 s) so SEEK LBA 925 is valid.
    raw = bytearray(iso_path.read_bytes())
    raw.extend(bytes(1000 * ISO_SECTOR_SIZE - len(raw)))
    pvd_off = 16 * ISO_SECTOR_SIZE
    struct.pack_into("<I", raw, pvd_off + 80, 1000)
    struct.pack_into(">I", raw, pvd_off + 84, 1000)
    iso_path.write_bytes(raw)

    games_dir = tmp_path / "games"
    games_dir.mkdir()
    freedos_dir = tmp_path / "freedos"
    freedos_dir.mkdir()
    key_file = tmp_path / "pub.key"
    key_file.write_text(tf.KEY + "\n", encoding="ascii")

    mod = tf.load_server_module()
    server = mod.DriveServer(
        {
            "listen": "127.0.0.1",
            "port": 0,
            "allow": ["127.0.0.1"],
            "profiles": {"publisher": str(key_file)},
            "workspaces": {
                "GAMES": {"type": "dir", "path": str(games_dir), "mode": "write", "grants": ["publisher"]},
                "FREEDOS": {"type": "dir", "path": str(freedos_dir), "mode": "read", "grants": ["publisher"]},
                "CDROM": {"type": "iso", "path": str(iso_path), "grants": ["publisher"]},
            },
        }
    )
    server.start()
    port = server._sock.getsockname()[1]
    dos = None
    try:
        dos = tf.Dos(port, tf.cfg_files(port))
        dos.run_program(tf.TSR_SEG, "LOAD")
        assert dos.tsr_paragraphs is not None
        dos.run_program(tf.PROG2_SEG, "MAP CDROM Q: CD")
        assert dos.exit_code == 0

        cd_drive = ord("Q") - ord("A")

        def ioctl(subfn, extra=b"", reply_len=16):
            cb_off = 0x0200
            dos.uc.mem_write(tf.lin(BUF_SEG, cb_off), bytes([subfn]) + extra + bytes(reply_len))
            req = bytearray(26)
            req[0] = 26
            req[2] = 0x03
            struct.pack_into("<HH", req, 0x0E, cb_off, BUF_SEG)
            struct.pack_into("<H", req, 0x12, reply_len)
            st, _ = send_1510(dos, cd_drive, bytes(req))
            return st, bytes(dos.uc.mem_read(tf.lin(BUF_SEG, cb_off), reply_len))

        # SEEK to LBA 925 -> 1075 frames = 00:14:25 -> BCD (0x00, 0x14, 0x25)
        seek_req = bytearray(24)
        seek_req[0] = 24
        seek_req[2] = 0x83
        seek_req[0x0D] = 0
        struct.pack_into("<I", seek_req, 0x14, 925)
        st, _ = send_1510(dos, cd_drive, bytes(seek_req))
        assert st == 0x0100

        st, cb = ioctl(0x0C, reply_len=11)
        assert st == 0x0100
        assert (cb[4], cb[5], cb[6]) == (0x00, 0x14, 0x25)
        assert (cb[8], cb[9], cb[10]) == (0x00, 0x14, 0x25)

        # Clear media-changed flag first (0xFF -> 0x01).
        st, cb = ioctl(0x09, reply_len=2)
        assert (st, cb[1]) == (0x0100, 0xFF)
        st, cb = ioctl(0x09, reply_len=2)
        assert (st, cb[1]) == (0x0100, 0x01)

        # Simulate DCDINFO failing during RECONNECT: reconnect must still succeed,
        # stale cd_table volume size must be zeroed, and IOCTL 09h must report 0xFF.
        def fail_dcdinfo(*_args, **_kwargs):
            raise mod.DriveError(mod.ERR_GENERAL)

        monkeypatch.setattr(mod.Session, "op_dcdinfo", fail_dcdinfo)
        dos.run_program(tf.PROG2_SEG, "RECONNECT")
        assert dos.exit_code == 0

        st, cb = ioctl(0x08, reply_len=5)
        assert st == 0x0100 and struct.unpack_from("<I", cb, 1)[0] == 0
        st, cb = ioctl(0x09, reply_len=2)
        assert (st, cb[1]) == (0x0100, 0xFF)
    finally:
        if dos is not None and dos.sock is not None:
            dos.sock.close()
        server.stop()
