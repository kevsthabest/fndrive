"""Execute RC8 MGMT.BAT DHCP against a memory-only Ethernet fixture."""
from struct import pack
import sys
import freedos_guest as guest
from freedos_guest import get
from rc8_batch import Batch, pinned
from rc8_roles import checksum, check_service


def reply(frame, expected):
    server = bytes([192,0,2,2])
    client = bytes([192,0,2,1])
    assert frame[12:14] == b'\x08\x00' and frame[23] == 17
    assert frame[34:38] == pack('!HH',68,67)
    req = frame[42:]
    assert req[28:34] == frame[6:12]
    assert req[236:243] == bytes.fromhex('638253633501') + bytes([expected])
    if expected == 3:
        assert req[247:259] == bytes([50,4])+client+bytes([54,4])+server
    body = bytearray(240)
    body[:3] = bytes([2,1,6])
    body[4:12] = req[4:12]
    body[16:20] = client
    body[28:34] = req[28:34]
    body[236:240] = req[236:240]
    body += bytes([53,1,2 if expected == 1 else 5,54,4])+server
    body += bytes([1,4,255,255,255,0,51,4,0,0,0,60,255])
    udp = pack('!HHHH',67,68,308,0) + body.ljust(300,b'\0')
    ip = pack('!BBHHHBBH',69,0,328,0,0,64,17,0)+server+b'\xff'*4
    return bytes.fromhex('ffffffffffff0200000000020800')+ip[:10]+checksum(ip)+ip[12:]+udp


def lease():
    # The test volume places FNETRC8 in cluster 3.
    start = (18+34)*512
    for p in range(start,start+512,32):
        if guest.hdd[p:p+11] == b'FNLEASE DAT':
            size = int.from_bytes(guest.hdd[p+28:p+32],'little')
            cluster = int.from_bytes(guest.hdd[p+26:p+28],'little')
            assert 0 < size <= 512
            pos = (18+31+cluster)*512
            return bytes(guest.hdd[pos:pos+size])
    return None


class Native(Batch):
    dhcp = True

    def __init__(self, role, stale=False, missing=False, guarded=False):
        self.guarded = guarded
        self.missing = missing
        self.stale = stale
        self.bound = False
        self.negotiating = False
        super().__init__(role,False)

    def prepare(self, kit, profiles):
        # No MTCPCFG, lease configuration or transfer profile for fallback.
        profiles[:] = [(k,v) for k,v in profiles if k not in
                       (b'LEASE   CFG',b'FNKEY   DAT',b'FNWIFI  COM',b'START   BAT')]
        profiles.insert(0,(b'FNLEASE COM',pinned((kit/'dos/FNLEASE.COM').read_bytes(),
            '29ac072a90adf475d7c68c79bc4daa44302b607a058b098f1ecd0de8535099ee')))
        if self.guarded:
            # Trial only. Apply to the pinned bytes on the disposable disk.
            index = next(i for i,(name,_) in enumerate(profiles) if name == b'MGMT    BAT')
            name, batch = profiles[index]
            line = b'IF EXIST FNLEASE.DAT GOTO FAIL'
            assert batch.count(line) == 1
            nl = b'\r\n' if b'\r\n' in batch else b'\n'
            guard = b'IF NOT EXIST FNLEASE.COM GOTO FAIL'
            profiles[index] = (name,batch.replace(line,guard+nl+line))
        if self.missing:
            profiles.pop(0)
        if self.stale:
            profiles.insert(0,(b'FNLEASE DAT',b'existing fixture'))

    def intercept(self,n,ax):
        if n == 0x21 and ax == 0x4b00:
            name = bytes(self.u.mem_read(get('DS')*16+get('DX'),80)).split(b'\0')[0].upper()
            if name.endswith(b'FNLEASE.COM'):
                assert not self.stale and lease() is None
                self.negotiating = True
            if name.endswith(b'FNMGMT.COM') and not self.missing:
                assert self.negotiating and lease() and not self.live, (lease(),self.live,self.execs,self.log[-300:])
                self.bound = True
                self.negotiating = False
                self.handlers.clear()
        if self.negotiating and n == 0x16 and ax >> 8 == 1 and self.frames:
            self.intr(self.u,n,None)
            return True
        return super().intercept(n,ax)

    def negotiate(self):
        for message in (1,3):
            assert self.negotiating and len(self.frames) == 1, (self.execs,self.log[-250:],len(self.frames))
            response = reply(self.frames.pop(),message)
            self.deliver(response)
            self.paused = False
            self.resume()
        assert self.bound and b'READY 8023' in self.log, (self.execs,self.log[-300:])
        assert self.live == {1,2} and lease() is None


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit('Usage: python tests/rc8_dhcp.py KERNEL.SYS FERRIC-DOS-PXE.IMG RC8_FERRIC_NET_DIR')
    for role in (b'reader',b'publisher',b'operator',b'admin'):
        machine = Native(role)
        machine.negotiate()
        check_service(machine,role,b'C:\\TEST')
        machine.finish_batch(b'Management stopped.')
        assert lease() is None
        print('PASS',role.decode(),'DHCP, lease handoff, consumption and shutdown')
    machine = Native(b'reader',stale=True)
    assert machine.markers == 1 and machine.checks == 1 and not machine.live
    assert b'STOP - inspect management policy' in machine.log
    assert lease() == b'existing fixture'
    print('PASS existing FNLEASE.DAT preserved, neither service launched')

    machine = Native(b'reader',missing=True)
    assert b'Bad command or filename - "FNLEASE.COM"' in machine.log
    assert any(name.endswith(b'FNMGMT.COM') for name in machine.execs)
    assert b'FAIL service' in machine.log and b'READY' not in machine.log
    assert machine.markers == 1 and not machine.live and lease() is None
    print('REPRO stock batch attempted FNMGMT without FNLEASE.COM, service refused startup')

    machine = Native(b'reader',missing=True,guarded=True)
    assert machine.markers == 1 and b'STOP - inspect management policy' in machine.log
    assert not any(name.endswith(b'FNMGMT.COM') for name in machine.execs)
    assert b'Bad command' not in machine.log and not machine.live
    print('PASS proposed guard stopped before missing FNLEASE.COM and FNMGMT.COM')
    machine = Native(b'reader',guarded=True)
    machine.negotiate()
    check_service(machine,b'reader',b'C:\\TEST')
    machine.finish_batch(b'Management stopped.')
    print('PASS proposed guard permits normal reader startup and shutdown')
