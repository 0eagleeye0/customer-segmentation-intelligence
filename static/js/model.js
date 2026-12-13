(function () {
  const $ = (id) => document.getElementById(id);
  const form = $("cust-form"), box2 = $("box2"), ws = $("workspace"), btn = $("go"), errBox = $("form-error");
  const COLORS = ["#4C78A8", "#F58518", "#54A24B", "#E45756"];

  function clearErrors() {
    errBox.hidden = true;
    form.querySelectorAll(".fld").forEach((f) => { f.classList.remove("bad"); f.querySelector(".ferr").textContent = ""; });
  }

  function showErrors(errors, message) {
    let first = null;
    for (const [name, msg] of Object.entries(errors || {})) {
      const f = form.querySelector('.fld[data-name="' + CSS.escape(name) + '"]');
      if (!f) continue;
      f.classList.add("bad"); f.querySelector(".ferr").textContent = msg;
      const det = f.closest("details"); if (det) det.open = true;
      first = first || f;
    }
    errBox.textContent = message || "Please fix the highlighted fields.";
    errBox.hidden = false;
    if (first) first.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  function td(text, cls) { const c = document.createElement("td"); c.textContent = text; if (cls) c.className = cls; return c; }

  function render(d) {
    $("r-pred").textContent = d.predicted;
    $("r-pred").style.color = COLORS[d.best % COLORS.length];
    $("r-reading").textContent = d.reading;
    const w = $("r-warn"); w.innerHTML = "";
    d.warnings.forEach((t) => { const a = document.createElement("div"); a.className = "alert warn"; a.textContent = t; w.appendChild(a); });
    const st = d.strategy, sbox = $("strategy");
    sbox.hidden = !st;
    if (st) {
      $("st-title").textContent = st.title; $("st-summary").textContent = st.summary;
      const ul = $("st-actions"); ul.innerHTML = "";
      st.actions.forEach((a) => { const li = document.createElement("li"); li.textContent = a; ul.appendChild(li); });
      $("st-note").hidden = !st.note; $("st-note").textContent = st.note || "";
      $("st-drivers").textContent = st.drivers.length ? "Main reasons for this customer: " + st.drivers.join(", ") + "." : "";
      $("st-evidence").textContent = st.evidence ? "Evidence: " + st.evidence : "";
    }
    $("ch-probs").src = d.charts.probs;
    $("ch-factors").src = d.charts.factors;
    $("cmp-wrap").hidden = !d.charts.compare;
    if (d.charts.compare) $("ch-compare").src = d.charts.compare;

    const t = $("r-table"); t.innerHTML = "";
    const head = t.insertRow();
    ["Trait", "Your customer"].concat(d.table.classes).forEach((h) => { const th = document.createElement("th"); th.textContent = h; head.appendChild(th); });
    d.table.rows.forEach((r) => {
      const tr = t.insertRow();
      tr.appendChild(td(r.feature)); tr.appendChild(td(r.you, "you"));
      r.cells.forEach((c) => tr.appendChild(td(c.text, c.hit ? "hit" : "")));
    });
    const size = t.insertRow();
    size.appendChild(td("Customers in training data")); size.appendChild(td("–"));
    d.table.sizes.forEach((s) => size.appendChild(td(s)));

    window.LAST_PREDICTION = d.context;        // the chatbot can now explain this result
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault(); clearErrors();
    const values = {};
    new FormData(form).forEach((v, k) => (values[k] = v));
    btn.disabled = true; const label = btn.textContent; btn.textContent = "Predicting…";
    try {
      const r = await fetch(form.dataset.url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ values }) });
      const d = await r.json();
      if (!r.ok || !d.ok) { showErrors(d.errors, d.message); return; }
      render(d);
      const saved = window.CSIHistory && CSIHistory.add({
        model: form.dataset.model, title: form.dataset.title, values, inputs: d.inputs, predicted: d.predicted,
        classes: d.classes, probs: d.probs, reading: d.reading, strategy: d.strategy ? d.strategy.title : null,
        drivers: d.factors.slice(0, 3).map((f) => f.feature + " = " + f.value), dna: d.dna });
      $("r-saved").hidden = false;
      $("r-saved-text").textContent = saved ? "✓ Saved to your Customer DNA history." : "Could not save: your browser blocks local storage.";
      box2.hidden = false; ws.dataset.state = "result";
      selectTab("cust");
      box2.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) {
      showErrors({}, "Could not reach the server. Is app.py still running?");
    } finally { btn.disabled = false; btn.textContent = label; }
  });

  function selectTab(name) {
    document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("on", t.dataset.tab === name));
    $("pane-cust").hidden = name !== "cust"; $("pane-perf").hidden = name !== "perf";
  }
  document.querySelectorAll(".tab").forEach((t) => (t.onclick = () => selectTab(t.dataset.tab)));
  form.addEventListener("reset", () => setTimeout(clearErrors, 0));

  // "Run again" from the history page: refill the form and predict
  const again = location.hash.match(/^#again=(\w+)$/);
  if (again && window.CSIHistory) {
    const rec = CSIHistory.get(again[1]);
    if (rec && rec.model === form.dataset.model) {
      Object.entries(rec.values || {}).forEach(([k, v]) => { const f = form.elements[k]; if (f) f.value = v; });
      history.replaceState(null, "", location.pathname);
      form.requestSubmit();
    }
  }
})();
