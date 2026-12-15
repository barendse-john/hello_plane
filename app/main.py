"""RDS demonstrator – starts the web app.

This file only wires the parts together. Where to find things:
  config.py              settings and assumptions (robot speed, AMOS timing, prediction, status flow)
  seed_data.py           mock stock, kits, locations, users, robots, AMOS work orders and flights
  database.py            SQLite tables
  services/              the logic: auth, orders, stock, robots, amos, predict
  routes/                the API endpoints, one file per topic
  static/                the screens (HTML in static/, JS in static/js/, CSS in static/css/)
"""
import asyncio
import contextlib
import logging
import os

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import mimetypes
from fastapi.staticfiles import StaticFiles

mimetypes.add_type("application/manifest+json", ".webmanifest")   # tablet app manifest

from . import database as db
from .config import AMOS_SYNC_S, ROBOT_TICK_S
from .live import hub
from .routes import admin, amos, auth, catalog, orders, predict, robots, stock, websocket
from .services import autopilot
from .services import robots as robot_sim
from .services.orders import OrderError
from .services.robots import RobotError
from .services.stock import StockError

log = logging.getLogger("rds")


async def robot_loop():
    """Drive the robots and push their positions to the screens."""
    while True:
        await asyncio.sleep(ROBOT_TICK_S)
        try:
            res = robot_sim.tick()
            for o in res["arrived"]:
                await hub.broadcast({"type": "order", "event": "status", "order": o})
            for name in res["errors"]:
                await hub.broadcast({"type": "robot_error", "robot": name})
            auto = autopilot.step()   # demo mode: the warehouse picks, loads and sends orders by itself
            for event, o in auto["orders"]:
                await hub.broadcast({"type": "order", "event": event, "order": o})
                if o["status"] == "ready":
                    await hub.broadcast({"type": "stock"})
            if res["moved"] or res["changed"] or auto["robots_changed"] or any(o["status"] in ("ready", "en_route") for _, o in auto["orders"]):
                await hub.push_robots()
        except Exception:
            log.exception("robot simulation step failed")


async def amos_loop():
    """Check AMOS for work orders that start soon."""
    while True:
        try:
            await amos.run_sync()
            hub.last_sync = db.now()
        except Exception:
            log.exception("AMOS sync failed")
        await asyncio.sleep(AMOS_SYNC_S)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    tasks = [asyncio.create_task(robot_loop()), asyncio.create_task(amos_loop())]
    yield
    for t in tasks:
        t.cancel()


app = FastAPI(title="RDS demonstrator", lifespan=lifespan)


@app.middleware("http")
async def no_stale_screens(request: Request, call_next):
    """Browsers must check for a newer HTML/JS/CSS file on every load, so a `git pull` on the server shows up
    after a normal refresh (no old pick screen from the browser cache)."""
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    return response
db.init()

for r in (auth.router, catalog.router, orders.router, stock.router, robots.router, amos.router,
          predict.router, admin.router, websocket.router):
    app.include_router(r)


@app.exception_handler(OrderError)
@app.exception_handler(RobotError)
async def _known_error(request: Request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.exception_handler(StockError)
async def _stock_error(request: Request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=409)


# Must come last: serves the screens for every path that isn't an API route
app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static"), html=True), name="static")
