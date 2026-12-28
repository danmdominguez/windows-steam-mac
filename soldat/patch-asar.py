#!/usr/bin/env python3
"""Add the Soldat menu files to the launcher asar and load config-bridge.js."""

from pathlib import Path
import hashlib
import json
import struct
import sys

BLOCK = 4194304
BRIDGE_TAG = '<script src=app://./config-bridge.js></script>'
JS_REPLACEMENTS = (
    (
        'content_dir+"/configs/server.cfg"',
        'content_dir+"/../MacOS/soldat.ini"',
    ),
    (
        'saveMapslist(){i.writeFile(this.$store.state.Settings.content_dir+"/mapslist.txt",this.configFile,e=>{if(e)throw e})}',
        'saveMapslist(){const p=this.$store.state.Settings.content_dir;i.writeFile(p+"/mapslist.txt",this.mapslistFile,e=>{if(e)throw e});i.writeFile(p+"/../MacOS/mapslist.txt",this.mapslistFile,e=>{if(e)throw e})}',
    ),
)


def read_asar(path: Path):
    raw = path.read_bytes()
    header_size = struct.unpack_from("<I", raw, 4)[0]
    json_size = struct.unpack_from("<I", raw, 12)[0]
    header = json.loads(raw[16:16 + json_size])
    data_off = 8 + header_size
    files = {}

    def walk(node, prefix=""):
        for name, child in node.get("files", {}).items():
            rel = f"{prefix}/{name}" if prefix else name
            if "files" in child:
                walk(child, rel)
            else:
                start = data_off + int(child["offset"])
                files[rel] = raw[start:start + child["size"]]

    walk(header)
    return files


def write_asar(path: Path, files: dict):
    root = {"files": {}}
    blobs = []
    offset = 0
    for rel in sorted(files):
        data = files[rel]
        blocks = [hashlib.sha256(data[i:i + BLOCK]).hexdigest() for i in range(0, max(len(data), 1), BLOCK)]
        if not data:
            blocks = [hashlib.sha256(b"").hexdigest()]
        entry = {
            "size": len(data),
            "offset": str(offset),
            "integrity": {
                "algorithm": "SHA256",
                "hash": hashlib.sha256(data).hexdigest(),
                "blockSize": BLOCK,
                "blocks": blocks,
            },
        }
        node = root
        parts = rel.split("/")
        for part in parts[:-1]:
            node = node["files"].setdefault(part, {"files": {}})
        node["files"][parts[-1]] = entry
        blobs.append(data)
        offset += len(data)

    header = json.dumps(root, separators=(",", ":")).encode("utf-8")
    body = struct.pack("<I", len(header)) + header
    body += b"\0" * ((4 - (len(body) % 4)) % 4)
    pickle = struct.pack("<I", len(body)) + body
    path.write_bytes(struct.pack("<I", 4) + struct.pack("<I", len(pickle)) + pickle + b"".join(blobs))


def add_tree(files: dict, folder: Path, prefix: str):
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.name != ".DS_Store":
            files[f"{prefix}/{path.relative_to(folder).as_posix()}"] = path.read_bytes()


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: patch-asar.py app.asar config-dir", file=sys.stderr)
        return 2
    asar = Path(sys.argv[1])
    config = Path(sys.argv[2])
    files = read_asar(asar)
    index = files["index.html"].decode("utf-8")
    if BRIDGE_TAG not in index:
        needle = '<script type=module src=app://./js/app.2e071f82.js></script>'
        if needle not in index:
            print("launcher index.html does not match the expected 0.1.0 build", file=sys.stderr)
            return 1
        index = index.replace(needle, needle + BRIDGE_TAG, 1)
        files["index.html"] = index.encode("utf-8")

    app_js = files["js/app.2e071f82.js"].decode("utf-8")
    for old, new in JS_REPLACEMENTS:
        if old in app_js:
            app_js = app_js.replace(old, new)
        elif new not in app_js:
            print("launcher app.js does not match the expected 0.1.0 build", file=sys.stderr)
            return 1
    files["js/app.2e071f82.js"] = app_js.encode("utf-8")

    for name in (
        "config-bridge.js",
        "soldat-config.html",
        "soldat-config-core.js",
        "soldat-gostek-preview.js",
        "soldat-menu-visuals.js",
        "soldat-local.html",
        "soldat-multi.html",
    ):
        files[name] = (config / name).read_bytes()
    for folder in ("gostek-gfx", "weapons-gfx", "guns-gfx"):
        add_tree(files, config / folder, folder)

    write_asar(asar, files)
    print("patched", asar)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
