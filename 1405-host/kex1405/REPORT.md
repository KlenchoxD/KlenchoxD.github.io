# PS4 14.05 WebKit FontCascadeFonts UAF -> kernel read/write -> uid=0 root

**Internal chain identifier:** UREF2 (not an assigned CVE)  
**Package:** `disclosure_1405_root_2026-12-22`  
**Prepared:** 2026-12-22  
**Firmware tested:** PlayStation 4 system software 14.05  
**Root runs:** `mxyz315m-q65gno7ws4` (MERIDIAN v157), 2026-12-22 20:23 local; `mxyxhlz3-h9vijswlb7` (env153), 19:39 local  
**Handling:** Private responsible-disclosure material. Do not publish or redistribute until coordinated with the vendor/program.

## 1. Summary

This package documents a working root exploit chain on a retail PlayStation 4 running system software 14.05. The chain starts from WebKit content in the PS4 browser, turns a use-after-free in `FontCascadeFonts` fallback realization into controlled JavaScript-visible memory corruption, and uses a separate kernel route-socket out-of-bounds read consumer to build kernel read/write. The kernel stage repairs the process file descriptor table, patches the current credentials and root directories, restores the kqueue state, and verifies the result with real `getuid`, `geteuid`, and `getpid` syscalls.

The clean root run recorded in this package produced:

```text
OOB KQ RESTORED fd_ofiles[19]=0 ... repair=1 closed=1
OOB ROOT uid=0 euid=0 pid=68 jail=1 kqClosed=1 ok=1
OOB ROOT SUMMARY ok=1 uid=0 euid=0 pid=68 jail=1 kqClosed=1 GETUID0=1
ROOT OK uid=0 euid=0 pid=68 jail=1 kqClosed=1
```

The final MERIDIAN loader (v157) run at 20:23:41 local produced the same end-to-end result:

```text
OOB SYS585 sandboxed=0 raw=0 sys253=0
OOB ROOT uid=0 euid=0 pid=66 sb585=0 sb253=0 jail=1 kqClosed=1 ok=1
OOB ROOT SUMMARY ok=1 uid=0 euid=0 pid=66 sb585=0 sb253=0 jail=1 kqClosed=1 SYS585_SANDBOXED=0 GETUID0=1
ROOT OK uid=0 euid=0 pid=66 jail=1 kqClosed=1 sandbox585=0 ... (NOT sandboxed at sys585)
```

HEN and GoldHEN loading are deliberately **out of scope** for this package. They were not exercised in the reported work, and their loaders, payloads, and ring-0 HEN shellcode are excluded. See section 11.

## 2. Affected system and test setup

- Retail PS4, system software 14.05, stock browser/WebKit.
- Console and host on the same private LAN; the payload is served over HTTP from a research host.
- No devkit, no HEN, no GoldHEN, no kernel patches installed before the run.
- Test host and console addresses are replaced by TEST-NET-1 placeholders in this package.
- Root runs used the root-only browser build (`root=1`) with the loader's single button `ROOT (uid=0) // LOAD`; the reported v157 run is `mxyz315m-q65gno7ws4`.
- Run identity and timestamps are retained in the evidence for traceability.

## 3. Defect 1: WebKit FontCascadeFonts use-after-free

### 3.1 Trigger and lifetime bug

The relevant WebKit object is `FontCascadeFonts`, which owns the realized fallback ranges used by `FontCascade::width()` and font fallback realization on 14.05.

In fallback mode, a `FontFace` loaded-promise getter can fire synchronously while the engine is inside `FontCascade::width()` / `FontCascadeFonts::realizeFallbackRangesAt()`. The getter can:

1. Change the target canvas font, dropping the target context's non-cache reference to its old `FontCascadeFonts`.
2. Change many pre-registered canvas contexts to unique font descriptions, crossing the `FontCascadeCache` prune interval (observed at 50 new entries).
3. Cause the old `FontCascadeFonts` to be freed while the still-running width/fallback code retains a raw reference to it.

When the getter returns, the engine writes the realized `FontRanges` / cached primary font into the freed object. Research identifies this as the `580f62d` family; 14.05 lacks the later upstream fix that holds a strong `Ref` to the fonts across the width operation and predates the related cache-lifetime changes. The local WebKit 17.4 validation and the PS4 14.05 chain both reproduce the free of the old `FontCascadeFonts`.

The chain uses the freed 0x80-byte `FontCascadeFonts` object and, in the vector-growth stages, the separately allocated fallback-range vector buffer.

### 3.2 From UAF to primitives

The exploit uses ArrayBuffers and 8-bit inline `StringImpl`s for reclaim and observation. The `FontCascadeFonts` layout on 14.05 has the realized fallback vector at offsets `0x08/0x10/0x14` and the cached primary font at `0x48`; `realizeFallbackRangesAt()` appends a `UniqueRef<FontRanges>` and returns its pointer, giving an 8-byte controlled write at `m_buffer + size*8` when the vector has spare capacity.

The stages in the root build are:

| Stage | Mechanism | Result |
|---|---|---|
| S1 | Zeroed ArrayBuffer reclaims the freed FontCascadeFonts; engine grows the fallback vector and allocates H0 (0x80 class), writing `m_buffer=H0`, capacity 16, size 1 and the cached primary pointer. | H0 leaked to JS; UAF established. |
| S2 | Fresh trigger with a fake FontCascadeFonts whose vector is `m_buffer=H0, cap=1, size=1`; the engine grows the vector, allocates H1, copies H0[0], frees H0, and stores the new range at H1[1]. | H0 is free again and H1 is known. |
| S3 | Allocate 108-character 8-bit strings (0x80 allocation) to reclaim H0. A marker append at H0+0x14 identifies which JS string now occupies H0. | JS string at H0 identified without touching its header. |
| S4/S5 | Fake FontCascadeFonts vectors write `FontRanges` pointers into the `StringImpl` header: low 32 bits of the pointer at H0+4 become the string length, and a pointer at H0+8 becomes `m_data`. | Huge-length / out-of-bounds string read primitive; heap pointers leaked. |
| S6 | Fresh fallback trigger writes/restores the string header fields and performs the controlled huge read; fresh Stage 6 triggers avoid a stale pre-created pool. | Huge string read and heap disclosure. |
| S7 | `cellscan` / measurement over live candidates, then fake FontCascadeFonts vector writes target the chosen view; the chain builds address-of and native read/write/call helpers (`S7-PIVOT-API nativeRead/nativeWrite/nativeCall ready`). | JS-addressable addrof and native read/write/call pivot used by the persistent env. |

The source contains the exact stage code in `poc/index.html`; representative run lines are in `evidence/root-success-mxyxhlz3.txt`.

The log string `CVE-UREF2` is an internal research prefix, not a reserved or assigned CVE number.

### 3.3 Upstream/related context

The status notes in the research workspace identify the `FontCascadeFonts` lifetime issue as part of the same `580f62d` family as the `FontCascade::width` fix that adds a strong reference to the fonts. The root exploit does not require a public CVE assignment to be demonstrated; the package reports the observed lifetime bug and the PS4 14.05 chain that reaches root.

## 4. Defect 2: kernel route OOB read and kqueue consumer

The kernel half of the chain is a separate defect in the 14.05 route-socket handling, used as the kernel memory-corruption consumer.

- The consumer sends an exact `0x200`-byte `RTM_GET` route request.
- The kernel side reads `0x238` bytes, so the final `0x38` bytes (`0x200..0x237`) are taken beyond the request from source offsets `0x188..0x1bf`.
- The OOB payload supplies the fields that redirect `fd_ofiles` to a user-controlled fake fd array and install `fd19` as a fake file/kqueue object.
- An exact 0x200 bucket is placed with the UMA calibration path; a pre-filled pipe and kqueue provide the consumer. The allocated `kqueue` object is used as the kernel R/W primitive.
- Shortened `sigsetjmp`/`siglongjmp` entries in `libkernel_web` save and restore a kernel frame. Repeated identical reads with the shortened `siglongjmp` run small kernel ROP chains that read and write kernel memory (the "KARW" stage), leak `kbase`, and repair `fd_ofiles`/`fd_ofileflags`.

Representative successful lines:

```text
OOB KQ EXACT pairs=1 ready=1 x=3 y=67 ...
OOB KQ STAGE1 LEAK kbase=0xffffffffc7824000 ...
OOB KQ KARW R/W ok=1 fd_ofiles[19]=installed ...
OOB KQ REPAIR ok=1 ...
OOB KQ CLOSE ... ok=1
OOB KQ RESTORED ... repair=1 closed=1
```

The route read also provides the kernel address disclosure and fake-fd installation needed for the later jailbreak stage. The UMA calibration and kqueue layout are probabilistic; the chain retries UMA and has been tuned for the 0x200 bucket.

## 5. Kernel R/W and jailbreak

After the KQ repair succeeded, the root path performed the following operations on the live kernel state:

- Located `td->td_proc->p_fd`, the current `ucred`, `prison0`, the root vnode from `prison0` (`+0xb0` on FreeBSD 9 layout), and the capability fields.
- Patched the current user credential(s) to `uid=0` / `euid=0`, set the authentication identity and the capability/auth fields to the observed all-ones/root values, and set the process `fd_rdir` and `fd_jdir` to `rootvnode`.
- Read the modified fields back inside the kernel stage and verified:
  - `uid == 0`, `euid == 0`;
  - `prison == prison0`;
  - auth id `0x3801000000000013`;
  - capability/auth masks all-ones;
  - `fd_rdir == fd_jdir == rootvnode`.
- Closed the kqueue/pipe and restored the original `fd_ofiles` / `fd_ofileflags` entries so the process continued with a repaired descriptor table.
- Verified root from userland with real syscalls, not only internal flags:

```text
getuid()  = 0
geteuid() = 0
getpid()  = 68
```

The run also logged `OOB JAILBREAK ok=1` with `ucred`, `prison`, `rootvnode`, `auth`, and `caps=all`.

## 6. Sandbox status at syscall 585

### 6.1 What syscall 585 does

Kernel handler analysis (14.04 and the 14.05 equivalent at KQ-relative RVA `0xb4abc0`) shows that syscall 585 is `is_in_sandbox`:

```text
fd_rdir = [fdp + 0x18]
cmp      fd_rdir, [rootvnode]
setne    result          ; 1 if different
store    result in td_retval[0]
return   0
```

Therefore syscall 585 returns:

- **1** — sandboxed (`fd_rdir != rootvnode`);
- **0** — not sandboxed (`fd_rdir == rootvnode`).

The kernel handler is not the public `ipmimgr_call` (that is syscall 622). The libkernel name table is mis-numbered for this area: it labels 585 `ipmimgr_call` and 253 `is_in_sandbox`, but the syscall-253 handler extracts a capability bit from `proc+0xa8` via `bextr` and is not the root-directory sandbox test. `evidence/sys585-is_in_sandbox.md` contains the handler and stub analysis.

### 6.2 Expected and observed status

- The jailbreak sets `fd_rdir`/`fd_jdir` to `prison0->pr_root` (the root vnode) and verifies the equality inside the KQ stage; the trace run logged `jailbreak-verify ok=1 rdir=... jdir=...`.
- **Live sys585 returned 0** in the 19:47 env154 run (`mxyxsxd1`) and the 20:23 v157 run (`mxyz315m`):
  - `OOB SYS585 sandboxed=0 raw=0 sys253=0 (585 = fd_rdir != rootvnode)`
  - `OOB ROOT uid=0 euid=0 pid=66 sb585=0 sb253=0 jail=1 kqClosed=1 ok=1`
  - `OOB ROOT SUMMARY ... SYS585_SANDBOXED=0 GETUID0=1`
  - `ROOT OK ... sandbox585=0 ... (NOT sandboxed at sys585)`
- The probe is included in `poc/`; both live runs returned 0. sys253 also returned 0 in both live runs; it is a capability-bit diagnostic, not a sandbox result.

The sys585 check is only the `fd_rdir`/`rootvnode` test. Passing it does not imply that every Sony sandbox policy (DevFS rules, capability/authid gates, per-syscall checks) is removed.

## 7. Reliability and operational safety

The chain is stochastic and depends on allocator/font state. The final reliability work focused on avoiding process-state corruption rather than simply retrying:

- **Stage 1 parity cap**: at most three H0 attempts; odd H0 is rejected and disposed; no odd-H0 fallback. Deep parity retries were correlated with later Stage 2/3/5 failures.
- **Stage 1 graph retention**: the accepted Stage 1 graph is retained until the root-phase TRIM. Clean root successes reached TRIM with **seven live 3264-AB graphs** (`absBytes=2924544`); clean failures at 19:30-19:31 reached TRIM with six (`2506752`) after Stage 1 disposal. Retaining the graph restores the allocator state the KQ/UMA path needs.
- **No localStorage writes inside the KQ/UMA window**: the browser-restart lock is written at `CHAIN-STOP` or after the root result returns, never between `CHAIN-DONE` and the root return. A pre-KQ localStorage write was present in the clean root failures.
- **Loader freshness and browser-restart lock**: the start page is a unique MERIDIAN loader with one button. On page load it checks a browser-session marker automatically: in a new browser session, stale locks are cleared and the button is enabled; in a reused session the button stays disabled and the page asks for a full browser close/reopen. There is no manual clear button. After a chain group stops or a root result returns, the session is locked; fully close/reopen the browser before another group. Reusing a rooted WebProcess for another chain caused the earlier OOM and kernel panics. Freshness is session-scoped; do not open a second tab into a dirty browser process.
- **Loader UI (v157)**: eight plain-language rows (memory reclaimed, read access ready, address map ready, kernel link ready, kernel state repaired, root identity set, root verified, sandbox cleared). The loader is **static during the run**: no animations and no loader DOM writes from chain start until a terminal result; rows resolve at the end (green `[x]`, red `[!]`, unfilled gray `[ ]`). Technical details/diagnostics were removed from the visible page; raw reports go to the host log. A live-update loader (v155) was tested and correlated with a regression: 3/22 chain-done, 0/3 root, two WebProcess App Crashes (`evidence/trial-audit-v155-v157.md`). v157 removed the animations and run-time DOM updates; its first live test succeeded (20:23:41, `mxyz315m`).
- **Three-trial group**: one start-page click runs up to three chain trials; a different group needs a fresh browser process.
- **Fresh Stage 6 triggers / cellNeedView**: fresh Stage 6 candidates are created rather than relying on a stale pre-created pool; view collection is forced so the persistent pivot has valid view/AB references.
- **Attempt budgets**: Stage 2/4/5 reduced to 5/5/4; Stage 6 fresh 8; Stage 7 triggers 6.

The clean root runs at 19:39 (`mxyxhlz3`, env153), 19:47 (`mxyxsxd1`, env154; live `sb585=0`) and 20:23 (`mxyz315m`, MERIDIAN v157; `pid=66`, `sb585=0`) followed these changes. v157's run reached `CHAIN-DONE` with seven graphs, `SETUP-OK`, `PERSIST SMOKE READY`, `KQ REPAIR`/`KARW`, `JAILBREAK ok=1`, `KQ RESTORED`, and `ROOT OK`. Earlier 19:30-19:31 clean root failures used the six-graph state and pre-KQ lock write; earlier 19:12-19:17 OOM/panics happened after root was already established and the rooted WebProcess was reused. The evidence does not establish a statistical success rate over many clean processes.

## 8. Impact

An attacker who can get a victim to open a crafted web page in the PS4 14.05 browser can reach:

1. WebKit memory corruption and JS-addressable native read/write helpers;
2. kernel memory read/write through the route OOB/kqueue consumer;
3. modification of the current process credentials, root directories, and capability state;
4. a root (`uid=0`) process on the console.

This is a browser-to-kernel privilege escalation on a retail console. The chain does not require a devkit or prior HEN installation. The scope of the report is the 14.05 firmware tested; other versions were not evaluated.

## 9. Reproduction

The root-only PoC is in `poc/`; see `poc/README.md` for exact steps and expected output.

Summary:

1. Serve `poc/` on port 8080 from the research host.
2. On a freshly booted 14.05 console, fully close and reopen the browser.
3. Open `http://<host>:8080/index.html`.
4. The page checks freshness automatically. It should show `READY` / `Fresh session.` and an enabled button; if it shows `LOCKED`, fully close/reopen the browser first. There is no clear button.
5. Press `ROOT (uid=0) // LOAD` — the only button. One click runs up to three trials. The loader stays static during the run (no animations/live row updates); rows resolve at the result.
6. Watch `results.log` on the host for `OOB SYS585 sandboxed=0`, `OOB ROOT ... uid=0 ...`, and `ROOT OK ...`.
7. After a root result or stopped group, fully close/reopen the browser before any further group; a new session auto-clears stale locks.

Do not enable `hen=1`; the HEN loader/payload is not included and the HEN shellcode module is an empty stub.

## 10. Remediation

### WebKit

- Hold a strong reference (or otherwise pin the `FontCascadeFonts`/fallback vector lifetime) across `FontCascade::width()` and `realizeFallbackRangesAt()` when a synchronous `FontFace` getter can re-enter JavaScript. The later upstream `FontCascade::width` change that takes `Ref fonts = *this->fonts()` is the relevant direction; backport/audit the full family.
- Audit `FontCascadeCache` pruning and all `FontCascadeFonts` raw pointers held across JS-reentrant font loading/measurement; ensure prune cannot free an object still in use on the stack.
- Add a regression test using a `FontFace` loaded-promise getter that changes canvas fonts and crosses the cache prune while fallback realization is active.

### Kernel

- Fix the route-socket `RTM_GET` size handling so the kernel never consumes more than the supplied user request (`0x238` vs `0x200` here). Validate all request lengths and offsets before copying/parsing.
- Harden the file-descriptor/kqueue path against redirecting `fd_ofiles`/`fd_ofileflags`; do not let a single OOB-consumed field install an arbitrary fake file object.
- Treat `sys585` as an observation only; do not rely on a single `fd_rdir`/`rootvnode` comparison as the security boundary. Protect credential/root-dir/kqueue state and enforce capability checks independently.
- Consider hardening the UMA/kqueue placement and credential layout against the class of kernel arbitrary read/write demonstrated here.

HEN/GoldHEN are not part of this package or its reproduction.

## 11. Disclosure status, limitations, and confidence

- **Status:** prepared for private responsible disclosure / program submission; not publicly released.
- **HEN:** deferred and out of scope. HEN/GoldHEN loaders, payloads, ring-0 HEN shellcode, and HEN gate flows were not attempted. The root PoC source retains dormant HEN hooks from the tested build and replaces the HEN shellcode module with an empty stub; root mode never executes them.
- **Firmware scope:** PS4 14.05 only. No claim is made for other firmware versions or regional builds without separate testing.
- **Reliability:** clean root runs at 19:39 (env153), 19:47 (env154) and 20:23 (v157) prove the chain end-to-end. The exploit is stochastic and requires a fresh WebProcess; earlier failures and OOM/panics were traced to rooted-process reuse, a six-graph KQ heap state, and a pre-KQ localStorage write. The v155 live-update loader regressed (3/22 chain-done, 0/3 root, two App Crashes); v157 removed the animations/run-time DOM updates and its first root test succeeded. A large-sample success-rate study was not completed.
- **sys585:** live-confirmed 0 in the 19:47 env154 run and the 20:23 v157 run; handler analysis is in `evidence/sys585-is_in_sandbox.md`.
- **Loader UI:** the MERIDIAN v157 single-button static loader and automatic freshness check were live-tested in the 20:23 run (and headlessly); v155 is superseded.
- **Vendor confirmation:** no vendor confirmation or CVE assignment at packaging time.

## 12. Package contents

- `REPORT.md` — this report.
- `HACKERONE_SUBMISSION_DRAFT.md` — concise submission draft.
- `evidence/root-success-mxyz315m.txt` — selected lines from the 20:23 MERIDIAN v157 root run.
- `evidence/root-success-mxyxhlz3.txt` — selected lines from the 19:39 env153 root run.
- `evidence/trial-audit-v155-v157.md` — full trial audit and v155 regression/v157 fix.
- `evidence/sys585-is_in_sandbox.md` — handler/stub analysis and live results.
- `evidence/root-kq-reliability.md` — KQ heap-state, OOM/panic findings, and fixes.
- `evidence/loader-ui.md` — single-button MERIDIAN loader, stage mapping, auto-freshness behavior, and test results.
- `evidence/chain-stage-summary.md` — stage/source notes.
- `poc/` — root-only PoC source (MERIDIAN v157 loader, env155 code); see `poc/README.md`.
- `MANIFEST.json`, `SANITIZATION.md`, `VERIFICATION.md`, `EXCLUDED_FILES.md`.
