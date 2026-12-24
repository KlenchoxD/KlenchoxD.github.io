#!/usr/bin/env python3
"""Compare the gadget values in offsets_1405_stub.js with webkit_gadgets_1405.js.

The stub is the table the ARW chain reads. The catalog is where those nine
values came from. If one changes, the other must change too. This check fails
when they differ, so the two copies cannot drift apart.

Undefined entries in the stub are skipped on purpose: those are the eleven
names that have no 14.05 value yet.

Usage: python3 tools/stub_vs_catalog.py [--stub PATH] [--catalog PATH]
Exit code 1 when a shared name has two different values.
"""
import re
import sys

PAIR = re.compile(r"\b(wk_[A-Za-z0-9_]+)\s*:\s*(0x[0-9A-Fa-f]+|undefined)")


def load(path):
    text = open(path, "r", encoding="utf-8").read()
    out = {}
    for name, value in PAIR.findall(text):
        if value == "undefined":
            out.setdefault(name, None)
        else:
            out.setdefault(name, int(value, 16))
    return {k: v for k, v in out.items() if v is not None}


def compare_webkit(stub, catalog):
    """The guard rule, shared with guards_1405.js.

    Both maps hold name -> int, with no undefined entries (load() drops them).
    Returns {name: "same" | "different"} for the names both maps share.
    tools/guard_parity_test.py checks this against the JavaScript.
    """
    out = {}
    for name in stub:
        if name not in catalog:
            continue
        out[name] = "same" if stub[name] == catalog[name] else "different"
    return out


def main():
    stub = "offsets_1405_stub.js"
    catalog = "webkit_gadgets_1405.js"
    if "--stub" in sys.argv:
        stub = sys.argv[sys.argv.index("--stub") + 1]
    if "--catalog" in sys.argv:
        catalog = sys.argv[sys.argv.index("--catalog") + 1]

    a = load(stub)
    b = load(catalog)
    print(f"stub:    {stub} ({len(a)} values with a number)")
    print(f"catalog: {catalog} ({len(b)} values with a number)")

    bad = 0
    verdicts = compare_webkit(a, b)
    for name in sorted(verdicts):
        same = verdicts[name] == "same"
        if not same:
            bad += 1
        print(f"  {name:<30} stub {a[name]:#010x} catalog {b[name]:#010x} "
              f"{'same' if same else 'DIFFERENT'}")

    only_stub = sorted(set(a) - set(b))
    if only_stub:
        print("  in the stub only (alias or typo):")
        for name in only_stub:
            alias = [n for n, v in b.items() if v == a[name]]
            print(f"    {name} {a[name]:#010x}"
                  + (f" = {alias[0]}" if alias else " — no catalog value matches"))

    missing = sorted(set(b) - set(a))
    if missing:
        print("  in the catalog but not in the stub: " + ", ".join(missing))

    print(f"  shared names: {len(set(a) & set(b))}, different: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
