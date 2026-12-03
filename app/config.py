"""Settings and assumptions. Change numbers here, not in the code."""
import os

# Optional shared demo PIN. Set HP_PIN=1234 when starting; empty = no PIN.
DEMO_PIN = os.environ.get("HP_PIN", "")

# Where the SQLite database file lives
DB_PATH = os.environ.get("HP_DB_PATH", os.path.join(os.path.dirname(__file__), "..", "data", "hello_plane.db"))

# Assumptions for ETA and "technician time saved" (replace with measured values from the timed trial)
WALK_SPEED = 1.2        # m/s, average walking speed in a hangar
COUNTER_WAIT_S = 300    # s, waiting time at the magazine counter per trip
PICK_TIME_S = 240       # s, picking time in the magazine

# Order status flow: which status may follow which
FLOW = {
    "requested": ["picking", "cancelled"],
    "picking": ["ready", "cancelled"],
    "ready": ["en_route"],
    "en_route": ["delivered"],
    "delivered": ["confirmed"],
    "confirmed": [],
    "cancelled": [],
}
ACTIVE = ("requested", "picking", "ready", "en_route", "delivered")
