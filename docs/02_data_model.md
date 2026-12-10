# RDS – Data model

All data is mock data, stored in SQLite (`data/rds.db`). Tables are created in `app/database.py`,
filled from `app/seed_data.py`.

| Table | What's in it |
|---|---|
| `items` | Parts, tools, consumables: part number, name, kind, bin, **qty on shelf**, **minimum level** |
| `stock_moves` | Every stock change: item, +/− qty, reason (issued to order, pre-packed, goods received …), who, when |
| `kits` | The "basic orders" on the menu: name, category (line/hangar), icon, items + qty, picking minutes |
| `task_cards` | Task card id, title, ATA chapter, the kit it needs |
| `locations` | Warehouse, hangar stands and gates with x/y on the site map (metres) |
| `users` | Username, name, role (technician/picker/warehouse/admin), password hash, active |
| `sessions` | Login tokens |
| `robots` | Name, indoor/outdoor, state, x/y, battery, current order, route, error, who's fixing it, distance driven |
| `orders` | Technician, location, kit, task card, priority (normal/AOG), status, robot, note, source (app/AMOS), AMOS work order, pre-packed kit, created at |
| `order_lines` | Item, qty, picked yes/no, from a pre-packed kit yes/no |
| `order_events` | Audit log: status, who/what (person, robot or AMOS), timestamp |
| `prepacks` | Pre-packed kits on the ready shelf (and which order used them) |
| `amos_work_orders` | Mock AMOS work orders: task card, aircraft, location, technician, planned start, loaded → order |
| `flights` | Mock departures per gate (used for line locations and the prediction) |
| `order_history` | 30 days of generated past orders per kit (used for the prediction) |

## Stock rules
- **available = on shelf − reserved**; reserved = lines of orders that are *requested* or *picking*.
- Stock leaves the shelf when the order is loaded into a robot, or when a kit is pre-packed.
- Cancelling an order frees its reservation; a pre-packed kit goes back on the shelf.

## Derived figures
- **Delivery time** = `delivered.at − requested.at`
- **Technician time saved** per order ≈ 2 × route length ÷ 1,2 m/s + 5 min counter wait (estimate)
- **Prediction** per kit for the next hour: P = 1 − (1 − P_history·flights) × (1 − P_AMOS),
  P_history = 1 − e^(−λ), λ = average orders in this hour of day over 30 days, scaled by departures for line kits;
  P_AMOS = 0,95 when an AMOS work order needing the kit starts soon.
