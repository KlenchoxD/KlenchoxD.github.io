/* PS4 14.05 probe: the other clone pools in SerializedScriptValue.
 *
 * The replaceState and back/forward tests both went through the object pool
 * (m_objectPoolMap / m_objectPool). This page goes after the pools that have
 * their own counters and their own bounds checks in the 14.05 file:
 *
 *   MessagePort   m_messagePorts      guard at line 4549
 *   ImageData     m_imageDataPool     guard at line 4408 (index form)
 *   ImageBitmap   m_backingStores     guard at line 4028 (transfer form)
 *   WebAssembly   m_wasmModules /
 *                 m_wasmMemoryHandles guard at 4569 and 4592
 *   SharedArray   m_sharedBuffers     guard at 4674
 *
 * The test is the same idea as the first probe: put the same object in the
 * message twice. A correct clone gives the same object twice. A pool index
 * that points one slot too far gives the other object, a wrong shape, or an
 * error. Nothing here writes memory; page code only compares what it gets and
 * reads a few fields inside try/catch.
 *
 * Some cases need browser features. If the page cannot make the object, or the
 * engine refuses the send, the line says so and that case is not a difference.
 */

var POOL_CASES = [
  { id: "P0-control-objects", kind: "objects" },
  { id: "P1-port-one",        kind: "port", ports: 1 },
  { id: "P2-port-two",        kind: "port", ports: 2 },
  { id: "P3-imagedata",       kind: "imagedata" },
  { id: "P4-wasm",            kind: "wasm" },
  { id: "P5-sab",             kind: "sab" },
  { id: "P6-port-three",      kind: "port", ports: 3 },
  { id: "P7-imagebitmap",     kind: "imagebitmap" },
  { id: "P8-port-255",        kind: "port", ports: 255 },
  { id: "P9-imagedata-255",   kind: "imagedata-many", count: 255, timeout: 20000 },
  { id: "P10-imagedata-256",  kind: "imagedata-many", count: 256, timeout: 30000 }
];

var POOL_CASE_MS = 6000;

function poolUa() {
  var m = navigator.userAgent.match(/PlayStation 4\/([\d.]+)/);
  return m ? "fw=" + m[1] : "desktop";
}

function poolSend(text) {
  try {
    var body = "probe " + text;
    if (navigator.sendBeacon) navigator.sendBeacon("/t", body);
    else {
      var x = new XMLHttpRequest();
      x.open("POST", "/t", false);
      x.send(body);
    }
  } catch (e) {}
}

/* What the page can and cannot build in this browser. */
function poolSupport(kind) {
  try {
    if (kind === "port" && typeof MessageChannel !== "function") return "no-MessageChannel";
    if (kind === "imagedata" && typeof ImageData !== "function") return "no-ImageData";
    if (kind === "imagedata-many" && typeof ImageData !== "function") return "no-ImageData";
    if (kind === "imagebitmap" && typeof createImageBitmap !== "function")
      return "no-createImageBitmap";
    if (kind === "imagebitmap" && typeof ImageData !== "function")
      return "no-ImageData-for-bitmap";
    if (kind === "wasm" && typeof WebAssembly !== "object") return "no-WebAssembly";
    if (kind === "sab" && typeof SharedArrayBuffer !== "function") return "no-SharedArrayBuffer";
  } catch (e) {
    return "probe:" + (e && e.name);
  }
  return null;
}

/* Build the message and the transfer list for one case.
 * Returns { value, transfer, watch } or { promise } when the object needs an
 * async call. watch is the origin-side port that must receive a ping when
 * slot 0 is a MessagePort. */
function poolBuild(c) {
  var x = { tag: "X" }, y = { tag: "Y" };

  if (c.kind === "objects") return { value: [x, y, x], transfer: [] };

  if (c.kind === "port") {
    var made = [];
    for (var i = 0; i < c.ports; i++) made.push(new MessageChannel());
    /* Slot 0 of the message holds the last port made, so the far side's ping
       comes back on that channel's other end. */
    var watch = made[c.ports - 1].port1;
    var value, transfer;

    if (c.ports === 1) {
      value = [made[0].port2, x, made[0].port2];
      transfer = [made[0].port2];
    } else if (c.ports === 2) {
      value = [made[1].port2, made[0].port2, made[1].port2];
      transfer = [made[0].port2, made[1].port2];
    } else if (c.ports === 3) {
      /* Three ports. The duplicate is slot 0 and slot 3, so its pool index is
         neither 0 nor the last slot. */
      value = [made[2].port2, made[0].port2, made[1].port2, made[2].port2];
      transfer = [made[0].port2, made[1].port2, made[2].port2];
    } else {
      /* 255 ports. The duplicate is slot 0 and slot 2, and it is the last port
         made, so its pool index is 254: the largest value that fits in one
         byte, with a pool of exactly 255 entries. */
      value = [made[254].port2, made[0].port2, made[254].port2];
      transfer = [];
      for (var t = 0; t < made.length; t++) transfer.push(made[t].port2);
    }
    return { value: value, transfer: transfer, watch: watch };
  }

  if (c.kind === "imagedata") {
    var a = new ImageData(2, 2);
    var b = new ImageData(3, 1);
    if (a.data) { a.data[0] = 1; a.data[1] = 2; a.data[2] = 3; a.data[3] = 4; }
    if (b.data) { b.data[0] = 9; }
    return { value: [a, b, b], transfer: [] };
  }

  if (c.kind === "imagedata-many") {
    /* c.count ImageData, then the last one again. ImageData i is (i+1) x 1, so
       every entry has a different byte length and a shifted index shows up as a
       wrong size. At the last reference the writer's pool holds c.count
       entries: 255 means the index is written as one byte, 256 means it is
       written as two bytes (writeConstantPoolIndex, line 2090). */
    var n = c.count;
    var many = new Array(n);
    for (var k = 0; k < n; k++) {
      var img = new ImageData(k + 1, 1);
      if (img.data) img.data[0] = k & 0xff;
      many[k] = img;
    }
    return { value: many.concat([many[n - 1]]), transfer: [] };
  }

  if (c.kind === "imagebitmap") {
    /* ImageBitmap can only be sent in the transfer list, and page code makes
       one from a promise. The runner waits for it. */
    return { promise: createImageBitmap(new ImageData(2, 2)) };
  }

  if (c.kind === "wasm") {
    var bytes = new Uint8Array([0x00, 0x61, 0x73, 0x6d, 0x01, 0x00, 0x00, 0x00]);
    var mod = new WebAssembly.Module(bytes);
    return { value: [mod, mod], transfer: [] };
  }

  if (c.kind === "sab") {
    var sab = new SharedArrayBuffer(16);
    return { value: [sab, sab], transfer: [] };
  }

  throw new Error("unknown-kind");
}

/* Judge one report. Returns "pass", "fail" or "n/a". */
function poolJudge(c, rep) {
  if (rep.unsupported) return "n/a";
  if (rep.err) return "fail";
  if (rep.isArr !== 1) return "fail";

  if (c.kind === "objects")
    return (rep.n === 3 && rep.eq02 === 1 && rep.eq01 === 0) ? "pass" : "fail";

  if (c.kind === "port") {
    var d0 = String(rep.d0), d3 = String(rep.d3);
    if (c.ports === 1 || c.ports === 255)
      return (rep.n === 3 && rep.eq02 === 1 && d0.indexOf("MessagePort") >= 0 &&
              String(rep.d2).indexOf("MessagePort") >= 0 && rep.ping === "ok") ? "pass" : "fail";
    if (c.ports === 2)
      return (rep.n === 3 && rep.eq02 === 1 && rep.eq01 === 0 &&
              d0.indexOf("MessagePort") >= 0 &&
              String(rep.d1).indexOf("MessagePort") >= 0 &&
              String(rep.d2).indexOf("MessagePort") >= 0 &&
              rep.ping === "ok") ? "pass" : "fail";
    /* Three ports: four slots, slot 0 and slot 3 are the same port. */
    var fourPorts = d0.indexOf("MessagePort") >= 0 &&
      [1, 2, 3].every(function (i) {
        return String(rep["d" + i]).indexOf("MessagePort") >= 0;
      });
    return (rep.n === 4 && rep.eq03 === 1 && rep.eq01 === 0 && rep.eq02 === 0 &&
            rep.eq12 === 0 && rep.eq13 === 0 && rep.eq23 === 0 &&
            fourPorts && rep.ping === "ok") ? "pass" : "fail";
  }

  if (c.kind === "imagedata") {
    var a = String(rep.d0), b1 = String(rep.d1), b2 = String(rep.d2);
    var looksImage = a.indexOf("ImageData") >= 0 && b1.indexOf("ImageData") >= 0 &&
                     b2.indexOf("ImageData") >= 0;
    var sameSize = b1.split("|")[1] === b2.split("|")[1];
    return (rep.n === 3 && rep.eq12 === 1 && rep.eq01 === 0 && looksImage &&
            sameSize) ? "pass" : "fail";
  }

  if (c.kind === "imagedata-many") {
    /* The last two slots must be the same ImageData, and it must be number
       c.count ((c.count) x 1, so (c.count) x 4 bytes), not its neighbour. */
    var want = c.count + "x1:" + (c.count * 4);
    var last = String(rep.dLast), prev = String(rep.dPrev);
    return (rep.n === c.count + 1 && rep.eqLast === 1 &&
            last.indexOf("ImageData") >= 0 && prev.indexOf("ImageData") >= 0 &&
            last.split("|")[1] === want &&
            prev.split("|")[1] === want) ? "pass" : "fail";
  }

  if (c.kind === "imagebitmap") {
    var x0 = String(rep.d0), x1 = String(rep.d1);
    return (rep.n === 2 && rep.eq01 === 1 &&
            x0.indexOf("ImageBitmap") >= 0 && x1.indexOf("ImageBitmap") >= 0 &&
            x0.split("|")[1] === "2x2" && x1.split("|")[1] === "2x2") ?
           "pass" : "fail";
  }

  if (c.kind === "wasm")
    return (rep.n === 2 && rep.eq01 === 1 &&
            String(rep.d0).indexOf("WebAssembly.Module") >= 0) ? "pass" : "fail";

  if (c.kind === "sab") {
    var s0 = String(rep.d0), s1 = String(rep.d1);
    return (rep.n === 2 && rep.eq01 === 1 &&
            s0.indexOf("SharedArrayBuffer") >= 0 &&
            s1.indexOf("SharedArrayBuffer") >= 0 &&
            s0.indexOf("byteLength=16") >= 0 &&
            s1.indexOf("byteLength=16") >= 0) ? "pass" : "fail";
  }

  return "fail";
}

function poolRun(onlyIds) {
  var out = document.getElementById("poolout");
  var list = POOL_CASES.filter(function (c) {
    return !onlyIds || onlyIds.indexOf(c.id) >= 0;
  });
  out.textContent = "";
  var badge = document.getElementById("poolbadge");
  badge.className = "badge b-unv";
  badge.textContent = "RUNNING " + list.length;

  function line(t) { out.textContent += t + "\n"; }

  function report(c, rep, extra) {
    var verdict = poolJudge(c, rep);
    var text = "pool case=" + c.id + " kind=" + c.kind +
      " send=" + (extra && extra.send ? extra.send : "-") +
      " n=" + (rep.n === undefined ? "-" : rep.n) +
      " eq01=" + (rep.eq01 === undefined ? "-" : rep.eq01) +
      " eq02=" + (rep.eq02 === undefined ? "-" : rep.eq02) +
      " eq03=" + (rep.eq03 === undefined ? "-" : rep.eq03) +
      " eq12=" + (rep.eq12 === undefined ? "-" : rep.eq12) +
      " eq13=" + (rep.eq13 === undefined ? "-" : rep.eq13) +
      " eq23=" + (rep.eq23 === undefined ? "-" : rep.eq23) +
      " d0=" + (rep.d0 || "-") +
      " d1=" + (rep.d1 || "-") +
      " d2=" + (rep.d2 || "-") +
      " d3=" + (rep.d3 || "-") +
      " dPrev=" + (rep.dPrev || "-") +
      " dLast=" + (rep.dLast || "-") +
      " eqLast=" + (rep.eqLast === undefined ? "-" : rep.eqLast) +
      " ping=" + (rep.ping || "-") +
      " verdict=" + verdict +
      (rep.unsupported ? " unsupported=" + rep.unsupported : "") +
      (rep.err ? " err=" + rep.err : "") +
      " " + poolUa();
    line(text);
    poolSend(text);
  }

  function runCase(i) {
    if (i >= list.length) {
      line("done");
      badge.className = "badge b-ok";
      badge.textContent = "RUN DONE";
      poolSend("pool DONE cases=" + list.length + " " + poolUa());
      return;
    }
    var c = list[i];
    var unsupported = poolSupport(c.kind);
    if (unsupported) {
      report(c, { unsupported: unsupported }, { send: "none" });
      runCase(i + 1);
      return;
    }

    var frame = document.createElement("iframe");
    frame.style.cssText = "position:absolute;left:-9999px;top:0;width:320px;height:200px;border:0";
    frame.src = "ssv_pool_echo_1405.html";

    var settled = false;
    var watch = null;
    var gotPing = false;
    var limit = c.timeout || POOL_CASE_MS;
    var timer = setTimeout(function () {
      if (settled) return;
      settled = true;
      report(c, { err: "timeout" }, { send: "ok" });
      cleanup();
    }, limit);

    function sendBuilt(built) {
      watch = built.watch || null;
      try {
        frame.contentWindow.postMessage({ pool: "probe", id: c.id, value: built.value },
          "*", built.transfer);
        line(c.id + ": sent, transfer list " + built.transfer.length);
      } catch (e) {
        /* The engine refused the send. That is a limit of the build, not a
           wrong clone, so it is reported as unsupported. */
        report(c, { unsupported: "send-refused:" + (e && e.name) }, { send: "err" });
        cleanup();
        return;
      }

      if (watch) {
        watch.onmessage = function () {
          gotPing = true;
          poolSend("pool portping case=" + c.id + " recv=1 " + poolUa());
        };
      }
    }

    function onMessage(ev) {
      if (ev.source !== frame.contentWindow) return;
      if (!ev.data || ev.data.pool !== "ready" || settled) return;
      settled = true;
      clearTimeout(timer);

      var built;
      try {
        built = poolBuild(c);
      } catch (e) {
        report(c, { err: "build:" + (e && e.name) + ":" + String(e && e.message).slice(0, 40) },
               { send: "none" });
        cleanup();
        return;
      }

      if (built && built.promise) {
        var wait = setTimeout(function () {
          report(c, { err: "build-timeout" }, { send: "none" });
          cleanup();
        }, POOL_CASE_MS);
        built.promise.then(function (bitmap) {
          clearTimeout(wait);
          sendBuilt({ value: [bitmap, bitmap], transfer: [bitmap] });
        }, function (err) {
          clearTimeout(wait);
          report(c, { unsupported: "createImageBitmap-failed:" + (err && err.name) },
                 { send: "none" });
          cleanup();
        });
        return;
      }

      sendBuilt(built);
    }

    function onReply(ev) {
      if (ev.source !== frame.contentWindow) return;
      if (!ev.data || ev.data.pool !== "report") return;
      var rep = ev.data.rep || {};
      report(c, rep, { send: "ok" });
      if (watch) {
        /* Give the ping a moment, then say if it never came. */
        setTimeout(function () {
          if (!gotPing)
            poolSend("pool portping case=" + c.id + " recv=0 " + poolUa());
          cleanup();
        }, 500);
        return;
      }
      cleanup();
    }

    function cleanup() {
      window.removeEventListener("message", onMessage, true);
      window.removeEventListener("message", onReply, true);
      if (watch) { try { watch.close(); } catch (e) {} }
      setTimeout(function () {
        if (frame.parentNode) frame.parentNode.removeChild(frame);
        runCase(i + 1);
      }, 80);
    }

    window.addEventListener("message", onMessage, true);
    window.addEventListener("message", onReply, true);
    document.body.appendChild(frame);
    line(c.id + ": iframe started");
  }

  poolSend("pool START cases=" + list.length + " ids=" +
    list.map(function (c) { return c.id; }).join(",") + " " + poolUa());
  runCase(0);
}

/* Cheap cases first: objects, one port, ImageData. */
function poolRunSafe() {
  poolRun(["P0-control-objects", "P1-port-one", "P3-imagedata"]);
}

/* Every case. */
function poolRunAll() { poolRun(); }

/* P2 only, with the ping now watched on the right port. */
function poolRunTwoPorts() { poolRun(["P2-port-two"]); }

/* The two new cases: three ports, and one ImageBitmap. */
function poolRunNew() { poolRun(["P6-port-three", "P7-imagebitmap"]); }

/* 255 ports in one transfer list. */
function poolRun255() { poolRun(["P8-port-255"]); }

/* 255 ImageData objects, then the last one again. */
function poolRunImageData255() { poolRun(["P9-imagedata-255"]); }

/* 256 ImageData objects, then the last one again: the writer crosses from a
   one-byte to a two-byte pool index at that reference. */
function poolRunImageData256() { poolRun(["P10-imagedata-256"]); }

/* Both ImageData cases. */
function poolRunImageDataBoth() { poolRun(["P9-imagedata-255", "P10-imagedata-256"]); }
