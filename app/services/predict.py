"""Predicting the next orders, and pre-packed kits.

For every kit we estimate the chance that it gets ordered in the next PREDICT_WINDOW_MIN minutes from:
  1. order history: how often this kit was ordered at this time of day over the last HISTORY_DAYS days
  2. flight schedule: line kits get more likely when more aircraft depart from the gates soon
  3. AMOS: a planned work order that starts soon makes its kit almost certain
When the chance is high and no kit is waiting on the shelf, the warehouse is told to pre-pack one.
A pre-packed kit is taken off the shelf right away, so a matching order skips picking."""
import json
import math
from collections import Counter
from datetime import datetime, timedelta, timezone

from .. import database as db
from ..config import AMOS_LEAD_MIN, HISTORY_DAYS, PREDICT_WINDOW_MIN, PREPACK_THRESHOLD, TZ
from . import stock

AVG_DEPARTURES_PER_HOUR = 1.5   # what the history is "normal" for; more departures = more line orders


def _hour_counts(c) -> Counter:
    counts = Counter()
    for r in c.execute("SELECT kit_id, at FROM order_history"):
        counts[(r["kit_id"], db.parse(r["at"]).astimezone(TZ).hour)] += 1
    return counts


def predict() -> list[dict]:
    now = datetime.now(timezone.utc)
    end = now + timedelta(minutes=PREDICT_WINDOW_MIN)
    local = now.astimezone(TZ)
    # share of the window that falls in this hour and in the next hour
    left_this_hour = min(PREDICT_WINDOW_MIN, 60 - local.minute) / 60
    in_next_hour = (PREDICT_WINDOW_MIN / 60) - left_this_hour
    h0, h1 = local.hour, (local.hour + 1) % 24

    with db.connect() as c:
        counts = _hour_counts(c)
        flights = [dict(f) for f in c.execute("SELECT * FROM flights WHERE departure > ? AND departure <= ? ORDER BY departure",
                                              (now.isoformat(), end.isoformat()))]
        wos = [dict(w) for w in c.execute(
            "SELECT w.*, t.kit_id FROM amos_work_orders w JOIN task_cards t ON t.id = w.task_card_id "
            "WHERE w.status = 'planned' AND w.planned_start <= ?",
            ((end + timedelta(minutes=AMOS_LEAD_MIN)).isoformat(),))]
        shelf = Counter(r["kit_id"] for r in c.execute("SELECT kit_id FROM prepacks WHERE order_id IS NULL"))
        avail = stock.available(c)
        kits = c.execute("SELECT * FROM kits ORDER BY id").fetchall()

    flight_factor = max(0.5, len(flights) / (AVG_DEPARTURES_PER_HOUR * PREDICT_WINDOW_MIN / 60))
    out = []
    for k in kits:
        reasons = []
        lam = (counts[(k["id"], h0)] * left_this_hour + counts[(k["id"], h1)] * in_next_hour) / HISTORY_DAYS
        per_day = sum(counts[(k["id"], h)] for h in range(24)) / HISTORY_DAYS
        if lam:
            reasons.append(f"History: ordered ≈{lam:.1f}× in this hour on an average day ({per_day:.1f}×/day)")
        where = None
        if k["category"] == "line":
            lam *= flight_factor
            if flights:
                reasons.append(f"{len(flights)} departure(s) from the gates in the next {PREDICT_WINDOW_MIN} min")
                where = flights[0]["gate"]
        p_hist = 1 - math.exp(-lam)
        p_amos = 0.0
        for w in wos:
            if w["kit_id"] == k["id"]:
                p_amos = 0.95
                start = db.parse(w["planned_start"]).astimezone(TZ).strftime("%H:%M")
                reasons.insert(0, f"AMOS {w['wo']}: {w['task_card_id']} on {w['aircraft']} at {w['location_id']}, starts {start}")
                where = w["location_id"]
        p = 1 - (1 - p_hist) * (1 - p_amos)
        lines = json.loads(k["items"])
        can_pack = all(avail.get(i, 0) >= q for i, q in lines)
        out.append({
            "kit_id": k["id"], "name": k["name"], "icon": k["icon"], "category": k["category"],
            "probability": round(p, 3), "expected": round(lam + p_amos, 2), "where": where, "reasons": reasons,
            "on_shelf": shelf[k["id"]], "can_pack": can_pack,
            "suggest_prepack": p >= PREPACK_THRESHOLD and shelf[k["id"]] == 0 and can_pack,
        })
    out.sort(key=lambda x: -x["probability"])
    return out


# ---------- pre-packed kits ----------

def prepack(c, kit_id: int, actor: dict) -> int:
    k = c.execute("SELECT * FROM kits WHERE id = ?", (kit_id,)).fetchone()
    if not k:
        raise stock.StockError("Unknown kit")
    lines = json.loads(k["items"])
    stock.check(c, [tuple(x) for x in lines])
    cur = c.execute("INSERT INTO prepacks (kit_id, created_by, created_at) VALUES (?,?,?)", (kit_id, actor["name"], db.now()))
    for item_id, qty in lines:
        stock.move(c, item_id, -qty, f"Pre-packed {k['name']} kit #{cur.lastrowid}", actor["name"])
    return cur.lastrowid


def unpack(c, prepack_id: int, actor: dict) -> None:
    p = c.execute("SELECT p.*, k.items, k.name FROM prepacks p JOIN kits k ON k.id = p.kit_id WHERE p.id = ?", (prepack_id,)).fetchone()
    if not p or p["order_id"]:
        raise stock.StockError("This kit is not on the shelf")
    for item_id, qty in json.loads(p["items"]):
        stock.move(c, item_id, qty, f"Unpacked {p['name']} kit #{prepack_id}", actor["name"])
    c.execute("DELETE FROM prepacks WHERE id = ?", (prepack_id,))


def shelf() -> list[dict]:
    with db.connect() as c:
        return [dict(r) for r in c.execute(
            "SELECT p.*, k.name, k.icon, k.category FROM prepacks p JOIN kits k ON k.id = p.kit_id "
            "WHERE p.order_id IS NULL ORDER BY p.id")]
