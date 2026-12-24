#!/usr/bin/env python3
"""Integrity check of extracted PUP segments without the metadata digests.

Two checks are used, both independent of Sony's digest table:

1. zlib: a compressed segment is decompressed with `zlib.decompress`, which
   fails on bad data and verifies the Adler-32 that each deflate stream
   carries. A wrong offset or a corrupt byte almost always fails here.
2. Structure: exFAT boot sector for the image segments, SLB2 header and member
   bounds for `coreos.slb`, and XML for `eula.xml`.

Segments with neither a deflate stream nor a known structure are reported as
having no checksum. That is the state of segment 0x07.

Usage: python3 pup_check.py <pup.dec> [...]
"""
import struct
import sys
import zlib

from pup_extract import blocked, read_entries

# Segment id -> structural checker name.
STRUCTURE = {
    0x005: "SLB2",
    0x006: "exFAT",
    0x00C: "exFAT",
    0x101: "XML",
}


def check_exfat(d):
    if len(d) < 0x200:
        return False, "too short"
    if d[3:11] != b"EXFAT   ":
        return False, f"magic {d[3:11]!r}"
    sec_shift, clu_shift = d[0x6C], d[0x6D]
    if not (9 <= sec_shift <= 12) or not (0 <= clu_shift <= 25 - sec_shift):
        return False, f"sector shift {sec_shift} cluster shift {clu_shift}"
    if d[0x1FE:0x200] != b"\x55\xaa":
        return False, "no 0xAA55 boot signature"
    return True, f"sector {1 << sec_shift} cluster {1 << (sec_shift + clu_shift)}"


def check_slb(d):
    if d[:4] != b"SLB2":
        return False, f"magic {d[:4]!r}"
    count = struct.unpack_from("<I", d, 0x0C)[0]
    if not 1 <= count <= 64:
        return False, f"entry count {count}"
    for i in range(count):
        o = 0x20 + i * 0x30
        start, size = struct.unpack_from("<II", d, o)
        if start * 512 + size > len(d):
            return False, f"member {i} runs past the end"
        if d[start * 512:start * 512 + 4] != b"O\x15=\x1d":
            return False, f"member {i} has no SELF magic"
    return True, f"{count} members inside the file"


def check_xml(d):
    head = d[:64].lstrip(b"\xef\xbb\xbf \r\n\t")
    if head.startswith(b"<?xml") or head.startswith(b"<EULA") or head.startswith(b"<"):
        return True, "starts with markup"
    return False, f"head {d[:8]!r}"


CHECKERS = {"exFAT": check_exfat, "SLB2": check_slb, "XML": check_xml}


def segment_bytes(f, entries, idx):
    """Return (plaintext, zlib_note). zlib_note is None when there is no stream."""
    e = entries[idx]
    if e["flags"] & 0x800 and e["flags"] & 8:
        # blocked() decompresses every compressed block with zlib, which checks
        # each block's Adler-32 and raises on bad data.
        t = next(j for j, x in enumerate(entries)
                 if (x["flags"] & 1) and (x["flags"] >> 20) == idx)
        return blocked(f, e, entries[t]), "block zlib ok"
    f.seek(e["off"])
    rawb = f.read(e["csize"])
    if e["flags"] & 8:
        z = zlib.decompressobj()
        data = z.decompress(rawb)
        if not z.eof or z.unconsumed_tail:
            return data, "deflate stream incomplete"
        pad = len(z.unused_data)
        return data, (f"zlib Adler-32 ok (+{pad} pad B)" if pad else
                      "zlib Adler-32 ok")
    return rawb[: e["usize"]], None


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for path in sys.argv[1:]:
        print(f"== {path}")
        with open(path, "rb") as f:
            entries = read_entries(f)
            z_ok = z_bad = stored = 0
            unchecked = []
            for idx, e in enumerate(entries):
                if e["flags"] & 1:
                    continue
                seg_id = e["flags"] >> 20
                notes = []
                try:
                    data, znote = segment_bytes(f, entries, idx)
                except zlib.error as exc:
                    print(f"  [{idx:2}] id={seg_id:#06x} ZLIB ERROR: {exc}")
                    z_bad += 1
                    continue
                short = len(data) != e["usize"]
                if znote:
                    notes.append(znote)
                    z_ok += 1
                else:
                    stored += 1
                kind = STRUCTURE.get(seg_id)
                if kind:
                    ok, why = CHECKERS[kind](data)
                    notes.append(f"{kind}: {'ok' if ok else 'FAIL'} ({why})")
                elif not znote:
                    notes.append("no checksum")
                    unchecked.append((idx, seg_id))
                if short:
                    notes.append(f"SIZE MISMATCH {len(data)} != {e['usize']}")
                print(f"  [{idx:2}] id={seg_id:#06x} {len(data):>10} B  "
                      f"{'; '.join(notes)}")
            print(f"  zlib checks ok={z_ok} failed={z_bad}, stored={stored}")
            if unchecked:
                ids = " ".join(f"{i}(id {s:#x})" for i, s in unchecked)
                print(f"  no checksum at all: {ids}")


if __name__ == "__main__":
    main()
