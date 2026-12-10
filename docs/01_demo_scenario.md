# RDS – Demonstrator scenario

## Goal of the demo
Show that RDS is a **delivery system**, not just a robot: orders come from the technician *or automatically
from AMOS*, the warehouse picks them on a kitchen-style screen, a robot delivers them, the technician confirms,
stock is updated, every step is logged and booked back to AMOS, and the system predicts what will be needed next.

## Flow
1. **Login** – technician → order dashboard; admin → choose dashboard or admin portal; picker → pick screen; warehouse → stock.
2. **Order** – line maintenance works like a food-delivery app: a menu of kits ("basic orders"), an **Edit** button to
   add extra tools/materials, a basket, check-out with gate/stand, and live tracking of the robot.
   Hangar kits are linked to task cards. "Build your own" lets you order any item.
3. **AMOS → RDS** – work orders that start within 45 minutes become delivery orders automatically.
   The technician gets a notice and can edit the order before picking starts.
4. **Pick screen** – one ticket per order, AOG first, timer colours (green < 3 min, orange < 6 min, red after that).
   Start → tick off lines (bin locations shown) → load into a suitable robot (gates need an outdoor robot) → send.
5. **Robot** – drives warehouse → service road → stand/gate, reports *arrived*, waits until the technician opens
   the compartment and confirms, then drives back to the robot bay and charges.
6. **Robot errors** – robots can report a fault (randomly, or "Simulate error" in the admin portal).
   Pickers get an alert on the robot map, press "I'll go", and "Fixed" when done; the robot carries on.
7. **Stock** – ordering checks what's available; stock is reserved by open orders and taken off the shelf when the
   order is loaded into a robot. Warehouse staff book goods in/out and set minimum levels.
8. **Prediction** – chance per kit of being ordered in the next hour from order history (time of day), the flight
   schedule (more departures = more line jobs) and AMOS work orders. Likely kits are suggested for pre-packing.
   A pre-packed kit skips picking.
9. **RDS → AMOS** – every delivered line is booked as a material issue against its work order (CSV/JSON).

## Roles
| Role        | Device | Main actions |
|-------------|--------|--------------|
| Technician  | Tablet / laptop | Order kits, edit, track robot, confirm receipt, check AMOS orders |
| Picker      | Warehouse screen + phone | Pick tickets, load and send robots, pre-pack kits, fix robot errors |
| Warehouse   | Desktop | Stock levels, goods in/out, bins, minimum levels |
| Admin       | Any | Everything + users, robots, AMOS, overview, reset demo |

## Order status flow
```
requested → picking → ready (loaded in robot) → en_route → delivered (robot arrived) → confirmed
        ↘ cancelled (from requested or picking)
```
Every status change is stored with a timestamp and who/what did it (traceability).

## Still mocked
- AMOS (seeded work orders, no real API), flight schedule, 30 days of order history
- The robots (simulated on a site map; `DEMO_SPEED` makes them 8× faster than real)
- Logins are fine for a demo, not for real aircraft data
