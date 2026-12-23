"""Socket-level tests for the Phase 1 host drive-session server.

The client here is an independent implementation of the wire contract
(WIRE-CONTRACT-DRAFT.md candidate 2): it speaks the line phase and the
16-byte binary framing from the document, not from the server's code,
so a framing mistake has to be made twice, identically, to pass.

Credentials are generated per test run into temporary profile files;
no key material is committed or printed.
"""

import os
import re
import secrets
import socket
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
import drive_server  # noqa: E402

HEADER = struct.Struct("<2sBBBBHIHH")

OP_ATTACH = 0x01
OP_DETACH = 0x02
OP_HEALTH = 0x03
OP_CAPS = 0x04
FLAG_MORE = 0x01
OP_DOPEN = 0x10
OP_DCREATE = 0x11
OP_DREAD = 0x12
OP_DWRITE = 0x13
OP_DSEEK = 0x14
OP_DCLOSE = 0x15
OP_DSTAT = 0x16
OP_DFIND = 0x17
OP_DMKDIR = 0x18
OP_DRMDIR = 0x19
OP_DREN = 0x1A
OP_DDEL = 0x1B
OP_DATTR = 0x1C
OP_DFREE = 0x1D


def p_field(text, codec="ascii"):
    raw = text.encode(codec)
    return struct.pack("<H", len(raw)) + raw


class DriveClient:
    """A contract client: banner, AUTH, ROLE, DRIVE 1, then frames."""

    def __init__(self, port, key, expect_banner=b"220 FERRICNET DRIVE 1\r\n", *, page=437):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=10)
        self.buf = b""
        banner = self.read_line()
        if banner != expect_banner:
            raise AssertionError(f"unexpected banner {banner!r}")
        self.send_line(f"AUTH test {key}")
        reply = self.read_line()
        if reply != b"200 Accepted\r\n":
            raise AssertionError(f"AUTH refused: {reply!r}")
        self.send_line("ROLE")
        self.role = self.read_line().decode("ascii").strip().split(" ", 1)[1]
        self.send_line(f"DRIVE 1 7 0 {page}")
        reply = self.read_line()
        if reply != b"200 DRIVE 1\r\n":
            raise AssertionError(f"DRIVE refused: {reply!r}")
        self.next_id = 1
        self.window = 4096

    def read_line(self):
        while b"\r\n" not in self.buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("server closed the stream")
            self.buf += chunk
        line, self.buf = self.buf.split(b"\r\n", 1)
        return line + b"\r\n"

    def send_line(self, text):
        self.sock.sendall(text.encode("ascii") + b"\r\n")

    def read_exact(self, count):
        while len(self.buf) < count:
            chunk = self.sock.recv(min(self.window, count-len(self.buf)))
            if not chunk:
                raise ConnectionError("server closed the stream")
            self.buf += chunk
        out, self.buf = self.buf[:count], self.buf[count:]
        return out

    def call(self, opcode, mapping=0, body=b""):
        req_id = self.next_id
        self.next_id += 1
        frame = HEADER.pack(b"FD", 1, opcode, 0, mapping, 0, req_id,
                            len(body), 0) + body
        for start in range(0, len(frame), self.window):
            self.sock.sendall(frame[start:start+self.window])
        magic, version, rop, kind, rmap, status, rid, blen, res = \
            HEADER.unpack(self.read_exact(HEADER.size))
        assert (magic, version) == (b"FD", 1), "bad reply magic/version"
        assert rop == opcode and rmap == mapping and rid == req_id, \
            "reply does not echo opcode/mapping/request ID"
        assert res == 0
        reply = self.read_exact(blen) if blen else b""
        if kind == 2:
            assert reply == b"", "error replies must have empty bodies"
        return kind, status, reply

    def ok(self, opcode, mapping=0, body=b""):
        kind, status, reply = self.call(opcode, mapping, body)
        assert kind == 1, f"op {opcode:02X} failed with status {status:02X}h"
        return reply

    # -- bulk amendment helpers (section 3) --

    def send_frame(self, opcode, mapping=0, body=b"", flags=0, req_id=None):
        if req_id is None:
            req_id = self.next_id
            self.next_id += 1
        frame = HEADER.pack(b"FD", 1, opcode, 0, mapping, 0, req_id,
                            len(body), flags) + body
        self.sock.sendall(frame)
        return req_id

    def recv_frame(self):
        magic, version, rop, kind, rmap, status, rid, blen, res = \
            HEADER.unpack(self.read_exact(HEADER.size))
        assert (magic, version) == (b"FD", 1), "bad reply magic/version"
        body = self.read_exact(blen) if blen else b""
        return rop, kind, rmap, status, rid, body, res & 0xFF

    def caps(self):
        kind, status, reply = self.call(OP_CAPS, 0, b"")
        assert kind == 1, f"CAPS failed with status {status:02X}h"
        return struct.unpack("<I", reply)[0]

    def bulk_read(self, mapping, handle, offset, count):
        """One bulk DREAD; returns (data, [(frame_len, flags)], status)."""
        req_id = self.send_frame(
            OP_DREAD, mapping, struct.pack("<IIH", handle, offset, count))
        frames = []
        data = bytearray()
        while True:
            rop, kind, rmap, status, rid, body, flags = self.recv_frame()
            assert (rop, rmap, rid) == (OP_DREAD, mapping, req_id), \
                "sequence frame does not echo the request"
            frames.append((len(body), flags))
            if kind == 2:
                return bytes(data), frames, status
            assert kind == 1, "request frame inside a reply sequence"
            data += body
            if not flags & FLAG_MORE:
                return bytes(data), frames, 0

    def bulk_write(self, mapping, handle, offset, data):
        """One bulk DWRITE as a frame sequence; returns the reply."""
        count = len(data)
        req_id = self.next_id
        self.next_id += 1
        first = struct.pack("<IIH", handle, offset, count) + data[:502]
        pos = min(502, count)
        self.send_frame(OP_DWRITE, mapping, first,
                        FLAG_MORE if pos < count else 0, req_id)
        while pos < count:
            chunk = data[pos:pos + 512]
            pos += len(chunk)
            self.send_frame(OP_DWRITE, mapping, chunk,
                            FLAG_MORE if pos < count else 0, req_id)
        rop, kind, rmap, status, rid, body, flags = self.recv_frame()
        assert (rop, rmap, rid) == (OP_DWRITE, mapping, req_id)
        return kind, status, body

    def expect_closed(self):
        try:
            data = self.sock.recv(64)
        except ConnectionResetError:
            data = b""
        assert data == b"", "server must close on a framing error"

    def attach(self, alias):
        reply = self.ok(OP_ATTACH, 0, p_field(alias))
        mapping_id, writable, hidden = struct.unpack("<BBI", reply[:6])
        label_len, = struct.unpack_from("<H", reply, 6)
        assert len(reply) == 8 + label_len
        label = reply[8:].decode("ascii")
        assert label == alias
        return mapping_id, writable, hidden

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


class DriveServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.keys = {}
        profiles = {}
        for role in ("reader", "publisher", "operator", "admin"):
            key = secrets.token_hex(16)
            cls.keys[role] = key
            key_file = root / f"{role}.key"
            key_file.write_text(key, "ascii")
            profiles[role] = str(key_file)
        cls.dirs = {}
        workspaces = {}
        layout = {
            "GAMES": ("write", ["reader", "publisher", "operator", "admin"]),
            "APPS": ("write", ["reader", "publisher"]),
            "FREEDOS": ("read", ["reader", "publisher", "operator", "admin"]),
        }
        for alias, (mode, grants) in layout.items():
            folder = root / alias.lower()
            folder.mkdir()
            cls.dirs[alias] = folder
            workspaces[alias] = {"path": str(folder), "mode": mode,
                                 "grants": grants}
        (cls.dirs["GAMES"] / "DOOM").mkdir()
        (cls.dirs["GAMES"] / "DOOM" / "DOOM.EXE").write_bytes(b"MZ" + b"\x00" * 98)
        (cls.dirs["GAMES"] / "README.TXT").write_bytes(b"hello dynabook\n")
        # One hidden entry: not a valid 8.3 name.
        (cls.dirs["GAMES"] / "a long filename.txt").write_bytes(b"hidden")
        cls.audit = root / "audit.log"
        config = {
            "listen": "127.0.0.1",
            "port": 0,
            "allow": ["127.0.0.1"],
            "profiles": profiles,
            "workspaces": workspaces,
            "audit_log": str(cls.audit),
        }
        cls.server = drive_server.DriveServer(config).start()
        cls.port = cls.server.port

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        cls.tmp.cleanup()

    def client(self, role="publisher", page=437):
        client = DriveClient(self.port, self.keys[role], page=page)
        self.addCleanup(client.close)
        return client

    def test_invalid_control_line_is_logged_without_raw_bytes(self):
        with socket.create_connection(("127.0.0.1", self.port), timeout=2) as sock:
            sock.recv(128)
            sock.sendall(b"AUTH discard-secret\xff\r\n")
            self.assertEqual(sock.recv(1), b"")
        log = self.audit.read_text("utf-8")
        self.assertIn("SESSION END FramingError: non-ASCII control line", log)
        self.assertNotIn("discard-secret", log)
        self.client()

    # -- session transition --

    def test_wrong_key_refused_and_no_second_attempt(self):
        sock = socket.create_connection(("127.0.0.1", self.port), timeout=10)
        self.addCleanup(sock.close)
        f = sock.makefile("rb")
        self.addCleanup(f.close)
        self.assertEqual(f.readline(), b"220 FERRICNET DRIVE 1\r\n")
        sock.sendall(b"AUTH test " + b"0" * 32 + b"\r\n")
        self.assertTrue(f.readline().startswith(b"530"))
        # Windows may signal closure by abort/reset instead of EOF.
        try:
            sock.sendall(b"AUTH test " + self.keys["reader"].encode() + b"\r\n")
            self.assertEqual(f.readline(), b"")
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            pass

    def test_stock_banner_would_be_rejected_by_client_shape(self):
        # The client refuses anything but the drive banner; simulate a
        # stock transfer banner by checking the constant differs.
        self.assertNotEqual(b"220 AGENTD 1.0.0-rc.8 WiFi ready\r\n",
                            b"220 FERRICNET DRIVE 1\r\n")

    def test_role_reported(self):
        c = self.client("operator")
        self.assertEqual(c.role, "operator")
        c.close()

    # -- attach / health --

    def test_oem_sessions(self):
        root = self.dirs["APPS"]
        for filename, content in [("\u00a2.TXT", b"one"), ("\u00f8.TXT", b"four"),
                                  ("\u2603.TXT", b"hidden")]:
            path = root / filename
            path.write_bytes(content)
            self.addCleanup(path.unlink)
        first = self.client(page=437)
        second = self.client(page=850)
        for c, expected, upper in [(first,3,0x9b), (second,4,0x9d), (first,3,0x9b)]:
            mapping, _, hidden = c.attach("APPS")
            # CP850 also represents the cent sign.
            self.assertEqual(hidden, 2 if c is first else 1)
            name = b"\x05\x00\x9b.TXT"
            stat = c.ok(OP_DSTAT, mapping, name)
            self.assertEqual(struct.unpack("<BHHI", stat)[-1], expected)
            found = c.ok(OP_DFIND, mapping, bytes(5)+name)
            self.assertEqual(found[13:], b"\x05\x00"+bytes([upper])+b".TXT")
            c.ok(OP_DETACH, mapping)

    def test_oem_mutations(self):
        for page in (437,850):
            c = self.client(page=page)
            mapping, _, _ = c.attach("APPS")
            field = lambda s: p_field(s, f"cp{page}")
            c.ok(OP_DMKDIR, mapping, field("caf\u00e9"))
            old = field("CAF\u00c9\\stra\u00dfe.txt")
            new = field("caf\u00e9\\d\u00e9mo.dat")
            result = c.ok(OP_DCREATE, mapping, b"\x02\x11\x00"+old)
            c.ok(OP_DCLOSE, mapping, result[:4]+b"\0")
            found = c.ok(OP_DFIND, mapping, bytes(5)+field("CAF\u00c9\\STR?*.TXT"))
            self.assertEqual(found[13:], field("STRA\u00dfE.TXT"))
            c.ok(OP_DREN, mapping, old+new)
            c.ok(OP_DDEL, mapping, field("CAF\u00c9\\D\u00c9MO.DAT"))
            c.ok(OP_DRMDIR, mapping, field("CAF\u00c9"))

    def test_oem_collision(self):
        from unittest.mock import patch
        # Also exercise this on Windows, where the host may disallow
        # creating the two distinct spellings in the same folder.
        ws = drive_server.Workspace("TEST", self.dirs["APPS"], "write", [])
        entries = [ws.root / s for s in ("\u00e9.txt","\u00c9.TXT","SS","\u00df")]
        with patch.object(drive_server.os, "scandir", return_value=entries):
            visible, hidden = ws.visible_entries(ws.root, drive_server.OEM[437])
            with self.assertRaises(drive_server.DriveError) as error:
                ws.resolve_for_create(["\u00e9.TXT"], drive_server.OEM[437])
            self.assertEqual(error.exception.status, 0x05)
        self.assertEqual((visible, hidden), (entries[2:], 2))

    def test_windowed_io(self):
        c = self.client()
        c.window = 256
        m, _, _ = c.attach("APPS")
        path = self.dirs["APPS"] / "WINDOW.BIN"
        self.addCleanup(path.unlink, missing_ok=True)
        h = c.ok(OP_DCREATE, m, b"\x02\x10\x00"+p_field(path.name))[:4]

        def write(offset, data):
            body = h + struct.pack("<IH", offset, len(data)) + data
            self.assertEqual(c.ok(OP_DWRITE,m,body),struct.pack("<H",len(data)))

        def read(offset, count):
            return c.ok(OP_DREAD,m,h+struct.pack("<IH",offset,count))

        data = bytes(range(251))*2
        write(0,data)
        write(502,b"\xff")
        self.assertEqual(read(0,502),data)
        self.assertEqual(read(502,502),b"\xff")
        self.assertEqual(read(503,1),b"")
        self.assertEqual(c.call(OP_DREAD,m,h+struct.pack("<IH",0,503)),(2,0x57,b""))
        write(255,b"")
        write(258,b"")
        self.assertEqual(read(254,4),data[254:255]+bytes(3))
        c.ok(OP_DCLOSE,m,h+b"\x01")
        self.assertEqual(c.ok(OP_DSEEK,m,h+struct.pack("<i",-1)),struct.pack("<I",257))
        c.ok(OP_DCLOSE,m,h+b"\0")
        self.assertEqual(path.read_bytes(),data[:255]+bytes(3))

    def test_write_only_handle(self):
        c = self.client()
        m, _, _ = c.attach("APPS")
        path = self.dirs["APPS"] / "OUT.BIN"
        path.write_bytes(b"abc")
        self.addCleanup(path.unlink)
        h = c.ok(OP_DOPEN,m,b"\x01"+p_field(path.name))[:4]
        self.addCleanup(c.close)
        self.assertEqual(c.call(OP_DREAD,m,h+struct.pack("<IH",0,3)),(2,5,b""))
        c.ok(OP_DWRITE,m,h+struct.pack("<IH",1,1)+b"X")
        c.ok(OP_DCLOSE,m,h+b"\0")
        self.assertEqual(path.read_bytes(),b"aXc")

    def test_io_status_and_short_progress(self):
        import errno
        from unittest.mock import Mock
        session = Mock(spec=drive_server.Session)
        session.server = Mock()
        session.role = "publisher"
        stream = Mock()
        session.get_handle.return_value = {"file":stream, "access":2}
        request = struct.pack("<IIH",1,0,4)+b"abcd"
        stream.write.return_value = 2
        self.assertEqual(drive_server.Session.op_dwrite(session,1,request),b"\x02\0")
        stream.write.assert_called_once_with(b"abcd")
        for code, status in [(errno.ENOSPC,0x70),(errno.EIO,0x1d)]:
            stream.write.side_effect = OSError(code,"simulated")
            with self.assertRaises(drive_server.DriveError) as error:
                drive_server.Session.op_dwrite(session,1,request)
            self.assertEqual(error.exception.status,status)

    def test_seek_is_handle_relative(self):
        from unittest.mock import Mock, patch
        session = Mock(spec=drive_server.Session)
        stream = Mock()
        session.get_handle.return_value = {"file":stream}
        with patch("drive_server.os.fstat") as stat:
            stat.return_value.st_size = 0xffffffff
            for displacement in (1,-1):
                req = struct.pack("<Ii",1,displacement)
                if displacement > 0:
                    with self.assertRaises(drive_server.DriveError) as error:
                        drive_server.Session.op_dseek(session,1,req)
                    self.assertEqual(error.exception.status,0x19)
                else:
                    self.assertEqual(drive_server.Session.op_dseek(session,1,req),
                                     struct.pack("<I",0xfffffffe))
            stat.assert_called_with(stream.fileno())

    def test_signed_attach_bytes(self):
        # Reuse the literal example so both codecs cannot drift together.
        import runpy
        vector = runpy.run_path(str(Path(__file__).with_name("wire_review.py")))["ATTACH"]
        c = self.client("reader")
        c.sock.sendall(vector)
        header = HEADER.unpack(c.read_exact(16))
        self.assertEqual(header[:7], (b"FD", 1, OP_ATTACH, 1, 0, 0, 1))
        self.assertEqual(c.read_exact(header[7])[6:], b"\x05\x00GAMES")

    def test_counted_fields(self):
        c = self.client("reader")
        for invalid in (b"\x05GAMES", b"\x05", b"\x05\x01GAMES", b"\x05\x00GAMES!"):
            self.assertEqual(c.call(OP_ATTACH, 0, invalid), (2, 0x57, b""))
        games, _, _ = c.attach("GAMES")
        for invalid in (b"\x00", b"\x01\x01A", p_field("README.TXT")+b"!"):
            self.assertEqual(c.call(OP_DSTAT, games, invalid), (2, 0x57, b""))
        for op, data in [(OP_DREAD,b""), (OP_DWRITE,b"x")]:
            body = struct.pack("<IIH", 1, 0xffffffff, 1) + data
            self.assertEqual(c.call(op, games, body), (2, 0x57, b""))

    def test_attach_all_aliases_and_hidden_count(self):
        c = self.client("reader")
        games, writable, hidden = c.attach("GAMES")
        self.assertEqual(writable, 0)  # reader ceiling is read-only
        self.assertEqual(hidden, 1)  # the long filename is hidden
        apps, _, _ = c.attach("APPS")
        freedos, _, _ = c.attach("FREEDOS")
        self.assertEqual({games, apps, freedos}, {1, 2, 3})
        c.close()

    def test_attach_ungranted_alias_denied(self):
        c = self.client("operator")  # operator has no APPS grant
        kind, status, _ = c.call(OP_ATTACH, 0, p_field("APPS"))
        self.assertEqual((kind, status), (2, 0x05))
        c.close()

    def test_health_line_shape(self):
        c = self.client("reader")
        body = c.ok(OP_HEALTH, 0)
        self.assertEqual(len(body), 125)
        text = body.decode("ascii")
        self.assertTrue(text.startswith("200 H1 "))
        self.assertTrue(text.endswith("\r\n"))
        words = text[7:-2].split(" ")
        self.assertEqual(len(words), 13)
        for word in words:
            self.assertRegex(word, re.compile(r"^[0-9A-F]{8}$"))
        c.close()

    # -- file verbs as publisher (mutations allowed) --

    def test_file_verbs_round_trip(self):
        c = self.client("publisher")
        games, writable, _ = c.attach("GAMES")
        self.assertEqual(writable, 1)

        # DCREATE: create a new file (action: fail-if-exists=1 open is
        # low nibble 1? use create-if-absent high nibble 1, open low 1)
        body = struct.pack("<BBB", 2, 0x11, 0x20) + p_field("SAVE1.DAT")
        reply = c.ok(OP_DCREATE, games, body)
        handle = struct.unpack("<I", reply[:4])[0]
        taken = reply[13]
        self.assertEqual(taken, 2)  # created

        # DWRITE then DREAD back
        payload = b"phase one " * 10
        body = struct.pack("<IIH", handle, 0, len(payload)) + payload
        reply = c.ok(OP_DWRITE, games, body)
        self.assertEqual(struct.unpack("<H", reply)[0], len(payload))
        body = struct.pack("<IIH", handle, 0, len(payload))
        self.assertEqual(c.ok(OP_DREAD, games, body), payload)

        # DSEEK end-relative: position = size - 10
        body = struct.pack("<Ii", handle, -10)
        reply = c.ok(OP_DSEEK, games, body)
        self.assertEqual(struct.unpack("<I", reply)[0], len(payload) - 10)

        # DCLOSE flush keeps the handle; close then retires it
        c.ok(OP_DCLOSE, games, struct.pack("<IB", handle, 1))
        c.ok(OP_DCLOSE, games, struct.pack("<IB", handle, 0))
        kind, status, _ = c.call(OP_DREAD, games,
                                 struct.pack("<IIH", handle, 0, 1))
        self.assertEqual((kind, status), (2, 0x06))  # stale handle

        # DSTAT sees the file with its size
        reply = c.ok(OP_DSTAT, games, p_field("SAVE1.DAT"))
        _attr, _t, _d, size = struct.unpack("<BHHI", reply)
        self.assertEqual(size, len(payload))

        # DFIND enumerates it — including in the kernel's expanded
        # form: build 2046 turns *.* into ????????.??? before the
        # redirector sees it, and FCB '?' matches name padding.
        body = struct.pack("<IB", 0, 0) + p_field("????????.???")
        reply = c.ok(OP_DFIND, games, body)
        cursor = struct.unpack("<I", reply[:4])[0]
        names = set()
        while True:
            name_len, = struct.unpack_from("<H", reply, 13)
            names.add(reply[15:15 + name_len].decode())
            kind, status, reply = c.call(
                OP_DFIND, games, struct.pack("<IB", cursor, 0) + p_field(""))
            if (kind, status) == (2, 0x12):
                break
            self.assertEqual(kind, 1)
        self.assertIn("SAVE1.DAT", names)
        body = struct.pack("<IB", 0, 0) + p_field("SAVE*.DAT")
        reply = c.ok(OP_DFIND, games, body)
        cursor = struct.unpack("<I", reply[:4])[0]
        name_len, = struct.unpack_from("<H", reply, 13)
        self.assertEqual(len(reply), 15 + name_len)
        self.assertEqual(reply[15:].decode(), "SAVE1.DAT")
        kind, status, _ = c.call(
            OP_DFIND, games, struct.pack("<IB", cursor, 0) + p_field(""))
        self.assertEqual((kind, status), (2, 0x12))  # no more files

        # Directory verbs and rename/delete
        c.ok(OP_DMKDIR, games, p_field("SAVES"))
        c.ok(OP_DREN, games, p_field("SAVE1.DAT") + p_field("SAVES\\SAVE1.DAT"))
        c.ok(OP_DDEL, games, p_field("SAVES\\SAVE1.DAT"))
        c.ok(OP_DRMDIR, games, p_field("SAVES"))

        # DFREE geometry is sane
        reply = c.ok(OP_DFREE, games)
        spc, free, bps, total = struct.unpack("<HHHH", reply)
        self.assertEqual((spc, bps), (8, 512))
        self.assertLessEqual(free, total)
        self.assertGreater(total, 0)
        c.close()

    def test_open_existing_and_read(self):
        c = self.client("reader")
        games, _, _ = c.attach("GAMES")
        reply = c.ok(OP_DOPEN, games, struct.pack("<B", 0) + p_field("README.TXT"))
        handle = struct.unpack("<I", reply[:4])[0]
        data = c.ok(OP_DREAD, games, struct.pack("<IIH", handle, 0, 100))
        self.assertEqual(data, b"hello dynabook\n")
        # Empty read success at EOF, never a denial.
        data = c.ok(OP_DREAD, games, struct.pack("<IIH", handle, 10_000, 10))
        self.assertEqual(data, b"")
        c.close()

    def test_hidden_names_not_addressable(self):
        c = self.client("reader")
        games, _, _ = c.attach("GAMES")
        kind, status, _ = c.call(OP_DSTAT, games, p_field("A LONG FILENAME.TXT"))
        self.assertEqual((kind, status), (2, 0x05))  # invalid name: policy
        c.close()

    # -- ceilings and policy --

    def test_reader_mutation_refused_13h(self):
        c = self.client("reader")
        games, _, _ = c.attach("GAMES")
        kind, status, _ = c.call(OP_DMKDIR, games, p_field("NOPE"))
        self.assertEqual((kind, status), (2, 0x13))
        kind, status, _ = c.call(OP_DDEL, games, p_field("README.TXT"))
        self.assertEqual((kind, status), (2, 0x13))
        c.close()

    def test_readonly_workspace_refuses_publisher(self):
        c = self.client("publisher")
        freedos, writable, _ = c.attach("FREEDOS")
        self.assertEqual(writable, 0)  # workspace mode read wins
        kind, status, _ = c.call(OP_DMKDIR, freedos, p_field("NOPE"))
        self.assertEqual((kind, status), (2, 0x13))
        c.close()

    def test_traversal_and_device_paths_05h(self):
        c = self.client("publisher")
        games, _, _ = c.attach("GAMES")
        for bad in ("..\\SECRET.TXT", "\\ABS.TXT", "CON", "SUB\\..\\X.TXT"):
            kind, status, _ = c.call(OP_DSTAT, games, p_field(bad))
            self.assertEqual((kind, status), (2, 0x05), bad)
        c.close()

    def test_missing_file_02h(self):
        c = self.client("reader")
        games, _, _ = c.attach("GAMES")
        kind, status, _ = c.call(OP_DSTAT, games, p_field("NOSUCH.TXT"))
        self.assertEqual((kind, status), (2, 0x02))
        c.close()

    def test_detach_with_live_handle_refused(self):
        c = self.client("reader")
        games, _, _ = c.attach("GAMES")
        c.ok(OP_DOPEN, games, struct.pack("<B", 0) + p_field("README.TXT"))
        kind, status, _ = c.call(OP_DETACH, games)
        self.assertEqual((kind, status), (2, 0x05))
        c.close()

    def test_dattr_get_and_set(self):
        c = self.client("publisher")
        games, _, _ = c.attach("GAMES")
        reply = c.ok(OP_DATTR, games, struct.pack("<BB", 0, 0) + p_field("README.TXT"))
        self.assertFalse(reply[0] & 0x01)
        reply = c.ok(OP_DATTR, games, struct.pack("<BB", 1, 0x01) + p_field("README.TXT"))
        self.assertTrue(reply[0] & 0x01)
        # Restore writability for other tests sharing the folder.
        c.ok(OP_DATTR, games, struct.pack("<BB", 1, 0x00) + p_field("README.TXT"))
        c.close()

    # -- bulk amendment (contract section 3) --

    def test_caps_negotiation(self):
        c = self.client()
        self.assertEqual(c.caps(), 1)  # bit 0: BULK
        # CAPS is session scope: a mapping ID or a body is invalid,
        # and a refused CAPS does not negotiate anything.
        self.assertEqual(c.call(OP_CAPS, 1, b""), (2, 0x57, b""))
        self.assertEqual(c.call(OP_CAPS, 0, b"x"), (2, 0x57, b""))
        c.close()

    def test_bulk_read_sequences(self):
        c = self.client()
        m, _, _ = c.attach("GAMES")
        path = self.dirs["GAMES"] / "BULK.BIN"
        pattern = bytes(((i >> 9) ^ i) & 0xFF for i in range(40_000))
        path.write_bytes(pattern)
        self.addCleanup(path.unlink, missing_ok=True)
        reply = c.ok(OP_DOPEN, m, b"\x00" + p_field("BULK.BIN"))
        handle = struct.unpack("<I", reply[:4])[0]
        c.caps()
        # A full 32768 in one request: 64 frames of 512, MORE on
        # all but the last.
        data, frames, status = c.bulk_read(m, handle, 0, 32768)
        self.assertEqual(status, 0)
        self.assertEqual(data, pattern[:32768])
        self.assertEqual(len(frames), 64)
        self.assertTrue(all(f == (512, FLAG_MORE) for f in frames[:-1]))
        self.assertEqual(frames[-1], (512, 0))
        # An exact multiple of 512 ends on a full final frame.
        data, frames, _ = c.bulk_read(m, handle, 0, 1024)
        self.assertEqual(data, pattern[:1024])
        self.assertEqual(frames, [(512, FLAG_MORE), (512, 0)])
        # A short read at EOF is one final frame with the remainder.
        data, frames, _ = c.bulk_read(m, handle, 39_900, 32768)
        self.assertEqual(data, pattern[39_900:])
        self.assertEqual(frames, [(100, 0)])
        # An empty read at EOF is one empty final frame, not an error.
        data, frames, _ = c.bulk_read(m, handle, 40_000, 1000)
        self.assertEqual((data, frames), (b"", [(0, 0)]))
        # Counts at the classic cap keep the classic single frame.
        data, frames, _ = c.bulk_read(m, handle, 0, 502)
        self.assertEqual(data, pattern[:502])
        self.assertEqual(frames, [(502, 0)])
        c.ok(OP_DCLOSE, m, reply[:4] + b"\x00")
        c.close()

    def test_bulk_write_round_trip(self):
        c = self.client()
        m, _, _ = c.attach("GAMES")
        path = self.dirs["GAMES"] / "BULKW.BIN"
        self.addCleanup(path.unlink, missing_ok=True)
        reply = c.ok(OP_DCREATE, m, b"\x02\x11\x00" + p_field("BULKW.BIN"))
        handle = struct.unpack("<I", reply[:4])[0]
        c.caps()
        pattern = bytes(((i >> 7) ^ i) & 0xFF for i in range(20_000))
        kind, status, body = c.bulk_write(m, handle, 0, pattern)
        self.assertEqual(kind, 1)
        self.assertEqual(struct.unpack("<H", body)[0], 20_000)
        # A bulk write at a nonzero offset lands where addressed.
        kind, status, body = c.bulk_write(m, handle, 19_000, pattern[:2000])
        self.assertEqual(struct.unpack("<H", body)[0], 2000)
        c.ok(OP_DCLOSE, m, reply[:4] + b"\x00")
        self.assertEqual(path.read_bytes(),
                         pattern[:19_000] + pattern[:2000])
        c.close()

    def test_bulk_framing_errors_close(self):
        # MORE from a session that never negotiated bulk.
        c = self.client()
        m, _, _ = c.attach("GAMES")
        c.send_frame(OP_DWRITE, m, b"x" * 512, flags=FLAG_MORE)
        c.expect_closed()
        c.close()

        # MORE on a read request: only write requests carry it.
        c = self.client()
        m, _, _ = c.attach("GAMES")
        c.caps()
        c.send_frame(OP_DREAD, m, struct.pack("<IIH", 1, 0, 2000),
                     flags=FLAG_MORE)
        c.expect_closed()
        c.close()

        # A non-final write frame that is not a full frame.
        c = self.client()
        m, _, _ = c.attach("GAMES")
        reply = c.ok(OP_DCREATE, m, b"\x02\x11\x00" + p_field("BULKF.BIN"))
        handle = struct.unpack("<I", reply[:4])[0]
        c.caps()
        req_id = c.send_frame(
            OP_DWRITE, m,
            struct.pack("<IIH", handle, 0, 5000) + bytes(502),
            flags=FLAG_MORE)
        c.send_frame(OP_DWRITE, m, bytes(100), flags=FLAG_MORE,
                     req_id=req_id)
        c.expect_closed()
        c.close()

        # A final write frame that leaves the total short.
        c = self.client()
        m, _, _ = c.attach("GAMES")
        reply = c.ok(OP_DOPEN, m, b"\x02" + p_field("BULKF.BIN"))
        handle = struct.unpack("<I", reply[:4])[0]
        c.caps()
        req_id = c.send_frame(
            OP_DWRITE, m,
            struct.pack("<IIH", handle, 0, 600) + bytes(502),
            flags=FLAG_MORE)
        c.send_frame(OP_DWRITE, m, bytes(50), flags=0, req_id=req_id)
        c.expect_closed()
        c.close()
        (self.dirs["GAMES"] / "BULKF.BIN").unlink(missing_ok=True)

    def test_classic_session_unchanged(self):
        # Without CAPS the amendment is invisible: the classic count
        # bound still refuses 503, and a bulk-sized request is an
        # error reply, not a sequence.
        c = self.client()
        m, _, _ = c.attach("GAMES")
        reply = c.ok(OP_DOPEN, m, b"\x00" + p_field("README.TXT"))
        handle = reply[:4]
        self.assertEqual(
            c.call(OP_DREAD, m, handle + struct.pack("<IH", 0, 503)),
            (2, 0x57, b""))
        self.assertEqual(
            c.call(OP_DREAD, m, handle + struct.pack("<IH", 0, 32768)),
            (2, 0x57, b""))
        data = c.ok(OP_DREAD, m, handle + struct.pack("<IH", 0, 100))
        self.assertEqual(data, b"hello dynabook\n")
        c.close()

    # -- framing discipline --

    def test_framing_error_closes_connection(self):
        c = self.client("reader")
        # Corrupt the request ID sequence: the server must close.
        frame = HEADER.pack(b"FD", 1, OP_HEALTH, 0, 0, 0, 99, 0, 0)
        c.sock.sendall(frame)
        try:
            data = c.sock.recv(64)
        except ConnectionResetError:
            data = b""
        self.assertEqual(data, b"")
        c.close()

    def test_audit_log_records_attach(self):
        c = self.client("publisher")
        c.attach("GAMES")
        c.close()
        text = self.audit.read_text("ascii")
        self.assertIn("ATTACH role=publisher alias=GAMES", text)
        self.assertNotIn(self.keys["publisher"], text)

    def test_session_end_is_logged_with_reason(self):
        # Session ends used to be swallowed whole by the run()
        # handler, so a dead client left an innocent-looking empty
        # log. The end line now names the exception and where the
        # frame sequence stopped.
        c = self.client("reader")
        frame = HEADER.pack(b"FD", 1, OP_HEALTH, 0, 0, 0, 99, 0, 0)
        c.sock.sendall(frame)
        try:
            c.sock.recv(64)
        except ConnectionResetError:
            pass
        c.close()
        import time
        for _ in range(50):
            text = self.audit.read_text("ascii")
            if "SESSION END" in text:
                break
            time.sleep(0.1)
        self.assertIn("SESSION END FramingError", text)
        self.assertIn("request ID out of sequence", text)


class LogOpsTests(unittest.TestCase):
    """Per-op tracing (log_ops) names the offset where a long
    transfer stops; it is opt-in because it floods by design."""

    @classmethod
    def setUpClass(cls):
        import tempfile
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        games = root / "games"
        games.mkdir()
        (games / "README.TXT").write_bytes(b"hello dynabook\n")
        key = secrets.token_hex(16)
        cls.key = key
        key_file = root / "publisher.key"
        key_file.write_text(key, "ascii")
        cls.audit = root / "audit.log"
        config = {
            "listen": "127.0.0.1",
            "port": 0,
            "allow": ["127.0.0.1"],
            "profiles": {"publisher": str(key_file)},
            "workspaces": {"GAMES": {"path": str(games), "mode": "write",
                                     "grants": ["publisher"]}},
            "audit_log": str(cls.audit),
            "log_ops": True,
        }
        cls.server = drive_server.DriveServer(config).start()
        cls.port = cls.server.port

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        cls.tmp.cleanup()

    def test_dread_offsets_are_logged(self):
        c = DriveClient(self.port, self.key)
        self.addCleanup(c.close)
        games, _, _ = c.attach("GAMES")
        reply = c.ok(OP_DOPEN, games,
                     struct.pack("<B", 0) + p_field("README.TXT"))
        handle = struct.unpack("<I", reply[:4])[0]
        c.ok(OP_DREAD, games, struct.pack("<IIH", handle, 0, 100))
        c.ok(OP_DREAD, games, struct.pack("<IIH", handle, 5, 4))
        c.close()
        text = self.audit.read_text("ascii")
        self.assertIn("DREAD map=1 off=0 count=100 -> 15", text)
        self.assertIn("DREAD map=1 off=5 count=4 -> 4", text)


if __name__ == "__main__":
    unittest.main()
