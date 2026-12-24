#!/usr/bin/env python3
"""Check that the two copies of each guard rule agree.

Both rules exist twice: in guards_1405.js for the page, and in a Python tool
for the build.

  kernel  guards_1405.js compareKernel      == tools/kernel_rva_guard.py
  WebKit  guards_1405.js compareWebkit      == tools/stub_vs_catalog.py

This test feeds the same fake tables to both copies and compares the verdicts
with each other and with the expected verdicts.

The JavaScript side runs in Node. The two JS files are copied to a temp folder
as .mjs so Node loads them as modules, and the import line is rewritten. The
project files are not changed.

Usage: python3 tools/guard_parity_test.py [--guards DIR]
Exit 1 when any verdict differs, an expected verdict is missed, or Node is
missing.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kernel_rva_guard as kernel_guard  # noqa: E402
import stub_vs_catalog as webkit_guard  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DIR = os.path.join(HERE, "..")

# (name, value, expected verdict, use_fake_refs). One entry per branch.
# None means "the table has no value for this name".
# The real 14.04 and 14.05 tables list the same 49 names, so no real row can
# reach "suspect". That branch is tested with a small fake pair of tables.
CASES = [
    ("PRISON0", 0x0111FA18, "same", False),       # 14.05 and 14.04 list it
    ("memcpy", 0x002BE2B0, "same", False),        # 14.05 value, moved
    ("PRISON0", 0x0111FA20, "conflict", False),   # 14.05 says 0x0111FA18
    ("M_TEMP", 0x01520D00, "same", False),        # same in both firmwares
    ("NOT_IN_1405", 0x01520D00, "moved", False),  # name in neither source
    ("NOT_ANYWHERE", 0x00001234, "moved", False),  # in neither source
    ("EMPTY", None, "no-value", False),           # table has no number
    ("B", 0x20, "suspect", True),                 # 14.04 has B, 14.05 has not
    ("A", 0x11, "conflict", True),                # fake 14.05 says 0x10
]

FAKE_1405 = {"A": 0x10}
FAKE_1404 = {"A": 0x10, "B": 0x20}

# Fake WebKit pair. The stub has one undefined entry; both rules skip it.
# wk_UNDEF is undefined in the stub, wk_CATONLY is not in the stub.
WK_STUB = {"wk_SAME": 0x10, "wk_DIFF": 0x20, "wk_STUBONLY": 0x40}
WK_CATALOG = {"wk_SAME": 0x10, "wk_DIFF": 0x21, "wk_UNDEF": 0x30,
              "wk_CATONLY": 0x50}
WK_UNDEFINED = "wk_UNDEF"
WK_EXPECTED = {"wk_SAME": "same", "wk_DIFF": "different"}


def js_literal(value):
    return "undefined" if value is None else "0x%X" % value


NODE_SCRIPT = """import { compareKernel, compareWebkit } from "./guards_1405.mjs";

const CASES = [%s];
const FAKE_1405 = { A: 0x10 };
const FAKE_1404 = { A: 0x10, B: 0x20 };
const kernel = [];
for (const [name, value, fake] of CASES) {
  const table = {};
  table[name] = value;
  const r = fake ? compareKernel(table, FAKE_1405, FAKE_1404)
                 : compareKernel(table);
  kernel.push(r.verdicts[name]);
}

const WK_STUB = { wk_SAME: 0x10, wk_DIFF: 0x20, wk_STUBONLY: 0x40,
                  wk_UNDEF: undefined };
const WK_CATALOG = { wk_SAME: 0x10, wk_DIFF: 0x21, wk_UNDEF: 0x30,
                     wk_CATONLY: 0x50 };
const webkit = compareWebkit(WK_STUB, WK_CATALOG).verdicts;

console.log(JSON.stringify({ kernel: kernel, webkit: webkit }));
"""


def js_verdicts(guards_dir):
    tmp = tempfile.mkdtemp(prefix="guard_parity_")
    try:
        for name in ("guards_1405.js", "kernel_ref_1405.js"):
            src = os.path.join(guards_dir, name)
            dst = os.path.join(tmp, name.replace(".js", ".mjs"))
            text = open(src, "r", encoding="utf-8").read()
            text = text.replace('"./kernel_ref_1405.js"',
                                '"./kernel_ref_1405.mjs"')
            open(dst, "w", encoding="utf-8", newline="\n").write(text)

        cases = ",\n  ".join(
            '["%s", %s, %s]' % (name, js_literal(value),
                                "true" if fake else "false")
            for name, value, _, fake in CASES
        )
        script = os.path.join(tmp, "parity.mjs")
        open(script, "w", encoding="utf-8", newline="\n").write(
            NODE_SCRIPT % cases
        )
        proc = subprocess.run(
            ["node", script], capture_output=True, text=True, cwd=tmp
        )
        if proc.returncode != 0:
            print("node failed:\n" + (proc.stderr or proc.stdout))
            return None
        return json.loads(proc.stdout.strip().splitlines()[-1])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    guards_dir = DEFAULT_DIR
    if "--guards" in sys.argv:
        guards_dir = sys.argv[sys.argv.index("--guards") + 1]
    guards_dir = os.path.normpath(guards_dir)

    if shutil.which("node") is None:
        print("node not found: cannot run the JavaScript side")
        return 1

    refs, _ = kernel_guard.ref_tables(
        os.path.join(guards_dir, "kernel_ref_1405.js")
    )
    theirs, the14 = refs["KERNEL_1405"], refs["KERNEL_1404"]

    js = js_verdicts(guards_dir)
    if js is None:
        return 1

    bad = 0
    print("guards: %s" % guards_dir)
    print(" kernel")
    for (name, value, want, fake), got_js in zip(CASES, js["kernel"]):
        ref5, ref4 = (FAKE_1405, FAKE_1404) if fake else (theirs, the14)
        got_py = kernel_guard.compare_kernel({name: value}, ref5, ref4)[name]
        notes = []
        if got_py != got_js:
            notes.append("DIFFER")
            bad += 1
        if got_py != want:
            notes.append("python %s, expected %s" % (got_py, want))
            bad += 1
        if got_js != want:
            notes.append("js %s, expected %s" % (got_js, want))
            bad += 1
        print("  %-13s %-10s python %-8s js %-8s %s"
              % (name, js_literal(value), got_py, got_js,
                 "; ".join(notes) if notes else "ok"))

    print(" webkit")
    py_wk = webkit_guard.compare_webkit(WK_STUB, WK_CATALOG)
    js_wk = js["webkit"]
    for name in sorted(set(py_wk) | set(js_wk) | set(WK_EXPECTED)):
        got_py = py_wk.get(name, "skipped")
        got_js = js_wk.get(name, "skipped")
        want = WK_EXPECTED.get(name, "skipped")
        notes = []
        if got_py != got_js:
            notes.append("DIFFER")
            bad += 1
        if got_py != want:
            notes.append("python %s, expected %s" % (got_py, want))
            bad += 1
        if got_js != want:
            notes.append("js %s, expected %s" % (got_js, want))
            bad += 1
        print("  %-13s python %-10s js %-10s %s"
              % (name, got_py, got_js, "; ".join(notes) if notes else "ok"))

    total = len(CASES) + len(set(py_wk) | set(js_wk) | set(WK_EXPECTED))
    print("  cases %d, problems %d" % (total, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
