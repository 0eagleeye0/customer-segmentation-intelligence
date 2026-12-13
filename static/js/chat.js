(function () {
  const $ = (id) => document.getElementById(id);
  const panel = $("chat"), log = $("chat-log"), input = $("chat-input"), form = $("chat-form"), send = $("chat-send");
  let busy = false;

  $("chat-fab").onclick = () => { panel.hidden = !panel.hidden; if (!panel.hidden) input.focus(); };
  $("chat-close").onclick = () => (panel.hidden = true);

  function add(text, cls) {
    const d = document.createElement("div");
    d.className = "msg " + cls; d.dir = "auto"; d.textContent = text;   // textContent: never inject HTML
    log.appendChild(d); log.scrollTop = log.scrollHeight; return d;
  }

  async function ask(text) {
    if (busy || !text.trim()) return;
    busy = true; send.disabled = true;
    add(text, "user"); input.value = ""; input.style.height = "auto";
    $("chat-chips").hidden = true;
    const wait = add("…", "bot typing");
    try {
      const r = await fetch(window.CHAT_URL, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, context: window.LAST_PREDICTION || null }),
      });
      const d = await r.json();
      wait.className = "msg bot" + (d.ok ? "" : " err"); wait.textContent = d.answer || "No answer received.";
    } catch (e) {
      wait.className = "msg bot err"; wait.textContent = "Could not reach the server.";
    }
    busy = false; send.disabled = false; log.scrollTop = log.scrollHeight; input.focus();
  }

  form.addEventListener("submit", (e) => { e.preventDefault(); ask(input.value); });
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(input.value); } });
  input.addEventListener("input", () => { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 110) + "px"; });
  document.querySelectorAll("#chat-chips button").forEach((b) => (b.onclick = () => ask(b.textContent)));
  $("chat-reset").onclick = async () => {
    try { await fetch(window.CHAT_RESET_URL, { method: "POST" }); } catch (e) {}
    log.innerHTML = ""; add("New conversation started. Ask me anything.", "bot"); $("chat-chips").hidden = false;
  };

  // click any gallery image to enlarge
  const lb = $("lightbox");
  document.addEventListener("click", (e) => {
    const img = e.target.closest(".gallery img");
    if (img) { lb.querySelector("img").src = img.src; lb.hidden = false; }
    else if (e.target.closest("#lightbox")) lb.hidden = true;
  });
})();
