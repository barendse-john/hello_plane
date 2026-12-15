// Robot map for pickers (phone) – logic for robots.html
// Shows where every robot is. When a robot reports an error it jumps to the top, so a picker can go and fix it.
const me = RDS.requireLogin(["picker"]);
RDS.header("Robot map");
const $ = (id) => document.getElementById(id);
let robots = [], locations = [], focus = null, knownErrors = new Set();

function where(r) {
  // nearest named place, so you know where to walk to
  let best = null, bd = 1e9;
  for (const l of locations) {
    const d = Math.hypot(l.x - r.x, l.y - r.y);
    if (d < bd) { bd = d; best = l; }
  }
  return bd < 40 ? `at ${best.name}` : `on the service road near ${best.name}`;
}

function render() {
  RDS.map($("map"), { locations, robots, focus, onRobot: (id) => { focus = id; render();
    document.getElementById("robot-" + id)?.scrollIntoView({ behavior: "smooth", block: "center" }); } });

  const errors = robots.filter((r) => r.state === "error");
  $("alerts").innerHTML = errors.map((r) => `<div class="alert">
    <div class="a-top"><b>${RDS.icon("alert")} ${r.name} needs help</b><span>${RDS.dur(RDS.ago(r.error_at))} ago</span></div>
    <div>${RDS.esc(r.error)}</div>
    <div class="meta">${RDS.icon("pin")} ${where(r)}${r.order_code ? ` · carrying ${r.order_code} to ${RDS.esc(r.destination)}` : ""}</div>
    <div class="a-act">${r.helper
      ? `<span>${RDS.icon("walk")} ${RDS.esc(r.helper)} is on the way</span><button class="green" data-fix="${r.id}">${RDS.icon("check")} Fixed – carry on</button>`
      : `<button class="primary" data-help="${r.id}">I'll go</button><button class="ghost" data-show="${r.id}">Show on map</button>`}
    </div></div>`).join("");

  $("list").innerHTML = robots.map((r) => `<div class="card robot-card ${r.state} ${focus === r.id ? "focus" : ""}" id="robot-${r.id}" data-show="${r.id}">
    <div class="rc-top"><b>${r.name}</b><span class="meta">${r.kind}</span><span class="chip rs-${r.state}">${RDS.ROBOT_STATE[r.state]}</span></div>
    <div class="meta">${r.order_code ? `${r.order_code} → ${RDS.esc(r.destination)}` : r.state === "returning" ? "back to the warehouse" : "at the warehouse"}
      ${r.eta_s != null ? ` · ${RDS.dur(r.eta_s)} to go` : ""}</div>
    <div class="meta">${RDS.battery(r.battery)} · ${r.odometer_km} km today</div></div>`).join("");
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-help],[data-fix],[data-show]");
  if (!b) return;
  if (b.dataset.help) await RDS.api(`/api/robots/${b.dataset.help}/help`, { method: "POST" });
  else if (b.dataset.fix) { await RDS.api(`/api/robots/${b.dataset.fix}/resolve`, { method: "POST" }); RDS.toast("Robot back in service", "success"); }
  else if (b.dataset.show) { focus = +b.dataset.show; render(); window.scrollTo({ top: 0, behavior: "smooth" }); }
});

(async () => {
  const cat = await RDS.api("/api/catalog");
  locations = cat.locations;
  robots = await RDS.api("/api/robots");
  robots.filter((r) => r.state === "error").forEach((r) => knownErrors.add(r.id));
  render();
  setInterval(() => robots.some((r) => r.state === "error") && render(), 5000);
  RDS.live((m) => {
    if (m.type === "reset") return location.reload();
    if (m.type === "robots") {
      robots = m.robots;
      for (const r of robots.filter((r) => r.state === "error" && !knownErrors.has(r.id))) {
        RDS.toast(`${r.name}: ${r.error}`, "error");
        navigator.vibrate?.([200, 100, 200]);
      }
      knownErrors = new Set(robots.filter((r) => r.state === "error").map((r) => r.id));
      render();
    }
  });
})();
