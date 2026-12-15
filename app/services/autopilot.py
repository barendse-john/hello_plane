"""Auto warehouse (demo mode).

When it is on, nobody has to stand at the pick screen: RDS picks each new order line by line, loads it into a
free robot and sends it to the aircraft, all live on the screens. Handy when one person demos the tablet.
A robot error is also fixed by itself after a short while, so a demo never gets stuck.
Switch it on/off in the admin portal (Demo controls) or on the pick screen. The setting is kept in the meta table."""
from datetime import datetime, timezone

from .. import database as db
from . import orders, robots
from .robots import RobotError

START_AFTER_S = 6      # a new order waits this long before the auto-picker starts on it
LINE_EVERY_S = 2.5     # one line ticked off every ... seconds
LOAD_AFTER_S = 3       # after the last line, wait this long, then load it into a robot
SEND_AFTER_S = 3       # robot is being loaded for this long, then it drives off
FIX_ERROR_AFTER_S = 20 # a robot error is solved by itself after this long
MAX_PICKING = 2        # orders picked at the same time
ACTOR = {"role": "picker", "name": "Auto-picker", "id": None}


def enabled() -> bool:
    with db.connect() as c:
        row = c.execute("SELECT value FROM meta WHERE key = 'autopilot'").fetchone()
    return row is None or row["value"] == "1"     # on by default


def set_enabled(on: bool) -> None:
    with db.connect() as c:
        c.execute("INSERT OR REPLACE INTO meta VALUES ('autopilot', ?)", ("1" if on else "0",))


def _age(c, order_id: int, status: str) -> float:
    row = c.execute("SELECT MAX(at) AS at FROM order_events WHERE order_id = ? AND status = ?", (order_id, status)).fetchone()
    if not row or not row["at"]:
        return 0.0
    return (datetime.now(timezone.utc) - db.parse(row["at"])).total_seconds()


def step() -> dict:
    """One step of the auto warehouse. Returns the orders that changed (with the event name) and fixed robots."""
    out = {"orders": [], "robots_changed": False}
    if not enabled():
        return out
    with db.connect() as c:
        # 1. fix robot errors that have waited long enough
        for r in c.execute("SELECT * FROM robots WHERE state = 'error'").fetchall():
            if r["error_at"] and (datetime.now(timezone.utc) - db.parse(r["error_at"])).total_seconds() > FIX_ERROR_AFTER_S:
                robots.resolve(c, r["id"])
                out["robots_changed"] = True

        # 2. loaded robots drive off
        for o in c.execute("SELECT id FROM orders WHERE status = 'ready'").fetchall():
            if _age(c, o["id"], "ready") >= SEND_AFTER_S:
                out["orders"].append(("status", orders.change_status(c, o["id"], "en_route", ACTOR)))

        # 3. orders being picked: tick lines off one by one, then load into a robot
        picking = c.execute("SELECT id FROM orders WHERE status = 'picking' ORDER BY id").fetchall()
        for o in picking:
            todo = c.execute("SELECT rowid FROM order_lines WHERE order_id = ? AND picked = 0 AND prepacked = 0 ORDER BY rowid",
                             (o["id"],)).fetchall()
            done = c.execute("SELECT COUNT(*) FROM order_lines WHERE order_id = ? AND (picked = 1 OR prepacked = 1)",
                             (o["id"],)).fetchone()[0]
            age = _age(c, o["id"], "picking")
            if todo:
                if age >= (done + 1) * LINE_EVERY_S:
                    out["orders"].append(("picked", orders.pick_line(c, o["id"], todo[0]["rowid"], True)))
            elif age >= done * LINE_EVERY_S + LOAD_AFTER_S:
                try:
                    out["orders"].append(("status", orders.change_status(c, o["id"], "ready", ACTOR)))
                except RobotError:
                    pass   # no free robot yet: try again next second

        # 4. start on new orders (AOG first, then oldest)
        free_slots = MAX_PICKING - len(picking)
        if free_slots > 0:
            new = c.execute("SELECT id, created_at FROM orders WHERE status = 'requested' "
                            "ORDER BY priority = 'AOG' DESC, id LIMIT ?", (free_slots,)).fetchall()
            for o in new:
                if (datetime.now(timezone.utc) - db.parse(o["created_at"])).total_seconds() >= START_AFTER_S:
                    out["orders"].append(("status", orders.change_status(c, o["id"], "picking", ACTOR)))
    return out
