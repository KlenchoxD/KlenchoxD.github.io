#!/usr/bin/env python3
"""Read the plaintext ELF header and program headers inside a PS4 SELF/SPRX.

The SELF body is encrypted, but the embedded ELF header and its program header
table sit in the clear after the SCE header. That is enough to see the segment
layout, the load sizes and the entry point.

Usage: python3 elf_probe.py <file.sprx>
"""
import struct
import sys

PT = {1: "LOAD", 2: "DYNAMIC", 3: "INTERP", 4: "NOTE", 6: "PHDR", 7: "TLS",
      0x61000000: "SCE_DYNLIBDATA", 0x61000001: "SCE_PROCPARAM",
      0x61000002: "SCE_MODULEINFO", 0x61000010: "SCE_COMMENT"}


def probe(path):
    d = open(path, "rb").read()
    at = d.find(b"\x7fELF")
    print(f"== {path} ({len(d)} B) ELF at {at:#x}" if at >= 0 else
          f"== {path}: no ELF header in the clear")
    if at < 0:
        return
    ident = d[at:at + 16]
    cls, data = ident[4], ident[5]
    print(f"  class={'ELF64' if cls == 2 else 'ELF32'} "
          f"endian={'LE' if data == 1 else 'BE'} type={struct.unpack_from('<H', d, at + 16)[0]:#x} "
          f"machine={struct.unpack_from('<H', d, at + 18)[0]:#x}")
    if cls != 2:
        return
    entry, phoff = struct.unpack_from("<QQ", d, at + 24)
    shoff, = struct.unpack_from("<Q", d, at + 0x28)
    flags, ehsize, phentsize, phnum = struct.unpack_from("<IHHH", d, at + 0x30)
    print(f"  entry={entry:#x} phoff={phoff:#x} phnum={phnum} phentsize={phentsize}")
    base = at + phoff
    total_filesz = total_memsz = 0
    for i in range(phnum):
        o = base + i * phentsize
        p_type, p_flags, p_off, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = \
            struct.unpack_from("<IIQQQQQQ", d, o)
        name = PT.get(p_type, hex(p_type))
        print(f"  [{i}] {name:<15} flags={p_flags:#x} off={p_off:#x} "
              f"vaddr={p_vaddr:#x} filesz={p_filesz:#x} memsz={p_memsz:#x}")
        if p_type == 1:
            total_filesz += p_filesz
            total_memsz += p_memsz
    print(f"  PT_LOAD filesz sum={total_filesz:#x} ({total_filesz}) "
          f"memsz sum={total_memsz:#x} ({total_memsz})")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for p in sys.argv[1:]:
        probe(p)
