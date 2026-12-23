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


def frame(op, mapping, seq, body=b"", kind=0, status=0, flags=0):
    return HEADER.pack(b"FD",1,op,kind,mapping,status,seq,len(body),flags) + body


def check(raw, request=None):
    if len(raw) < HEADER.size:
        raise ValueError("incomplete header")
    magic,version,op,kind,mapping,status,seq,size,reserved = HEADER.unpack_from(raw)
    body = raw[HEADER.size:]
    if magic != b"FD" or version != 1 or reserved or not seq:
        raise ValueError("identity")
    if not (1 <= op <= 4 or 0x10 <= op <= 0x1d):
        raise ValueError("opcode")
    if mapping not in ((0,) if op in (1,3,4) else (1,2,3,4)):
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


def parse_frame(raw):
    """Split one frame into its fields, enforcing the grammar both
    modes share: identity, the reserved byte staying zero, flags
    carrying at most MORE, and the length matching the bytes."""
    if len(raw) < HEADER.size:
        raise ValueError("incomplete header")
    magic,version,op,kind,mapping,status,seq,size,reserved = \
        HEADER.unpack_from(raw)
    body = raw[HEADER.size:]
    if magic != b"FD" or version != 1 or not seq:
        raise ValueError("identity")
    if reserved >> 8 or reserved & 0xFE:
        raise ValueError("reserved or unknown flag bits")
    if size > 512 or size != len(body):
        raise ValueError("length")
    if kind not in (0,1,2) or bool(status) != (kind == 2) or (status and size):
        raise ValueError("status")
    return op,kind,mapping,status,seq,body,reserved & 1


def check_bulk_read(request, frames, negotiated=True):
    """Validate one bulk DREAD reply sequence against its request.

    Returns ("ok", total) for a completed sequence or ("error",
    status, total) when an error frame replaces the remainder.
    """
    op,kind,mapping,status,seq,body,flags = parse_frame(request)
    if op != 0x12 or kind or flags:
        raise ValueError("not a classic-shaped read request")
    handle,offset,count = struct.unpack("<IIH", body)
    if not handle or not 502 < count <= 32768 or offset+count > 0xffffffff:
        raise ValueError("bulk range")
    total = 0
    for index, raw in enumerate(frames):
        fop,fkind,fmap,fstatus,fseq,fbody,fflags = parse_frame(raw)
        if (fop,fmap,fseq) != (op,mapping,seq):
            raise ValueError("sequence frame does not echo the request")
        if fflags and not negotiated:
            raise ValueError("MORE without negotiated bulk")
        if fkind == 2:
            if index != len(frames)-1:
                raise ValueError("frames after an error frame")
            return ("error", fstatus, total)
        if fkind != 1:
            raise ValueError("request frame inside a reply sequence")
        if fflags and len(fbody) != 512:
            raise ValueError("non-final frame is not a full 512 bytes")
        total += len(fbody)
        if total > count:
            raise ValueError("sequence overruns the declared count")
        if not fflags:
            if index != len(frames)-1:
                raise ValueError("frames after the final frame")
            return ("ok", total)
    raise ValueError("sequence never terminates")


def check_bulk_write(frames, reply):
    """Validate one bulk DWRITE request sequence and its single
    reply. Returns the declared (and delivered) byte count."""
    if not frames:
        raise ValueError("empty sequence")
    op,kind,mapping,status,seq,body,flags = parse_frame(frames[0])
    if op != 0x13 or kind:
        raise ValueError("not a write sequence")
    handle,offset,count = struct.unpack_from("<IIH", body)
    if not handle or not 502 < count <= 32768 or offset+count > 0xffffffff:
        raise ValueError("bulk range")
    if not flags or len(body) != 512:
        raise ValueError("first frame must be a full MORE frame")
    delivered = len(body) - 10
    for raw in frames[1:]:
        fop,fkind,fmap,fstatus,fseq,fbody,fflags = parse_frame(raw)
        if (fop,fmap,fseq) != (op,mapping,seq) or fkind:
            raise ValueError("continuation does not continue the request")
        if fflags and len(fbody) != 512:
            raise ValueError("non-final frame is not a full 512 bytes")
        delivered += len(fbody)
        if delivered > count:
            raise ValueError("sequence overruns the declared count")
        if not fflags:
            if raw is not frames[-1]:
                raise ValueError("frames after the final frame")
            if delivered != count:
                raise ValueError("delivered differs from declared")
            break
    else:
        raise ValueError("sequence never terminates")
    rop,rkind,rmap,rstatus,rseq,rbody,rflags = parse_frame(reply)
    if (rop,rmap,rseq) != (op,mapping,seq) or rkind != 1 or rflags:
        raise ValueError("reply does not close the sequence")
    if struct.unpack("<H", rbody)[0] != count:
        raise ValueError("written count differs from delivered")
    return count


class BulkReview(unittest.TestCase):
    """Fixtures for the bulk transfer amendment (section 3)."""

    def test_caps(self):
        request = frame(4,0,1)
        self.assertEqual(check(request), (4,0,1))
        reply = frame(4,0,1,struct.pack("<I",1),kind=1)
        self.assertEqual(parse_frame(reply)[5], struct.pack("<I",1))
        check(reply, (4,0,1))
        # A classic server refuses the opcode it does not know; the
        # client reads that error reply as "classic mode".
        refusal = frame(4,0,1,kind=2,status=0x57)
        check(refusal, (4,0,1))
        with self.assertRaises(ValueError):
            check(frame(4,1,1))         # CAPS is session scope

    def test_bulk_read_crossing_frames(self):
        data = (bytes(range(256)) * 8)[:2000]
        request = frame(0x12,1,2,struct.pack("<IIH",7,0,2000))
        frames = [frame(0x12,1,2,data[i:i+512],kind=1,
                        flags=1 if i + 512 < 2000 else 0)
                  for i in range(0, 2000, 512)]
        self.assertEqual(check_bulk_read(request, frames), ("ok", 2000))

    def test_bulk_read_short_exact_and_eof(self):
        request = frame(0x12,1,2,struct.pack("<IIH",7,0,32768))
        short = [frame(0x12,1,2,b"a"*512,kind=1,flags=1),
                 frame(0x12,1,2,b"b"*100,kind=1)]
        self.assertEqual(check_bulk_read(request, short), ("ok", 612))
        exact = [frame(0x12,1,2,b"a"*512,kind=1,flags=1),
                 frame(0x12,1,2,b"b"*512,kind=1)]
        request = frame(0x12,1,2,struct.pack("<IIH",7,0,1024))
        self.assertEqual(check_bulk_read(request, exact), ("ok", 1024))
        eof = [frame(0x12,1,2,kind=1)]
        request = frame(0x12,1,2,struct.pack("<IIH",7,0,1000))
        self.assertEqual(check_bulk_read(request, eof), ("ok", 0))

    def test_bulk_read_mid_sequence_error(self):
        request = frame(0x12,1,2,struct.pack("<IIH",7,0,8192))
        frames = [frame(0x12,1,2,b"a"*512,kind=1,flags=1),
                  frame(0x12,1,2,kind=2,status=0x1e)]
        self.assertEqual(check_bulk_read(request, frames),
                         ("error", 0x1e, 512))

    def test_bulk_write_and_single_reply(self):
        data = (bytes(range(256)) * 8)[:2000]
        first = frame(0x13,1,3,
                      struct.pack("<IIH",7,0,2000) + data[:502], flags=1)
        rest, pos = [], 502
        while pos < 2000:
            chunk = data[pos:pos+512]
            pos += len(chunk)
            rest.append(frame(0x13,1,3,chunk,
                              flags=1 if pos < 2000 else 0))
        reply = frame(0x13,1,3,struct.pack("<H",2000),kind=1)
        self.assertEqual(check_bulk_write([first]+rest, reply), 2000)

    def test_bulk_framing_errors(self):
        request = frame(0x12,1,2,struct.pack("<IIH",7,0,2000))
        good = frame(0x12,1,2,b"a"*512,kind=1,flags=1)
        cases = [
            # MORE the session never negotiated
            (request, [good], False),
            # non-final frame short of 512 bytes
            (request, [frame(0x12,1,2,b"a"*300,kind=1,flags=1)], True),
            # sequence overrunning the declared count
            (request, [good]*4 + [frame(0x12,1,2,b"a"*512,kind=1)], True),
            # frames after the final frame
            (request, [frame(0x12,1,2,b"a"*10,kind=1),
                       frame(0x12,1,2,kind=1)], True),
            # a reply for another request inside the sequence
            (request, [frame(0x12,1,9,b"a"*512,kind=1,flags=1)], True),
        ]
        for req, frames, negotiated in cases:
            with self.assertRaises(ValueError):
                check_bulk_read(req, frames, negotiated=negotiated)
        # MORE on an opcode that is never bulk-eligible
        with self.assertRaises(ValueError):
            check_bulk_read(frame(0x12,1,2,struct.pack("<IIH",7,0,2000)),
                            [frame(0x16,1,2,b"a"*512,kind=1,flags=1)])
        # write: delivered total short of the declared count
        first = frame(0x13,1,3,struct.pack("<IIH",7,0,2000) + b"a"*502,
                      flags=1)
        reply = frame(0x13,1,3,struct.pack("<H",2000),kind=1)
        with self.assertRaises(ValueError):
            check_bulk_write([first, frame(0x13,1,3,b"a"*50)], reply)
        # write: a MORE frame that is not a full frame
        with self.assertRaises(ValueError):
            check_bulk_write([first, frame(0x13,1,3,b"a"*50,flags=1)],
                             reply)


if __name__ == "__main__":
    unittest.main()
