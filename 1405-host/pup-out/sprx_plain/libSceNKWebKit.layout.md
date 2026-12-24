# libSceNKWebKit.sprx

file size: 31537116 bytes
readable bytes kept: 0x0..0x360 (864 bytes)

## Program headers (plaintext, from the inner ELF)

| # | type | flags | offset | vaddr | filesz | memsz | align | in file |
|---|---|---|---|---|---|---|---|---|
| 0 | 0x1 | 0x5 | 0x4000 | 0x0 | 61670496 | 61670496 | 0x4000 | False |
| 1 | 0x61000010 | 0x4 | 0x3ad8000 | 0x3ad4000 | 2241456 | 2241456 | 0x4000 | False |
| 2 | 0x1 | 0x6 | 0x3cfc000 | 0x3cf8000 | 79512 | 264840 | 0x4000 | False |
| 3 | 0x61000002 | 0x4 | 0x3cfc000 | 0x3cf8000 | 32 | 32 | 0x8 | False |
| 4 | 0x2 | 0x6 | 0x433c040 | 0x0 | 1392 | 1392 | 0x8 | False |
| 5 | 0x7 | 0x4 | 0x0 | 0x0 | 0 | 0 | 0x1 | True |
| 6 | 0x6474e550 | 0x4 | 0x383bb94 | 0x3837b94 | 2721996 | 2721996 | 0x4 | False |
| 7 | 0x61000000 | 0x4 | 0x3d10000 | 0x0 | 6473136 | 0 | 0x10 | False |
| 8 | 0x6fffff01 | 0x0 | 0x0 | 0x0 | 0 | 0 | 0x10 | True |

## Segment records (offset 0x60, 32 bytes each)

| record | flags | flag bits | offset | size | memsize | entropy |
|---|---|---|---|---|---|---|
| 0x60 | 0x330006 | encrypted,compressed-or-keyblock | 0x1c168e0 | 5480 | 5480 | 7.965 |
| 0x80 | 0x102c0e | encrypted,compressed-or-keyblock,blocked | 0x1c17e50 | 443280 | 2241456 | 8.0 |
| 0xa0 | 0x530006 | encrypted,compressed-or-keyblock | 0x1c841e0 | 200 | 200 | 6.843 |
| 0xc0 | 0x202c0e | encrypted,compressed-or-keyblock,blocked | 0x1c842b0 | 24592 | 79512 | 7.992 |
| 0xe0 | 0x730006 | encrypted,compressed-or-keyblock | 0x1c8a2c0 | 15840 | 15840 | 7.99 |
| 0x100 | 0x702c0e | encrypted,compressed-or-keyblock,blocked | 0x1c8e0a0 | 1594944 | 6473136 | 8.0 |

## Not readable

Everything after 0x360 is ciphertext. The entropy of every 4 KiB
window is 7.94-8.00, no zlib or deflate stream exists, and no
segment has a plaintext flag. The body key is held by the console,
not by the file.
