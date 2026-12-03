"""Order logic: turning database rows into order objects, creating orders, the status flow and KPIs.
No web code here – the routes in app/routes/ call these functions."""
from datetime import datetime

from .. import database as db
from ..config import ACTIVE, COUNTER_WAIT_S, FLOW, PICK_TIME_S, WALK_SPEED


class OrderError(Exception):
    """Raised when an action isn't allowed. `status` is the HTTP code to return."""
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def order_dict(c, row) -> dict:
    """Everything the screens need to show one order."""
    lines = c.execute(
        "SELECT ol.qty, i.* FROM order_lines ol JOIN items i ON i.id = ol.item_id WHERE ol.order_id = ?",
        (row["id"],)).fetchall()
    events = c.execute(
        "SELECT e.status, e.at, u.name AS user FROM order_events e LEFT JOIN users u ON u.id = e.user_id "
        "WHERE e.order_id = ? ORDER BY e.rowid", (row["id"],)).fetchall()
    stand = c.execute("SELECT * FROM stands WHERE id = ?", (row["stand_id"],)).fetchone()
    tc = c.execute("SELECT id, title, ata FROM task_cards WHERE id = ?", (row["task_card_id"],)).fetchone()
    tech = c.execute("SELECT name FROM users WHERE id = ?", (row["technician_id"],)).fetchone()
    runner = c.execute("SELECT name FROM users WHERE id = ?", (row["runner_id"],)).fetchone() if row["runner_id"] else None

    walk_s = (stand["walk_m"] if stand else 0) / WALK_SPEED
    ev = {e["status"]: e["at"] for e in events}
    delivery_s = (_parse(ev["delivered"]) - _parse(ev["requested"])).total_seconds() if "delivered" in ev else None

    return {
        "id": row["id"],
        "code": f"HP-{row['id']:04d}",
        "status": row["status"],
        "priority": row["priority"],
        "note": row["note"],
        "created_at": row["created_at"],
        "technician": tech["name"] if tech else None,
        "technician_id": row["technician_id"],
        "runner": runner["name"] if runner else None,
        "runner_id": row["runner_id"],
        "stand": dict(stand) if stand else None,
        "task_card": dict(tc) if tc else None,
        "lines": [{"qty": l["qty"], "item_id": l["id"], "part_number": l["part_number"], "name": l["name"],
                   "kind": l["kind"], "bin": l["bin"]} for l in lines],
        "events": [dict(e) for e in events],
        "eta_s": PICK_TIME_S + walk_s,
        "delivery_s": delivery_s,
        "time_saved_s": 2 * walk_s + COUNTER_WAIT_S,
        "next": FLOW.get(row["status"], []),
    }


def get_order(c, order_id: int) -> dict:
    row = c.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not row:
        raise OrderError("Order not found", 404)
    return order_dict(c, row)


def list_orders(active: bool = False, runner_id: int | None = None, technician_id: int | None = None) -> list[dict]:
    q, args = "SELECT * FROM orders WHERE 1=1", []
    if active:
        q += f" AND status IN ({','.join('?' * len(ACTIVE))})"
        args += list(ACTIVE)
    if runner_id is not None:
        q += " AND runner_id = ?"
        args.append(runner_id)
    if technician_id is not None:
        q += " AND technician_id = ?"
        args.append(technician_id)
    q += " ORDER BY CASE priority WHEN 'AOG' THEN 0 ELSE 1 END, id"   # AOG first
    with db.connect() as c:
        return [order_dict(c, r) for r in c.execute(q, args).fetchall()]


def create_order(technician_id: int, stand_id: str, task_card_id: str | None, priority: str,
                 note: str, lines: list[tuple[int, int]]) -> dict:
    if priority not in ("normal", "AOG"):
        raise OrderError("priority must be normal or AOG")
    ts = db.now()
    with db.connect() as c:
        cur = c.execute(
            "INSERT INTO orders (technician_id, stand_id, task_card_id, priority, status, note, created_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (technician_id, stand_id, task_card_id, priority, "requested", note[:500], ts))
        oid = cur.lastrowid
        c.executemany("INSERT INTO order_lines VALUES (?,?,?)", [(oid, item_id, qty) for item_id, qty in lines])
        c.execute("INSERT INTO order_events VALUES (?,?,?,?)", (oid, "requested", technician_id, ts))
        return get_order(c, oid)


def change_status(order_id: int, status: str, user_id: int, runner_id: int | None = None) -> dict:
    with db.connect() as c:
        row = c.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not row:
            raise OrderError("Order not found", 404)
        if status not in FLOW.get(row["status"], []):
            raise OrderError(f"Cannot go from {row['status']} to {status}", 409)
        if status == "ready" and not (runner_id or row["runner_id"]):
            raise OrderError("Assign a runner before marking ready")
        if runner_id:
            c.execute("UPDATE orders SET runner_id = ? WHERE id = ?", (runner_id, order_id))
        c.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
        c.execute("INSERT INTO order_events VALUES (?,?,?,?)", (order_id, status, user_id, db.now()))
        return get_order(c, order_id)


def kpis() -> dict:
    orders = list_orders()
    done = [o for o in orders if o["delivery_s"] is not None]
    return {
        "total": len(orders),
        "active": sum(o["status"] in ACTIVE for o in orders),
        "delivered": len(done),
        "aog_open": sum(o["priority"] == "AOG" and o["status"] in ACTIVE for o in orders),
        "avg_delivery_s": sum(o["delivery_s"] for o in done) / len(done) if done else None,
        "time_saved_s": sum(o["time_saved_s"] for o in done),
        "assumptions": {"walk_speed_m_s": WALK_SPEED, "counter_wait_s": COUNTER_WAIT_S},
    }
