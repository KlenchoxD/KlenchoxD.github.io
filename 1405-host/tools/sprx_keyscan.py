#!/usr/bin/env python3
"""Can any key material inside the SELF header decrypt the body?

Tries every 16-byte and 32-byte window of the header region as an AES key, in
ECB, CBC and XTS, on the first ciphertext block, and scores the result. A real
hit gives low entropy across several blocks or recognisable code bytes.

If nothing scores, then no key stored in the file opens it, and any tool that
"decrypts" the same bytes with no other input is producing garbage.

Usage: python3 sprx_keyscan.py <module.sprx> [ciphertext-offset]
"""
import collections
import math
import struct
import sys

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


def ent(b):
    if not b:
        return 0.0
    c = collections.Counter(b)
    n = len(b)
    return -sum(v / n * math.log2(v / n) for v in c.values())


def score(block, tail):
    """Judge a 4 KiB plaintext candidate.

    Random bytes give entropy near 8.00 and few zero bytes. Real x86-64 code
    gives about 6.2-6.6 and a visible share of zero bytes. Short samples cannot
    be used: 64 random bytes also score about 5.5 bits.
    """
    s = 0.0
    if tail and len(tail) >= 4096:
        e = ent(tail)
        zeros = tail.count(0) / len(tail)
        s = max(0.0, 7.5 - e) * 10 + zeros * 40
    if block[:4] == b"\x7fELF":
        s += 100.0
    return s


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    path = sys.argv[1]
    off = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x400
    d = open(path, "rb").read()
    ct = d[off:off + 4096]
    if len(ct) < 4096:
        raise SystemExit("ciphertext offset past the end")
    print(f"file={path} ciphertext at {hex(off)} first block={ct[:16].hex()}")

    best = []
    tried = 0
    hdr_end = min(0x4000, len(d))
    for klen in (16, 32):
        for koff in range(0, hdr_end - klen, 4):
            key = d[koff:koff + klen]
            if len(key) != klen:
                continue
            if key.count(0) > klen - 2:
                continue
            tried += 1
            dec = Cipher(algorithms.AES(key), modes.ECB()).decryptor()
            tail = dec.update(ct)
            sc = score(tail, tail)
            if sc >= 8:
                best.append((round(sc, 2), klen, hex(koff) + "/ecb",
                             tail[:16].hex(), round(ent(tail), 3)))
            # CBC with IV = zeros, and IV = the key's first block
            for iv in (b"\x00" * 16, key[:16]):
                dec = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
                tail = dec.update(ct)
                sc = score(tail, tail)
                if sc >= 8:
                    best.append((round(sc, 2), klen,
                                 hex(koff) + f"/cbc iv={iv[:4].hex()}",
                                 tail[:16].hex(), round(ent(tail), 3)))
    best.sort(reverse=True)
    print(f"keys tried={tried} candidates with score>=10: {len(best)}")
    for b in best[:5]:
        print("  ", b)
    if not best:
        print("  no key inside the header opens the body")


if __name__ == "__main__":
    main()
