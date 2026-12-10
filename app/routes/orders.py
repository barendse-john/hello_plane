"""Order endpoints:
GET  /api/orders                          list (filters: active, mine, status)
POST /api/orders                          create (technician or admin)
PUT  /api/orders/{id}/lines               edit the items before picking starts
POST /api/orders/{id}/lines/{line}/pick   tick a line off on the pick list
POST /api/orders/{id}/status              move to the next status
Every change is pushed live to all screens."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import database as db
from ..live import hub
from ..services import auth
from ..services import orders as svc

router = APIRouter(prefix="/api/orders", tags=["orders"])


class Line(BaseModel):
    item_id: int
    qty: int = Field(1, ge=1, le=50)


class NewOrder(BaseModel):
    location_id: str
    kit_id: int | None = None
    task_card_id: str | None = None
    technician_id: int | None = None      # admin can order for someone else
    amos_wo: str | None = None            # link extra items to an AMOS work order
    priority: str = "normal"
    note: str = ""
    lines: list[Line] = Field(min_length=1)


class Lines(BaseModel):
    lines: list[Line] = Field(min_length=1)


class Pick(BaseModel):
    picked: bool = True


class StatusChange(BaseModel):
    status: str
    robot_id: int | None = None


async def _push(order: dict, event: str):
    await hub.broadcast({"type": "order", "event": event, "order": order})
    if event in ("created", "edited") or order["status"] in ("ready", "cancelled"):
        await hub.broadcast({"type": "stock"})
    if order["status"] in ("ready", "en_route", "confirmed"):
        await hub.push_robots()


@router.get("")
def list_orders(active: bool = False, mine: bool = False, status: str | None = None,
                user: dict = Depends(auth.current_user)):
    return svc.list_orders(active, user["id"] if mine else None, status)


@router.post("")
async def create_order(o: NewOrder, user: dict = Depends(auth.require("technician"))):
    tech = o.technician_id if (user["role"] == "admin" and o.technician_id) else user["id"]
    with db.connect() as c:
        task_card = o.task_card_id
        if o.amos_wo:
            wo = c.execute("SELECT * FROM amos_work_orders WHERE wo = ?", (o.amos_wo,)).fetchone()
            if not wo:
                raise HTTPException(404, "Unknown work order")
            task_card = wo["task_card_id"]
        order = svc.create_order(c, user, tech, o.location_id, [(l.item_id, l.qty) for l in o.lines],
                                 kit_id=o.kit_id, task_card_id=task_card, priority=o.priority, note=o.note,
                                 amos_wo=o.amos_wo)
    await _push(order, "created")
    if order["prepacked"]:
        await hub.broadcast({"type": "prepacks"})
    return order


@router.put("/{order_id}/lines")
async def edit_lines(order_id: int, body: Lines, user: dict = Depends(auth.require("technician"))):
    with db.connect() as c:
        order = svc.update_lines(c, order_id, user, [(l.item_id, l.qty) for l in body.lines])
    await _push(order, "edited")
    await hub.broadcast({"type": "prepacks"})
    return order


@router.post("/{order_id}/lines/{line_id}/pick")
async def pick(order_id: int, line_id: int, body: Pick, user: dict = Depends(auth.require("picker", "warehouse"))):
    with db.connect() as c:
        order = svc.pick_line(c, order_id, line_id, body.picked)
    await _push(order, "picked")
    return order


@router.post("/{order_id}/status")
async def change_status(order_id: int, s: StatusChange, user: dict = Depends(auth.current_user)):
    with db.connect() as c:
        order = svc.change_status(c, order_id, s.status, user, s.robot_id)
    await _push(order, "status")
    if s.status == "cancelled":
        await hub.broadcast({"type": "prepacks"})
        await hub.broadcast({"type": "amos"})
    return order
