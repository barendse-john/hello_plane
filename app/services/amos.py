"""Mock AMOS link, both directions:
  AMOS -> RDS : work orders that start soon are turned into delivery orders automatically (sync()).
  RDS -> AMOS : every delivered line is booked back as a material issue against its work order (records()).
In a real system sync() would call the AMOS API; here the work orders come from seed_data.AMOS_WORK_ORDERS."""
import csv
import io
import json
from datetime import datetime, timedelta, timezone

from .. import database as db
from ..config import AMOS_LEAD_MIN, TZ
from . import orders

AMOS_ACTOR = {"id": None, "name": "AMOS", "role": "system"}


def work_orders() -> list[dict]:
    with db.connect() as c:
        rows = c.execute(
            "SELECT w.*, t.title, t.ata, t.kit_id, k.name AS kit_name, k.icon, u.name AS technician, l.name AS location "
            "FROM amos_work_orders w JOIN task_cards t ON t.id = w.task_card_id LEFT JOIN kits k ON k.id = t.kit_id "
            "LEFT JOIN users u ON u.id = w.technician_id LEFT JOIN locations l ON l.id = w.location_id "
            "ORDER BY w.planned_start").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["order_code"] = orders.code(r["order_id"]) if r["order_id"] else None
            st = c.execute("SELECT status FROM orders WHERE id = ?", (r["order_id"],)).fetchone() if r["order_id"] else None
            d["order_status"] = st["status"] if st else None
            d["extra_orders"] = [orders.code(x["id"]) for x in c.execute(
                "SELECT id FROM orders WHERE amos_wo = ? AND id != ? AND status != 'cancelled'", (r["wo"], r["order_id"] or 0))]
            d["loads_at"] = (db.parse(r["planned_start"]) - timedelta(minutes=AMOS_LEAD_MIN)).isoformat()
            out.append(d)
        return out


def sync(force_wo: str | None = None) -> list[dict]:
    """Create an order for every planned work order that starts within AMOS_LEAD_MIN minutes
    (or for force_wo right away). Returns the new orders."""
    created = []
    limit = datetime.now(timezone.utc) + timedelta(minutes=AMOS_LEAD_MIN)
    with db.connect() as c:
        for w in c.execute("SELECT w.*, t.kit_id FROM amos_work_orders w JOIN task_cards t ON t.id = w.task_card_id "
                           "WHERE w.status = 'planned'").fetchall():
            if w["wo"] != force_wo and db.parse(w["planned_start"]) > limit:
                continue
            kit = c.execute("SELECT items FROM kits WHERE id = ?", (w["kit_id"],)).fetchone()
            lines = [tuple(x) for x in json.loads(kit["items"])] if kit else []
            start = db.parse(w["planned_start"]).astimezone(TZ).strftime("%H:%M")
            o = orders.create_order(
                c, AMOS_ACTOR, w["technician_id"], w["location_id"], lines, kit_id=w["kit_id"],
                task_card_id=w["task_card_id"], note=f"Auto-loaded from AMOS {w['wo']} (planned start {start})",
                source="AMOS", amos_wo=w["wo"], check_stock=False)
            c.execute("UPDATE amos_work_orders SET status = 'loaded', order_id = ?, loaded_at = ? WHERE wo = ?",
                      (o["id"], db.now(), w["wo"]))
            created.append(o)
    return created


def _wo_ref(o: dict) -> str:
    """Work order from AMOS, else the task card, else the flight number for a line job."""
    if o["amos_wo"]:
        return o["amos_wo"]
    if o["task_card"]:
        return o["task_card"]["id"]
    if o["location"]["kind"] == "gate" and "·" in (o["location"]["aircraft"] or ""):
        return o["location"]["aircraft"].split("·")[-1].strip()
    return ""


def records() -> list[dict]:
    """Material issue records sent back to AMOS: one per delivered order line."""
    out = []
    for o in sorted(orders.list_orders(), key=lambda o: o["id"]):
        if o["status"] not in ("delivered", "confirmed", "finished"):
            continue
        ev = {e["status"]: e for e in o["events"]}
        for l in o["lines"]:
            out.append({
                "RDS_ORDER": o["code"],
                "WO_REF": _wo_ref(o),
                "ATA": o["task_card"]["ata"] if o["task_card"] else "",
                "AC_REG": (o["location"]["aircraft"] or "").split(" ")[0],
                "LOCATION": o["location"]["id"],
                "PART_NO": l["part_number"],
                "DESCRIPTION": l["name"],
                "TYPE": l["kind"].upper(),
                "QTY": l["qty"],
                "ISSUED_BY": (ev.get("ready") or {}).get("actor") or "",
                "DELIVERED_BY": o["robot"] or "",
                "RECEIVED_BY": o["technician"] if "confirmed" in ev else "",
                "REQUESTED_AT": ev["requested"]["at"],
                "DELIVERED_AT": ev["delivered"]["at"],
            })
    return out


def records_csv() -> str:
    recs = records()
    buf = io.StringIO()
    if recs:
        w = csv.DictWriter(buf, fieldnames=list(recs[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(recs)
    return "﻿" + buf.getvalue()  # BOM so Excel opens the UTF-8 file correctly
