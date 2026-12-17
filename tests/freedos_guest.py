"""One isolated, memory-only FreeDOS guest at a time."""
from pathlib import Path
from struct import pack
from hashlib import sha256
import unicorn as u
from unicorn import x86_const as x
from kernel_wrapper import PIN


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



def hard_drive(boot, profiles):
    # FAT12 partition after one track, CHS geometry 81 x 2 x 18.
    disk = bytearray(81*36*512)
    disk[446:462] = pack('<8BII',0,1,1,0,1,1,18,80,18,2880)
    disk[510:512] = b'\x55\xaa'
    vol = memoryview(disk)[18*512:]
    vol[:512] = boot
    vol[21] = 0xf8
    vol[28:32] = pack('<I',18)
    vol[36] = 0x80
    fat = [0xff8,0xfff]

    def entry(name, cluster, size=0):
        assert len(name) == 11
        return pack('<11sB14xHI', name, 32 if size else 16, cluster, size)

    for i, name in enumerate([b'TEST       ',b'FNETRC8    ']):
        cluster = len(fat)
        fat.append(0xfff)
        pos = 19*512+32*i
        vol[pos:pos+32] = entry(name,cluster)
        pos = (31+cluster)*512
        vol[pos:pos+64] = entry(b'.          ',cluster)+entry(b'..         ',0)
    vol[pos+64:pos+96] = entry(b'DATA       ',4)
    fat.append(0xfff)
    vol[35*512:35*512+64] = entry(b'.          ',4)+entry(b'..         ',3)
    for i, (name, data) in enumerate(profiles):
        assert data and i < 13
        cluster = len(fat)
        if name == b'ATHPKT  COM':
            # The batch tests provide a status stub under C:\\SAWIFI.
            vol[19*512+64:19*512+96] = entry(b'SAWIFI     ',cluster)
            fat.append(0xfff)
            p = (31+cluster)*512
            vol[p:p+64] = entry(b'.          ',cluster)+entry(b'..         ',0)
            p += 64
            cluster += 1
        else:
            p = pos+96+i*32
        end = cluster + (len(data)+511)//512
        assert end <= 2849
        fat.extend(range(cluster+1, end))
        fat.append(0xfff)
        vol[p:p+32] = entry(name,cluster,len(data))
        p = (31+cluster)*512
        vol[p:p+len(data)] = data
    write_fat(vol,fat)
    return disk


def write_fat(disk,fat):
    for i in range(0, len(fat), 2):
        n = fat[i] | ((fat[i+1] if i+1 < len(fat) else 0) << 12)
        for base in (512, 5120):
            pos = base + 3*i//2
            disk[pos:pos+3] = n.to_bytes(3, 'little')

def boot_guest(kernel_path, image_path, files, intercept, profiles=None):
    global m, disk, log, hdd
    kernel = Path(kernel_path).read_bytes()
    with Path(image_path).open('rb') as source:
        boot = source.read(512)
    assert sha256(kernel).hexdigest() == PIN
    assert sha256(boot).hexdigest() == 'da658ac4655224c058a75dbd9b810816ae617a6e4dccbb4c04f8e4836dd9cfa1'
    # Start with a blank floppy so no source files or startup commands run.
    disk = bytearray(1474560)
    disk[:512] = boot
    fat = [0xff0, 0xfff]
    entries = [(b'KERNEL  SYS',kernel)] + files
    for index, (name, data) in enumerate(entries):
        start = len(fat)
        assert len(name) == 11 and data and index < 224
        end = start + (len(data)+511)//512
        fat.extend(range(start+1, end))
        fat.append(0xfff)
        assert end <= 2849
        pos = (31+start)*512
        disk[pos:pos+len(data)] = data
        pos = 19*512 + 32*index
        disk[pos:pos+32] = pack('<11sB14xHI', name, 32, start, len(data))
    write_fat(disk,fat)
    hdd = hard_drive(boot,profiles) if profiles else None

    m = u.Uc(u.UC_ARCH_X86, u.UC_MODE_16)
    m.mem_map(0, 0x200000)

    for n in range(256):
        put(4*n, n*4)
        put(4*n+2, 0xf000)
        m.mem_write(0xf0000+n*4, bytes([0xcd,n,0xcf]))
    if hdd:
        m.mem_write(0x475,b'\x01')
    put(0x410, 0x21)
    put(0x413, 640)
    put(0x44a, 80)
    m.mem_write(0x484, b'\x18')
    m.mem_write(0xf0000+4*0x1e, bytes.fromhex('df 02 25 02 12 1b ff 6c f6 0f 08'))
    m.mem_write(0x7c00, boot)

    log = []
    m.hook_add(u.UC_HOOK_INTR, handler, intercept)
    return m


def handler(cpu, n, intercept):
    ax, bx, cx, dx = map(get, ('AX','BX','CX','DX'))
    ah, al = divmod(ax, 256)
    ip = get('CS')*16 + get('IP')
    log.append((hex(ip),hex(n),hex(ax)))
    del log[:-3]
    assert n != 0x24, 'unexpected critical error interrupt'
    if intercept(n, ax):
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
        hard = (dx & 255) == 0x80 and hdd is not None
        drive = hdd if hard else disk
        if dx & 255 and not hard:
            flags |= 1
            setreg(AH=1)
        elif ah in (2,3):
            sector = ((cx>>8)*2+(dx>>8))*18+(cx&63)-1
            p = get('ES')*16+bx
            assert 0 <= sector < sector+al <= len(drive)//512
            if ah == 2:
                m.mem_write(p, bytes(drive[512*sector:512*(sector+al)]))
            else:
                drive[512*sector:512*(sector+al)] = m.mem_read(p,512*al)
            setreg(AH=0)
        elif ah == 8 and hard:
            setreg(AX=0,CX=0x5012,DX=0x101)
        elif ah == 8:
            setreg(AX=0,BX=4,CX=0x4f12,DX=0x101,ES=0xf000,DI=0x78)
        elif ah == 0x15 and hard:
            setreg(AH=3,CX=0,DX=81*36)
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
