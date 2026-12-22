"""Exercise unmodified RC8 batch files in FreeCOM. No host networking."""
from hashlib import sha256
from pathlib import Path
import sys
import freedos_guest as guest
from freedos_guest import get, put
from rc8_guest import Guest
from rc8_roles import check_service


def pinned(data, digest):
    if sha256(data).hexdigest() != digest:
        raise ValueError('Incorrect RC8 or FreeCOM input')
    return data


class Batch(Guest):
    dhcp = False

    def __init__(self, role, paired, status=0):
        kit = Path(sys.argv[3])
        with Path(sys.argv[2]).open('rb') as source:
            source.seek(89088)
            command = pinned(source.read(85684),
                'fc74a98b51fc10119ea2e52554915d6a405eebdb58f44b03109b952f10835c21')
        self.files = {b'FNMKEY.DAT': b'0123456789abcdef'*2, b'FNKEY.DAT': b'fedcba9876543210'*2}
        self.created, self.handlers, self.frames = [], [], []
        self.log = bytearray()
        self.stopping = self.paused = False
        self.live = set()
        self.markers = self.checks = 0
        self.execs = []
        config = role + b' C:\\TEST' + (b' C:\\COMMAND.COM' if role == b'admin' else b'')
        auto = b'@ECHO OFF\r\nSET MTCPCFG=C:\\FNETRC8\\LEASE.CFG\r\n'
        if paired:
            auto += b'CALL C:\\FNETRC8\\START.BAT\r\nA:\\MARK.COM\r\n'
        auto += b'CALL C:\\FNETRC8\\MGMT.BAT\r\nA:\\MARK.COM\r\n'
        if self.dhcp:
            auto = b'@ECHO OFF\r\nCALL C:\\FNETRC8\\MGMT.BAT DHCP\r\nA:\\MARK.COM\r\n'
        floppy = [
            (b'CONFIG  SYS', b'SHELL=A:\\COMMAND.COM /P /E:512 /F\r\nFILES=40\r\n'),
            (b'COMMAND COM',command),
            (b'AUTOEXECBAT',auto),
            (b'MARK    COM',bytes.fromhex('cd fc b8 00 4c cd 21')),
        ]
        profiles = [
            (b'LEASE   CFG', b'PACKETINT 0x60\r\nIPADDR 192.0.2.1\r\nNETMASK 255.255.255.0\r\n'),
            (b'FNPEER  CFG', b'ALLOW=192.0.2.2\r\n'),
            (b'FNMGMT  CFG',config),
            (b'FNMKEY  DAT',self.files[b'FNMKEY.DAT']),
            (b'FNKEY   DAT',self.files[b'FNKEY.DAT']),
            (b'FNJOBS  CFG',b'DIAG'),
            (b'FNMGMT  COM',pinned((kit/'dos/FNMGMT.COM').read_bytes(),
                '1aeae1e4b91175c3012269a102bd89c726161bfcf52cdcb814405044d4cd338e')),
            (b'FNWIFI  COM',pinned((kit/'dos/FNWIFI.COM').read_bytes(),
                '6d08e9fa8f6726196b4b05d3c724a7527bafe669f7ea3602d57f88e80fab8082')),
            (b'START   BAT',pinned((kit/'wifi/START.BAT').read_bytes(),
                '1cf07131c276ce13713b3b0ef67b66bfec41ed5137a9a5027848628477996c1c')),
            (b'MGMT    BAT',pinned((kit/'wifi/MGMT.BAT').read_bytes(),
                '1f8d5e8c910434aed1a038e6d5ab5f8a80e8dc90cc1f2d8019d602bd5f239a07')),
            (b'ATHPKT  COM',bytes([0xb8,status,0x4c,0xcd,0x21])),
        ]
        if self.dhcp:
            self.prepare(kit, profiles)
        self.u = guest.boot_guest(sys.argv[1],sys.argv[2],floppy,self.intercept,profiles)
        put(0x180,0x500)
        self.u.mem_write(0xf0503,b'PKT DRVR')
        self.resume(0x7c00)
        assert self.paused, (self.log[-400:],guest.log,self.execs)

    def finish_batch(self, expected):
        assert self.live == {1,2}
        count = self.markers
        self.stopping = True
        self.paused = False
        self.resume()
        assert self.markers == count+1 and not self.live, (self.log[-300:],self.execs)
        assert b'STOPPED' in self.log and expected in self.log, self.log[-300:]
        self.stopping = False
        self.paused = False
        self.handlers.clear()
        self.log.clear()

    def resume(self, address=None):
        # Between EXECs DOS reuses memory. Discard stale translated code
        # written over by the BIOS fixture, keeping all DOS state intact.
        for _ in range(16):
            self.loading = False
            self.u.ctl_flush_tb()
            self.u.emu_start(address or get('CS')*16+get('IP'),0x1fffff,count=12000000)
            address = None
            if not self.loading:
                return
        raise AssertionError(self.execs)

    def intercept(self,n,ax):
        if n == 0xfc:
            self.markers += 1
            self.paused = True
            self.u.emu_stop()
            return True
        if n == 0x21 and ax == 0x4b00:
            name = bytes(self.u.mem_read(get('DS')*16+get('DX'),80)).split(b'\0')[0]
            self.execs.append(name)
            if name.upper().endswith((b'FNWIFI.COM', b'FNMGMT.COM')):
                block = get('ES')*16+get('BX')
                tail = guest.far(block+2)
                nbytes = self.u.mem_read(tail,1)[0]
                arg = bytes(self.u.mem_read(tail+1,nbytes))
                expected = b' /DHCP' if self.dhcp else b' C:\\FNETRC8\\LEASE.CFG'
                assert arg == expected, arg
            self.loading = True
            self.u.emu_stop()
            if name.upper().endswith(b'ATHPKT.COM'):
                self.checks += 1
        return super().intercept(n,ax)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit('Usage: python tests/rc8_batch.py KERNEL.SYS FERRIC-DOS-PXE.IMG RC8_FERRIC_NET_DIR')
    for paired in (False,True):
        for role in (b'reader',b'publisher',b'operator',b'admin'):
            machine = Batch(role,paired)
            assert b'FreeCom version 0.86' in machine.log
            if paired:
                assert b'READY 8023' in machine.log and machine.checks == 1
                check_service(machine)
                machine.finish_batch(b'FerricNet returned normally.')
                machine.resume()
            assert b'READY 8023' in machine.log, (machine.log[-300:],machine.execs)
            assert machine.checks == 1+paired
            check_service(machine,role,b'C:\\TEST')
            machine.finish_batch(b'Management stopped.')
            assert machine.markers == 1+paired
            pos = (18+33)*512+64
            if role == b'publisher':
                assert guest.hdd[pos:pos+12] == b'SAMPLE     \x10'
            else:
                assert not any(guest.hdd[pos:pos+448])
            print('PASS', 'START -> MGMT' if paired else 'MGMT', role.decode(), 'FAT12 and shutdown')

    machine = Batch(b'reader',True,status=1)
    assert b'STOP - standalone ATHPKT' in machine.log, machine.log[-300:]
    assert machine.markers == 1 and machine.checks == 1
    machine.resume()
    assert b'STOP - inspect management policy' in machine.log, machine.log[-300:]
    assert machine.markers == 2 and machine.checks == 2
    assert not machine.live and b'READY' not in machine.log
    assert not any(name.upper().endswith((b'FNWIFI.COM',b'FNMGMT.COM')) for name in machine.execs)
    print('PASS both batch files stopped before service EXEC on ATHPKT status 1')
