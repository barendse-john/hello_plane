"""SQLite connection, table definitions and loading the mock data."""
import json
import os
import sqlite3
from datetime import datetime, timezone

from .config import DB_PATH
from .seed_data import ITEMS, STANDS, TASK_CARDS, USERS

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY, part_number TEXT, name TEXT, kind TEXT, bin TEXT);
CREATE TABLE IF NOT EXISTS stands (
    id TEXT PRIMARY KEY, aircraft TEXT, walk_m REAL);
CREATE TABLE IF NOT EXISTS task_cards (
    id TEXT PRIMARY KEY, title TEXT, ata TEXT, items TEXT);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY, name TEXT, role TEXT);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT, technician_id INTEGER, stand_id TEXT,
    task_card_id TEXT, priority TEXT, status TEXT, runner_id INTEGER,
    note TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS order_lines (
    order_id INTEGER, item_id INTEGER, qty INTEGER);
CREATE TABLE IF NOT EXISTS order_events (
    order_id INTEGER, status TEXT, user_id INTEGER, at TEXT);
"""
TABLES = ("items", "stands", "task_cards", "users", "orders", "order_lines", "order_events")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def connect() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init(reset: bool = False) -> None:
    """Create the tables and load the mock data. reset=True wipes everything first."""
    with connect() as c:
        if reset:
            for t in TABLES:
                c.execute(f"DROP TABLE IF EXISTS {t}")
        c.executescript(SCHEMA)
        if c.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0:
            c.executemany("INSERT INTO items VALUES (?,?,?,?,?)", ITEMS)
            c.executemany("INSERT INTO stands VALUES (?,?,?)", STANDS)
            c.executemany("INSERT INTO task_cards VALUES (?,?,?,?)",
                          [(i, t, a, json.dumps(items)) for i, t, a, items in TASK_CARDS])
            c.executemany("INSERT INTO users VALUES (?,?,?)", USERS)
