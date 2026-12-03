# Hello Plane – demonstrator

Parts and tools delivered from the magazine to the aircraft, so technicians stay at the aircraft.
This is the ordering app + magazine dashboard demonstrator for the Inholland Engineering & Entrepreneurship project.
All data is mock data.

| Screen | URL | Device |
|---|---|---|
| Role picker | `/` | any |
| Technician | `/technician.html` | tablet |
| Magazine | `/magazine.html` | desktop |
| Runner / robot | `/runner.html` | phone |
| Overview (jury screen) | `/dashboard.html` | big screen |
| Mock MRO system export | `/mro.html` (CSV: `/api/export/mro.csv`) | any |

Screens update live over WebSockets. See `docs/` for the demo scenario and data model.

## Run on the home server (Docker)
```bash
git clone https://github.com/barendse-john/hello_plane.git
cd hello_plane
docker compose up -d --build
```
Open `http://<server-ip>:8000`. The database lives in `./data/` and survives restarts.

Optional demo PIN (asked once per device):
```bash
HP_PIN=1234 docker compose up -d
```

### Making it reachable outside your home network
Pick one, and don't open router ports:
- **Cloudflare Tunnel**: `cloudflared tunnel --url http://localhost:8000` for a quick test URL,
  or a named tunnel with your own domain for something permanent. WebSockets work out of the box.
- **Tailscale**: install it on the server and on the demo devices, then use the server's Tailscale IP.
- **Own domain + Caddy**: uncomment the `caddy` service in `docker-compose.yml` and edit `Caddyfile`.
  This one *does* need ports 80/443 forwarded.

## Run locally without Docker (development / demo fallback)
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Devices on the same wifi or hotspot can use `http://<laptop-ip>:8000`. This is the fallback if the school network blocks the server.

## Demo run (≈ 3 min)
1. Overview → **Reset demo**.
2. Technician (Sanne, stand H2-02, TC-32-041) → add the bearing kit and torque wrench → **Send order**.
3. Magazine → **Start picking** → choose runner Ali → **Ready → runner**.
4. Runner (Ali) → **Picked up – start delivery** → **Delivered**.
5. Technician → **Confirm receipt**.
6. Show the Overview KPIs and the MRO export.

Tip: also order something as **AOG** to show it jumps to the top of the queue.

## Structure
```
app/main.py      API, status flow, KPIs, mock MRO export, WebSocket hub
app/db.py        SQLite schema + mock catalogue, stands, task cards, users
app/static/      the screens (plain HTML/CSS/JS, no build step)
docs/            demo scenario + data model
```

## Assumptions used in the KPIs
- Walking speed 1,2 m/s, walking distances per stand in `app/db.py`
- 5 min waiting at the magazine counter per trip
- 4 min picking time for the ETA

Replace these with measured values from the timed trial.
