/* Profit calculator: everything the slider shows is computed here from one precomputed curve.
   The curve = unseen test customers ranked by model score (share contacted -> share of target customers found). */
(function (root) {
  "use strict";

  /** Numbers for contacting the top share index k (0..100). inp = {cost, gain, rate (0..1), list} */
  function calc(d, inp, k) {
    const targets = inp.list * d.pos_rate;
    const contacted = inp.list * d.share[k] / 100;
    const found = targets * d.found[k];
    const cost = contacted * inp.cost;
    const gross = found * inp.gain * inp.rate;
    const randFound = targets * d.share[k] / 100;
    return { contacted, found, cost, gross, net: gross - cost, randFound, randNet: randFound * inp.gain * inp.rate - cost, targets };
  }

  /** Net profit for every share, the best share (largest share among ties) and whether any share is profitable. */
  function summary(d, inp) {
    const nets = [], rand = [];
    for (let k = 0; k < d.share.length; k++) { const c = calc(d, inp, k); nets.push(c.net); rand.push(c.randNet); }
    let bk = 0, bv = -Infinity;
    for (let k = 0; k < nets.length; k++) if (nets[k] >= bv - 1e-9 * Math.max(1, Math.abs(bv))) { bv = nets[k]; bk = k; }
    return { nets, rand, bestK: bk, bestNet: bv, profitable: bv > 1e-9 };
  }

  function fmt(n, dec) {
    if (!isFinite(n)) return "–";
    const a = Math.abs(n);
    if (a >= 1e9) return (n / 1e9).toFixed(2) + "B";
    if (a >= 1e6) return (n / 1e6).toFixed(2) + "M";
    return n.toLocaleString("en-US", { maximumFractionDigits: dec || 0 });
  }

  function niceTicks(lo, hi, count) {
    const raw = (hi - lo) / count, mag = Math.pow(10, Math.floor(Math.log10(raw || 1)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) || mag * 10;
    const out = []; for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(Math.abs(v) < step / 1e6 ? 0 : v);
    return out;
  }

  const api = { calc, summary, fmt, niceTicks };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.ProfitCalc = api;
  if (typeof document === "undefined") return;

  /* ------------------------------------------------------------ browser part */
  function init() {
    const box = document.getElementById("profit"), dataEl = document.getElementById("profit-data");
    if (!box || !dataEl) return;
    const P = JSON.parse(dataEl.textContent);
    if (!P.available) return;
    const $ = (id) => document.getElementById(id);
    const L = P.labels;
    $("pf-found-label").textContent = L.found;

    function read() {
      const get = (id, def) => { const v = $(id).value.trim(); return v === "" ? def : Number(v); };
      const inp = { cost: get("pf-cost", NaN), gain: get("pf-gain", NaN), rate: get("pf-rate", 100) / 100, list: get("pf-list", 10000) };
      const ok = [inp.cost, inp.gain, inp.rate, inp.list].every((v) => isFinite(v) && v >= 0) && inp.rate <= 1 && inp.list >= 1;
      return ok ? inp : null;
    }

    function chart(inp, S, k) {
      const W = 760, H = 330, m = { l: 70, r: 18, t: 16, b: 44 };
      let lo = Math.min(0, ...S.nets, ...S.rand), hi = Math.max(0, ...S.nets, ...S.rand);
      if (hi - lo < 1e-9) hi = lo + 1;
      const pad = (hi - lo) * 0.08; lo -= pad; hi += pad;
      const x = (v) => m.l + (W - m.l - m.r) * v / 100;
      const y = (v) => m.t + (H - m.t - m.b) * (1 - (v - lo) / (hi - lo));
      const line = (arr) => arr.map((v, i) => (i ? "L" : "M") + x(i).toFixed(1) + " " + y(v).toFixed(1)).join("");
      let s = "";
      niceTicks(lo, hi, 5).forEach((t) => {
        s += `<line class="pf-grid" x1="${m.l}" x2="${W - m.r}" y1="${y(t)}" y2="${y(t)}"/><text class="pf-txt" x="${m.l - 8}" y="${y(t) + 4}" text-anchor="end">${fmt(t)}</text>`;
      });
      [0, 20, 40, 60, 80, 100].forEach((t) => {
        s += `<text class="pf-txt" x="${x(t)}" y="${H - m.b + 18}" text-anchor="middle">${t}%</text>`;
      });
      s += `<text class="pf-txt" x="${(m.l + W - m.r) / 2}" y="${H - 6}" text-anchor="middle">Share of customers contacted (highest model score first)</text>`;
      s += `<line class="pf-zero" x1="${m.l}" x2="${W - m.r}" y1="${y(0)}" y2="${y(0)}"/>`;
      s += `<path class="pf-rand" d="${line(S.rand)}"/><path class="pf-line" d="${line(S.nets)}"/>`;
      if (S.profitable) s += `<circle class="pf-best" cx="${x(S.bestK)}" cy="${y(S.bestNet)}" r="6"/><text class="pf-besttxt" x="${x(S.bestK)}" y="${y(S.bestNet) - 11}" text-anchor="middle">best ${S.bestK}%</text>`;
      s += `<line class="pf-cur" x1="${x(k)}" x2="${x(k)}" y1="${m.t}" y2="${H - m.b}"/><circle class="pf-curdot" cx="${x(k)}" cy="${y(S.nets[k])}" r="5.5"/>`;
      s += `<g transform="translate(${m.l + 10},${m.t + 6})"><rect class="pf-legbg" width="238" height="52" rx="8"/>` +
           `<line class="pf-line" x1="10" x2="34" y1="17" y2="17"/><text class="pf-txt2" x="42" y="21">Model ranking</text>` +
           `<line class="pf-rand" x1="10" x2="34" y1="37" y2="37"/><text class="pf-txt2" x="42" y="41">Contacting at random</text></g>`;
      $("pf-chart").innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Net profit against the share of customers contacted">${s}</svg>`;
    }

    function render() {
      const inp = read(), msg = $("pf-error"), out = $("pf-out");
      if (!inp) { msg.hidden = false; out.style.opacity = .35; return; }
      msg.hidden = true; out.style.opacity = 1;
      const k = Number($("pf-share").value), c = calc(P, inp, k), S = summary(P, inp), all = S.nets[100];
      $("pf-share-val").textContent = k + "%";
      $("pf-contacted").textContent = fmt(c.contacted);
      $("pf-found").textContent = fmt(c.found);
      $("pf-found-of").textContent = "of about " + fmt(c.targets) + " in your list";
      $("pf-total-cost").textContent = fmt(c.cost);
      $("pf-gross").textContent = fmt(c.gross);
      const net = $("pf-net"); net.textContent = fmt(c.net); net.className = c.net > 0 ? "pos" : (c.net < 0 ? "neg" : "");
      $("pf-all").textContent = fmt(all);
      const diff = c.net - all; $("pf-diff").textContent = (diff >= 0 ? "+" : "−") + fmt(Math.abs(diff)) + " vs contacting everyone";
      const cut = P.cutoff[k];
      $("pf-cutoff").textContent = cut === null ? "Nobody is contacted." : "Contact customers whose model score is at least " + (cut * 100).toFixed(1) + "%.";

      const v = $("pf-verdict");
      if (!S.profitable) {
        v.className = "verdict bad";
        v.textContent = "No share is profitable with these numbers: a contact costs more than it brings back, even for the customers the model ranks highest. Try a lower cost or a higher profit.";
      } else {
        v.className = "verdict good";
        const best = calc(P, inp, S.bestK);
        v.textContent = S.bestK === 100
          ? "With these numbers, contacting everyone is the best choice (net profit " + fmt(S.bestNet) + ")."
          : "Best choice: contact the top " + S.bestK + "% (" + fmt(best.contacted) + " customers). Net profit " + fmt(S.bestNet) +
            ", compared with " + fmt(all) + " if you contact everyone.";
      }
      $("pf-best-btn").disabled = !S.profitable;
      $("pf-best-btn").dataset.k = S.bestK;
      chart(inp, S, k);
    }

    $("pf-box").addEventListener("input", render);
    $("pf-best-btn").addEventListener("click", (e) => { $("pf-share").value = e.currentTarget.dataset.k; render(); });
    render();
  }
  document.addEventListener("DOMContentLoaded", init);
})(typeof window !== "undefined" ? window : globalThis);
