// PS4 FW 14.05 (J02702842) offset table for the self-host chain.
//
// Kernel RVAs come from ps4-hen offsets_1405 (Scene-Collective pre-release-main-190,
// commit d37f82c) and are relative to the kernel base.
// Userland RVAs are verified PT_LOAD[0] (R-X) values from 1405_offsets.txt.
//
// WebKit side: this file no longer holds its own list. It imports
// offsets_1405_stub.js, which has the nine known 14.05 gadget RVAs and eleven
// names with no value yet. Use OFF_1405.assertWebkitReady() to check the table
// before a chain runs; it throws with the missing names.
import { PS4, MISSING_KEYS, assertReady } from "./offsets_1405_stub.js";

export const OFF_1405 = {
  fw: "14.05",
  build: "J02702842",

  // --- kernel RVAs (RVA from kernel base) ---
  k: {
    XFAST_SYSCALL: 0x000001C0,
    PRISON0: 0x0111FA18,
    ROOTVNODE: 0x02136E90,
    M_TEMP: 0x01520D00,
    ALLPROC: 0x01B28538,
    SYSENT: 0x01102B70,
    FPU_CTX: 0x026542C0,
    memcpy: 0x002BE2B0,
    memset: 0x001FB060,
    strlen: 0x0036C3B0,
    malloc: 0x00009520,
    free: 0x000096E0,
    proc_rwmem: 0x00367820,
  },

  // --- userland RVAs (libkernel.sprx / libkernel_web.sprx) ---
  u: {
    K_open: 0x00DD50,
    K_close: 0x00D950,
    K_read: 0x00E0A0,
    K_write: 0x00E610,
    K_getpid: 0x0006F0,
    K_ioctl: 0x000970,
    K_nanosleep: 0x00DD00,
    K_rtprio_thread: 0x001710,
    K_cpuset_setaffinity: 0x0017D0,
    K_pthread_create: 0x006D90,
    KW_read: 0x029A10,
    KW_write: 0x011520,
    KW_pthread_create: 0x0214D0,
    KW___error: 0x025E70,
  },

  // --- WebKit (ARW chain), from offsets_1405_stub.js ---
  webkit: PS4["14.05"],
  webkitMissing: MISSING_KEYS,
  assertWebkitReady: function () { return assertReady(PS4["14.05"]); },

  // --- 14.05 kernel data that is NOT in the handoff ---
  missing: [
    "kernel base for 14.05 (or a kernel_1405.elf dump)",
    "sysent[661] slot RVA and the jmp rsi gadget RVA",
    "/dev/dce driver RVAs (create/destroy/ring alloc/msleep site)",
    "malloc size-class table and UMA zone layout for 14.05",
  ],
};

// The audit page and the old classic-script path read window.OFF_1405.
if (typeof window !== "undefined") {
  window.OFF_1405 = OFF_1405;
}

export default OFF_1405;
