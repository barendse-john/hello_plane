"""Warehouse stock endpoints (warehouse staff and admin can change stock, everyone logged in can read):
GET   /api/stock                  items with qty / reserved / available + recent stock movements
POST  /api/stock/{id}/adjust      book stock in or out (goods received, count correction, damaged …)
PATCH /api/stock/{id}             change bin, minimum level or name
POST  /api/stock                  add a new item"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import database as db
from ..live import hub
from ..services import auth, stock

router = APIRouter(prefix="/api/stock", tags=["stock"])


class Adjust(BaseModel):
    delta: int = Field(ge=-1000, le=1000)
    reason: str = "Correction"


class Edit(BaseModel):
    name: str | None = None
    bin: str | None = None
    min_qty: int | None = Field(None, ge=0)


class NewItem(BaseModel):
    part_number: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=100)
    kind: str = "part"
    bin: str = ""
    qty: int = Field(0, ge=0)
    min_qty: int = Field(0, ge=0)


@router.get("")
def get_stock(user: dict = Depends(auth.current_user)):
    with db.connect() as c:
        return {"items": stock.items(c), "moves": stock.moves(c)}


@router.post("/{item_id}/adjust")
async def adjust(item_id: int, a: Adjust, user: dict = Depends(auth.require("warehouse"))):
    with db.connect() as c:
        row = c.execute("SELECT qty FROM items WHERE id = ?", (item_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Unknown item")
        if row["qty"] + a.delta < 0:
            raise HTTPException(409, "Stock can't go below zero")
        stock.move(c, item_id, a.delta, a.reason[:80] or "Correction", user["name"])
    await hub.broadcast({"type": "stock"})
    return {"ok": True}


@router.patch("/{item_id}")
async def edit(item_id: int, e: Edit, user: dict = Depends(auth.require("warehouse"))):
    with db.connect() as c:
        for field in ("name", "bin", "min_qty"):
            v = getattr(e, field)
            if v is not None:
                c.execute(f"UPDATE items SET {field} = ? WHERE id = ?", (v, item_id))
    await hub.broadcast({"type": "stock"})
    return {"ok": True}


@router.post("")
async def add_item(n: NewItem, user: dict = Depends(auth.require("warehouse"))):
    if n.kind not in ("part", "tool", "consumable"):
        raise HTTPException(400, "kind must be part, tool or consumable")
    with db.connect() as c:
        if c.execute("SELECT 1 FROM items WHERE part_number = ?", (n.part_number.strip(),)).fetchone():
            raise HTTPException(409, "That part number already exists")
        cur = c.execute("INSERT INTO items (part_number, name, kind, bin, qty, min_qty) VALUES (?,?,?,?,0,?)",
                        (n.part_number.strip(), n.name.strip(), n.kind, n.bin.strip(), n.min_qty))
        if n.qty:
            stock.move(c, cur.lastrowid, n.qty, "New item – first stock", user["name"])
    await hub.broadcast({"type": "stock"})
    return {"ok": True, "id": cur.lastrowid}
