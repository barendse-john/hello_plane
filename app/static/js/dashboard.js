// Dashboard screen – logic for dashboard.html
const $ = (id) => document.getElementById(id);

async function load() {
  const [k, orders] = await Promise.all([HP.api("/api/kpis"), HP.api("/api/orders")]);
  $("k-active").textContent = k.active + (k.aog_open ? ` (${k.aog_open} AOG)` : "");
  $("k-delivered").textContent = k.delivered;
  $("k-avg").textContent = k.avg_delivery_s != null ? HP.dur(k.avg_delivery_s) : "–";
  $("k-saved").textContent = Math.round(k.time_saved_s / 60) + " min";
  $("assume").textContent = `* Estimate per delivered order: walk to and from the magazine at ${k.assumptions.walk_speed_m_s} m/s ` +
    `+ ${k.assumptions.counter_wait_s / 60} min waiting at the counter. To be replaced by measured values from the timed trial.`;

  const active = orders.filter((o) => !["confirmed", "cancelled"].includes(o.status));
  $("active").innerHTML = active.map((o) => `<tr>
    <td class="mono">${o.code}</td><td>${HP.esc(o.stand?.id)}</td><td>${HP.esc(o.technician)}</td>
    <td>${HP.chip(o)}${HP.progress(o)}</td><td>${HP.esc(o.runner || "–")}</td></tr>`).join("")
    || `<tr><td colspan="5" class="empty">No active orders</td></tr>`;

  const events = orders.flatMap((o) => o.events.map((e) => ({ ...e, o })))
    .sort((a, b) => b.at.localeCompare(a.at)).slice(0, 40);
  $("feed").innerHTML = events.map((e) =>
    `<li><span class="t">${HP.time(e.at)}</span><b>${e.o.code}</b> ${HP.STATUS_LABEL[e.status].toLowerCase()}
     by ${HP.esc(e.user)} <span class="meta">(${HP.esc(e.o.stand?.id)})</span></li>`).join("")
    || `<li class="empty">Waiting for the first order…</li>`;
}

$("reset").onclick = async () => {
  if (confirm("Delete all orders and restart the demo?")) await HP.api("/api/reset", { method: "POST" });
};

load();
HP.live((m) => (m.type === "reset" ? location.reload() : load()));
