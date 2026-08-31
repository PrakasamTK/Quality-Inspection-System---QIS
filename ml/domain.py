"""
Domain constants for the QIS synthetic manufacturing plant.

Everything the dataset generator, the API and the frontend agree on lives here
so there is a single source of truth for machine IDs, product codes and the
defect taxonomy.
"""

from __future__ import annotations

# --------------------------------------------------------------------------
# Machine fleet
# --------------------------------------------------------------------------
# (machine_id, machine_type, nominal_spindle_rpm, nominal_temp_c, line)
MACHINES: list[tuple[str, str, int, float, str]] = [
    ("M-01", "CNC_MILL", 8200, 62.0, "LINE-A"),
    ("M-02", "CNC_MILL", 8200, 62.0, "LINE-A"),
    ("M-03", "CNC_MILL", 7600, 60.5, "LINE-A"),
    ("M-04", "CNC_LATHE", 4200, 58.0, "LINE-A"),
    ("M-05", "CNC_LATHE", 4200, 58.0, "LINE-B"),
    ("M-06", "INJECTION_MOLDER", 1400, 214.0, "LINE-B"),
    ("M-07", "INJECTION_MOLDER", 1400, 214.0, "LINE-B"),
    ("M-08", "INJECTION_MOLDER", 1250, 208.0, "LINE-B"),
    ("M-09", "HYDRAULIC_PRESS", 900, 48.0, "LINE-C"),
    ("M-10", "HYDRAULIC_PRESS", 900, 48.0, "LINE-C"),
    ("M-11", "GRINDER", 12500, 71.0, "LINE-C"),
    ("M-12", "GRINDER", 12500, 71.0, "LINE-C"),
]

MACHINE_IDS = [m[0] for m in MACHINES]
MACHINE_TYPES = sorted({m[1] for m in MACHINES})
LINES = sorted({m[4] for m in MACHINES})

# --------------------------------------------------------------------------
# Products
# --------------------------------------------------------------------------
# (product_code, name, nominal_hardness_hb, tolerance_mm)
PRODUCTS: list[tuple[str, str, float, float]] = [
    ("PRD-1001", "Gearbox Housing", 180.0, 0.050),
    ("PRD-1002", "Drive Shaft", 240.0, 0.030),
    ("PRD-1003", "Bearing Cap", 165.0, 0.060),
    ("PRD-1004", "Valve Body", 210.0, 0.025),
    ("PRD-1005", "Impeller Blade", 285.0, 0.020),
    ("PRD-1006", "Mounting Bracket", 145.0, 0.080),
]

PRODUCT_CODES = [p[0] for p in PRODUCTS]

# --------------------------------------------------------------------------
# Shifts / operators
# --------------------------------------------------------------------------
SHIFTS = ["A", "B", "C"]          # A = 06-14, B = 14-22, C = 22-06
SHIFT_HOURS = {"A": (6, 14), "B": (14, 22), "C": (22, 6)}
OPERATORS = [f"OP-{i:03d}" for i in range(1, 25)]

# --------------------------------------------------------------------------
# Defect taxonomy
# --------------------------------------------------------------------------
DEFECT_TYPES = [
    "NONE",
    "DIMENSIONAL",     # out of tolerance
    "SURFACE_FINISH",  # roughness above spec
    "CRACK",           # micro-fracture
    "CONTAMINATION",   # coolant / particulate inclusion
    "WARPAGE",         # thermal distortion
]

SEVERITY_LEVELS = ["NONE", "MINOR", "MAJOR", "CRITICAL"]

# --------------------------------------------------------------------------
# Columns produced *after* the part is made (metrology).
# These MUST NOT be used as model features — they would leak the label.
# --------------------------------------------------------------------------
METROLOGY_COLUMNS = [
    "surface_roughness_ra",
    "dimensional_deviation_mm",
    "wall_thickness_mm",
]

TARGET_COLUMN = "is_defective"

ID_COLUMNS = [
    "record_id",
    "timestamp",
    "batch_id",
    "operator_id",
    "defect_type",
    "defect_severity",
    "inspection_result",
]
