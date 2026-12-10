"""Prediction and pre-packed kits:
GET    /api/predictions        chance per kit of being ordered in the next hour, with reasons
GET    /api/prepacks           kits waiting on the "ready" shelf
POST   /api/prepacks           pre-pack a kit (takes the parts off the shelf)
DELETE /api/prepacks/{id}      unpack a kit (puts the parts back)"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from .. import database as db
from ..config import PREDICT_WINDOW_MIN, PREPACK_THRESHOLD
from ..live import hub
from ..services import auth
from ..services import predict as svc

router = APIRouter(prefix="/api", tags=["predict"])


class Pack(BaseModel):
    kit_id: int


@router.get("/predictions")
def predictions(user: dict = Depends(auth.current_user)):
    return {"window_min": PREDICT_WINDOW_MIN, "threshold": PREPACK_THRESHOLD, "kits": svc.predict()}


@router.get("/prepacks")
def prepacks(user: dict = Depends(auth.current_user)):
    return svc.shelf()


@router.post("/prepacks")
async def pack(p: Pack, user: dict = Depends(auth.require("picker", "warehouse"))):
    with db.connect() as c:
        pid = svc.prepack(c, p.kit_id, user)
    await hub.broadcast({"type": "prepacks"})
    await hub.broadcast({"type": "stock"})
    return {"id": pid}


@router.delete("/prepacks/{prepack_id}")
async def unpack(prepack_id: int, user: dict = Depends(auth.require("picker", "warehouse"))):
    with db.connect() as c:
        svc.unpack(c, prepack_id, user)
    await hub.broadcast({"type": "prepacks"})
    await hub.broadcast({"type": "stock"})
    return {"ok": True}
