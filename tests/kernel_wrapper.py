"""Exercise build 2046's actual network_redirector_mx wrapper in isolation.

The file offset is specific to the pinned disk image. Only the INT 2Fh
responder is synthetic. No installed redirector or DOS boot is implied.
"""
import hashlib
from pathlib import Path
from struct import pack, unpack
import sys
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INTR
from unicorn import x86_const as x

PIN = "abb91e548200f8d58ab91fd5f3c0edb94f5c631dba128f6fcd269d4eb1696237"
ENTRY, RETURN = 0x37f8, 0x4000


def invoke(image, function, arg, result, failure=False, params=b""):
    cpu = Uc(UC_ARCH_X86, UC_MODE_16)
    cpu.mem_map(0, 0x40000)
    cpu.mem_write(0x37d8, image[0x37d8:0x3894])
    registers = {n: getattr(x, "UC_X86_REG_" + n)
                 for n in "AX BX CX DX SI DI BP DS ES SS SP IP EFLAGS".split()}

    def get(name):
        return cpu.reg_read(registers[name])

    def put(name, value):
        cpu.reg_write(registers[name], value)

    for name in ("DS", "SS"):
        put(name, 0x1000)
    put("SP", 0x8000)
    for name, value in (("SI", 0x1111), ("DI", 0x2222), ("BP", 0x3333)):
        put(name, value)
    # Pascal stack: near return IP, argument, far SFT/CDS and function.
    cpu.mem_write(0x18000, pack("<5H", RETURN, arg, 0x456, 0x2000, function))
    if params:
        cpu.mem_write(0x10000+arg, params)
    calls = []

    def redirector(_, number, context):
        assert number == 0x2f and get("AX") == function
        # 110F branches before MOV DI,DX. It does not receive an SFT in ES:DI.
        expected_di = 0x2222 if function == 0x110f else 0x456
        assert (get("ES"), get("DI")) == (0x2000, expected_di)
        calls.append({k:get(k) for k in registers})
        for name, value in result.items():
            put(name, value)
        put("EFLAGS", (get("EFLAGS") & ~1) | int(failure))

    cpu.hook_add(UC_HOOK_INTR, redirector)
    cpu.emu_start(ENTRY, RETURN, count=100)
    assert get("IP") == RETURN and get("SP") == 0x800a and len(calls) == 1
    assert (get("SI"), get("DI"), get("BP")) == (0x1111, 0x2222, 0x3333)
    return calls[0], get("AX"), get("DX"), bytes(cpu.mem_read(0x10600, 10))


def check(path):
    image = Path(path).read_bytes()
    if hashlib.sha256(image).hexdigest() != PIN:
        raise ValueError("Wrong kernel. Do not reuse build-specific offsets.")
    for fn in (0x1108, 0x1109):
        for returned in (0, 7, 502):
            state, ax, dx, _ = invoke(image, fn, 502, {"CX":returned})
            assert state["CX"] == 502 and (dx,ax) == (0,returned)
        for error in (2, 6, 0x13, 0x15, 0x70):
            _, ax, dx, _ = invoke(image, fn, 502, {"AX":error}, True)
            assert (dx,ax) == (0xffff, 0x10000-error)
    print("PASS 1108/1109 short counts, EOF and signed error propagation")
    wire = pack("<4H", 8, 30000, 512, 50000)
    spc, free, bps, total = unpack("<4H", wire)
    for fn in (0x110c, 0x11a3):
        if fn == 0x110c:
            words = (spc, total, bps, free, 0)
            expected = (8, 50000, 512, 30000, 0)
        else:
            words = (*divmod(spc * total, 65536), *divmod(spc * free, 65536), bps)
            expected = (6, 6784, 3, 43392, 512)
        _, ax, _, data = invoke(image, fn, 0x600, dict(zip(("AX","BX","CX","DX","SI"),words)))
        assert ax == 0 and unpack("<5H", data) == expected
        _, ax, _, data = invoke(image, fn, 0x600, {"AX":0x15}, True)
        assert ax == 0xffff and data == bytes(10)
    print("PASS 110C/11A3 register order and failure sentinel")
    for action in (1, 2, 3):
        state, ax, _, _ = invoke(image, 0x112e, 0x20, {"CX":action})
        assert state["CX"] == 0 and ax == action
    _, ax, _, _ = invoke(image, 0x112e, 0x20, {"AX":0x50}, True)
    assert ax == 0xffb0
    _, ax, _, _ = invoke(image, 0x110f, 0, {"AX":0x21})
    assert ax == 0x21
    print("PASS 112E action/error and 110F attribute return")
    for unlock in (0,1):
        state, ax, _, _ = invoke(image, 0x110a, 0x600, {}, params=pack("<IIB",7,50,unlock))
        assert (state["BX"] & 255, state["CX"], state["DX"], ax) == (unlock,1,0x600,0)
    state, ax, dx, _ = invoke(image, 0x1121, 0x600, {"DX":1,"AX":42}, params=pack("<i",-7))
    assert (state["CX"],state["DX"],dx,ax) == (0xffff,0xfff9,1,42)
    print("PASS 110A lock/unlock discriminator and 1121 signed displacement")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Usage: python tests/kernel_wrapper.py PATH_TO_PINNED_KERNEL.SYS (assertions required)")
    check(sys.argv[1])
