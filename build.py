#!/usr/bin/env python3
"""Build FNDRIVE.COM with NASM.

Cross-platform (Windows and Linux): needs `nasm` on PATH (the
sandbox copy lives in ~/workspace/tools/nasm/usr/bin). Prints the
size and SHA-256 so build evidence can be recorded in Handoff.md
verbatim, matching the FNIPX build's convention.
"""
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGETS = [
    (ROOT / "src" / "fndrive.asm", ROOT / "FNDRIVE.COM"),
]


def main() -> int:
    for src, out in TARGETS:
        result = subprocess.run(
            ["nasm", "-f", "bin", "-o", str(out), str(src)],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            sys.stdout.write(result.stdout)
            sys.stderr.write(result.stderr)
            return result.returncode
        data = out.read_bytes()
        print(f"{out.name}: {len(data)} bytes")
        print(f"SHA-256:   {hashlib.sha256(data).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
