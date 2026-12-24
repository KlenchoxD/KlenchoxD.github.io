#!/usr/bin/env python3
"""Structural check of the SELF/SPRX and SLB containers taken from a decrypted PUP.

It does not decrypt anything. It reports the header fields, where the data
sections are, and whether those sections look like plaintext (low entropy) or
ciphertext (high entropy). Use it to see what is missing for a real decryption.

Usage: python3 self_probe.py <file> [...]
"""
import collections
import math
import struct
import sys

SELF_MAGIC = 0x4F153D1D  # same value as the PUP magic, byte-swapped


def entropy(b):
    if not b:
        return 0.0
    c = collections.Counter(b)
    n = len(b)
    return -sum(v / n * math.log2(v / n) for v in c.values())


def probe(path):
    d = open(path, "rb").read()
    print(f"== {path} ({len(d)} B)")
    if len(d) < 0x20:
        print("  too small")
        return
    magic, version, mode, endian = struct.unpack_from("<IIHH", d, 0)
    attr, key_type = struct.unpack_from("<II", d, 0x0C)
    hsize, msize = struct.unpack_from("<HH", d, 0x14)
    fsize, = struct.unpack_from("<Q", d, 0x18)
    n_entries, flags = struct.unpack_from("<HH", d, 0x20)
    print(f"  magic={magic:#010x} ({'SELF' if magic == SELF_MAGIC else 'unknown'}) "
          f"version={version:#x} mode={mode:#x} endian={endian:#x}")
    print(f"  attr={attr:#x} key_type={key_type:#x} hsize={hsize:#x} "
          f"msize={msize:#x} fsize={fsize} entries={n_entries} flags={flags:#x}")

    elf = d.find(b"\x7fELF")
    print(f"  ELF magic at {elf:#x}" if elf >= 0 else "  no ELF magic anywhere")

    for name, off, size in (("head", 0, min(0x100, len(d))),
                            ("quarter", len(d) // 4, 1 << 20),
                            ("middle", len(d) // 2, 1 << 20),
                            ("end", max(0, len(d) - (1 << 20)), 1 << 20)):
        chunk = d[off:off + size]
        print(f"  entropy[{name}] off={off:#x} bytes={len(chunk)} "
              f"={entropy(chunk):.3f}")

    # Look for a plaintext ELF32/ELF64 header, then for printable runs.
    strings = set()
    run = b""
    for i in range(0, min(len(d), 0x20000)):
        c = d[i]
        if 32 <= c < 127:
            run += bytes([c])
        else:
            if len(run) >= 6:
                strings.add(run.decode())
            run = b""
    hits = sorted(s for s in strings if s in ("FreeBSD", "ORBIS", "SCE", "Neko",
                                              "GNU", "libkernel", "WebKit"))
    print(f"  markers near start: {hits or 'none'}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for p in sys.argv[1:]:
        probe(p)
