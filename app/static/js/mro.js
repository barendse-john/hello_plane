// Mro screen – logic for mro.html
async function load() {
  const { records } = await HP.api("/api/export/mro.json");
  document.getElementById("rows").innerHTML = records.map((r) => `<tr>
    <td class="mono">${r.HP_ORDER}</td><td class="mono">${HP.esc(r.WO_REF)}</td><td>${HP.esc(r.ATA)}</td><td>${HP.esc(r.AC_REG)}</td>
    <td>${HP.esc(r.LOCATION)}</td><td class="mono">${HP.esc(r.PART_NO)}</td><td>${HP.esc(r.DESCRIPTION)}</td><td>${r.TYPE}</td>
    <td>${r.QTY}</td><td>${HP.esc(r.ISSUED_BY)}</td><td>${HP.esc(r.DELIVERED_BY)}</td>
    <td>${r.RECEIVED_BY ? HP.esc(r.RECEIVED_BY) : '<span class="meta">pending</span>'}</td><td>${HP.time(r.DELIVERED_AT)}</td></tr>`).join("")
    || `<tr><td colspan="13" class="empty">No delivered orders yet</td></tr>`;
}
load();
HP.live(() => load());
