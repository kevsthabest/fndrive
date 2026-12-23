"""Offline unit and TCP protocol tests for FNDRIVE Phase 2 CD (ISO 9660 + DSECTOR/DCDINFO)."""

import socket
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
import drive_server as ds
from iso9660 import ISO_SECTOR_SIZE, IsoImage


def _both32(val):
    return struct.pack("<I", val) + struct.pack(">I", val)


def _both16(val):
    return struct.pack("<H", val) + struct.pack(">H", val)


def _dir_record(raw_id, lba, size, flags=0, dt=(126, 12, 23, 14, 30, 0, 0)):
    id_len = len(raw_id)
    pad = 1 if (id_len % 2 == 0) else 0
    rec_len = 33 + id_len + pad
    rec = bytearray(rec_len)
    rec[0] = rec_len
    rec[1] = 0
    rec[2:10] = _both32(lba)
    rec[10:18] = _both32(size)
    rec[18:25] = bytes(dt)
    rec[25] = flags
    rec[26] = 0
    rec[27] = 0
    rec[28:32] = _both16(1)  # volume sequence number
    rec[32] = id_len
    rec[33 : 33 + id_len] = raw_id
    return bytes(rec)


def build_test_iso(path: Path, volume_id="DOOMCD"):
    """Build a minimal spec-compliant ISO 9660 image with root + SUBDIR + multi-sector file."""
    # Layout:
    # LBA 0..15  : system area (zeros)
    # LBA 16     : Primary Volume Descriptor
    # LBA 17     : Volume Descriptor Set Terminator
    # LBA 18     : Root directory (1 sector)
    # LBA 19     : SUBDIR directory (1 sector)
    # LBA 20     : README.TXT (1 sector)
    # LBA 21..23 : BIG.BIN (4500 bytes -> 3 sectors)
    # LBA 24     : SUBDIR\DATA.DAT
    # LBA 25     : SUBDIR\PLAY (extensionless)
    # LBA 26     : LONGFILENAME.TXT (non-8.3 hidden)
    total_sectors = 27
    img = bytearray(total_sectors * ISO_SECTOR_SIZE)

    readme = b"Welcome to FNDRIVE Phase 2 CD-ROM!\r\n"
    big_bin = bytes((i * 37 + 13) & 0xFF for i in range(4500))
    sub_data = b"SUBDIR-PAYLOAD-12345"
    play_data = b"EXTENSIONLESS"
    long_data = b"should-be-hidden-in-8.3"

    img[20 * ISO_SECTOR_SIZE : 20 * ISO_SECTOR_SIZE + len(readme)] = readme
    img[21 * ISO_SECTOR_SIZE : 21 * ISO_SECTOR_SIZE + len(big_bin)] = big_bin
    img[24 * ISO_SECTOR_SIZE : 24 * ISO_SECTOR_SIZE + len(sub_data)] = sub_data
    img[25 * ISO_SECTOR_SIZE : 25 * ISO_SECTOR_SIZE + len(play_data)] = play_data
    img[26 * ISO_SECTOR_SIZE : 26 * ISO_SECTOR_SIZE + len(long_data)] = long_data

    # SUBDIR (LBA 19)
    sub_dir = bytearray()
    sub_dir += _dir_record(b"\x00", 19, ISO_SECTOR_SIZE, flags=0x02)
    sub_dir += _dir_record(b"\x01", 18, ISO_SECTOR_SIZE, flags=0x02)
    sub_dir += _dir_record(b"DATA.DAT;1", 24, len(sub_data))
    sub_dir += _dir_record(b"PLAY.;1", 25, len(play_data))
    img[19 * ISO_SECTOR_SIZE : 19 * ISO_SECTOR_SIZE + len(sub_dir)] = sub_dir

    # Root dir (LBA 18)
    root_dir = bytearray()
    root_dir += _dir_record(b"\x00", 18, ISO_SECTOR_SIZE, flags=0x02)
    root_dir += _dir_record(b"\x01", 18, ISO_SECTOR_SIZE, flags=0x02)
    root_dir += _dir_record(b"README.TXT;1", 20, len(readme))
    root_dir += _dir_record(b"BIG.BIN;1", 21, len(big_bin))
    root_dir += _dir_record(b"SUBDIR", 19, ISO_SECTOR_SIZE, flags=0x02)
    root_dir += _dir_record(b"LONGFILENAME.TXT;1", 26, len(long_data))
    img[18 * ISO_SECTOR_SIZE : 18 * ISO_SECTOR_SIZE + len(root_dir)] = root_dir

    # Primary Volume Descriptor (LBA 16)
    pvd = bytearray(ISO_SECTOR_SIZE)
    pvd[0] = 1
    pvd[1:6] = b"CD001"
    pvd[6] = 1
    pvd[8:40] = b"DOS".ljust(32, b" ")
    pvd[40:72] = volume_id.encode("ascii").ljust(32, b" ")
    pvd[80:88] = _both32(total_sectors)
    pvd[120:124] = _both16(1)
    pvd[124:128] = _both16(1)
    pvd[128:132] = _both16(ISO_SECTOR_SIZE)
    root_pvd_rec = _dir_record(b"\x00", 18, ISO_SECTOR_SIZE, flags=0x02)
    assert len(root_pvd_rec) == 34
    pvd[156:190] = root_pvd_rec
    img[16 * ISO_SECTOR_SIZE : 17 * ISO_SECTOR_SIZE] = pvd

    # Volume Descriptor Set Terminator (LBA 17)
    term = bytearray(ISO_SECTOR_SIZE)
    term[0] = 255
    term[1:6] = b"CD001"
    term[6] = 1
    img[17 * ISO_SECTOR_SIZE : 18 * ISO_SECTOR_SIZE] = term

    path.write_bytes(img)
    return {
        "total_sectors": total_sectors,
        "readme": readme,
        "big_bin": big_bin,
        "sub_data": sub_data,
        "play_data": play_data,
        "raw": bytes(img),
    }


class FrameClient:
    """Minimal synchronous FNDRIVE binary protocol client for tests."""

    def __init__(self, port, key):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.req_id = 0
        assert self._readline() == ds.BANNER
        self.sock.sendall(f"AUTH test {key}\r\n".encode("ascii"))
        assert self._readline() == b"200 Accepted\r\n"
        self.sock.sendall(b"ROLE\r\n")
        assert self._readline().startswith(b"200 ")
        self.sock.sendall(b"DRIVE 1 7 10 437\r\n")
        assert self._readline() == b"200 DRIVE 1\r\n"

    def _readline(self):
        buf = b""
        while not buf.endswith(b"\r\n"):
            chunk = self.sock.recv(1)
            if not chunk:
                raise EOFError
            buf += chunk
        return buf

    def _read_exact(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise EOFError
            buf += chunk
        return buf

    def call(self, opcode, mapping_id, body=b""):
        self.req_id += 1
        hdr = ds.HEADER.pack(
            ds.FRAME_MAGIC,
            ds.FRAME_VERSION,
            opcode,
            ds.KIND_REQUEST,
            mapping_id,
            0,
            self.req_id,
            len(body),
            0,
        )
        self.sock.sendall(hdr + body)
        rhdr = self._read_exact(16)
        magic, ver, rop, kind, rmap, status, rreq, rlen, rres = ds.HEADER.unpack(rhdr)
        rbody = self._read_exact(rlen)
        assert (magic, ver, rop, rmap, rreq, rres) == (
            ds.FRAME_MAGIC,
            ds.FRAME_VERSION,
            opcode,
            mapping_id,
            self.req_id,
            0,
        )
        return kind, status, rbody

    def close(self):
        self.sock.close()


class Iso9660Phase2Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.iso_path = root / "doom.iso"
        self.fixture = build_test_iso(self.iso_path, volume_id="DOOMCD")
        self.folder = root / "games"
        self.folder.mkdir()
        self.pub_key = "a" * 32
        key_file = root / "publisher.key"
        key_file.write_text(self.pub_key + "\n", encoding="ascii")

        self.server = ds.DriveServer(
            {
                "listen": "127.0.0.1",
                "port": 0,
                "allow": ["127.0.0.1"],
                "profiles": {"publisher": str(key_file)},
                "workspaces": {
                    "CDROM": {"type": "iso", "path": str(self.iso_path), "grants": ["publisher"]},
                    "GAMES": {
                        "type": "dir",
                        "path": str(self.folder),
                        "mode": "write",
                        "grants": ["publisher"],
                    },
                },
            }
        )
        self.server.start()
        self.port = self.server._sock.getsockname()[1]

    def tearDown(self):
        self.server.stop()
        self.tmp.cleanup()

    def test_iso_image_direct(self):
        iso = IsoImage(self.iso_path)
        self.assertEqual(iso.volume_id, "DOOMCD")
        self.assertEqual(iso.total_sectors, self.fixture["total_sectors"])
        self.assertEqual(iso.read_sector(16, 1, 5), b"CD001")
        names = [e.name for e in iso.list_dir(iso.root)]
        self.assertEqual(names, ["README.TXT", "BIG.BIN", "SUBDIR", "LONGFILENAME.TXT"])

    def test_cd_attach_dcdinfo_dsector_and_file_ops(self):
        c = FrameClient(self.port, self.pub_key)
        try:
            # 1. ATTACH CDROM -> writable=0, hidden=1 (LONGFILENAME.TXT), label=DOOMCD
            kind, status, body = c.call(ds.OP_ATTACH, 0, ds.pack_string("CDROM"))
            self.assertEqual((kind, status), (ds.KIND_SUCCESS, 0))
            mid, writable, hidden = struct.unpack_from("<BBI", body, 0)
            label, _ = ds.counted(body, 6)
            self.assertEqual((mid, writable, hidden, label), (1, 0, 1, b"DOOMCD"))

            # 2. DCDINFO returns geometry & single data track TOC
            kind, status, body = c.call(ds.OP_DCDINFO, mid)
            self.assertEqual((kind, status), (ds.KIND_SUCCESS, 0))
            tot, first_t, last_t, leadout, ntracks = struct.unpack_from("<IBBIB", body, 0)
            self.assertEqual(
                (tot, first_t, last_t, leadout, ntracks),
                (self.fixture["total_sectors"], 1, 1, self.fixture["total_sectors"], 1),
            )
            tno, adr_ctrl, start_lba = struct.unpack_from("<BBI", body, 11)
            self.assertEqual((tno, adr_ctrl, start_lba), (1, 0x14, 0))

            # 3. DSECTOR reads full 2048-byte sector 16 (PVD) in 502-byte slices
            reconstructed = bytearray()
            for off in range(0, ISO_SECTOR_SIZE, ds.MAX_CHUNK):
                cnt = min(ds.MAX_CHUNK, ISO_SECTOR_SIZE - off)
                kind, status, chunk = c.call(
                    ds.OP_DSECTOR, mid, struct.pack("<IHH", 16, off, cnt)
                )
                self.assertEqual((kind, status), (ds.KIND_SUCCESS, 0))
                reconstructed += chunk
            self.assertEqual(
                bytes(reconstructed),
                self.fixture["raw"][16 * ISO_SECTOR_SIZE : 17 * ISO_SECTOR_SIZE],
            )

            # Out-of-range LBA -> ERR_SEEK; slice > 2048 -> ERR_INVALID
            kind, status, _ = c.call(
                ds.OP_DSECTOR, mid, struct.pack("<IHH", self.fixture["total_sectors"], 0, 16)
            )
            self.assertEqual((kind, status), (ds.KIND_ERROR, ds.ERR_SEEK))
            kind, status, _ = c.call(ds.OP_DSECTOR, mid, struct.pack("<IHH", 16, 2000, 100))
            self.assertEqual((kind, status), (ds.KIND_ERROR, ds.ERR_INVALID))

            # 4. DOPEN / DREAD / DSEEK / DCLOSE on multi-sector BIG.BIN
            kind, status, body = c.call(
                ds.OP_DOPEN, mid, struct.pack("<B", 0) + ds.pack_string("BIG.BIN")
            )
            self.assertEqual((kind, status), (ds.KIND_SUCCESS, 0))
            handle_id = struct.unpack_from("<I", body, 0)[0]
            attr, _ft, _fd, size = struct.unpack_from("<BHHI", body, 4)
            self.assertEqual(size, len(self.fixture["big_bin"]))
            self.assertTrue(attr & ds.ATTR_READONLY)

            got = bytearray()
            off = 0
            while True:
                kind, status, chunk = c.call(
                    ds.OP_DREAD, mid, struct.pack("<IIH", handle_id, off, ds.MAX_CHUNK)
                )
                self.assertEqual((kind, status), (ds.KIND_SUCCESS, 0))
                if not chunk:
                    break
                got += chunk
                off += len(chunk)
            self.assertEqual(bytes(got), self.fixture["big_bin"])

            kind, status, body = c.call(ds.OP_DSEEK, mid, struct.pack("<Ii", handle_id, -10))
            self.assertEqual((kind, status), (ds.KIND_SUCCESS, 0))
            self.assertEqual(struct.unpack("<I", body)[0], len(self.fixture["big_bin"]) - 10)

            kind, status, _ = c.call(ds.OP_DCLOSE, mid, struct.pack("<IB", handle_id, 0))
            self.assertEqual((kind, status), (ds.KIND_SUCCESS, 0))

            # 5. Subdirectory + extensionless file + DFIND hiding non-8.3
            kind, status, body = c.call(
                ds.OP_DOPEN, mid, struct.pack("<B", 0) + ds.pack_string("SUBDIR\\PLAY")
            )
            self.assertEqual((kind, status), (ds.KIND_SUCCESS, 0))
            h2 = struct.unpack_from("<I", body, 0)[0]
            kind, status, chunk = c.call(ds.OP_DREAD, mid, struct.pack("<IIH", h2, 0, 64))
            self.assertEqual((kind, status, chunk), (ds.KIND_SUCCESS, 0, self.fixture["play_data"]))
            c.call(ds.OP_DCLOSE, mid, struct.pack("<IB", h2, 0))

            found_names = []
            cursor = 0
            while True:
                if cursor == 0:
                    req = struct.pack("<IB", 0, 0x10) + ds.pack_string("*.*")
                else:
                    req = struct.pack("<IBH", cursor, 0, 0)
                kind, status, body = c.call(ds.OP_DFIND, mid, req)
                if kind == ds.KIND_ERROR and status == ds.ERR_NO_MORE:
                    break
                self.assertEqual((kind, status), (ds.KIND_SUCCESS, 0))
                cursor = struct.unpack_from("<I", body, 0)[0]
                name, _ = ds.counted(body, 13)
                found_names.append(name.decode("ascii"))
            self.assertEqual(found_names, ["BIG.BIN", "README.TXT", "SUBDIR"])

            # 6. DFREE reports 0 free clusters, total == total_sectors
            kind, status, body = c.call(ds.OP_DFREE, mid)
            self.assertEqual((kind, status), (ds.KIND_SUCCESS, 0))
            spc, free_c, bps, tot_c = struct.unpack("<HHHH", body)
            self.assertEqual((spc, free_c, bps, tot_c), (4, 0, 512, self.fixture["total_sectors"]))

            # 7. Write-protection enforced on all mutations (even as publisher)
            for op, payload in [
                (ds.OP_DOPEN, struct.pack("<B", 1) + ds.pack_string("README.TXT")),
                (ds.OP_DCREATE, struct.pack("<BBB", 1, 0x12, 0) + ds.pack_string("NEW.TXT")),
                (ds.OP_DMKDIR, ds.pack_string("NEWDIR")),
                (ds.OP_DRMDIR, ds.pack_string("SUBDIR")),
                (ds.OP_DDEL, ds.pack_string("README.TXT")),
                (ds.OP_DATTR, struct.pack("<BB", 1, 0) + ds.pack_string("README.TXT")),
            ]:
                kind, status, _ = c.call(op, mid, payload)
                self.assertEqual(
                    (op, kind, status),
                    (op, ds.KIND_ERROR, ds.ERR_WRITE_PROTECTED),
                )

            # 8. Non-CD workspace rejects DCDINFO / DSECTOR with ERR_INVALID
            kind, status, body = c.call(ds.OP_ATTACH, 0, ds.pack_string("GAMES"))
            self.assertEqual((kind, status), (ds.KIND_SUCCESS, 0))
            gmid = body[0]
            self.assertEqual(c.call(ds.OP_DCDINFO, gmid)[:2], (ds.KIND_ERROR, ds.ERR_INVALID))
            self.assertEqual(
                c.call(ds.OP_DSECTOR, gmid, struct.pack("<IHH", 0, 0, 16))[:2],
                (ds.KIND_ERROR, ds.ERR_INVALID),
            )
        finally:
            c.close()

    def test_full_32_byte_volume_label_and_unsafe_name_screening(self):
        long_iso = Path(self.tmp.name) / "long_label.iso"
        build_test_iso(long_iso, volume_id="DOOM_ULTIMATE_CDROM_95")
        # Inject an unsafe entry containing '/' into the root directory sector.
        raw = bytearray(long_iso.read_bytes())
        root_off = 18 * ISO_SECTOR_SIZE
        # Find the first zero byte in root directory to append a record.
        pos = root_off
        while raw[pos] != 0:
            pos += raw[pos]
        bad_rec = _dir_record(b"BAD/NAME;1", 20, 5)
        raw[pos : pos + len(bad_rec)] = bad_rec
        long_iso.write_bytes(raw)

        iso = IsoImage(long_iso)
        self.assertEqual(iso.volume_id, "DOOM_ULTIMATE_CDROM_95")
        names = [e.name for e in iso.list_dir(iso.root)]
        self.assertNotIn("BAD/NAME", names)

    def test_cyclic_directory_does_not_loop(self):
        cyc_iso = Path(self.tmp.name) / "cyclic.iso"
        build_test_iso(cyc_iso, volume_id="CYCLICCD")
        raw = bytearray(cyc_iso.read_bytes())
        # Append a named directory in SUBDIR (LBA 19) pointing back to root (LBA 18).
        sub_off = 19 * ISO_SECTOR_SIZE
        pos = sub_off
        while raw[pos] != 0:
            pos += raw[pos]
        loop_rec = _dir_record(b"LOOPBACK", 18, ISO_SECTOR_SIZE, flags=0x02)
        raw[pos : pos + len(loop_rec)] = loop_rec
        cyc_iso.write_bytes(raw)

        ws = ds.IsoWorkspace("CYC", cyc_iso, ["publisher"]).bind()
        oem = ds.OemNames(437)
        # Must terminate cleanly and still count the 1 non-8.3 entry in root.
        self.assertEqual(ws.count_hidden(oem), 1)

    def test_malformed_record_and_oob_extent_return_dos_error_frame(self):
        bad_iso = Path(self.tmp.name) / "malformed.iso"
        build_test_iso(bad_iso, volume_id="BADISO")
        raw = bytearray(bad_iso.read_bytes())
        # Add two bad subdirectories in root (LBA 18):
        # 1) OOBDIR pointing past image end
        # 2) CORRUPT pointing to LBA 26 (which holds ASCII text, not valid dir records)
        root_off = 18 * ISO_SECTOR_SIZE
        pos = root_off
        while raw[pos] != 0:
            pos += raw[pos]
        oob_rec = _dir_record(b"OOBDIR", 9999, ISO_SECTOR_SIZE, flags=0x02)
        raw[pos : pos + len(oob_rec)] = oob_rec
        pos += len(oob_rec)
        # Corrupt LBA 26 with an invalid rec_len = 10 (< 34)
        raw[26 * ISO_SECTOR_SIZE] = 10
        corrupt_rec = _dir_record(b"CORRUPT", 26, ISO_SECTOR_SIZE, flags=0x02)
        raw[pos : pos + len(corrupt_rec)] = corrupt_rec
        bad_iso.write_bytes(raw)

        # Register on a fresh server and verify neither drops the TCP connection.
        srv = ds.DriveServer(
            {
                "listen": "127.0.0.1",
                "port": 0,
                "allow": ["127.0.0.1"],
                "profiles": {"publisher": str(Path(self.tmp.name) / "publisher.key")},
                "workspaces": {
                    "BADISO": {"type": "iso", "path": str(bad_iso), "grants": ["publisher"]},
                    "MISSING": {
                        "type": "iso",
                        "path": str(Path(self.tmp.name) / "does_not_exist.iso"),
                        "grants": ["publisher"],
                    },
                    "GAMES": {
                        "type": "dir",
                        "path": str(self.folder),
                        "mode": "write",
                        "grants": ["publisher"],
                    },
                },
            }
        )
        srv.start()
        try:
            port = srv._sock.getsockname()[1]
            c = FrameClient(port, self.pub_key)
            try:
                # Server started cleanly despite MISSING ISO; GAMES still attaches.
                kind, status, _ = c.call(ds.OP_ATTACH, 0, ds.pack_string("GAMES"))
                self.assertEqual((kind, status), (ds.KIND_SUCCESS, 0))

                # Missing ISO returns clean DOS error frame on ATTACH, connection stays alive.
                kind, status, _ = c.call(ds.OP_ATTACH, 0, ds.pack_string("MISSING"))
                self.assertEqual((kind, status), (ds.KIND_ERROR, ds.ERR_READ_FAULT))

                # Malformed/OOB subdirectory causes ATTACH's count_hidden to return ERR_READ_FAULT
                # cleanly without dropping the TCP stream.
                kind, status, _ = c.call(ds.OP_ATTACH, 0, ds.pack_string("BADISO"))
                self.assertEqual((kind, status), (ds.KIND_ERROR, ds.ERR_READ_FAULT))

                # Connection is still alive and responsive after the error frames.
                kind, status, body = c.call(ds.OP_HEALTH, 0)
                self.assertEqual((kind, status), (ds.KIND_SUCCESS, 0))
                self.assertTrue(body.startswith(b"200 H1 "))
            finally:
                c.close()
        finally:
            srv.stop()


if __name__ == "__main__":
    unittest.main()
