# Handoff — PS4 14.05 local-host research (E:\OpenOrbis\1405-host)

Written 2026-12-21. This file is for another AI or developer who continues the
work. Read this first, then `STATUS.md`, then `WEBKIT_1405_SOURCE_DIFF.md`.

## 1. What this work is

A local-host **WebKit** research chain for PS4 firmware **14.05**, built from the
handoff in `E:\OpenOrbis`. The goal is a page-reachable entry point, then the
kernel step. Today there is **no working entry point** on 14.05. Three source
bugs from 14.04 are fixed in 14.05, and no new page-reachable bug was found in
Sony's own 14.05 source.

Target console: the user's own PS4, firmware 14.05. Console URL:
`https://192.168.1.59/…` (HTTPS only, see §8).

## 2. Rules — do not break these

1. **Keep the split.** Every claim says either *proven from bytes* (source text,
   file hash, console output) or *unproven* (reasoned, guessed, or not run). A
   source-only finding is never a live bug.
2. **No invented addresses.** Do not write a kernel address that is not in a
   named table.
3. **Never copy 14.04 RVAs onto 14.05.** Four kernel RVAs moved (§6).
4. **Say what you did not check.** A build or a stub run is not a console run.
5. Answer in short, simple English (ASD-STE100 style).
6. No git actions unless the user asks. Keep the folder small; delete big temp
   downloads after use.

## 3. Key files

| File | What it is |
|---|---|
| `STATUS.md` | full state: chain map, every console result, PUP work, guards |
| `WEBKIT_1405_SOURCE_DIFF.md` | the 14.05 vs 13.00 source diff and the security review |
| `serve.py` | host; `python3 serve.py 443 --tls` (cert in `cert/`) |
| `logs/t.log` | every beacon from the console |
| `index.html` | start page with links to all probes |
| `webkit_probe_1405.html` | bug 267425, CVE-2026-20608, CVE-2026-64784 |
| `typedarray_probe_1405.html` | six `Uint32Array.from` paths (Sony FIXME) |
| `truncation_probe_1405.html` | 9 edge values × 3 array types, spec compare |
| `sharedworker_probe_1405.html` + `shared_worker_ping.js` | 7 shared workers |
| `kpayload/kpayload.bin` | ps4-hen payload built for 14.05 (needs a patched kernel) |
| `offsets_1405.js`, `webkit_gadgets_1405.js`, `kernel_ref_1405.js` | offset and gadget tables |
| `guards_1405.js` + `tools/*_guard.py` + `tools/guard_parity_test.py` | anti-drift guards |
| `dce_ring_race.md` | the 14.04 `/dev/dce` race, line by line (14.04 RVAs) |
| `tools/wk_pick.py` | pull single paths out of a Sony WebKit zip |
| `tools/pup_*.py`, `exfat_ls.py`, `self_probe.py`, `slb_probe.py` | PUP / image tools |

## 4. Console results (all on 14.05, all in `logs/t.log`)

| Probe | Console answer | Meaning |
|---|---|---|
| bug 267425 | `NO_LEAK` (20,000 loops) | no leak seen |
| CVE-2026-20608 | `NO_CRASH`, write after freeze allowed | no crash seen |
| CVE-2026-64784 (small) | `SMALL_OK calls=200000` | safe path works |
| CVE-2026-64784 (full) | `FULL_START worker=1` then `WORKER_SILENT` | **no verdict**: the console kills the 4.29 GB worker for memory |
| `TypedArray.from` | `OK … recv8=103 recvObj=threw:TypeError wrong=none`, badge `NO TRUNCATION` | Sony's 8-bit truncation FIXME does not reproduce |
| SharedWorker ×7 | `PARTIAL answered=5/7 opened=7 errs=none`, badge `LIMIT HIT` | resource limit only; no memory access |
| Truncation helpers | `MATCH checked=27 wrong=none`, badge `SPEC MATCH` | see §5 |

Two full repeat runs gave the same answers. No page crashed the browser.

## 5. Truncation helper probe — result

Page: `truncation_probe_1405.html`. It stores 9 values in a fresh `Uint8Array`,
`Int32Array` and `Uint32Array`, and compares all 27 results with the ECMAScript
spec. Values: NaN, +Infinity, -Infinity, -0.0, 2^63, 1e30, 2^31, -2147483649.5,
1e22.

Console answer (2026-12-21): `probe truncation MATCH checked=27 wrong=none
fw=14.05`. Badge `SPEC MATCH`. **No cell mismatched.**

Spec values used:

| Value | Int32 | Uint32 | Uint8 |
|---|---|---|---|
| NaN, ±Infinity, -0.0, 2^63, 1e30 | 0 | 0 | 0 |
| 2^31 | -2147483648 | 2147483648 | 0 |
| -2147483649.5 | 2147483647 | 2147483647 | 255 |
| 1e22 | -1304428544 | 2990538752 | 0 |

**Proven from bytes:**
- `Source/WTF/wtf/MathExtras.h` in 14.05 adds `truncateFloat/DoubleTo*` and
  `tryConvertToStrictInt32`; the x86-64 path is an inline `cvttsd2si`, and the
  comment allows any result for out-of-range values.
- On this console, none of the 27 stores gave an out-of-range result. In
  particular NaN, ±Infinity, 2^63, 1e30 and 1e22 did **not** give `0x80000000`
  (-2147483648), which is what a bare `cvttsd2si` gives.

**Unproven:**
- That the console build runs those exact helpers at these stores. The page
  sees the stored value, not the call site.
- That this generalises past these nine values, or that the helpers are safe
  everywhere. They do no memory access, so a wrong number here would be a wrong
  value only, never a read or write.
- That `MATCH` says anything about the `TypedArray.from` FIXME. It does not.

## 6. Source review — what is proven

- Sony's own OSS WebKit zips were used: `WebKit-616-1405.zip` (MD5
  `938f0577d571f52b5a8fc03e2234ef50`) against the 13.00–14.04 zip (MD5
  `6f2a5b0f16bc944fdd584f6fe6201bc9`). 308 files and 5,023 lines changed under
  `Source/`. The zips were deleted; download them again if needed.
- **Every changed file under `Source/` has been read in code.** No new
  page-reachable memory-safety bug was found.
- 14.05 contains the fixes for CVE-2026-64784 (`HashTable.h` `metadataSize` and
  `Checked<unsigned>`), CVE-2026-20608, and bug 267425. It also adds new
  upstream fixes: `data:` URL downloads, `javascript:` in `createNewPage`,
  CSSOM `canAccessRules()`, focus needs transient activation.
- WTF/bmalloc: **16 files changed** (14 WTF, 2 bmalloc). `bmalloc/Heap.cpp`
  copies a list and then calls `List::remove`, which is `static` — no behaviour
  change.
- `FetchBodyConsumer::packageFormData()` unsigned wrap: **not reachable.** Every
  `memmem` search needs `data[0..1] == "\r\n"`, and a boundary value can hold no
  CR or LF. Nearest match is `data+2`, so `partLength == 0`.
- Still open, all marked unproven in the diff note:
  `FocusControllerPlayStation::nextEditableElement()` has no `page()` null check;
  `WebPagePlayStation::searchValidAXObject()` keeps a raw `AXCoreObject*` in a
  `Vector` (accessibility only).
- Kernel guard: 13 RVAs match ps4-hen `1405.c`. Four moved from 14.04:
  `memcpy` `0x2BE2B0`, `memset` `0x1FB060`, `strlen` `0x36C3B0`, `proc_rwmem`
  `0x367820`.

## 7. Blocked on

1. No 14.05 kernel dump and no SELF key. `1400.Neko.ORBIS.Dist` cannot be
   matched to source, and the `.sprx` / `eap_kernel.slb` bodies stay encrypted.
   `tools/pup_check.py` shows segment `0x07` carries no checksum, so even its
   label (`eap_kernel.slb`) comes from a public id table, not from the bytes.
2. No 14.05 WebKit entry point. No console run can go below ring 3 yet.
3. The full CVE-2026-64784 test cannot run on a console (worker killed for
   memory).

**Do not retry:** `tools/key_try.py` already tried all 27 PUP metadata keys on
segments 0x05/0x06/0x07 and PUP2 0x04 — 0 hits. `tools/pup_verify.py` hash
compare — 0 matches, rows are not entry-indexed.

**Do not boot** `E:\ragereborn-0.2-x86_64.iso` (117,702,656 B, MD5 `8f87b4fa…`).
It is a partial copy. The real image is
`E:\RageReborn-ISO\ragereborn-0.2-x86_64.iso` (1,038,876,672 B, MD5
`78861c86…`).

## 8. How to run

```
cd 1405-host
python3 serve.py 443 --tls      # HTTPS with the self-signed cert in cert/
```

- The console refuses plain HTTP with "cannot communicate using SSL". Use
  **HTTPS only**.
- The cert CN/SAN is `IP:192.168.1.59`. If the host PC address changes, make a
  new cert and serve on the new address.
- Open `https://192.168.1.59/` on the console, then pick a probe.
- Beacons go to `logs/t.log`, one line each, ending in `fw=14.05` (console) or
  `desktop` (not a console).
- If you port page logic to Node for a test: Node has its own global
  `navigator`. Use `Object.defineProperty(globalThis, "navigator", …)` or the
  page's `sendBeacon` is silently lost.
- `code_search` / `glob` want Windows-style absolute `cwd` for temp trees
  (`C:/Users/…/Temp/wk/x`); `/tmp/wk/x` is rejected.

## 9. Good next steps

1. Read the last `truncation` lines in `logs/t.log` after any new run; a bad
   cell shows as `wrong=1e22/u32=2147483648` in the `MISMATCH` line.
2. Get a 14.05 kernel dump or a decrypted `libSceNKWebKit.sprx`. Without one,
   nothing below ring 3 can be built honestly.
3. If a new console run is needed, write the page, run its logic in Node with a
   DOM stub, then run it on the console and add the result to `STATUS.md` and
   the source note.
