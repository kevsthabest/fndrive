"""Adapted from FNSTACK b1681b53 tests/doswifi.py. RC8 FNMGMT.COM in a separate DOS/packet-driver simulation, no host network."""
from hashlib import sha256
from pathlib import Path
from struct import pack
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INTR
from unicorn import x86_const as x


class Wifi:
    def __init__(self, path, role):
        image = Path(path).read_bytes()
        digest = sha256(image).hexdigest()
        if digest != '1aeae1e4b91175c3012269a102bd89c726161bfcf52cdcb814405044d4cd338e':
            raise ValueError('Expected the pinned RC8 management image')
        self.files = {
            b'LEASE.CFG': b'PACKETINT 0x60\r\nIPADDR 192.0.2.1\r\nNETMASK 255.255.255.0\r\n',
            b'FNPEER.CFG': b'ALLOW=192.0.2.2\r\n',
            b'FNMGMT.CFG': role + b' C:\\TEST' + (b' C:\\COMMAND.COM' if role == b'admin' else b''),
            b'FNMKEY.DAT': b'0123456789abcdef'*2,
        }
        self.created = []
        self.frames, self.handlers = [], []
        self.segment = 0x2000
        self.log = bytearray()
        self.u = u = Uc(UC_ARCH_X86, UC_MODE_16)
        u.mem_map(0, 0x100000)
        u.mem_write(0x8003, b'PKT DRVR')
        u.mem_write(0x20002, pack('<H', 0x9000))
        u.mem_write(0x20080, b'\x0d C:\\LEASE.CFG\r')
        u.mem_write(0x20100, image)
        for name in ('CS','DS','ES','SS'):
            self.reg(name, 0x2000)
        self.reg('SP', 0xfffe)
        self.reg('IP', 0x100)
        u.hook_add(UC_HOOK_INTR, self.intr)
        self.step([])
        assert b'READY' in self.log, self.log

    def reg(self, name, value=None):
        idx = getattr(x,'UC_X86_REG_'+name)
        if value is None:
            return self.u.reg_read(idx)
        self.u.reg_write(idx,value)

    def intr(self, u, n, _):
        r = self.reg
        a = r('AX')
        r('EFLAGS', r('EFLAGS') & ~1)
        ds = r('DS')*16
        if n==0x16 and a>>8==1:
            r('EFLAGS',r('EFLAGS') | 64)
            self.paused = True
            u.emu_stop()
        elif n==0x10:
            self.log.append(a & 255)
        elif n==0x60:
            if a==0x1ff:
                r('CH',1)
            elif a==0x201:
                self.handlers.append(r('ES')*16+r('DI'))
                r('AX',len(self.handlers))
            elif a==0x600:
                u.mem_write(r('ES')*16+r('DI'),bytes.fromhex('020000000001'))
                r('CX',6)
            elif a==0x400:
                self.frames.append(bytes(u.mem_read(ds+r('SI'),r('CX'))))
            else:
                raise AssertionError((hex(a),self.log))
        elif n==0x21:
            if a>>8==0x4a:
                assert r('BX')==5697
            elif a==0x0e00:
                assert r('DL')==2
                r('AX',3)
            elif a==0x3900:
                name=bytes(u.mem_read(ds+r('DX'),64)).split(b'\0')[0]
                self.created.append(name)
                r('AX',0)
            elif a==0x3560:
                r('ES',0x800)
                r('BX',0)
            elif a==0x3d00:
                name=bytes(u.mem_read(ds+r('DX'),80)).split(b'\0')[0].split(b'\\')[-1]
                self.file=self.files[name]
                r('AX',5)
            elif a in (0x4200,0x4202):
                r('AX',len(self.file) if a==0x4202 else 0)
                r('DX',0)
            elif a>>8==0x3f:
                assert r('CX')==len(self.file)
                u.mem_write(ds+r('DX'),self.file)
                r('AX',len(self.file))
            elif a==0x1900:
                r('AX',2)
            elif a>>8 in (0x3e,0x3b):
                r('AX',0)
            else:
                raise AssertionError((hex(a),self.log))
        else:
            raise AssertionError((hex(n),hex(a)))

    def deliver(self, f):
        u,r=self.u,self.reg
        saved=u.context_save()
        handle=1 if f[12:14]==b'\x08\x06' else 2
        for phase in (0,1):
            r('AX',phase)
            r('BX',handle)
            r('CX',len(f))
            r('SS',0x5000)
            r('ESP',0xabcd00fc)
            u.mem_write(0x500fc,pack('<HH',0x100,0x6000))
            r('CS',self.segment)
            u.emu_start(self.handlers[handle-1],0x60100,count=50000)
            assert r('CS')==0x6000 and r('IP')==0x100 and r('ESP')==0xabcd0100
            if not phase:
                assert r('ES')==self.segment+0x1000
                u.mem_write(r('ES')*16+r('DI'),f)
                r('DS',r('ES'))
                r('SI',r('DI'))
        u.context_restore(saved)

    def step(self, frames):
        for f in frames:
            self.deliver(f)
        self.frames=[]
        self.paused=False
        self.u.emu_start(self.reg('CS')*16+self.reg('IP'),0,count=3000000)
        assert self.paused, self.log
        return self.frames


# Fixed test addresses. Each role gets a fresh isolated machine, with all
# directory changes recorded in memory and no shell or native disk access.
def checksum(data):
    if len(data) % 2:
        data += b'\0'
    total = sum(int.from_bytes(data[i:i+2], 'big') for i in range(0, len(data), 2))
    while total > 65535:
        total = (total & 65535) + (total >> 16)
    return pack('!H', total ^ 65535)


def fixture(seq, ack, flags, body):
    src = bytes([192,0,2,2])
    dst = bytes([192,0,2,1])
    tcp = pack('!HHIIBBHHH', 49153,8023,seq,ack,80,flags,256,0,0) + body
    check = checksum(src+dst+pack('!HH',6,len(tcp))+tcp)
    ip = pack('!BBHHHBBH',69,0,20+len(tcp),0,0,64,6,0) + src + dst
    return (bytes.fromhex('0200000000010200000000020800') +
            ip[:10]+checksum(ip)+ip[12:] + tcp[:16]+check+tcp[18:]).ljust(60,b'\0')


def verify(image, role):
    check_service(Wifi(image, role), role, b'C:\\TEST')


def check_service(machine, role=None, root=None, *, diagnostics=True):
    seq, ack = 100, 0

    def exchange(body=b'', syn=False):
        nonlocal seq, ack
        pending = [fixture(seq, ack, 2 if syn else 24 if body else 16, body)]
        seq += len(body) + int(syn)
        reply = bytearray()
        for _ in range(32):
            packets = machine.step(pending)
            pending = []
            for packet in packets:
                if packet[12:14] != b'\x08\x00' or packet[23]!=6:
                    continue
                flags = packet[47]
                assert not flags & 5
                assert int.from_bytes(packet[42:46], 'big') == seq
                pos = int.from_bytes(packet[38:42], 'big')
                if syn:
                    assert flags & 18 == 18
                    ack = pos + 1
                    return
                assert pos == ack
                payload = packet[34+(packet[46]>>4)*4:14+int.from_bytes(packet[16:18],'big')]
                ack += len(payload)
                reply.extend(payload)
            if reply.endswith(b'\r\n'):
                return bytes(reply[:-2])
            if reply:
                pending = [fixture(seq,ack,16,b'')]
        raise AssertionError(('timeout',role,machine.log))

    exchange(syn=True)
    assert exchange() == b'220 AGENTD 1.0.0-rc.8 WiFi ready'
    key = b'FNMKEY.DAT' if role else b'FNKEY.DAT'
    assert exchange(b'AUTH test '+machine.files[key]+b'\r\n') == b'200 Accepted'
    if role:
        assert exchange(b'ROLE\r\n') == b'200 '+role
        assert exchange(b'PWD\r\n') == b'200 '+root
    health = exchange(b'HEALTH\r\n')
    if role is None and not diagnostics:
        assert health == b'550 Denied', health
        print('FNWIFI PASS AUTH, HEALTH denied without DIAG')
        return
    assert health.startswith(b'200 H1 '), health
    counters = health[7:].split(b' ')
    assert len(counters) == 13
    assert all(len(c) == 8 and all(b in b'0123456789ABCDEFabcdef' for b in c) for c in counters)
    if not role:
        print('FNWIFI PASS AUTH, HEALTH')
        return
    response = exchange(b'MKDIR SAMPLE\r\n')
    if role == b'publisher':
        assert response == b'200 Created' and machine.created == [b'SAMPLE'], (response,machine.created)
    else:
        assert response == b'550 Denied' and not machine.created, (response,machine.created)
    print(role.decode(), 'PASS ROLE, PWD, HEALTH, MKDIR', response.decode())


if __name__ == '__main__':
    import sys
    if not __debug__:
        raise SystemExit('Run with Python assertions enabled')
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python tests/rc8_roles.py PATH_TO_RC8_FNMGMT.COM')
    for name in (b'reader', b'publisher', b'operator', b'admin'):
        verify(sys.argv[1],name)
