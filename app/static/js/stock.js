// Warehouse stock page – logic for stock.html
// Shows what's available. Warehouse staff (and admin) can book goods in/out, change bins and minimum levels, and add items.
const me = RDS.requireLogin(["warehouse", "picker"]);
RDS.header("Stock");
const $ = (id) => document.getElementById(id);
const canEdit = ["warehouse", "admin"].includes(me.role);
let items = [], moves = [];

if (!canEdit) document.querySelectorAll("[data-staff]").forEach((el) => (el.hidden = true));

function status(i) {
  if (i.available <= 0) return `<span class="chip low">Out</span>`;
  if (i.low) return `<span class="chip warn">Low – reorder</span>`;
  return `<span class="chip s-delivered">OK</span>`;
}

function render() {
  const s = $("search").value.trim().toLowerCase(), k = $("kind").value, lowOnly = $("lowonly").checked;
  const list = items.filter((i) => (!s || (i.part_number + i.name + i.bin).toLowerCase().includes(s)) &&
    (!k || i.kind === k) && (!lowOnly || i.low || i.available <= 0));
  $("rows").innerHTML = list.map((i) => `<tr class="${i.available <= 0 ? "out" : i.low ? "low" : ""}">
    <td class="mono">${RDS.esc(i.part_number)}</td><td>${RDS.esc(i.name)}</td><td><span class="kind">${i.kind}</span></td>
    <td class="mono">${RDS.esc(i.bin)}</td><td class="num"><b>${i.qty}</b></td><td class="num">${i.reserved || ""}</td>
    <td class="num">${i.available}</td><td class="num">${i.min_qty}</td><td>${status(i)}</td>
    ${canEdit ? `<td class="row-act"><button class="ghost sm" data-q="${i.id}" data-d="-1" ${i.qty ? "" : "disabled"}>−1</button>
      <button class="ghost sm" data-q="${i.id}" data-d="1">+1</button><button class="sm" data-book="${i.id}">Book…</button></td>` : ""}
  </tr>`).join("") || `<tr><td colspan="10" class="empty">No items</td></tr>`;

  const low = items.filter((i) => i.low).length, out = items.filter((i) => i.available <= 0).length;
  $("kpis").innerHTML = `<div class="kpi-s"><b>${items.length}</b>items</div>
    <div class="kpi-s"><b>${items.reduce((a, i) => a + i.qty, 0)}</b>units on the shelf</div>
    <div class="kpi-s"><b>${items.reduce((a, i) => a + i.reserved, 0)}</b>reserved for open orders</div>
    <div class="kpi-s ${low ? "warn" : ""}"><b>${low}</b>at or below minimum</div>
    <div class="kpi-s ${out ? "bad" : ""}"><b>${out}</b>out of stock</div>`;

  $("moves").innerHTML = `<table><tbody>${moves.map((m) => `<tr><td class="mono meta">${RDS.time(m.at)}</td>
    <td class="num"><b class="${m.delta < 0 ? "red" : "green"}">${m.delta > 0 ? "+" : ""}${m.delta}</b></td>
    <td>${RDS.esc(m.name)}<div class="meta">${RDS.esc(m.reason)} · ${RDS.esc(m.actor)}</div></td></tr>`).join("")
    || `<tr><td class="empty">No movements yet</td></tr>`}</tbody></table>`;
}

async function load() {
  const r = await RDS.api("/api/stock");
  items = r.items; moves = r.moves;
  render();
  const shelf = await RDS.api("/api/prepacks");
  $("shelf").innerHTML = shelf.map((p) => `<div class="item-row"><span class="grow">${p.icon} ${RDS.esc(p.name)}</span>
    <span class="meta">${RDS.esc(p.created_by)} · ${RDS.hhmm(p.created_at)}</span></div>`).join("") || `<div class="empty">Empty</div>`;
}

function bookDialog(id) {
  const i = items.find((x) => x.id === id);
  const m = RDS.modal(`<h3>${RDS.esc(i.name)}</h3><div class="pn">${RDS.esc(i.part_number)} · ${i.qty} on the shelf</div>
    <label>What happened?</label>
    <select id="bk-reason">
      <option value="in|Goods received">📦 Goods received (in)</option>
      <option value="in|Returned unused">↩ Returned unused (in)</option>
      <option value="out|Damaged / scrapped">🗑 Damaged / scrapped (out)</option>
      <option value="out|Expired shelf life">⌛ Expired shelf life (out)</option>
      <option value="set|Stock count correction">🔢 Stock count – set the real number</option>
    </select>
    <label id="bk-qlabel">Quantity</label><input id="bk-qty" type="number" min="0" value="1">
    <label>Bin location</label><input id="bk-bin" value="${RDS.esc(i.bin)}">
    <label>Minimum stock level (reorder point)</label><input id="bk-min" type="number" min="0" value="${i.min_qty}">
    <div class="modal-actions"><button class="ghost" id="bk-cancel">Cancel</button><button class="primary" id="bk-save">Save</button></div>`);
  const q = (s) => m.el.querySelector(s);
  q("#bk-reason").onchange = () => {
    const set = q("#bk-reason").value.startsWith("set");
    q("#bk-qlabel").textContent = set ? "Counted on the shelf" : "Quantity";
    q("#bk-qty").value = set ? i.qty : 1;
  };
  q("#bk-cancel").onclick = m.close;
  q("#bk-save").onclick = async () => {
    const [dir, reason] = q("#bk-reason").value.split("|");
    const n = Math.max(0, parseInt(q("#bk-qty").value || "0", 10));
    const delta = dir === "in" ? n : dir === "out" ? -n : n - i.qty;
    try {
      if (delta) await RDS.api(`/api/stock/${id}/adjust`, { method: "POST", body: { delta, reason } });
      const patch = {};
      if (q("#bk-bin").value !== i.bin) patch.bin = q("#bk-bin").value;
      if (+q("#bk-min").value !== i.min_qty) patch.min_qty = +q("#bk-min").value;
      if (Object.keys(patch).length) await RDS.api(`/api/stock/${id}`, { method: "PATCH", body: patch });
      RDS.toast("Saved", "success");
      m.close();
    } catch {}
  };
}

function addDialog() {
  const m = RDS.modal(`<h3>New item</h3>
    <label>Part number</label><input id="n-pn">
    <label>Description</label><input id="n-name">
    <label>Kind</label><select id="n-kind"><option value="part">Part</option><option value="tool">Tool</option><option value="consumable">Consumable</option></select>
    <label>Bin location</label><input id="n-bin" placeholder="e.g. A-15-1">
    <div class="grid cols-2"><div><label>Quantity received</label><input id="n-qty" type="number" min="0" value="0"></div>
      <div><label>Minimum level</label><input id="n-min" type="number" min="0" value="1"></div></div>
    <div class="modal-actions"><button class="ghost" id="n-cancel">Cancel</button><button class="primary" id="n-save">Add item</button></div>`);
  const v = (s) => m.el.querySelector(s).value;
  m.el.querySelector("#n-cancel").onclick = m.close;
  m.el.querySelector("#n-save").onclick = async () => {
    try {
      await RDS.api("/api/stock", { method: "POST", body: { part_number: v("#n-pn"), name: v("#n-name"), kind: v("#n-kind"),
        bin: v("#n-bin"), qty: +v("#n-qty") || 0, min_qty: +v("#n-min") || 0 } });
      RDS.toast("Item added", "success"); m.close();
    } catch {}
  };
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.q) await RDS.api(`/api/stock/${b.dataset.q}/adjust`, { method: "POST", body: { delta: +b.dataset.d, reason: "Quick correction" } });
  if (b.dataset.book) bookDialog(+b.dataset.book);
  if (b.id === "add") addDialog();
});
["search", "kind", "lowonly"].forEach((id) => ($(id).oninput = render));

load();
RDS.live((m) => {
  if (m.type === "reset") return location.reload();
  if (m.type === "stock" || m.type === "prepacks") load();
});
