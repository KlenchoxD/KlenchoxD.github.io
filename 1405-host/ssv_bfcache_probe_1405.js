/* PS4 14.05 probe: read a stored state again after a back/forward trip.
 *
 * Why: the replaceState probe showed that a stored graph is copied correctly
 * when it is read straight back. But the engine keeps the serialized state in
 * the history entry, and reads it again when the page is restored (Back or
 * Forward). That is a second read of the same clone code, from a stream that
 * was written by this build and then held in the history item.
 *
 * How one case runs:
 *   1. build a graph, store it with
 *        history.replaceState(graph, "", "?run=1&c=<key>")
 *      so the case id travels in the address bar and needs no JS state;
 *   2. go to ssv_away_1405.html, which comes back with history.back() after
 *      1.5 s (or when you press its button);
 *   3. on the way back the page compares history.state with the expected
 *      shape and sends one line. Then it starts the next case.
 *
 * Note on page cache: if the browser restored the live page, it may hand back
 * the very object it stored. That is not a clone at all, and then the case
 * says nothing about the reader. The line carries persisted=0/1 so the two
 * cases can be told apart. Nothing here writes memory.
 */

var SSVB_CASES = {
  "R1": { id: "R1-small-4",        n: 4,      bigints: 0 },
  "R2": { id: "R2-mid-4k",         n: 4096,   bigints: 0 },
  "R3": { id: "R3-mid-4k-bigint",  n: 4096,   bigints: 1 },
  "R4": { id: "R4-full-1404-shape", n: 0x10000, bigints: 1 }
};

var SSVB_ORDER = ["R1", "R2", "R3", "R4"];
var SSVB_CTL = -64000;   /* CONTROL_INT in the 14.04 core.js */
var SSVB_DUP = 2;        /* DUPLICATE_INDEX in the 14.04 core.js */
var SSVB_MAX_TRIPS = 3;  /* stop one case after this many round trips */
var SSVB_AWAY = "ssv_away_1405.html";

function ssvbUa() {
  var m = navigator.userAgent.match(/PlayStation 4\/([\d.]+)/);
  return m ? "fw=" + m[1] : "desktop";
}

function ssvbSend(text) {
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

function ssvbTag(v) {
  try {
    if (v === null) return "null";
    if (typeof v === "object" || typeof v === "function")
      return v && v.tag ? "obj:" + v.tag : "obj:" + Object.prototype.toString.call(v);
    return typeof v + ":" + String(v);
  } catch (e) {
    return "throw:" + (e && e.name ? e.name : "?");
  }
}

function ssvbBig() {
  if (typeof BigInt !== "function") return "no-bigint";
  return BigInt(1) << BigInt(40);
}

/* Same graph shape as the replaceState probe, from 14.04 core.js:
 *   graph[0]  = inner filler array (BigInts, then plain objects)
 *   graph[1]  = one object, graph[2] = the same object again
 *   graph[n-1] = the integer control value
 */
function ssvbBuild(c) {
  var ref = { tag: "X" };
  var graph = new Array(c.n);
  var inner = new Array(c.n - 3);
  var big = c.bigints > 0 ? ssvbBig() : null;
  for (var i = 0; i < inner.length; i++)
    inner[i] = (c.bigints > 0 && i < c.bigints) ? big : { i: i };
  graph[0] = inner;
  graph[SSVB_DUP - 1] = ref;
  graph[SSVB_DUP] = ref;
  graph[c.n - 1] = SSVB_CTL;
  return graph;
}

/* Small storage wrapper: the console may block sessionStorage. */
function ssvbGet(k) {
  try { return sessionStorage.getItem(k); } catch (e) { return null; }
}
function ssvbSet(k, v) {
  try { sessionStorage.setItem(k, String(v)); } catch (e) {}
}

function ssvbStatus(text) {
  var el = document.getElementById("ssvbstate");
  if (el) el.textContent = text;
}

function ssvbLine(text) {
  var out = document.getElementById("ssvbout");
  if (out) out.textContent += text + "\n";
  ssvbStatus(text);
}

/* Compare the state that came back with the shape this case stored. */
function ssvbMeasure(key, persisted) {
  var c = SSVB_CASES[key];
  var rep = {
    id: c.id, n: c.n,
    persisted: persisted ? 1 : 0,
    phase: ssvbGet("ssvbPhase") || "none"
  };
  if (!c) { rep.err = "unknown-case:" + key; return rep; }

  var s;
  try {
    s = history.state;
  } catch (e) {
    rep.err = "read:" + (e && e.name) + ":" + String(e && e.message).slice(0, 60);
    return rep;
  }
  if (s === null || s === undefined) {
    rep.lost = 1;
    return rep;
  }
  rep.lost = 0;

  try {
    rep.isArr = Array.isArray(s) ? 1 : 0;
    rep.len = s && typeof s.length === "number" ? s.length : -1;
    rep.dup = s && s[SSVB_DUP - 1] === s[SSVB_DUP] ? 1 : 0;
    rep.dupTag = ssvbTag(s ? s[SSVB_DUP] : null);
    rep.ctl = s && s[c.n - 1] === SSVB_CTL ? 1 : 0;
    rep.ctlVal = s ? ssvbTag(s[c.n - 1]) : "-";
    rep.inner = s && s[0] && typeof s[0].length === "number" ? s[0].length : -1;
  } catch (e) {
    rep.err = "compare:" + (e && e.name) + ":" + String(e && e.message).slice(0, 60);
  }
  return rep;
}

function ssvbEmit(rep) {
  var text = "ssvb case=" + rep.id + " expLen=" + rep.n +
    " persisted=" + (rep.persisted === undefined ? "-" : rep.persisted) +
    " phase=" + (rep.phase || "-") +
    " lost=" + (rep.lost === undefined ? "-" : rep.lost) +
    " isArr=" + (rep.isArr === undefined ? "-" : rep.isArr) +
    " len=" + (rep.len === undefined ? "-" : rep.len) +
    " dup=" + (rep.dup === undefined ? "-" : rep.dup) +
    " dupTag=" + (rep.dupTag || "-") +
    " ctl=" + (rep.ctl === undefined ? "-" : rep.ctl) +
    " ctlVal=" + (rep.ctlVal || "-") +
    " inner=" + (rep.inner === undefined ? "-" : rep.inner) +
    (rep.err ? " err=" + rep.err : "") +
    " " + ssvbUa();
  ssvbLine(text);
  ssvbSend(text);
}

/* Start one case: store the graph, then leave the page. */
function ssvbStep() {
  var queue = (ssvbGet("ssvbQueue") || "").split(",");
  var at = Number(ssvbGet("ssvbNext") || "0");
  if (!queue[0] || at >= queue.length) { ssvbDone(); return; }

  var key = queue[at];
  var c = SSVB_CASES[key];
  if (!c) { ssvbEmit({ id: key, n: -1, err: "unknown-case" }); ssvbDone(); return; }

  var trips = Number(ssvbGet("ssvbTrips") || "0");
  if (trips >= SSVB_MAX_TRIPS) {
    ssvbEmit({ id: c.id, n: c.n, err: "too-many-trips:" + trips,
               phase: ssvbGet("ssvbPhase") || "none" });
    ssvbSet("ssvbNext", at + 1);
    ssvbSet("ssvbTrips", 0);
    ssvbSet("ssvbPhase", "store");
    setTimeout(ssvbStep, 300);
    return;
  }

  var graph;
  try {
    graph = ssvbBuild(c);
  } catch (e) {
    ssvbEmit({ id: c.id, n: c.n, err: "build:" + (e && e.name) });
    return;
  }

  try {
    history.replaceState(graph, "", location.pathname + "?run=1&c=" + key);
  } catch (e) {
    ssvbEmit({ id: c.id, n: c.n,
               err: "store:" + (e && e.name) + ":" + String(e && e.message).slice(0, 60) });
    ssvbSet("ssvbNext", at + 1);
    ssvbSet("ssvbPhase", "store");
    setTimeout(ssvbStep, 300);
    return;
  }

  ssvbSet("ssvbPhase", "away");
  ssvbSet("ssvbTrips", trips + 1);
  ssvbLine(c.id + ": stored, going away");
  try {
    location.href = SSVB_AWAY + "?c=" + key;
  } catch (e) {
    ssvbEmit({ id: c.id, n: c.n, err: "away:" + (e && e.name) });
  }
}

function ssvbDone() {
  ssvbLine("done");
  var badge = document.getElementById("ssvbbadge");
  if (badge) { badge.className = "badge b-ok"; badge.textContent = "RUN DONE"; }
  ssvbSend("ssvb DONE " + ssvbUa());
}

/* On the way back: measure, report, then start the next case. */
function ssvbBoot(persisted) {
  var m = /[?&]c=([A-Za-z0-9_-]+)/.exec(location.search);
  if (!m || !SSVB_CASES[m[1]]) {
    ssvbStatus("ready");
    return;
  }
  var key = m[1];
  var rep = ssvbMeasure(key, persisted);
  ssvbEmit(rep);

  /* Drop the stored graph and the case id from the address bar, so a reload
     of this page starts clean. */
  try { history.replaceState(null, "", location.pathname + "?run=1"); } catch (e) {}

  var at = Number(ssvbGet("ssvbNext") || "0");
  ssvbSet("ssvbNext", at + 1);
  ssvbSet("ssvbPhase", "store");
  setTimeout(ssvbStep, 400);
}

function ssvbStart(keys) {
  var badge = document.getElementById("ssvbbadge");
  if (badge) { badge.className = "badge b-unv"; badge.textContent = "RUNNING " + keys.length; }
  var out = document.getElementById("ssvbout");
  if (out) out.textContent = "";
  ssvbSet("ssvbQueue", keys.join(","));
  ssvbSet("ssvbNext", "0");
  ssvbSet("ssvbPhase", "store");
  ssvbSet("ssvbTrips", "0");
  try { history.replaceState(null, "", location.pathname + "?run=1"); } catch (e) {}
  ssvbSend("ssvb START cases=" + keys.length + " ids=" + keys.join(",") + " " + ssvbUa());
  ssvbStep();
}

function ssvbRunSafe() { ssvbStart(["R1", "R2", "R3"]); }
function ssvbRunAll() { ssvbStart(SSVB_ORDER); }

/* Boot on every arrival. pageshow fires for a page restored from the page
   cache (persisted=1) and for a fresh load (persisted=0). */
(function () {
  var booted = false;
  function show(ev) {
    if (booted) return;
    booted = true;
    setTimeout(function () { ssvbBoot(ev && ev.persisted ? 1 : 0); }, 60);
  }
  if (typeof window !== "undefined" && window.addEventListener) {
    window.addEventListener("pageshow", show, false);
    window.addEventListener("load", function () { show(null); }, false);
  }
})();
