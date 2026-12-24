# libkernel_sys.sprx

file size: 166619 bytes
readable bytes kept: 0x0..0x360 (864 bytes)

## Program headers (plaintext, from the inner ELF)

| # | type | flags | offset | vaddr | filesz | memsz | align | in file |
|---|---|---|---|---|---|---|---|---|
| 0 | 0x1 | 0x5 | 0x4000 | 0x0 | 342216 | 342216 | 0x4000 | False |
| 1 | 0x61000010 | 0x4 | 0x58000 | 0x54000 | 4144 | 4144 | 0x4000 | False |
| 2 | 0x1 | 0x6 | 0x5c000 | 0x58000 | 816 | 227728 | 0x4000 | False |
| 3 | 0x61000002 | 0x4 | 0x5c000 | 0x58000 | 32 | 32 | 0x8 | False |
| 4 | 0x2 | 0x6 | 0x6ea60 | 0x0 | 1376 | 1376 | 0x8 | False |
| 5 | 0x7 | 0x4 | 0x0 | 0x0 | 0 | 0 | 0x1 | True |
| 6 | 0x6474e550 | 0x4 | 0x54044 | 0x50044 | 14468 | 14468 | 0x4 | False |
| 7 | 0x61000000 | 0x4 | 0x5c330 | 0x0 | 76944 | 0 | 0x10 | False |
| 8 | 0x6fffff01 | 0x0 | 0x0 | 0x0 | 0 | 0 | 0x10 | True |

## Segment records (offset 0x60, 32 bytes each)

| record | flags | flag bits | offset | size | memsize | entropy |
|---|---|---|---|---|---|---|
| 0x60 | 0x330006 | encrypted,compressed-or-keyblock | 0x21390 | 40 | 40 | 5.072 |
| 0x80 | 0x102c0e | encrypted,compressed-or-keyblock,blocked | 0x213c0 | 816 | 4144 | 7.772 |
| 0xa0 | 0x530006 | encrypted,compressed-or-keyblock | 0x216f0 | 40 | 40 | 5.103 |
| 0xc0 | 0x202c0e | encrypted,compressed-or-keyblock,blocked | 0x21720 | 176 | 816 | 6.861 |
| 0xe0 | 0x730006 | encrypted,compressed-or-keyblock | 0x217d0 | 200 | 200 | 6.99 |
| 0x100 | 0x702c0e | encrypted,compressed-or-keyblock,blocked | 0x218a0 | 29008 | 76944 | 7.994 |

## Not readable

Everything after 0x360 is ciphertext. The entropy of every 4 KiB
window is 7.94-8.00, no zlib or deflate stream exists, and no
segment has a plaintext flag. The body key is held by the console,
not by the file.
