"""Check build 2046 operands against the assembly without booting DOS."""
import hashlib
from pathlib import Path
import re
import sys


def check(image, source):
    if hashlib.sha256(image).hexdigest() != "abb91e548200f8d58ab91fd5f3c0edb94f5c631dba128f6fcd269d4eb1696237":
        raise ValueError("Expected pinned FreeDOS KERNEL.SYS")

    def operand(at, opcode):
        if image[at:at+len(opcode)] != opcode:
            raise ValueError(f"Unexpected instruction at {at:x}")
        start = at + len(opcode)
        return int.from_bytes(image[start:start+2], "little")

    # DosFindFirst saves SAttr from BL and substitutes the DTA before 111Bh.
    # Anchor the SDA to its current-DTA pointer at +0Ch.
    base = operand(0x57c8, b"\xa3") - 0x0c
    if operand(0x57e3, b"\xb8") != 0x111b:
        raise ValueError("Missing find-first dispatch")
    # DosRename passes the source in AX and target in DX to DosRenameTrue.
    fields = {
        "SDA_FINDATTR": operand(0x57c1, b"\x88\x1e"),
        "SDA_FNAME": operand(0x5ad4, b"\xb8"),
        "SDA_FNAME2": operand(0x5ad1, b"\xba"),
    }
    for field, address in fields.items():
        match = re.search(rf"^{field}\s+equ\s+([0-9a-f]+)h\b", source, re.I | re.M)
        if not match or int(match[1], 16) != address - base:
            raise ValueError(f"{field} must be {address-base:X}h")
        print(f"PASS {field} SDA+{address-base:X}h")


if __name__ == "__main__":
    check(Path(sys.argv[1]).read_bytes(),
          (Path(__file__).resolve().parents[1] / "src/fndrive.asm").read_text("utf-8"))
