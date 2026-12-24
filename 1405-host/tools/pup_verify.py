#!/usr/bin/env python3
"""Check extracted PUP segments against the SHA-256 digests in the metadata.

For each payload entry it extracts the segment, hashes the plaintext and looks
for that hash in the metadata area. It also compares row by row with the
metadata table as laid out at 0x20 + entries*0x20 (rows of 0x50 bytes:
key[16], iv[16], digest[32], digest_key[16]).

DIAGNOSTIC ONLY. This is not an integrity check. On both 14.05 PUP files the
result is 0 matches, and no extracted hash appears anywhere in the file: the
digests cover the retail payload before the console decrypts it, and the rows
are not entry-indexed. Use `pup_check.py` to verify an extraction.

The scan of the whole metadata area shows where the rows really sit, so an
offset error in the table start is visible.

Usage: python3 pup_verify.py <pup.dec>
"""
import hashlib
import struct
import sys

from pup_extract import blocked, raw, read_entries

ROW = 0x50


def segment_bytes(f, entries, idx):
    e = entries[idx]
    if e["flags"] & 1:  # info entry, holds digests, not a payload
        return None
    if not e["usize"]:
        return b""
    if e["flags"] & 0x800 and e["flags"] & 8:
        t = next(j for j, x in enumerate(entries)
                 if (x["flags"] & 1) and (x["flags"] >> 20) == idx)
        return blocked(f, e, entries[t])
    return raw(f, e)[: e["usize"]]


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    path = sys.argv[1]
    with open(path, "rb") as f:
        d = f.read()
        n_entries, n_hashes = struct.unpack_from("<HH", d, 0x18)
        table = 0x20 + n_entries * 0x20
        print(f"{path}: entries={n_entries} hashes={n_hashes} "
              f"table at {table:#x}")

        f.seek(0)
        entries = read_entries(f)
        rows = []
        for i in range(n_hashes):
            o = table + i * ROW
            rows.append(d[o + 0x20:o + 0x40])

        exact = 0
        payloads = 0
        for idx in range(n_entries):
            data = segment_bytes(f, entries, idx)
            if data is None:
                continue
            payloads += 1
            h = hashlib.sha256(data).digest()
            want = rows[idx] if idx < len(rows) else b""
            ok = h == want
            exact += ok
            at = d.find(h, table, table + n_hashes * ROW)
            where = "not in metadata area"
            if at >= 0:
                row, off = divmod(at - table, ROW)
                where = f"at row {row} + {off:#x}"
            mode = "zlib" if entries[idx]["flags"] & 8 else "stored"
            print(f"  entry {idx:2} id={entries[idx]['flags'] >> 20:#06x} "
                  f"{len(data):>9} B {mode:<6} sha256={h.hex()[:16]}.. "
                  f"{'MATCH' if ok else 'no'}  digest row {idx}: "
                  f"{want.hex()[:16]}..  hash {where}")
        print(f"  payloads={payloads} matches at row index={exact}")


if __name__ == "__main__":
    main()
