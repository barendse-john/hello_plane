"""Mock data loaded into an empty database (and after "Reset demo").
Add or change parts, kits, locations, users, robots, AMOS work orders and flights here.
After editing, press "Reset demo" in the admin portal to load the changes."""

# --- Warehouse stock ---
# (id, part number, name, kind: part/tool/consumable, warehouse bin, qty in stock, minimum stock level)
ITEMS = [
    (1, "BRG-KIT-737-MW", "Main wheel bearing kit", "part", "A-03-2", 6, 2),
    (2, "BRK-ASSY-2-1577", "Brake assembly (MLG)", "part", "B-01-1", 2, 1),
    (3, "WHL-ASSY-737-MW", "Main wheel assembly", "part", "B-02-1", 3, 1),
    (4, "TW-20-100", "Torque wrench 20–100 N·m", "tool", "T-01-4", 3, 1),
    (5, "JACK-AXLE-30T", "Axle jack 30 t", "tool", "T-05-1", 2, 1),
    (6, "GRS-MIL-PRF-81322", "Wheel bearing grease", "consumable", "C-02-3", 12, 4),
    (7, "CP-MS24665", "Cotter pin set MS24665", "consumable", "C-04-1", 20, 5),
    (8, "FLT-HYD-737", "Hydraulic filter element", "part", "A-07-3", 5, 2),
    (9, "SEAL-KIT-HYD", "Hydraulic seal kit", "part", "A-07-4", 4, 2),
    (10, "TW-5-25", "Torque wrench 5–25 N·m", "tool", "T-01-2", 3, 1),
    (11, "SKY-500B", "Hydraulic fluid Skydrol 500B (1 L)", "consumable", "C-01-1", 24, 6),
    (12, "LMP-NAV-737", "Navigation light lamp", "part", "A-11-2", 8, 3),
    (13, "MM-FLUKE-87", "Digital multimeter", "tool", "T-08-1", 4, 1),
    (14, "BOR-SCOPE", "Borescope kit", "tool", "T-09-1", 2, 1),
    (15, "OIL-MJ-254", "Engine oil Mobil Jet 254 (1 qt)", "consumable", "C-03-2", 36, 12),
    (16, "GAUGE-TP-200", "Tyre pressure gauge", "tool", "T-02-1", 4, 1),
    (17, "N2-HOSE-ADPT", "Nitrogen inflation hose & adapter", "tool", "T-02-3", 3, 1),
    (18, "LMP-LDG-737", "Landing light lamp", "part", "A-11-4", 4, 2),
    (19, "WIPER-737", "Windshield wiper blade", "part", "A-12-1", 6, 2),
    (20, "TAPE-SPEED", "Speed tape (aluminium)", "consumable", "C-05-1", 10, 3),
    (21, "WIRE-LOCK-032", "Lockwire 0.032 in", "consumable", "C-05-2", 15, 4),
    (22, "PLR-SAFETY", "Safety wire pliers", "tool", "T-03-1", 4, 1),
    (23, "FUSE-KIT-AV", "Avionics fuse & breaker kit", "part", "A-14-1", 5, 2),
    (24, "GAUGE-BRK-WEAR", "Brake wear pin gauge", "tool", "T-02-5", 3, 1),
    (25, "RAG-LINT", "Lint-free rags (pack)", "consumable", "C-06-1", 30, 10),
    (26, "FUNNEL-OIL", "Oil servicing funnel & can", "tool", "T-04-2", 4, 1),
]

# --- Kits = the "basic orders" on the menu. Technicians can edit them before ordering. ---
# (id, name, category: line/hangar, icon name from static/js/icons.js, description, [(item id, qty)], typical picking minutes)
KITS = [
    (1, "Engine oil top-up", "line", "oil", "Oil, funnel and rags for an oil servicing at the gate.", [(15, 3), (26, 1), (25, 1)], 3),
    (2, "Tyre pressure check", "line", "gauge", "Gauge and nitrogen hose for a tyre pressure check.", [(16, 1), (17, 1)], 2),
    (3, "Nav light replacement", "line", "bulb", "Two lamps and a multimeter to fix an inoperative nav light.", [(12, 2), (13, 1)], 3),
    (4, "Landing light replacement", "line", "flashlight", "Landing light lamp, multimeter and small torque wrench.", [(18, 1), (13, 1), (10, 1)], 3),
    (5, "Hydraulic top-up", "line", "droplet", "Skydrol and rags to top up a hydraulic reservoir.", [(11, 2), (25, 2)], 2),
    (6, "Wiper blade replacement", "line", "rain", "Wiper blade and small torque wrench.", [(19, 1), (10, 1)], 2),
    (7, "Fuse / breaker kit", "line", "zap", "Fuse and breaker kit plus multimeter for avionics snags.", [(23, 1), (13, 1)], 2),
    (8, "Speed tape repair", "line", "tape", "Speed tape and rags for a temporary skin repair.", [(20, 1), (25, 1)], 2),
    (9, "Brake wear check", "line", "ruler", "Brake wear pin gauge.", [(24, 1)], 1),
    (10, "Wheel & brake change", "hangar", "wheel", "Everything for TC-32-041: bearing kit, brake, wheel, tools and consumables.",
     [(1, 1), (2, 1), (3, 1), (4, 1), (5, 1), (6, 1), (7, 1)], 8),
    (11, "Hydraulic filter change", "hangar", "filter", "Filter, seals, torque wrench and fluid for TC-29-012.", [(8, 1), (9, 1), (10, 1), (11, 1)], 5),
    (12, "Borescope inspection", "hangar", "scan", "Borescope kit and engine oil for TC-72-115.", [(14, 1), (15, 2)], 4),
    (13, "Lockwire kit", "hangar", "link", "Lockwire and safety wire pliers.", [(21, 1), (22, 1)], 1),
]

# (task card id, title, ATA chapter, kit id) – the kit is what gets ordered when AMOS loads this task card
TASK_CARDS = [
    ("TC-32-041", "Main wheel & brake assembly replacement", "32", 10),
    ("TC-29-012", "Hydraulic filter replacement – system A", "29", 11),
    ("TC-33-207", "Navigation light inoperative – troubleshoot", "33", 3),
    ("TC-72-115", "Engine borescope inspection – HPT stage 1", "72", 12),
]

# --- Site map (metres). Robots drive from the warehouse along the service road (y = 280). ---
# (id, name, kind: warehouse/hangar/gate, x, y, aircraft parked there – gates get theirs from the flight schedule)
LOCATIONS = [
    ("WH", "Warehouse", "warehouse", 80, 260, ""),
    ("H2-01", "Hangar 2 – stand 1", "hangar", 250, 130, "PH-HPB (B737-800)"),
    ("H2-02", "Hangar 2 – stand 2", "hangar", 350, 130, "PH-HPA (B737-800)"),
    ("H2-03", "Hangar 2 – stand 3", "hangar", 450, 130, "PH-HPC (A320neo)"),
    ("D5", "Gate D5", "gate", 640, 420, ""),
    ("D7", "Gate D7", "gate", 780, 420, ""),
    ("D9", "Gate D9", "gate", 920, 420, ""),
]
ROAD_Y = 280
# Robots park and charge in a bay next to the warehouse: robot n stands at (PARK_X0 + PARK_DX * (n - 1), PARK_Y)
PARK_X0, PARK_DX, PARK_Y = 36, 30, 322

# --- People. Everyone's demo password is "demo". ---
# (id, username, display name, role: technician/picker/warehouse/admin)
USERS = [
    (1, "sanne", "Sanne", "technician"),
    (2, "mehmet", "Mehmet", "technician"),
    (3, "kees", "Kees", "picker"),
    (4, "ali", "Ali", "picker"),
    (5, "fatima", "Fatima", "warehouse"),
    (6, "admin", "Admin", "admin"),
]
DEMO_PASSWORD = "demo"

# --- Robots: indoor robots serve the hangar, outdoor robots can also go to the gates ---
# (id, name, kind: indoor/outdoor)
ROBOTS = [
    (1, "RDS-1", "indoor"),
    (2, "RDS-2", "indoor"),
    (3, "RDS-3", "outdoor"),
    (4, "RDS-4", "outdoor"),
]

# --- Mock AMOS work orders. Start times are minutes after "Reset demo". ---
# (work order, task card, location, aircraft reg, technician user id, starts in minutes)
AMOS_WORK_ORDERS = [
    ("WO-261192", "TC-29-012", "H2-01", "PH-HPB", 2, 30),   # within the lead time: loads at the first sync
    ("WO-261187", "TC-32-041", "H2-02", "PH-HPA", 1, 50),   # loads ~5 minutes into the demo
    ("WO-261210", "TC-33-207", "D7", "PH-BXA", 2, 75),
    ("WO-261205", "TC-72-115", "H2-03", "PH-HPC", 1, 100),
]

# --- Mock flight schedule for line maintenance. Departure = minutes after "Reset demo". ---
# (flight, destination, aircraft reg, type, gate, departs in minutes)
FLIGHTS = [
    ("KL1023", "London LHR", "PH-BXA", "B737-800", "D7", 40),
    ("KL1345", "Paris CDG", "PH-EXB", "E195-E2", "D5", 55),
    ("KL1601", "Rome FCO", "PH-BXK", "B737-900", "D9", 70),
    ("HV5121", "Málaga AGP", "PH-HXA", "B737-800", "D5", 95),
    ("KL1775", "Barcelona BCN", "PH-EZK", "E190", "D7", 110),
    ("KL1225", "Copenhagen CPH", "PH-BXO", "B737-800", "D9", 140),
    ("HV6011", "Alicante ALC", "PH-HXB", "B737-800", "D5", 165),
    ("KL1409", "Berlin BER", "PH-EXF", "E195-E2", "D7", 190),
]

# --- How often each kit was ordered in the past: orders per day + busy hours (used to fake 30 days of history) ---
# kit id: (orders per day, busy hours)
LINE_BANKS = list(range(6, 10)) + list(range(11, 15)) + list(range(16, 21))
DAY_SHIFT = list(range(7, 17))
KIT_DEMAND = {
    1: (6.0, LINE_BANKS), 2: (5.0, LINE_BANKS), 3: (1.5, LINE_BANKS), 4: (0.8, LINE_BANKS),
    5: (1.2, LINE_BANKS), 6: (0.6, LINE_BANKS), 7: (1.0, LINE_BANKS), 8: (0.5, LINE_BANKS),
    9: (2.0, LINE_BANKS), 10: (1.0, DAY_SHIFT), 11: (0.6, DAY_SHIFT), 12: (0.4, DAY_SHIFT), 13: (2.0, DAY_SHIFT),
}
