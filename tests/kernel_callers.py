"""Run pinned FreeDOS caller paths with synthetic DOS data and INT 2Fh replies."""
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack
import sys

from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INTR
from unicorn import x86_const as x
from kernel_wrapper import PIN

DS, SDA, TABLE, BP = 0x10000, 0x10320, 0x20000, 0x8000
SFT = 0x600 + 6 + 0x3b  # second entry, so the stride matters


class Caller:
    def __init__(self, image):
        self.cpu = Uc(UC_ARCH_X86, UC_MODE_16)
        self.cpu.mem_map(0, 0x40000)
        self.cpu.mem_write(0x37d8, image[0x37d8:0x3894])
        self.cpu.mem_write(0x49ef, image[0x49ef:0x5690])
        self.set(DS=0x1000, SS=0x1000, FS=0x2000, SP=BP-64, BP=BP)
        self.calls = []

    def set(self, **values):
        for name, value in values.items():
            self.cpu.reg_write(getattr(x, 'UC_X86_REG_' + name), value)

    def get(self, name):
        return self.cpu.reg_read(getattr(x, 'UC_X86_REG_' + name))

    def write(self, addr, fmt, *values):
        self.cpu.mem_write(addr, pack('<' + fmt, *values))

    def read(self, addr, size):
        return bytes(self.cpu.mem_read(addr, size))

    def run(self, start, end, responder):
        def interrupt(cpu, number, context):
            assert number == 0x2f and self.get('ES') == 0x2000
            self.calls.append(self.get('AX'))
            failed = responder(self.get('AX'))
            self.set(EFLAGS=(self.get('EFLAGS') & ~1) | int(failed))

        self.cpu.hook_add(UC_HOOK_INTR, interrupt)
        self.cpu.emu_start(start, end, count=500)
        assert self.get('IP') == end


def transfer(image, mode, count, result, error=0):
    m = Caller(image)
    m.write(DS + 0x2a, 'HH', 0x600, 0x2000)
    m.write(TABLE + 0x600, 'IH', 0xffffffff, 2)
    m.write(TABLE + SFT, 'HHBH', 1, 2, 0, 0x800d)
    m.write(TABLE + SFT + 0x15, 'I', 0x1234abcd)
    m.write(SDA + 0x0c, 'I', 0x11110080)
    m.set(AX=1, DX=count, SP=BP)
    m.write(DS + BP, '4H', 0x5700, 0x321, 0x3000, mode)

    def respond(fn):
        assert fn == 0x1107 + mode and m.get('CX') == count
        assert m.get('DI') == SFT
        assert m.read(SDA + 0x27e, 4) == pack('<HH', SFT, 0x2000)
        assert m.read(SDA + 0x2ae, 4) == pack('<I', 0x1234abcd)
        assert m.read(SDA + 0x0c, 4) == pack('<HH', 0x321, 0x3000)
        m.set(AX=error, CX=result)
        return bool(error)

    m.run(0x4a82, 0x5700, respond)
    assert len(m.calls) == 1 and m.get('SP') == BP + 8
    assert m.read(SDA + 0x0c, 4) == pack('<I', 0x11110080)
    assert (m.get('DX') << 16 | m.get('AX')) == ((-error if error else result) & 0xffffffff)
    # The mock leaves the SFT alone to detect automatic advancement by DOS.
    assert m.read(TABLE + SFT + 0x15, 4) == pack('<I', 0x1234abcd)


def extended_open(image, action, refs):
    m = Caller(image)
    m.set(SI=SFT)
    m.write(TABLE + SFT, 'H', refs)
    m.write(DS + BP - 10, 'H', 0x4002 | ((action & 3) << 8) | ((action & 16) << 6))
    m.write(DS + BP + 12, 'H', 0x20)

    def respond(fn):
        assert fn == 0x112e and m.get('DI') == SFT
        assert unpack('<3H', m.read(SDA + 0x2dd, 6)) == (action, 0x20, 0x4002)
        m.set(CX=1)
        return False

    m.run(0x4f78, 0x5091, respond)
    assert m.calls == [0x112e] and m.get('DX') == 1
    assert m.read(TABLE + SFT, 2) == pack('<H', refs or 1)


def geometry(image, fallback, media=0):
    m = Caller(image)
    m.set(AX=0x2000, DI=0x900, SI=0xa00)
    m.write(DS + BP - 2, 'H', 0x2000)
    m.write(TABLE + 0x900 + 0x43, 'H', 0x8000)

    def respond(fn):
        assert m.get('DI') == 0x900
        if fn == 0x11a3:
            m.set(AX=6, BX=6784, CX=3, DX=43392, SI=512)
            return fallback
        assert fn == 0x110c
        m.set(AX=(media << 8) | 8, BX=50000, CX=512, DX=30000)
        return False

    m.run(0x54b6, 0x5631, respond)
    assert m.calls == ([0x11a3, 0x110c] if fallback else [0x11a3])
    return unpack('<4I', m.read(TABLE + 0xa04, 16))


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit('Usage: python tests/kernel_callers.py PATH_TO_KERNEL.SYS (assertions required)')
    image = Path(sys.argv[1]).read_bytes()
    if sha256(image).hexdigest() != PIN:
        raise ValueError('Expected pinned build 2046')
    for mode in (1, 2):
        for case in [(0, 0), (502, 0), (502, 7), (502, 502), (502, 0, 0x15)]:
            transfer(image, mode, *case)
    print('PASS SFT lookup, DTA restoration and position ownership')
    for action in (1, 2, 0x10, 0x11, 0x12):
        for refs in (0, 2):
            extended_open(image, action, refs)
    print('PASS extended open fields and reference count')
    assert geometry(image, False) == (1, 512, 240000, 400000)
    assert geometry(image, True) == (8, 512, 30000, 50000)
    assert geometry(image, True, 0xf8) == (0xf808, 512, 30000, 50000)
    print('PASS CDS network flag, 11A3 and 110C fallback including AH contamination')
