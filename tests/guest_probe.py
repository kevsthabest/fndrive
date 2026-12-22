"""Exercise the booted kernel with a synthetic N: responder."""
import sys
from struct import pack, unpack
import freedos_guest as guest
from freedos_guest import get, setreg, word, far, put

def probe():
    global sda, cds, sft, active, fallback, fail
    seg = get('CS')
    base = seg*16

    def call(ax, error=0, **args):
        setreg(DS=seg, ES=seg, AX=ax, **args)
        yield
        print('INT21 %04X -> AX=%04X CF=%d' % (ax,get('AX'),get('EFLAGS')&1))
        assert get('EFLAGS') & 1 == bool(error)
        if error:
            assert get('AX') == error

    yield from call(0x5d06)
    sda = get('DS')*16+get('SI')
    yield from call(0x5200)
    lol = get('ES')*16 + get('BX')
    cds = far(lol+0x16)+13*88
    print('SDA=%05X LoL=%05X CDS(N)=%05X' % (sda,lol,cds))
    assert m.mem_read(lol+0x21,1) == b'\x1a'
    assert m.mem_read(cds,3) == b'N:\\' and not word(cds+67) & 0xc000
    assert word(sda+0x10) == seg
    m.mem_write(base+0x200,b'A:\\CHECK.TXT\0')
    yield from call(0x3d00,DX=0x200)
    fd = get('AX')
    yield from call(0x3f00,BX=fd,CX=20,DX=0x300)
    assert get('AX') == 12 and m.mem_read(base+0x300,12) == b'FreeDOS test'
    yield from call(0x3e00,BX=fd)
    active = True
    # Only the disposable guest receives a synthetic network CDS.
    put(cds+67,0xc000)
    m.mem_write(base+0x200,b'N:\\CHECK.TXT\0')
    yield from call(0x3600,DX=14)
    assert tuple(map(get, ('AX','BX','CX','DX'))) == (8,30000,512,50000)
    yield from call(0x1c00,DX=14)
    assert get('AL') == 8 and get('CX') == 512 and get('DX') == 50000
    assert m.mem_read(get('DS')*16+get('BX'),1) == b'\0'
    m.mem_write(base+0x220,b'N:\\\0')
    for fallback in (False,True):
        m.mem_write(base+0x400,bytes(64))
        yield from call(0x7303,DX=0x220,CX=64,DI=0x400)
        geometry = unpack('<4I',m.mem_read(base+0x404,16))
        print(geometry)
        assert geometry == ((8,512,30000,50000) if fallback else (1,512,240000,400000))
    yield from call(0x3d02,DX=0x200)
    fd = get('AX')
    yield from call(0x3f00,BX=fd,CX=20,DX=0x300)
    assert get('AX') == 7 and m.mem_read(base+0x300,7) == b'network'
    assert far(sda+12) == base+0x80
    yield from call(0x4201,BX=fd,CX=0,DX=0)
    assert get('AX') == 7
    yield from call(0x3f00,BX=fd,CX=20,DX=0x300)
    assert get('AX') == 0
    yield from call(0x4000,BX=fd,CX=7,DX=0x300)
    assert get('AX') == 3
    for fn, fail in [(0x3f00,0x15),(0x4000,0x13),(0x4000,0x70)]:
        yield from call(fn,error=fail,BX=fd,CX=7,DX=0x300)
        assert far(sda+12) == base+0x80 and word(sft+0x15) == 10
    fail = 0
    yield from call(0x3e00,BX=fd)
    assert word(sft) == 0
    yield from call(0x6c00,BX=2,CX=0,DX=1,SI=0x200)
    assert get('CX') == 1
    yield from call(0x3e00,BX=get('AX'))
    fail = 2
    yield from call(0x3d00,error=2,DX=0x200)
    assert word(sft) == 0
    put(cds+67,0)
    active = False

fail = 0
active = done = False
steps = probe()
def remote(fn):
    global sft
    ptr = get('ES')*16+get('DI')
    print('  INT2F %04X' % fn)
    # Decline remote canonicalization so DOS resolves the path itself.
    if fn == 0x1123:
        setreg(EFLAGS=get('EFLAGS') | 1)
        return
    if fail:
        assert fn == {2:0x1116,0x15:0x1108,0x13:0x1109,0x70:0x1109}[fail]
        setreg(EFLAGS=get('EFLAGS') | 1, AX=fail)
        return
    if fn == 0x11a3:
        assert ptr == cds
        if fallback:
            setreg(AX=1,EFLAGS=get('EFLAGS') | 1)
            return
        setreg(AX=6,BX=6784,CX=3,DX=43392,SI=512)
    elif fn == 0x110c:
        assert ptr == cds
        setreg(AX=8,BX=50000,CX=512,DX=30000)
    elif fn in (0x1116,0x112e):
        assert m.mem_read(sda+0x9e,13) == b'N:\\CHECK.TXT\0'
        sft = ptr
        assert far(sda+0x27e) == ptr
        put(ptr+2,2)
        put(ptr+5,0x800d)
        m.mem_write(ptr+0x11,pack('<II',7,0))
        setreg(CX=int(fn == 0x112e))
    elif fn == 0x1109:
        assert ptr == sft and word(ptr+0x15) == 7 and get('CX') == 7
        assert m.mem_read(far(sda+12),7) == b'network'
        put(ptr+0x15,10)
        put(ptr+0x11,10)
        setreg(CX=3)
    elif fn == 0x1108 and word(ptr+0x15) == 7:
        setreg(CX=0)
    elif fn == 0x1108:
        assert ptr == sft
        m.mem_write(far(sda+12),b'network')
        put(ptr+0x15,7)
        setreg(CX=7)
    elif fn == 0x1106:
        assert ptr == sft
        put(ptr,word(ptr)-1)
    else:
        raise ValueError(hex(fn))
    setreg(EFLAGS=get('EFLAGS') & ~1)


def intercept(n, ax):
    global done
    if n == 0xfe:
        try:
            next(steps)
        except StopIteration:
            done = True
            m.emu_stop()
        return True
    if active and n == 0x2f and ax >> 8 == 0x11:
        remote(ax)
        return True
    return False


if not __debug__ or len(sys.argv) != 3:
    raise SystemExit('Usage: python tests/guest_probe.py KERNEL.SYS FERRIC-DOS-PXE.IMG')
files = [
    (b'CONFIG  SYS', b'LASTDRIVE=Z\r\nSHELL=A:\\PROBE.COM\r\n'),
    # INT FE yields to the fixture. INT 21 executes in FreeDOS, then loops.
    (b'PROBE   COM', bytes.fromhex('cd fe cd 21 eb fa')),
    (b'CHECK   TXT', b'FreeDOS test'),
]
m = guest.boot_guest(sys.argv[1], sys.argv[2], files, intercept)

try:
    m.emu_start(0x7c00,0x1fffff,count=5000000)
except Exception:
    print('Last interrupts',guest.log)
    raise
assert done, ('guest did not finish',guest.log)
print('PASS build 2046 boot, local control, N: geometry, file calls and errors')
