#!/usr/bin/env python3
"""Compare two Sony WebKit source zips by zip entry checksum.

Sony publishes the PS4 WebKit source at
https://www.playstation.com/en-us/oss/ps4/webkit . The 14.05 files are
WebKit-601-1405.zip and WebKit-616-1405.zip; 13.00-14.04 share
WebKit-601-1300.zip and WebKit-616-1300.zip.

This tool never extracts the zips. It reads the central directory of each
file and compares name -> (CRC-32, size). A changed CRC means the source text
of that file changed between the two firmware builds.

Usage:
  python3 tools/wk_source_diff.py OLD.zip NEW.zip            # summary + list
  python3 tools/wk_source_diff.py OLD.zip NEW.zip --top 40   # cap the list
  python3 tools/wk_source_diff.py OLD.zip NEW.zip --grep JSC
  python3 tools/wk_source_diff.py OLD.zip NEW.zip --write-files CHANGED.txt
"""

import argparse
import os
import sys
import zipfile
from collections import Counter


def entry_map(path):
    """Return {name: (crc, size)} for every file in the zip.

    Sony names the top folder after the release (WebKit-601-1300,
    WebKit-601-1405). That prefix is removed so the two trees line up.
    """
    out = {}
    with zipfile.ZipFile(path) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        roots = {i.filename.split("/")[0] for i in infos if "/" in i.filename}
        root = roots.pop() + "/" if len(roots) == 1 else ""
        for info in infos:
            name = info.filename[len(root):] if root and info.filename.startswith(root) else info.filename
            out[name] = (info.CRC, info.file_size)
    return out


def strip_rootname(info):
    """Return one entry name with Sony's top folder removed."""
    name = info.filename
    parts = name.split("/")
    return "/".join(parts[1:]) if len(parts) > 1 else name


def top_dir(name, depth=2):
    parts = name.split("/")
    return "/".join(parts[:depth]) if len(parts) > depth else name


def compare(old, new):
    """Return (added, removed, changed) lists of names."""
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    changed = sorted(n for n in set(old) & set(new) if old[n] != new[n])
    return added, removed, changed


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("old", help="older WebKit source zip")
    ap.add_argument("new", help="newer WebKit source zip")
    ap.add_argument("--top", type=int, default=0, help="show at most N names")
    ap.add_argument("--grep", default="", help="only show names containing this text")
    ap.add_argument("--write-files", metavar="PATH", help="write changed names to a file")
    ap.add_argument("--extract", metavar="DIR", help="extract changed files to DIR/old and DIR/new")
    args = ap.parse_args(argv)

    old = entry_map(args.old)
    new = entry_map(args.new)
    added, removed, changed = compare(old, new)

    print("old: {} files  {}".format(len(old), args.old))
    print("new: {} files  {}".format(len(new), args.new))
    print("added {}, removed {}, changed {}".format(len(added), len(removed), len(changed)))

    if added or removed:
        print("\n== added (in new only)")
        for n in added[:50]:
            print("  + " + n)
        if len(added) > 50:
            print("  ... {} more".format(len(added) - 50))
        print("\n== removed (in old only)")
        for n in removed[:50]:
            print("  - " + n)
        if len(removed) > 50:
            print("  ... {} more".format(len(removed) - 50))

    groups = Counter(top_dir(n) for n in changed)
    print("\n== changed, by top folder")
    for d, c in groups.most_common(25):
        print("  {:5d}  {}".format(c, d))

    shown = [n for n in changed if args.grep.lower() in n.lower()]
    if args.grep:
        print("\n== changed names matching {!r}: {}".format(args.grep, len(shown)))
    else:
        print("\n== changed names")
    limit = args.top or len(shown)
    for n in shown[:limit]:
        print("  {}  ({} -> {} B)".format(n, old[n][1], new[n][1]))
    if len(shown) > limit:
        print("  ... {} more".format(len(shown) - limit))

    if args.write_files:
        with open(args.write_files, "w", encoding="utf-8") as f:
            f.write("\n".join(changed) + ("\n" if changed else ""))
        print("\nwrote {} names to {}".format(len(changed), args.write_files))

    if args.extract:
        want = [n for n in changed if not args.grep or args.grep.lower() in n.lower()]
        for side, path in (("old", args.old), ("new", args.new)):
            base = os.path.join(args.extract, side)
            with zipfile.ZipFile(path) as z:
                infos = [i for i in z.infolist() if not i.is_dir()]
                roots = {i.filename.split("/")[0] for i in infos if "/" in i.filename}
                by_name = {}
                for i in infos:
                    n = strip_rootname(i) if len(roots) == 1 else i.filename
                    by_name[n] = i
                for n in want:
                    info = by_name.get(n)
                    if info is None:
                        continue
                    dest = os.path.join(base, *n.split("/"))
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    with z.open(info) as src, open(dest, "wb") as out:
                        out.write(src.read())
        print("extracted {} changed files to {}".format(len(want), args.extract))

    return 0


if __name__ == "__main__":
    sys.exit(main())
