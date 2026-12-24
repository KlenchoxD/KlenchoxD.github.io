#!/usr/bin/env python3
"""Extract one segment from a decrypted PS4 PUP (PS4UPDATE*.PUP.dec).

Usage: python3 pup_extract.py <pup.dec> <segment-index> <out.bin>

Follows the layout used by idc/ps4-pup_unpack: 0x20-byte header, then
0x20-byte entries (flags, pad, offset, csize, usize). Blocked entries use a
table entry whose id equals the entry index.
"""
import struct
import sys
import zlib

from pupnames import label

BLOCK_HDR = 32  # bytes of per-block metadata before the 8-byte block infos


def read_entries(f):
    hdr = f.read(0x20)
    if len(hdr) < 0x20 or hdr[:4] != b"\x4f\x15\x3d\x1d":
        raise SystemExit("not a decrypted PS4 PUP")
    n = struct.unpack_from("<H", hdr, 0x18)[0]
    entries = []
    for _ in range(n):
        efl, _pad, off, csize, usize = struct.unpack("<IIQQQ", f.read(0x20))
        entries.append(dict(flags=efl, off=off, csize=csize, usize=usize))
    return entries


def raw(f, e):
    f.seek(e["off"])
    d = f.read(e["csize"])
    if e["flags"] & 8 and not e["flags"] & 0x800:
        return zlib.decompressobj().decompress(d)[: e["usize"]]
    return d


def blocked(f, e, table_entry):
    block_shift = ((e["flags"] & 0xF000) >> 12) + 12
    block_size = 1 << block_shift
    nblocks = (e["usize"] + block_size - 1) // block_size
    tail = e["usize"] % block_size or block_size

    tbl = raw(f, table_entry)
    infos = []
    for i in range(nblocks):
        off, size = struct.unpack_from("<II", tbl, BLOCK_HDR * nblocks + 8 * i)
        infos.append((off, size))

    out = bytearray(e["usize"])
    compressed = bool(e["flags"] & 8)
    for i, (boff, bsize) in enumerate(infos):
        unpadded = bsize & ~0xF
        read_size = block_size
        is_comp = False
        if compressed and unpadded != block_size:
            read_size = bsize
            if i != nblocks - 1 or tail != bsize:
                read_size &= ~0xF
                is_comp = True
        f.seek(e["off"] + boff)
        buf = f.read(read_size)
        if is_comp:
            buf = buf[: len(buf) - (bsize & 0xF)]
            data = zlib.decompress(buf)
        else:
            data = buf
        out[i * block_size : i * block_size + len(data)] = data
    return bytes(out)


def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    pup, idx, outpath = sys.argv[1], int(sys.argv[2], 0), sys.argv[3]
    with open(pup, "rb") as f:
        entries = read_entries(f)
        if not 0 <= idx < len(entries):
            raise SystemExit(f"index {idx} out of range (0..{len(entries) - 1})")
        e = entries[idx]
        print(f"entry {idx}: id={e['flags'] >> 20:#x} flags={e['flags']:#x} "
              f"csize={e['csize']} usize={e['usize']}"
              f"{label(e['flags'] >> 20, with_note=True)}")
        if e["flags"] & 0x800 and not e["flags"] & 8:
            f.seek(e["off"])
            data = f.read(e["usize"])
        elif e["flags"] & 0x800:
            t = next(j for j, x in enumerate(entries)
                     if (x["flags"] & 1) and (x["flags"] >> 20) == idx)
            data = blocked(f, e, entries[t])
        else:
            data = raw(f, e)
    with open(outpath, "wb") as o:
        o.write(data)
    print(f"wrote {outpath} ({len(data)} bytes) head={data[:16].hex()}")


if __name__ == "__main__":
    main()
