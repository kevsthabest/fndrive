"""QEMU guest integration stage for FNDRIVE Phase 1.

Boots the pinned FreeDOS build 2046 kernel in QEMU with the Crynwr
NE2000 packet driver, a configured FNSTACK (built by fnstack's own
configure.py logic), and the real FNDRIVE.COM, against the real
slice 1a drive server running on the host. QEMU user networking
(slirp) puts the server at 10.0.2.2 from the guest's point of view,
so the whole TCP path is genuine: guest redirector -> kernel ->
FNSTACK -> NE2000 -> slirp -> host TCP -> drive_server.py.

The guest console is redirected to COM1; the serial log plus the
server audit log are the evidence. Verdict lines are printed at the
end; exit status is 0 only when every check passes.

Inputs are read, never modified: the pinned KERNEL.SYS and FreeCOM
from the DynaBook C: mirror (hash-checked against the pin in
tests/check_sda.py), NE2000.COM from the same mirror, FNSTACK.COM
from the fnstack repo, and the stock FreeDOS boot floppy (boot
sector only) from the qemu-agentd tooling folder.
"""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOME = Path.home()
WORK = Path("/tmp/fndrive-guest")
MIRROR = HOME / "workspace/dynabook-freedos"
FNSTACK_REPO = HOME / "workspace/projects/fnstack"
# FNDRIVE_QEMU overrides the QEMU binary: the extracted local
# build's modules and the system module directory can drift out
# of step across VM image updates (the local 8.2.2 aborts loading
# the system's newer ui/audio modules), and a same-version system
# QEMU is the drop-in replacement.
QEMU_BIN = Path(os.environ.get(
    "FNDRIVE_QEMU",
    str(HOME / "workspace/tools/qemu-local/bin/qemu-system-i386")))
MTOOLS = HOME / "workspace/tools/qemu-local/root/usr/bin"
STOCK_IMG = HOME / "workspace/tools/qemu-agentd/144m/x86BOOT.img"
KERNEL_PIN = "abb91e548200f8d58ab91fd5f3c0edb94f5c631dba128f6fcd269d4eb1696237"

GUEST_IP = "10.0.2.15"
HOST_IP = "10.0.2.2"          # slirp gateway/host address
PORT = 18023
KEY = "a1b2c3d4e5f60718293a4b5c6d7e8f90"   # guest-stage publisher key


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def mtool(name):
    return str(MTOOLS / name)


def build_fnbench():
    """Configure FNSTACK.COM for the guest lease via fnstack's own code."""
    spec = importlib.util.spec_from_file_location(
        "fnstack_configure", FNSTACK_REPO / "configure.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    lease = (f"PACKETINT 0x60\nIPADDR {GUEST_IP}\n"
             f"NETMASK 255.255.255.0\nGATEWAY {HOST_IP}\n")
    image = (FNSTACK_REPO / "FNSTACK.COM").read_bytes()
    return mod.configure(image, lease, HOST_IP)


def build_workspace():
    games = WORK / "ws/GAMES"
    freedos = WORK / "ws/FREEDOS"
    (games / "SUBDIR").mkdir(parents=True, exist_ok=True)
    freedos.mkdir(parents=True, exist_ok=True)
    (games / "HELLO.TXT").write_bytes(b"Hello from the host workspace.\r\n")
    (games / "SUBDIR" / "INNER.TXT").write_bytes(b"Inner file, second level.\r\n")
    (games / "BIG.BIN").write_bytes(bytes((i * 7 + 3) & 0xFF for i in range(5000)))
    # 200,000 bytes: crosses the 64 KiB SFT position boundary three
    # times. The 5,000-byte file alone let a 16-bit position add
    # ship to hardware (2026-12-17 qualification); this one cannot.
    # The pattern's byte depends on the high address bits — a
    # 256-byte-periodic pattern would make a wrapped copy compare
    # identical to the original.
    (games / "BIG64.BIN").write_bytes(
        bytes(((i >> 9) ^ i) & 0xFF for i in range(200_000)))
    # 5,000,000 bytes: the sustained-transfer soak. On hardware a
    # 4 MB copy stopped delivering at ~1.3 MB (2026-12-17), a
    # scale neither the 5,000- nor the 200,000-byte file reaches;
    # this gives frame-count-dependent failures a place to
    # reproduce off-machine. The pattern's period is 2^17 bytes,
    # so the file is one period tiled — still blind to nothing at
    # the 64 KiB boundary.
    block = bytes(((i >> 9) ^ i) & 0xFF for i in range(131_072))
    (games / "BIG5.BIN").write_bytes((block * 39)[:5_000_000])
    # E-acute is CP437 0x90: representable, so the name must survive
    # the OEM round trip and show up in a guest DIR.
    (games / "CAFÉ.TXT").write_bytes("Cafe file, accented name.\r\n".encode("utf-8"))
    (freedos / "FD.TXT").write_bytes(b"Read-only workspace file.\r\n")
    return games, freedos


def build_server_config(games, freedos):
    prof = WORK / "profiles"
    prof.mkdir(parents=True, exist_ok=True)
    for role in ("reader", "operator", "admin", "publisher"):
        (prof / f"{role}.key").write_text(KEY if role == "publisher"
                                          else "00" * 16, encoding="ascii")
    config = {
        "allow": ["127.0.0.1"],
        "audit_log": str(WORK / "drive-audit.log"),
        "listen": "0.0.0.0",
        "port": PORT,
        "profiles": {r: str(prof / f"{r}.key")
                     for r in ("reader", "operator", "admin", "publisher")},
        "workspaces": {
            "GAMES": {"grants": ["publisher"], "mode": "write",
                      "path": str(games)},
            "FREEDOS": {"grants": ["publisher"], "mode": "read",
                        "path": str(freedos)},
        },
    }
    cfg_path = WORK / "workspaces.json"
    cfg_path.write_text(json.dumps(config, indent=1), encoding="utf-8")
    return cfg_path


def build_image(fnbench):
    kernel = MIRROR / "KERNEL.SYS"
    digest = hashlib.sha256(kernel.read_bytes()).hexdigest()
    if digest != KERNEL_PIN:
        raise SystemExit(f"pinned kernel mismatch: {digest}")
    img = WORK / "guest.img"
    run(["dd", "if=/dev/zero", f"of={img}", "bs=512", "count=2880"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    run([mtool("mformat"), "-i", img, "-f", "1440", "::"])
    # Transplant the FreeDOS boot sector; mformat's own looks for IO.SYS.
    run(["dd", f"if={STOCK_IMG}", f"of={img}", "bs=512", "count=1",
         "conv=notrunc"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def put(local, name=None):
        run([mtool("mcopy"), "-o", "-i", img, local,
             "::" + (name or Path(local).name)])

    put(kernel, "KERNEL.SYS")                      # kernel first
    put(MIRROR / "FREEDOS/BIN/COMMAND.COM", "COMMAND.COM")
    put(MIRROR / "FREEDOS/DRIVERS/CRYNWR/NE2000.COM", "NE2000.COM")
    (WORK / "FNBENCH.COM").write_bytes(fnbench)
    put(WORK / "FNBENCH.COM")
    put(REPO / "FNDRIVE.COM")
    probe_src = Path(__file__).with_name("probe.asm")
    if probe_src.exists():
        nasm = HOME / "workspace/tools/nasm/usr/bin/nasm"
        run([nasm, "-f", "bin", "-o", WORK / "PROBE.COM", probe_src])
        put(WORK / "PROBE.COM")
    cfg = (f"SERVER {HOST_IP}\r\nPORT {PORT}\r\nKEYFILE KEY.TXT\r\n"
           f"MAP GAMES N\r\nMAP FREEDOS P\r\n").encode("ascii")
    (WORK / "FNDRIVE.CFG").write_bytes(cfg)
    put(WORK / "FNDRIVE.CFG")
    (WORK / "KEY.TXT").write_bytes((KEY + "\r\n").encode("ascii"))
    put(WORK / "KEY.TXT")
    (WORK / "FDCONFIG.SYS").write_bytes(
        b"SHELL=A:\\COMMAND.COM A:\\ /E:1024 /P\r\n"
        b"FILES=40\r\nBUFFERS=20\r\nLASTDRIVE=Z\r\n")
    put(WORK / "FDCONFIG.SYS")
    put(WORK / "AUTOEXEC.BAT")
    return img


def build_autoexec():
    eacute = "\u00c9"          # CP437 0x90, E-acute
    lines = [
        "@ECHO OFF",
        "ECHO FNDRIVE GUEST TEST START > COM1",
        "NE2000 0x60 > COM1",
        "FNBENCH > COM1",
        "CTTY COM1",
        "FNDRIVE LOAD",
        "FNDRIVE STATUS",
        "PROBE.COM",
        "TYPE N:\\PRB.TXT",
        "DEL N:\\PRB.TXT",
        "DIR N:\\",
        "TYPE N:\\HELLO.TXT",
        "DIR N:\\SUBDIR",
        f"TYPE N:\\CAF{eacute}.TXT",
        "DIR N:\\HELLO.TXT",
        "ECHO REDIRWRITE > N:\\ECHO.TXT",
        "TYPE N:\\ECHO.TXT",
        "COPY N:\\HELLO.TXT A:\\H.TXT",
        "TYPE A:\\H.TXT",
        "COPY A:\\KEY.TXT N:\\K.TXT",
        "TYPE N:\\K.TXT",
        "DEL N:\\K.TXT",
        "COPY N:\\HELLO.TXT N:\\SMALL.TXT",
        "TYPE N:\\SMALL.TXT",
        "COPY N:\\BIG.BIN N:\\BIG2.BIN",
        "DIR N:\\BIG2.BIN",
        "COPY N:\\BIG64.BIN N:\\BIG64C.BIN",
        "DIR N:\\BIG64C.BIN",
        "COPY N:\\BIG5.BIN N:\\BIG5C.BIN",
        "DIR N:\\BIG5C.BIN",
        "REN N:\\HELLO.TXT RENAMED.TXT",
        "DIR N:\\",
        "DEL N:\\ECHO.TXT",
        "DIR P:\\",
        "TYPE P:\\FD.TXT",
        "CTTY CON",
        "ECHO FNDRIVE GUEST TEST END > COM1",
    ]
    (WORK / "AUTOEXEC.BAT").write_bytes(
        ("\r\n".join(lines) + "\r\n").encode("cp437"))


CHECKS = [
    ("stack and redirector loaded", ["FNDRIVE GUEST TEST START"]),
    ("raw INT 21h probe passed", ["PROBE END", "AX=0020 CF=0"]),
    ("drive letters answered DIR", ["Directory of N:\\"]),
    ("hello file read over the wire", ["Hello from the host workspace."]),
    ("subdirectory find works", ["INNER"]),
    ("accented OEM name listed and read",
     ["CAFÉ", "Cafe file, accented name."]),
    ("shell redirect write round-trips", ["REDIRWRITE"]),
    ("small copy read back", ["N:\\SMALL.TXT"]),
    ("rename took effect on the server", ["RENAMED"]),
    ("5000-byte copy listed at full size", ["BIG2", "5,000"]),
    ("200000-byte copy listed at full size", ["BIG64C", "200,000"]),
    ("5000000-byte copy listed at full size", ["BIG5C", "5,000,000"]),
    ("read-only workspace listed", ["Directory of P:\\"]),
    ("read-only file read", ["Read-only workspace file."]),
    ("guest reached the end marker", ["FNDRIVE GUEST TEST END"]),
]


TRACE = os.environ.get("FNDRIVE_GUEST_TRACE") == "1"
OPS = {0x01: "ATTACH", 0x02: "DETACH", 0x03: "HEALTH", 0x10: "DOPEN",
       0x11: "DCREATE", 0x12: "DREAD", 0x13: "DWRITE", 0x14: "DSEEK",
       0x15: "DCLOSE", 0x16: "DSTAT", 0x17: "DFIND", 0x18: "DMKDIR",
       0x19: "DRMDIR", 0x1A: "DREN", 0x1B: "DDEL", 0x1C: "DATTR",
       0x1D: "DFREE"}


def trace_proxy(listen_port, target_port, log_path):
    """Frame-logging TCP proxy: guest -> proxy -> real server.

    The line phase (banner/AUTH/ROLE/DRIVE) is logged as text with the
    credential redacted; after the DRIVE switch, frames are logged by
    opcode, kind, status and body length. Bodies are never logged.
    """
    import socket
    import threading

    log = open(log_path, "w", encoding="utf-8")

    def note(msg):
        log.write(msg + "\n")
        log.flush()

    def pump(src, dst, tag):
        buf = b""
        binary = False
        try:
            while True:
                data = src.recv(4096)
                if not data:
                    break
                dst.sendall(data)
                buf += data
                while True:
                    if not binary:
                        end = buf.find(b"\r\n")
                        if end < 0:
                            break
                        line, buf = buf[:end], buf[end + 2:]
                        text = line.decode("ascii", errors="replace")
                        if text.startswith("AUTH"):
                            text = "AUTH <redacted>"
                        note(f"{tag} LINE {text}")
                        if text.startswith("200 DRIVE") or \
                                text.startswith("DRIVE 1"):
                            binary = True
                    else:
                        if len(buf) < 16:
                            break
                        magic, ver, op, kind = buf[0:2], buf[2], buf[3], buf[4]
                        status, rid = int.from_bytes(buf[6:8], "little"), \
                            int.from_bytes(buf[8:12], "little")
                        blen = int.from_bytes(buf[12:14], "little")
                        if len(buf) < 16 + blen:
                            break
                        body = buf[16:16 + blen]
                        buf = buf[16 + blen:]
                        extra = ""
                        if tag == "C2S" and op in (0x10, 0x11, 0x17, 0x1A):
                            # Path-bearing requests only: the pattern or
                            # path bytes are the diagnostic, no secrets.
                            extra = " body=" + body.hex()
                        note(f"{tag} FRAME {OPS.get(op, hex(op))} "
                             f"kind={kind} status={status:#x} id={rid} "
                             f"body={blen}{extra}")
        except OSError:
            pass
        finally:
            try:
                dst.shutdown(socket.SHUT_WR)
            except OSError:
                pass

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", listen_port))
    srv.listen(1)
    note("proxy listening")

    def serve():
        # Accept in a thread: the guest does not connect until QEMU
        # boots, and the caller must go on to start it.
        conn, _ = srv.accept()
        upstream = socket.create_connection(("127.0.0.1", target_port))
        for args in ((conn, upstream, "C2S"), (upstream, conn, "S2C")):
            threading.Thread(target=pump, args=args, daemon=True).start()

    threading.Thread(target=serve, daemon=True).start()
    return srv


def main():
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    fnbench = build_fnbench()
    print("FNBENCH.COM", hashlib.sha256(fnbench).hexdigest())
    print("FNDRIVE.COM",
          hashlib.sha256((REPO / "FNDRIVE.COM").read_bytes()).hexdigest())
    games, freedos = build_workspace()
    cfg_path = build_server_config(games, freedos)
    proxy = None
    if TRACE:
        # The server moves to PORT+1; the guest still dials PORT and
        # the proxy logs every frame on the way through.
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        cfg["port"] = PORT + 1
        cfg_path.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
        proxy = trace_proxy(PORT, PORT + 1, WORK / "trace.log")
    build_autoexec()
    img = build_image(fnbench)

    server_log = open(WORK / "server.log", "wb")
    server = subprocess.Popen(
        [sys.executable, str(REPO / "server/drive_server.py"),
         "--config", str(cfg_path)],
        stdout=server_log, stderr=subprocess.STDOUT)
    time.sleep(1.0)
    if server.poll() is not None:
        print((WORK / "server.log").read_text(errors="replace"))
        raise SystemExit("drive server failed to start")
    serial = WORK / "guest.log"
    qemu = subprocess.Popen([
        str(QEMU_BIN), "-cpu", "pentium3", "-machine", "pc", "-m", "256",
        "-accel", "tcg", "-display", "none",
        "-serial", f"file:{serial}",
        "-netdev", "user,id=n0",
        "-device", "ne2k_isa,netdev=n0,iobase=0x300,irq=9",
        "-drive", f"file={img},format=raw,if=floppy", "-boot", "a",
    ])
    try:
        deadline = time.time() + 240
        while time.time() < deadline:
            if serial.exists() and "FNDRIVE GUEST TEST END" in \
                    serial.read_bytes().decode("cp437", errors="replace"):
                time.sleep(2)
                break
            if qemu.poll() is not None:
                break
            time.sleep(2)
    finally:
        qemu.terminate()
        try:
            qemu.wait(timeout=10)
        except subprocess.TimeoutExpired:
            qemu.kill()
        server.terminate()
        server.wait(timeout=10)
        server_log.close()

    log = serial.read_bytes().decode("cp437", errors="replace") \
        if serial.exists() else ""
    print("=== GUEST SERIAL ===")
    print(log)
    audit = WORK / "drive-audit.log"
    print("=== SERVER AUDIT ===")
    print(audit.read_text(errors="replace") if audit.exists() else "(none)")
    if proxy is not None:
        print("=== FRAME TRACE ===")
        print((WORK / "trace.log").read_text(errors="replace"))
    print("=== VERDICT ===")
    failed = 0
    for name, needles in CHECKS:
        ok = all(n in log for n in needles)
        print(("PASS " if ok else "FAIL ") + name)
        failed += 0 if ok else 1
    renamed = games / "RENAMED.TXT"
    hello = b"Hello from the host workspace.\r\n"
    small_ok = (games / "SMALL.TXT").exists() and \
        (games / "SMALL.TXT").read_bytes() == hello
    big2 = games / "BIG2.BIN"
    big_ok = big2.exists() and big2.read_bytes() == \
        (games / "BIG.BIN").read_bytes()
    big64 = games / "BIG64C.BIN"
    big64_ok = big64.exists() and big64.read_bytes() == \
        (games / "BIG64.BIN").read_bytes()
    big5 = games / "BIG5C.BIN"
    big5_ok = big5.exists() and big5.read_bytes() == \
        (games / "BIG5.BIN").read_bytes()
    echo_gone = not (games / "ECHO.TXT").exists()
    print(("PASS " if renamed.exists() else "FAIL ")
          + "server workspace shows the rename")
    print(("PASS " if small_ok else "FAIL ")
          + "small copy content matches on the server")
    print(("PASS " if big_ok else "FAIL ")
          + "5000-byte copy content matches on the server")
    print(("PASS " if big64_ok else "FAIL ")
          + "200000-byte copy content matches on the server")
    print(("PASS " if big5_ok else "FAIL ")
          + "5000000-byte copy content matches on the server")
    print(("PASS " if echo_gone else "FAIL ")
          + "server workspace shows the delete")
    failed += 0 if (renamed.exists() and small_ok and big_ok
                    and big64_ok and big5_ok and echo_gone) else 1
    print("GUEST RUN", "PASS" if failed == 0 else "INCOMPLETE")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
