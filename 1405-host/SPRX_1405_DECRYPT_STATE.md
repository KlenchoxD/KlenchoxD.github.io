# 14.05 SPRX decryption state

Files: `pup-out/fs/libSceNKWebKit.sprx` (31,537,116 bytes),
`pup-out/fs/libkernel.sprx` (161,949 bytes, restored on 2026-12-22 from
`D:\libkernel.sprx`), plus `D:\libkernel_web.sprx` (185,070 bytes) and
`D:\libkernel_sys.sprx` (166,619 bytes). Reports:
`pup-out/libkernel.sprx.self.json`, `pup-out/libkernel_web.sprx.self.json`,
`pup-out/libkernel_sys.sprx.self.json`,
`pup-out/libSceNKWebKit.sprx.self.json`.

Everything below is read from the file bytes with `tools/sprx_dump.py`.

## 1. What the files are

| Field | libkernel.sprx | libSceNKWebKit.sprx |
|---|---|---|
| First 4 bytes | `4f 15 3d 1d` | `4f 15 3d 1d` |
| SDK type | `0x5901` | `0x5901` |
| Header type | 1 | 1 |
| File size | 161,949 | 31,537,116 |
| Inner ELF at | `0x120` | `0x120` |

The magic is the PS4 SELF container magic, not `\x7fELF`. So neither file is a
plain module. Each holds a plain **header** and an **encrypted body**.

The inner ELF header is plaintext in both files: ELF64, little-endian, OS/ABI 9
(FreeBSD), `e_type=0xFE18` (SCE executable), `e_machine=0x3e` (x86-64),
9 program headers at `elf+0x40`.

## 2. Proven layout (from the plaintext program headers)

libkernel.sprx:

| Phdr | Type | Flags | Offset | Vaddr | Filesz | Memsz |
|---|---|---|---|---|---|---|
| ph0 | `PT_LOAD` | R-X | `0x4000` | 0 | `0x50330` (328,496) | 328,496 |
| ph2 | `PT_LOAD` | RW | `0x5c000` | `0x58000` | `0x330` (816) | `0x37590` (226,704) |

`e_entry = 0x286c8`. The code size `0x50330` is the same value recorded for the
14.04 decrypted module, so the 14.05 code segment did not change size.

libkernel_web.sprx and libkernel_sys.sprx, same container, same flags:

| | libkernel_web | libkernel_sys |
|---|---|---|
| File size | 185,070 | 166,619 |
| `e_entry` | `0x19368` | `0x29238` |
| ph0 R-X filesz | `0x50330` (328,496) | `0x538C8` (342,216) |
| ph2 RW filesz / memsz | 816 / 226,704 | 816 / 227,728 |
| ph4 filesz | 1,344 | 1,376 |
| ph6 filesz | 13,484 | 14,468 |
| ph7 filesz | 71,176 | 76,944 |

So the web build has the same code size as plain libkernel, and the sys build
has 13,720 bytes more code. All three bodies are encrypted: entropy 7.94-7.99
from `0x1000` on, and every segment record carries the encrypted/blocked flags.

libSceNKWebKit.sprx:

| Phdr | Type | Flags | Vaddr | Filesz | Memsz |
|---|---|---|---|---|---|
| ph0 | `PT_LOAD` | R-X | 0 | 61,670,496 (`0x3AD0460`) | same |
| ph1 | `0x61000010` | R | `0x3AD4000` | 2,241,456 | same |
| ph2 | `PT_LOAD` | RW | `0x3CF8000` | 79,512 | 264,840 |
| ph6 | `0x6474e550` | R | `0x3837B94` | 2,721,996 | same |
| ph7 | `0x61000000` | R | 0 | 6,473,136 | 0 |

`e_entry = 0` (a library). Warning: the code size 61,670,496 does **not** match
the 70,501,808-byte rebuild named in `1405_offsets.txt`. That rebuild is not the
shipped module, so RVAs taken from it are not proven against the console.

## 3. Why the body is not readable

- Every 4 KiB window from `0x1000` to `0x8000` has entropy 7.95–8.00. Plain
  x86-64 code sits near 6.2–6.6.
- The segment records (32-byte records at `0x60`) carry flags `0x…c0e`:
  `0x2` = encrypted, `0x4` = key block or compressed, `0x8` = blocked. No
  segment with a plaintext flag exists.
- The bodies are also compressed: for WebKit, a blocked segment has 443,280
  bytes in the file for 2,241,456 bytes in memory.
- `libkernel.sprx` contained no zlib or raw-deflate stream at any offset
  (two scans, 0 hits), and no readable string. Its 40 "printable runs" of 8 or
  more characters are random bytes (`'_Rt^+Uee+'`, `'&8qM># >'`, and so on).
- `f_0x18 = 2228232` and `f_0x20 = 1245190` are identical in both files. They
  belong to the container header, not to the module.

## 4. Why I cannot decrypt it

The body key is not in the file and not in the PUP. On a retail console the SELF
body key is unlocked by the console's secure processor and is tied to the
firmware build and to that console. `tools/key_try.py` already tried every key
and IV in the PUP metadata table: 0 hits (log in the earlier section of this
project; do not repeat it).

So there are only three ways to get plaintext 14.05 modules:

1. Read the key on a console that already runs kernel code on 14.05, or
2. dump the module after the console loads it, or
3. get modules that someone else already decrypted on such a console.

All three need kernel access on 14.05. A browser exploit alone is not enough.

## 4b. Key scan: no key inside the file (2026-12-22)

`tools/sprx_keyscan.py` tries every 16-byte and 32-byte window of the header
region (`0x0..0x4000`, step 4) as an AES key, in ECB and in CBC with a zero IV
and with the key's first block as IV, on 4 KiB of body. It scores the result by
entropy and zero-byte share: random bytes give about 7.96, real code about
6.2-6.6.

- libkernel.sprx at `0x400`: 8,131 keys tried, 0 candidates.
- libkernel.sprx at `0x1000`: 8,131 keys tried, 0 candidates.
- libkernel.sprx at `0x20890` (first body segment offset): 8,131 keys tried,
  0 candidates.
- Positive control: a test container with a known key at header offset `0x100`
  and 4 KiB of AES-ECB ciphertext. The scan finds it: `0x100/ecb`, decrypted
  bytes `2f2a205053342031342e30352070726f` (`/* PS4 14.05 pro`).

So the scan does find a key when one is there, and there is none in these files.
An earlier run of this tool reported 9 "hits"; that was a bug in my score, which
judged 64-byte samples, and 64 random bytes also score about 5.5 bits. The score
now needs 4 KiB and a positive control.

## 4c. Brute force: bounded test, and why the full space is out of reach

`tools/sprx_weakkeys.py` tries low-entropy keys: every one byte repeated, every
two bytes repeated to 16 and 32 bytes, 20 short words, and the usual constants
(zeros, 0xff, `0..15`, counting patterns). That is 131,651 keys, in ECB and in
CBC with a zero IV and with the key's first block as IV.

| file | keys | hits |
|---|---|---|
| libkernel.sprx | 131,651 | 0 |
| libkernel_web.sprx | 131,651 | 0 |
| libkernel_sys.sprx | 131,651 | 0 |
| libSceNKWebKit.sprx | 131,651 | 0 |

Positive control: a test container with key `(b"ps4" * 16)[:16]` and 4 KiB of
AES-ECB ciphertext. The tool finds it: key `70733470733470733470733470733470`,
ECB, plaintext starts `2f2a205053342031342e30352070726f` (`/* PS4 14.05 pro`).

Full space: the body key is AES-128 or AES-256, so 2^128 or 2^256 keys. 2^128 is
3.4e38. This machine tested 131,651 keys in 14 s, about 9,400 keys/s. At that
rate the full space takes about 1e27 years. At 1e18 keys/s (a machine that does
not exist) it still takes 1e13 years, about 750 times the age of the universe.

There is also no way to check a guess: we have no known plaintext of the body,
so a wrong key can only be spotted by entropy, which random data also passes
some of the time.

## 5. What the bytes did give us

- Both modules in 14.05 are SELF containers with exactly the 14.04 geometry in
  the parts we can read: libkernel code `0x50330` at vaddr 0, entry `0x286c8`.
- The WebKit code segment is 61,670,496 bytes and starts at vaddr 0.
- The container stores the body both encrypted and compressed, so a decrypted
  file will be much larger than the PUP file (about 70 MB for WebKit).

## 6. My mistake: libkernel.sprx was destroyed

A bug in the first version of `tools/sprx_dump.py` made the JSON report path
default to the input path. It wrote 7,168 bytes of JSON over
`pup-out/fs/libkernel.sprx`, so the original 161,949 bytes were lost.

The script now takes the output path only from argument 3, refuses to write over
the input, and defaults to `<module>.self.json`.

Restored on 2026-12-22 from `D:\libkernel.sprx`, copied to
`pup-out/fs/libkernel.sprx`: 161,949 bytes, magic `4f 15 3d 1d`, and the same
header fields as the parse I made before the loss (file size 161,949,
`f_0x18=2228232`, `e_entry=0x286c8`, ph0 filesz `0x50330`). So the copy is the
same build as the file that was lost. The placeholder note
`pup-out/fs/libkernel.sprx.MISSING.txt` can be deleted.
