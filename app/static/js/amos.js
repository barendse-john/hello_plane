// Mock AMOS screen – logic for amos.html
RDS.requireLogin(["admin"]);
RDS.header("AMOS (mock)");
const $ = (id) => document.getElementById(id);

async function load() {
  const [w, r] = await Promise.all([RDS.api("/api/amos/work-orders"), RDS.api("/api/amos/issues.json")]);
  $("info").textContent = `RDS checks AMOS every ${w.sync_s} s. A delivery order is created automatically ${w.lead_min} min before the work starts.` +
    (w.last_sync ? ` Last check ${RDS.time(w.last_sync)}.` : "");
  $("wos").innerHTML = w.work_orders.map((x) => `<tr><td class="mono">${x.wo}</td><td>${x.task_card_id}<div class="meta">${RDS.esc(x.title)}</div></td>
    <td>${x.ata}</td><td>${x.aircraft}</td><td>${x.location_id}</td><td>${RDS.esc(x.technician)}</td><td>${RDS.hhmm(x.planned_start)}</td>
    <td class="with-ic">${x.icon ? RDS.icon(x.icon) : ""} ${RDS.esc(x.kit_name || "")}</td>
    <td>${x.status === "loaded" ? `<span class="chip s-delivered">Sent to RDS → ${x.order_code}</span>`
      : x.status === "cancelled" ? `<span class="chip s-cancelled">Cancelled</span>` : `<span class="chip">Waiting · sends at ${RDS.hhmm(x.loads_at)}</span>`}</td></tr>`).join("");
  $("rows").innerHTML = r.records.map((x) => `<tr>
    <td class="mono">${x.RDS_ORDER}</td><td class="mono">${RDS.esc(x.WO_REF)}</td><td>${x.ATA}</td><td>${RDS.esc(x.AC_REG)}</td><td>${x.LOCATION}</td>
    <td class="mono">${RDS.esc(x.PART_NO)}</td><td>${RDS.esc(x.DESCRIPTION)}</td><td>${x.TYPE}</td><td class="num">${x.QTY}</td>
    <td>${RDS.esc(x.ISSUED_BY)}</td><td>${RDS.esc(x.DELIVERED_BY)}</td><td>${RDS.esc(x.RECEIVED_BY) || '<span class="meta">pending</span>'}</td>
    <td class="mono">${RDS.time(x.DELIVERED_AT)}</td></tr>`).join("") || `<tr><td colspan="13" class="empty">No deliveries yet</td></tr>`;
}

$("sync").onclick = async () => { const r = await RDS.api("/api/amos/sync", { method: "POST" }); RDS.toast(r.created.length ? `Sent ${r.created.join(", ")}` : "Nothing new"); load(); };
$("csv").onclick = () => RDS.download("/api/amos/issues.csv");
$("json").onclick = () => window.open("/api/amos/issues.json?token=" + encodeURIComponent(RDS.token()), "_blank");

load();
RDS.live((m) => (m.type === "reset" ? location.reload() : (m.type === "order" || m.type === "amos") && load()));
