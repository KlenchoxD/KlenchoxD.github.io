/* PS4 14.05 probe: the history.replaceState clone path.
 *
 * Why this page: the public 14.04 chain (saudid0s/1404hen, core.js) does not
 * use postMessage. It builds one big array, calls
 *     history.replaceState(outerGraph, "")
 * and then reads history.state back. On 14.04 that read comes back wrong:
 * core.js expects 0x50001 entries and a value at index 2 it never put there.
 *
 * So the console's clone bug was on the replaceState read-back path. This page
 * runs the same path on 14.05 with four graphs, smallest and cheapest first.
 *
 * Nothing here writes memory. It stores a graph, reads it back and compares
 * fields. If the engine hands back a value it never made, page code only
 * compares it and reads .tag inside try/catch. R4 is the real 14.04 shape and
 * can still crash the browser.
 */

var SSVR_CASES = [
  { id: "R1-small-4", n: 4, bigints: 0 },
  { id: "R2-mid-4k", n: 4096, bigints: 0 },
  { id: "R3-mid-4k-bigint", n: 4096, bigints: 1 },
  { id: "R4-full-1404-shape", n: 0x10000, bigints: 1 }
];

var SSVR_GAP_MS = 300;
var SSVR_CTL = -64000;      /* CONTROL_INT in the 14.04 core.js */
var SSVR_DUP = 2;           /* DUPLICATE_INDEX in the 14.04 core.js */

function ssrUaTag() {
  var m = navigator.userAgent.match(/PlayStation 4\/([\d.]+)/);
  return m ? "fw=" + m[1] : "desktop";
}

function ssrSend(text) {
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

function ssrTag(v) {
  try {
    if (v === null) return "null";
    if (typeof v === "object" || typeof v === "function")
      return v && v.tag ? "obj:" + v.tag : "obj:" + Object.prototype.toString.call(v);
    return typeof v + ":" + String(v);
  } catch (e) {
    return "throw:" + (e && e.name ? e.name : "?");
  }
}

function ssrBig() {
  if (typeof BigInt !== "function") return "no-bigint";
  return BigInt(1) << BigInt(40);
}

/* Build the graph of one case. Shape follows 14.04 core.js:
 *   graph[0]  = inner filler array (BigInts then plain objects)
 *   graph[1]  = one object, graph[2] = the same object again
 *   graph[n-1] = a small integer control value
 */
function ssrBuild(c) {
  var ref = { tag: "X" };
  var graph = new Array(c.n);
  var inner = new Array(c.n - 3);
  var big = c.bigints > 0 ? ssrBig() : null;
  for (var i = 0; i < inner.length; i++) {
    if (c.bigints > 0 && i < c.bigints) inner[i] = big;
    else inner[i] = { i: i };
  }
  graph[0] = inner;
  graph[SSVR_DUP - 1] = ref;
  graph[SSVR_DUP] = ref;
  graph[c.n - 1] = SSVR_CTL;
  return { graph: graph };
}

/* Store one graph, read it back, compare. Returns the report object. */
function ssrProbeCase(c) {
  var rep = { id: c.id, n: c.n };
  var built;
  try {
    built = ssrBuild(c);
  } catch (e) {
    rep.err = "build:" + (e && e.name) + ":" + String(e && e.message).slice(0, 60);
    return rep;
  }
  var graph = built.graph;

  /* Sanity: the graph we hand over is correct before the engine sees it. */
  rep.pre = graph[SSVR_DUP - 1] === graph[SSVR_DUP] &&
    graph[c.n - 1] === SSVR_CTL ? 1 : 0;


  try {
    history.replaceState(graph, "");
  } catch (e) {
    rep.err = "store:" + (e && e.name) + ":" + String(e && e.message).slice(0, 60);
    return rep;
  }

  var s;
  try {
    s = history.state;
  } catch (e) {
    rep.err = "read:" + (e && e.name) + ":" + String(e && e.message).slice(0, 60);
    return rep;
  }

  try {
    rep.same = s === graph ? 1 : 0;
    rep.isArr = Array.isArray(s) ? 1 : 0;
    rep.len = s && typeof s.length === "number" ? s.length : -1;
    rep.dup = s && s[SSVR_DUP - 1] === s[SSVR_DUP] ? 1 : 0;
    rep.dupTag = ssrTag(s ? s[SSVR_DUP] : null);
    rep.ctl = s && s[c.n - 1] === SSVR_CTL ? 1 : 0;
    rep.ctlVal = s ? ssrTag(s[c.n - 1]) : "-";
    rep.inner = s && s[0] && typeof s[0].length === "number" ? s[0].length : -1;
  } catch (e) {
    rep.err = "compare:" + (e && e.name) + ":" + String(e && e.message).slice(0, 60);
  }
  return rep;
}

function ssrRun(onlyIds) {
  var out = document.getElementById("ssvrout");
  var list = SSVR_CASES.filter(function (c) {
    return !onlyIds || onlyIds.indexOf(c.id) >= 0;
  });
  out.textContent = "";
  var badge = document.getElementById("ssvrbadge");
  badge.className = "badge b-unv";
  badge.textContent = "RUNNING " + list.length + " CASES";

  function line(text) { out.textContent += text + "\n"; }

  function emit(rep) {
    var text = "ssvr case=" + rep.id + " expLen=" + rep.n +
      " pre=" + (rep.pre === undefined ? "-" : rep.pre) +
      " same=" + (rep.same === undefined ? "-" : rep.same) +
      " isArr=" + (rep.isArr === undefined ? "-" : rep.isArr) +
      " len=" + (rep.len === undefined ? "-" : rep.len) +
      " dup=" + (rep.dup === undefined ? "-" : rep.dup) +
      " dupTag=" + (rep.dupTag || "-") +
      " ctl=" + (rep.ctl === undefined ? "-" : rep.ctl) +
      " ctlVal=" + (rep.ctlVal || "-") +
      " inner=" + (rep.inner === undefined ? "-" : rep.inner) +
      (rep.err ? " err=" + rep.err : "") +
      " " + ssrUaTag();
    line(text);
    ssrSend(text);
  }

  function runCase(i) {
    if (i >= list.length) {
      line("done");
      badge.className = "badge b-ok";
      badge.textContent = "RUN DONE";
      ssrSend("ssvr DONE cases=" + list.length + " " + ssrUaTag());
      return;
    }
    line(list[i].id + ": storing");
    var rep;
    try {
      rep = ssrProbeCase(list[i]);
    } catch (e) {
      rep = { id: list[i].id, n: list[i].n,
              err: "outer:" + (e && e.name) + ":" + String(e && e.message).slice(0, 60) };
    }
    emit(rep);
    /* Drop the big state before the next case. */
    try { history.replaceState(null, ""); } catch (e) {}
    setTimeout(function () { runCase(i + 1); }, SSVR_GAP_MS);
  }

  ssrSend("ssvr START cases=" + list.length + " ids=" +
    list.map(function (c) { return c.id; }).join(",") + " " + ssrUaTag());
  runCase(0);
}

/* R1-R3: small and mid graphs. No full-size filler. */
function ssrRunSafe() {
  ssrRun(["R1-small-4", "R2-mid-4k", "R3-mid-4k-bigint"]);
}
