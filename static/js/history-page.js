(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const MODELS = JSON.parse($("h-models-data").textContent);
  const BYKEY = Object.fromEntries(MODELS.map((m) => [m.key, m]));
  const COLORS = ["#4C78A8", "#F58518", "#54A24B", "#E45756"];
  let filter = "all", confirmClear = null;

  function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
  function when(iso) { try { return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }); } catch (e) { return iso; } }
  function pct(p) { return (p * 100).toFixed(1) + "%"; }
  function dnaClass(label) { return label === "Typical" ? "typ" : (label === "Somewhat distinctive" ? "mid" : "hi"); }

  function tiles(all) {
    const box = $("h-tiles"); box.innerHTML = "";
    const used = new Set(all.map((r) => r.model)).size;
    const distinct = all.filter((r) => r.dna && r.dna.label !== "Typical").length;
    const data = [["Customers saved", String(all.length)], ["Models used", used + " of " + MODELS.length],
                  ["Distinctive customers", String(distinct)], ["Last prediction", all.length ? when(all[0].t) : "–"]];
    data.forEach(([k, v]) => { const t = el("div", "tile"); t.appendChild(el("small", "", k)); t.appendChild(el("b", "", v)); box.appendChild(t); });
  }

  function modelCards(all) {
    const box = $("h-models"); box.innerHTML = "";
    MODELS.forEach((m) => {
      const recs = all.filter((r) => r.model === m.key);
      const c = el("div", "card h-mcard" + (recs.length ? "" : " empty"));
      const top = el("div", "h-mtop"); top.appendChild(el("span", "num", String(m.n)));
      const t = el("div"); t.appendChild(el("h3", "", m.title)); t.appendChild(el("small", "", recs.length ? recs.length + (recs.length === 1 ? " customer" : " customers") + " saved" : "No customers yet"));
      top.appendChild(t); c.appendChild(top);
      if (recs.length) {
        const counts = {}; recs.forEach((r) => { counts[r.predicted] = (counts[r.predicted] || 0) + 1; });
        const last = recs[0], idx = Math.max(0, last.classes.indexOf(last.predicted));
        const l = el("p", "h-last"); l.appendChild(document.createTextNode("Last: "));
        const b = el("b", "", last.predicted); b.style.color = COLORS[idx % COLORS.length]; l.appendChild(b);
        l.appendChild(document.createTextNode(" · " + when(last.t))); c.appendChild(l);
        const chips = el("div", "h-chips");
        Object.keys(counts).sort().forEach((k) => chips.appendChild(el("span", "chip", k + " × " + counts[k])));
        c.appendChild(chips);
      }
      const a = el("a", "go", recs.length ? "Open model →" : "Try this model →"); a.href = m.url; c.appendChild(a);
      box.appendChild(c);
    });
  }

  function filters(all) {
    const box = $("h-filter"); box.innerHTML = "";
    const mk = (key, label, n) => {
      const b = el("button", "fbtn" + (filter === key ? " on" : ""), label + (n !== undefined ? " (" + n + ")" : ""));
      b.type = "button"; b.onclick = () => { filter = key; render(); }; box.appendChild(b);
    };
    mk("all", "All", all.length);
    MODELS.forEach((m) => { const n = all.filter((r) => r.model === m.key).length; if (n) mk(m.key, m.n + ". " + m.title, n); });
  }

  function card(r) {
    const m = BYKEY[r.model] || { title: r.title || r.model, url: "#", n: "?" };
    const c = el("article", "card h-item");
    const head = el("div", "h-head");
    const l = el("div", "h-title"); l.appendChild(el("span", "num sm", String(m.n))); const tt = el("div");
    tt.appendChild(el("b", "", m.title)); tt.appendChild(el("small", "", when(r.t))); l.appendChild(tt); head.appendChild(l);
    const act = el("div", "h-act");
    const again = el("a", "mini", "Run again"); again.href = m.url + "#again=" + r.id; act.appendChild(again);
    const del = el("button", "mini danger", "Delete"); del.type = "button"; del.onclick = () => { CSIHistory.remove(r.id); render(); }; act.appendChild(del);
    head.appendChild(act); c.appendChild(head);

    const idx = Math.max(0, r.classes.indexOf(r.predicted)), p = r.probs[idx];
    const res = el("div", "h-result");
    const badge = el("div", "h-badge", r.predicted); badge.style.color = COLORS[idx % COLORS.length]; res.appendChild(badge);
    const side = el("div", "h-side");
    side.appendChild(el("small", "", "Probability of “" + r.predicted + "”: " + (typeof p === "number" ? pct(p) : "–")));
    const bar = el("div", "h-stack");
    r.probs.forEach((q, i) => { const s = el("i"); s.style.width = (q * 100) + "%"; s.style.background = COLORS[i % COLORS.length]; s.title = r.classes[i] + " " + pct(q); bar.appendChild(s); });
    side.appendChild(bar);
    const leg = el("small", "h-leg", r.classes.map((cl, i) => cl + " " + pct(r.probs[i])).join("  ·  ")); side.appendChild(leg);
    res.appendChild(side); c.appendChild(res);

    const meta = el("div", "h-meta");
    if (r.dna) {
      meta.appendChild(el("span", "dna-code", r.dna.code));
      meta.appendChild(el("i", "tag dna-" + dnaClass(r.dna.label), r.dna.label));
      if (r.dna.of) meta.appendChild(el("small", "", r.dna.flagged + " of " + r.dna.of + " traits distinctive"));
    }
    if (r.strategy) meta.appendChild(el("span", "h-strat", "Strategy: " + r.strategy));
    c.appendChild(meta);

    const det = el("details", "more tight"); det.appendChild(el("summary", "", "Customer details and reasons"));
    const grid = el("div", "h-grid");
    (r.inputs || []).forEach((i) => { const d = el("div", "h-in"); d.appendChild(el("small", "", i.label)); d.appendChild(el("b", "", i.value)); grid.appendChild(d); });
    det.appendChild(grid);
    if (r.reading) det.appendChild(el("p", "hint", r.reading));
    if (r.drivers && r.drivers.length) det.appendChild(el("p", "hint", "Main reasons: " + r.drivers.join(", ") + "."));
    if (r.dna && r.dna.distinctive && r.dna.distinctive.length) det.appendChild(el("p", "hint", "Distinctive: " + r.dna.distinctive.join("; ") + "."));
    c.appendChild(det);
    return c;
  }

  function csvCell(v) { const s = String(v === undefined || v === null ? "" : v); return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; }
  function exportCsv() {
    const rows = [["time", "model", "predicted", "probabilities", "dna_code", "dna_profile", "strategy", "inputs"]];
    CSIHistory.all().forEach((r) => rows.push([r.t, (BYKEY[r.model] || {}).title || r.model, r.predicted,
      r.classes.map((c, i) => c + "=" + pct(r.probs[i])).join("; "), r.dna ? r.dna.code : "", r.dna ? r.dna.label : "", r.strategy || "",
      (r.inputs || []).map((i) => i.label + "=" + i.value).join("; ")]));
    const blob = new Blob(["\ufeff" + rows.map((r) => r.map(csvCell).join(",")).join("\r\n")], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "customer_history.csv";
    document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  function render() {
    const all = CSIHistory.all();
    if (filter !== "all" && !all.some((r) => r.model === filter)) filter = "all";
    tiles(all); modelCards(all); filters(all);
    const list = $("h-list"); list.innerHTML = "";
    const shown = filter === "all" ? all : all.filter((r) => r.model === filter);
    shown.forEach((r) => list.appendChild(card(r)));
    $("h-empty").hidden = all.length > 0;
    $("h-export").disabled = $("h-clear").disabled = all.length === 0;
    $("h-filter").parentElement.hidden = all.length === 0;
  }

  $("h-export").onclick = exportCsv;
  $("h-clear").onclick = (e) => {
    const b = e.currentTarget;
    if (confirmClear) { clearTimeout(confirmClear); confirmClear = null; CSIHistory.clear(); b.textContent = "Clear history"; render(); return; }
    b.textContent = "Click again to confirm";
    confirmClear = setTimeout(() => { confirmClear = null; b.textContent = "Clear history"; }, 4000);
  };
  render();
})();
