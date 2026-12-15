// Pick screen at the warehouse – logic for kitchen.html
// Works like a fast-food kitchen screen: every order is a ticket, oldest first and AOG on top.
// Tap "Start", tick off each line while picking, load it into a robot and send it.
const me = RDS.requireLogin(["picker", "warehouse"]);
RDS.header("Pick screen");
const $ = (id) => document.getElementById(id);
let orders = [], robots = [], predictions = null, shelf = [], chosenRobot = {};

const num = (o) => o.code.replace("RDS-", "");
const freeRobots = (o) => robots.filter((r) => r.state === "idle" && r.battery >= 30 && (o.location.kind !== "gate" || r.kind === "outdoor"));

function ageClass(o) {
  if (o.priority === "AOG") return "aog";
  const a = RDS.ago(o.created_at);
  return a < 180 ? "fresh" : a < 360 ? "late" : "overdue";
}
function clock(iso) {
  const s = Math.floor(RDS.ago(iso));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function ticket(o) {
  const allPicked = o.lines.every((l) => l.picked);
  const free = freeRobots(o);
  if (!free.some((r) => r.id === chosenRobot[o.id])) chosenRobot[o.id] = free[0]?.id;
  let actions = "";
  if (o.status === "requested")
    actions = `<button class="primary big" data-go="${o.id}" data-s="picking">▶ Start picking</button>`;
  if (o.status === "picking")
    actions = allPicked
      ? (free.length ? `<div class="load"><select data-robot="${o.id}">${free.map((r) =>
            `<option value="${r.id}" ${r.id === chosenRobot[o.id] ? "selected" : ""}>${r.name} (${r.kind}, ${r.battery}%)</option>`).join("")}</select>
          <button class="primary" data-go="${o.id}" data-s="ready">Load into robot</button></div>`
        : `<div class="wait">No ${o.location.kind === "gate" ? "outdoor " : ""}robot free – waiting…</div>`)
      : `<div class="wait">Tick off every line (${o.lines.filter((l) => l.picked).length}/${o.lines.length})</div>`;
  if (o.status === "ready")
    actions = `<button class="green big" data-go="${o.id}" data-s="en_route">${RDS.icon("send")} Close lid &amp; send ${RDS.esc(o.robot)}</button>`;
  return `<div class="ticket ${ageClass(o)} st-${o.status}">
    <div class="t-head"><span class="t-num">${num(o)}</span>
      <span class="t-tags">${o.priority === "AOG" ? "AOG " : ""}${o.source === "AMOS" ? "· AMOS " : ""}${o.prepacked ? "· PRE-PACKED" : ""}</span>
      <span class="t-clock">${clock(o.created_at)}</span></div>
    <div class="t-dest">→ ${RDS.esc(o.location.id)} <small>${RDS.esc(o.location.aircraft || "")}</small></div>
    <div class="t-meta">${o.kit ? RDS.icon(o.kit.icon) + " " + RDS.esc(o.kit.name) : "Custom order"} · ${RDS.esc(o.technician)}</div>
    ${o.note ? `<div class="t-note">${RDS.icon("note")} ${RDS.esc(o.note)}</div>` : ""}
    <div class="t-lines">${o.lines.map((l) => `
      <div class="t-line ${l.picked ? "picked" : ""} ${o.status === "picking" && !l.prepacked ? "tap" : ""}" data-order="${o.id}" data-line="${l.line_id}" data-picked="${l.picked ? 1 : 0}">
        <span class="box">${l.picked ? RDS.icon("check") : ""}</span><b>${l.qty}×</b>
        <span class="nm">${RDS.esc(l.name)}${l.prepacked ? ' <i>(ready-packed kit)</i>' : ""}</span>
        <span class="bin">${l.prepacked ? "shelf" : RDS.esc(l.bin)}</span></div>`).join("")}</div>
    <div class="t-actions">${actions}
      ${["requested", "picking"].includes(o.status) ? `<button class="link" data-cancel="${o.id}">cancel</button>` : ""}</div>
  </div>`;
}

let autoOn = false;   // auto warehouse (demo mode), see services/autopilot.py
RDS.api("/api/autopilot").then((r) => { autoOn = r.on; render(); }).catch(() => {});

function render() {
  const active = orders.filter((o) => ["requested", "picking", "ready"].includes(o.status));
  const count = (s) => orders.filter((o) => o.status === s).length;
  $("bar").innerHTML = `<span><b>${count("requested")}</b> new</span><span><b>${count("picking")}</b> picking</span>
    <span><b>${count("ready")}</b> loaded</span><span><b>${count("en_route")}</b> on the way</span>
    <span><b>${count("delivered")}</b> at aircraft</span>
    <span class="spacer"></span>
    <button class="ghost sm light auto ${autoOn ? "on" : ""}" id="auto" title="Auto warehouse: RDS picks and sends orders by itself (demo)">
      ${RDS.icon(autoOn ? "play" : "hourglass")} Auto-pick ${autoOn ? "on" : "off"}</button>
    <button class="ghost sm light" id="sync">${RDS.icon("refresh")} Check AMOS now</button>`;
  $("auto").onclick = async () => { await RDS.api("/api/autopilot", { method: "POST", body: { on: !autoOn } }); };
  $("sync").onclick = async () => {
    const r = await RDS.api("/api/amos/sync", { method: "POST" });
    RDS.toast(r.created.length ? `AMOS: loaded ${r.created.join(", ")}` : "AMOS: nothing new to load");
  };
  $("tickets").innerHTML = active.map(ticket).join("") || `<div class="empty big-empty">All caught up. New orders appear here.</div>`;
}

function renderRobots() {
  $("robots").innerHTML = robots.map((r) => `<div class="r-row ${r.state}">
    <b>${r.name}</b><span class="meta">${r.kind}</span>
    <span class="r-state">${RDS.ROBOT_STATE[r.state]}${r.order_code ? " · " + r.order_code : ""}</span>
    <span>${RDS.battery(r.battery)}</span>
    ${r.state === "error" ? `<div class="r-err">${RDS.icon("alert")} ${RDS.esc(r.error)}${r.helper ? ` – ${RDS.esc(r.helper)} is on it` : ""}</div>` : ""}</div>`).join("");
}

function renderPredict() {
  if (!predictions) return;
  $("predict").innerHTML = predictions.kits.filter((k) => k.probability >= 0.15).slice(0, 7).map((k) => `
    <div class="p-row ${k.suggest_prepack ? "hot" : ""}">
      <div class="p-top"><span class="with-ic">${RDS.icon(k.icon)} ${RDS.esc(k.name)}</span><b>${Math.round(k.probability * 100)}%</b></div>
      <div class="p-bar"><i style="width:${Math.round(k.probability * 100)}%"></i></div>
      <div class="meta">${RDS.esc(k.reasons[0] || "")}${k.where ? " · likely " + RDS.esc(k.where) : ""}</div>
      <div class="p-act">${k.on_shelf ? `<span class="chip pre">${k.on_shelf} on shelf</span>` : ""}
        ${k.suggest_prepack ? `<span class="chip warn">Suggested</span>` : ""}
        <button class="sm ${k.suggest_prepack ? "primary" : "ghost"}" data-pack="${k.kit_id}" ${k.can_pack ? "" : "disabled"}>Pre-pack kit</button></div>
    </div>`).join("") || `<div class="empty">Nothing likely in the next hour</div>`;
}

function renderShelf() {
  $("shelf").innerHTML = shelf.map((p) => `<div class="s-row"><span class="with-ic">${RDS.icon(p.icon)} ${RDS.esc(p.name)}</span>
    <span class="meta">${RDS.esc(p.created_by)} · ${RDS.hhmm(p.created_at)}</span>
    <button class="link" data-unpack="${p.id}">unpack</button></div>`).join("") ||
    `<div class="meta">Empty. Pre-pack kits that are likely to be ordered, so they leave in seconds.</div>`;
}

document.addEventListener("click", async (e) => {
  const line = e.target.closest(".t-line.tap");
  if (line) {
    await RDS.api(`/api/orders/${line.dataset.order}/lines/${line.dataset.line}/pick`, { method: "POST", body: { picked: line.dataset.picked !== "1" } });
    return;
  }
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.go) {
    const body = { status: b.dataset.s };
    if (b.dataset.s === "ready") body.robot_id = chosenRobot[b.dataset.go];
    b.disabled = true;
    try { await RDS.api(`/api/orders/${b.dataset.go}/status`, { method: "POST", body }); } catch { b.disabled = false; }
  }
  if (b.dataset.cancel && confirm("Cancel this order?"))
    await RDS.api(`/api/orders/${b.dataset.cancel}/status`, { method: "POST", body: { status: "cancelled" } });
  if (b.dataset.pack) {
    await RDS.api("/api/prepacks", { method: "POST", body: { kit_id: +b.dataset.pack } });
    RDS.toast("Kit pre-packed and put on the ready shelf", "success");
  }
  if (b.dataset.unpack) await RDS.api(`/api/prepacks/${b.dataset.unpack}`, { method: "DELETE" });
});
document.addEventListener("change", (e) => {
  if (e.target.dataset.robot) chosenRobot[e.target.dataset.robot] = +e.target.value;
});

async function loadOrders() { orders = await RDS.api("/api/orders?active=1"); render(); }
async function loadPredict() { predictions = await RDS.api("/api/predictions"); renderPredict(); }
async function loadShelf() { shelf = await RDS.api("/api/prepacks"); renderShelf(); }

let predictTimer;
const predictSoon = () => { clearTimeout(predictTimer); predictTimer = setTimeout(loadPredict, 800); };

(async () => {
  robots = await RDS.api("/api/robots");
  renderRobots();
  await Promise.all([loadOrders(), loadPredict(), loadShelf()]);
  setInterval(() => document.querySelectorAll(".t-clock").length && render(), 5000);
  setInterval(loadPredict, 60000);
  RDS.live((m) => {
    if (m.type === "reset") return location.reload();
    if (m.type === "robots") {
      // the robot dropdowns on the tickets depend on which robots are free
      const freeKey = () => robots.filter((r) => r.state === "idle" && r.battery >= 30).map((r) => r.id).join();
      const before = freeKey();
      robots = m.robots; renderRobots();
      if (freeKey() !== before) render();
      return;
    }
    if (m.type === "autopilot") { autoOn = m.on; RDS.toast(`Auto-pick is ${m.on ? "on" : "off"}`); render(); return; }
    if (m.type === "robot_error") { RDS.toast(`${m.robot} needs help – see the robot map`, "error"); return; }
    if (m.type === "prepacks") { loadShelf(); predictSoon(); return; }
    if (m.type === "amos") { predictSoon(); return; }
    if (m.type === "order") {
      if (m.event === "created") RDS.toast(`New ${m.order.priority === "AOG" ? "AOG " : ""}order ${m.order.code} for ${m.order.location.id}`,
        m.order.priority === "AOG" ? "error" : "info");
      loadOrders(); predictSoon();
    }
  });
})();
