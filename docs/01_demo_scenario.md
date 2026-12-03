# Hello Plane – Demonstrator scenario

## Goal of the demo
Show that Hello Plane is a **delivery system**, not just a robot: a technician
orders parts and tools from the aircraft, the magazine picks them, a runner (or
later a robot) delivers them, the technician confirms, and every step is logged
and can be passed on to maintenance software.

## The story we demo (≈ 3 minutes)
1. **Technician Sanne** works on stand **H2-02** on PH-HPA (Boeing 737-800),
   task card **TC-32-041 "Main wheel & brake assembly replacement"**.
2. On the tablet she opens the task card. Hello Plane suggests the parts and
   tools linked to it. She adds a **wheel bearing kit** and a **torque wrench
   (20–100 N·m)** and sends the order.
3. The **magazine** screen gets the order instantly. The storekeeper marks it
   *picking*, then *ready* and assigns runner **Ali**.
4. Ali's phone shows the delivery and the destination stand. He marks it
   *en route* and then *delivered*.
5. Sanne gets a notification and **confirms receipt** on the tablet.
6. The **overview dashboard** (on the big screen for the jury) shows the order
   timeline, delivery time, and estimated technician walking time saved.
7. The completed order appears in the **mock MRO system export**
   (AMOS-style JSON/CSV) – showing the data link to existing software.

## Roles
| Role        | Device  | Main actions                                         |
|-------------|---------|------------------------------------------------------|
| Technician  | Tablet  | Choose task card, order parts/tools, see ETA, confirm |
| Magazine    | Desktop | See live queue, mark picking/ready, assign runner    |
| Runner      | Phone   | See my deliveries, mark en route / delivered         |
| Overview    | Big screen | All active orders, KPIs, time saved               |

## Order status flow
```
requested → picking → ready → en_route → delivered → confirmed
        ↘ cancelled (from requested or picking)
```
Every status change is stored with a timestamp, so delivery times can be
calculated afterwards.

## Out of scope for the MVP
- Real integration with AMOS / TRAX / other MRO software (mocked)
- Real stock levels / inventory management (mock catalogue)
- The robot itself (a teammate plays the runner)
- Proper user accounts (simple role picker + optional demo PIN)
