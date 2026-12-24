#!/usr/bin/env python3
"""Guard the 14.05 kernel table against copied 14.04 addresses.

The reference tables live in kernel_ref_1405.js, which tools/gen_kernel_ref.py
writes and the audit page loads through guards_1405.js. The rules below mirror
guards_1405.js. This tool:
  1. re-renders kernel_ref_1405.js from ps4-hen offsets/1405.c and 1404.c and
     fails if the generated file is stale,
  2. compares the kernel block of offsets_1405.js with those tables.

Verdicts per name:
  same      ps4-hen 14.05 has the same value (two tables agree, not a dump)
  moved     the value is not the 14.04 one
  conflict  ps4-hen 14.05 has a different value
  suspect   no 14.05 entry and the value equals 14.04 (possible copy)
  no-value  the table has no number for this name

Exit code 1 on a stale shared file, a conflict, a suspect or a missing value.

Usage: python3 tools/kernel_rva_guard.py [--table PATH] [--ref PATH]
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_kernel_ref as gen  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "..", "kernel_ref_1405.js")
PAIR = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(0x[0-9A-Fa-f]+)")


def ref_tables(path):
    text = open(path, "r", encoding="utf-8").read()
    out = {}
    for name in ("KERNEL_1405", "KERNEL_1404"):
        start = text.index("export const %s = {" % name)
        block = text[start:text.index("\n};", start)]
        out[name] = {n: int(v, 16) for n, v in PAIR.findall(block)}
    return out, text


def compare_kernel(kernel, theirs, the14):
    """The guard rule, shared with guards_1405.js.

    kernel maps name -> int, or name -> None when the table has no value.
    Returns {name: verdict} with verdict in same, moved, conflict, suspect,
    no-value. tools/guard_parity_test.py checks this against the JavaScript.
    """
    out = {}
    for name, value in kernel.items():
        if value is None:
            out[name] = "no-value"
        elif name in theirs:
            out[name] = "same" if theirs[name] == value else "conflict"
        elif name in the14 and the14[name] == value:
            out[name] = "suspect"
        else:
            out[name] = "moved"
    return out


def kernel_table(path):
    text = open(path, "r", encoding="utf-8").read()
    start = text.index("k: {")
    block = text[start:text.index("\n  },", start)]
    return {n: int(v, 16) for n, v in PAIR.findall(block)}


def main():
    table = "offsets_1405.js"
    ref = REF
    args = sys.argv[1:]
    if "--table" in args:
        table = args[args.index("--table") + 1]
    if "--ref" in args:
        ref = args[args.index("--ref") + 1]

    refs, text = ref_tables(ref)
    theirs, the14 = refs["KERNEL_1405"], refs["KERNEL_1404"]
    ours = kernel_table(table)

    print("reference: %s (%d + %d values)"
          % (os.path.normpath(ref), len(theirs), len(the14)))
    print("table:    %s (%d kernel RVAs)" % (table, len(ours)))

    bad = 0
    if text != gen.render():
        print("  STALE: kernel_ref_1405.js does not match ps4-hen 1405.c / 1404.c.")
        print("         Run: python3 tools/gen_kernel_ref.py --write")
        bad += 1

    verdicts = compare_kernel(ours, theirs, the14)
    for name in sorted(ours):
        value = ours[name]
        verdict = verdicts[name]
        if verdict in ("conflict", "suspect", "no-value"):
            bad += 1
        detail = ""
        if name in theirs:
            detail += " 14.05:%#x" % theirs[name]
        if name in the14:
            detail += " 14.04:%#x" % the14[name]
        print("  %-14s %#010x  %-8s%s" % (name, value, verdict, detail))

    only_ref = sorted(set(theirs) - set(ours))
    if only_ref:
        print("  in 1405.c but not in the table: "
              + ", ".join(only_ref[:8]) + (" ..." if len(only_ref) > 8 else ""))
    print("  checked %d, problems %d" % (len(ours), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
