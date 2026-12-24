#!/usr/bin/env python3
"""Dump the plaintext part of a PS4 SELF/SPRX container and measure the rest.

It never decrypts. It reads the SCE header region, the inner ELF header and the
program headers, then reports the entropy of every segment so the encrypted
parts are visible. Writes a JSON report next to the output path you give.

Usage: python3 sprx_dump.py <module.sprx> [<out.json>]
"""
import collections
import json
import math
import struct
import sys

SELF_MAGIC = b"\x4f\x15\x3d\x1d"

# SCE p_type values seen in PS4 SELF files.
PTYPE = {
    0x0004: "PT_LOAD",
    0x0006: "PT_SCE_RELA",
    0x0007: "PT_SCE_COMMENT",
    0x0008: "PT_SCE_VERSION",
    0x61000010: "PT_SCE_PPURELA",
}

# SCE segment flags, low nibble.
FLAG_BITS = {0x1: "has-table", 0x2: "encrypted", 0x4: "compressed-or-keyblock",
             0x8: "blocked"}


def entropy(b):
    if not b:
        return 0.0
    c = collections.Counter(b)
    n = len(b)
    return -sum(v / n * math.log2(v / n) for v in c.values())


def printable_runs(d, minlen=8, limit=40):
    out, run, start = [], bytearray(), 0
    for i, c in enumerate(d):
        if 32 <= c < 127:
            if not run:
                start = i
            run.append(c)
        else:
            if len(run) >= minlen:
                out.append((start, run.decode()))
                if len(out) >= limit:
                    return out
            run = bytearray()
    if len(run) >= minlen:
        out.append((start, run.decode()))
    return out


def parse(path):
    d = open(path, "rb").read()
    if d[:4] != SELF_MAGIC:
        raise SystemExit(f"{path}: not a SELF/SPRX container ({d[:4].hex()})")

    rep = {"path": path, "size": len(d)}
    # SCE header, 16-bit fields chosen to match the values that repeat in the
    # ptype table below.
    rep["sce"] = {
        "magic": d[:4].hex(),
        "version": struct.unpack_from("<I", d, 0x04)[0],
        "sdk_type": struct.unpack_from("<H", d, 0x08)[0],
        "header_type": struct.unpack_from("<H", d, 0x0A)[0],
        "f_0x0c": struct.unpack_from("<H", d, 0x0C)[0],
        "f_0x0e": struct.unpack_from("<H", d, 0x0E)[0],
        "f_0x10": struct.unpack_from("<I", d, 0x10)[0],
        "f_0x14": struct.unpack_from("<I", d, 0x14)[0],
        "f_0x18": struct.unpack_from("<Q", d, 0x18)[0],
        "f_0x20": struct.unpack_from("<Q", d, 0x20)[0],
    }

    # ptype / segment table: 32-byte records from 0x60 (flags, off, size, mem).
    segs = []
    for off in range(0x60, 0x120, 0x20):
        flags, boff, size, mem = struct.unpack_from("<QQQQ", d, off)
        body = d[boff:boff + min(size, 1 << 20)] if boff + size <= len(d) else b""
        segs.append({
            "record": hex(off), "flags": hex(flags),
            "flag_bits": [n for b, n in FLAG_BITS.items() if flags & b],
            "type": PTYPE.get(flags & ~0xFFF, hex(flags & ~0xFFF)),
            "offset": hex(boff), "size": size, "memsize": mem,
            "in_file": boff + size <= len(d),
            "entropy": round(entropy(body), 3) if body else None,
        })
    rep["segment_table"] = segs

    # Inner ELF header.
    elf = d.find(b"\x7fELF", 0, 0x400)
    rep["elf_offset"] = hex(elf)
    if elf >= 0:
        e = d[elf:elf + 64]
        rep["elf"] = {
            "class": e[4], "data": e[5], "osabi": e[7],
            "e_type": hex(struct.unpack_from("<H", e, 0x10)[0]),
            "e_machine": hex(struct.unpack_from("<H", e, 0x12)[0]),
            "e_entry": hex(struct.unpack_from("<Q", e, 0x18)[0]),
            "e_phoff": hex(struct.unpack_from("<Q", e, 0x20)[0]),
            "e_phentsize": struct.unpack_from("<H", e, 0x36)[0],
            "e_phnum": struct.unpack_from("<H", e, 0x38)[0],
        }
        phoff = elf + struct.unpack_from("<Q", e, 0x20)[0]
        phnum = struct.unpack_from("<H", e, 0x38)[0]
        phentsize = struct.unpack_from("<H", e, 0x36)[0]
        phs = []
        for i in range(phnum):
            o = phoff + i * phentsize
            if o + 56 > len(d):
                break
            (ptype, pflags, poff, pvaddr, ppaddr, pfilesz, pmemsz,
             palign) = struct.unpack_from("<IIQQQQQQ", d, o)
            body = d[poff:poff + pfilesz] if poff + pfilesz <= len(d) else b""
            phs.append({
                "i": i, "p_type": hex(ptype),
                "name": PTYPE.get(ptype, "SCE/other"),
                "p_flags": hex(pflags), "p_offset": hex(poff),
                "p_vaddr": hex(pvaddr), "p_filesz": pfilesz,
                "p_memsz": pmemsz, "p_align": hex(palign),
                "in_file": poff + pfilesz <= len(d),
                "entropy": round(entropy(body[:1 << 20]), 3) if body else None,
            })
        rep["program_headers"] = phs

    # Where the plaintext stops: entropy in 4 KiB windows over the header area.
    wins = []
    for off in range(0, min(len(d), 0x8000), 0x1000):
        wins.append({"off": hex(off),
                     "entropy": round(entropy(d[off:off + 0x1000]), 3)})
    rep["header_entropy"] = wins

    runs = printable_runs(d)
    rep["printable_runs"] = [{"off": hex(o), "text": t} for o, t in runs]
    return rep


def main():
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    for i, p in enumerate(sys.argv[1:2]):
        rep = parse(p)
        print(f"== {p} ({rep['size']} B)")
        print(f"  sce={rep['sce']}")
        for s in rep["segment_table"]:
            print(f"  seg {s['record']} flags={s['flags']} {s['flag_bits']} "
                  f"off={s['offset']} size={s['size']} mem={s['memsize']} "
                  f"in_file={s['in_file']} entropy={s['entropy']}")
        if "elf" in rep:
            print(f"  elf at {rep['elf_offset']}: {rep['elf']}")
            for ph in rep["program_headers"]:
                print(f"    ph{ph['i']} type={ph['p_type']} flags={ph['p_flags']} "
                      f"off={ph['p_offset']} vaddr={ph['p_vaddr']} "
                      f"filesz={ph['p_filesz']} memsz={ph['p_memsz']} "
                      f"align={ph['p_align']} in_file={ph['in_file']} "
                      f"entropy={ph['entropy']}")
        print(f"  header windows: {rep['header_entropy']}")
        print(f"  printable runs >= 8: {len(rep['printable_runs'])}")
        for r in rep["printable_runs"][:10]:
            print(f"    {r['off']}: {r['text']!r}")
        import os
        if len(sys.argv) == 3:
            out = sys.argv[2]
            if os.path.abspath(out) == os.path.abspath(p):
                raise SystemExit("refusing to write the report over the module")
        else:
            out = p + ".self.json"
        with open(out, "w") as f:
            json.dump(rep, f, indent=1)
        print(f"  wrote {out}")


if __name__ == "__main__":
    main()
