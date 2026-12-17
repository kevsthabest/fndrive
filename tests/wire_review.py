"""Offline review fixtures only. No networking, DOS hooks, or filesystem operations."""
import struct
import unittest

HEADER = struct.Struct("<2sBBBBHIHH")
# Literal captures of the proposed bytes, independent of the packing expressions.
ATTACH = bytes.fromhex("46440101000000000100000007000000 050047414d4553")
READ = bytes.fromhex("4644011200010000020000000a000000 07000000 00010000 f601")
PROTECTED = bytes.fromhex("46440113020113000300000000000000")
TRUNCATE = bytes.fromhex("4644011300010000030000000a000000 07000000 00010000 0000")
HEALTH = b"200 H1" + b"".join(
    b" %08X" % n for n in (12,12,5,1,0,0,1,0,0,0,0,3178,0)
) + b"\r\n"


def frame(op, mapping, seq, body=b"", kind=0, status=0):
    return HEADER.pack(b"FD",1,op,kind,mapping,status,seq,len(body),0) + body


def check(raw, request=None):
    if len(raw) < HEADER.size:
        raise ValueError("incomplete header")
    magic,version,op,kind,mapping,status,seq,size,reserved = HEADER.unpack_from(raw)
    body = raw[HEADER.size:]
    if magic != b"FD" or version != 1 or reserved or not seq:
        raise ValueError("identity")
    if not (1 <= op <= 3 or 0x10 <= op <= 0x1d):
        raise ValueError("opcode")
    if mapping not in ((0,) if op in (1,3) else (1,2,3,4)):
        raise ValueError("mapping")
    if size > 512 or size != len(body):
        raise ValueError("length")
    if kind not in (0,1,2) or bool(status) != (kind == 2) or (status and size):
        raise ValueError("status")
    if request is None:
        if kind:
            raise ValueError("expected request")
        if op in (0x12,0x13):
            if size < 10:
                raise ValueError("short IO fields")
            handle,offset,count = struct.unpack_from("<IIH",body)
            if not handle or count > 502 or offset+count > 0xffffffff:
                raise ValueError("range")
            if op == 0x12 and (count == 0 or size != 10):
                raise ValueError("read")
            if op == 0x13 and size != 10+count:
                raise ValueError("write")
    else:
        if not kind or request != (op,mapping,seq):
            raise ValueError("unmatched reply")
    return op,mapping,seq


def read_fixture(raw, window):
    # Model D722 short counts. Each request is bounded by the header or
    # payload remaining, so the next frame cannot be consumed by mistake.
    pos = 0
    def take(count):
        nonlocal pos
        data = bytearray()
        while len(data) < count:
            wanted = min(256, count-len(data))
            actual = min(wanted, window, len(raw)-pos)
            if actual <= 0:
                raise ValueError("early EOF")
            data.extend(raw[pos:pos+actual])
            pos += actual
        return bytes(data)
    head = take(HEADER.size)
    size = HEADER.unpack(head)[7]
    if size > 512:
        raise ValueError("oversized body")
    return head + take(size), raw[pos:]


class Review(unittest.TestCase):
    def test_literal_bytes(self):
        self.assertEqual(HEADER.size,16)
        self.assertEqual(frame(1,0,1,b"\x05\x00GAMES"),ATTACH)
        self.assertEqual(frame(0x12,1,2,struct.pack("<IIH",7,256,502)),READ)
        self.assertEqual(frame(0x13,1,3,struct.pack("<IIH",7,256,0)),TRUNCATE)
        self.assertEqual(frame(0x13,1,3,kind=2,status=0x13),PROTECTED)
        check(PROTECTED,check(TRUNCATE))

    def test_window(self):
        data = bytes(range(251))*2
        write = frame(0x13,1,3,struct.pack("<IIH",7,256,len(data))+data)
        self.assertEqual(len(write),528)
        self.assertEqual(len(HEALTH),125)
        for raw,req in [(write,None),(frame(0x12,1,2,data,1),check(READ)),
                        (frame(3,0,4,HEALTH,1),(3,0,4))]:
            for window in range(1,257):
                received, tail = read_fixture(raw+ATTACH, window)
                self.assertEqual((received,tail),(raw,ATTACH))
                check(received,req)
            for cut in range(len(raw)):
                with self.assertRaises(ValueError):
                    check(raw[:cut],req)

    def test_pairing_and_eof(self):
        for mismatch in ((0x13,2,3),(0x13,1,2),(0x12,1,3)):
            with self.assertRaises(ValueError):
                check(PROTECTED,mismatch)
        eof = frame(0x12,1,2,kind=1)
        check(eof,check(READ))
        self.assertNotEqual(eof,frame(0x12,1,2,kind=2,status=2))

    def test_commit_close_and_seek(self):
        # Mode 0 closes, mode 1 flushes. Independent fixtures. The signed displacement is -7.
        for seq, body, literal in [
            (4, b"\x00", "46440115000100000400000005000000 0700000000"),
            (5, b"\x01", "46440115000100000500000005000000 0700000001"),
        ]:
            raw = bytes.fromhex(literal)
            self.assertEqual(frame(0x15,1,seq,struct.pack("<I",7)+body),raw)
            check(frame(0x15,1,seq,kind=1),check(raw))
        seek = bytes.fromhex("46440114000100000600000008000000 07000000 f9ffffff")
        self.assertEqual(frame(0x14,1,6,struct.pack("<Ii",7,-7)),seek)
        check(frame(0x14,1,6,struct.pack("<I",93),kind=1),check(seek))

    def test_dos_errors(self):
        for op, status in [(0x17,0x12),(0x13,0x70),(0x12,0x15),(0x12,0x06)]:
            raw = frame(op,1,7,kind=2,status=status)
            self.assertEqual(len(raw),16)
            self.assertEqual(raw[6:8],bytes([status,0]))
            check(raw,(op,1,7))

    def test_invalid(self):
        bad = [READ+b"x",TRUNCATE+b"\x00",frame(1,0,1,b"x"*513),
               frame(1,1,1),frame(0x12,0,2,READ[16:]),frame(3,0,0),
               frame(4,1,1),frame(1,0,1,status=5)]
        for index in (0,2,3,14,15):
            damaged = bytearray(READ)
            damaged[index] = 255
            bad.append(damaged)
        for h,offset,count in [(0,0,1),(1,0,503),(1,0xffffffff,1),(1,0,0)]:
            bad.append(frame(0x12,1,2,struct.pack("<IIH",h,offset,count)))
        bad.append(frame(0x13,1,2,struct.pack("<IIH",1,0,3)+b"xx"))
        for raw in bad:
            with self.assertRaises(ValueError):
                check(raw)
        for raw in (frame(0x13,1,3,b"x",2,19),frame(0x13,1,3,kind=2),
                    frame(0x13,1,3,kind=1,status=19)):
            with self.assertRaises(ValueError):
                check(raw,check(TRUNCATE))


if __name__ == "__main__":
    unittest.main()
