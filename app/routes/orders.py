"""Order endpoints:
GET  /api/orders                  list (filters: active, runner_id, technician_id)
POST /api/orders                  create
POST /api/orders/{id}/status      move to the next status
Every change is pushed live to all screens."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..live import hub
from ..services import orders as svc

router = APIRouter(prefix="/api/orders", tags=["orders"])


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


class StatusChange(BaseModel):
    status: str
    user_id: int
    runner_id: int | None = None


@router.get("")
def list_orders(active: bool = False, runner_id: int | None = None, technician_id: int | None = None):
    return svc.list_orders(active, runner_id, technician_id)


@router.post("")
async def create_order(o: NewOrder):
    try:
        order = svc.create_order(o.technician_id, o.stand_id, o.task_card_id, o.priority, o.note,
                                 [(l.item_id, l.qty) for l in o.lines])
    except svc.OrderError as e:
        raise HTTPException(e.status, str(e))
    await hub.broadcast({"type": "order", "event": "created", "order": order})
    return order


@router.post("/{order_id}/status")
async def change_status(order_id: int, s: StatusChange):
    try:
        order = svc.change_status(order_id, s.status, s.user_id, s.runner_id)
    except svc.OrderError as e:
        raise HTTPException(e.status, str(e))
    await hub.broadcast({"type": "order", "event": "status", "order": order})
    return order
