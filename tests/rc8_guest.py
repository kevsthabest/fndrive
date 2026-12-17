"""RC8 management application launched by a minimal FreeDOS test shell."""
import sys
from pathlib import Path
from hashlib import sha256
from struct import pack
import freedos_guest as guest
from freedos_guest import get, put, setreg
from rc8_roles import Wifi, check_service


def launcher(relaunch):
    # Resize the shell, select C:, then DOS EXEC the original COM on A:.
    # The parameter block at 01C0h points to the command tail at 0180h.
    code = bytes.fromhex(
        'bc fe 0f bb 00 01 b4 4a cd 21 '  # SP=0ffe, resize to 100h paragraphs
        'b2 02 b4 0e cd 21 '              # default drive C:
        '8c 0e c4 01 8c 0e c8 01 8c 0e cc 01 '  # store CS for tail and FCBs
    )
    # INT FE checks EXEC status, then INT FD observes DOS child exit code.
    def execute(offset):
        return bytes([0xba,offset,1]) + bytes.fromhex('bb c0 01 b8 00 4b cd 21 cd fe b4 4d cd 21 cd fd')
    if relaunch:
        code += execute(0x70)
    code += execute(0x60)
    assert len(code) <= 96
    block = pack('<7H',0,0x180,0,0x5c,0,0x6c,0)
    tail = b' C:\\FNETRC8\\LEASE.CFG'
    program = code.ljust(96,b'\0') + b'A:\\FNMGMT.COM\0'
    program = program.ljust(112,b'\0') + b'A:\\FNWIFI.COM\0'
    program = program.ljust(128,b'\0') + bytes([len(tail)]) + tail + b'\r'
    return program.ljust(192,b'\0') + block


class Guest(Wifi):
    def __init__(self, role, wifi=None, diagnostics=True):
        image = Path(sys.argv[3]).read_bytes()
        assert sha256(image).hexdigest() == '1aeae1e4b91175c3012269a102bd89c726161bfcf52cdcb814405044d4cd338e'
        self.files = {b'FNMKEY.DAT': b'0123456789abcdef'*2}
        self.created, self.handlers, self.frames = [], [], []
        self.log = bytearray()
        config = role + b' C:\\TEST' + (b' C:\\COMMAND.COM' if role == b'admin' else b'')
        files = [
            (b'CONFIG  SYS', b'SHELL=A:\\START.COM\r\n'),
            (b'START   COM', launcher(wifi is not None)),
            (b'FNMGMT  COM', image),
            (b'LEASE   CFG', b'PACKETINT 0x60\r\nIPADDR 192.0.2.1\r\nNETMASK 255.255.255.0\r\n'),
            (b'FNPEER  CFG', b'ALLOW=192.0.2.2\r\n'),
            (b'FNMGMT  CFG', config),
            (b'FNMKEY  DAT', self.files[b'FNMKEY.DAT']),

        ]
        floppy, profiles = files[:3], files[3:]
        self.stopping = False
        self.exits = 0
        self.live = set()
        if wifi:
            binary = Path(wifi).read_bytes()
            assert sha256(binary).hexdigest() == '6d08e9fa8f6726196b4b05d3c724a7527bafe669f7ea3602d57f88e80fab8082'
            floppy.append((b'FNWIFI  COM',binary))
            self.files[b'FNKEY.DAT'] = b'fedcba9876543210'*2
            if diagnostics:
                profiles.append((b'FNJOBS  CFG',b'DIAG'))
            profiles.append((b'FNKEY   DAT',self.files[b'FNKEY.DAT']))
        self.u = guest.boot_guest(sys.argv[1], sys.argv[2], floppy, self.intercept, profiles)
        put(0x180, 0x500)
        self.u.mem_write(0xf0503, b'PKT DRVR')
        self.paused = False
        self.u.emu_start(0x7c00,0x1fffff,count=6000000)
        assert self.paused and b'READY' in self.log, (self.log[-250:],guest.log)

    def stop(self):
        assert self.live == {1,2}
        self.stopping = True
        self.step([])
        assert not self.live and b'STOPPED' in self.log, self.log[-220:]
        print('PASS STOPPED, both handles released, DOS exit 0')

    def intercept(self,n,ax):
        if n == 0xfe:
            assert not get('EFLAGS') & 1, ('EXEC failed',ax)
            return True
        if n == 0xfd:
            assert self.stopping and ax == 0, (ax,self.log[-220:])
            self.exits += 1
            self.paused = True
            self.u.emu_stop()
            return True
        if n == 0x16 and self.stopping and ax >> 8 in (0,1):
            setreg(AX=0x011b,EFLAGS=get('EFLAGS') & ~64)
            return True
        if n == 0x60:
            if ax == 0x300:
                self.live.remove(get('BX'))
                setreg(EFLAGS=get('EFLAGS') & ~1)
                return True
            if ax == 0x201:
                self.segment = get('ES')
            self.intr(self.u,n,None)
            if ax == 0x201:
                self.live.add(get('AX'))
            return True
        if n == 0x10 and ax >> 8 == 0xe:
            self.log.append(ax & 255)
        if n == 0x16 and ax >> 8 == 1 and b'READY' in self.log:
            self.intr(self.u,n,None)
            return True
        if n == 0x21 and ax >> 8 == 0x39:
            self.created.append(bytes(self.u.mem_read(get('DS')*16+get('DX'),64)).split(b'\0')[0])
        return False


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (4,5):
        raise SystemExit('Usage: python tests/rc8_guest.py KERNEL.SYS FERRIC-DOS-PXE.IMG FNMGMT.COM [FNWIFI.COM]')
    wifi = sys.argv[4] if len(sys.argv) == 5 else None
    roles = (b'reader', b'publisher', b'operator', b'admin')
    cases = [(r,d) for d in ((False,True) if wifi else (True,)) for r in roles]
    for role, diagnostics in cases:
        machine = Guest(role, wifi, diagnostics)
        if wifi:
            check_service(machine, diagnostics=diagnostics)
            machine.stop()
            machine.stopping = False
            machine.handlers.clear()
            machine.log.clear()
            # DOS reuses the child segment. BIOS disk reads via mem_write
            # can leave Unicorn translations of the previous COM cached.
            machine.u.ctl_flush_tb()
            machine.step([])
            assert machine.live == {1,2} and b'READY' in machine.log
        check_service(machine, role, b'C:\\TEST')
        # Check disk state independently of the reply and DOS call log.
        pos = (18+33)*512+64
        sample = guest.hdd[pos:pos+32]
        if role == b'publisher':
            assert sample[:12] == b'SAMPLE     \x10'
            assert int.from_bytes(sample[26:28],'little') >= 9
        else:
            assert not any(guest.hdd[pos:pos+448])
        print(role.decode(), 'PASS FAT12 directory', 'created' if sample[0] else 'unchanged')
        machine.stop()
        assert machine.exits == (2 if wifi else 1)
