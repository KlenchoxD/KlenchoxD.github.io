#!/usr/bin/env python3
"""Read the PUP metadata key table (per-segment key, IV, digest, digest key).

Layout used by tools/ps4pup: after the 0x20 header and entry_count 0x20-byte
entries there are hash_count entries of 0x50 bytes:
  key[16], iv[16], digest[32], digest_key[16]

It only reports what is there. It does not use the keys.

Usage: python3 pup_keys.py <pup.dec>
"""
import struct
import sys


def probe(path):
    with open(path, "rb") as f:
        d = f.read()
    n_entries, n_hashes = struct.unpack_from("<HH", d, 0x18)
    at = 0x20 + n_entries * 0x20
    print(f"{path}: entries={n_entries} hashes={n_hashes} table at {at:#x}")
    size = len(d)
    if at + n_hashes * 0x50 > size:
        print("  table runs past end of file")
        return
    nonzero = 0
    for i in range(n_hashes):
        o = at + i * 0x50
        key = d[o:o + 16]
        iv = d[o + 16:o + 32]
        dig = d[o + 32:o + 64]
        dkey = d[o + 64:o + 80]
        if any(key) or any(iv):
            nonzero += 1
        print(f"  [{i:2}] key={key.hex()} iv={iv.hex()} "
              f"digest={dig[:8].hex()}.. digest_key={dkey.hex()}")
    print(f"  entries with a non-zero key or IV: {nonzero}/{n_hashes}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    probe(sys.argv[1])
