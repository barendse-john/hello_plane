"""Mock maintenance-software export: GET /api/export/mro.json and /api/export/mro.csv"""
from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

from .. import database as db
from ..services.mro_export import mro_csv, mro_records

router = APIRouter(prefix="/api/export", tags=["export"])


@router.get("/mro.json")
def export_json():
    return {"source": "Hello Plane", "generated_at": db.now(), "records": mro_records()}


@router.get("/mro.csv", response_class=PlainTextResponse)
def export_csv():
    return PlainTextResponse(mro_csv(), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": "attachment; filename=hello_plane_mro_export.csv"})
