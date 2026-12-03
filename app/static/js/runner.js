// Runner screen – logic for runner.html
let me;
const $ = (id) => document.getElementById(id);

async function move(id, status) {
  await HP.api(`/api/orders/${id}/status`, { method: "POST", body: { status, user_id: me } });
  load();
}

async function load() {
  const orders = (await HP.api(`/api/orders?active=1&runner_id=${me}`))
    .filter((o) => ["ready", "en_route"].includes(o.status));
  $("list").innerHTML = orders.map((o) => `
    <div class="order runner-card ${o.priority === "AOG" ? "aog" : ""}">
      <div class="top"><span class="code">${o.code}</span>${HP.chip(o)}</div>
      <div class="dest">→ ${HP.esc(o.stand.id)}</div>
      <div class="meta">${HP.esc(o.stand.aircraft)} · for ${HP.esc(o.technician)} · ≈ ${Math.round(o.stand.walk_m)} m</div>
      <ul>${o.lines.map((l) => `<li>${l.qty}× ${HP.esc(l.name)}</li>`).join("")}</ul>
      ${o.status === "ready"
        ? `<button class="primary big" onclick="move(${o.id},'en_route')">Picked up – start delivery</button>`
        : `<button class="big" onclick="move(${o.id},'delivered')">✓ Delivered at ${HP.esc(o.stand.id)}</button>`}
    </div>`).join("") || `<div class="card empty">No deliveries assigned to you</div>`;
}

(async () => {
  const cat = await HP.api("/api/catalog");
  me = HP.userPicker($("me"), cat.users, "runner", (id) => { me = id; load(); });
  load();
  HP.live((m) => {
    if (m.type === "reset") return location.reload();
    if (m.order && m.order.runner_id === me && m.order.status === "ready")
      HP.toast(`New delivery ${m.order.code} → ${m.order.stand.id}`, "success");
    load();
  });
})();
