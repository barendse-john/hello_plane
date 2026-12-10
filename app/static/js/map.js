// Site map with live robot positions. Used on the robot map, the overview and the order tracking pop-up.
// RDS.map(element, { locations, robots, focus: robotId, target: locationId, onRobot: (id) => … })
RDS.map = (el, { locations = [], robots = [], focus = null, target = null, onRobot = null } = {}) => {
  const W = 1000, H = 480, ROAD_Y = 280;
  const loc = (l) => {
    const cls = l.kind + (l.id === target ? " target" : "");
    const label = l.kind === "warehouse" ? "" : `<text x="${l.x}" y="${l.y + (l.kind === "gate" ? 30 : -16)}" class="lbl">${RDS.esc(l.id)}</text>`;
    return `<g class="loc ${cls}"><circle cx="${l.x}" cy="${l.y}" r="${l.kind === "warehouse" ? 0 : 9}"/>${label}</g>`;
  };
  const route = (r) => r.route && r.route.length
    ? `<polyline class="route ${r.state}" points="${[[r.x, r.y], ...r.route].map((p) => p.join(",")).join(" ")}"/>` : "";
  const robot = (r) => `
    <g class="robot ${r.state} ${focus === r.id ? "focus" : ""}" data-id="${r.id}" transform="translate(${r.x},${r.y})">
      ${r.state === "error" ? `<circle class="pulse" r="26"/>` : ""}
      <circle r="13"/><text y="4" class="rid">${r.name.replace("RDS-", "")}</text>
      ${["idle", "charging"].includes(r.state) && focus !== r.id ? "" : `<text y="-20" class="rname">${RDS.esc(r.name)}${r.order_code ? " · " + r.order_code : ""}</text>`}
    </g>`;

  el.innerHTML = `
  <svg viewBox="0 0 ${W} ${H}" class="sitemap" preserveAspectRatio="xMidYMid meet">
    <rect class="ground" x="0" y="0" width="${W}" height="${H}"/>
    <rect class="hangar" x="180" y="40" width="340" height="170" rx="6"/><text x="196" y="64" class="area">Hangar 2</text>
    <rect class="apron" x="560" y="340" width="420" height="125" rx="6"/><text x="576" y="364" class="area">Apron – line maintenance</text>
    <rect class="wh" x="20" y="200" width="125" height="56" rx="6"/><text x="82" y="233" class="area c">Warehouse</text>
    <rect class="bay" x="16" y="302" width="130" height="40" rx="6"/><text x="80" y="358" class="area c dark">robot bay</text>
    <line class="road" x1="40" y1="${ROAD_Y}" x2="${W - 20}" y2="${ROAD_Y}"/>
    <text x="${W - 30}" y="${ROAD_Y - 10}" class="area r">service road</text>
    ${locations.map(loc).join("")}
    ${robots.map(route).join("")}
    ${robots.map(robot).join("")}
  </svg>`;
  if (onRobot) el.querySelectorAll(".robot").forEach((g) => (g.onclick = () => onRobot(+g.dataset.id)));
};
