#!/usr/bin/env python3
"""List the segments of a decrypted PS4 PUP (PS4UPDATE*.PUP.dec).

Usage: python3 pup_list.py <pup.dec> [<pup.dec> ...]

Header: 0x20 bytes, magic 0x1D3D154F at 0, flags at 0x0A, header size at
0x0C, metadata size at 0x0E, file size at 0x10, entry and hash counts at 0x18.
Then one 0x20-byte entry per segment: flags, pad, offset, csize, usize.
The segment id is flags >> 20.
"""
import struct
import sys

from pupnames import label, NOTE


def parse(fn):
    with open(fn, "rb") as f:
        hdr = f.read(0x20)
        if len(hdr) < 0x20 or hdr[:4] != b"\x4f\x15\x3d\x1d":
            print(fn, "not a PS4 PUP")
            return
        flags = hdr[0x0A]
        hsize, msize = struct.unpack_from("<HH", hdr, 0x0C)
        file_size, = struct.unpack_from("<q", hdr, 0x10)
        n_entries, n_hashes = struct.unpack_from("<HH", hdr, 0x18)
        print(f"{fn}: size={file_size} entries={n_entries} hashes={n_hashes} "
              f"hdr={hsize + msize:#x} flags={flags:#x}")

        entries = []
        for _ in range(n_entries):
            eflags, _pad, off, csize, usize = struct.unpack("<IIQQQ", f.read(0x20))
            entries.append((eflags, off, csize, usize))

        print(f"  names below marked '*' are from the {NOTE}")
        for i, (efl, off, csize, usize) in enumerate(entries):
            bits = []
            if efl & 0x001:
                bits.append("info")
            if efl & 0x002:
                bits.append("enc")
            if efl & 0x004:
                bits.append("signed")
            if efl & 0x008:
                bits.append("z")
            if efl & 0x800:
                bits.append("blocks")
            if efl & 0x10000:
                bits.append("digests")
            print(f"  [{i:2}] id={efl >> 20:#06x} off={off:#010x} "
                  f"csize={csize:#010x} usize={usize:#010x} "
                  f"{' '.join(bits) or '-'}{label(efl >> 20)}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for path in sys.argv[1:]:
        parse(path)
