/* Visitor history: saved in this browser (localStorage), never sent to the server. */
(function (root) {
  "use strict";
  const KEY = "csi_history_v1", MAX = 200;

  function all() {
    try { const v = JSON.parse(localStorage.getItem(KEY) || "[]"); return Array.isArray(v) ? v : []; } catch (e) { return []; }
  }
  function write(list) {
    try { localStorage.setItem(KEY, JSON.stringify(list)); return true; } catch (e) { return false; }
  }
  /** Adds one record (newest first). Returns the record, or null when the browser blocks storage. */
  function add(rec) {
    const list = all();
    rec.id = Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
    rec.t = new Date().toISOString();
    list.unshift(rec);
    if (list.length > MAX) list.length = MAX;
    return write(list) ? rec : null;
  }
  function remove(id) { write(all().filter((r) => r.id !== id)); }
  function clear() { try { localStorage.removeItem(KEY); } catch (e) {} }
  function get(id) { return all().find((r) => r.id === id) || null; }

  root.CSIHistory = { all, add, remove, clear, get, MAX };
})(window);
