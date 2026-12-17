"""RC8 management application launched by a minimal FreeDOS test shell."""
import sys
from pathlib import Path
from hashlib import sha256
from struct import pack
import freedos_guest as guest
from freedos_guest import get, put
from rc8_roles import Wifi, check_role


def launcher():
    # Resize the shell, select C:, then DOS EXEC the original COM on A:.
    # The parameter block at 0140h points to the command tail at 0180h.
    code = bytes.fromhex(
        'bc fe 0f bb 00 01 b4 4a cd 21 '  # SP=0ffe, resize to 100h paragraphs
        'b2 02 b4 0e cd 21 '              # default drive C:
        '8c 0e 44 01 8c 0e 48 01 8c 0e 4c 01 '  # store CS for tail and FCBs
        'ba 60 01 bb 40 01 b8 00 4b cd 21 cd fe')
    block = pack('<7H',0,0x180,0,0x5c,0,0x6c,0)
    tail = b' C:\\FNETRC8\\LEASE.CFG'
    program = code.ljust(64,b'\0') + block.ljust(32,b'\0') + b'A:\\FNMGMT.COM\0'
    return program.ljust(128,b'\0') + bytes([len(tail)]) + tail + b'\r'


class Guest(Wifi):
    def __init__(self, role):
        image = Path(sys.argv[3]).read_bytes()
        assert sha256(image).hexdigest() == '1aeae1e4b91175c3012269a102bd89c726161bfcf52cdcb814405044d4cd338e'
        self.files = {b'FNMKEY.DAT': b'0123456789abcdef'*2}
        self.created, self.handlers, self.frames = [], [], []
        self.log = bytearray()
        config = role + b' C:\\TEST' + (b' C:\\COMMAND.COM' if role == b'admin' else b'')
        files = [
            (b'CONFIG  SYS', b'SHELL=A:\\START.COM\r\n'),
            (b'START   COM', launcher()),
            (b'FNMGMT  COM', image),
            (b'LEASE   CFG', b'PACKETINT 0x60\r\nIPADDR 192.0.2.1\r\nNETMASK 255.255.255.0\r\n'),
            (b'FNPEER  CFG', b'ALLOW=192.0.2.2\r\n'),
            (b'FNMGMT  CFG', config),
            (b'FNMKEY  DAT', self.files[b'FNMKEY.DAT']),

        ]
        self.u = guest.boot_guest(sys.argv[1], sys.argv[2], files[:3], self.intercept, files[3:])
        put(0x180, 0x500)
        self.u.mem_write(0xf0503, b'PKT DRVR')
        self.paused = False
        self.u.emu_start(0x7c00,0x1fffff,count=6000000)
        assert self.paused and b'READY' in self.log, (self.log[-250:],guest.log)

    def intercept(self,n,ax):
        if n == 0x60:
            if ax == 0x201:
                self.segment = get('ES')
            self.intr(self.u,n,None)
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
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit('Usage: python tests/rc8_guest.py KERNEL.SYS FERRIC-DOS-PXE.IMG FNMGMT.COM')
    for role in (b'reader', b'publisher', b'operator', b'admin'):
        machine = Guest(role)
        check_role(machine, role, b'C:\\TEST')
        # Check disk state independently of the reply and DOS call log.
        pos = (18+33)*512+64
        sample = guest.hdd[pos:pos+32]
        if role == b'publisher':
            assert sample[:12] == b'SAMPLE     \x10'
            assert int.from_bytes(sample[26:28],'little') >= 9
        else:
            assert not any(guest.hdd[pos:pos+448])
        print(role.decode(), 'PASS FAT12 directory', 'created' if sample[0] else 'unchanged')
