// Order screen (technician dashboard) – logic for order.html
// Works like a food-delivery app: pick a kit ("basic order"), edit it to add extra tools/materials,
// check out, then follow the robot until it arrives.
const me = RDS.requireLogin(["technician"]);
RDS.header("Order");
const $ = (id) => document.getElementById(id);

let cat, orders = [], robots = {}, fetchedAt = Date.now(), tab = null, prio = "normal", trackId = null, trackModal = null;
let basket = { kitIds: [], lines: {}, base: {} };   // lines/base: {item_id: qty}; base = what came from the kits

const item = (id) => cat.items.find((i) => i.id === +id);
const kit = (id) => cat.kits.find((k) => k.id === +id);
const locById = (id) => cat.locations.find((l) => l.id === id);
const techId = () => (me.role === "admin" ? +$("for").value : me.id);

// ---------- ETA estimate (same route as the robots: warehouse → service road → stand/gate) ----------
function driveSeconds(locId) {
  const wh = locById("WH"), l = locById(locId);
  if (!wh || !l) return 0;
  const d = Math.abs(cat.road_y - wh.y) + Math.abs(l.x - wh.x) + Math.abs(l.y - cat.road_y);
  return d / cat.robot_speed;
}
function kitEta(k) {
  const prep = cat.shelf.includes(k.id) ? 30 : k.prep_min * 60;
  return prep + driveSeconds($("loc").value);
}
function kitShortage(lines) {
  return lines.filter(([id, q]) => (item(id)?.available ?? 0) < q).map(([id]) => item(id)?.name);
}

// ---------- menu ----------
function renderMenu() {
  document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.tab === tab));
  $("menu").hidden = tab === "custom";
  $("custom").hidden = tab !== "custom";
  if (tab === "custom") return renderSearch();
  $("menu").innerHTML = cat.kits.filter((k) => k.category === tab).map((k) => {
    const short = kitShortage(k.items);
    const ready = cat.shelf.includes(k.id);
    return `<div class="kit card ${short.length ? "out" : ""}">
      <div class="kit-top"><div class="icon">${k.icon}</div>
        ${ready ? `<span class="chip pre">⚡ Ready-packed</span>` : ""}</div>
      <h3>${RDS.esc(k.name)}</h3>
      <p class="meta">${RDS.esc(k.description)}</p>
      <div class="kit-items">${k.items.map(([id, q]) => `${q}× ${RDS.esc(item(id)?.name)}`).join("<br>")}</div>
      <div class="kit-foot">
        <span class="eta">${short.length ? `<b class="red">Out of stock: ${RDS.esc(short.join(", "))}</b>` : `🕒 ≈ ${RDS.mins(kitEta(k))}`}</span>
        <span class="btns"><button class="ghost sm" data-edit="${k.id}">Edit</button>
          <button class="primary sm" data-add="${k.id}" ${short.length ? "disabled" : ""}>Add</button></span>
      </div></div>`;
  }).join("") || `<div class="empty">No kits in this category</div>`;
}

function renderSearch() {
  const s = $("search").value.trim().toLowerCase();
  const list = cat.items.filter((i) => !s || (i.name + i.part_number).toLowerCase().includes(s)).slice(0, 30);
  $("results").innerHTML = list.map((i) => `<div class="item-row"><div class="grow"><div>${RDS.esc(i.name)}</div>
      <div class="pn">${RDS.esc(i.part_number)} · <span class="kind">${i.kind}</span> ·
        ${i.available > 0 ? i.available + " available" : '<b class="red">out of stock</b>'}</div></div>
      <button class="sm" data-additem="${i.id}" ${i.available - (basket.lines[i.id] || 0) > 0 ? "" : "disabled"}>+ Add</button></div>`).join("")
    || `<div class="empty">No match</div>`;
}

$("menu").onclick = (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.add) addKit(+b.dataset.add);
  if (b.dataset.edit) {
    const k = kit(b.dataset.edit);
    const base = Object.fromEntries(k.items);
    RDS.editLines({ title: `${k.icon} ${k.name}`, lines: base, items: cat.items, base, saveLabel: "Add to basket",
      onSave: (lines) => addKit(k.id, lines) });
  }
};
$("results").onclick = (e) => {
  const b = e.target.closest("button[data-additem]");
  if (b) { basket.lines[b.dataset.additem] = (basket.lines[b.dataset.additem] || 0) + 1; renderBasket(); renderSearch(); }
};
$("search").oninput = renderSearch;
document.querySelectorAll("#tabs button").forEach((b) => (b.onclick = () => { tab = b.dataset.tab; renderMenu(); }));

// ---------- basket ----------
function addKit(kitId, lines) {
  const k = kit(kitId);
  if (!basket.kitIds.includes(kitId)) basket.kitIds.push(kitId);
  for (const [id, q] of k.items) basket.base[id] = (basket.base[id] || 0) + q;
  for (const [id, q] of Object.entries(lines || Object.fromEntries(k.items))) basket.lines[id] = (basket.lines[id] || 0) + q;
  RDS.toast(`${k.name} added to your basket`);
  renderBasket();
}

function renderBasket() {
  const ids = Object.keys(basket.lines).filter((id) => basket.lines[id] > 0);
  const title = basket.kitIds.length ? basket.kitIds.map((id) => `${kit(id).icon} ${kit(id).name}`).join(" + ") : "Custom order";
  const loc = locById($("loc").value);
  let eta = driveSeconds(loc?.id);
  if (basket.kitIds.length) eta += Math.max(...basket.kitIds.map((id) => (cat.shelf.includes(id) && basket.kitIds.length === 1 ? 30 : kit(id).prep_min * 60)));
  else eta += 60 + 30 * ids.length;
  $("basket").innerHTML = !ids.length ? `<h3>🧺 Your basket</h3><div class="empty">Add a kit from the menu, or build your own.</div>` : `
    <h3>🧺 ${RDS.esc(title)}</h3>
    <div>${ids.map((id) => {
      const it = item(id), q = basket.lines[id], b = basket.base[id] || 0;
      const tag = q > b ? `<span class="chip extra">${b ? "+" + (q - b) + " " : ""}extra</span>` : "";
      return `<div class="item-row"><div class="grow"><div>${RDS.esc(it.name)} ${tag}</div><div class="pn">${RDS.esc(it.part_number)}</div></div>
        <div class="qty"><button class="ghost" data-d="-1" data-id="${id}">−</button><b>${q}</b>
          <button data-d="1" data-id="${id}" ${q >= it.available ? "disabled" : ""}>+</button></div></div>`;
    }).join("")}</div>
    <button class="ghost sm" id="b-extra" style="margin-top:8px">+ Add extra tools or materials</button>
    <label>Priority</label>
    <div class="toggle"><button data-p="normal" class="${prio === "normal" ? "on" : ""}">Normal</button>
      <button data-p="AOG" class="aog ${prio === "AOG" ? "on" : ""}">AOG – aircraft on ground</button></div>
    <label for="note">Note for the warehouse (optional)</label>
    <textarea id="note" rows="2" placeholder="e.g. left-hand main gear, wheel #2">${RDS.esc(basket.note || "")}</textarea>
    <div class="checkout-sum"><span>📍 ${RDS.esc(loc?.name || "")}</span><span>🕒 ≈ ${RDS.mins(eta)}</span></div>
    <button class="primary big" id="b-send">Place order</button>
    <button class="ghost sm" id="b-clear" style="margin-top:8px;width:100%">Empty basket</button>`;
  if (!ids.length) return;
  $("basket").querySelectorAll("[data-d]").forEach((b) => (b.onclick = () => {
    const id = b.dataset.id;
    basket.lines[id] = Math.max(0, basket.lines[id] + +b.dataset.d);
    if (!basket.lines[id]) delete basket.lines[id];
    renderBasket();
  }));
  $("basket").querySelectorAll("[data-p]").forEach((b) => (b.onclick = () => { prio = b.dataset.p; renderBasket(); }));
  $("note").oninput = () => (basket.note = $("note").value);
  $("b-clear").onclick = () => { basket = { kitIds: [], lines: {}, base: {} }; prio = "normal"; renderBasket(); };
  $("b-extra").onclick = () => RDS.editLines({ title: title, lines: basket.lines, items: cat.items, base: basket.base,
    saveLabel: "Update basket", onSave: (lines) => { basket.lines = lines; renderBasket(); } });
  $("b-send").onclick = placeOrder;
}

async function placeOrder() {
  $("b-send").disabled = true;
  const firstKit = basket.kitIds[0] ? kit(basket.kitIds[0]) : null;
  const tc = firstKit && cat.task_cards.find((t) => t.kit_id === firstKit.id && firstKit.category === "hangar");
  try {
    const o = await RDS.api("/api/orders", { method: "POST", body: {
      location_id: $("loc").value, kit_id: firstKit?.id ?? null, task_card_id: tc?.id ?? null,
      technician_id: techId(), priority: prio, note: basket.note || "",
      lines: Object.entries(basket.lines).map(([item_id, qty]) => ({ item_id: +item_id, qty })),
    }});
    RDS.toast(`Order ${o.code} placed${o.prepacked ? " – a ready-packed kit is waiting" : ""}. ETA ≈ ${RDS.mins(o.eta_s)}`, "success");
    basket = { kitIds: [], lines: {}, base: {} }; prio = "normal";
    renderBasket(); await loadOrders();
  } catch { $("b-send").disabled = false; }
}

// ---------- my orders ----------
function etaNow(o) {
  if (o.status === "en_route" && robots[o.robot_id]?.eta_s != null) return robots[o.robot_id].eta_s;
  if (o.eta_s == null) return null;
  return o.eta_s - (Date.now() - fetchedAt) / 1000;
}

function etaText(o) {
  const eta = etaNow(o);
  return o.status === "delivered" ? `<b class="green">${RDS.esc(o.robot)} is waiting at ${RDS.esc(o.location.id)}</b>`
    : o.status === "confirmed" ? `Delivered in ${RDS.dur(o.delivery_s)}`
    : o.status === "cancelled" ? ""
    : eta != null ? `Arrives in ≈ <b>${RDS.dur(eta)}</b>` : "";
}

function orderCard(o) {
  const title = o.kit ? `${o.kit.icon} ${o.kit.name}` : "Custom order";
  const robotErr = robots[o.robot_id]?.state === "error" && ["ready", "en_route"].includes(o.status);
  return `<div class="order ${o.priority === "AOG" ? "aog" : ""} ${o.status === "delivered" ? "arrived" : ""}">
    <div class="top"><span><span class="code">${o.code}</span> ${RDS.esc(title)}</span><span>${RDS.chip(o)}</span></div>
    <div class="meta">📍 ${RDS.esc(o.location.name)} · ${RDS.hhmm(o.created_at)}${o.robot ? " · 🤖 " + RDS.esc(o.robot) : ""}
      ${me.role === "admin" ? " · for " + RDS.esc(o.technician) : ""}</div>
    ${o.source === "AMOS" ? `<div class="meta">📥 ${RDS.esc(o.note)}</div>` : o.note ? `<div class="meta">📝 ${RDS.esc(o.note)}</div>` : ""}
    ${RDS.progress(o, true)}
    <div class="meta eta-line" data-eta="${o.id}">${etaText(o)}</div>
    ${robotErr ? `<div class="meta red">⚠ The robot has a problem. A picker is on it, your order will continue shortly.</div>` : ""}
    <details><summary class="meta">${o.lines.reduce((a, l) => a + l.qty, 0)} item(s)</summary>
      <ul>${o.lines.map((l) => `<li>${l.qty}× ${RDS.esc(l.name)}</li>`).join("")}</ul></details>
    <div class="actions">
      ${o.status === "delivered" ? `<button class="primary" data-confirm="${o.id}">✓ Open compartment &amp; confirm receipt</button>` : ""}
      ${["ready", "en_route", "delivered"].includes(o.status) ? `<button class="ghost sm" data-track="${o.id}">🗺 Track robot</button>` : ""}
      ${o.status === "requested" ? `<button class="ghost sm" data-editorder="${o.id}">Edit items</button>
        <button class="danger sm" data-cancel="${o.id}">Cancel</button>` : ""}
    </div></div>`;
}

function renderOrders() {
  const open = orders.filter((o) => !["confirmed", "cancelled"].includes(o.status));
  const done = orders.filter((o) => ["confirmed", "cancelled"].includes(o.status)).slice(-3).reverse();
  $("orders").innerHTML = open.map(orderCard).join("") +
    (done.length ? `<h2 style="margin-top:16px">Earlier</h2>` + done.map(orderCard).join("") : "") ||
    `<div class="card empty">No orders yet</div>`;
  const fromAmos = open.filter((o) => o.source === "AMOS" && o.status === "requested");
  $("amos-banner").innerHTML = fromAmos.map((o) => `<div class="amos-banner">📥 <div class="grow"><b>Loaded from AMOS:</b>
      ${o.code} ${RDS.esc(o.kit?.name || "")} for ${RDS.esc(o.location.id)} – ${RDS.esc(o.note)}.
      Check it and add anything extra before the warehouse starts picking.</div>
      <button class="sm" data-editorder="${o.id}">Check &amp; edit</button></div>`).join("");
  if (trackModal && trackId) renderTrack();
}

async function loadOrders() {
  const q = me.role === "admin" ? "/api/orders" : "/api/orders?mine=1";
  orders = await RDS.api(q);
  fetchedAt = Date.now();
  renderOrders();
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.confirm) {
    await RDS.api(`/api/orders/${b.dataset.confirm}/status`, { method: "POST", body: { status: "confirmed" } });
    RDS.toast("Receipt confirmed – the robot drives back to the warehouse", "success");
    trackModal?.close(); trackModal = null; loadOrders();
  }
  if (b.dataset.cancel && confirm("Cancel this order?")) {
    await RDS.api(`/api/orders/${b.dataset.cancel}/status`, { method: "POST", body: { status: "cancelled" } });
    loadOrders();
  }
  if (b.dataset.track) openTrack(+b.dataset.track);
  if (b.dataset.editorder) {
    const o = orders.find((x) => x.id === +b.dataset.editorder);
    const lines = {}, mine = {};
    o.lines.forEach((l) => { lines[l.item_id] = (lines[l.item_id] || 0) + l.qty; if (!l.prepacked) mine[l.item_id] = (mine[l.item_id] || 0) + l.qty; });
    const base = o.kit ? Object.fromEntries(kit(o.kit.id).items) : {};
    RDS.editLines({ title: `Edit ${o.code}`, lines, items: cat.items, base, extraAvailable: mine, saveLabel: "Save changes",
      onSave: async (newLines) => {
        await RDS.api(`/api/orders/${o.id}/lines`, { method: "PUT",
          body: { lines: Object.entries(newLines).map(([item_id, qty]) => ({ item_id: +item_id, qty })) } });
        RDS.toast(`${o.code} updated`, "success");
        loadOrders();
      } });
  }
});

// ---------- tracking pop-up ----------
function openTrack(id) {
  trackId = id;
  trackModal = RDS.modal(`<div id="track"></div>`, { wide: true });
  const close = trackModal.close;
  trackModal.close = () => { close(); trackModal = null; trackId = null; };
  trackModal.el.querySelector(".x").onclick = trackModal.close;
  renderTrack();
}
function renderTrack() {
  const o = orders.find((x) => x.id === trackId);
  const el = trackModal.el.querySelector("#track");
  if (!o) return;
  if (el.dataset.status !== o.status) {   // rebuild only when the status changes, so buttons stay clickable
    el.dataset.status = o.status;
    el.innerHTML = `<h3>${o.code} → ${RDS.esc(o.location.name)}</h3>
      <div class="track-eta" id="track-eta"></div>
      ${RDS.progress(o, true)}<div id="track-map"></div>
      ${o.status === "delivered" ? `<button class="primary big" data-confirm="${o.id}">✓ Open compartment &amp; confirm receipt</button>` : ""}`;
  }
  el.querySelector("#track-eta").textContent = o.status === "delivered" ? "🤖 Arrived!" : o.status === "confirmed" ? "✓ Received" : `≈ ${RDS.dur(etaNow(o))}`;
  RDS.map(el.querySelector("#track-map"), { locations: cat.locations, robots: Object.values(robots), focus: o.robot_id, target: o.location.id });
}

// every second: only refresh the countdowns (re-drawing whole cards would make buttons hard to click)
function tick() {
  document.querySelectorAll("[data-eta]").forEach((el) => {
    const o = orders.find((x) => x.id === +el.dataset.eta);
    const html = o ? etaText(o) : "";
    if (el.innerHTML !== html) el.innerHTML = html;
  });
  if (trackModal && trackId) renderTrack();
}

// ---------- start ----------
async function loadCatalog() {
  cat = await RDS.api("/api/catalog");
}
function fillLocations() {
  $("loc").innerHTML = ["gate", "hangar"].map((kind) => `<optgroup label="${kind === "gate" ? "Line – gates" : "Hangar"}">${
    cat.locations.filter((l) => l.kind === kind).map((l) => `<option value="${l.id}">${RDS.esc(l.name)} – ${
      l.flight ? `${l.flight.aircraft} · ${l.flight.flight} to ${l.flight.destination}, dep ${RDS.hhmm(l.flight.departure)}` : RDS.esc(l.aircraft || "no aircraft")}</option>`).join("")}</optgroup>`).join("");
}

(async () => {
  await loadCatalog();
  fillLocations();
  if (me.role === "admin") {
    $("for-wrap").hidden = false;
    $("for").innerHTML = cat.technicians.map((t) => `<option value="${t.id}">${RDS.esc(t.name)}</option>`).join("");
    $("for").value = RDS.store.get("order_for") || me.id;
    $("for").onchange = () => RDS.store.set("order_for", $("for").value);
  }
  const saved = RDS.store.get("loc_" + me.id);
  $("loc").value = saved && locById(saved) ? saved : (me.id === 2 ? "D7" : "H2-02");
  tab = locById($("loc").value).kind === "gate" ? "line" : "hangar";
  $("loc").onchange = () => {
    RDS.store.set("loc_" + me.id, $("loc").value);
    if (tab !== "custom") tab = locById($("loc").value).kind === "gate" ? "line" : "hangar";
    renderMenu(); renderBasket();
  };
  (await RDS.api("/api/robots")).forEach((r) => (robots[r.id] = r));
  renderMenu(); renderBasket(); loadOrders();
  setInterval(() => document.hidden || tick(), 1000);

  RDS.live(async (m) => {
    if (m.type === "reset") return location.reload();
    if (m.type === "robots") {
      const key = () => Object.values(robots).map((r) => r.state).join();
      const before = key();
      m.robots.forEach((r) => (robots[r.id] = r));
      if (key() !== before) renderOrders();   // e.g. show "the robot has a problem"
      return;
    }
    if (m.type === "stock" || m.type === "prepacks") { await loadCatalog(); renderMenu(); renderBasket(); return; }
    if (m.type === "order" && (m.order.technician_id === me.id || me.role === "admin")) {
      const o = m.order;
      if (o.technician_id === me.id) {
        if (m.event === "created" && o.source === "AMOS") RDS.toast(`AMOS loaded ${o.code} (${o.kit?.name}) for you – check it`, "info");
        if (m.event === "status" && o.status === "en_route") RDS.toast(`${o.code} is on its way with ${o.robot}`);
        if (m.event === "status" && o.status === "delivered") RDS.toast(`${o.robot} has arrived at ${o.location.id} with ${o.code}`, "success");
      }
      loadOrders();
    }
  });
})();
