# WebKit 14.05 port checklist

Target: a 14.05 version of the WebKit offset block that `ps4_offsets.js` /
`jb_offsets.js` needs before the ARW chain can run.

## Provenance marks

- **[R] read from the handoff code.** The byte string or field offset appears
  in code I opened, at the line given.
- **[F] from the offset file only.** The value is in `jb_offsets.js` and used
  by the chain, but I did not check it against code or a module.
- **[I] inferred by me.** A guess. There are none left in this file. An earlier
  version had two guessed byte patterns (`G3`, `G4`); they are now replaced by
  the real strings from `chain_lapse.js`.

Line numbers are for
`D:\handoff-for-dev-2026-12-19\1404-dce-uaf-progress-2026-12-18\freakbob-full\`.

The 14.04 WebKit module is the 13.50 module: `jb_offsets.js:640` builds
`PS4["14.04"]` as `Object.assign({}, PS4["13.50"])` and only overrides kernel
keys, so every WebKit value below comes from the 13.50 block at
`jb_offsets.js:443`. Values are virtual RVAs inside `PT_LOAD[0]`; add `0x4000`
to get a file offset. The 14.05 catalog uses the same convention.

Nothing here is measured for 14.05. Every row waits for a decrypted
`libSceNKWebKit.sprx` (70,501,808 B, SHA-256 `6fc032d3...cb05`).

## A. Needed and absent from the 14.05 catalog (11)

| Name | 14.04 RVA | Value source | Kind | Byte pattern / field | Pattern source | Blocking |
|---|---:|---|---|---|---|---|
| `wk_expm1_builtin` | `0x2586880` | `jb_offsets.js:449` [F] | code pointer | not a gadget | used at `chain_lapse.js:337` [R] | yes |
| `wk_JSFunction_m_function` | `0x28` | `jb_offsets.js:450` [F] | struct offset | not a pattern | used at `chain_lapse.js:336`, `591` [R] | yes |
| `wk_MOV_RDI_RSI_30_CALL` | `0x295f948` | `jb_offsets.js:462` [F] | gadget | `48 8b 7e 30 48 8b 07 ff 10` | `chain_lapse.js:357-358` [R] | yes |
| `wk_POP_RAX_MOV_RAX_JMP_18` | `0x1d989e3` | `jb_offsets.js:463` [F] | gadget | `58 48 8b 07 ff 60 18` | `chain_lapse.js:359-360` [R] | yes |
| `wk_PUSH_RBP_MOV_RBP_RSP_10` | `0x25bae0` | `jb_offsets.js:464` [F] | gadget | `55 48 89 e5 48 8b 07 ff 50 10` | `chain_lapse.js:361-362` [R] | yes |
| `wk_MOV_RDI_RAX_8_CALL_20` | `0x4a0406` | `jb_offsets.js:465` [F] | gadget | `48 8b 78 08 48 8b 07 ff 50 20` | `chain_lapse.js:363-364` [R] | yes |
| `wk_MOV_RDX_RAX_18_CALL_10` | `0x1ec3ada` | `jb_offsets.js:466` [F] | gadget | `48 8b 50 <pivot_view_sp> 48 8b 07 ff 50 10` | `chain_lapse.js:366-368` [R] | yes |
| `pivot_view_sp` | `0x38` | `jb_offsets.js:468` [F] | struct offset | used as the displacement in the gadget above | `chain_lapse.js:367`, `497`, `537` [R] | yes |
| `wk_ArrayBuffer_m_impl` | `0x10` | `jb_offsets.js:469` [F] | struct offset | two-step pointer read | `chain_lapse.js:490` [R] | yes |
| `wk_ArrayBuffer_m_contents_m_data` | `0x10` | `jb_offsets.js:470` [F] | struct offset | two-step pointer read | `chain_lapse.js:491` [R] | yes |
| `wk___imp___error` | `0x3cb8cc8` | `jb_offsets.js:472` [F] | GOT slot | holds the `__error` pointer | `chain_lapse.js:339` [R] | yes |

The byte strings in column 5 are what the chain reads back at run time: for
each gadget `chain_lapse.js` does `p.read1` per byte and compares, so these are
the chain's own expectations, not my reading of a name.

## B. Needed, present under a different name (1)

| 14.04 name | 14.05 catalog name | 14.05 value | Pattern | Source |
|---|---|---:|---|---|
| `wk_MOV_QWORD_PTR_RDI_RAX_RET` | `wk_MOV_QWORD_RDI_RAX_RET` | `0x1F85B` | `48 89 07 c3` | pattern `chain_lapse.js:354-355` [R]; 14.05 value from `webkit_gadgets_1405.js` [F] |

Rename it in the 14.05 block or add an alias, so the chain finds it.

## C. Optional (3)

| Name | 14.04 RVA | Value source | Use |
|---|---:|---|---|
| `wk___imp_pthread_create` | `0x3cb9c00` | `jb_offsets.js:474` [F] | only the payload tail, not the DCE stage |
| `wk_CSSFontFace_vtable` | `0x3627aa8` | not in the 13.50 block; the value comes from the 11.00 block (`jb_offsets.js:55`) [F] | other chains; not in `REQUIRED_KEYS` |
| `k__error` | `0x25e70` | `jb_offsets.js:652` (14.04 override) [F] | kernel value that pairs with `wk___imp___error` |

Correction to an earlier note in this file: I first wrote `wk_CSSFontFace_vtable`
as a 13.50 value. It is not in the 13.50 block. The value shown is the 11.00
one and must not be used for 14.04.

## D. Already in the 14.05 catalog (no work)

`wk_POP_RDI_RET`, `wk_POP_RSI_RET`, `wk_POP_RDX_RET`, `wk_POP_RCX_RET`,
`wk_POP_RAX_RET`, `wk_POP_R8_RET`, `wk_POP_R9_RET`, `wk_LEAVE_RET`,
`wk_PUSH_RDX_POP_RSP_RET`.

Their patterns are all in `chain_lapse.js:346-356` [R]. For example
`wk_PUSH_RDX_POP_RSP_RET` is `52 5c c3` at line 356, and `wk_POP_R9_RET` is
`41 59 c3` at line 351.

Nine of the sixteen WebKit gadgets the chain uses exist, including the pivot.

## E. Kernel-side keys in the same block (not WebKit)

`k_scan_stage1`, `k_scan_stage2`, `k_evf_cv`, `k_sysent_661`, `k_jmp_rsi`,
plus `k_stubs` and `k_pthread_create` if the payload tail runs. These come from
a 14.05 kernel dump and are tracked in `STATUS.md`.

## How to fill this in

1. Decrypt `libSceNKWebKit.sprx` (needs the SELF key; not on this machine).
2. Check `PT_LOAD[0]`: file offset `0x4000`, filesz `0x3AD0460`, `vaddr 0`.
3. For every gadget row: search the segment for the byte pattern in column 5,
   take the first hit, record `file_offset - 0x4000`.
4. For every struct offset: confirm from the code that reads the field.
5. Run `python3 tools/gadget_rva_check.py <catalog.js>` to prove every value is
   inside the segment.
6. Do not copy a 14.04 value without adjusting for the address space: the
   14.04 gadget file lists **file offsets**, the 14.05 files list **RVAs**, so a
   raw copy is `0x4000` too high.
