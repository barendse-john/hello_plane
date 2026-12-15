// Admin portal – logic for admin.html
const me = RDS.requireLogin(["admin"]);
RDS.header("Admin portal");
const $ = (id) => document.getElementById(id);
let tab = location.hash.slice(1) || "overview";

function show(t) {
  tab = t;
  history.replaceState(null, "", "#" + t);
  document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.tab === t));
  document.querySelectorAll("[data-panel]").forEach((p) => (p.hidden = p.dataset.panel !== t));
  ({ overview: loadKpis, users: loadUsers, robots: loadRobots, amos: loadAmos, demo: loadAuto })[t]();
}
document.querySelectorAll("#tabs button").forEach((b) => (b.onclick = () => show(b.dataset.tab)));

async function loadKpis() {
  const k = await RDS.api("/api/kpis");
  const tile = (v, l, cls = "") => `<div class="kpi ${cls}"><div class="v">${v}</div><div class="l">${l}</div></div>`;
  $("kpis").innerHTML = tile(k.active, "Active orders") + tile(k.delivered, "Delivered") +
    tile(k.avg_delivery_s != null ? RDS.dur(k.avg_delivery_s) : "–", "Avg. delivery time") +
    tile(`${k.robots_busy}/${k.robots_total}`, "Robots busy") + tile(k.robots_error, "Robot errors", k.robots_error ? "bad" : "") +
    tile(k.from_amos, "Orders from AMOS") + tile(k.prepacked_ready, "Ready-packed kits") + tile(k.low_stock, "Items low on stock", k.low_stock ? "bad" : "");
}

async function loadUsers() {
  const users = await RDS.api("/api/users");
  $("users").innerHTML = users.map((u) => `<tr class="${u.active ? "" : "off"}">
    <td><b>${RDS.esc(u.name)}</b></td><td class="mono">${RDS.esc(u.username)}</td>
    <td><select data-role="${u.id}" ${u.id === me.id ? "disabled" : ""}>${["technician", "picker", "warehouse", "admin"].map((r) =>
      `<option ${r === u.role ? "selected" : ""}>${r}</option>`).join("")}</select></td>
    <td>${u.active ? "Active" : "Switched off"}</td>
    <td class="row-act"><button class="ghost sm" data-pw="${u.id}">New password</button>
      ${u.id === me.id ? "" : `<button class="${u.active ? "danger" : "ghost"} sm" data-active="${u.id}" data-v="${u.active ? 0 : 1}">${u.active ? "Switch off" : "Switch on"}</button>`}</td></tr>`).join("");
}

async function loadRobots() {
  const robots = await RDS.api("/api/robots");
  $("robots").innerHTML = robots.map((r) => `<tr><td><b>${r.name}</b></td><td>${r.kind}</td>
    <td><span class="chip rs-${r.state}">${RDS.ROBOT_STATE[r.state]}</span>${r.error ? `<div class="meta red">${RDS.esc(r.error)}</div>` : ""}</td>
    <td>${RDS.battery(r.battery)}</td><td>${r.order_code ? `${r.order_code} → ${RDS.esc(r.destination)}` : "–"}</td><td>${r.odometer_km} km</td>
    <td class="row-act">${r.state === "error" ? `<button class="green sm" data-fix="${r.id}">Clear error</button>`
      : `<button class="danger sm" data-err="${r.id}">Simulate error</button>`}</td></tr>`).join("");
}

async function loadAmos() {
  const r = await RDS.api("/api/amos/work-orders");
  $("amos-info").textContent = `RDS checks AMOS every ${r.sync_s} s and creates the delivery order ${r.lead_min} min before a work order starts.` +
    (r.last_sync ? ` Last check: ${RDS.time(r.last_sync)}.` : "");
  $("wos").innerHTML = r.work_orders.map((w) => `<tr><td class="mono">${w.wo}</td><td>${w.task_card_id}<div class="meta">${RDS.esc(w.title)}</div></td>
    <td>${w.aircraft}</td><td>${w.location_id}</td><td>${RDS.esc(w.technician)}</td><td>${RDS.hhmm(w.planned_start)}</td>
    <td class="with-ic">${w.icon ? RDS.icon(w.icon) : ""} ${RDS.esc(w.kit_name || "")}</td>
    <td>${w.status === "loaded" ? `<span class="chip s-delivered">Loaded → ${w.order_code}</span>` : w.status === "cancelled" ? `<span class="chip s-cancelled">Cancelled</span>`
      : `<span class="chip">Planned · loads ${RDS.hhmm(w.loads_at)}</span>`}</td>
    <td>${w.status === "planned" ? `<button class="sm" data-load="${w.wo}">Load now</button>` : ""}</td></tr>`).join("");
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.err) { await RDS.api(`/api/robots/${b.dataset.err}/error`, { method: "POST", body: {} }); loadRobots(); }
  if (b.dataset.fix) { await RDS.api(`/api/robots/${b.dataset.fix}/resolve`, { method: "POST" }); loadRobots(); }
  if (b.dataset.load) { const r = await RDS.api(`/api/amos/load/${b.dataset.load}`, { method: "POST" }); RDS.toast(`Loaded as ${r.created.join(", ")}`, "success"); loadAmos(); }
  if (b.dataset.pw) {
    const pw = prompt("New password (at least 4 characters)");
    if (pw) { await RDS.api(`/api/users/${b.dataset.pw}`, { method: "PATCH", body: { password: pw } }); RDS.toast("Password changed", "success"); }
  }
  if (b.dataset.active) { await RDS.api(`/api/users/${b.dataset.active}`, { method: "PATCH", body: { active: b.dataset.v === "1" } }); loadUsers(); }
  if (b.id === "amos-sync") { const r = await RDS.api("/api/amos/sync", { method: "POST" }); RDS.toast(r.created.length ? `Loaded ${r.created.join(", ")}` : "Nothing new in AMOS"); loadAmos(); }
  if (b.id === "reset" && confirm("Reset the whole demo? All orders are deleted.")) { await RDS.api("/api/reset", { method: "POST" }); }
});
document.addEventListener("change", async (e) => {
  if (e.target.dataset.role) {
    await RDS.api(`/api/users/${e.target.dataset.role}`, { method: "PATCH", body: { role: e.target.value } });
    RDS.toast("Role changed", "success");
  }
});
$("add-user").onsubmit = async (e) => {
  e.preventDefault();
  try {
    await RDS.api("/api/users", { method: "POST", body: { name: $("u-name").value, username: $("u-username").value,
      role: $("u-role").value, password: $("u-pw").value } });
    RDS.toast("User added", "success"); e.target.reset(); loadUsers();
  } catch {}
};

show(tab);
RDS.live((m) => {
  if (m.type === "reset") { RDS.toast("Demo reset", "success"); return show(tab); }
  if (tab === "robots" && m.type === "robots") loadRobots();
  if (tab === "amos" && (m.type === "amos" || m.type === "order")) loadAmos();
  if (tab === "overview" && m.type === "order") loadKpis();
});

// Auto warehouse (demo mode)
async function loadAuto() {
  const r = await RDS.api("/api/autopilot");
  document.getElementById("autopilot").checked = r.on;
  document.getElementById("autopilot-txt").textContent = r.on ? "On – orders are picked and sent automatically" : "Off – pickers handle orders on the pick screen";
}
document.getElementById("autopilot").addEventListener("change", async (e) => {
  await RDS.api("/api/autopilot", { method: "POST", body: { on: e.target.checked } });
  loadAuto();
});
