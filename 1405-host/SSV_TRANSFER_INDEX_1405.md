# The 14.04 chain and a clone index claim in 14.05 (2026-12-22)

This note records two things: what the public 14.04 chain really does, and one
mistake found in Sony's 14.05 clone code by reading it.

## 1. The 14.04 chain is public, and its bug is the clone object pool

Public status on 2026-12-22: no public 14.05 jailbreak. The last public chain
is for 14.04 (SaudiDos, `github.com/saudid0s/1404hen`, 16 Dec 2026; the same
bug is listed as "Slopkit blackpool" in ArabPixel/WebKitty). SaudiDos wrote on
15 Dec that "the previous webkit bug has been fully patched", and the press
says Mansour's 14.04 bug was patched in 14.05.

The repo was cloned to `tmp/hunt/1404hen` (4.5 MB) and read:

- `core.js` (43 KB, `slopkit-core-1`) is the WebKit stage. It is a
  structured-clone bug, not a JIT bug:
  - it builds `outerGraph` (length 0x10000, a duplicate reference at index 2)
    and calls `history.replaceState(outerGraph, "")`;
  - `history.state` comes back with a length of 0x50001 and index 2 equal to
    a value it should not be;
  - that value is used as a fake JSCell: the code reads raw cell bytes out of
    it (`readBytes(rwHeader, candidate, 0x30)`), then rewrites a vector pointer
    (`aimCarrier`) to aim at an address.
- `chain_afunix.js` (1.2 MB) is the kernel side: kevent/knote races, driven
  from a server (`serve_1404.py`) over `/cmd`.

So the entry bug is in `SerializedScriptValue` (the code behind `postMessage`
and `history.replaceState`), and the 14.05 changes to that file are the fix.

## 2. What 14.05 changed in SerializedScriptValue

Both zips were downloaded again to `%TEMP%` (14.05 MD5
`938f0577d571f52b5a8fc03e2234ef50`, 13.00-14.04 MD5
`6f2a5b0f16bc944fdd584f6fe6201bc9`; both match the table in
`WEBKIT_1405_SOURCE_DIFF.md`). File diff: 1,099 lines
(`tmp/hunt/ssv.diff`), the file is 5,324 lines before and 5,665 lines after.

The old code kept one `MarkedArgumentBuffer m_gcBuffer` and pushed every object
it made into it, including ones a page cannot reference by index (BigInt,
wasm modules, crypto keys). The new code:

- splits that into `MarkedArgumentBuffer m_objectPool` for the pool only;
- adds `canBeAddedToObjectPool(tag)` and `addToObjectPool<tag>()`, a
  compile-time tag list, so each pool push has a tag;
- adds `validateSerializedResult()`, an assert-only check that the serializer
  and deserializer push the same tags in the same order;
- checks BigInt length with `checkedProduct`.

This is what closes the 14.04 bug: an `ObjectReferenceTag` index can now only
reach an entry that the deserializer really put in the pool.

## 3. The claim (DISPROVED 2026-12-22): a transfer list shifts pool indexes

**Result first.** The console ran cases A and B (and later all four) on
14.05. Case B, the one with a transferred ArrayBuffer, came back the same as
the control:

```
probe ssv case=A-control-3 transfer=0 eq01=0 eq02=1 eq12=0 t0=obj:X t1=obj:Y t2=obj:X fw=14.05
probe ssv case=B-transfer-3 transfer=1 eq01=0 eq02=1 eq12=0 t0=obj:X t1=obj:Y t2=obj:X fw=14.05
probe ssv case=C-control-2 transfer=0 eq01=1 eq02=0 eq12=0 t0=obj:X t1=obj:X t2=undefined:undefined fw=14.05
probe ssv case=D-transfer-2 transfer=1 eq01=1 eq02=0 eq12=0 t0=obj:X t1=obj:X t2=undefined:undefined fw=14.05
```

`eq02=1` in B means `msg[2]` is the same object as `msg[0]`. The transfer list
did not move the index. D is also equal to C. The claim below is wrong.

**Why the source reading was wrong.** Line 1080 does not pass
`m_objectPoolMap`. It calls `fillTransferMap(arrayBuffers,
m_transferredArrayBuffers)`, which fills a **separate** map. The object pool map
is touched only by `addToObjectPool()` (line 1169). So the two sides count the
same entries and no index moves. The rest of this section is kept as the wrong
reading, with the bad rows marked.

The wrong reading was:

Read from Sony's 14.05 file
(`Source/WebCore/bindings/js/SerializedScriptValue.cpp`, extracted to
`tmp/hunt/wk1405/...`):

| Line | What the code does |
|---|---|
| ~~1080~~ | **wrong**: `fillTransferMap(arrayBuffers, m_transferredArrayBuffers)` fills the transfer map, not `m_objectPoolMap` |
| 1169 | `addToObjectPool()` adds each new graph object with index `m_objectPoolMap.size()`; the object pool map holds graph objects only, so indexes are not shifted |
| 4536-4544 | the deserializer reads `ObjectReferenceTag`, gets an index, and returns `m_objectPool.at(*index)` with no check that the index is below `m_objectPool.size()` |
| 4656-4672 | `ArrayBufferTransferTag` returns the buffer wrapper and adds nothing to `m_objectPool` |

The deserializer never puts transferred buffers in `m_objectPool`. So its pool
holds only `k` entries, but the index written is `n + k`:

- when `n + k < pool size`, the wrong object comes back (no crash);
- when `n + k >= pool size`, `at()` reads past the pool. The pool is a
  `MarkedArgumentBuffer` (line 900), whose `at()` is an assert-only check in
  WebKit, so in a release build that read has no guard.

The tag check in `validateSerializedResult()` does not catch this: transferred
buffers are in no tag list, and that validator only runs in assert builds.

### Arithmetic check (Node)

`tmp/ssv_index_check.js` simulates the numbering of both sides for the four
cases of the probe page. All pass:

| Case | Message | Transfer list | Reference written | Pool size on read | Result |
|---|---|---|---|---|---|
| A | `[x, y, x]` | none | 1 | 3 | `msg[2]` is `x` (control) |
| B | `[x, y, x]` | 1 | 2 | 3 | `msg[2]` is `y`, not `x` |
| C | `[x, x]` | none | 1 | 2 | `msg[1]` is `x` (control) |
| D | `[x, x]` | 1 | 2 | 2 | index 2 is out of range |

## 4. Console probe (run 2026-12-22 on 14.05)

`ssv_transfer_probe_1405.html` + `ssv_transfer_probe_1405.js` +
`ssv_echo_1405.html`. Each case sends one message to a fresh same-origin iframe
and the iframe reports what it got. The page logs
`probe ssv case=... eq01=.. eq02=.. eq12=.. t0=.. t1=.. t2=.. fw=14.05`.

The page's JS passes `node --check`; the inline script blocks pass
`tmp/extract_check.py`; both pages answer 200 on the HTTPS host.

**Case D sends a message whose index runs past the pool.** If the claim holds,
the iframe receives a value the engine never made. Page code only compares it
with `===` and reads `.tag` inside `try`, but a garbage JSValue can still crash
the browser. Run A and B first; that alone decides the claim.

## 5. Audit: every other pool index in the file has a check

Searched the whole 14.05 file for an index read and for its bound check:

| Pool read | Line | Guard in front of it |
|---|---|---|
| string constant pool | 3155 | `*index >= m_constantPool.size()` |
| ImageBitmap backing store | 4028 | `index >= m_backingStores.size()` |
| OffscreenCanvas | 4047, 4063 | `index >= m_detachedOffscreenCanvases.size()`, `...m_inMemoryOffscreenCanvases.size()` |
| RTCDataChannel | 4121 | `index >= m_detachedRTCDataChannels.size()` |
| WebCodecs chunk / frame | 4140, 4154 | `index >= m_serializedVideoChunks.size()`, `...m_serializedVideoFrames.size()` |
| ImageData pool | 4408 | `*index >= m_imageDataPool.size()` |
| MessagePort | 4549 | `index >= m_messagePorts.size()` |
| Wasm module / memory | 4569, 4592 | `index >= m_wasmModules->size()`, `index >= m_wasmMemoryHandles->size()` |
| transferred ArrayBuffer | 4659 | `index >= m_arrayBuffers.size()`, and `m_arrayBuffers` is built with `arrayBufferContents->size()` entries (line 2883), so the `m_arrayBufferContents->at(index)` on 4666 is covered too |
| SharedArrayBuffer | 4674 | `index >= m_sharedBuffers->size()` |
| **object pool** | **4544** | **none** |

So line 4544 is the only place in this file where an index reaches a buffer
with no size check.

### Retracted: the index width

An earlier version of this note said the writer and the reader could pick
different widths for the reference index, because the transfer list was counted
on one side only. That is retracted. Both sides count the same list of graph
objects (`m_objectPoolMap` on write, `m_objectPool` on read), and the transfer
map is not part of either. The widths match, and the console result
above shows no moved index.

The missing size check at line 4544 is still a real difference from every other
pool read in the file. But a valid stream cannot reach it: the writer only sends
an index it put in the map, and the reader's pool holds the same entries at that
point. Only a stream from a different writer, or a corrupted one, could reach
it. It is a latent missing check, not a live bug.

## 6. Proven and not proven

Proven from the Sony 14.05 source bytes: the code shapes in the table above; the
old pool type and its replacement; the presence of the assert-only validator.

Proven from arithmetic (`tmp/ssv_index_check.js`): **if** the transfer list were
in `m_objectPoolMap`, an index of 2 would point at `y` on the reader side. The
arithmetic was right about a premise that is false.

Disproved on the console (2026-12-22, `fw=14.05`, log lines in section 3): a
transferred ArrayBuffer does not move the object-pool index. `eq02=1` in case B.

Not proven:

- that the shipped `1400.Neko.ORBIS.Dist` is built from this source (no 14.05
  binary dump here);
- that `MarkedArgumentBuffer::at()` has no bounds check in this build:
  Sony's source drop has no `MarkedArgumentBuffer` file at all (searched the
  14.05 zip name list, 0 hits), so that line is WebKit's usual assert-only
  form, not a byte we read here;
- that anything can reach the missing check at line 4544 from a valid stream
  (section 5 says no).

The console answer ends this line of work. The 14.05 clone bug, if there is one,
is somewhere else.

## 7. Reproduce

```
python3 tmp/wk_slice.py --zip <WebKit-616-1405.zip> --out tmp/hunt/wk1405 "bindings/js/SerializedScriptValue"
python3 tmp/wk_slice.py --zip <WebKit-616-1300.zip> --out tmp/hunt/wk1300 "bindings/js/SerializedScriptValue"
diff -u tmp/hunt/wk1300/.../SerializedScriptValue.cpp tmp/hunt/wk1405/.../SerializedScriptValue.cpp > tmp/hunt/ssv.diff
node tmp/ssv_index_check.js
```

The zips were deleted after use. Only the two changed source files and the diff
stay on disk.

## 8. Next test: the `history.replaceState` path (built 2026-12-22)

The 14.04 chain does not use `postMessage`. `core.js` builds one array, calls
`history.replaceState(outerGraph, "")`, and then reads `history.state` back.
On 14.04 that read went wrong: the code expects length `0x50001`
(`EXPECTED_LENGTH`) and a value at index 2 that it never stored. The 14.04
shape is read from `core.js`:

| Piece | 14.04 value | Source line |
|---|---|---|
| outer array length | `0x10000` (`CONTROL_INDEX + 1`) | `core.js` line 608 |
| filler array | `new Array(0xfffd)`, 1 BigInt then 65532 plain objects | lines 598-605 |
| duplicate reference | index 1 and 2 are the same object | lines 610-611 |
| control value | `-64000` at index `0xffff` | lines 7, 612 |
| read-back length it expects | `0x50001` | line 10 |

So the 14.04 bug shows up as a read-back graph whose length is not the length
that was stored. That is the signature to look for on 14.05.

### The page and the cases

`ssv_replace_probe_1405.html` + `ssv_replace_probe_1405.js`. Each case builds a
graph, stores it with `history.replaceState(graph, "")`, reads `history.state`,
compares fields, then clears the state. It sends one line per case that starts
with `probe ssvr`.

| Case | Graph | Size |
|---|---|---|
| R1-small-4 | filler 1 object, duplicate at 1 and 2, control at 3 | 4 |
| R2-mid-4k | filler 4093 objects, duplicate at 1 and 2, control at 4095 | 4096 |
| R3-mid-4k-bigint | like R2, with one BigInt at the head of the filler | 4096 |
| R4-full-1404-shape | the 14.04 graph exactly | 65536 |

R1-R3 are safe to run. R4 is the real trigger shape and can crash the browser.
The page sends each result before it starts the next case, so a crash in R4
keeps the R1-R3 lines.

### What counts as a real difference

A correct engine gives a full copy: `same=0`, `isArr=1`, `len=expLen`,
`dup=1`, `ctl=1`, and no error, in every case.

A real difference is any one of these:

- `len` is not `expLen` (in R4: any length other than 65536, and in particular
  0x50001, the 14.04 read-back length);
- `dup=0`: index 1 and 2 are no longer the same object;
- `ctl=0` or `ctlVal` is not `number:-64000`: the control slot changed;
- `inner` is not `expLen - 3`;
- `pre=0`: the graph was already wrong before the engine saw it, so the case
  says nothing and must be fixed, not read as a bug;
- `err=store:...`, `err=read:...` or `err=compare:...`;
- the browser dies during R4.

`same=1` is **not** a difference. It means the engine gave back the very same
object, so no clone happened on the read path. If every case reports `same=1`,
the probe proves nothing about the deserializer, and the next step is a read
that does clone (the 14.04 chain shows one exists on that build).

### Checks done here, not on a console

- `node --check` on the page script: pass.
- `tmp/extract_check.py` on the page: `blocks=1 bad=0`.
- `tmp/ssvr_driver_check.js` runs the real page script in a fake DOM against
  three fake engines. A correct copy clone gives `len`, `dup`, `ctl` all right;
  a no-clone engine gives `same=1`; a clone that loses object identity gives
  `dup=0`. All checks pass. This proves the detector sees a difference. It does
  not prove what 14.05 does.
- Both files answer 200 on the HTTPS host on port 443.

### Console result 2026-12-22: correct copy in every case

The console ran the safe button (R1-R3) and then all four cases. Log lines
209-219 in `logs/t.log`:

```
probe ssvr START cases=3 ids=R1-small-4,R2-mid-4k,R3-mid-4k-bigint fw=14.05
probe ssvr case=R1-small-4 expLen=4 pre=1 same=0 isArr=1 len=4 dup=1 dupTag=obj:X ctl=1 ctlVal=number:-64000 inner=1 fw=14.05
probe ssvr case=R2-mid-4k expLen=4096 pre=1 same=0 isArr=1 len=4096 dup=1 dupTag=obj:X ctl=1 ctlVal=number:-64000 inner=4093 fw=14.05
probe ssvr case=R3-mid-4k-bigint expLen=4096 pre=1 same=0 isArr=1 len=4096 dup=1 dupTag=obj:X ctl=1 ctlVal=number:-64000 inner=4093 fw=14.05
probe ssvr DONE cases=3 fw=14.05
probe ssvr START cases=4 ids=R1-small-4,R2-mid-4k,R3-mid-4k-bigint,R4-full-1404-shape fw=14.05
probe ssvr case=R1-small-4 expLen=4 pre=1 same=0 isArr=1 len=4 dup=1 dupTag=obj:X ctl=1 ctlVal=number:-64000 inner=1 fw=14.05
probe ssvr case=R2-mid-4k expLen=4096 pre=1 same=0 isArr=1 len=4096 dup=1 dupTag=obj:X ctl=1 ctlVal=number:-64000 inner=4093 fw=14.05
probe ssvr case=R3-mid-4k-bigint expLen=4096 pre=1 same=0 isArr=1 len=4096 dup=1 dupTag=obj:X ctl=1 ctlVal=number:-64000 inner=4093 fw=14.05
probe ssvr case=R4-full-1404-shape expLen=65536 pre=1 same=0 isArr=1 len=65536 dup=1 dupTag=obj:X ctl=1 ctlVal=number:-64000 inner=65533 fw=14.05
probe ssvr DONE cases=4 fw=14.05
```

Every case is a full copy. R4, the exact 14.04 graph (length 65536, one BigInt,
65532 plain objects, duplicate at 1 and 2, control at `0xffff`), reads back with
length 65536. The 14.04 read came back with `0x50001` (327681). That signature
is absent here, and the browser did not crash.

So the read-back path the 14.04 chain used does not differ on this 14.05 build.
This test clears one path; it does not show that 14.05 has no clone bug.

Proven: the console gives a correct copy on the `history.replaceState` path in
all four cases, including the 14.04 shape. Not proven: that no other clone path
(another message shape, ports, wasm, transfer list, a second page load) differs.

## 9. Next test: the back/forward read (built 2026-12-22)

The engine keeps the serialized state in the history entry. When the page is
restored after a Back or a Forward, that state is read again. This is a second
read of the same clone code, and the stream comes from this build, held in the
history item.

### The files and the loop

`ssv_bfcache_probe_1405.html` + `ssv_bfcache_probe_1405.js`, with
`ssv_away_1405.html` as the far side. One case runs like this:

1. the page builds the graph and stores it with
   `history.replaceState(graph, "", "?run=1&c=<key>")`, so the case id is in
   the address bar and no JS state is needed to know it later;
2. the page goes to `ssv_away_1405.html`, which reports `probe ssvb AWAY c=...`
   and calls `history.back()` after 1.5 s (or when the button is pressed);
3. on the way back the page compares `history.state` with the case shape, sends
   one line, clears the stored state, and starts the next case.

A guard stops one case after 3 round trips (`err=too-many-trips`), so a browser
that fails to restore cannot loop forever.

### The cases

Same four graphs as section 8, so the two tests can be compared line for line:

| Key | Graph | Size |
|---|---|---|
| R1 | filler 1 object, duplicate at 1 and 2, control at 3 | 4 |
| R2 | filler 4093 objects, same duplicate and control layout | 4096 |
| R3 | like R2, one BigInt at the head of the filler | 4096 |
| R4 | the 14.04 graph exactly: 1 BigInt + 65532 objects, control at `0xffff` | 65536 |

R1-R3 are safe. R4 is the full shape. The page sends each line before the next
case starts, so a crash keeps the earlier lines.

### What counts as a real difference

A correct engine gives the stored shape back: `lost=0`, `isArr=1`,
`len=expLen`, `dup=1`, `ctl=1`, `inner=expLen-3`, and no error, in every case.

A real difference is any one of these:

- `len` is not `expLen`; in R4 the 14.04 signature is `327681` (`0x50001`);
- `dup=0`: the two indexes no longer hold the same object;
- `ctl=0`, or `ctlVal` is not `number:-64000`;
- `inner` is not `expLen - 3`;
- `isArr=0`;
- `err=store:...`, `err=read:...`, `err=compare:...`, `err=too-many-trips:...`;
- the browser dies during R4.

Two readings that are **not** a difference:

- `lost=1`: no state came back at all. The browser did not restore the entry,
  so the case says nothing about the reader. That is a limit of the browser, not
  a bug in the clone code.
- `persisted=1`: the page was restored from the page cache. The browser may then
  hand back the very object it stored, which means no clone happened. Compare
  with `persisted=0` lines: only those show a fresh read from a serialized
  state. A `persisted=1` line that is correct is still useful, but it does not
  prove the reader works.

### Checks done here, not on a console

- `node --check` on the page script: pass.
- `tmp/extract_check.py` on both pages: `blocks=1 bad=0` each.
- `tmp/ssvb_driver_check.js` runs the real page script in a fake DOM and calls
  its measure function against five fake results: a correct copy, a copy that
  loses object identity, the 14.04 wrong length, a changed control slot, and no
  state at all. The detector fires on each difference and reports `lost=1` for
  no state. All checks pass.
- All three files answer 200 on the HTTPS host on port 443.

Not run on a console yet. No console line is claimed here.

## 10. Next test: the other clone pools (built 2026-12-22)

The replaceState and back/forward tests both read the object pool
(`m_objectPoolMap` / `m_objectPool`). The 14.05 file has four more pools, each
with its own counter and its own bounds check:

| Object | Reader pool | Guard in the 14.05 file |
|---|---|---|
| MessagePort | `m_messagePorts` | line 4549, `index >= m_messagePorts.size()` |
| ImageData | `m_imageDataPool` | line 4408, `*index >= m_imageDataPool.size()` |
| WebAssembly module / memory | `m_wasmModules`, `m_wasmMemoryHandles` | 4569, 4592, `index >= ...->size()` |
| SharedArrayBuffer | `m_sharedBuffers` | 4674, `index >= m_sharedBuffers->size()` |

These pools are used by `postMessage`, not by `history.replaceState`, so this
test goes back to a message and a receiver iframe.

### The cases

`ssv_pool_probe_1405.html` + `ssv_pool_probe_1405.js`, with
`ssv_pool_echo_1405.html` as the receiver. One message per case.

| Case | Message | Transfer list | What proves the pool held |
|---|---|---|---|
| P0-control-objects | `[x, y, x]` | none | control: `msg[0] === msg[2]` |
| P1-port-one | `[port, x, port]` | the port | same port twice, and a ping through `msg[0]` reaches the other end |
| P2-port-two | `[portB, portA, portB]` | both ports | same port twice while another port sits in the middle slot |
| P3-imagedata | `[a, b, b]` | none | `msg[1] === msg[2]`, and each ImageData keeps its own size (2x2 and 3x1) |
| P4-wasm | `[m, m]` | none | `msg[0] === msg[1]` and both are `[object WebAssembly.Module]` |
| P5-sab | `[s, s]` | none | `msg[0] === msg[1]` and both are a 16-byte SharedArrayBuffer |

P0, P1 and P3 are the safe run. P2, P4 and P5 need more features.

### What counts as a real difference

A correct engine gives `verdict=pass` with `send=ok`, in every case.

A real difference is any one of these, on a case where `send=ok`:

- a duplicate slot is not the same object (`eq02=0` or `eq12=0`);
- in P2, the middle slot holds the same port as the duplicate slots
  (`eq01=1` where 0 is expected);
- a descriptor is wrong: not `[object MessagePort]`, not `[object ImageData]`
  with the size that was sent, not `[object WebAssembly.Module]`, not
  `byteLength=16`;
- the ping never arrives: `pool portping case=... recv=0`;
- the receiver throws while reading a stream the sender produced;
- the browser dies during one of the cases.

Not a difference:

- `unsupported=...`: the page could not build the object (`no-ImageData`,
  `no-WebAssembly`, `no-SharedArrayBuffer`, `no-MessageChannel`), or the engine
  refused the send (`send-refused:DataCloneError`). That is a limit of the
  build, not a wrong clone.
- `send=none`: the case never ran.

### About SharedArrayBuffer

A page cannot use `SharedArrayBuffer` unless it is cross-origin isolated. To
make P5 possible, `serve.py` now sends
`Cross-Origin-Opener-Policy: same-origin` and
`Cross-Origin-Embedder-Policy: require-corp` for paths that contain
`ssv_pool_` only. Every other page keeps the old headers. If the console does
not support these two headers, P5 reports `unsupported` and nothing else
changes.

### Checks done here, not on a console

- `node --check` on the page script: pass.
- `tmp/extract_check.py` on both pages: `blocks=1 bad=0` each.
- `tmp/pool_driver_check.js` feeds the real judge function reports from a
  correct engine and from shifted or broken ones (wrong duplicate, same port in
  the middle slot, wrong ImageData size, wrong buffer size, ping missing, read
  error, timeout, unsupported). Every verdict matches.
- `serve.py` parses; the headers appear on `ssv_pool_*` and not on the other
  pages; all three files answer 200 on the HTTPS host on port 443.

### Console result 2026-12-22: ports and ImageData keep their pools

The console ran the safe button and then all six cases. Log lines 220-235:

```
probe pool case=P0-control-objects kind=objects send=ok n=3 eq01=0 eq02=1 eq12=0 d0=[object Object]|tag=X d1=[object Object]|tag=Y d2=[object Object]|tag=X ping=- verdict=pass fw=14.05
probe pool case=P1-port-one kind=port send=ok n=3 eq01=0 eq02=1 eq12=0 d0=[object MessagePort] d1=[object Object]|tag=X d2=[object MessagePort] ping=ok verdict=pass fw=14.05
probe pool portping case=P1-port-one recv=1 fw=14.05
probe pool case=P3-imagedata kind=imagedata send=ok n=3 eq01=0 eq02=0 eq12=1 d0=[object ImageData]|2x2:16 d1=[object ImageData]|3x1:12 d2=[object ImageData]|3x1:12 ping=- verdict=pass fw=14.05
probe pool case=P2-port-two kind=port send=ok n=3 eq01=0 eq02=1 eq12=0 d0=[object MessagePort] d1=[object MessagePort] d2=[object MessagePort] ping=ok verdict=pass fw=14.05
probe pool portping case=P2-port-two recv=0 fw=14.05
probe pool case=P4-wasm kind=wasm send=none n=- eq01=- eq02=- eq12=- d0=- d1=- d2=- ping=- verdict=n/a unsupported=no-WebAssembly fw=14.05
probe pool case=P5-sab kind=sab send=none n=- eq01=- eq02=- eq12=- d0=- d1=- d2=- ping=- verdict=n/a unsupported=no-SharedArrayBuffer fw=14.05
```

Results:

- P0, P1 and P3 pass. The port case gives the same port in slot 0 and slot 2,
  and the ping reaches the other end (`recv=1`). The two ImageData keep their
  own sizes (2x2:16 and 3x1:12), so the ImageData pool index points at the same
  entry on both sides.
- P2 gives three MessagePorts, `eq02=1` and `eq01=0`, so slot 0 and slot 2 are
  the same port while the middle slot is the other port. The pool index is
  right there too.
- P4 and P5 did not run: this build has no `WebAssembly` and no
  `SharedArrayBuffer` (`unsupported=no-WebAssembly`, `unsupported=no-SharedArrayBuffer`).
  So the wasm and shared-buffer pools cannot be reached from page code here, and
  nothing is claimed about them.

**One mistake in the page, found by the log.** P2 also logged
`portping case=P2-port-two recv=0`. That was not the console: the page listened
for the ping on the wrong port. Slot 0 of the P2 message holds the second port
made, but the page watched the first channel. The far side did send the ping
(`ping=ok`). The watch now uses the right end, and a `Run P2 again (ping fix)`
button runs that case alone. The verdict of P2 did not depend on the ping; the
shape fields above are the evidence for that case.

### P2 re-run after the ping fix (lines 236-239)

The `Run P2 again (ping fix)` button was pressed. The new lines:

```
probe pool START cases=1 ids=P2-port-two fw=14.05
probe pool case=P2-port-two kind=port send=ok n=3 eq01=0 eq02=1 eq12=0 d0=[object MessagePort] d1=[object MessagePort] d2=[object MessagePort] ping=ok verdict=pass fw=14.05
probe pool portping case=P2-port-two recv=1 fw=14.05
probe pool DONE cases=1 fw=14.05
```

`recv=1`. So the earlier `recv=0` was the page watching the wrong channel end,
as written above, and P2 is now fully confirmed: the duplicate slots hold one
port, the middle slot holds the other, and the port is live.

Proven on the console: the object, MessagePort and ImageData pools return the
same entry for a repeated reference on this build. Not proven: the wasm and
shared-buffer pools (the objects do not exist in this build), and any pool
reachable only through a transfer list with more than two entries.

## 11. Added: a three-entry transfer list and an ImageBitmap (2026-12-22)

Two cases were added to the same page: **P6** (three ports in the transfer
list) and **P7** (one ImageBitmap, which is transfer-only). Button:
**Run P6 and P7 (new cases)**.

### P6: three ports

Message `[pC, pA, pB, pC]`, transfer list `[pA, pB, pC]`, where each port comes
from its own `MessageChannel`. The duplicate sits at slot 0 and slot 3, so its
pool index is neither 0 nor the last slot.

Expected fields: `send=ok n=4 eq03=1 eq01=0 eq02=0 eq12=0 eq13=0 eq23=0`, all
four of `d0` to `d3` are `[object MessagePort]`, `ping=ok`, and the log also
gets `probe pool portping case=P6-port-three recv=1`.

Pass proves: with three entries in the transfer list, the port pool numbering
is the same on both sides, and the repeated reference lands on the same port.
A real difference is any of `eq03=0`, any of `eq01/eq02/eq12/eq13/eq23=1`, a
slot that is not a `MessagePort`, `ping` not `ok`, or `recv=0`.

### P7: one ImageBitmap

Message `[bmp, bmp]`, transfer list `[bmp]`, where
`bmp = createImageBitmap(new ImageData(2, 2))`. ImageBitmap travels only in a
transfer list; the reader builds it from `m_backingStores` at the index it
reads (line 4028 has the bound check).

Expected fields: `send=ok n=2 eq01=1`, and both `d0` and `d1` are
`[object ImageBitmap]|2x2`.

Pass proves: the transferred ImageBitmap resolves to the same backing store for
the repeated reference. A real difference is `eq01=0`, a descriptor that is not
an `ImageBitmap`, or a size that is not `2x2` in either slot.

Not a difference: `unsupported=no-createImageBitmap`,
`unsupported=no-ImageData-for-bitmap`, `createImageBitmap-failed:<name>` when
the console cannot make a bitmap, `send-refused:DataCloneError` when it refuses
the transfer, or `send=none`.

### Checks done here

- `node --check` on the page script: pass.
- `tmp/extract_check.py` on both pages: `blocks=1 bad=0` each.
- `tmp/pool_driver_check.js` now also feeds correct and broken reports for P6
  and P7 (wrong duplicate slot, middle slot holding the same port, a slot that
  is not a port, wrong bitmap size, broken duplicate). Every verdict matches.
- All three files answer 200 on the HTTPS host on port 443.

### Console result 2026-12-22: both new cases pass

The console ran the safe button, all eight cases, P2 again, and then P6 and P7.
Log lines 240-267. The two new cases:

```
probe pool case=P6-port-three kind=port send=ok n=4 eq01=0 eq02=0 eq03=1 eq12=0 eq13=0 eq23=0 d0=[object MessagePort] d1=[object MessagePort] d2=[object MessagePort] d3=[object MessagePort] ping=ok verdict=pass fw=14.05
probe pool portping case=P6-port-three recv=1 fw=14.05
probe pool case=P7-imagebitmap kind=imagebitmap send=ok n=2 eq01=1 eq02=0 eq03=0 eq12=0 eq13=0 eq23=1 d0=[object ImageBitmap]|2x2 d1=[object ImageBitmap]|2x2 d2=[object Undefined] d3=[object Undefined] ping=- verdict=pass fw=14.05
```

- P6: four slots, all MessagePort, `eq03=1`, every other pair 0, the ping
  arrives (`recv=1`). With three entries in the transfer list, the port pool
  numbering matches on both sides, and the repeated reference is the same live
  port.
- P7: two slots, `eq01=1`, both `[object ImageBitmap]|2x2`. The transferred
  ImageBitmap resolves to the same backing store for the repeated reference.

Both were run twice (inside the eight-case run and again from the new button)
and gave the same fields.

Two small notes on the log, neither a finding:

- the two unsupported lines arrived as P5 then P4, in the other order than the
  page sent them. Both are `send=none`, so the order does not matter; every line
  carries its own case id.
- `d2`/`d3` read `[object Undefined]` when the message has fewer than four
  slots. That is the page describing a missing slot; the verdict does not use
  it for those cases.

Proven on the console: the object, MessagePort (one, two and three entries in
the transfer list) and ImageData pools, and the ImageBitmap backing-store pool,
all return the same entry for a repeated reference. Not proven: the wasm and
shared-buffer pools, because this build has neither object.

## 12. Added: 255 ports in one transfer list (2026-12-22)

Case **P8-port-255**, button **Run P8 (255 ports)**. The page makes 255
`MessageChannel` objects, puts all 255 `port2` ends in the transfer list, and
sends `[p254, p0, p254]`.

### The exact expected fields

`send=ok n=3 eq02=1 eq01=0 eq12=0`, all three of `d0`, `d1`, `d2` are
`[object MessagePort]`, `ping=ok`, and the log gets a second line
`probe pool portping case=P8-port-255 recv=1`.

The duplicate is the last port made, so its pool index is **254**: the highest
index that fits in one byte, inside a pool of exactly 255 entries.

What proves the numbering still matches: `eq02=1` (slot 0 and slot 2 are the
same port), `eq01=0` (slot 1 is the other port, not the duplicate), and the
ping arrives on that port's other end (`recv=1`). A real difference is
`eq02=0`, `eq01=1`, a slot that is not a `MessagePort`, `ping` not `ok`,
`recv=0`, or `unsupported=send-refused:DataCloneError` when the browser refuses
255 ports.

### A correction about the index width

The width rule at 255 is real, but it is not in the port path. In the 14.05
file:

- `writeConstantPoolIndex` (line 2090) writes 1 byte when the pool size is
  `<= 0xFF`, 2 bytes at `<= 0xFFFF`, else 4 bytes. `readConstantPoolIndex`
  (line 3070) reads with the same rule.
- That rule is used for the **object pool** (line 2085), the **string pool**
  (line 2077) and the **ImageData pool** (line 2082).
- A **MessagePort** index is a plain `uint32_t` on both sides (writer comment
  at line 733, reader at line 4547). Its size never changes with the pool.

So P8 tests the port pool at its one-byte limit and an index of 254, but a
wrong width cannot reach the port index. The width rule could only matter for a
pool that uses `writeConstantPoolIndex`, above all the object pool (already
tested up to 65536 entries) and the ImageData pool (not tested at 255 or more
entries).

### Checks done here

- `node --check`: pass. `tmp/extract_check.py`: `blocks=1 bad=0`.
- `tmp/pool_driver_check.js` feeds correct and broken reports for P8 (broken
duplicate, slot 2 not a port, missing ping). Every verdict matches; 31 checks
  pass.
- The page answers 200 on the HTTPS host on port 443.

Run on the console. Result in section 15.

## 13. Added: 255 ImageData in one message (2026-12-22)

Case **P9-imagedata-255**, button **Run P9 (255 ImageData)**. This is the pool
where the width rule really lands: the ImageData index goes through
`writeImageDataIndex` (line 2080), then `writeConstantPoolIndex` (line 2090),
which writes 1 byte when the pool is `<= 0xFF`, 2 bytes at `<= 0xFFFF`, else 4
bytes. The reader uses the same rule in `readConstantPoolIndex` (line 3070).

### The message

The page makes 255 ImageData objects, number `i` being `(i + 1) x 1`, so every
entry has a different byte length (`(i+1) x 4`). The message is
the 255 objects in order, then number 255 again: 256 slots in all. ImageData 255
is `255 x 1`, so its data is 1020 bytes.

When the writer meets the last reference, its ImageData pool holds exactly 255
entries, so it writes index 254 as one byte. When the reader meets that
reference, its pool also holds 255 entries, so it reads one byte. That is the
boundary case of the rule.

### The exact expected fields

```
send=ok n=256 eqLast=1 dPrev=[object ImageData]|255x1:1020 dLast=[object ImageData]|255x1:1020
```

`d0` to `d3` also appear in the line (the first four entries: `1x1:4`, `2x1:8`,
`3x1:12`, `4x1:16`), and the `eq01`..`eq23` fields describe those first four
slots. The verdict does not use them.

### What proves the numbering matches

- `n=256`: every slot came back.
- `eqLast=1`: slot 255 is the same object as slot 254, so the repeated
  reference was read from the pool and not built again.
- `dLast` and `dPrev` are both `255x1:1020`: the entry the index points at is
  the object that was stored, not its neighbour (`254x1:1016`).

A real difference is any of these: `n` not 256, `eqLast=0`, a last descriptor
that is not `ImageData`, a last size other than `255x1:1020`, an error on send
or read, `err=timeout` (the case allows 20 s), or a browser crash.

What this case does not cover: crossing from 255 to 256 entries. That is the
step where the writer would switch to 2 bytes; 255 only sits at the last
one-byte value. A 256-entry case would be the next step if wanted.

### Checks done here

- `node --check`: pass. `tmp/extract_check.py` on both pages: `blocks=1 bad=0`.
- `tmp/pool_driver_check.js` feeds correct and broken P9 reports (neighbour
  size, broken duplicate, slot that is not ImageData). Every verdict matches;
  35 checks pass.
- The page answers 200 on the HTTPS host on port 443.

Run on the console. Result in section 15.

## 14. Added: 256 ImageData, the one-byte to two-byte crossing (2026-12-22)

Case **P10-imagedata-256**, button **Run P10 (256 ImageData)**. This is the step
P9 does not cover: here the writer's ImageData pool is 256 entries when it
writes the repeated reference, so `writeConstantPoolIndex` takes the second
branch (`pool size > 0xFF`) and writes the index as two bytes. The reader's
pool also holds 256 entries at that point, so it reads two bytes.

### The message

256 ImageData objects, number `i` being `(i + 1) x 1`, then number 256 again:
257 slots. ImageData 256 is `256 x 1`, so its data is 1024 bytes.

### The exact expected fields

```
send=ok n=257 eqLast=1 dPrev=[object ImageData]|256x1:1024 dLast=[object ImageData]|256x1:1024
```

`d0` to `d3` also appear in the line (the first four entries: `1x1:4`, `2x1:8`,
`3x1:12`, `4x1:16`), and `eq01`..`eq23` describe those first four slots. The
verdict does not use them.

### What proves the numbering still matches

- `n=257`: every slot came back, so the reader consumed the two-byte index at
the right place. A width mismatch would shift every following byte, so the
rest of the message would not parse.
- `eqLast=1`: slot 256 is the same object as slot 255, so the reference was read
from the pool.
- Both last descriptors are `256x1:1024`: the index points at object 256, not
at its neighbour (`255x1:1020`).

A real difference is any of these: `n` not 257, `eqLast=0`, a last slot that is
not ImageData, a last size other than `256x1:1024`, an error on send or read,
`err=timeout` (this case allows 30 s), or a browser crash.

### What P9 and P10 do not cover

The width rule has three branches, and these two cases only touch the first two
boundaries from the low side: 255 (one byte) and 256 (two bytes). The step at
65536 entries is not tested; that message would be far larger than anything
this page sends.

### Checks done here

- `node --check`: pass. `tmp/extract_check.py` on the page: `blocks=1 bad=0`.
- `tmp/pool_driver_check.js` feeds correct and broken P10 reports (neighbour
size, broken duplicate, one slot missing). Every verdict matches; 39 checks
pass in all.
- The page answers 200 on the HTTPS host on port 443.

Run on the console. Result in section 15.

## 15. Console result 2026-12-22: P8, P9 and P10 all pass

The console ran the safe button, all eleven cases, and then each new case on
its own. Log lines 268-309. The three last cases:

```
probe pool case=P8-port-255 kind=port send=ok n=3 eq01=0 eq02=1 eq03=0 eq12=0 eq13=0 eq23=0 d0=[object MessagePort] d1=[object MessagePort] d2=[object MessagePort] d3=[object Undefined] dPrev=[object MessagePort] dLast=[object MessagePort] eqLast=0 ping=ok verdict=pass fw=14.05
probe pool portping case=P8-port-255 recv=1 fw=14.05
probe pool case=P9-imagedata-255 kind=imagedata-many send=ok n=256 eq01=0 eq02=0 eq03=0 eq12=0 eq13=0 eq23=0 d0=[object ImageData]|1x1:4 d1=[object ImageData]|2x1:8 d2=[object ImageData]|3x1:12 d3=[object ImageData]|4x1:16 dPrev=[object ImageData]|255x1:1020 dLast=[object ImageData]|255x1:1020 eqLast=1 ping=- verdict=pass fw=14.05
probe pool case=P10-imagedata-256 kind=imagedata-many send=ok n=257 eq01=0 eq02=0 eq03=0 eq12=0 eq13=0 eq23=0 d0=[object ImageData]|1x1:4 d1=[object ImageData]|2x1:8 d2=[object ImageData]|3x1:12 d3=[object ImageData]|4x1:16 dPrev=[object ImageData]|256x1:1024 dLast=[object ImageData]|256x1:1024 eqLast=1 ping=- verdict=pass fw=14.05
```

- P8: 255 ports in the transfer list, the duplicate port at pool index 254.
  `eq02=1`, `eq01=0`, three MessagePorts, and the ping arrives (`recv=1`). The
  port pool numbering matches at its one-byte limit.
- P9: 255 ImageData, then the last one again. `n=256`, `eqLast=1`, both last
  slots `255x1:1020`. At that reference both sides hold 255 entries and use a
  one-byte index. The first four slots came back as `1x1:4`, `2x1:8`, `3x1:12`,
  `4x1:16`, so the bodies are in the right order.
- P10: 256 ImageData, then the last one again. `n=257`, `eqLast=1`, both last
  slots `256x1:1024`. At that reference the writer crossed to a two-byte index
  and the reader read two bytes. If the widths had differed, every byte after
  the index would shift and the message would not parse; it parsed, and the
  last slot is object 256, not its neighbour.

No error, no timeout and no crash on any case.

Proven on the console: the ImageData pool index is consistent at 255 entries
(one byte) and at 256 entries (two bytes), and the MessagePort pool numbering
is consistent with 255 entries. Not proven: the 65536-entry branch of the width
rule, and the wasm and shared-buffer pools, which this build does not have.
