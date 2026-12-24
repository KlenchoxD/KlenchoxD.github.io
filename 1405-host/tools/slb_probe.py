#!/usr/bin/env python3
"""Read a PS4 SLB2 container (coreos.slb) and check if the members are compressed.

SLB2 layout (little endian):
  0x00 magic "SLB2", 0x04 version, 0x08 flags, 0x0C entry count,
  0x10 size in sectors, then entry count entries of 0x30 bytes:
  start sector (u32), size (u32), pad[2], name[32].

Usage: python3 slb_probe.py <file.slb>
"""
import struct
import sys
import zlib

SECTOR = 512


def probe(path):
    d = open(path, "rb").read()
    if d[:4] != b"SLB2":
        print(f"{path}: no SLB2 magic (start {d[:8].hex()})")
        return
    version, flags, count, sectors = struct.unpack_from("<IIII", d, 4)
    print(f"{path}: {len(d)} B version={version} flags={flags:#x} "
          f"entries={count} sectors={sectors}")
    for i in range(count):
        o = 0x20 + i * 0x30
        start, size = struct.unpack_from("<II", d, o)
        name = d[o + 0x10:o + 0x30].split(b"\0")[0].decode("latin1", "replace")
        body = d[start * SECTOR:start * SECTOR + size]
        elf = body.find(b"\x7fELF", 0, 0x400)
        tag = f"ELF at {elf:#x}" if elf >= 0 else "-"
        if body[:2] in (b"\x78\x01", b"\x78\x9c", b"\x78\xda"):
            try:
                out = zlib.decompress(body)
                tag = f"zlib -> {len(out)} B"
            except zlib.error:
                tag = "zlib header but no decompress"
        elif body[:2] == b"\x1f\x8b":
            tag = "gzip"
        print(f"  [{i}] {name:<24} sector={start} size={size} "
              f"head={body[:8].hex()} {tag}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for p in sys.argv[1:]:
        probe(p)
