"""SQLite storage + mock seed data for the Hello Plane demonstrator."""
import json
import os
import sqlite3
from datetime import datetime, timezone

DB_PATH = os.environ.get("HP_DB_PATH", os.path.join(os.path.dirname(__file__), "..", "data", "hello_plane.db"))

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

ITEMS = [
    (1, "BRG-KIT-737-MW", "Main wheel bearing kit", "part", "A-03-2"),
    (2, "BRK-ASSY-2-1577", "Brake assembly (MLG)", "part", "B-01-1"),
    (3, "WHL-ASSY-737-MW", "Main wheel assembly", "part", "B-02-1"),
    (4, "TW-20-100", "Torque wrench 20–100 N·m", "tool", "T-01-4"),
    (5, "JACK-AXLE-30T", "Axle jack 30 t", "tool", "T-05-1"),
    (6, "GRS-MIL-PRF-81322", "Wheel bearing grease", "consumable", "C-02-3"),
    (7, "CP-MS24665", "Cotter pin set MS24665", "consumable", "C-04-1"),
    (8, "FLT-HYD-737", "Hydraulic filter element", "part", "A-07-3"),
    (9, "SEAL-KIT-HYD", "Hydraulic seal kit", "part", "A-07-4"),
    (10, "TW-5-25", "Torque wrench 5–25 N·m", "tool", "T-01-2"),
    (11, "SKY-500B", "Hydraulic fluid Skydrol 500B (1 L)", "consumable", "C-01-1"),
    (12, "LMP-NAV-737", "Navigation light lamp", "part", "A-11-2"),
    (13, "MM-FLUKE-87", "Digital multimeter", "tool", "T-08-1"),
    (14, "BOR-SCOPE", "Borescope kit", "tool", "T-09-1"),
    (15, "OIL-MJ-254", "Engine oil Mobil Jet 254 (1 qt)", "consumable", "C-03-2"),
]

STANDS = [
    ("H2-01", "PH-HPB (B737-800)", 140.0),
    ("H2-02", "PH-HPA (B737-800)", 180.0),
    ("H2-03", "PH-HPC (A320neo)", 230.0),
    ("GATE-D7", "Line – gate D7", 900.0),
]

TASK_CARDS = [
    ("TC-32-041", "Main wheel & brake assembly replacement", "32", [1, 2, 3, 4, 5, 6, 7]),
    ("TC-29-012", "Hydraulic filter replacement – system A", "29", [8, 9, 10, 11]),
    ("TC-33-207", "Navigation light inoperative – troubleshoot", "33", [12, 13]),
    ("TC-72-115", "Engine borescope inspection – HPT stage 1", "72", [14, 15]),
]

USERS = [
    (1, "Sanne", "technician"),
    (2, "Mehmet", "technician"),
    (3, "Kees", "magazine"),
    (4, "Ali", "runner"),
    (5, "Robot HP-1", "runner"),
]


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def connect() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init(reset: bool = False) -> None:
    with connect() as c:
        if reset:
            for t in ("items", "stands", "task_cards", "users", "orders", "order_lines", "order_events"):
                c.execute(f"DROP TABLE IF EXISTS {t}")
        c.executescript(SCHEMA)
        if c.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0:
            c.executemany("INSERT INTO items VALUES (?,?,?,?,?)", ITEMS)
            c.executemany("INSERT INTO stands VALUES (?,?,?)", STANDS)
            c.executemany("INSERT INTO task_cards VALUES (?,?,?,?)",
                          [(i, t, a, json.dumps(items)) for i, t, a, items in TASK_CARDS])
            c.executemany("INSERT INTO users VALUES (?,?,?)", USERS)
