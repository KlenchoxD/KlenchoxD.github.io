// surface_map_1405.js — map every property a page can reach on this engine,
// including hidden (non-enumerable) and symbol-keyed ones.
//
// What this does: walks the object graph that starts at `window`, following
// every own property it can read without calling getters, and counts what it
// finds. "Hidden locations" here means non-enumerable properties and
// Symbol-keyed properties, which normal `for...in` and `Object.keys` skip.
//
// What this cannot do: read memory. A page has no address space. A memory-safety
// bug is not a named property that a walk can find, so this map gives the list
// of surfaces to test. It does not find the bug by itself.

(function (root) {
  "use strict";

  var MAX_NODES = 20000;
  var MAX_PROPS = 2000;
  var MAX_DEPTH = 5;
  var MAX_PATHS = 400;

  function shorten(name) {
    return name.length > 90 ? name.slice(0, 87) + "..." : name;
  }

  function walk(start, startName, opts) {
    opts = opts || {};
    var out = {
      nodes: 0, props: 0, funcs: 0, hidden: 0, symbols: 0, accessors: 0,
      capped: false, depthStopped: 0, readErrors: 0,
      paths: [], notable: []
    };
    var seen = [];
    var queue = [[start, startName, 0]];

    function isSeen(o) {
      for (var i = 0; i < seen.length; i++) if (seen[i] === o) return true;
      return false;
    }

    while (queue.length && out.nodes < MAX_NODES) {
      var item = queue.shift();
      var o = item[0], name = item[1], depth = item[2];
      if (isSeen(o)) continue;
      seen.push(o);
      out.nodes++;

      var names = [];
      try { names = Object.getOwnPropertyNames(o); } catch (e) { out.readErrors++; continue; }
      var syms = [];
      try { syms = Object.getOwnPropertySymbols(o); } catch (e) {}
      out.symbols += syms.length;

      var cut = names.length > MAX_PROPS ? names.slice(0, MAX_PROPS) : names;
      if (names.length > MAX_PROPS) out.capped = true;

      for (var i = 0; i < cut.length; i++) {
        var k = cut[i];
        var desc;
        try { desc = Object.getOwnPropertyDescriptor(o, k); } catch (e) { out.readErrors++; continue; }
        if (!desc) continue;
        out.props++;
        if (!desc.enumerable) out.hidden++;

        var path = name ? name + "." + k : k;
        if (out.paths.length < MAX_PATHS) out.paths.push(path + (desc.enumerable ? "" : " [hidden]"));

        if (typeof o === "function" && k === "prototype") {
          // prototypes are the interesting half; walk them even at the depth cap
        } else if (depth >= MAX_DEPTH) {
          out.depthStopped++;
          continue;
        }

        var v;
        if ("value" in desc) v = desc.value;
        else { out.accessors++; continue; }

        if (typeof v === "function") {
          out.funcs++;
          if (!desc.enumerable && out.notable.length < 60) {
            out.notable.push(shorten(path) + " (fn, hidden)");
          }
          if (depth + 1 <= MAX_DEPTH) queue.push([v, path, depth + 1]);
        } else if (v && typeof v === "object") {
          if (depth + 1 <= MAX_DEPTH) queue.push([v, path, depth + 1]);
        }
      }

      for (var s = 0; s < syms.length; s++) {
        var sd;
        try { sd = Object.getOwnPropertyDescriptor(o, syms[s]); } catch (e) { continue; }
        if (sd && sd.value && typeof sd.value === "object" && depth + 1 <= MAX_DEPTH) {
          queue.push([sd.value, name + "[" + String(syms[s]) + "]", depth + 1]);
        }
      }
    }

    if (queue.length) out.capped = true;
    return out;
  }

  // Flat list of one object's own properties, hidden ones marked, so a page can
  // send the names to the host in chunks.
  function listOwn(o) {
    var out = [];
    var names = [];
    try { names = Object.getOwnPropertyNames(o); } catch (e) { return out; }
    for (var i = 0; i < names.length; i++) {
      var d;
      try { d = Object.getOwnPropertyDescriptor(o, names[i]); } catch (e) { continue; }
      if (!d) continue;
      out.push(names[i] + (d.enumerable ? "" : " [hidden]") + ("value" in d ? "" : " [accessor]"));
    }
    var syms = [];
    try { syms = Object.getOwnPropertySymbols(o); } catch (e) {}
    for (var s = 0; s < syms.length; s++) out.push("[" + String(syms[s]) + "]");
    return out;
  }

  root.SURFACE_1405 = {
    walk: walk, listOwn: listOwn,
    MAX_NODES: MAX_NODES, MAX_DEPTH: MAX_DEPTH
  };
})(typeof window !== "undefined" ? window : globalThis);
