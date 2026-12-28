#!/usr/bin/env python3
"""Patch the Mac dedicated server so bots can join.

The 1.7.1b15 server builds JOINID from the player IP string. A bot has a nil
IP pointer, and the server crashes on the first byte read. This patch reloads
the IP pointer, and if it is still nil it sets JOINID to 0 and skips the parse.
"""

from pathlib import Path
import sys

SITE = 0x20BFC
CAVE = 0x1AB531
ORIGINAL = bytes.fromhex("488b840250ffffff0fb630")
PATCHED_SITE = bytes.fromhex("e930a91800909090909090")
CAVE_BYTES = bytes.fromhex(
    "488b840250ffffff4885c07511488d0dcb8e070066c7010000"
    "e9b958e7ff0fb630e9b056e7ff"
)


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: patch-server.py soldatserver_x64.bin", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    data = bytearray(path.read_bytes())
    if len(data) != 3527832:
        print(f"unexpected server size: {len(data)}", file=sys.stderr)
        return 1
    site = bytes(data[SITE:SITE + len(ORIGINAL)])
    cave = bytes(data[CAVE:CAVE + len(CAVE_BYTES)])
    if site == PATCHED_SITE and cave == CAVE_BYTES:
        print("server already patched")
        return 0
    if site != ORIGINAL:
        print(f"unexpected bytes at {SITE:#x}: {site.hex()}", file=sys.stderr)
        return 1
    if cave != bytes(len(CAVE_BYTES)):
        print(f"patch cave at {CAVE:#x} is not empty", file=sys.stderr)
        return 1
    data[SITE:SITE + len(PATCHED_SITE)] = PATCHED_SITE
    data[CAVE:CAVE + len(CAVE_BYTES)] = CAVE_BYTES
    path.write_bytes(data)
    print("patched", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
