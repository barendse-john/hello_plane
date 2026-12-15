"""Settings and assumptions. Change numbers here, not in the code."""
import os
from zoneinfo import ZoneInfo

# Where the SQLite database file lives
DB_PATH = os.environ.get("RDS_DB_PATH", os.path.join(os.path.dirname(__file__), "..", "data", "rds.db"))

# Local time zone of the airport (busy hours, flight times)
TZ = ZoneInfo(os.environ.get("RDS_TZ", "Europe/Amsterdam"))

# Login sessions stay valid this long (hours)
SESSION_HOURS = 12

# --- Technician time saved (replace with measured values from the timed trial) ---
WALK_SPEED = 1.2        # m/s, average walking speed of a technician
COUNTER_WAIT_S = 300    # s, waiting time at the warehouse counter per trip

# --- Robots ---
ROBOT_SPEED = 1.5       # m/s, real driving speed of a delivery robot
DEMO_SPEED = 8          # robots drive this many times faster in the demo, so a trip takes ~1 min instead of ~10
ROBOT_TICK_S = 1.0      # how often the robot simulation updates (seconds)
ROBOT_ERROR_CHANCE = 0.002   # chance per second of driving that a robot reports an error (0 = never by itself)
BATTERY_PER_100M = 2.0  # % battery used per 100 m driven
BATTERY_LOW = 30        # below this a robot goes charging and can't be loaded
CHARGE_PER_TICK = 1.0   # % battery charged per tick while at the warehouse

# --- AMOS link (mock) ---
AMOS_SYNC_S = 30        # how often RDS checks AMOS for new work orders (seconds)
AMOS_LEAD_MIN = 45      # an order is created this many minutes before the work order starts

# --- Prediction ---
PREDICT_WINDOW_MIN = 60     # predict orders for the next hour
PREPACK_THRESHOLD = 0.5     # suggest pre-packing a kit when the chance of an order is at least 50 %
HISTORY_DAYS = 30           # days of (mock) order history used for the prediction

# Order status flow: which status may follow which
FLOW = {
    "requested": ["picking", "cancelled"],
    "picking": ["ready", "cancelled"],
    "ready": ["en_route"],          # loaded into a robot
    "en_route": ["delivered"],      # set by the robot when it arrives
    "delivered": ["confirmed"],     # technician takes the parts out
    "confirmed": ["finished"],      # technician closes the order when the job is done
    "finished": [],
    "cancelled": [],
}
ACTIVE = ("requested", "picking", "ready", "en_route", "delivered")

# Who may open which screen / do what
ROLES = ("technician", "picker", "warehouse", "admin")
