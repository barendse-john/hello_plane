"""Overview screen endpoints: GET /api/kpis and POST /api/reset (wipe orders between demo runs)."""
from fastapi import APIRouter

from .. import database as db
from ..live import hub
from ..services import orders as svc

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/kpis")
def kpis():
    return svc.kpis()


@router.post("/reset")
async def reset():
    db.init(reset=True)
    await hub.broadcast({"type": "reset"})
    return {"ok": True}
