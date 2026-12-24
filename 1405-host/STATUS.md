# PS4 14.05 self-host — status

## 14.05 public root PoC (2026-12-23)

Found and staged: `github.com/iHaiDeeZ/1405KEX`, a disclosure package dated
2026-12-22. It claims a 14.05 WebKit `FontCascadeFonts` UAF -> kernel R/W via
`RTM_GET` OOB and kqueue -> root. Root only: HEN and GoldHEN are excluded, and
the HEN shellcode file is an inert stub. The author reports 5 root successes in
13 starts, so it is stochastic and needs a cold boot and a fresh browser.

Staged at `1405-host/kex1405/` (their `poc/`, plus `REPORT.md` and
`VERIFICATION.md`). Their `serve.py` runs on port 8080 and logs to
`kex1405/results.log`. Console URL: `http://192.168.1.59:8080/index.html?v=157`.

It uses 14.05 libkernel offsets that fit `libkernel_web` code size `0x50330`:
syscall 253 at `0x2d350`, syscall 585 (`is_in_sandbox`) at `0x2bc50`.

### The netlify page: real chain, earlier verdict was wrong

`kex-scamsploited.netlify.app` ("Kex by scamsploited made by BelgiumModz").

My first verdict was "fake", based on keyword counts against the GitHub names.
That was wrong. I read the inline script (120,230 bytes) and it holds a real
60-stage chain, `__PMAP`:

`IFRAME, FONT, FACE2, S1, HIT, WARM, FREED, STR, ACC, VT, VTAB, SLOTS, CANDS,
FOUND, BASE64, VER, PRE, CF, PTR, PATCH1, API, TEST, GOLDFETCH, DCE-OPEN,
DCE-CREATE, DCE-DELETE, START, WENTER, G-T0, WORKER-SPAWNED, WORKER-PING,
WORKER-INIT, MC-ENUM, SCANSOCK, SKIP, SCAN, WORKER-D, WORKER-WALK0/1,
WORKER-SETUP, WORKER-ARW, R9, G5A, SCAN4, RIG, W1-READY, INIT, RIG-WALK,
RIG-ARW, W2-READY, PSPAWN-DONE, MC-FOUND, PARKSREADY, PARKS, SETUP, WIN,
CHAIN, DONE, RETRY, NOWIN`

It spawns `/rpc_worker.js` (the ARW gadget), uses MessageChannel and socket
scanning, and fetches `/goldhen.bin` (326,584 bytes, sha256 `490516bb...`) to
hand to the payload stage. So it is a font use-after-free chain with a worker
ARW, the same shape as the 1405KEX package.

Lesson: my byte checks were fine, my judgement was not. The names differ, so a
keyword search cannot decide whether a page is fake. Read the code.

Open point: the `goldhen.bin` that the page serves is not verified against an
official GoldHEN build, so nobody knows what that payload does.

### First logged run on the console, 2026-12-23 18:48 (3 presses)

Only 1 of the 3 presses reached the beacon (9,695 bytes, `attempt=1 PAGEHIDE`).
The other 2 sent nothing, so that page process died before it could report.

Stages that passed, in order: iframe, font, `S1 B=0x200438700`, `HIT n=268`,
`FREED h0=00000000ffff1000...`, `STR len=850`, `FOUND base=0x837e10000`,
`VER` (all 11 gadget byte patterns), `CF`/`PTR` walks, `WIN id=0x4b0000000000012e`,
`CHAIN`, `PATCH1 ok`, `API bigLen=4294967296`, `TEST` (mock `cafebabe` round trip
ok), `GOLDFETCH len=326584`, `DCE-OPEN fd=4`, `DCE-CREATE`, `DCE-DELETE rv=0`,
`G-T0 getpid rv=0x42`, `WORKER-SPAWNED`, `WORKER-PING pong`, `WORKER-INIT`,
`MC-ENUM probes=7168 mapped=1964`, `SCANSOCK`, `SCAN hit`, `WORKER-ARW` (read back
all four markers), `RIG`, `W1-READY`, `RIG-WALK`, `RIG-ARW`, `W2-READY`.

Stop point: right after `W2-READY`, the page prints 42 x
`X1408S-WORKER-ONERROR [object Event]` and ends. It never reaches `PSPAWN-DONE`,
`PARKS`, `WIN`, `CHAIN`, `DONE`. Host log shows 44 x `GET /rpc_worker.js` from
18:47:49 to 18:49:01, so it keeps spawning workers and each one fails.

So the chain works up to kernel read/write and worker ARW, then dies in the
worker-spawn stage. That also matches the "memory error" on the console: workers
are kept in `keep[]`, and each failed spawn leaks one.

Local copy with a logger: `1405-host/kexpage/` holds `index.html`,
`rpc_worker.js`, `goldhen.bin`, `f.ttf` byte for byte from the site, and
`serve.py`. Run `python3 serve.py 7777` in that folder and open
`http://192.168.1.59:7777/` on the console. The page sends its stage list with
`navigator.sendBeacon("/result", text)`, so `kexpage/results.log` gets the exact
stage list of each press. Checked from the host: all four files 200
(`goldhen.bin` 326,584, `f.ttf` 32,768), and a test POST lands in the log.

## SPRX decryption (2026-12-22)

`SPRX_1405_DECRYPT_STATE.md` holds the result. Both files are SELF containers:
the SCE header, the inner ELF header and the program headers are plaintext; the
code bodies are not (entropy 7.95-8.00, encrypted and compressed, no key in the
file). So no decryption was possible. Proven from bytes: libkernel code segment
`0x50330` at vaddr 0 with entry `0x286c8` (same as 14.04); WebKit code segment
61,670,496 bytes at vaddr 0.

BUG, mine, now closed: the first run of `tools/sprx_dump.py` wrote its JSON
report over `pup-out/fs/libkernel.sprx`. The script is fixed: the output path
comes from argument 3 and it refuses to write over the input (tested). The file
was restored on 2026-12-22 from `D:\libkernel.sprx`; it has the same 161,949
bytes and the same header fields as the parse made before the loss
(`e_entry=0x286c8`, ph0 filesz `0x50330`).

Also parsed: `D:\libkernel_web.sprx` (185,070 B, code `0x50330`, entry
`0x19368`) and `D:\libkernel_sys.sprx` (166,619 B, code `0x538C8`, entry
`0x29238`). All three bodies are encrypted and compressed, so none can be
decrypted here either.

Key scan, `tools/sprx_keyscan.py`: every 16/32-byte window of the header region
as an AES key, in ECB and CBC, on 4 KiB of body. libkernel at `0x400`, `0x1000`
and `0x20890`: 8,131 keys each, 0 hits. Positive control with a known key at
header `0x100` is found, so the scanner works. No key inside the files opens
the bodies.

Weak-key brute force, `tools/sprx_weakkeys.py`: 131,651 low-entropy keys
(single byte repeated, two bytes repeated, 20 words, constants) in ECB and CBC
on all four modules: 0 hits each. Positive control with key
`(b"ps4"*16)[:16]` is found. Full space is 2^128 at least; at 9,400 keys/s it
is 1e27 years.

This folder is a local host for the PS4 firmware 14.05 chain. It has the
pieces that are real today. It does **not** run a full exploit yet, because two
pieces are missing (see "Blocked").

## What is in the folder

| File | What it is |
|---|---|
| `kpayload/kpayload.bin` | ps4-hen kernel payload built for 14.05 (35,576 B, header `PAYLOADX`) |
| `kpayload/` | ps4-hen payload source with `offsets_1405` wired in (`offsets_file.c` case 1405) |
| `offsets_1405.js` | 14.05 kernel + userland offset table for a browser stage |
| `webkit_gadgets_1405.js` | 14.05 WebKit gadget catalog (verified PT_LOAD[0] RVAs, 1400.Neko build) |
| `exploit_1405.html` | 14.05 static audit page (gadgets, patches, telemetry) |
| `webkit_probe_1405.html` | runs three WebKit regression tests on the console (bug 267425, CVE-2026-20608, CVE-2026-64784); run on the console, results below |
| `typedarray_probe_1405.html` | six `Uint32Array.from` paths for Sony's PlayStation truncation FIXME; run on the console, no truncation seen |
| `truncation_probe_1405.html` | stores 9 edge values (NaN, infinities, -0.0, 2^63, 1e30, 2^31, -2147483649.5, 1e22) in `Uint8Array`, `Int32Array` and `Uint32Array`, and compares each with the spec; **not yet run on a PS4** |
| `surface_map_1405.html` | walks every property a page can reach from `window`, hidden (non-enumerable) and Symbol-keyed ones included, and reports counts; **not yet run on a PS4** |
| `surface_map_1405.js` | the walker that page loads (depth 4, 3000 objects, 400 properties per object, getters never called) |
| `jsc_rw_1405.html` | reconstruction of the read/write layer in the 14.05 screenshot (`view`, `at`, `rd8`, `wr8`, `addrofRaw`, `bufAddrW`); asks for a primitive, and self-tests the plumbing over a fake window; **not yet run on a PS4** |
| `jsc_rw_1405.js` | the helpers that page loads, plus the simulated-window self-test |
| `ssv_transfer_probe_1405.html` | tests one clone bug claim from the 14.05 source: a `postMessage` transfer list shifts every object-pool index; **not yet run on a PS4** |
| `ssv_transfer_probe_1405.js` | the four-case driver that page loads |
| `ssv_echo_1405.html` | the same-origin receiver iframe; reports what it got back |
| `ssv_replace_probe_1405.html` | the `history.replaceState` clone probe (the path the 14.04 chain used), four cases R1-R4, full 14.04 shape last; **not yet run on a PS4** |
| `ssv_replace_probe_1405.js` | the driver that page loads; builds each graph, stores it, reads it back, sends `probe ssvr ...` |
| `ssv_bfcache_probe_1405.html` | the back/forward state probe: stores a graph, leaves for `ssv_away_1405.html`, comes back with `history.back()`, compares the restored `history.state`; four cases R1-R4; **not yet run on a PS4** |
| `ssv_bfcache_probe_1405.js` | the driver: build, store, leave, measure on return, next case; sends `probe ssvb ...` |
| `ssv_away_1405.html` | the far side of the round trip; reports `AWAY` and goes back |
| `ssv_pool_probe_1405.html` | the other clone pools in `postMessage`: message ports, ImageData, wasm, SharedArrayBuffer, plus an object control; six cases P0-P5; **not yet run on a PS4** |
| `ssv_pool_probe_1405.js` | the driver: build one message per case, judge the returned shape, send `probe pool ...` |
| `ssv_pool_echo_1405.html` | the receiver iframe; reports the shape, a short descriptor per element and whether a ping went through a port |
| `SSV_TRANSFER_INDEX_1405.md` | the 14.04 chain analysis, the 14.05 file diff, the index claim, and the proven/unproven split |
| `HANDOFF.md` | short handoff for another AI or developer: rules, files, results, blockers, next steps |
| `sharedworker_probe_1405.html` | opens 7 shared workers to test the PlayStation limit of 5 in the 14.05 source; **not yet run on a PS4** |
| `shared_worker_ping.js` | the tiny worker that page loads; answers once, then closes |
| `1405_offsets.txt` | verified 14.05 userland offsets and PUP telemetry |
| `serve.py` | HTTP server on port 9090, logs to `logs/t.log` |
| `tools/build_payload.sh` | rebuilds `kpayload.bin` with LLVM clang (FreeBSD ELF target) |
| `dce_ring_race.md` | the `/dev/dce` ring-slot race, checked line by line against the 14.04 disassembly (14.04 RVAs) |

## Surface map of what a page can reach (2026-12-22)

The user asked for a test that "checks every location, even hidden ones, and
finds the bug". No test can do that. A page has no address space, so it cannot
read memory at a location at all. A memory-safety bug is also not a named
property that a walk can find. What a page *can* do is list every property the
engine exposes to script, hidden (non-enumerable) and Symbol-keyed ones
included. That is what `surface_map_1405.html` does.

Walker limits: start at `window`, depth 5, 20000 objects, 2000 properties per
object, getters counted but never called, cycles skipped. The first console run
used the older limits (depth 4, 3000 objects, 400 properties) and hit the node
cap, so the page was raised afterwards. It reports objects,
properties, hidden properties, functions, Symbol keys, accessors and whether a
cap was hit, and sends one summary line to the log.

Checked in Node (`tmp/surface_check.js`, 10 checks, all pass): hidden property
found, Symbol key counted, getter not called, accessor counted, cycle handled,
hidden function named in the list, path marked `[hidden]`, and a real walk of
Node's globals finishes (52 objects, 151 properties, 101 hidden, 1 ms).

Run on the console (2026-12-22), 14.05:

```
probe surface MAP_START start=window depth=4 nodes=3000 fw=14.05
probe surface MAP_OK nodes=1109 props=5408 hidden=2478 funcs=1110 symbols=251 accessors=2008 capped=1 ms=253 fw=14.05
```

So a page on 14.05 can see 5,408 properties, and 2,478 of them (46 %) are
hidden from normal enumeration. The walk took 253 ms. **`capped=1` means that
run was partial**: objects were still in the queue at the 3000-node cap.

Second run with the higher caps (2026-12-22), 14.05:

```
probe surface MAP_START start=window depth=5 nodes=20000 props=2000 fw=14.05
probe surface MAP_OK nodes=2581 props=12111 hidden=6244 funcs=2596 symbols=563 accessors=4071 capped=0 ms=961 fw=14.05
```

`capped=0`, so the walk finished inside its limits: 2,581 objects, 12,111
properties, 6,244 hidden (52 %), 2,596 functions, 563 Symbol keys, 4,071
getters/setters counted and never called, 961 ms. This is the page-reachable
surface of the 14.05 engine, up to depth 5. It is a target list, not a bug.

The page now has a second button, **Send window property names (chunked)**, so
the names themselves reach the log in 12-name lines and can be scanned for
PlayStation-only entries. Checked in Node (`tmp/surface_check.js`, 16 checks,
all pass: walk counts, hidden and accessor marks, Symbol key, cycle, chunk
splitting).

Name export run on the console (2026-12-22), 14.05:

```
probe surface NAMES start=window count=754 parts=63 fw=14.05
```

All 63 parts arrived. `tmp/scan_names.py` reads them back and removes names that
match a standard list (DOM, CSS, SVG, CSSOM, WebAudio and JS built-ins). Result:
**754 unique window names, and none is PlayStation-only.** The remainder of 87
names are all ordinary WebKit/standards entries (`ApplicationCache`,
`WebKitCSSMatrix`, `OverflowEvent`, `styleMedia`, `offscreenBuffering` and my own
page functions `runMap`, `send`, `sendNames`, `uaTag`). Two leads from earlier
pages are on the list as usual members: `SharedWorker` and `gamepad` events.

A third button, **Send host object members**, sends the own members of
`navigator`, `screen`, `performance`, `document`, `history`, `location` and
`console`, plus the own members of each one's prototype, in 5-member lines. The
page's inline script passes a `node --check` syntax check and the page answers
200 on the host. **Not yet run on a PS4.**

Host object run on the console (2026-12-22), 14.05: 24 detail lines. Members
per object after removing duplicates (`tmp/scan_inst.py`):

| Object | Members | Notes |
|---|---|---|
| `console` | 22 | incl. WebKit extras `record`, `recordEnd`, `screenshot`, `takeHeapSnapshot`, `profile` |
| `location` | 18 | all own, marked `[accessor]`; normal for `Location` (legacy unforgeable) |
| `navigator` | 21 | no `maxTouchPoints`, no `geolocation`, no `mediaDevices` on `Navigator.prototype` |
| `performance` | 10 | standard set |
| `screen` | 5 | only `height`, `width`, `colorDepth`, `pixelDepth`; **no `availTop`/`availWidth`/`orientation`** |
| `history` | 5 | standard set |
| `document` | 3 | own `location` only |

No member is outside the standards. The differences are **missing** standard
members on `screen` and `navigator`, which fits a build where Sony trimmed parts
of the window model (a console has no window chrome). That is a **suspicion**:
those members may also sit deeper in the prototype chain, which this scan only
follows one level. It is not proof of a Sony edit, and it is not a bug lead by
itself. `console.screenshot` and `console.takeHeapSnapshot` are normal WebKit
extras, not Sony additions.

So the 14.05 window has no Sony-named global. The Sony-specific surface, if any,
must be inside prototypes or inside host objects (`navigator`, `screen`,
`performance`), which the 12,111-property walk covers but the name export did
not name.

The map is a list of surfaces to test, not a bug finder. With no trigger code
and no candidate bug from the source pass, it cannot close stage 1 by itself.

## Rebuilt read/write layer from the screenshot (2026-12-22)

The user sent one screenshot of a 14.05 harness (his claim; the image itself
shows no firmware string). It showed `rd8`, `wr8`, `addrofRaw`, `bufAddrW` and
an `api.init(sentLo, sentHi)` that builds `leakObj`, `master`, `victim` and a
`marker_arr` and pushes `marker_arr.buffer` into `transfer`. It did **not** show
the code above `rd8` that produces the leaked address.

`jsc_rw_1405.js` + `jsc_rw_1405.html` rebuild that layer with the same shape and
the same offsets (`INLINE_OFF = 0x10`, ArrayBuffer cell `+0x10`, contents holder
`+0x10`, victim buffer `0x30`). The address comes from a `primitive` object, and
on a real console no primitive exists yet, so `rd8` throws `NO_PRIMITIVE`. That
is the correct result today, not a bug in the page.

The page also self-tests the helper code over a fake 0x200-byte window. Checked
in Node (`tmp/jsc_rw_check.js`, 10 checks, all pass): `addrofRaw` returns
`0x100:0x0`, `rd8(obj+0x10)` returns `0x180:0x0`, `bufAddrW` returns
`0x1c0:0x0`, `wr8`/`rd8` round-trips `0xdeadbeef:0xfeedface`, the victim buffer
is `0x30` bytes, and `at()` carries into the high half. The Node run used a
normal ArrayBuffer, so it proves the plumbing and the 64-bit arithmetic only.

**Run on the console (2026-12-22), both buttons, 14.05:**

| Check | Console answer |
|---|---|
| primitive present? | `probe jscrw NO_PRIMITIVE err=NO_PRIMITIVE fw=14.05` |
| plumbing self-test | `probe jscrw SELFTEST OK addrof=0x100 bufaddr=0x1c0 rt=0xdeadbeef:0xfeedface fw=14.05` |

So the helpers run correct JavaScript on 14.05: the 64-bit address pair math,
the `wr8`/`rd8` round-trip and the `0x30` victim buffer all behave as designed on
that engine. `NO_PRIMITIVE` is the expected result and confirms that nothing on
the console hands the page a memory window today. Neither line is a step toward
a jailbreak, because the bug that makes the address is still missing.

## Clone object-pool index claim (2026-12-22)

The public 14.04 chain was downloaded and read: `github.com/saudid0s/1404hen`
(clone in `tmp/hunt/1404hen`). Its WebKit stage `core.js` is a structured-clone
bug: it stores a graph with a duplicate reference through
`history.replaceState`, gets the graph back with a wrong length and a value
that should not be there, and uses that value as a fake JSCell. The kernel side
is `chain_afunix.js` (kevent/knote). Public status today: no 14.05 chain.

Sony's 14.05 `SerializedScriptValue.cpp` was diffed against the same file in
the 13.00-14.04 drop (1,099 diff lines; both zip MD5s re-checked). 14.05
replaces the old single `m_gcBuffer` with a tagged `m_objectPool` and adds an
assert-only serializer/deserializer tag check. That is the fix for the 14.04
bug.

One mistake is still in the 14.05 text: the serializer fills its object-pool
map with the transfer list before the graph, so with a transfer list every
object index is shifted up by its length, while the deserializer puts no
transferred buffer in its pool. `case ObjectReferenceTag` then does
`m_objectPool.at(*index)` with no bounds check (line 4544).

`tmp/ssv_index_check.js` simulates the numbering: with one transferred buffer
and `[x, y, x]`, `msg[2]` comes back as `y`; with `[x, x]` the index runs past
the pool. All 8 checks pass. That is arithmetic on both sides of the source,
not a console result.

**Console result 2026-12-22: the claim is DISPROVED.** The console ran A and B,
then all four cases. Case B (one transferred ArrayBuffer) gives `eq02=1`, the
same as control A: `msg[2]` is still the first object, so the transfer list does
not move the object-pool index. D equals C too. Log lines 200-208 in
`logs/t.log`. The source reading behind the claim was wrong: line 1080 fills
`m_transferredArrayBuffers`, a separate map, not `m_objectPoolMap` (1169). The
missing size check at 4544 is real but a valid stream cannot reach it. The
width-mismatch idea in the first version of this row is retracted.

Page: `ssv_transfer_probe_1405.html` (cases A-D, one fresh iframe each, plus a
button for A and B only). Its JS passes `node --check`, both pages answer 200
on the HTTPS host, and `tmp/ssv_driver_check.js` runs the page logic against a
stubbed DOM (6 checks: A/B filter, handshake, reply, log format, no C/D). Run
on the console on 14.05, all four cases; the claim is disproved above. Case D
can hand page code a value the engine never made, so run A and B first. Full
reasoning and limits: `SSV_TRANSFER_INDEX_1405.md`.

Audit of every other pool index in the same file: all of them have a
`index >= pool.size()` guard in front (string pool 3155, image data 4408,
message ports 4549, wasm 4569/4592, transferred buffers 4659, shared buffers
4674, and the multimedia pools). Line 4544 is the only one with no guard.

The earlier "index width" defect in this place is retracted: both sides count
the same list of graph objects, and the console shows no moved index.

### The 14.04 path (`history.replaceState`), console result 2026-12-22

The 14.04 chain stores its graph with `history.replaceState` and reads
`history.state` back; on 14.04 that read came back with the wrong length
(`0x50001`). `ssv_replace_probe_1405.html` runs that path on 14.05 in four
cases, small to full. The console ran both buttons: R1-R3 (log lines 209-213)
and all four (214-219). Every case is a correct copy:

```
probe ssvr case=R1-small-4 expLen=4 pre=1 same=0 isArr=1 len=4 dup=1 dupTag=obj:X ctl=1 ctlVal=number:-64000 inner=1 fw=14.05
probe ssvr case=R2-mid-4k expLen=4096 pre=1 same=0 isArr=1 len=4096 dup=1 dupTag=obj:X ctl=1 ctlVal=number:-64000 inner=4093 fw=14.05
probe ssvr case=R3-mid-4k-bigint expLen=4096 pre=1 same=0 isArr=1 len=4096 dup=1 dupTag=obj:X ctl=1 ctlVal=number:-64000 inner=4093 fw=14.05
probe ssvr case=R4-full-1404-shape expLen=65536 pre=1 same=0 isArr=1 len=65536 dup=1 dupTag=obj:X ctl=1 ctlVal=number:-64000 inner=65533 fw=14.05
```

R4, the exact 14.04 graph, reads back with length 65536, not 327681. No crash.
So the read-back path that the 14.04 chain used is correct on this 14.05 build.
The clone bug, if there is one, is not here either. The page's JS passes
`node --check`, the page blocks pass `tmp/extract_check.py`, and
`tmp/ssvr_driver_check.js` shows the detector fires on a clone that loses
object identity.

### Other clone pools, console result 2026-12-22

`ssv_pool_probe_1405.html` sends one message per case with the same object in
it twice, to test the MessagePort, ImageData, wasm and SharedArrayBuffer pools.
The console ran the safe button (log lines 220-225) and all six cases
(226-235):

- P0 (plain objects), P1 (one port) and P3 (two ImageData) give `verdict=pass`.
  P1's ping arrives (`portping recv=1`). The two ImageData keep their own sizes
  (2x2:16 and 3x1:12).
- P2 (two ports) gives three MessagePorts, `eq02=1`, `eq01=0`: the duplicate
  slots are one port and the middle slot is the other. Its `portping recv=0`
  was a page bug, not the console: the page watched the wrong channel end. That
  is fixed, and a "Run P2 again (ping fix)" button runs that case alone.
- P4 (wasm) and P5 (SharedArrayBuffer) did not run: this build has neither
  object (`unsupported=no-WebAssembly`, `unsupported=no-SharedArrayBuffer`).
  The wasm and shared-buffer pools cannot be reached from page code here.

So the object, port and ImageData pools all return the same entry for a
repeated reference on this build. The wasm and shared-buffer pools stay
unproven because the objects do not exist in this build.

P2 was re-run after the ping fix (lines 236-239): `portping case=P2-port-two
recv=1`, so the earlier `recv=0` was the page watching the wrong channel end.

Two cases were added afterwards and both pass on the console (lines 240-267):
**P6** (three ports in the transfer list, message `[pC, pA, pB, pC]`) gives
`n=4 eq03=1`, every other pair 0, four MessagePorts, `ping=ok` and
`portping recv=1`; **P7** (one ImageBitmap from
`createImageBitmap(new ImageData(2,2))`, message `[bmp, bmp]`) gives `eq01=1`
and both slots `[object ImageBitmap]|2x2`.

P8 (255 ports in one transfer list, message `[p254, p0, p254]`) is added and
not yet run. It expects `n=3 eq02=1 eq01=0`, three MessagePorts and
`portping recv=1`. Note: the 255-index width rule in the source is used by the
object, string and ImageData pools, not by the port index, which is a fixed
`uint32_t` on both sides.

P9 (255 ImageData, number `i` being `(i+1) x 1`, then number 255 again; 256
slots) is added and not yet run. It expects `send=ok n=256 eqLast=1` and
`dPrev`/`dLast` both `[object ImageData]|255x1:1020`. This is the case where the
width rule applies: at that reference the ImageData pool holds 255 entries on
both sides, so both use a one-byte index.

P10 (256 ImageData, then the last one again; 257 slots) is added. At that
reference the writer's pool holds 256 entries, so it writes the index as two
bytes, and the reader reads two bytes.

All three were run on the console (log lines 268-309) and all pass:

- P8 (255 ports): `n=3 eq02=1 eq01=0`, three MessagePorts, `portping recv=1`.
- P9 (255 ImageData): `n=256 eqLast=1`, `dPrev`/`dLast` both
  `[object ImageData]|255x1:1020`.
- P10 (256 ImageData): `n=257 eqLast=1`, `dPrev`/`dLast` both
  `[object ImageData]|256x1:1024`.

So the ImageData pool index matches at one byte (255 entries) and at two bytes
(256 entries), and the port pool matches at 255 entries. No error, no timeout,
no crash. The 65536-entry branch of the width rule is still untested.

## Chain map

| Stage | State |
|---|---|
| 1. WebKit entry (userland R/W) | **Blocked** — no 14.05 primitive exists in these folders. See `WEBKIT_1405_SOURCE_DIFF.md`: Sony's own 14.05 source shows 308 changed files and the fixes for CVE-2026-64784, CVE-2026-20608 and bug 267425, so the 14.04 bugs are closed. 14.05 ships a rebuilt `1400.Neko` WebKit (+239 KB in `PT_LOAD[0]`) with `JSCast.h`, `MarkedVector`, `Vector.h` hardening. The 14.04 ARW harness (`jb_557.js`) does not carry over. |
| 2. Kernel exploit (`/dev/dce` UAF) | **Not ported** — the 14.04 version never reached the fd-table reclaim (`shMag=0` on every run), so there is no working stage to port. The 14.04 bug itself is now confirmed and written down in `dce_ring_race.md`; 14.05 needs a kernel dump to re-derive the addresses. |
| 3. Kernel payload (HEN) | **Built** — `kpayload/kpayload.bin` from ps4-hen `offsets_1405`. |

## Console run of the WebKit probe (2026-12-21)

First run of `webkit_probe_1405.html` on the user's own PS4 (14.05). The
console reached the host only over **HTTPS**; every plain-HTTP address was
refused with "cannot communicate using SSL", and the host log showed a TLS
handshake on the port. The host now serves HTTPS on 443 with the self-signed
cert in `cert/` (`python3 serve.py 443 --tls`).

| Test | Console answer |
|---|---|
| bug 267425 (JSScope leak) | `NO LEAK`, 20,000 loops in 1,521 ms |
| CVE-2026-20608 (seal/freeze) | `NO CRASH`, 20,000 loops in 49 ms, write after freeze allowed |
| CVE-2026-64784 (metadata overflow) | safe check ran; the full 44.7M-call test ended in a **memory error** |

The memory error is consistent with the 14.05 fix, which turns the overflow into
an out-of-memory error. This is **one run, not proof**: the exact error name was
not captured, and a plain out-of-memory fault can also happen on an unfixed
build. Re-run the page to record the error name and message.

Two more attempts at the full test ended the same way: the host log shows
`cve2026_64784 FULL_START` and then nothing. The page died before its own error
handler could report, so the console cannot run that test in the page itself.
The page now runs it in a **worker**, so the page stays alive and reports
`RANGE ERROR`, `MEMORY ERROR` or `WORKER SILENT`.

The worker run on the console gave **`WORKER SILENT`** (`logs/t.log`: `FULL_START
worker=1`, then `WORKER_SILENT`). The page stayed alive; the console killed the
worker for memory before it reached the checked `finalize()`. So this test gives
**no verdict** on 14.05: it cannot separate a fixed build from an unfixed one on
a console. The fix for CVE-2026-64784 is still shown only by the source diff
(`WEBKIT_1405_SOURCE_DIFF.md`), not by a console run.

TypedArray probe (2026-12-21): `typedarray_probe_1405.html` prints
`0x6a09e667` through six paths: `from([value])`, `new Uint32Array([value])`,
`from(Uint32Array)`, `from(iterator)`, `from.call(Int8Array)` and
`from.call({})`. Each result is compared with what its own class gives, so an
`Int8Array` result of 103 counts as correct. The `{}` receiver must throw
`TypeError`. Sony's source has a PlayStation FIXME
that `from()` can truncate to 8 bits. Badge `BUG LIVE` means a `from` path gave
103 (`0x67`) instead of 1779033703 (`0x6a09e667`), and the log names which
paths did.
Both versions ran on the console (14.05):
`typedarray OK from=1779033703 ctor=1779033703`, then
`typedarray OK array=1779033703 ctor=1779033703 ta=1779033703
iter=1779033703 paths=none`. Badge `NO TRUNCATION`. No path truncated.
Six-path version ran on the console (14.05):
`typedarray OK ... recv8=103 recvObj=threw:TypeError wrong=none`. Badge
`NO TRUNCATION`. The per-class rule made the Int8Array result of 103 correct.
So Sony's FIXME example does not reproduce. See `WEBKIT_1405_SOURCE_DIFF.md`.

Repeat run of all pages over HTTPS (2026-12-21) gave the same answers:
`bug267425 NO_LEAK`, `cve2026_20608 NO_CRASH`, `cve2026_64784 SMALL_OK`,
`FULL_START worker=1` then `WORKER_SILENT`, and `typedarray OK ...
wrong=none`. No page crashed the browser and none of the three fixed bugs
showed a live defect.

SharedWorker limit probe (2026-12-21): `sharedworker_probe_1405.html` opens
seven workers on `shared_worker_ping.js`. The 14.05 source limits shared
workers to 5 on PlayStation and checks the count after the worker is made, so
a refused worker still comes back to the page and never answers.

Console result (14.05, one run):

```
probe sharedworker START count=7 fw=14.05
probe sharedworker PARTIAL answered=5/7 opened=7 errs=none fw=14.05
```

Badge `LIMIT HIT`. All 7 constructors returned a worker object with no error,
only 5 answered, and the 2 silent workers raised no error event. This is the
shape the source predicts.

What it proves: on this console a page can hold shared worker objects that
never answer, and gets no error for them. What it does not prove: that the 2
silent workers were refused by that exact limit check (a plain resource cap
would look the same from the page), and that 5 is the number from that code.
It is one run, one page, one script URL. It is a resource-limit defect only:
nothing here reads or writes memory.

Truncation helper probe console run (2026-12-21): `logs/t.log` line 27 reads
`probe truncation MATCH checked=27 wrong=none fw=14.05`, badge `SPEC MATCH`.
No cell mismatched. So on this console NaN, ±Infinity, -0.0, 2^63, 1e30, 2^31,
-2147483649.5 and 1e22 all gave the spec value in `Uint8Array`, `Int32Array`
and `Uint32Array`. A bare `cvttsd2si` would have given -2147483648
(`0x80000000`) for the first five. **Unproven:** that these stores ran through
the new 14.05 helpers, and that this holds for other values.

Truncation helper probe (written 2026-12-21):
`truncation_probe_1405.html` stores each edge value in a fresh `Uint8Array`,
`Int32Array` and `Uint32Array`, and compares the result with the ECMAScript
spec value (27 checks). **Proven from bytes:** the expected values in the page
are the spec values for these inputs, computed with exact Python integers
(`ToInt32`, `ToUint32`, `ToUint8`):

| Value | Int32 | Uint32 | Uint8 |
|---|---|---|---|
| NaN, &plusmn;&infin;, -0, 2^63, 1e30 | 0 | 0 | 0 |
| 2^31 | -2147483648 | 2147483648 | 0 |
| -2147483649.5 | 2147483647 | 2147483647 | 255 |
| 1e22 | -1304428544 | 2990538752 | 0 |

**Unproven:** that a mismatch would come from the new 14.05 helpers. The page
only shows the store result of this browser. A mismatch on an out-of-range
value is the shape `cvttsd2si` gives (`0x80000000`), but the page cannot show
which helper ran. Node (`Uint8Array` stubs, same code) gives `SPEC MATCH`; that
only checks the page logic, not a console.

The value page logic was checked in Node with a DOM stub: normal run gives
`truncation MATCH checked=27 wrong=none fw=14.05` and badge `SPEC MATCH`; with
one expected value changed on purpose it gives `MISMATCH` and names the cell.

New-bug hunt in the same diff (2026-12-21): about 2,000 of the 5,023 changed
`Source/` lines were read in code, and all added lines were searched for raw
memory operations. **No new bug that a page can reach was found.** Three
suspicious places are listed in `WEBKIT_1405_SOURCE_DIFF.md`, each marked as not
proven reachable.

Source pass complete (2026-12-21): the last 16 changed files, 14 in `Source/WTF`
and 2 in `Source/bmalloc`, were read in full from Sony's 14.05 zip. The wrap in
`FetchBodyConsumer::packageFormData()` was traced end to end: it is **not
reachable**, because each boundary search starts at a `\r\n` and a boundary
value can hold no CR or LF. Details and the unproven points are in
`WEBKIT_1405_SOURCE_DIFF.md`. The bmalloc `Heap.cpp` change looks odd but does
nothing: `List::remove` is static. After this pass every changed file under
`Source/` has been read; no page-reachable memory bug was found.

## Decrypted PUP check (2026-12-20)

`D:\PS4UPDATE1.PUP.dec` (326,865,975 B, 35 segments) and
`D:\PS4UPDATE2.PUP.dec` (177,285,775 B, 7 segments) are the 14.05 System PUP
parts. Their sizes add up to 504,151,750 B, which matches the published 14.05
System PUP size minus 1,850 B of stripped padding.

Tools: `tools/pup_list.py` (segment table), `tools/pup_extract.py`
(segment extract), `tools/exfat_ls.py` (list/extract files in the system image),
`tools/self_probe.py` (SELF header + entropy), `tools/wk_pick.py` (pick paths
from a Sony WebKit zip), `tools/elf_probe.py` (plaintext
ELF header and program headers), `tools/slb_probe.py` (SLB2 members).

`pup-out/` keeps only small pieces: `eap_kernel.slb` (1.9 MB),
`coreos.slb` (13 MB), `eula.xml` (1.0 MB) and `fs/` (31 MB). The 369 MB
`system.img` was deleted to keep the folder small. Make it again when needed:

```
python3 tools/pup_extract.py D:/PS4UPDATE1.PUP.dec 30 pup-out/system.img
python3 tools/exfat_ls.py pup-out/system.img --find WebKit
```

| Segment | Contents | State |
|---|---|---|
| 0x06 `system.img` (369 MB) | exFAT image of `/common` — `libSceNKWebKit.sprx`, `libkernel*.sprx`, `.self` files | exFAT structure read, file names plaintext, every file is a normal SELF with an encrypted body |
| 0x07 `eap_kernel.slb` (1.9 MB) | **label not proven from the file** — see below | **encrypted** (entropy 8.000), no readable magic |
| 0x05 `coreos.slb` (13 MB) | `SLB2` with 7 SELF members (`80010001`..`8001000B`); `80010002` is a 10.8 MB x86-64 ELF | `SLB2` magic present, all member bodies encrypted |
| 0x0C `system_ex.img` (355 MB, PUP2) | app image | same wrap as 0x06 |

### What the modules inside really are (2026-12-20)

The `.sprx` files from `system.img` are **not** a second PUP layer. They start
with `4f 15 3d 1d`, which is the SELF magic `0x4F153D1D` — the same number as
the PUP magic, byte-reversed. They are normal retail SELF/SPRX files. Inside
them the ELF header is in the clear at `0x120`:

| File | ELF | Decrypted size from the program headers | Code |
|---|---|---|---|
| `libSceNKWebKit.sprx` | ELF64, x86-64, 9 phdrs | `0x433C5B0` = 70,501,808 B | entropy 8.000 |
| `libkernel.sprx` | ELF64, x86-64 | 449,264 B | entropy 8.000 |

Both sizes match the published 14.05 module sizes in `README.md` of
`ps4-suid-scanner-main` and in `1405_offsets.txt` to the byte, and the WebKit
`PT_LOAD[0]` starts at file offset `0x4000` with `vaddr = 0`, which is the
base the gadget RVAs use. So the files and the layout are right; only the code
bytes are encrypted.

`eap_kernel.slb` has no readable header at all: entropy is 8.000 from the
first byte, and no `SLB2`, `ELF` or SCE magic appears anywhere in it.

`coreos.slb` is a real `SLB2` with 7 SELF members named `80010001` to
`8001000B`. Member `80010002` is a 10,881,698 B ELF64 x86-64 module; the others
are ELF32. Every member body is high entropy.

### Can these be decrypted here?

No. A SELF stores its segments encrypted with keys that come from the console
(the key table in the SCE header is unwrapped by console-only key material).
Nothing in either PUP part, or in the handoff folders, holds that material.
A disassembler cannot help either: the bytes are ciphertext, not code.

So the missing input is a key: the SELF segment key (or a decrypted copy of the
module), and the EAP kernel key for segment 0x07. With either one,
`tools/self_probe.py` shows the exact regions to decrypt.

### Key-material audit (2026-12-20)

Search: every file name with `kernel`, `elf`, `sprx`, `slb`, `key`, `sflash`,
`eap`, `pup`, `dec`, `decrypt`, `1405` or `7z` under `D:\`, `E:\OpenOrbis`,
`D:\handoff-for-dev-2026-12-19`, `D:\jailbreak_dumper_build`,
`D:\jb_exe_test_dump`, `D:\ps4-13xx-research-main` and `D:\tmp`.

| Hit | What it is | Usable? |
|---|---|---|
| `pup-out/eap_kernel.slb` | the encrypted 0x07 blob itself | no |
| `D:\handoff...\research\kernel-14.04.bin.gz` | 14.04 kernel ELF (44 MB) | no — wrong firmware |
| `E:\OpenOrbis\dumps\kernel_1440_mock.bin` | 14.40 **mock** pattern, manifest says `"mock": true` | no — not kernel data |
| `D:\handoff...\ps4-suid-scanner-main\hen.bin`, `freakbob-full\payload*.bin`, `goldhen.bin`, `hen1404.bin` | kernel payload blobs | no — code to run on a patched kernel, no keys |
| `E:\OpenOrbis\tools\authkey-decrypter.exe` | RaGe app licence keys (`RSK1`, signed, not encrypted) | no — different product |
| `E:\OpenOrbis\tools\ps5dt`, `ps5kd` | PS5 dump toolkits; they read a dump, they hold no keys | no |
| `pup-out/fs/*.sprx` | SELF files; their key table is unwrapped by console keys | no |

One real result: `pup_keys.py` shows the PUP metadata table has **27 of 34**
non-zero `key[16]`/`iv[16]` pairs (segment 0x07's row is entry 33).
`key_try.py` tried all 27 of them (AES-128-CBC) on the payload heads of
segments 0x05, 0x06, 0x07 and PUP2 0x04: **no hit on any of the four**. Do not
repeat that test. The `.dec` payloads are already plain, so those keys protect
the pre-decryption form and do not reach the SELF or the SLB.

Segment 0x07 check: `pup_extract.py 34` gives 1,965,568 B with
SHA-256 `48c99597e2b5e66e571021f72d77f81bbbc0bcb71f6e1bdd44ccf729b218fedc`,
which is identical to `pup-out/eap_kernel.slb`.

Missing, and not on this machine:

1. The SELF key material (the per-module key that unwraps the SCE key table).
   Without it the `.sprx` bodies stay ciphertext.
2. The EAP kernel key, or an sflash dump from the console that holds it.
3. A decrypted `1405.7z`. The docs cite it as the source of every verified
   14.05 module size, but the file is not here, and the docs say it has no
   `kernel_1405.elf`.

### Anti-drift guards (2026-12-20)

Three checks run before every payload build (`tools/build_payload.sh` runs them
in order and stops on the first failure). The audit page runs the same two
guard rules, so a WebKit or kernel drift shows in the browser too.

| Tool | Compares | Result on the current files |
|---|---|---|
| `tools/stub_vs_catalog.py` | the 9 gadget values in `offsets_1405_stub.js` with `webkit_gadgets_1405.js` | 10 shared names, 0 different (the 11th is the `wk_MOV_QWORD_PTR_RDI_RAX_RET` alias) |
| `tools/kernel_rva_guard.py` | the 13 kernel RVAs in `offsets_1405.js` with the two kernel tables in `kernel_ref_1405.js` | 13 checked, 0 problems, exit 0 |
| `tools/guard_parity_test.py` | the rule in `guards_1405.js` with the rule in each Python tool, on fake tables | 9 kernel cases + 2 WebKit cases, 0 problems, exit 0 |

Each rule exists twice: in `guards_1405.js` for the page, and in a Python tool
for the build. The parity step feeds the same fake tables to both copies and
fails when they give different verdicts. A known difference was found this way
on 2026-12-20: both copies used `same` for different meanings.

**The parity step needs Node.** If `node` is not on `PATH`, the build prints
`== guard: rule parity SKIPPED -- node not found ...` and continues. On such a
machine the two copies of the rules are not compared, and nothing else reports
that. The other two guards always run.

Where the shared parts live:

| File | Kind | Holds |
|---|---|---|
| `kernel_ref_1405.js` | generated | `KERNEL_1405` and `KERNEL_1404` only (49 + 49 values), from ps4-hen `offsets/1405.c` and `1404.c` |
| `guards_1405.js` | hand-written | `compareKernel` and `compareWebkit`, the rules both sides use |
| `tools/gen_kernel_ref.py` | tool | writes `kernel_ref_1405.js`; run `python3 tools/gen_kernel_ref.py --write` after the `.c` files change |

`tools/kernel_rva_guard.py` re-renders the data file from the two `.c` files on
every run and fails with `STALE` when the file on disk no longer matches. That
stops a hand-edited value from passing.

Kernel guard detail: all 13 match ps4-hen `1405.c`. Nine values are also
identical to 14.04 and stay accepted because `1405.c` lists them: `PRISON0`,
`ROOTVNODE`, `M_TEMP`, `ALLPROC`, `SYSENT`, `XFAST_SYSCALL`, `malloc`, `free`,
`FPU_CTX`. Four moved between firmwares: `memcpy` `0x2BDAC0` -> `0x2BE2B0`,
`memset` `0x1FA870` -> `0x1FB060`, `strlen` `0x36B880` -> `0x36C3B0`,
`proc_rwmem` `0x366CF0` -> `0x367820`.

Verdicts in the kernel rule: `same` (the 14.05 source has this value), `moved`
(no problem, not the 14.04 number), `conflict`, `suspect` and `no-value`.
`conflict`, `suspect` and `no-value` stop the build. A `suspect` is a value with
no 14.05 entry in `1405.c` that equals the 14.04 number: the copied-address
case. The WebKit rule gives `same` or `different` for a name that both tables
hold with a number, and skips a name that either side leaves without one.

Caveat: two tables agreeing is not proof. `1405.c` is itself an unverified
table; the guard catches copies, typos, missing sources and a stale data file,
not a wrong source. The parity step checks that the two copies of a rule agree
with each other; it cannot tell whether the rule itself is right.

### Extraction integrity (2026-12-20)

`tools/pup_check.py` verifies an extraction without Sony's digests. It uses
the zlib Adler-32 that each deflate stream carries, plus the container
structure:

- PUP1: 16 zlib checks, 16 pass, 0 fail. PUP2: 2 checks, 2 pass.
- `0x06 system.img` and `0x0C system_ex.img`: exFAT ok (sector 4096,
  cluster 65536). `0x05 coreos.slb`: `SLB2` ok, 7 members inside the file.
  `0x101 eula.xml`: XML ok.
- **No checksum at all**, PUP1 entries 0, 4, 7, 8, 20-26 and 34 (ids `0xf02`,
  `0x202`, `0xd01`, `0xd02`, `0x4`, `0x23`, `0x26`, `0x27`, `0x2d`, `0x31`,
  `0x32`, `0x7`); PUP2 entries 0 and 4. Segment `0x07` is one of them: it is
  stored, not compressed, so its bytes cannot be checked by any method we have.

**Negative result, do not retry:** `tools/pup_verify.py` compared the SHA-256
of every extracted segment (28 in PUP1, 4 in PUP2) with the metadata rows at
`0x480` / `0x100`. Result: **0 matches**, and no extracted hash appears
anywhere in either file. The rows are also not entry-indexed: row 0 is a fixed
record (`efff0300 00000514...`, the same bytes in both files), there are 34
rows for 35 entries, and rows 2 and 4 are zero in PUP1 but non-zero in PUP2 for
the same payload id. The digests cover the retail payload before decryption.
`pup_verify.py` stays as a diagnostic only.

### Is segment 0x07 `eap_kernel.slb`?

This is **not proven** from the bytes of the file. Segment 0x07 is entry 34
of `PS4UPDATE1.PUP.dec`: id `0x7`, 1,965,568 B, not compressed. Its first bytes
are `5cc9eb12 00000100` and the entropy is 8.000, so it is fully encrypted and
carries no magic that names it.

The name comes from outside the folder: the public PUP segment id table
(SocraticBliss `PS4_Dec_PUP_Info.py`) maps id `0x7` to `eap_kernel.slb`, and
id `0x5` to `coreos.slb`, `0x6` to the system exFAT image, `0xC` to
`system_ex` — which is how the other rows above are named too. The size and
the lack of compression fit an EAP kernel container.

Treat the name as a likely label, not a fact. The bytes only say: a 1.9 MB
encrypted blob with PUP id 7. Only the EAP kernel key can settle it.

If the label is right, the PUP has the 14.05 kernel, but not in a usable form.
No `kernel.elf` exists anywhere in plaintext in either file.

## Blocked on

1. A decrypted retail `kernel_1405.elf` (the `1405.7z` dump does not have it).
   Needed for: kernel base, `sysent[661]` slot RVA, `jmp rsi` gadget RVA,
   `/dev/dce` RVAs, malloc size-class table, UMA zone layout.
2. A working 14.05 WebKit primitive (a hardened-build port of the ARW bug, or a
   new bug). Without it nothing below ring 3 can run on the console.

Do **not** copy the 14.04 kernel addresses onto 14.05. The `ps4-hen` payload
deliberately carries no `SYSENT`/gadget RVAs for the chain, only the HEN patch
table, and the preflight tool in the handoff refuses 14.05 for the same reason.

## Load the payload later

Any loader that takes a raw `.bin` (for example a binloader on port 9021) can
send `kpayload/kpayload.bin`. It needs an already-patched kernel to run.

## Run the host

```
cd 1405-host
python serve.py 9090
```

On the console open `http://<your-pc-ip>:9090/`. Logs go to `logs/t.log` and
the console window.

## Rebuild the payload

```
bash tools/build_payload.sh
```

Needs LLVM clang + lld at `C:\Program Files\LLVM\bin` (already used here), or
the ps4-payload-sdk from Scene-Collective.
