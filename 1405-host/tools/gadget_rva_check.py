#!/usr/bin/env python3
"""Check that every `wk_` gadget RVA in a WebKit catalog is inside one segment.

The catalog lists virtual RVAs relative to module base inside PT_LOAD[0]
(vaddr 0, filesz 0x03AD0460, file offset 0x4000 for 14.05). A gadget outside
that range cannot be reached by a jump into the executable segment, so this
catches a typo or a stale 14.04 offset before it reaches the console.

Usage: python3 gadget_rva_check.py <catalog.js> [--size 0x3AD0460] [--base 0]
"""
import re
import sys

GADGET = re.compile(r"\b(wk_[A-Za-z0-9_]+)\s*:\s*(0x[0-9A-Fa-f]+|null)")
META = {
    "pt_load_rx_file_offset": 0x4000,
    "pt_load_rx_filesz": 0x03AD0460,
}


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    path = sys.argv[1]
    base = 0
    size = 0x03AD0460
    if "--size" in sys.argv:
        size = int(sys.argv[sys.argv.index("--size") + 1], 0)
    if "--base" in sys.argv:
        base = int(sys.argv[sys.argv.index("--base") + 1], 0)

    text = open(path, "r", encoding="utf-8", errors="replace").read()
    print(f"{path}: segment base={base:#x} end={base + size:#x} "
          f"size={size:#x} ({size} B)")

    for key, want in META.items():
        m = re.search(key + r"\s*:\s*(0x[0-9A-Fa-f]+)", text)
        got = int(m.group(1), 16) if m else None
        print(f"  metadata {key}: file says {got if got is None else hex(got)}, "
              f"measured {want:#x} -> {'same' if got == want else 'DIFFERENT'}")

    bad = null = ok = 0
    for key, lit in GADGET.findall(text):
        if lit == "null":
            null += 1
            print(f"  {key:<30} null (no gadget)")
            continue
        rva = int(lit, 16)
        inside = base <= rva < base + size
        ok += inside
        if not inside:
            bad += 1
        print(f"  {key:<30} {rva:#010x} {'inside' if inside else 'OUTSIDE'}")
    print(f"  gadgets: {ok + bad} checked, {ok} inside, {bad} outside, "
          f"{null} null")


if __name__ == "__main__":
    main()
