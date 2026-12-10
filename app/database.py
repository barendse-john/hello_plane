"""SQLite connection, table definitions and loading the mock data."""
import json
import math
import os
import random
import sqlite3
from datetime import datetime, timedelta, timezone

from .config import DB_PATH, HISTORY_DAYS, TZ
from . import seed_data as seed

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT, part_number TEXT UNIQUE, name TEXT, kind TEXT, bin TEXT,
    qty INTEGER, min_qty INTEGER);
CREATE TABLE IF NOT EXISTS stock_moves (
    id INTEGER PRIMARY KEY AUTOINCREMENT, item_id INTEGER, delta INTEGER, reason TEXT, actor TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS kits (
    id INTEGER PRIMARY KEY, name TEXT, category TEXT, icon TEXT, description TEXT, items TEXT, prep_min INTEGER);
CREATE TABLE IF NOT EXISTS task_cards (
    id TEXT PRIMARY KEY, title TEXT, ata TEXT, kit_id INTEGER);
CREATE TABLE IF NOT EXISTS locations (
    id TEXT PRIMARY KEY, name TEXT, kind TEXT, x REAL, y REAL, aircraft TEXT);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, name TEXT, role TEXT,
    pw_hash TEXT, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY, user_id INTEGER, expires TEXT);
CREATE TABLE IF NOT EXISTS robots (
    id INTEGER PRIMARY KEY, name TEXT, kind TEXT, state TEXT, x REAL, y REAL, battery REAL,
    order_id INTEGER, route TEXT, prev_state TEXT, error TEXT, error_at TEXT, helper TEXT, odometer REAL);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT, technician_id INTEGER, location_id TEXT, task_card_id TEXT,
    kit_id INTEGER, priority TEXT, status TEXT, robot_id INTEGER, note TEXT, source TEXT,
    amos_wo TEXT, prepack_id INTEGER, created_at TEXT);
CREATE TABLE IF NOT EXISTS order_lines (
    order_id INTEGER, item_id INTEGER, qty INTEGER, picked INTEGER DEFAULT 0, prepacked INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS order_events (
    order_id INTEGER, status TEXT, actor TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS prepacks (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kit_id INTEGER, created_by TEXT, created_at TEXT, order_id INTEGER);
CREATE TABLE IF NOT EXISTS amos_work_orders (
    wo TEXT PRIMARY KEY, task_card_id TEXT, location_id TEXT, aircraft TEXT, technician_id INTEGER,
    planned_start TEXT, status TEXT, order_id INTEGER, loaded_at TEXT);
CREATE TABLE IF NOT EXISTS flights (
    flight TEXT PRIMARY KEY, destination TEXT, aircraft TEXT, type TEXT, gate TEXT, departure TEXT);
CREATE TABLE IF NOT EXISTS order_history (
    kit_id INTEGER, location_id TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""
# "Reset demo" wipes these. Accounts (users, sessions) are kept so nobody is logged out mid-demo.
TABLES = ("items", "stock_moves", "kits", "task_cards", "locations", "robots", "orders",
          "order_lines", "order_events", "prepacks", "amos_work_orders", "flights", "order_history", "meta")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def connect() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init(reset: bool = False) -> None:
    """Create the tables and load the mock data. reset=True wipes all demo data first (accounts are kept)."""
    with connect() as c:
        if reset:
            for t in TABLES:
                c.execute(f"DROP TABLE IF EXISTS {t}")
        c.executescript(SCHEMA)
        if c.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0:
            _seed(c)


def _seed(c: sqlite3.Connection) -> None:
    from .services.auth import hash_password   # here to avoid a circular import

    t0 = datetime.now(timezone.utc)
    iso = lambda dt: dt.isoformat(timespec="milliseconds")

    c.executemany("INSERT INTO items VALUES (?,?,?,?,?,?,?)", seed.ITEMS)
    c.executemany("INSERT INTO kits VALUES (?,?,?,?,?,?,?)",
                  [(i, n, cat, ic, d, json.dumps(items), p) for i, n, cat, ic, d, items, p in seed.KITS])
    c.executemany("INSERT INTO task_cards VALUES (?,?,?,?)", seed.TASK_CARDS)
    c.executemany("INSERT INTO locations VALUES (?,?,?,?,?,?)", seed.LOCATIONS)
    if c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        c.executemany("INSERT INTO users (id, username, name, role, pw_hash) VALUES (?,?,?,?,?)",
                      [(i, u, n, r, hash_password(seed.DEMO_PASSWORD)) for i, u, n, r in seed.USERS])
    c.executemany("INSERT INTO robots (id, name, kind, state, x, y, battery, odometer) VALUES (?,?,?,?,?,?,?,0)",
                  [(i, n, k, "idle", seed.PARK_X0 + seed.PARK_DX * (i - 1), seed.PARK_Y, 100) for i, n, k in seed.ROBOTS])
    c.executemany("INSERT INTO amos_work_orders VALUES (?,?,?,?,?,?,'planned',NULL,NULL)",
                  [(wo, tc, loc, ac, tech, iso(t0 + timedelta(minutes=m))) for wo, tc, loc, ac, tech, m in seed.AMOS_WORK_ORDERS])
    c.executemany("INSERT INTO flights VALUES (?,?,?,?,?,?)",
                  [(f, d, ac, ty, g, iso(t0 + timedelta(minutes=m))) for f, d, ac, ty, g, m in seed.FLIGHTS])
    c.executemany("INSERT INTO order_history VALUES (?,?,?)", _fake_history(t0))
    c.execute("INSERT OR REPLACE INTO meta VALUES ('seeded_at', ?)", (iso(t0),))


def _fake_history(t0: datetime) -> list[tuple]:
    """Make up HISTORY_DAYS days of past orders, busier in each kit's busy hours. Same every reset (fixed seed)."""
    rnd = random.Random(42)
    gates = [l[0] for l in seed.LOCATIONS if l[2] == "gate"]
    stands = [l[0] for l in seed.LOCATIONS if l[2] == "hangar"]
    kit_cat = {k[0]: k[2] for k in seed.KITS}
    rows = []
    start = (t0 - timedelta(days=HISTORY_DAYS)).replace(minute=0, second=0, microsecond=0)
    for h in range(HISTORY_DAYS * 24):
        hour = start + timedelta(hours=h)
        for kit_id, (per_day, busy) in seed.KIT_DEMAND.items():
            # 85 % of a kit's orders fall in its busy hours, the rest is spread over the other hours
            share = 0.85 / len(busy) if hour.astimezone(TZ).hour in busy else 0.15 / (24 - len(busy))
            lam = per_day * share
            n = _poisson(rnd, lam)
            for _ in range(n):
                loc = rnd.choice(gates if kit_cat[kit_id] == "line" else stands)
                rows.append((kit_id, loc, (hour + timedelta(minutes=rnd.randint(0, 59))).isoformat(timespec="seconds")))
    return rows


def _poisson(rnd: random.Random, lam: float) -> int:
    l, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rnd.random()
        if p <= l:
            return k
        k += 1
