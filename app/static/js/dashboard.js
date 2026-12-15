// Overview (big screen for the jury) – logic for dashboard.html
RDS.requireLogin(["admin"]);
RDS.header("Overview");
const $ = (id) => document.getElementById(id);
let locations = [], robots = [];

async function load() {
  const [k, orders] = await Promise.all([RDS.api("/api/kpis"), RDS.api("/api/orders")]);
  const tile = (v, l, cls = "") => `<div class="kpi ${cls}"><div class="v">${v}</div><div class="l">${l}</div></div>`;
  $("kpis").innerHTML = tile(k.active + (k.aog_open ? ` <small>(${k.aog_open} AOG)</small>` : ""), "Active orders") +
    tile(k.delivered, "Delivered") + tile(k.avg_delivery_s != null ? RDS.dur(k.avg_delivery_s) : "–", "Avg. delivery time (demo)") +
    tile(Math.round(k.time_saved_s / 60) + " min", "Technician time saved*") +
    tile(`${k.robots_busy}/${k.robots_total}`, "Robots busy" + (k.robots_error ? ` · ${k.robots_error} error` : ""), k.robots_error ? "bad" : "") +
    tile(k.from_amos, "Orders loaded from AMOS");
  $("assume").textContent = `* Per delivered order: the technician would have walked to the warehouse and back at ${k.assumptions.walk_speed_m_s} m/s ` +
    `and waited ${k.assumptions.counter_wait_s / 60} min at the counter. Robots drive ${k.assumptions.demo_speed}× faster than real in this demo. ` +
    `To be replaced by measured values from the timed trial.`;

  const active = orders.filter((o) => !["confirmed", "finished", "cancelled"].includes(o.status));
  $("active").innerHTML = active.map((o) => `<tr>
    <td class="mono">${o.code}</td><td>${RDS.esc(o.location.id)}</td><td>${RDS.esc(o.technician)}</td>
    <td>${RDS.chip(o)}${RDS.progress(o)}</td><td>${RDS.esc(o.robot || "–")}</td></tr>`).join("")
    || `<tr><td colspan="5" class="empty">No active orders</td></tr>`;

  const events = orders.flatMap((o) => o.events.map((e) => ({ ...e, o })))
    .sort((a, b) => b.at.localeCompare(a.at)).slice(0, 30);
  $("feed").innerHTML = events.map((e) =>
    `<li><span class="t">${RDS.time(e.at)}</span><b>${e.o.code}</b> ${(RDS.STATUS_LABEL[e.status] || e.status).toLowerCase()}
     · ${RDS.esc(e.actor)} <span class="meta">(${RDS.esc(e.o.location.id)})</span></li>`).join("")
    || `<li class="empty">Waiting for the first order…</li>`;
}

async function loadPredict() {
  const p = await RDS.api("/api/predictions");
  $("predict").innerHTML = p.kits.slice(0, 6).map((k) => `<div class="p-row">
    <span class="with-ic">${RDS.icon(k.icon)} ${RDS.esc(k.name)}${k.on_shelf ? ' <span class="chip pre">Pre-packed</span>' : ""}</span>
    <span class="p-bar"><i style="width:${Math.round(k.probability * 100)}%"></i></span><b>${Math.round(k.probability * 100)}%</b></div>`).join("");
}

const drawMap = () => RDS.map($("map"), { locations, robots });

(async () => {
  locations = (await RDS.api("/api/catalog")).locations;
  robots = await RDS.api("/api/robots");
  drawMap(); load(); loadPredict();
  setInterval(loadPredict, 30000);
  RDS.live((m) => {
    if (m.type === "reset") return location.reload();
    if (m.type === "robots") { robots = m.robots; drawMap(); return; }
    if (m.type === "order") load();
    if (m.type === "prepacks") loadPredict();
  });
})();
