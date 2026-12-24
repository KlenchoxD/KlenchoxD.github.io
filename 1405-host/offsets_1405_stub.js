// PS4 14.05 WebKit offset stub for the ARW chain.
//
// WHAT THIS IS: the offset block shape that jb_offsets.js / ps4_offsets.js use,
// filled only with values that really exist for 14.05. Nine gadgets come from
// webkit_gadgets_1405.js (virtual RVAs inside PT_LOAD[0], add 0x4000 for a file
// offset). Everything else is `undefined` on purpose.
//
// WHAT THIS IS NOT: a working 14.05 offset table. Eleven names are missing and
// have no 14.04 value on purpose, because a 14.04 number here would jump into
// the wrong place in the 14.05 module. Call assertReady() before you build a
// chain; it throws with the list. The chain itself also treats an undefined
// RVA as GADGET-MISSING and marks required ones fatal, so a forgotten check
// still fails loudly instead of running.
//
// Source of the nine: webkit_gadgets_1405.js (14.05 catalog, values unverified
// byte for byte because the module is still encrypted).
// Missing list and tests: WEBKIT_1405_PORT_CHECKLIST.md.

// The eleven names that have no 14.05 value yet. Same order as the checklist.
export const MISSING_KEYS = [
  "wk_expm1_builtin",
  "wk_JSFunction_m_function",
  "wk_MOV_RDI_RSI_30_CALL",
  "wk_POP_RAX_MOV_RAX_JMP_18",
  "wk_PUSH_RBP_MOV_RBP_RSP_10",
  "wk_MOV_RDI_RAX_8_CALL_20",
  "wk_MOV_RDX_RAX_18_CALL_10",
  "pivot_view_sp",
  "wk_ArrayBuffer_m_impl",
  "wk_ArrayBuffer_m_contents_m_data",
  "wk___imp___error",
];

const OFF_1405 = {
  fw_status: "state=STUB no-kernel-no-webkit-missing=" + MISSING_KEYS.length,

  // --- Known for 14.05: nine gadgets from the catalog, bounds-checked. ---
  wk_POP_RDI_RET:              0x0000F7AD,  // pop rdi; ret          (5f c3)
  wk_POP_RSI_RET:              0x000BE855,  // pop rsi; ret          (5e c3)
  wk_POP_RDX_RET:              0x00181B00,  // pop rdx; ret          (5a c3)
  wk_POP_RCX_RET:              0x00013E4B,  // pop rcx; ret          (59 c3)
  wk_POP_RAX_RET:              0x0002EC83,  // pop rax; ret          (58 c3)
  wk_POP_R8_RET:               0x01761991,  // pop r8; ret           (41 58 c3)
  wk_POP_R9_RET:               0x007B3621,  // pop r9; ret           (41 59 c3)
  wk_LEAVE_RET:                0x000B7DA1,  // leave; ret            (c9 c3)
  wk_PUSH_RDX_POP_RSP_RET:     0x02AE81CA,  // the pivot used by the chain (52 5c c3)

  // Same gadget as the 14.04 name, available under the 14.05 name. Both names
  // point at one RVA so a chain written for either name works.
  wk_MOV_QWORD_PTR_RDI_RAX_RET: 0x0001F85B, // mov [rdi], rax; ret   (48 89 07 c3)
  wk_MOV_QWORD_RDI_RAX_RET:     0x0001F85B,

  // --- Missing: no value yet. Do not fill these from 14.04. ---
  wk_expm1_builtin:                 undefined,
  wk_JSFunction_m_function:         undefined,
  wk_MOV_RDI_RSI_30_CALL:           undefined,
  wk_POP_RAX_MOV_RAX_JMP_18:        undefined,
  wk_PUSH_RBP_MOV_RBP_RSP_10:       undefined,
  wk_MOV_RDI_RAX_8_CALL_20:         undefined,
  wk_MOV_RDX_RAX_18_CALL_10:        undefined,
  pivot_view_sp:                    undefined,
  wk_ArrayBuffer_m_impl:            undefined,
  wk_ArrayBuffer_m_contents_m_data: undefined,
  wk___imp___error:                 undefined,
};

export const PS4 = { "14.05": OFF_1405 };

/** Throw if any required 14.05 value is still missing. */
export function assertReady(off = OFF_1405) {
  const missing = MISSING_KEYS.filter((k) => off[k] === undefined);
  if (missing.length) {
    throw new Error(
      "14.05 offsets incomplete: " + missing.length + " missing (" +
      missing.join(", ") + "). See WEBKIT_1405_PORT_CHECKLIST.md; do not " +
      "copy 14.04 values.");
  }
  return true;
}

