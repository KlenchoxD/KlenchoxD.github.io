# 14.05 WebKit source diff (2026-12-21)

This note records a diff between Sony's own WebKit source releases. It answers
one question: did Sony change the WebKit code between 14.04 and 14.05, and
which known bugs did it fix?

**Short answer:** yes, 14.05 ships a large WebKit security update. The known
public WebKit bugs that the 14.04 chain uses are fixed in it. The diff shows
which bugs are closed. It does not show a new bug.

## Inputs

Sony publishes the source at
<https://www.playstation.com/en-us/oss/ps4/webkit>. Two pairs matter:

| File | Firmware | Size | MD5 |
|---|---|---|---|
| `WebKit-601-1300.zip` | 13.00 - 14.04 | 829,119,263 B | `4b9834f9b7f62162077b84b7b66ca999` |
| `WebKit-601-1405.zip` | 14.05 | 829,119,263 B | `e8f278e7c2454de5c67d79f00817cce0` |
| `WebKit-616-1300.zip` | 13.00 - 14.04 | 1,624,035,343 B | `6f2a5b0f16bc944fdd584f6fe6201bc9` |
| `WebKit-616-1405.zip` | 14.05 | 1,624,195,002 B | `938f0577d571f52b5a8fc03e2234ef50` |

`601` and `616` are two source drops of the same engine. `601` is identical in
both releases: 183,721 files, 0 changed, only the release label file differs.
All real changes are in `616`.

## Result for 616

- old (13.00-14.04): 394,871 files
- new (14.05): 395,031 files
- **added 169, removed 9, changed 308**

| Folder | Changed files |
|---|---|
| `Source/WebCore` | 112 |
| `Source/WebKit` | 69 |
| `Source/JavaScriptCore` | 60 |
| `Source/WTF` | 14 |
| `Source/bmalloc` | 2 |

694 diff hunks in total, 516 KB of unified diff.

## Security fixes in 14.05, with public references

These are the changes that matter for an exploit chain. Each is matched to the
public WebKit commit or CVE by the test name and the code shape.

| Area | Change in 14.05 | Public reference |
|---|---|---|
| JSC bytecode metadata | `UnlinkedMetadataTable::finalize()` now uses `CheckedUint32` and returns `bool`; overflow becomes an OOM error | Bug 317632, CVE-2026-64784, commit `97df94e` (Aug 2026). New test `unlinked-metadata-table-finalize-overflow.js` |
| JSC Proxy `this` leak | `ProxyHelpers.js` passes `@toThis(receiver)`; new `toThis` bytecode intrinsic, `NodesCodegen` and DFG changes | Bug 267425 / rdar 120777816, commit `ceb7e89`. New test `regress-120777816.js` |
| JSC private fields | seal/freeze no longer sets attributes on private field entries | CVE-2026-20608, commit `672cdd3`. New test `private-names-seal-freeze.js` |
| JSC regexp (Yarr) | `maxCapturesCount` limit (`TooManyCaptures`), `FrameTooLarge`, `CheckedUint32` in `YarrPattern` offset math, lookbehind forward-reference pop fix | 6 new regexp stress tests (`regexp-*-heavy`, `regexp-deep-nested`) |
| WTF `HashTable` | `computeBestTableSize` and `rehash` use `Checked<unsigned>` | no CVE found; overflow hardening |
| JSC API | `MarkedJSValueRefArray` deleted, `MarkedVector` used instead; `Heap` no longer walks that array | no CVE found |
| WebCore canvas | `CanvasRenderingContext2DBase::FontProxy` is now `RefCounted`; state stack clones; font kept alive because font loading runs script | new tests `canvas2d-measuretext-uaf`, `canvas-getContext-reentrant` |
| WebCore bindings | `SerializedScriptValue` (postMessage path) largely rewritten: templated `addToObjectPool<tag>`, `canBeAddedToObjectPool` asserts, tag-name tracing | no CVE found; large refactor, ~80 hunks |
| Image decoders | APNG frame count / hidden frame, GIF frame outside logical screen, BMP RLE24 absolute run, PNG decoder bounds | new crash tests under `LayoutTests/fast/images` |
| CSS parser | `classifyBlock` rewritten for nested brace blocks and variables; selector/transform parsing crashes | new crash tests under `LayoutTests/fast/css` |
| Misc crash fixes | fragment directive parser, fullscreen manager, custom elements reparenting, frameset grid, XML parser, `Document` destruction during event firing | new `-crash` layout tests |

The 14.04 chain used Slopkit (four JSC/WebCore bugs). PS4 Dev Wiki says the
14.04 chain is "maybe same as Slopkit 13.52", and marks it **Maybe** patched
since 14.05. This diff is consistent with that: 14.05 contains a large batch of
JavaScriptCore and WebCore fixes, and the 601 source drop is untouched.

## What this does and does not prove

- Proves: Sony's 14.05 WebKit source is not the 14.04 source. 308 source files
  changed, and the 169 new tests include the regression tests of at least three
  known security bugs.
- Does not prove: that a given 14.04 primitive fails on 14.05. The console runs
  a compiled `1400.Neko.ORBIS.Dist` module, and the SELF body is still
  encrypted here, so the built binary cannot be checked byte for byte.
- Does not prove: that a new bug exists. A source diff shows what Sony touched,
  not what Sony got wrong. The changed hunks are the places to read for a new
  mistake, and that is separate work.

## Other public work on the same question

- `pastawithpesto/PS5-14.10-Jailbreak-Research` has a write-up of the same
  metadata overflow (bug 317632). Status there: **BLOCKED** — the 4.29 GB
  forward write crashes the process.
- `ZigZagBoi1/V14.00-v14.23-Research` has per-CVE WebKit probes for PS4/PS5,
  including `p671-private-fields-seal-freeze.html` for CVE-2026-20608. It uses
  the same method as this diff: read the fix, then test the console.

## Hunt for a new mistake in the 14.05 changes (2026-12-21)

A diff shows what Sony touched. This section records the separate work: reading
the changed code for a new mistake that a web page can reach.

Method: the two 616 zips were downloaded again, both MD5s matched the table
above, the 308 changed files were extracted, and per-file diffs were made.
About 2,000 of the 5,023 changed lines in `Source/` were read in code, chosen
for reachability from a page: JSC runtime and bytecode metadata, the
`postMessage` serializer, CSS variable parsing, canvas text and font fallback,
image decoders, fetch multipart parsing, the PlayStation focus and input paths,
the accelerated surface. All added lines were also searched for `memcpy`,
`memmove`, `malloc`, `realloc` and `reinterpret_cast`.

**Result: no new memory-safety bug was found that a page can reach.** That is
an outcome of a partial review, not a claim of safety.

What the bytes do prove, file by file:

| Change | What the new text does |
|---|---|
| `UnlinkedMetadataTable::finalize()` | returns `bool`, uses `CheckedUint32`, frees the buffer and reports failure on overflow |
| `YarrPattern::setupDisjunctionOffsets` | takes `CheckedUint32`, returns `FrameTooLarge` after each add |
| `PNGImageDecoder` | `cMaxFrameCount` = (1<<18)-1, rejects a count before storing it; frame rows go through an interlace buffer that is cleared per frame; `pcTL` bounds use `uint64_t` |
| `BMPImageReader` | RLE absolute run reads from the run start, not the canvas column; `paddedNumBytes` check unchanged |
| `CanvasRenderingContext2DBase` | `FontProxy` is `RefCounted`, state stack gets a clone, text measurement keeps a `RefPtr` |
| `FontCascadeFonts` | fallback range and glyph page entries are built locally, then inserted, because font loading can re-enter |
| `CSSVariableParser` | brace-block classification rewritten with an explicit stack; width rules tightened |
| `SerializedScriptValue` | object pool and tag list unified, `addToObjectPool<Tag>()` on both sides, `CheckedUint32` for BigInt length |

Places that look suspicious, with why each one is **not** proven:

1. `FetchBodyConsumer::packageFormData()`: `nextBoundary - currentBoundary -
   boundaryLength - strlen("\r\n")` is unsigned. If the boundary matched inside
   the CRLF the code accepts just before it, the length wraps to about 2^64 and
   `memmem()` reads out of bounds. That needs a CR or CRLF inside the boundary
   string. Header values and `Blob` type reject CR/LF, and I found no page path
   that puts one there. Not reachable in my reading; not tested on a console.
2. `FocusControllerPlayStation::nextEditableElement()`:
   `element->document().page()->focusController()` has no null check for
   `page()`. A detached element would fault. I did not find a page that keeps a
   detached element as the current focus while the OSK opens.
3. `WebPagePlayStation::searchValidAXObject()`: keeps raw `AXCoreObject*` in a
   `Vector` while it calls `elementRect()` on them. No ref is held. It only runs
   when accessibility is on.

### Full read of `Source/` (same day, second pass)

The rest of the changes were read too: all 60 JavaScriptCore files, all 112
WebCore files, all 69 WebKit files, and 3 of the 14 WTF files (`MathExtras.h`,
`URL.cpp`, `HashTable.h`). Not read: the 11 other WTF files, the 2 bmalloc
files, and about 120 lines of WebKit plumbing (`WebProcessProxy.h`).

**Result: still no new memory-safety bug that a page can reach.**

Findings, all proven from the source text:

- The rest of JavaScriptCore is the same hardening as before: every
  `static_cast<int32_t>(double)` is replaced by `truncateDoubleToInt32()` /
  `tryConvertToStrictInt32()` (`JSCJSValueInlines.h`, `Lexer.cpp`,
  `NumberPrototype.cpp`, `DFGOperations.cpp`, `CommonSlowPaths.cpp`), the
  `toThis` bytecode takes a source register (`BytecodeGenerator.cpp`,
  `DFGByteCodeParser.cpp`), `String.prototype.normalize()` rejects strings of
  2^30 chars, and `SharedWorker` and `HashTable` grew checked math.
- New upstream security fixes in 14.05, which 14.04 did not have:
  `WebPageProxy` refuses to turn a `data:` URL *response* into a download
  unless the API client asked for it, and does not load `javascript:` URLs
  during `createNewPage`; `CSSStyleSheet::insertRule/deleteRule` check
  `canAccessRules()`; `LocalFrame` focus needs transient activation.
- `JSTypedArrayViewPrototype.cpp`, PlayStation only, has a FIXME from Sony:
  the receiver holds the constructor, and "the fast path can still produce a
  typed array with the wrong element type (e.g. Uint32Array.from([0x6a09e667])
  is truncated to 8 bits)".
- `SharedWorker.cpp`, PlayStation only, limits shared workers to 5, but checks
  `allSharedWorkers().size() > 5` *after* creating the worker, and the set is
  global, not per origin. The refused worker returns to the page with no
  connection.

Why the TypedArray FIXME is not a proven type confusion: `genericTypedArrayViewPrivateFuncFromFast`
creates the result with `ViewClass::createUninitialized(...)` for the class it
was dispatched on, and copies through `setFromTypedArray()` with element
conversions. The class of the object always matches its storage in this code.
So a wrong value is a data bug. A mismatch would need another path, and none
was found.

What none of this proves: that the compiled `1400.Neko.ORBIS.Dist` matches this
source. Its SELF body is still encrypted here.

## TypedArray check on the console (2026-12-21)

Page `typedarray_probe_1405.html` on the host, loaded over HTTPS on a PS4
14.05. It sends 1779033703 (`0x6a09e667`) through six `Uint32Array.from` paths.
Each result must equal what its own class gives for that number.

Console answer, copied from `logs/t.log`:

```
probe typedarray START six=1 fw=14.05
probe typedarray OK array=1779033703 ctor=1779033703 ta=1779033703
      iter=1779033703 recv8=103 recvObj=threw:TypeError
      expected=1779033703 truncated=103 wrong=none fw=14.05
```

| Path | Result | Correct? |
|---|---|---|
| `from([value])` | 1779033703, `Uint32Array` | yes |
| `new Uint32Array([value])` | 1779033703, `Uint32Array` | yes |
| `from(Uint32Array)` | 1779033703, `Uint32Array` | yes |
| `from(iterator)` | 1779033703, `Uint32Array` | yes |
| `from.call(Int8Array, [value])` | 103, `Int8Array` | yes, an 8-bit element holds only the low byte |
| `from.call({}, [value])` | `TypeError` | yes, `{}` is not a constructor |

Badge: **NO TRUNCATION**. `wrong=none`.

**Proven by the run:** on this console, with this input, no path shows the
wrong element type or the 8-bit value inside a `Uint32Array`. Sony's example
`Uint32Array.from([0x6a09e667])` gives 1779033703, not 103.

**Not proven by the run:**

- The log holds values only. It cannot say whether the C++ fast path ran at
  all. A slow path that is correct shows the same values.
- One input value, one element, one tier. Not tested: long sources, other
  element classes, a typed array subclass as receiver, a `from` call inside a
  worker, or a hot loop that reaches the optimizing tier.
- It says nothing about the compiled binary beyond what it did in these calls.

**What the FIXME lead looks like now:** weak. Either Sony fixed it before
14.05 and left the comment, or the wrong type needs conditions this test does
not make. It stays a data bug in any case: a wrong number in a correctly typed
array gives a page nothing to corrupt. It is not a memory-safety lead, and it
is no longer worth more console time unless a cheap variant (long source,
subclass receiver) is wanted.

## Is the FetchBodyConsumer::packageFormData() wrap reachable? (2026-12-21)

The code under test, 14.05, `Source/WebCore/Modules/fetch/FetchBodyConsumer.cpp`:

```cpp
const uint8_t* nextBoundary = memmem(data, dataStart + length - data, boundary.data(), boundaryLength);
while (nextBoundary) {
    parseMultipartPart(currentBoundary + boundaryLength,
        nextBoundary - currentBoundary - boundaryLength - strlen("\r\n"), form.get());
```

The third argument is a signed pointer distance, and `parseMultipartPart` takes a
`size_t`. If the last argument came out at -1 or -2, it would become a near
2^64 length, and `memmem(part, partLength, "\r\n\r\n", 4)` would read far past
the buffer.

**Result: not reachable through this code as written.** Reason, each step read
from the 14.05 bytes:

1. The wrap needs the next boundary to start 1 or 2 bytes after
   `currentBoundary + boundaryLength`.
2. Each `memmem` search starts at `data`, and before every search the code
   skips tabs and spaces and then requires `data[0..1] == "\r\n"`
   (`std::memcmp(data, "\r\n", 2)`); if that fails it returns `nullptr`.
3. So a match at `data + 0` would need a boundary that starts with `\r`, and a
   match at `data + 1` would need one that starts with `\n`.
4. The boundary value only reaches the code when every code point passes
   `isHTTPQuotedStringTokenCodePoint` (TAB, 0x20-0x7E, 0x80-0xFF) and every
   parameter name passes `isValidHTTPToken`. CR (0x0D) and LF (0x0A) pass
   neither test.
5. The smallest possible match offset is therefore `data + 2`, which gives
   `partLength == 0`. 0 is not a wrap, and `memmem(part, 0, ...)` reads nothing.

So `partLength >= 0` on every path. A response header cannot carry a raw CR or
LF in the value, and a `Blob` type is normalised to 0x20-0x7E, so a page or a
host cannot get CR/LF into the boundary by another route that the code reads.

Not proven: that the console binary is built from exactly this file (no 14.05
dump to compare), and that no PlayStation-only patch changes the code before or
after it.

Two related signedness places, checked and found harmless: `header.find("\r\n")`
can return `notFound`, so `contentDispositionEnd - contentDispositionParametersBegin`
and `contentTypeEnd - contentTypeBegin - prefix` can wrap to a huge unsigned
value. Both feed `String::substring` / `StringView::substring(unsigned, unsigned)`,
which return empty when `start >= length()` and clamp the length otherwise
(`WTF/wtf/text/StringView.h`, read in 14.05). Worst case is a wrong parse of the
header, not an out-of-bounds read.

One small thing seen but not a bug: `FetchBodyOwner::formData()` calls
`packageFormData(context, contentType(), nullptr, 0)` for a null body, so
`memmem(nullptr, 0, ...)` runs when the content type is multipart. Reached by
`new Response(null, { headers: { 'content-type': 'multipart/form-data; boundary=x' } }).formData()`.
libc returns null for a zero-length haystack, so the promise just rejects with
`TypeError`. Only a sanitiser build would flag the null pointer. Not seen on the
console; reasoned from the source.

## WTF and bmalloc pass complete (2026-12-21)

Both trees were diffed again from Sony's own zips (14.05 MD5
`938f0577d571f52b5a8fc03e2234ef50`, 13.00 zip re-downloaded for the old side).
**16 files changed: 14 in `Source/WTF`, 2 in `Source/bmalloc`.** The earlier
count of 13 was wrong (14 WTF files changed, 3 of them had been read).
All 16 diffs are now read in full. The zips were deleted after use.

| File | Change | Memory-safety verdict |
|---|---|---|
| `wtf/HashTable.h` | `metadataSize` becomes `max(4*sizeof(unsigned), alignof(ValueType))`; `metadataSize` no longer constexpr; `computeBestTableSize` and `rehash` now use `Checked<unsigned>` | The CVE-2026-64784 fix. `Checked` overflow now asserts instead of wrapping, so a forced overflow gives a crash, not a bad index. Not a new read or write. |
| `wtf/Vector.h` | `grow()` split into `growImpl<FailureAction>`; new `tryGrow`; `RELEASE_ASSERT_WITH_SECURITY_IMPLICATION(size >= m_size)`; `LIFETIME_BOUND` on `span()`; new `mutableSpan()` | Hardening. The new assert turns a violated precondition into a crash. No new access path. |
| `wtf/CheckedPtr.h`, `wtf/CheckedRef.h` | implicit `operator!` and the const overloads replaced by one `explicit operator bool` and const-only `get()`/`ptr()` | Compile-time only. A caller that relied on the old implicit conversion would not build. |
| `wtf/Compiler.h` | adds `COMPILER_HAS_CPP_ATTRIBUTE` and `LIFETIME_BOUND` | Attribute only, no code change. |
| `wtf/MathExtras.h` | adds `truncateFloat/DoubleToInt32/64/Uint32/64`, `tryConvertToStrictInt32`, `canBeInt32` | New double-to-int helpers. The x86-64 path uses inline `cvttsd2si`. Values out of range are documented as unspecified, so a wrong number is possible, but the helpers do no memory access. Related to the `TypedArray.from` FIXME in shape, not in reach. |
| `wtf/Platform.h` | `U_SHOW_CPLUSPLUS_HEADER_API 0` | ICU build setting. |
| `wtf/PlatformHave.h` | `HAVE_MISSING_STD_FILESYSTEM_PATH_CONSTRUCTOR` made overridable; `HAVE_FJCVTZS_INSTRUCTION` and `HAVE_LSE_INSTRUCTION` gated on the macro value | Build selection only. |
| `wtf/Seconds.h`, `wtf/text/ASCIILiteral.h`, `wtf/text/WTFString.h` | literal-operator spacing fixed (`operator""_s`); `_str` hidden from Swift | Spelling only. |
| `wtf/URL.cpp` | blocked-port list matches the Fetch spec and adds port 0 | Behaviour only: port 0 is now blocked. |
| `wtf/playstation/FileSystemPlayStation.cpp` | `readdir` replaced by `readdir_r` | Behaviour only, in the platform layer. |
| `wtf/unicode/icu/ICUHelpers.h` | adds `isICUMemoryAllocationError` | Helper only, no caller change in the diff. |
| `bmalloc/PlatformPlayStation.cmake` | `CMAKE_CXX_STANDARD 20` | Build only. |
| `bmalloc/bmalloc/Heap.cpp` | `m_freePages[pageClass].remove(chunk)` becomes `auto page = m_freePages[pageClass]; page.remove(chunk);` in two places | **No change in behaviour.** `List::remove` is `static` (`bmalloc/List.h`), so it unlinks the node through the node's own `prev`/`next` and never reads the copy's root. The copy is waste, not a bug. |

### Console probe for the new truncation helpers (2026-12-21, not yet run)

`truncation_probe_1405.html` tests the new `MathExtras.h` helpers from the only
side a page can see: the double-to-integer conversion of a typed array store.
It stores nine values (NaN, +&infin;, -&infin;, -0.0, 2^63, 1e30, 2^31,
-2147483649.5, 1e22) in a fresh `Uint8Array`, `Int32Array` and `Uint32Array`,
and compares each result with the ECMAScript spec, 27 checks in total.

**Proven from bytes (source):** the 14.05 `MathExtras.h` adds
`truncateFloat/DoubleToInt32/64/Uint32/64` and `tryConvertToStrictInt32`, and
the x86-64 path is an inline `cvttsd2si`. The comment allows any result when
the value is out of range. So a wrong number is possible here, but the helpers
touch no memory.

**Proven from bytes (spec):** the expected values, computed with exact Python
integers from `ToInt32`, `ToUint32` and `ToUint8`:

| Value | Int32 | Uint32 | Uint8 |
|---|---|---|---|
| NaN, &plusmn;&infin;, -0.0, 2^63, 1e30 | 0 | 0 | 0 |
| 2^31 | -2147483648 | 2147483648 | 0 |
| -2147483649.5 | 2147483647 | 2147483647 | 255 |
| 1e22 | -1304428544 | 2990538752 | 0 |

Note: 2^63 and 1e30 give 0 because each is an exact double that is a multiple
of 2^32. They test the out-of-int32 path, not a low-bit value. `1e22` and
`-2147483649.5` carry non-zero low 32 bits, so a 32-bit-only conversion shows
as a wrong number.

**What a mismatch would mean:** `cvttsd2si` gives `0x80000000` for NaN,
&plusmn;&infin; and values out of int32 range. The spec gives 0 (or the modulo
value), so those cells are the ones that separate a checked conversion from a
plain instruction.

**Unproven:** that any mismatch would come from these new helpers. The page
sees only the store result; it cannot show which helper ran or which call site
produced the value. The page was checked in Node with a DOM stub (all 27
match, and a forced wrong expectation is reported), but it has **not been run
on a PS4**.

Result of this pass: **still no new bug that a page can reach.** The whole
`Source/` diff (308 files) is now read in code, with the honest limits below.

What the pass does not cover: the WebKit tree outside `Source/` (tests, tools,
layouts), the build output, and anything the PlayStation port links in from
outside this source drop. No 14.05 binary dump exists here to compare the
source against.

## SharedWorker limit on the console (2026-12-21)

Sony's 14.05 source limits shared workers to 5 in the PlayStation port. The
check runs **after** the worker is made, and the worker object still goes back
to the page. So the page can hold workers that never answer, and sees no
error.

Proven from the bytes: the limit value, the position of the check after
construction, and that the page keeps the object.

Seen on the console (14.05, one run, `sharedworker_probe_1405.html`):

```
probe sharedworker START count=7 fw=14.05
probe sharedworker PARTIAL answered=5/7 opened=7 errs=none fw=14.05
```

7 workers were made with no error. 5 answered. 2 gave no answer and no error
event. That is 5, the same number as the source limit.

Not proven:

- That the 2 silent workers were refused by this check. A general resource
  cap, or a worker that died, looks the same from the page.
- That this run used the code read in the diff, and not some other prebuilt
  path.
- Anything about a second origin, a second page or a worker that outlives the
  page. All 7 used one script URL and one origin.

Value: a page can occupy the shared worker slots and leave dead objects behind.
That is a resource-limit defect. It is not a memory-safety defect: nothing in
this path gives a page a read or a write.

## Reproduce

```
mkdir /tmp/wkdiff && cd /tmp/wkdiff
curl -sSLO https://www.playstation.com/content/dam/global_pdc/en-us/external-resources/oss/ps4/webkit/WebKit-616-1300.zip
curl -sSLO https://www.playstation.com/content/dam/global_pdc/en-us/external-resources/oss/ps4/webkit/WebKit-616-1405.zip
cd /path/to/1405-host
python3 tools/wk_source_diff.py /tmp/wkdiff/WebKit-616-1300.zip /tmp/wkdiff/WebKit-616-1405.zip --write-files /tmp/wkdiff/changed.txt
# extract only the changed files, then make the unified diff
python3 tools/wk_source_diff.py /tmp/wkdiff/WebKit-616-1300.zip /tmp/wkdiff/WebKit-616-1405.zip --grep Source/ --extract /tmp/wkdiff/x
cd /tmp/wkdiff && diff -ru x/old x/new > src.diff
```

The zips are 1.6 GB each. The folder keeps only this note; delete the zips
after use.
