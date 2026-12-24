#!/usr/bin/env python3
"""Extract chosen members from a Sony OSS WebKit zip, without unpacking it all.

Examples:
  wk_pick.py WebKit-616-1405.zip out/ --tree Source/WTF Source/bmalloc
  wk_pick.py WebKit-616-1405.zip out/ --name FetchBodyConsumer.cpp FormData
  wk_pick.py WebKit-616-1405.zip out/ --list

The zip is never fully extracted. Only the members you ask for are written.
"""
import argparse
import os
import sys
import zipfile


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("zip")
    ap.add_argument("out")
    ap.add_argument("--tree", nargs="*", default=[], help="extract every member under this folder")
    ap.add_argument("--name", nargs="*", default=[], help="extract members whose path holds this text")
    ap.add_argument("--list", action="store_true", help="only count and print matches")
    a = ap.parse_args()

    if not os.path.exists(a.zip):
        sys.exit("missing zip: " + a.zip)

    with zipfile.ZipFile(a.zip) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        picked = []
        for n in names:
            if any(t in n for t in a.tree):
                picked.append(n)
            elif any(s in n for s in a.name):
                picked.append(n)
        total = sum(z.getinfo(n).file_size for n in picked)
        print("members in zip: %d" % len(names))
        print("picked: %d, %d bytes" % (len(picked), total))

        if a.list:
            for n in picked:
                print("  " + n)
            return

        for n in picked:
            dest = os.path.join(a.out, n)
            os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
            with z.open(n) as src, open(dest, "wb") as dst:
                dst.write(src.read())
        print("wrote to " + os.path.abspath(a.out))


if __name__ == "__main__":
    main()
