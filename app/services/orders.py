"""Order logic: creating orders (from the app or from AMOS), editing them, the pick list, the status flow and KPIs.
No web code here – the routes in app/routes/ call these functions."""
import json

from .. import database as db
from ..config import ACTIVE, COUNTER_WAIT_S, FLOW, ROBOT_SPEED, DEMO_SPEED, WALK_SPEED
from . import robots as rb
from . import stock


class OrderError(Exception):
    """Raised when an action isn't allowed. `status` is the HTTP code to return."""
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def code(order_id: int) -> str:
    return f"RDS-{order_id:04d}"


def _event(c, order_id: int, status: str, actor: str) -> None:
    c.execute("INSERT INTO order_events VALUES (?,?,?,?)", (order_id, status, actor, db.now()))


def order_dict(c, row) -> dict:
    """Everything the screens need to show one order."""
    lines = c.execute(
        "SELECT ol.rowid AS line_id, ol.qty, ol.picked, ol.prepacked, i.* FROM order_lines ol "
        "JOIN items i ON i.id = ol.item_id WHERE ol.order_id = ? ORDER BY ol.rowid", (row["id"],)).fetchall()
    events = [dict(e) for e in c.execute("SELECT status, actor, at FROM order_events WHERE order_id = ? ORDER BY rowid", (row["id"],))]
    loc = c.execute("SELECT * FROM locations WHERE id = ?", (row["location_id"],)).fetchone()
    tc = c.execute("SELECT id, title, ata FROM task_cards WHERE id = ?", (row["task_card_id"],)).fetchone()
    kit = c.execute("SELECT id, name, icon, prep_min FROM kits WHERE id = ?", (row["kit_id"],)).fetchone()
    tech = c.execute("SELECT name FROM users WHERE id = ?", (row["technician_id"],)).fetchone()
    robot = c.execute("SELECT * FROM robots WHERE id = ?", (row["robot_id"],)).fetchone() if row["robot_id"] else None

    dist = rb.route_length(c, loc["id"]) if loc else 0
    ev = {e["status"]: e["at"] for e in events}
    delivery_s = (db.parse(ev["delivered"]) - db.parse(ev["requested"])).total_seconds() if "delivered" in ev else None

    # ETA in demo time: picking (skipped for pre-packed kits) + driving at demo speed
    drive_s = dist / (ROBOT_SPEED * DEMO_SPEED)
    prep_s = 30 if row["prepack_id"] else (kit["prep_min"] * 60 if kit else 60 + 30 * len(lines))
    if row["status"] in ("requested", "picking"):
        eta_s = prep_s + drive_s
    elif row["status"] == "ready":
        eta_s = drive_s
    elif row["status"] == "en_route" and robot:
        eta_s = rb.remaining_m(robot) / (ROBOT_SPEED * DEMO_SPEED)
    else:
        eta_s = None

    aircraft = loc["aircraft"] if loc else ""
    if loc and loc["kind"] == "gate":
        f = rb.next_flight(c, loc["id"])
        aircraft = f"{f['aircraft']} ({f['type']}) · {f['flight']}" if f else ""

    return {
        "id": row["id"],
        "code": code(row["id"]),
        "status": row["status"],
        "priority": row["priority"],
        "note": row["note"],
        "source": row["source"],
        "amos_wo": row["amos_wo"],
        "prepacked": bool(row["prepack_id"]),
        "created_at": row["created_at"],
        "technician": tech["name"] if tech else None,
        "technician_id": row["technician_id"],
        "robot": robot["name"] if robot else None,
        "robot_id": row["robot_id"],
        "robot_state": robot["state"] if robot else None,
        "location": ({"id": loc["id"], "name": loc["name"], "kind": loc["kind"], "aircraft": aircraft} if loc else None),
        "task_card": dict(tc) if tc else None,
        "kit": dict(kit) if kit else None,
        "lines": [{"line_id": l["line_id"], "qty": l["qty"], "item_id": l["id"], "part_number": l["part_number"],
                   "name": l["name"], "kind": l["kind"], "bin": l["bin"], "picked": bool(l["picked"]),
                   "prepacked": bool(l["prepacked"])} for l in lines],
        "events": events,
        "eta_s": eta_s,
        "distance_m": dist,
        "delivery_s": delivery_s,
        "time_saved_s": 2 * dist / WALK_SPEED + COUNTER_WAIT_S,
        "next": FLOW.get(row["status"], []),
    }


def get_order(c, order_id: int) -> dict:
    row = c.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not row:
        raise OrderError("Order not found", 404)
    return order_dict(c, row)


def list_orders(active: bool = False, technician_id: int | None = None, status: str | None = None) -> list[dict]:
    q, args = "SELECT * FROM orders WHERE 1=1", []
    if active:
        q += f" AND status IN ({','.join('?' * len(ACTIVE))})"
        args += list(ACTIVE)
    if technician_id is not None:
        q += " AND technician_id = ?"
        args.append(technician_id)
    if status:
        q += " AND status = ?"
        args.append(status)
    q += " ORDER BY CASE priority WHEN 'AOG' THEN 0 ELSE 1 END, id"   # AOG first
    with db.connect() as c:
        return [order_dict(c, r) for r in c.execute(q, args).fetchall()]


def _merge(lines: list[tuple[int, int]]) -> dict[int, int]:
    out: dict[int, int] = {}
    for item_id, qty in lines:
        if qty > 0:
            out[item_id] = out.get(item_id, 0) + qty
    return out


def _kit_lines(c, kit_id: int | None) -> dict[int, int]:
    if not kit_id:
        return {}
    k = c.execute("SELECT items FROM kits WHERE id = ?", (kit_id,)).fetchone()
    return {i: q for i, q in json.loads(k["items"])} if k else {}


def _write_lines(c, order_id: int, wanted: dict[int, int], kit: dict[int, int], prepacked: bool) -> None:
    """Store the order lines. If a pre-packed kit is used, its contents become 'prepacked' lines
    (already picked, already off the shelf) and anything extra becomes a normal line."""
    c.execute("DELETE FROM order_lines WHERE order_id = ?", (order_id,))
    rows = []
    for item_id, qty in wanted.items():
        from_kit = min(qty, kit.get(item_id, 0)) if prepacked else 0
        if from_kit:
            rows.append((order_id, item_id, from_kit, 1, 1))
        if qty - from_kit:
            rows.append((order_id, item_id, qty - from_kit, 0, 0))
    c.executemany("INSERT INTO order_lines VALUES (?,?,?,?,?)", rows)


def _covers(wanted: dict[int, int], kit: dict[int, int]) -> bool:
    return bool(kit) and all(wanted.get(i, 0) >= q for i, q in kit.items())


def create_order(c, actor: dict, technician_id: int, location_id: str, lines: list[tuple[int, int]],
                 kit_id: int | None = None, task_card_id: str | None = None, priority: str = "normal",
                 note: str = "", source: str = "app", amos_wo: str | None = None, check_stock: bool = True) -> dict:
    if priority not in ("normal", "AOG"):
        raise OrderError("priority must be normal or AOG")
    if not c.execute("SELECT 1 FROM locations WHERE id = ? AND kind != 'warehouse'", (location_id,)).fetchone():
        raise OrderError("Unknown delivery location")
    wanted = _merge(lines)
    if not wanted:
        raise OrderError("The order is empty")
    kit = _kit_lines(c, kit_id)

    # Use a pre-packed kit from the shelf if one is ready and the order still contains the whole kit
    prepack = None
    if _covers(wanted, kit):
        prepack = c.execute("SELECT id FROM prepacks WHERE kit_id = ? AND order_id IS NULL ORDER BY id LIMIT 1",
                            (kit_id,)).fetchone()
    extra = [(i, q - (kit.get(i, 0) if prepack else 0)) for i, q in wanted.items()]
    if check_stock:
        try:
            stock.check(c, [(i, q) for i, q in extra if q > 0])
        except stock.StockError as e:
            raise OrderError(str(e), 409)

    ts = db.now()
    cur = c.execute(
        "INSERT INTO orders (technician_id, location_id, task_card_id, kit_id, priority, status, note, source, "
        "amos_wo, prepack_id, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (technician_id, location_id, task_card_id, kit_id, priority, "requested", (note or "")[:500], source,
         amos_wo, prepack["id"] if prepack else None, ts))
    oid = cur.lastrowid
    if prepack:
        c.execute("UPDATE prepacks SET order_id = ? WHERE id = ?", (oid, prepack["id"]))
    _write_lines(c, oid, wanted, kit, bool(prepack))
    _event(c, oid, "requested", actor["name"])
    return get_order(c, oid)


def update_lines(c, order_id: int, actor: dict, lines: list[tuple[int, int]]) -> dict:
    """Technician edits an order (e.g. one loaded from AMOS) before the warehouse starts picking it."""
    row = c.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not row:
        raise OrderError("Order not found", 404)
    if actor["role"] == "technician" and row["technician_id"] != actor["id"]:
        raise OrderError("This isn't your order", 403)
    if row["status"] != "requested":
        raise OrderError("The warehouse has already started on this order", 409)
    wanted = _merge(lines)
    if not wanted:
        raise OrderError("The order is empty")
    kit = _kit_lines(c, row["kit_id"])
    keep_prepack = bool(row["prepack_id"]) and _covers(wanted, kit)
    if row["prepack_id"] and not keep_prepack:       # kit no longer fits: put it back on the shelf
        c.execute("UPDATE prepacks SET order_id = NULL WHERE id = ?", (row["prepack_id"],))
        c.execute("UPDATE orders SET prepack_id = NULL WHERE id = ?", (order_id,))
    current = {r["item_id"]: r["q"] for r in c.execute(
        "SELECT item_id, SUM(qty) q FROM order_lines WHERE order_id = ? AND prepacked = 0 GROUP BY item_id", (order_id,))}
    extra = {i: q - (kit.get(i, 0) if keep_prepack else 0) for i, q in wanted.items()}
    try:  # only the increase compared to what this order already reserves needs to be available
        stock.check(c, [(i, q - current.get(i, 0)) for i, q in extra.items() if q - current.get(i, 0) > 0])
    except stock.StockError as e:
        raise OrderError(str(e), 409)
    _write_lines(c, order_id, wanted, kit, keep_prepack)
    _event(c, order_id, "edited", actor["name"])
    return get_order(c, order_id)


def pick_line(c, order_id: int, line_id: int, picked: bool) -> dict:
    row = c.execute("SELECT status FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not row or row["status"] != "picking":
        raise OrderError("Start picking first", 409)
    c.execute("UPDATE order_lines SET picked = ? WHERE rowid = ? AND order_id = ? AND prepacked = 0",
              (1 if picked else 0, line_id, order_id))
    return get_order(c, order_id)


def change_status(c, order_id: int, status: str, actor: dict, robot_id: int | None = None) -> dict:
    row = c.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not row:
        raise OrderError("Order not found", 404)
    if status not in FLOW.get(row["status"], []):
        raise OrderError(f"Cannot go from {row['status']} to {status}", 409)

    role = actor["role"]
    staff = role in ("picker", "warehouse", "admin")
    own = actor.get("id") == row["technician_id"]
    allowed = {
        "picking": staff,
        "ready": staff,
        "en_route": staff,
        "delivered": role == "robot",
        "confirmed": own or role == "admin",
        "finished": own or role == "admin",
        "cancelled": staff or (own and row["status"] == "requested"),
    }[status]
    if not allowed:
        raise OrderError("Your role can't do this", 403)

    if status == "ready":
        if c.execute("SELECT 1 FROM order_lines WHERE order_id = ? AND picked = 0", (order_id,)).fetchone():
            raise OrderError("Tick off every line on the pick list first", 409)
        robot = rb.check_loadable(c, robot_id, row["location_id"])
        # the parts leave the shelf now
        for l in c.execute("SELECT item_id, qty FROM order_lines WHERE order_id = ? AND prepacked = 0", (order_id,)).fetchall():
            stock.move(c, l["item_id"], -l["qty"], f"Issued to {code(order_id)}", actor["name"])
        c.execute("UPDATE orders SET robot_id = ? WHERE id = ?", (robot["id"], order_id))
        c.execute("UPDATE robots SET state = 'loading', order_id = ? WHERE id = ?", (order_id, robot["id"]))
    if status == "en_route":
        rb.dispatch(c, row["robot_id"], row["location_id"])
    if status == "confirmed" and row["robot_id"]:
        rb.send_home(c, row["robot_id"])
    if status == "cancelled":
        if row["prepack_id"]:
            c.execute("UPDATE prepacks SET order_id = NULL WHERE id = ?", (row["prepack_id"],))
        if row["amos_wo"]:
            # only cancelling the kit order AMOS created cancels the work order link, not an extra order
            c.execute("UPDATE amos_work_orders SET status = 'cancelled' WHERE wo = ? AND order_id = ?", (row["amos_wo"], order_id))

    c.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
    _event(c, order_id, status, actor["name"])
    return get_order(c, order_id)


def kpis() -> dict:
    orders = list_orders()
    done = [o for o in orders if o["delivery_s"] is not None]
    with db.connect() as c:
        robots = c.execute("SELECT state FROM robots").fetchall()
        prepacked = c.execute("SELECT COUNT(*) FROM prepacks WHERE order_id IS NULL").fetchone()[0]
        low = sum(1 for i in stock.items(c) if i["low"])
    return {
        "total": len(orders),
        "active": sum(o["status"] in ACTIVE for o in orders),
        "delivered": len(done),
        "aog_open": sum(o["priority"] == "AOG" and o["status"] in ACTIVE for o in orders),
        "from_amos": sum(o["source"] == "AMOS" for o in orders),
        "avg_delivery_s": sum(o["delivery_s"] for o in done) / len(done) if done else None,
        "time_saved_s": sum(o["time_saved_s"] for o in done),
        "robots_busy": sum(r["state"] not in ("idle", "charging") for r in robots),
        "robots_error": sum(r["state"] == "error" for r in robots),
        "robots_total": len(robots),
        "prepacked_ready": prepacked,
        "low_stock": low,
        "assumptions": {"walk_speed_m_s": WALK_SPEED, "counter_wait_s": COUNTER_WAIT_S, "demo_speed": DEMO_SPEED},
    }
