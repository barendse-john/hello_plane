"""GET /api/catalog – parts, stands, task cards and users for the dropdowns. GET /api/config – is a PIN needed?"""
import json

from fastapi import APIRouter

from .. import database as db
from ..config import DEMO_PIN

router = APIRouter(prefix="/api", tags=["catalog"])


@router.get("/config")
def config():
    return {"pin_required": bool(DEMO_PIN)}


@router.get("/catalog")
def catalog():
    with db.connect() as c:
        return {
            "items": [dict(r) for r in c.execute("SELECT * FROM items ORDER BY kind, name")],
            "stands": [dict(r) for r in c.execute("SELECT * FROM stands")],
            "task_cards": [{**dict(r), "items": json.loads(r["items"])} for r in c.execute("SELECT * FROM task_cards")],
            "users": [dict(r) for r in c.execute("SELECT * FROM users")],
        }
