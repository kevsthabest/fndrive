"""Boot a private FAT12 floppy in Unicorn. Only the BIOS and shell are fixtures."""
from pathlib import Path
from struct import pack, unpack
from hashlib import sha256
import sys
import unicorn as u
from unicorn import x86_const as x
from kernel_wrapper import PIN

if not __debug__ or len(sys.argv) != 3:
    raise SystemExit('Usage: python tests/guest_probe.py KERNEL.SYS FERRIC-DOS-PXE.IMG')
kernel = Path(sys.argv[1]).read_bytes()
with Path(sys.argv[2]).open('rb') as source:
    boot = source.read(512)
assert sha256(kernel).hexdigest() == PIN
assert sha256(boot).hexdigest() == 'da658ac4655224c058a75dbd9b810816ae617a6e4dccbb4c04f8e4836dd9cfa1'
# Start with a blank floppy so no source files or startup commands run.
disk = bytearray(1474560)
disk[:512] = boot
fat = [0xff0, 0xfff]
for index, (name, data) in enumerate([
    (b'KERNEL  SYS', kernel),
    (b'CONFIG  SYS', b'LASTDRIVE=Z\r\nSHELL=A:\\PROBE.COM\r\n'),
    # INT FE yields to the fixture. INT 21 executes in FreeDOS, then loops.
    (b'PROBE   COM', bytes.fromhex('cd fe cd 21 eb fa')),
    (b'CHECK   TXT', b'FreeDOS test'),
]):
    start = len(fat)
    end = start + (len(data)+511)//512
    fat.extend(range(start+1, end))
    fat.append(0xfff)
    pos = (31+start)*512
    disk[pos:pos+len(data)] = data
    pos = 19*512 + 32*index
    disk[pos:pos+32] = pack('<11sB14xHI', name, 32, start, len(data))
for i in range(0, len(fat), 2):
    n = fat[i] | ((fat[i+1] if i+1 < len(fat) else 0) << 12)
    for base in (512, 5120):
        pos = base + 3*i//2
        disk[pos:pos+3] = n.to_bytes(3, 'little')

m = u.Uc(u.UC_ARCH_X86, u.UC_MODE_16)
m.mem_map(0, 0x200000)
def get(name):
    return m.reg_read(getattr(x, 'UC_X86_REG_'+name))

def setreg(**kw):
    for name, value in kw.items():
        m.reg_write(getattr(x, 'UC_X86_REG_'+name), value)

def word(p):
    return int.from_bytes(m.mem_read(p, 2), 'little')

def far(p):
    return word(p)+16*word(p+2)

def put(p, value):
    m.mem_write(p, pack('<H', value & 65535))

def push(v):
    setreg(SP=(get('SP')-2)&65535)
    put(get('SS')*16+get('SP'), v)

for n in range(256):
    put(4*n, n*4)
    put(4*n+2, 0xf000)
    m.mem_write(0xf0000+n*4, bytes([0xcd,n,0xcf]))
put(0x410, 0x21)
put(0x413, 640)
put(0x44a, 80)
m.mem_write(0x484, b'\x18')
m.mem_write(0xf0000+4*0x1e, bytes.fromhex('df 02 25 02 12 1b ff 6c f6 0f 08'))
m.mem_write(0x7c00, boot)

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

log = []
def handler(cpu, n, unused):
    ax, bx, cx, dx = map(get, ('AX','BX','CX','DX'))
    ah, al = divmod(ax, 256)
    ip = get('CS')*16 + get('IP')
    log.append((hex(ip),hex(n),hex(ax)))
    del log[:-3]
    assert n != 0x24, 'unexpected critical error interrupt'
    if n == 0xfe:
        global done
        try:
            next(steps)
        except StopIteration:
            done = True
            m.emu_stop()
        return
    if active and n == 0x2f and ah == 0x11:
        remote(ax)
        return
    # Honor installed vectors, including BIOS calls chained via far calls.
    stub = ip == 0xf0000+4*n+2
    if not stub and far(4*n) != 0xf0000+4*n:
        push(get('EFLAGS'))
        push(get('CS'))
        push(get('IP'))
        setreg(EFLAGS=get('EFLAGS')&~0x300, CS=word(4*n+2), IP=word(4*n))
        return
    flags = (word(get('SS')*16+get('SP')+4) if stub else get('EFLAGS')) & ~1
    if n == 0x13:
        if dx & 255:
            flags |= 1
            setreg(AH=1)
        elif ah in (2,3):
            sector = ((cx>>8)*2+(dx>>8))*18+(cx&63)-1
            p = get('ES')*16+bx
            assert 0 <= sector < sector+al <= 2880
            if ah == 2:
                m.mem_write(p, bytes(disk[512*sector:512*(sector+al)]))
            else:
                disk[512*sector:512*(sector+al)] = m.mem_read(p,512*al)
            setreg(AH=0)
        elif ah == 8:
            setreg(AX=0,BX=4,CX=0x4f12,DX=0x101,ES=0xf000,DI=0x78)
        elif ah == 0x15:
            setreg(AH=1)
        elif ah in (0,1,4,0x16):
            setreg(AH=0)
        else:
            flags |= 1
            setreg(AH=1)
    elif n == 0x10:
        if ah == 0xf:
            setreg(AX=0x5003,BH=0)
        if ah == 3:
            setreg(DX=0,CX=0x607)
    elif n == 0x11:
        setreg(AX=0x21)
    elif n == 0x12:
        setreg(AX=640)
    elif n == 0x1a:
        if ah == 4:
            setreg(CX=0x2026,DX=0x1216)
        else:
            put(0x46c,word(0x46c)+1)
            setreg(AX=0,CX=0,DX=word(0x46c))
    elif n == 0x16:
        put(0x46c,word(0x46c)+1)
        flags |= 0x40
        setreg(AX=0)
    elif n == 0x15:
        flags |= 1
        setreg(AH=0x86)
    elif n not in (0x2f,0x28,0x29,0x33):
        raise ValueError(log[-1])
    if stub:
        put(get('SS')*16+get('SP')+4,flags)
    else:
        setreg(EFLAGS=flags)

m.hook_add(u.UC_HOOK_INTR, handler)
try:
    m.emu_start(0x7c00,0x1fffff,count=5000000)
except Exception:
    print('Last interrupts',log)
    raise
assert done, ('guest did not finish',log)
print('PASS build 2046 boot, local control, N: geometry, file calls and errors')
