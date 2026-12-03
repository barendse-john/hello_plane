"""Mock export to maintenance software (AMOS-style material issue records).
Change the column names here to match a real system."""
import csv
import io

from .orders import list_orders


def mro_records() -> list[dict]:
    orders = sorted((o for o in list_orders() if o["status"] in ("delivered", "confirmed")), key=lambda o: o["id"])
    recs = []
    for o in orders:
        ev = {e["status"]: e for e in o["events"]}
        for l in o["lines"]:
            recs.append({
                "WO_REF": o["task_card"]["id"] if o["task_card"] else "",
                "ATA": o["task_card"]["ata"] if o["task_card"] else "",
                "AC_REG": o["stand"]["aircraft"].split(" ")[0] if o["stand"] else "",
                "LOCATION": o["stand"]["id"] if o["stand"] else "",
                "PART_NO": l["part_number"],
                "DESCRIPTION": l["name"],
                "TYPE": l["kind"].upper(),
                "QTY": l["qty"],
                "ISSUED_BY": (ev.get("picking") or {}).get("user") or "",
                "DELIVERED_BY": o["runner"] or "",
                "RECEIVED_BY": o["technician"] if "confirmed" in ev else "",
                "REQUESTED_AT": ev["requested"]["at"],
                "DELIVERED_AT": ev["delivered"]["at"],
                "HP_ORDER": o["code"],
            })
    return recs


def mro_csv() -> str:
    recs = mro_records()
    buf = io.StringIO()
    if recs:
        w = csv.DictWriter(buf, fieldnames=list(recs[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(recs)
    return "﻿" + buf.getvalue()  # BOM so Excel opens the UTF-8 file correctly
