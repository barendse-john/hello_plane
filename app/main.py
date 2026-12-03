"""Hello Plane demonstrator – starts the web app.

This file only wires the parts together. Where to find things:
  config.py              settings and assumptions (walking speed, PIN, status flow)
  seed_data.py           mock parts, stands, task cards and users
  database.py            SQLite tables
  services/orders.py     order logic and KPIs
  services/mro_export.py export to maintenance software
  routes/                the API endpoints, one file per topic
  static/                the screens (HTML in static/, JS in static/js/, CSS in static/css/)
"""
import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import database as db
from .routes import catalog, dashboard, export, orders, websocket
from .security import pin_guard

app = FastAPI(title="Hello Plane demonstrator")
db.init()

app.middleware("http")(pin_guard)
for r in (catalog.router, orders.router, dashboard.router, export.router, websocket.router):
    app.include_router(r)

# Must come last: serves the screens for every path that isn't an API route
app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static"), html=True), name="static")
