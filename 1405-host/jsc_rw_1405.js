// jsc_rw_1405.js — reconstruction of the top layer of the 14.05 JSC harness.
//
// What this file is: the helper layer that was visible in the screenshot
// (view / at / rd8 / wr8 / addrofRaw / bufAddrW / api.init). It is written the
// same way, with the same kind of offsets.
//
// What this file is NOT: it has no trigger. In the screenshot the address of a
// fake object arrives from code above `rd8`, which was not shown. Here that
// address comes from a `primitive` object, and none exists on a real console
// until the memory bug is found. So on a console these helpers throw
// `NO_PRIMITIVE`.
//
// The file can, however, be checked against a simulated memory window (a normal
// ArrayBuffer filled with fake structures). That proves the plumbing and the
// 64-bit arithmetic, and nothing about the real heap.

(function (root) {
  "use strict";

  // Layout numbers taken from the picture. They are generic 64-bit JSC numbers,
  // not values proven for the 14.05 build.
  var INLINE_OFF = 0x10;   // fake object -> inline property slot (holds a JSValue)
  var AB_IMPL_OFF = 0x10;  // ArrayBuffer cell -> contents holder
  var AB_DATA_OFF = 0x10;  // contents holder -> data pointer
  var VICTIM_SIZE = 0x30;

  var primitive = null;    // { view(lo, hi), leakLo, leakHi }

  function setPrimitive(p) { primitive = p; }

  function hasPrimitive() { return primitive !== null; }

  function view(lo, hi) {
    if (!primitive) throw new Error("NO_PRIMITIVE");
    return primitive.view(lo, hi);
  }

  // Add a small offset to a 64-bit address held as a pair of u32 halves.
  function at(cell, off) {
    var base = cell[0] >>> 0;
    var lo = (base + off) >>> 0;
    var carry = (lo < base) ? 1 : 0;
    return [lo, (cell[1] + carry) >>> 0];
  }

  function rd8(lo, hi) {
    var dv = view(lo, hi);
    return [dv.getUint32(0, true), dv.getUint32(4, true)];
  }

  function wr8(lo, hi, vlo, vhi) {
    var dv = view(lo, hi);
    dv.setUint32(0, vlo >>> 0, true);
    dv.setUint32(4, vhi >>> 0, true);
  }

  var leakObj = { obj: null };

  function addrofRaw(obj) {
    leakObj.obj = obj;
    var dv = view(primitive.leakLo, primitive.leakHi);
    var a = [dv.getUint32(INLINE_OFF, true), dv.getUint32(INLINE_OFF + 4, true)];
    leakObj.obj = null;
    return a;
  }

  function bufAddrW(ab) {
    var cell = addrofRaw(ab);
    var c = at(cell, AB_IMPL_OFF);
    var impl = rd8(c[0], c[1]);
    var d = at(impl, AB_DATA_OFF);
    var data = rd8(d[0], d[1]);
    return [data[0], data[1]];
  }

  // ---- simulated memory window -------------------------------------------
  // Fake "heap": 0x200 bytes. Seeded so that the address chain gives a known
  // answer. Address 0 is the start of the window.
  var SIM = {
    leakLo: 0x80, leakHi: 0,
    obj: 0x100,        // what addrofRaw should report for the target object
    cellImpl: 0x180,   // read at obj + AB_IMPL_OFF
    dataPtr: 0x1c0     // read at cellImpl + AB_DATA_OFF
  };

  function makeSim() {
    var buf = new ArrayBuffer(0x200);
    var dv = new DataView(buf);
    dv.setUint32(SIM.leakLo + INLINE_OFF, SIM.obj, true);
    dv.setUint32(SIM.obj + AB_IMPL_OFF, SIM.cellImpl, true);
    dv.setUint32(SIM.cellImpl + AB_DATA_OFF, SIM.dataPtr, true);
    return {
      // A real primitive gives a wide window; the fake one runs to the end.
      view: function (lo, hi) { return new DataView(buf, lo >>> 0); },
      leakLo: SIM.leakLo, leakHi: SIM.leakHi,
      buf: buf
    };
  }

  // Self-test that needs no bug: run the whole chain over the fake window.
  function selfTest() {
    var out = { ok: false, errors: [], got: {} };
    var sim = makeSim();
    setPrimitive(sim);
    try {
      var obj = { hello: 1 };
      var a = addrofRaw(obj);
      out.got.addrof = a;
      out.got.impl = rd8(at(a, AB_IMPL_OFF)[0], at(a, AB_IMPL_OFF)[1]);
      var b = bufAddrW(new ArrayBuffer(0x40));
      out.got.bufaddr = b;

      wr8(0x40, 0, 0xdeadbeef, 0xfeedface);
      var back = rd8(0x40, 0);
      out.got.roundtrip = back;

      var vic = new DataView(new ArrayBuffer(VICTIM_SIZE));
      out.got.victim = vic.byteLength;

      if (a[0] !== SIM.obj || a[1] !== 0) out.errors.push("addrof");
      if (b[0] !== SIM.dataPtr || b[1] !== 0) out.errors.push("bufaddr");
      if (back[0] !== 0xdeadbeef || back[1] !== 0xfeedface) out.errors.push("roundtrip");
      if (vic.byteLength !== VICTIM_SIZE) out.errors.push("victim");
      out.ok = out.errors.length === 0;
    } catch (e) {
      out.errors.push(String(e && e.message ? e.message : e));
    }
    setPrimitive(null);
    return out;
  }

  root.JSCRW_1405 = {
    INLINE_OFF: INLINE_OFF,
    AB_IMPL_OFF: AB_IMPL_OFF,
    AB_DATA_OFF: AB_DATA_OFF,
    VICTIM_SIZE: VICTIM_SIZE,
    setPrimitive: setPrimitive,
    hasPrimitive: hasPrimitive,
    view: view, at: at, rd8: rd8, wr8: wr8,
    addrofRaw: addrofRaw, bufAddrW: bufAddrW,
    selfTest: selfTest,
    SIM: SIM
  };
})(typeof window !== "undefined" ? window : globalThis);
