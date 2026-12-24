# libkernel.sprx

file size: 161949 bytes
readable bytes kept: 0x0..0x360 (864 bytes)

## Program headers (plaintext, from the inner ELF)

| # | type | flags | offset | vaddr | filesz | memsz | align | in file |
|---|---|---|---|---|---|---|---|---|
| 0 | 0x1 | 0x5 | 0x4000 | 0x0 | 328496 | 328496 | 0x4000 | False |
| 1 | 0x61000010 | 0x4 | 0x58000 | 0x54000 | 4144 | 4144 | 0x4000 | False |
| 2 | 0x1 | 0x6 | 0x5c000 | 0x58000 | 816 | 226704 | 0x4000 | False |
| 3 | 0x61000002 | 0x4 | 0x5c000 | 0x58000 | 32 | 32 | 0x8 | False |
| 4 | 0x2 | 0x6 | 0x6d5b0 | 0x0 | 1344 | 1344 | 0x8 | False |
| 5 | 0x7 | 0x4 | 0x0 | 0x0 | 0 | 0 | 0x1 | True |
| 6 | 0x6474e550 | 0x4 | 0x50e84 | 0x4ce84 | 13484 | 13484 | 0x4 | False |
| 7 | 0x61000000 | 0x4 | 0x5c330 | 0x0 | 71616 | 0 | 0x10 | False |
| 8 | 0x6fffff01 | 0x0 | 0x0 | 0x0 | 0 | 0 | 0x10 | True |

## Segment records (offset 0x60, 32 bytes each)

| record | flags | flag bits | offset | size | memsize | entropy |
|---|---|---|---|---|---|---|
| 0x60 | 0x330006 | encrypted,compressed-or-keyblock | 0x20860 | 40 | 40 | 5.172 |
| 0x80 | 0x102c0e | encrypted,compressed-or-keyblock,blocked | 0x20890 | 816 | 4144 | 7.741 |
| 0xa0 | 0x530006 | encrypted,compressed-or-keyblock | 0x20bc0 | 40 | 40 | 5.322 |
| 0xc0 | 0x202c0e | encrypted,compressed-or-keyblock,blocked | 0x20bf0 | 176 | 816 | 6.951 |
| 0xe0 | 0x730006 | encrypted,compressed-or-keyblock | 0x20ca0 | 200 | 200 | 7.026 |
| 0x100 | 0x702c0e | encrypted,compressed-or-keyblock,blocked | 0x20d70 | 27184 | 71616 | 7.994 |

## Not readable

Everything after 0x360 is ciphertext. The entropy of every 4 KiB
window is 7.94-8.00, no zlib or deflate stream exists, and no
segment has a plaintext flag. The body key is held by the console,
not by the file.
