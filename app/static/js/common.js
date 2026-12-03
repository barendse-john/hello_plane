// Shared helpers for all Hello Plane screens
const HP = (() => {
  const store = {
    get(k) { try { return localStorage.getItem("hp_" + k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem("hp_" + k, v); } catch {} },
  };

  const STATUS_LABEL = {
    requested: "Requested", picking: "Picking", ready: "Ready for pickup",
    en_route: "En route", delivered: "Delivered", confirmed: "Confirmed", cancelled: "Cancelled",
  };
  const STEPS = ["requested", "picking", "ready", "en_route", "delivered", "confirmed"];

  let pin = store.get("pin") || "";

  async function api(path, opts = {}) {
    const res = await fetch(path, {
      ...opts,
      headers: { "Content-Type": "application/json", "X-HP-PIN": pin, ...(opts.headers || {}) },
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    });
    if (res.status === 401) {
      pin = prompt("Demo PIN") || "";
      store.set("pin", pin);
      return api(path, opts);
    }
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      toast(err.detail || "Error", "error");
      throw new Error(err.detail);
    }
    return res.json();
  }

  // Live updates with auto-reconnect
  function live(onMessage) {
    const dot = document.getElementById("live");
    function connect() {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      const ws = new WebSocket(`${proto}://${location.host}/ws?pin=${encodeURIComponent(pin)}`);
      ws.onopen = () => { dot && (dot.className = "live on"); };
      ws.onmessage = (e) => onMessage(JSON.parse(e.data));
      ws.onclose = () => { dot && (dot.className = "live off"); setTimeout(connect, 2000); };
      const ping = setInterval(() => ws.readyState === 1 ? ws.send("ping") : clearInterval(ping), 25000);
    }
    connect();
  }

  function toast(msg, kind = "info") {
    let box = document.getElementById("toasts");
    if (!box) { box = document.createElement("div"); box.id = "toasts"; document.body.appendChild(box); }
    const t = document.createElement("div");
    t.className = "toast " + kind;
    t.textContent = msg;
    box.appendChild(t);
    setTimeout(() => t.remove(), 4500);
  }

  function dur(s) {
    if (s == null) return "–";
    s = Math.round(s);
    const m = Math.floor(s / 60), r = s % 60;
    return m ? `${m} min ${String(r).padStart(2, "0")} s` : `${r} s`;
  }
  function time(iso) { return new Date(iso).toLocaleTimeString("nl-NL", { hour: "2-digit", minute: "2-digit", second: "2-digit" }); }
  function esc(s) { return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

  function chip(o) {
    return `<span class="chip s-${o.status}">${STATUS_LABEL[o.status]}</span>` +
      (o.priority === "AOG" ? ` <span class="chip aog">AOG</span>` : "");
  }

  function progress(o) {
    if (o.status === "cancelled") return `<div class="progress cancelled">Cancelled</div>`;
    const idx = STEPS.indexOf(o.status);
    return `<div class="progress">${STEPS.map((s, i) =>
      `<span class="${i <= idx ? "done" : ""}" title="${STATUS_LABEL[s]}">${STATUS_LABEL[s]}</span>`).join("")}</div>`;
  }

  // "Who am I" picker, remembered per role
  function userPicker(select, users, role, onChange) {
    const list = users.filter((u) => u.role === role);
    select.innerHTML = list.map((u) => `<option value="${u.id}">${esc(u.name)}</option>`).join("");
    const saved = store.get("user_" + role);
    if (saved && list.some((u) => String(u.id) === saved)) select.value = saved;
    select.onchange = () => { store.set("user_" + role, select.value); onChange && onChange(+select.value); };
    return +select.value;
  }

  return { api, live, toast, dur, time, esc, chip, progress, userPicker, STATUS_LABEL, store };
})();
