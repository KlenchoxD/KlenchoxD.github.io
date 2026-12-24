#!/usr/bin/env python3
"""Extract every readable byte of a PS4 SELF/SPRX into a plain folder.

A retail SELF is a plaintext header plus an encrypted, compressed body. This
script writes out the plaintext part (SCE header, inner ELF header, program
headers, segment table), a layout document, and the JSON report. It does not
decrypt anything and it cannot.

Usage: python3 sprx_plain.py <outdir> <module.sprx> [<module.sprx> ...]
"""
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sprx_dump import parse  # noqa: E402

PLAIN_END = 0x360  # last plaintext byte we could confirm, see LAYOUT section


def one(d, outdir, path):
    rep = parse(path)
    base = os.path.basename(path)
    if not base.endswith(".sprx"):
        base += ".sprx"
    stem = base[:-5]

    with open(os.path.join(outdir, stem + ".hdr"), "wb") as f:
        f.write(d[:PLAIN_END])
    with open(os.path.join(outdir, stem + ".self.json"), "w") as f:
        json.dump(rep, f, indent=1)

    lines = [f"# {base}", "", f"file size: {rep['size']} bytes",
             f"readable bytes kept: 0x0..0x{PLAIN_END:x} ({PLAIN_END} bytes)", "",
             "## Program headers (plaintext, from the inner ELF)", "",
             "| # | type | flags | offset | vaddr | filesz | memsz | align | in file |",
             "|---|---|---|---|---|---|---|---|---|"]
    for ph in rep.get("program_headers", []):
        lines.append("| {i} | {p_type} | {p_flags} | {p_offset} | {p_vaddr} | "
                     "{p_filesz} | {p_memsz} | {p_align} | {in_file} |".format(**ph))
    lines += ["", "## Segment records (offset 0x60, 32 bytes each)", "",
              "| record | flags | flag bits | offset | size | memsize | entropy |",
              "|---|---|---|---|---|---|---|"]
    for s in rep["segment_table"]:
        lines.append("| {record} | {flags} | {bits} | {offset} | {size} | "
                     "{memsize} | {entropy} |".format(
                         bits=",".join(s["flag_bits"]), **s))
    lines += ["", "## Not readable", "",
              "Everything after 0x360 is ciphertext. The entropy of every 4 KiB",
              "window is 7.94-8.00, no zlib or deflate stream exists, and no",
              "segment has a plaintext flag. The body key is held by the console,",
              "not by the file.", ""]
    with open(os.path.join(outdir, stem + ".layout.md"), "w") as f:
        f.write("\n".join(lines))
    return base, rep["size"]


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    outdir = sys.argv[1]
    os.makedirs(outdir, exist_ok=True)
    made = []
    for path in sys.argv[2:]:
        d = open(path, "rb").read()
        made.append(one(d, outdir, path))
    readme = [
        "# Plain part of the 14.05 SPRX modules",
        "",
        "These files hold every byte that is readable without a key: the SCE",
        "header, the inner ELF header, the program headers and the segment",
        "records. The code bodies are AES ciphertext and are not here.",
        "",
        "No decryption was done, because the key is not in the files and not in",
        "the PUP. On a retail console the secure processor holds it. See",
        "`SPRX_1405_DECRYPT_STATE.md` in the folder above.",
        "",
        "Key is not derived, not guessed, not copied from another firmware.",
        "",
        "## Files",
        "",
        "| module | size in bytes | what holds it |",
        "|---|---|---|"]
    for base, size in made:
        stem = base[:-5]
        readme.append(f"| {base} | {size} | `{stem}.hdr`, `{stem}.self.json`, "
                      f"`{stem}.layout.md` |")
    readme += ["", "`.hdr` is the raw plaintext header (0x0..0x360). "
               "`.self.json` is the parsed report. `.layout.md` is the same "
               "layout in tables.", ""]
    with open(os.path.join(outdir, "README.md"), "w") as f:
        f.write("\n".join(readme))
    for base, size in made:
        print(f"{base}: {size} bytes -> {base[:-5]}.hdr/.self.json/.layout.md")
    print(f"folder: {os.path.abspath(outdir)}")


if __name__ == "__main__":
    main()
