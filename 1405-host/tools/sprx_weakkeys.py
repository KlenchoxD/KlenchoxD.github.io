#!/usr/bin/env python3
"""Bounded brute force: low-entropy keys only.

This tries keys that a person could have picked, not the full AES space. Full
space is 2^128 for AES-128 and 2^256 for AES-256; no machine finishes that.

Keys tried:
  * one byte repeated (256)
  * two bytes repeated to 16 and 32 (65,536 x 2)
  * printable ASCII words of 8-16 chars from a small list
  * constants: all zero, all 0xff, 0..15, 0..31, counting 64-bit, PS4 ids

Stage 1 decrypts 512 bytes and keeps only candidates that already look unlike
random bytes. Stage 2 decrypts 4 KiB and scores it.

Usage: python3 sprx_weakkeys.py <module.sprx> [ciphertext-offset]
"""
import itertools
import os
import sys

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sprx_keyscan import ent, score  # noqa: E402

WORDS = [b"kernel", b"ps4", b"playstation", b"sony", b"sce", b"freebsd",
         b"orbis", b"self", b"sprx", b"debug", b"test", b"key", b"password",
         b"secret", b"0123456789abcdef", b"deadbeef", b"keyblock",
         b"aeskey", b"sonycomputerentertainment", b"scekernel"]


def key_list():
    for b in range(256):
        yield bytes([b]) * 16
        yield bytes([b]) * 32
    for a in range(256):
        for b in range(256):
            two = bytes([a, b])
            yield (two * 8)[:16]
            yield (two * 16)[:32]
    for w in WORDS:
        if 1 <= len(w) <= 16:
            yield (w * 16)[:16]
            yield (w * 16)[:32]
        if 1 <= len(w) <= 32:
            yield (w * 32)[:32]
    yield b"\x00" * 16
    yield b"\x00" * 32
    yield b"\xff" * 16
    yield b"\xff" * 32
    yield bytes(range(16))
    yield bytes(range(32))
    yield bytes(range(8)) * 2
    yield bytes(range(8)) * 4
    yield b"\x00" * 8 + b"\x00" * 8


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    path = sys.argv[1]
    off = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x400
    d = open(path, "rb").read()
    ct = d[off:off + 4096]
    if len(ct) < 4096:
        raise SystemExit("ciphertext offset past the end")

    hits = []
    n = 0
    keep = 0
    for key in key_list():
        if len(key) not in (16, 32):
            continue
        n += 1
        # stage 1, cheap: decrypt one block, reject high byte diversity
        try:
            dec = Cipher(algorithms.AES(key), modes.ECB()).decryptor()
            head = dec.update(ct[:64]) + dec.finalize()
        except ValueError:
            continue
        if len(set(head)) >= 40:
            continue
        keep += 1
        # stage 2, full: every mode, 4 KiB, real score
        for iv in (None, b"\x00" * 16, key[:16]):
            alg = modes.ECB() if iv is None else modes.CBC(iv)
            dec = Cipher(algorithms.AES(key), alg).decryptor()
            tail = dec.update(ct)
            s = score(tail, tail)
            if s >= 8:
                hits.append((round(s, 2), key.hex(),
                             "ecb" if iv is None else "cbc",
                             tail[:16].hex(), round(ent(tail), 3)))
    print(f"stage 1 survivors: {keep}")
    print(f"file={path} offset={hex(off)} keys tried={n} modes=ecb,cbc")
    print(f"hits: {len(hits)}")
    for h in sorted(hits, reverse=True)[:5]:
        print("  ", h)
    if not hits:
        print("  none of the low-entropy keys opens this body")


if __name__ == "__main__":
    main()
