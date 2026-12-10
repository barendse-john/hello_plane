// "Edit" pop-up: change quantities and add extra tools/materials to a kit or an order.
// RDS.editLines({ title, lines: {item_id: qty}, items: catalog items (with .available), base: {item_id: qty} (the kit),
//                 extraAvailable: {item_id: qty} (already reserved by this order), saveLabel, onSave(lines) })
RDS.editLines = ({ title, lines, items, base = {}, extraAvailable = {}, saveLabel = "Save", onSave }) => {
  const cur = { ...lines };
  const byId = Object.fromEntries(items.map((i) => [i.id, i]));
  const m = RDS.modal(`
    <h3>${RDS.esc(title)}</h3>
    <div class="ip-lines" id="ip-lines"></div>
    <label>Add extra tools or materials</label>
    <input id="ip-search" placeholder="Search part number or name…" autocomplete="off">
    <div class="ip-results" id="ip-results"></div>
    <div class="modal-actions"><button class="ghost" id="ip-cancel">Cancel</button>
      <button class="primary" id="ip-save">${RDS.esc(saveLabel)}</button></div>`, { wide: true });
  const $ = (id) => m.el.querySelector("#" + id);
  const avail = (id) => (byId[id]?.available ?? 0) + (extraAvailable[id] || 0);

  function lineRow(id) {
    const it = byId[id], q = cur[id], inKit = base[id] || 0;
    const tag = inKit ? (q > inKit ? `<span class="chip extra">+${q - inKit} extra</span>` : q < inKit ? `<span class="chip warn">less than kit</span>` : "")
                      : `<span class="chip extra">extra</span>`;
    return `<div class="item-row"><div class="grow"><div>${RDS.esc(it.name)} ${tag}</div>
        <div class="pn">${RDS.esc(it.part_number)} · <span class="kind">${it.kind}</span> · ${avail(id)} available</div></div>
      <div class="qty"><button class="ghost" data-d="-1" data-id="${id}">−</button><b>${q}</b>
        <button data-d="1" data-id="${id}" ${q >= avail(id) ? "disabled" : ""}>+</button></div></div>`;
  }
  function render() {
    const ids = Object.keys(cur).filter((id) => cur[id] > 0);
    $("ip-lines").innerHTML = ids.map(lineRow).join("") || `<div class="empty">Nothing selected</div>`;
    const s = $("ip-search").value.trim().toLowerCase();
    $("ip-results").innerHTML = s ? items.filter((i) => !cur[i.id] && (i.name + i.part_number).toLowerCase().includes(s)).slice(0, 8)
      .map((i) => `<div class="item-row"><div class="grow"><div>${RDS.esc(i.name)}</div>
        <div class="pn">${RDS.esc(i.part_number)} · <span class="kind">${i.kind}</span> · ${avail(i.id) > 0 ? avail(i.id) + " available" : '<b class="red">out of stock</b>'}</div></div>
        <button class="sm" data-add="${i.id}" ${avail(i.id) > 0 ? "" : "disabled"}>+ Add</button></div>`).join("") || `<div class="empty">No match</div>` : "";
    $("ip-save").disabled = !ids.length;
  }
  m.el.onclick = (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.dataset.d) { const id = b.dataset.id; cur[id] = Math.max(0, (cur[id] || 0) + +b.dataset.d); if (!cur[id]) delete cur[id]; render(); }
    if (b.dataset.add) { cur[b.dataset.add] = 1; $("ip-search").value = ""; render(); }
  };
  $("ip-search").oninput = render;
  $("ip-cancel").onclick = m.close;
  $("ip-save").onclick = async () => {
    const out = Object.fromEntries(Object.entries(cur).filter(([, q]) => q > 0).map(([id, q]) => [+id, q]));
    try { await onSave(out); m.close(); } catch {}
  };
  render();
};
