// Technician screen – logic for technician.html
let cat, me, cart = {}, prio = "normal";
const $ = (id) => document.getElementById(id);

function itemRow(it) {
  const q = cart[it.id] || 0;
  return `<div class="item-row">
    <div class="grow"><div>${HP.esc(it.name)}</div><div class="pn">${HP.esc(it.part_number)} · <span class="kind">${it.kind}</span></div></div>
    <div class="qty">
      <button class="ghost" onclick="setQty(${it.id}, -1)" ${q ? "" : "disabled"}>−</button>
      <b style="width:18px;text-align:center">${q}</b>
      <button onclick="setQty(${it.id}, 1)">+</button>
    </div></div>`;
}

function renderItems() {
  const tc = cat.task_cards.find((t) => t.id === $("taskcard").value);
  const sugg = tc ? tc.items : [];
  $("suggested").innerHTML = sugg.length
    ? sugg.map((id) => itemRow(cat.items.find((i) => i.id === id))).join("")
    : `<div class="empty">No task card selected</div>`;
  const s = $("search").value.trim().toLowerCase();
  const others = cat.items.filter((i) => !sugg.includes(i.id) &&
    (s ? (i.name + i.part_number).toLowerCase().includes(s) : cart[i.id]));
  $("others").innerHTML = others.map(itemRow).join("") ||
    (s ? `<div class="empty">No match</div>` : "");
  const n = Object.values(cart).reduce((a, b) => a + b, 0);
  $("summary").textContent = n ? `${n} item(s) in this order` : "";
  $("send").disabled = !n;
}

function setQty(id, d) {
  cart[id] = Math.max(0, (cart[id] || 0) + d);
  if (!cart[id]) delete cart[id];
  renderItems();
}

async function send() {
  $("send").disabled = true;
  try {
    const o = await HP.api("/api/orders", { method: "POST", body: {
      technician_id: me, stand_id: $("stand").value, task_card_id: $("taskcard").value || null,
      priority: prio, note: $("note").value,
      lines: Object.entries(cart).map(([item_id, qty]) => ({ item_id: +item_id, qty })),
    }});
    HP.toast(`Order ${o.code} sent – ETA ≈ ${HP.dur(o.eta_s)}`, "success");
    cart = {}; $("note").value = ""; $("search").value = "";
    renderItems(); loadOrders();
  } finally { renderItems(); }
}

async function confirmReceipt(id) {
  await HP.api(`/api/orders/${id}/status`, { method: "POST", body: { status: "confirmed", user_id: me } });
  loadOrders();
}

async function loadOrders() {
  const orders = (await HP.api(`/api/orders?technician_id=${me}`)).reverse().slice(0, 12);
  $("orders").innerHTML = orders.map((o) => `
    <div class="order ${o.priority === "AOG" ? "aog" : ""}">
      <div class="top"><span class="code">${o.code}</span>${HP.chip(o)}</div>
      <div class="meta">${HP.esc(o.stand?.id)} · ${HP.esc(o.task_card?.id || "no task card")} · ${HP.time(o.created_at)}
        ${o.runner ? " · runner " + HP.esc(o.runner) : ""}</div>
      ${HP.progress(o)}
      <ul>${o.lines.map((l) => `<li>${l.qty}× ${HP.esc(l.name)}</li>`).join("")}</ul>
      <div class="meta">${o.delivery_s != null ? "Delivered in " + HP.dur(o.delivery_s)
          : ["requested","picking","ready","en_route"].includes(o.status) ? "ETA ≈ " + HP.dur(o.eta_s) + " after order" : ""}</div>
      ${o.status === "delivered" ? `<div class="actions"><button class="primary" onclick="confirmReceipt(${o.id})">✓ Confirm receipt</button></div>` : ""}
    </div>`).join("") || `<div class="card empty">No orders yet</div>`;
}

(async () => {
  cat = await HP.api("/api/catalog");
  me = HP.userPicker($("me"), cat.users, "technician", (id) => { me = id; loadOrders(); });
  $("stand").innerHTML = cat.stands.map((s) => `<option value="${s.id}">${s.id} — ${HP.esc(s.aircraft)}</option>`).join("");
  $("taskcard").innerHTML = `<option value="">— none —</option>` +
    cat.task_cards.map((t) => `<option value="${t.id}">${t.id} · ${HP.esc(t.title)}</option>`).join("");
  $("taskcard").value = cat.task_cards[0].id;
  $("stand").value = "H2-02";
  $("taskcard").onchange = renderItems;
  $("search").oninput = renderItems;
  $("send").onclick = send;
  document.querySelectorAll("#prio button").forEach((b) => b.onclick = () => {
    prio = b.dataset.p;
    document.querySelectorAll("#prio button").forEach((x) => x.classList.toggle("on", x === b));
  });
  renderItems(); loadOrders();
  HP.live((m) => {
    if (m.type === "reset") return location.reload();
    if (m.order && m.order.technician_id === me) {
      if (m.order.status === "en_route") HP.toast(`${m.order.code} is on its way to ${m.order.stand.id}`);
      if (m.order.status === "delivered") HP.toast(`${m.order.code} delivered – please confirm receipt`, "success");
      loadOrders();
    }
  });
})();
