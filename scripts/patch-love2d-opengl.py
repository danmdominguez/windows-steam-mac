#!/usr/bin/env python3
"""Patch Intravenous's Love2D love.dll so Wine on macOS gets an OpenGL core context.

macOS only grants OpenGL 3.2+ core contexts when GLFW_OPENGL_FORWARD_COMPAT is set.
This Love2D build requests a core profile and leaves that flag off, so Wine falls
back to OpenGL 2.1 and the game exits with:

    GLSL 3 shaders are not supported on this system!

The patch replaces the flag write with `esi = dl | 2`, which keeps the caller's
value and always sets the forward-compatible bit.

This byte sequence is for the love.dll shipped with Intravenous. The script
refuses to patch any other file.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ORIGINAL = bytes.fromhex("84d2ba010000000f45f2")
PATCHED = bytes.fromhex("0fb6f283ce0290909090")


def find_unique(data: bytes, needle: bytes) -> int:
    first = data.find(needle)
    if first < 0:
        return -1
    if data.find(needle, first + 1) >= 0:
        raise SystemExit("refusing to patch: the OpenGL sequence appears more than once")
    return first


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("love_dll", type=Path)
    args = parser.parse_args()
    path = args.love_dll.expanduser().resolve()
    if not path.is_file():
        raise SystemExit(f"love.dll not found: {path}")

    data = bytearray(path.read_bytes())
    if find_unique(data, PATCHED) >= 0 and data.find(ORIGINAL) < 0:
        print(f"already patched: {path}")
        return 0

    offset = find_unique(bytes(data), ORIGINAL)
    if offset < 0:
        raise SystemExit(
            "this love.dll does not match the Intravenous OpenGL sequence; "
            "do not copy patch bytes from another build"
        )

    backup = path.with_name(path.name + ".original")
    if not backup.exists():
        shutil.copy2(path, backup)
        print(f"saved original: {backup}")

    data[offset : offset + len(PATCHED)] = PATCHED
    path.write_bytes(data)
    print(f"patched {path} at offset {offset}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
