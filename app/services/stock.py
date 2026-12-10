"""Warehouse stock: what's on the shelf, what's reserved for open orders, and stock movements.

qty        = physically on the shelf
reserved   = in orders that haven't left the warehouse yet (requested / picking), not from a pre-packed kit
available  = qty - reserved  (what a technician can still order)
Stock is taken off the shelf when an order is loaded into a robot, or when a kit is pre-packed."""
from .. import database as db


class StockError(Exception):
    pass


def reserved(c) -> dict[int, int]:
    rows = c.execute(
        "SELECT ol.item_id, SUM(ol.qty) AS q FROM order_lines ol JOIN orders o ON o.id = ol.order_id "
        "WHERE o.status IN ('requested','picking') AND ol.prepacked = 0 GROUP BY ol.item_id").fetchall()
    return {r["item_id"]: r["q"] for r in rows}


def items(c) -> list[dict]:
    res = reserved(c)
    out = []
    for r in c.execute("SELECT * FROM items ORDER BY kind, name"):
        d = dict(r)
        d["reserved"] = res.get(r["id"], 0)
        d["available"] = d["qty"] - d["reserved"]
        d["low"] = d["qty"] <= d["min_qty"]
        out.append(d)
    return out


def available(c) -> dict[int, int]:
    return {i["id"]: i["available"] for i in items(c)}


def check(c, lines: list[tuple[int, int]]) -> None:
    """Raise StockError if any (item_id, qty) line can't be delivered from stock."""
    avail = available(c)
    for item_id, qty in lines:
        if item_id not in avail:
            raise StockError(f"Unknown item {item_id}")
        if qty > avail[item_id]:
            name = c.execute("SELECT name FROM items WHERE id = ?", (item_id,)).fetchone()["name"]
            raise StockError(f"Not enough {name} in stock ({max(avail[item_id], 0)} available)")


def move(c, item_id: int, delta: int, reason: str, actor: str) -> None:
    c.execute("UPDATE items SET qty = qty + ? WHERE id = ?", (delta, item_id))
    c.execute("INSERT INTO stock_moves (item_id, delta, reason, actor, at) VALUES (?,?,?,?,?)",
              (item_id, delta, reason, actor, db.now()))


def moves(c, limit: int = 60) -> list[dict]:
    return [dict(r) for r in c.execute(
        "SELECT m.*, i.name, i.part_number FROM stock_moves m JOIN items i ON i.id = m.item_id "
        "ORDER BY m.id DESC LIMIT ?", (limit,))]
