// Anti-drift guard rules for FW 14.05. Hand-written.
//
// WHO READS THIS: exploit_1405.html (as window.GUARDS_1405, loaded as a module)
// and tools/kernel_rva_guard.py, which applies the same rules in Python.
//
// The kernel values are not here. They are in kernel_ref_1405.js, which
// tools/gen_kernel_ref.py generates from ps4-hen offsets/1405.c and 1404.c.
// Edit a rule here; edit the values in the .c files.

import { KERNEL_1405, KERNEL_1404 } from "./kernel_ref_1405.js";

/**
 * Compare a 14.05 kernel table with the two sources.
 * Rule: a value that equals 14.04 and has no 14.05 entry is a possible copy.
 *
 * Returns { total, same, moved, verdicts, problems }.
 *   verdicts[name] is one of: same, moved, conflict, suspect, no-value.
 *     same      the 14.05 source has this value
 *     moved     no problem; the value is not the 14.04 one
 *   same / moved count values equal to / different from 14.04, for the log.
 *   problems holds the same, conflict, suspect and no-value rows.
 * tools/kernel_rva_guard.py must give the same verdicts;
 * tools/guard_parity_test.py checks that.
 */
export function compareKernel(kernel, ref1405, ref1404) {
  var theirs = ref1405 || KERNEL_1405;
  var the14 = ref1404 || KERNEL_1404;
  var out = { total: 0, same: 0, moved: 0, verdicts: {}, problems: [] };
  Object.keys(kernel || {}).forEach(function (name) {
    var value = kernel[name];
    out.total++;
    if (typeof value !== "number") {
      out.verdicts[name] = "no-value";
      out.problems.push({ name: name, kind: "no-value" });
      return;
    }
    var cur = theirs[name];
    var old = the14[name];
    if (cur !== undefined && cur !== value) {
      out.verdicts[name] = "conflict";
      out.problems.push({ name: name, kind: "conflict", ours: value, ref: cur });
      return;
    }
    if (cur === undefined && old === value) {
      out.verdicts[name] = "suspect";
      out.problems.push({ name: name, kind: "suspect", ours: value });
      return;
    }
    out.verdicts[name] = cur === undefined ? "moved" : "same";
    if (old === value) out.same++;
    else out.moved++;
  });
  return out;
}

/**
 * Compare a WebKit offset table with the 14.05 gadget catalog.
 * Names without a number on both sides are skipped, as the Python tool does.
 * Returns { shared, verdicts, problems } where verdicts[name] is "same" or
 * "different", and problems holds the "different" rows.
 * tools/stub_vs_catalog.py must give the same verdicts;
 * tools/guard_parity_test.py checks that.
 */
export function compareWebkit(stub, catalog) {
  var out = { shared: 0, verdicts: {}, problems: [] };
  Object.keys(stub || {}).forEach(function (name) {
    var ours = stub[name];
    var theirs = (catalog || {})[name];
    if (typeof ours !== "number" || typeof theirs !== "number") return;
    out.shared++;
    var same = ours === theirs;
    out.verdicts[name] = same ? "same" : "different";
    if (!same) {
      out.problems.push({ name: name, ours: ours, catalog: theirs });
    }
  });
  return out;
}

// The audit page reads this global.
if (typeof window !== "undefined") {
  window.GUARDS_1405 = {
    KERNEL_1405: KERNEL_1405,
    KERNEL_1404: KERNEL_1404,
    compareKernel: compareKernel,
    compareWebkit: compareWebkit,
  };
}
