// Shared helpers for all RDS screens: login, API calls, header, live updates, notifications, formatting, pop-ups.
const RDS = (() => {
  // The technician tablet (/tablet/...) is a separate app: own login, technicians only, no menu to other screens.
  // It keeps its own login in the browser, so an admin logged in on the laptop is never carried over to the tablet.
  const TABLET = location.pathname.startsWith("/tablet/");
  const PREFIX = TABLET ? "rds_tab_" : "rds_";
  const store = {
    get(k) { try { return localStorage.getItem(PREFIX + k); } catch { return null; } },
    set(k, v) { try { v == null ? localStorage.removeItem(PREFIX + k) : localStorage.setItem(PREFIX + k, v); } catch {} },
  };

  const STATUS_LABEL = {
    requested: "Order placed", picking: "Being picked", ready: "Loaded in robot", en_route: "On the way",
    delivered: "Arrived", confirmed: "Received", finished: "Finished", cancelled: "Cancelled", edited: "Edited",
  };
  const STEPS = ["requested", "picking", "ready", "en_route", "delivered", "confirmed", "finished"];
  const ROBOT_STATE = {
    idle: "Free", loading: "Being loaded", en_route: "Driving", waiting: "Waiting at aircraft",
    returning: "Returning", error: "ERROR", charging: "Charging",
  };
  const ROLE_LABEL = { technician: "Technician", picker: "Picker", warehouse: "Warehouse", admin: "Admin" };

  // Which screens each role sees in the menu (admin sees everything)
  const NAV = [
    { href: "/order.html", label: "Order", roles: ["technician", "admin"] },
    { href: "/kitchen.html", label: "Pick screen", roles: ["picker", "warehouse", "admin"] },
    { href: "/robots.html", label: "Robot map", roles: ["picker", "admin"] },
    { href: "/stock.html", label: "Stock", roles: ["warehouse", "picker", "admin"] },
    { href: "/dashboard.html", label: "Overview", roles: ["admin"] },
    { href: "/amos.html", label: "AMOS", roles: ["admin"] },
    { href: "/admin.html", label: "Admin portal", roles: ["admin"] },
  ];

  function token() { return store.get("token"); }
  function user() { try { return JSON.parse(store.get("user")); } catch { return null; } }

  function homeFor(u) {
    if (TABLET) return "/tablet/app.html";
    return { technician: "/order.html", picker: "/kitchen.html", warehouse: "/stock.html", admin: "/" }[u?.role] || "/";
  }

  function toLogin() {
    store.set("token", null); store.set("user", null);
    location.href = TABLET ? "/tablet/" : "/?next=" + encodeURIComponent(location.pathname);
  }

  async function api(path, opts = {}) {
    const res = await fetch(path, {
      ...opts,
      headers: { "Content-Type": "application/json", Authorization: "Bearer " + (token() || ""), ...(opts.headers || {}) },
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    });
    if (res.status === 401 && path !== "/api/login") { toLogin(); throw new Error("login"); }
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      const msg = Array.isArray(err.detail) ? err.detail.map((d) => d.msg).join(", ") : err.detail;
      toast(msg || "Error", "error");
      throw new Error(msg);
    }
    return res.json();
  }

  // Call at the top of every screen. Sends you to the login if needed, or home if your role can't use this screen.
  function requireLogin(roles) {
    const u = user();
    if (!token() || !u) { toLogin(); throw new Error("login"); }
    if (TABLET && u.role !== "technician") { toLogin(); throw new Error("tablet"); }   // no admin rights on the tablet
    if (roles && u.role !== "admin" && !roles.includes(u.role)) { location.href = homeFor(u); throw new Error("role"); }
    return u;
  }

  async function logout() {
    try { await api("/api/logout", { method: "POST" }); } catch {}
    store.set("token", null); store.set("user", null);
    location.href = TABLET ? "/tablet/" : "/";
  }

  // Fills <header id="top"></header> with logo, menu, user and live dot
  function header(title) {
    const u = user();
    const el = document.getElementById("top");
    if (TABLET) {   // kiosk header: logo, name and log out only
      el.innerHTML = `
        <span class="brand"><span class="logo">${RDS.icon("plane")}</span><b>RDS</b></span>
        <span class="role">${RDS.icon("tablet")} Technician tablet</span>
        <span class="spacer"></span>
        ${u ? `<span class="who">${RDS.icon("user")} ${esc(u.name)}</span>
               <button class="ghost sm light" id="logout">${RDS.icon("logout")} Log out</button>` : ""}
        <span id="live" class="live"></span>`;
      document.getElementById("logout")?.addEventListener("click", logout);
      return;
    }
    const links = NAV.filter((n) => u && n.roles.includes(u.role))
      .map((n) => `<a href="${n.href}" class="${location.pathname === n.href ? "on" : ""}">${n.label}</a>`).join("");
    el.innerHTML = `
      <a class="brand" href="${homeFor(u)}"><span class="logo">${RDS.icon("plane")}</span><b>RDS</b></a>
      ${title && !NAV.some((n) => n.href === location.pathname) ? `<span class="role">${esc(title)}</span>` : ""}
      <nav>${links}</nav>
      <span class="spacer"></span>
      ${u ? `<span class="who">${esc(u.name)} · ${ROLE_LABEL[u.role] || u.role}</span>
             <button class="ghost sm light" id="logout">Log out</button>` : ""}
      <span id="live" class="live"></span>`;
    const b = document.getElementById("logout");
    if (b) b.onclick = logout;
  }

  // Live updates with auto-reconnect
  function live(onMessage) {
    const dot = () => document.getElementById("live");
    function connect() {
      const proto = location.protocol === "https:" ? "wss" : "ws";
      const ws = new WebSocket(`${proto}://${location.host}/ws?token=${encodeURIComponent(token() || "")}`);
      ws.onopen = () => { dot() && (dot().className = "live on"); };
      ws.onmessage = (e) => onMessage(JSON.parse(e.data));
      ws.onclose = (e) => {
        dot() && (dot().className = "live off");
        if (e.code === 4401) return toLogin();
        setTimeout(connect, 2000);
      };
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
    setTimeout(() => t.remove(), 5000);
  }

  // Pop-up window. Returns { el, close }. Clicking the dark background closes it.
  function modal(html, { wide = false } = {}) {
    const bg = document.createElement("div");
    bg.className = "modal-bg";
    bg.innerHTML = `<div class="modal ${wide ? "wide" : ""}"><button class="x" title="Close">${RDS.icon("x")}</button>${html}</div>`;
    document.body.appendChild(bg);
    const close = () => bg.remove();
    bg.onclick = (e) => { if (e.target === bg) close(); };
    bg.querySelector(".x").onclick = close;
    return { el: bg.querySelector(".modal"), close };
  }

  function dur(s) {
    if (s == null) return "–";
    s = Math.max(0, Math.round(s));
    const m = Math.floor(s / 60), r = s % 60;
    return m ? `${m} min ${String(r).padStart(2, "0")} s` : `${r} s`;
  }
  function mins(s) { return s == null ? "–" : s < 60 ? "< 1 min" : `${Math.round(s / 60)} min`; }
  function time(iso) { return new Date(iso).toLocaleTimeString("nl-NL", { hour: "2-digit", minute: "2-digit", second: "2-digit" }); }
  function hhmm(iso) { return new Date(iso).toLocaleTimeString("nl-NL", { hour: "2-digit", minute: "2-digit" }); }
  function ago(iso) { return (Date.now() - new Date(iso).getTime()) / 1000; }
  function esc(s) { return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

  function chip(o) {
    return `<span class="chip s-${o.status}">${STATUS_LABEL[o.status]}</span>` +
      (o.priority === "AOG" ? ` <span class="chip aog">AOG</span>` : "") +
      (o.source === "AMOS" ? ` <span class="chip amos">AMOS</span>` : "") +
      (o.prepacked ? ` <span class="chip pre">Pre-packed</span>` : "");
  }

  function progress(o, labels = false) {
    if (o.status === "cancelled") return `<div class="progress cancelled">Cancelled</div>`;
    const idx = STEPS.indexOf(o.status);
    return `<div class="progress ${labels ? "labels" : ""}">${STEPS.slice(0, labels ? 5 : 7).map((s, i) =>
      `<span class="${i <= idx ? "done" : ""} ${i === idx ? "now" : ""}" title="${STATUS_LABEL[s]}"><i></i>${labels ? STATUS_LABEL[s] : ""}</span>`).join("")}</div>`;
  }

  function battery(b) {
    const cls = b < 30 ? "low" : b < 60 ? "mid" : "";
    return `<span class="battery ${cls}" title="Battery ${b}%"><i style="width:${b}%"></i></span> ${b}%`;
  }

  // Download a file from the API (adds the login token)
  function download(path) { location.href = path + (path.includes("?") ? "&" : "?") + "token=" + encodeURIComponent(token() || ""); }

  return { api, live, toast, modal, dur, mins, time, hhmm, ago, esc, chip, progress, battery, download, header,
           requireLogin, logout, user, token, homeFor, store, TABLET, STATUS_LABEL, ROBOT_STATE, ROLE_LABEL };
})();
