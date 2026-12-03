// Magazine screen – logic for magazine.html
const COLS = ["requested", "picking", "ready", "en_route", "delivered"];
let cat, me, runners;
const $ = (id) => document.getElementById(id);

async function move(id, status) {
  const body = { status, user_id: me };
  if (status === "ready") {
    const sel = document.getElementById("runner-" + id);
    body.runner_id = +sel.value;
  }
  await HP.api(`/api/orders/${id}/status`, { method: "POST", body });
}

function card(o) {
  let actions = "";
  if (o.status === "requested")
    actions = `<button class="primary sm" onclick="move(${o.id},'picking')">Start picking</button>
               <button class="danger sm" onclick="move(${o.id},'cancelled')">Cancel</button>`;
  if (o.status === "picking")
    actions = `<select id="runner-${o.id}">${runners.map((r) => `<option value="${r.id}">${HP.esc(r.name)}</option>`).join("")}</select>
               <button class="primary sm" onclick="move(${o.id},'ready')">Ready → runner</button>`;
  if (o.status === "ready") actions = `<span class="meta">Waiting for ${HP.esc(o.runner)}</span>`;
  if (o.status === "en_route") actions = `<span class="meta">${HP.esc(o.runner)} on the way</span>`;
  if (o.status === "delivered") actions = `<span class="meta">Waiting for technician to confirm</span>`;
  return `<div class="order ${o.priority === "AOG" ? "aog" : ""}">
    <div class="top"><span class="code">${o.code}</span>${o.priority === "AOG" ? '<span class="chip aog">AOG</span>' : ""}</div>
    <div class="meta">→ <b>${HP.esc(o.stand?.id)}</b> · ${HP.esc(o.technician)} · ${HP.time(o.created_at)}</div>
    <div class="meta">${HP.esc(o.task_card?.id || "")}</div>
    <ul>${o.lines.map((l) => `<li>${l.qty}× ${HP.esc(l.name)} <span class="pn">[${HP.esc(l.bin)}]</span></li>`).join("")}</ul>
    ${o.note ? `<div class="meta">📝 ${HP.esc(o.note)}</div>` : ""}
    <div class="actions">${actions}</div>
  </div>`;
}

async function load() {
  const orders = await HP.api("/api/orders?active=1");
  $("board").innerHTML = COLS.map((c) => {
    const list = orders.filter((o) => o.status === c);
    return `<div class="col"><h3><span>${HP.STATUS_LABEL[c]}</span><span>${list.length}</span></h3>
      ${list.map(card).join("") || '<div class="empty">—</div>'}</div>`;
  }).join("");
}

(async () => {
  cat = await HP.api("/api/catalog");
  runners = cat.users.filter((u) => u.role === "runner");
  me = HP.userPicker($("me"), cat.users, "magazine", (id) => (me = id));
  load();
  HP.live((m) => {
    if (m.type === "reset") return location.reload();
    if (m.event === "created") HP.toast(`New ${m.order.priority === "AOG" ? "AOG " : ""}order ${m.order.code} for ${m.order.stand.id}`,
      m.order.priority === "AOG" ? "error" : "info");
    load();
  });
})();
