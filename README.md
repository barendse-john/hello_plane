# RDS – demonstrator

Parts and tools delivered from the warehouse to the aircraft by robot, so technicians stay on the job.
This is the demonstrator web app for the Inholland Engineering & Entrepreneurship project.
All data is mock data, and the robots are simulated.

## What it does
1. **Log in.** Technicians go straight to their order dashboard. Admins choose between the dashboard
   (they can order too) and the admin portal. Pickers land on the pick screen, warehouse staff on the stock page.
2. **Order like a food-delivery app.** Pick a kit (a "basic order") from the menu, press **Edit** to add extra
   tools or materials, choose where the robot should go (gate or hangar stand), check out, and follow the robot on a live map.
3. **AMOS link (mock).** Work orders in AMOS are turned into delivery orders automatically 45 minutes before the
   work starts. The technician gets a notice to check and add extras. Delivered parts are booked back to AMOS.
4. **Pick screen (warehouse).** Works like a fast-food kitchen screen: one ticket per order, oldest first,
   AOG on top, a timer that turns orange/red. Tap lines off while picking, load the order into a robot and send it.
5. **Robot map (pickers' phones).** Shows every robot live. When a robot reports an error, pickers get an alert,
   press "I'll go", fix it and press "Fixed".
6. **Stock.** What's on the shelf, reserved and available. Warehouse staff book goods in and out, set bins and minimum levels.
7. **Prediction.** RDS predicts which kits will be ordered in the next hour (order history, flight schedule, AMOS)
   and suggests pre-packing them. A pre-packed kit skips picking, so it leaves in seconds.

| Screen | URL | Who | Device |
|---|---|---|---|
| Login (+ admin choice) | `/` | everyone | any |
| Order (dashboard) | `/order.html` | technician, admin | tablet / laptop |
| **Technician tablet app** | `/tablet/` | technician only (no admin) | Galaxy Tab S9 FE, installable |
| Pick screen | `/kitchen.html` | picker, warehouse, admin | big screen in the warehouse |
| Robot map | `/robots.html` | picker, admin | phone |
| Stock | `/stock.html` | warehouse (edit), picker (view), admin | desktop |
| Admin portal | `/admin.html` | admin | desktop |
| Overview (jury screen) | `/dashboard.html` | admin | big screen |
| AMOS (mock) | `/amos.html` | admin | any |

### Demo accounts
All passwords are `demo` (buttons on the login page fill them in).

| Username | Role |
|---|---|
| `sanne` | technician (hangar) |
| `mehmet` | technician (line / gates) |
| `kees`, `ali` | picker |
| `fatima` | warehouse |
| `admin` | admin |

Change passwords or add people in the admin portal → Users.

## Run on the home server (Docker)
```bash
git clone https://github.com/barendse-john/hello_plane.git
cd hello_plane
docker compose up -d --build
```
Open `http://<server-ip>:8000`. The database lives in `./data/` and survives restarts.

### Making it reachable outside your home network
Pick one, and don't open router ports:
- **Cloudflare Tunnel**: `cloudflared tunnel --url http://localhost:8000` for a quick test URL,
  or a named tunnel with your own domain for something permanent. WebSockets work out of the box.
- **Tailscale**: install it on the server and on the demo devices, then use the server's Tailscale IP.
- **Own domain + Caddy**: uncomment the `caddy` service in `docker-compose.yml` and edit `Caddyfile`.
  This one *does* need ports 80/443 forwarded.

Change the demo passwords before you put it on the internet.

### Using the Cloudflare tunnel you already have (Raspberry Pi)
The tunnel that serves Spend can serve RDS too: one tunnel can have many public hostnames.
1. On the Pi (no Docker needed):
   ```bash
   sudo apt install -y git python3-venv
   git clone -b rds-web-app https://github.com/barendse-john/hello_plane.git rds
   cd rds && ./install-service.sh
   ```
   This makes a Python environment, installs the packages and runs RDS as a background service on port 8000
   that starts at boot (like Spend's `install-service.sh`). Port taken? `PORT=8095 ./install-service.sh`.
   Update later: `git pull && ./install-service.sh`. Logs: `journalctl --user -u rds -f`.
2. Cloudflare dashboard → **Networking → Tunnels** → your tunnel → **Public hostname → Add**:
   `rds.yourdomain.com` → type `HTTP` → URL `localhost:8000`. No change on the Pi is needed.
3. Optional: put Cloudflare Access (One-time PIN) in front, like Spend. The tablet then asks for the email code
   once, before the RDS login. The manifest is loaded with credentials, so installing still works.

## Auto warehouse (demo mode, on by default)
For a demo with one person: orders placed on the tablet are picked line by line, loaded into a free robot and
driven to the aircraft automatically (about 1 minute), and every screen updates live. The technician then presses
**Received** on the tablet and the robot drives back. Robot errors fix themselves after 20 seconds.
Switch it off with **Auto-pick** on the pick screen or in Admin portal → Demo controls when a teammate plays the picker.
Code: `app/services/autopilot.py` (timings at the top).

## Technician tablet app (`/tablet/`)
A separate, installable app for the technicians' tablet (made for the Samsung Galaxy Tab S9 FE).
- Only technicians can log in (the server refuses admins, pickers and warehouse staff), and there is no menu
  to the other screens. The tablet keeps its own login, so an admin login on the same browser doesn't carry over.
- Landscape: menu rail on the left, basket on the right. Portrait: menu at the bottom, basket slides up.
- **Install:** open `https://rds.yourdomain.com/tablet/` in Chrome or Samsung Internet on the tablet →
  menu (⋮ or ☰) → **Install app** / **Add to Home screen**. It then opens full-screen like a normal app.
  Installing needs HTTPS (the Cloudflare tunnel gives you that); a plain `http://<ip>:8000` address only works in the browser.

## Run locally without Docker (development / demo fallback)
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Devices on the same wifi or hotspot can use `http://<laptop-ip>:8000`. This is the fallback if the school network blocks the server.

## Demo run (≈ 5 min)
Open four windows: **Mehmet** (order, laptop), **Kees** (pick screen), **Ali** (robot map on a phone) and **Admin** (overview).
1. Admin portal → Demo controls → **Reset demo**. AMOS immediately loads work order WO-261192 for Mehmet (a hydraulic filter change).
2. Mehmet sees the AMOS notice → **Check & edit** → adds a multimeter → Save.
3. Mehmet orders an **Engine oil top-up** for gate D7, presses **Edit** to add a torque wrench, sets **AOG**, places the order.
4. Kees sees the AOG ticket jump to the top → **Start picking** → ticks off each line → **Load into robot** → **Close lid & send**.
5. Everyone watches the robot drive to D7 (Mehmet: **Track robot**, Ali: robot map, Admin: overview).
6. Admin portal → Robots → **Simulate error** on the robot. Ali's phone alerts → **I'll go** → **Fixed – carry on**.
7. The robot arrives. Mehmet → **Open compartment & confirm receipt**. The robot drives back.
8. Kees pre-packs a suggested kit from **Next hour – predicted orders**. Order that kit as Mehmet: it's marked ⚡ ready-packed and skips picking.
9. Show the stock page (stock went down), the overview KPIs and the AMOS page (material issues booked back).

## Where to edit what
```
app/
  main.py                 wires everything together, runs the robot simulation and the AMOS sync
  config.py               robot speed, demo speed-up, error chance, AMOS timing, prediction settings, status flow
  seed_data.py            mock stock, kits, task cards, site map, users, robots, AMOS work orders, flights
  database.py             SQLite tables + loading the mock data
  live.py                 pushes live updates to all screens
  services/               the logic (no web code)
    auth.py               logins, passwords, roles
    orders.py             creating/editing orders, pick list, status flow, KPIs
    stock.py              stock levels, reservations, stock movements
    robots.py             robot routes, driving, battery, errors
    amos.py               mock AMOS link (work orders in, material issues out)
    predict.py            next-order prediction and pre-packed kits
  routes/                 API endpoints, one file per topic (auth, catalog, orders, stock, robots, amos, predict, admin, websocket)
  static/                 the screens (frontend)
    <screen>.html         one HTML file per screen (layout only)
    js/common.js          shared helpers: login, API calls, header/menu, live updates, pop-ups, formatting
    js/map.js             the site map with live robots (used on 3 screens)
    js/itempicker.js      the "Edit" pop-up for adding extra tools/materials
    js/<screen>.js        logic for that screen
    css/base.css          colours, header, buttons, forms (re-theme here)
    css/components.css    status chips, progress bar, order cards, tables, pop-ups, map
    css/<screen>.css      styling for that screen only
docs/                     demo scenario, data model, Figma workflow
```
Changing a screen's look: edit `static/css/<screen>.css`. Changing what it does: `static/js/<screen>.js`.
Adding a part, kit or location: `app/seed_data.py`, then admin portal → **Reset demo**.

## Assumptions (replace with measured values)
- Technician walking speed 1,2 m/s and 5 min waiting at the counter (used for "time saved")
- Robot speed 1,5 m/s; in the demo robots drive 8× faster so a trip takes about a minute (`DEMO_SPEED`)
- Picking time per kit in `seed_data.py` (`KITS`)
- 30 days of order history are generated, not real
