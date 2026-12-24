#!/usr/bin/env python3
"""Try the PUP metadata keys/IVs on the payload blocks of a decrypted PUP.

Some `.dec` files keep encrypted payloads with zeroed metadata. This checks
whether any key/IV from the metadata table turns a blocked payload into
recognisable data. A hit prints; everything else means the payloads are plain.

Usage: python3 key_try.py <pup.dec> <segment-index> [<segment-index> ...]
"""
import struct
import sys

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

MAGICS = (b"SLB2", b"\x7fELF", b"FEXFAT", b"EXFAT", b"SCE\x00", b"\x1f\x8b")


def load(path):
    with open(path, "rb") as f:
        d = f.read()
    n_entries, n_hashes = struct.unpack_from("<HH", d, 0x18)
    entries = []
    for i in range(n_entries):
        efl, _p, off, csize, usize = struct.unpack_from("<IIQQQ", d, 0x20 + i * 0x20)
        entries.append(dict(flags=efl, off=off, csize=csize, usize=usize))
    table = []
    at = 0x20 + n_entries * 0x20
    for i in range(n_hashes):
        o = at + i * 0x50
        table.append((d[o:o + 16], d[o + 16:o + 32]))
    return d, entries, table


def dec(key, iv, block):
    c = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    return c.update(block) + c.finalize()


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    d, entries, table = load(sys.argv[1])
    for arg in sys.argv[2:]:
        idx = int(arg, 0)
        e = entries[idx]
        head = d[e["off"]:e["off"] + 0x200]
        print(f"segment {idx} id={e['flags'] >> 20:#x} off={e['off']:#x} "
              f"head={head[:8].hex()}")
        hits = 0
        for i, (key, iv) in enumerate(table):
            if not any(key) or not any(iv):
                continue
            out = dec(key, iv, head[:0x200])
            if any(m in out[:64] for m in MAGICS) or out[:4] == b"\x7fELF":
                print(f"  key[{i}] -> {out[:16].hex()} {out[:32]!r}")
                hits += 1
        print(f"  keys tried={sum(1 for k, v in table if any(k) and any(v))} hits={hits}")


if __name__ == "__main__":
    main()
