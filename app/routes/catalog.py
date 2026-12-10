"""GET /api/catalog – everything the order screens need: stock, kits (the "basic orders"), task cards,
delivery locations (with the next flight at each gate) and the technicians (so an admin can order for someone)."""
import json

from fastapi import APIRouter, Depends

from .. import database as db
from ..config import DEMO_SPEED, ROBOT_SPEED
from ..seed_data import ROAD_Y
from ..services import auth, stock
from ..services.robots import next_flight

router = APIRouter(prefix="/api", tags=["catalog"])


@router.get("/catalog")
def catalog(user: dict = Depends(auth.current_user)):
    with db.connect() as c:
        locations = []
        for r in c.execute("SELECT * FROM locations ORDER BY kind, id"):
            d = dict(r)
            if r["kind"] == "gate":
                d["flight"] = next_flight(c, r["id"])
            locations.append(d)
        return {
            "items": stock.items(c),
            "kits": [{**dict(r), "items": json.loads(r["items"])} for r in c.execute("SELECT * FROM kits ORDER BY category DESC, id")],
            "task_cards": [dict(r) for r in c.execute("SELECT * FROM task_cards")],
            "locations": locations,
            "technicians": [{"id": r["id"], "name": r["name"]} for r in
                            c.execute("SELECT id, name FROM users WHERE role IN ('technician','admin') AND active = 1")],
            "robot_speed": ROBOT_SPEED * DEMO_SPEED,   # m/s in the demo, for ETA estimates on screen
            "road_y": ROAD_Y,
            "shelf": [r["kit_id"] for r in c.execute("SELECT kit_id FROM prepacks WHERE order_id IS NULL")],
        }


@router.get("/flights")
def flights(user: dict = Depends(auth.current_user)):
    with db.connect() as c:
        return [dict(r) for r in c.execute("SELECT * FROM flights WHERE departure > ? ORDER BY departure", (db.now(),))]
