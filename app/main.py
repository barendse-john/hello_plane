"""Hello Plane demonstrator – ordering app + magazine dashboard backend."""
import csv
import io
import json
import os
from datetime import datetime

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db

DEMO_PIN = os.environ.get("HP_PIN", "")  # optional shared demo PIN; empty = no PIN
WALK_SPEED = 1.2        # m/s, average walking speed in a hangar
COUNTER_WAIT_S = 300    # s, assumed waiting time at the magazine counter
PICK_TIME_S = 240       # s, assumed picking time for the ETA

FLOW = {
    "requested": ["picking", "cancelled"],
    "picking": ["ready", "cancelled"],
    "ready": ["en_route"],
    "en_route": ["delivered"],
    "delivered": ["confirmed"],
    "confirmed": [],
    "cancelled": [],
}
ACTIVE = ("requested", "picking", "ready", "en_route", "delivered")

app = FastAPI(title="Hello Plane demonstrator")
db.init()


# ---------- optional PIN ----------
@app.middleware("http")
async def pin_guard(request: Request, call_next):
    if DEMO_PIN and request.url.path.startswith("/api") and request.url.path != "/api/config":
        pin = request.headers.get("x-hp-pin") or request.query_params.get("pin")
        if pin != DEMO_PIN:
            return JSONResponse({"detail": "PIN required"}, status_code=401)
    return await call_next(request)


@app.get("/api/config")
def config():
    return {"pin_required": bool(DEMO_PIN)}


# ---------- live updates ----------
class Hub:
    def __init__(self):
        self.clients: set[WebSocket] = set()

    async def broadcast(self, msg: dict):
        dead = []
        for ws in self.clients:
            try:
                await ws.send_json(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)


hub = Hub()


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    if DEMO_PIN and ws.query_params.get("pin") != DEMO_PIN:
        await ws.close(code=4401)
        return
    await ws.accept()
    hub.clients.add(ws)
    try:
        while True:
            await ws.receive_text()  # keep-alive pings from the client
    except WebSocketDisconnect:
        hub.clients.discard(ws)


# ---------- helpers ----------
def parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def order_dict(c, row) -> dict:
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

    walk_m = stand["walk_m"] if stand else 0
    walk_s = walk_m / WALK_SPEED
    ev = {e["status"]: e["at"] for e in events}
    delivery_s = (parse(ev["delivered"]) - parse(ev["requested"])).total_seconds() if "delivered" in ev else None
    eta_s = PICK_TIME_S + walk_s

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
        "eta_s": eta_s,
        "delivery_s": delivery_s,
        "time_saved_s": 2 * walk_s + COUNTER_WAIT_S,
        "next": FLOW.get(row["status"], []),
    }


def get_order(c, order_id: int) -> dict:
    row = c.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Order not found")
    return order_dict(c, row)


# ---------- API ----------
@app.get("/api/catalog")
def catalog():
    with db.connect() as c:
        return {
            "items": [dict(r) for r in c.execute("SELECT * FROM items ORDER BY kind, name")],
            "stands": [dict(r) for r in c.execute("SELECT * FROM stands")],
            "task_cards": [{**dict(r), "items": json.loads(r["items"])} for r in c.execute("SELECT * FROM task_cards")],
            "users": [dict(r) for r in c.execute("SELECT * FROM users")],
        }


@app.get("/api/orders")
def list_orders(active: bool = False, runner_id: int | None = None, technician_id: int | None = None):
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
    q += " ORDER BY CASE priority WHEN 'AOG' THEN 0 ELSE 1 END, id"
    with db.connect() as c:
        return [order_dict(c, r) for r in c.execute(q, args).fetchall()]


class Line(BaseModel):
    item_id: int
    qty: int = Field(1, ge=1, le=50)


class NewOrder(BaseModel):
    technician_id: int
    stand_id: str
    task_card_id: str | None = None
    priority: str = "normal"
    note: str = ""
    lines: list[Line] = Field(min_length=1)


@app.post("/api/orders")
async def create_order(o: NewOrder):
    if o.priority not in ("normal", "AOG"):
        raise HTTPException(400, "priority must be normal or AOG")
    ts = db.now()
    with db.connect() as c:
        cur = c.execute(
            "INSERT INTO orders (technician_id, stand_id, task_card_id, priority, status, note, created_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (o.technician_id, o.stand_id, o.task_card_id, o.priority, "requested", o.note[:500], ts))
        oid = cur.lastrowid
        c.executemany("INSERT INTO order_lines VALUES (?,?,?)", [(oid, l.item_id, l.qty) for l in o.lines])
        c.execute("INSERT INTO order_events VALUES (?,?,?,?)", (oid, "requested", o.technician_id, ts))
        order = get_order(c, oid)
    await hub.broadcast({"type": "order", "event": "created", "order": order})
    return order


class StatusChange(BaseModel):
    status: str
    user_id: int
    runner_id: int | None = None


@app.post("/api/orders/{order_id}/status")
async def change_status(order_id: int, s: StatusChange):
    with db.connect() as c:
        row = c.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Order not found")
        if s.status not in FLOW.get(row["status"], []):
            raise HTTPException(409, f"Cannot go from {row['status']} to {s.status}")
        if s.status == "ready" and not (s.runner_id or row["runner_id"]):
            raise HTTPException(400, "Assign a runner before marking ready")
        if s.runner_id:
            c.execute("UPDATE orders SET runner_id = ? WHERE id = ?", (s.runner_id, order_id))
        c.execute("UPDATE orders SET status = ? WHERE id = ?", (s.status, order_id))
        c.execute("INSERT INTO order_events VALUES (?,?,?,?)", (order_id, s.status, s.user_id, db.now()))
        order = get_order(c, order_id)
    await hub.broadcast({"type": "order", "event": "status", "order": order})
    return order


@app.get("/api/kpis")
def kpis():
    with db.connect() as c:
        orders = [order_dict(c, r) for r in c.execute("SELECT * FROM orders").fetchall()]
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


# ---------- mock MRO-software export (AMOS-style) ----------
def mro_records():
    with db.connect() as c:
        rows = c.execute("SELECT * FROM orders WHERE status IN ('delivered','confirmed') ORDER BY id").fetchall()
        orders = [order_dict(c, r) for r in rows]
    recs = []
    for o in orders:
        ev = {e["status"]: e for e in o["events"]}
        for l in o["lines"]:
            recs.append({
                "WO_REF": o["task_card"]["id"] if o["task_card"] else "",
                "ATA": o["task_card"]["ata"] if o["task_card"] else "",
                "AC_REG": (o["stand"]["aircraft"].split(" ")[0] if o["stand"] else ""),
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


@app.get("/api/export/mro.json")
def export_json():
    return {"source": "Hello Plane", "generated_at": db.now(), "records": mro_records()}


@app.get("/api/export/mro.csv", response_class=PlainTextResponse)
def export_csv():
    recs = mro_records()
    buf = io.StringIO()
    if recs:
        w = csv.DictWriter(buf, fieldnames=list(recs[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(recs)
    return PlainTextResponse("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": "attachment; filename=hello_plane_mro_export.csv"})


@app.post("/api/reset")
async def reset():
    """Wipe all orders and reload the mock data – handy between demo runs."""
    db.init(reset=True)
    await hub.broadcast({"type": "reset"})
    return {"ok": True}


app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static"), html=True), name="static")
