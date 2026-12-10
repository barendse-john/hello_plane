"""Mock AMOS link:
GET  /api/amos/work-orders     work orders in AMOS and whether they've been loaded as RDS orders
POST /api/amos/sync            check AMOS now (also runs automatically every AMOS_SYNC_S seconds)
POST /api/amos/load/{wo}       order the kit for a work order right away (its technician or admin)
GET  /api/amos/issues.json     material issue records sent back to AMOS
GET  /api/amos/issues.csv      same, as a CSV download"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse

from .. import database as db
from ..config import AMOS_LEAD_MIN, AMOS_SYNC_S
from ..live import hub
from ..services import amos, auth

router = APIRouter(prefix="/api/amos", tags=["amos"])


async def run_sync(force_wo: str | None = None) -> list[dict]:
    created = amos.sync(force_wo)
    for o in created:
        await hub.broadcast({"type": "order", "event": "created", "order": o})
    if created:
        await hub.broadcast({"type": "amos"})
        await hub.broadcast({"type": "stock"})
        await hub.broadcast({"type": "prepacks"})
    return created


@router.get("/work-orders")
def work_orders(user: dict = Depends(auth.current_user)):
    return {"work_orders": amos.work_orders(), "lead_min": AMOS_LEAD_MIN, "sync_s": AMOS_SYNC_S,
            "last_sync": hub.last_sync}


@router.post("/sync")
async def sync(user: dict = Depends(auth.require("picker", "warehouse"))):
    created = await run_sync()
    return {"created": [o["code"] for o in created]}


@router.post("/load/{wo}")
async def load(wo: str, user: dict = Depends(auth.require("technician"))):
    with db.connect() as c:
        row = c.execute("SELECT technician_id FROM amos_work_orders WHERE wo = ?", (wo,)).fetchone()
    if not row:
        raise HTTPException(404, "Unknown work order")
    if user["role"] != "admin" and row["technician_id"] != user["id"]:
        raise HTTPException(403, "This work order isn't yours")
    created = await run_sync(force_wo=wo)
    return {"created": [o["code"] for o in created]}


@router.get("/issues.json")
def issues_json(user: dict = Depends(auth.current_user)):
    return {"source": "RDS", "generated_at": db.now(), "records": amos.records()}


@router.get("/issues.csv", response_class=PlainTextResponse)
def issues_csv(user: dict = Depends(auth.current_user)):
    return PlainTextResponse(amos.records_csv(), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": "attachment; filename=rds_amos_material_issues.csv"})
