#!/usr/bin/env python3
"""Minimal exFAT reader for the PS4 system image inside the update.

  python3 exfat_ls.py <image> [--find NAME] [--extract PATH OUT]

Handles the subset exFAT uses for PS4 images: file entry 0x85, stream
extension 0xC0, file name 0xC1, directory chain via the FAT.
"""
import struct
import sys


class ExFat:
    def __init__(self, path):
        self.f = open(path, "rb")
        bs = self.f.read(512)
        if bs[3:11] != b"EXFAT   ":
            raise SystemExit(f"{path}: not an exFAT image")
        self.sector = 1 << bs[0x6C]
        self.cluster = self.sector << bs[0x6D]
        self.fat_off = struct.unpack_from("<I", bs, 0x50)[0] * self.sector
        self.heap_off = struct.unpack_from("<I", bs, 0x58)[0] * self.sector
        self.root = struct.unpack_from("<I", bs, 0x60)[0]

    def cluster_off(self, n):
        return self.heap_off + (n - 2) * self.cluster

    def read_cluster(self, n):
        self.f.seek(self.cluster_off(n))
        return self.f.read(self.cluster)

    def chain(self, n):
        while True:
            yield n
            self.f.seek(self.fat_off + 4 * n)
            nxt = struct.unpack("<I", self.f.read(4))[0]
            if nxt >= 0xFFFFFFF8 or nxt < 2:
                return

    def read_chain(self, n, length):
        out = bytearray()
        for c in self.chain(n):
            out += self.read_cluster(c)
            if len(out) >= length:
                break
        return bytes(out[:length])

    def entries(self, cluster):
        """Yield (name, is_dir, first_cluster, size) from a directory."""
        buf = b""
        for c in self.chain(cluster):
            buf += self.read_cluster(c)
        i = 0
        name = None
        while i + 32 <= len(buf):
            t = buf[i]
            if t == 0x00:
                break
            if t == 0x85:
                name = ""
                cluster_first = 0
                size = 0
                need = 0
                no_fat_chain = False
                is_dir = bool(buf[i + 4] & 0x10)
            elif t == 0xC0:
                nlen = buf[i + 3]
                stream_flags = buf[i + 1]
                no_fat_chain = bool(stream_flags & 0x02)
                cluster_first = struct.unpack_from("<I", buf, i + 0x14)[0]
                size = struct.unpack_from("<Q", buf, i + 0x18)[0]
                need = nlen
            elif t == 0xC1 and name is not None and need > 0:
                part = buf[i + 2 : i + 32].decode("utf-16-le", "replace")
                take = min(15, need)
                name += part[:take]
                need -= take
                if need == 0:
                    yield name, is_dir, cluster_first, size, no_fat_chain
                    name = None
            i += 32

    def walk(self, cluster=None, prefix=""):
        for name, is_dir, first, size, noc in self.entries(cluster or self.root):
            path = prefix + "/" + name
            yield path, is_dir, first, size, noc
            if is_dir and name not in (".", ".."):
                yield from self.walk(first, path)


def main():
    img = sys.argv[1]
    fs = ExFat(img)
    if "--find" in sys.argv:
        want = sys.argv[sys.argv.index("--find") + 1].lower()
        for path, is_dir, first, size, noc in fs.walk():
            if not is_dir and want in path.lower():
                print(path, size, first, "noc" if noc else "")
        return
    if "--extract" in sys.argv:
        src = sys.argv[sys.argv.index("--extract") + 1]
        out = sys.argv[sys.argv.index("--extract") + 2]
        for path, is_dir, first, size, noc in fs.walk():
            if path == src and not is_dir:
                if noc:
                    fs.f.seek(fs.cluster_off(first))
                    data = fs.f.read(size)
                else:
                    data = fs.read_chain(first, size)
                open(out, "wb").write(data)
                print("wrote", out, len(data))
                return
        raise SystemExit("not found: " + src)
    for path, is_dir, first, size, noc in fs.walk():
        print(("d " if is_dir else "f ") + path, "" if is_dir else size)


if __name__ == "__main__":
    main()
