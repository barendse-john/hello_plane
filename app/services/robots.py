"""Robot fleet simulation: routes on the site map, driving, battery, errors and handing over at the aircraft.

Robots drive from the warehouse to the service road, along the road, then to the stand or gate.
The simulation runs every ROBOT_TICK_S seconds (started in main.py)."""
import json
import math
import random

from .. import database as db
from ..config import (BATTERY_LOW, BATTERY_PER_100M, CHARGE_PER_TICK, DEMO_SPEED, ROBOT_ERROR_CHANCE,
                      ROBOT_SPEED, ROBOT_TICK_S)
from ..seed_data import PARK_DX, PARK_X0, PARK_Y, ROAD_Y

ERRORS = [
    "Path blocked – obstacle detected",
    "Lost localisation – needs a nudge",
    "Compartment lid sensor fault",
    "Wheel slip on wet floor",
    "Emergency stop pressed",
]


class RobotError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


# ---------- geometry ----------

def _loc(c, loc_id: str):
    return c.execute("SELECT * FROM locations WHERE id = ?", (loc_id,)).fetchone()


def _route(x0: float, y0: float, tx: float, ty: float) -> list[list[float]]:
    pts = [[x0, ROAD_Y], [tx, ROAD_Y], [tx, ty]]
    out, last = [], [x0, y0]
    for p in pts:
        if math.dist(p, last) > 0.5:
            out.append(p)
            last = p
    return out


def _length(x: float, y: float, pts: list[list[float]]) -> float:
    total, last = 0.0, [x, y]
    for p in pts:
        total += math.dist(last, p)
        last = p
    return total


def route_length(c, loc_id: str) -> float:
    """Driving (and walking) distance in metres from the warehouse to a location."""
    wh, loc = _loc(c, "WH"), _loc(c, loc_id)
    if not loc:
        return 0.0
    return _length(wh["x"], wh["y"], _route(wh["x"], wh["y"], loc["x"], loc["y"]))


def remaining_m(robot) -> float:
    pts = json.loads(robot["route"] or "[]")
    return _length(robot["x"], robot["y"], pts)


def parking(c, robot_id: int) -> tuple[float, float]:
    return PARK_X0 + PARK_DX * (robot_id - 1), PARK_Y


def next_flight(c, gate: str) -> dict | None:
    r = c.execute("SELECT * FROM flights WHERE gate = ? AND departure > ? ORDER BY departure LIMIT 1",
                  (gate, db.now())).fetchone()
    return dict(r) if r else None


# ---------- actions ----------

def suitable(robot, loc) -> bool:
    return loc["kind"] != "gate" or robot["kind"] == "outdoor"


def check_loadable(c, robot_id: int | None, loc_id: str):
    """The robot an order is loaded into. Without robot_id the best free robot is chosen."""
    loc = _loc(c, loc_id)
    if robot_id is None:
        free = [r for r in c.execute("SELECT * FROM robots WHERE state = 'idle' AND battery >= ? ORDER BY battery DESC",
                                     (BATTERY_LOW,)) if suitable(r, loc)]
        if not free:
            raise RobotError("No suitable robot is free right now")
        free.sort(key=lambda r: (r["kind"] == "outdoor" and loc["kind"] != "gate", -r["battery"]))  # keep outdoor robots for gates
        return free[0]
    r = c.execute("SELECT * FROM robots WHERE id = ?", (robot_id,)).fetchone()
    if not r:
        raise RobotError("Unknown robot", 404)
    if r["state"] != "idle":
        raise RobotError(f"{r['name']} is busy ({r['state']})")
    if r["battery"] < BATTERY_LOW:
        raise RobotError(f"{r['name']} battery too low")
    if not suitable(r, loc):
        raise RobotError(f"{r['name']} is an indoor robot and can't drive to the gates")
    return r


def dispatch(c, robot_id: int, loc_id: str) -> None:
    r = c.execute("SELECT * FROM robots WHERE id = ?", (robot_id,)).fetchone()
    loc = _loc(c, loc_id)
    c.execute("UPDATE robots SET state = 'en_route', route = ? WHERE id = ?",
              (json.dumps(_route(r["x"], r["y"], loc["x"], loc["y"])), robot_id))


def send_home(c, robot_id: int) -> None:
    r = c.execute("SELECT * FROM robots WHERE id = ?", (robot_id,)).fetchone()
    px, py = parking(c, robot_id)
    route = _route(r["x"], r["y"], px, py)
    c.execute("UPDATE robots SET state = 'returning', order_id = NULL, route = ? WHERE id = ?", (json.dumps(route), robot_id))


def set_error(c, robot_id: int, message: str | None = None) -> None:
    r = c.execute("SELECT * FROM robots WHERE id = ?", (robot_id,)).fetchone()
    if not r:
        raise RobotError("Unknown robot", 404)
    if r["state"] == "error":
        return
    c.execute("UPDATE robots SET prev_state = state, state = 'error', error = ?, error_at = ?, helper = NULL WHERE id = ?",
              (message or random.choice(ERRORS), db.now(), robot_id))


def help_robot(c, robot_id: int, name: str) -> None:
    c.execute("UPDATE robots SET helper = ? WHERE id = ? AND state = 'error'", (name, robot_id))


def resolve(c, robot_id: int) -> None:
    r = c.execute("SELECT * FROM robots WHERE id = ?", (robot_id,)).fetchone()
    if not r or r["state"] != "error":
        raise RobotError("This robot has no error")
    c.execute("UPDATE robots SET state = ?, error = NULL, error_at = NULL, helper = NULL, prev_state = NULL WHERE id = ?",
              (r["prev_state"] or "idle", robot_id))


# ---------- read ----------

def robot_dict(c, r) -> dict:
    order = c.execute("SELECT id, location_id, status, priority FROM orders WHERE id = ?", (r["order_id"],)).fetchone() if r["order_id"] else None
    rem = remaining_m(r)
    return {
        "id": r["id"], "name": r["name"], "kind": r["kind"], "state": r["state"],
        "x": round(r["x"], 1), "y": round(r["y"], 1), "battery": round(r["battery"]),
        "order_id": r["order_id"], "order_code": f"RDS-{order['id']:04d}" if order else None,
        "destination": order["location_id"] if order and r["state"] in ("loading", "en_route", "waiting", "error") else
                       ("WH" if r["state"] == "returning" else None),
        "priority": order["priority"] if order else None,
        "route": json.loads(r["route"] or "[]") if r["state"] in ("en_route", "returning", "error") else [],
        "eta_s": rem / (ROBOT_SPEED * DEMO_SPEED) if r["state"] in ("en_route", "returning") else None,
        "error": r["error"], "error_at": r["error_at"], "helper": r["helper"], "prev_state": r["prev_state"],
        "odometer_km": round((r["odometer"] or 0) / 1000, 2),
    }


def list_robots() -> list[dict]:
    with db.connect() as c:
        return [robot_dict(c, r) for r in c.execute("SELECT * FROM robots ORDER BY id")]


# ---------- simulation ----------

def tick() -> dict:
    """Move every driving robot one step. Returns what happened, so main.py can push it to the screens."""
    from . import orders   # here to avoid a circular import
    out = {"moved": False, "arrived": [], "errors": [], "changed": False}
    step = ROBOT_SPEED * DEMO_SPEED * ROBOT_TICK_S
    with db.connect() as c:
        for r in c.execute("SELECT * FROM robots").fetchall():
            if r["state"] in ("en_route", "returning"):
                if ROBOT_ERROR_CHANCE and random.random() < ROBOT_ERROR_CHANCE * ROBOT_TICK_S:
                    set_error(c, r["id"])
                    out["errors"].append(r["name"])
                    out["changed"] = True
                    continue
                x, y, pts, left = r["x"], r["y"], json.loads(r["route"] or "[]"), step
                while pts and left > 0:
                    d = math.dist((x, y), pts[0])
                    if d <= left:
                        x, y = pts.pop(0)
                        left -= d
                    else:
                        x += (pts[0][0] - x) / d * left
                        y += (pts[0][1] - y) / d * left
                        left = 0
                moved = step - left
                battery = max(0.0, r["battery"] - moved / 100 * BATTERY_PER_100M)
                c.execute("UPDATE robots SET x = ?, y = ?, route = ?, battery = ?, odometer = odometer + ? WHERE id = ?",
                          (x, y, json.dumps(pts), battery, moved, r["id"]))
                out["moved"] = True
                if not pts:
                    out["changed"] = True
                    if r["state"] == "en_route":
                        c.execute("UPDATE robots SET state = 'waiting' WHERE id = ?", (r["id"],))
                        o = orders.change_status(c, r["order_id"], "delivered", {"role": "robot", "name": r["name"], "id": None})
                        out["arrived"].append(o)
                    else:
                        state = "charging" if battery < BATTERY_LOW else "idle"
                        c.execute("UPDATE robots SET state = ? WHERE id = ?", (state, r["id"]))
            elif r["state"] in ("idle", "charging") and r["battery"] < 100:
                b = min(100.0, r["battery"] + CHARGE_PER_TICK)
                state = "idle" if (r["state"] == "idle" or b >= 90) else "charging"
                c.execute("UPDATE robots SET battery = ?, state = ? WHERE id = ?", (b, state, r["id"]))
                if state != r["state"]:
                    out["changed"] = True
    return out
