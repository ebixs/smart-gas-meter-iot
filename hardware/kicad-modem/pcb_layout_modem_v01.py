"""Board-level placement for the modem daughterboard v0.1 (single source for the PCB).

Coordinates are millimetres from the board's top-left corner (x right, y down); rotation
is in degrees counter-clockwise as KiCad shows it. ``side`` "B" flips the part to the
bottom layer. Every part in design_modem_v01.PARTS must appear here.

Placement logic (75 x 50 mm, 4 layers):
* EC200U turned 180 degrees so its VBAT, UART/STATUS and USB pads face the carrier header
  along the bottom edge, its antenna pad faces the u.FL on the left edge and its (U)SIM pads
  face the SIM holder on the right.
* J1 (socket) sits on the bottom side so the board stacks over carrier header J6.
* PWRKEY / RESET_N drivers top-right next to those pads; LED lower right.
* The EC200U footprint is drawn from the Hardware Design V1.0 figures (not Quectel's CAD file).
"""

BOARD_W = 75.0
BOARD_H = 50.0
ORIGIN = (100.0, 50.0)
CORNER_R = 2.0
LAYERS = 4  # F.Cu signal + GND pour / In1 solid GND / In2 MODEM_VIN (VBAT) plane / B.Cu signal + GND pour

BOARD_RULES = {
    "min_clearance": 0.15,
    "min_track_width": 0.15,
    "min_via_diameter": 0.45,
    "min_via_annular_width": 0.1,
    "min_through_hole_diameter": 0.25,
    "min_hole_clearance": 0.2,
    "min_hole_to_hole": 0.4,
    "min_copper_edge_clearance": 0.3,
    "min_text_height": 0.8,
    "min_text_thickness": 0.08,
    "min_resolved_spokes": 2,
}

# ref: (x, y, rotation, side)
# U1 pad positions after the 180 degree turn (from the footprint drawn from HW Design V1.0):
#   bottom edge y 38.25: VBAT 57-60 x 28.05-31.95, STATUS 61 x 33.25, TXD 67 x 41.05, RXD 68 x 42.35,
#                        USB_DP/DM/VBUS 69-71 x 43.65-46.25
#   left edge x 22.25:   ANT_MAIN 49 y 30.1
#   right edge x 53.75:  USIM 14-17 y 16.6-12.7, DBG 11/12 y 20.5/19.2, VDD_EXT 7 y 28.8, NET_STATUS 6 y 30.1
#   top edge y 9.75:     PWRKEY 21 x 44.95, RESET_N 20 x 46.25, USB_BOOT 115 x 48.85
PLACEMENT: dict[str, tuple[float, float, float, str]] = {
    "U1": (38.0, 24.0, 180, "F"),
    # VBAT: MLCC sets right under pins 57-60, tantalums and TVS to the lower left
    "C3": (26.0, 41.2, 90, "F"), "C4": (27.2, 41.2, 90, "F"), "C5": (28.4, 41.2, 90, "F"),
    "C6": (30.0, 41.2, 90, "F"), "C7": (31.2, 41.2, 90, "F"), "C8": (32.4, 41.2, 90, "F"),
    "C1": (13.8, 38.5, 90, "F"), "C2": (18.6, 38.5, 90, "F"),
    "D1": (8.3, 36.0, 0, "F"),
    "J2": (3.5, 41.0, 90, "F"),
    # Antenna: pi network in line with ANT_MAIN (y 30.1)
    # (rotations put each part's RF pad on the line: R15 pad 1 toward the module, shunt pads on top,
    #  u.FL signal pin facing the module)
    "R15": (17.6, 30.1, 180, "F"),
    "C14": (19.6, 31.2, 270, "F"),
    "C15": (12.6, 31.2, 270, "F"),
    "J4": (8.0, 30.1, 180, "F"),
    # Carrier header along the bottom edge (bottom side)
    "J1": (4.0, 46.5, 90, "B"),
    # Level shifters under STATUS / TXD / RXD
    "Q5": (34.5, 44.5, 0, "F"), "R7": (37.0, 44.5, 90, "F"),
    "Q4": (40.0, 44.5, 0, "F"), "R6": (42.5, 44.5, 90, "F"),
    "Q3": (45.5, 44.5, 0, "F"), "R5": (48.0, 44.5, 90, "F"),
    # USB test pads under USB_DP/DM/VBUS; debug/VDD_EXT/VBAT/GND pads along the bottom right
    "TP1": (49.5, 42.0, 0, "F"), "TP2": (52.0, 42.0, 0, "F"), "TP3": (54.5, 42.0, 0, "F"),
    "TP4": (55.0, 46.5, 0, "F"), "TP5": (57.5, 46.5, 0, "F"), "TP6": (60.0, 46.5, 0, "F"),
    "TP7": (62.5, 46.5, 0, "F"), "TP8": (65.0, 46.5, 0, "F"),
    # USB_BOOT jumper in the top band (left of the PWRKEY / RESET_N drivers)
    "R16": (39.5, 5.0, 90, "F"), "JP1": (36.5, 6.0, 0, "F"),
    # VDD_EXT decoupling (pad y 28.8)
    "C9": (56.2, 28.8, 90, "F"),
    # Network LED (NET_STATUS pad y 30.1)
    "R8": (59.0, 31.5, 0, "F"), "R9": (59.0, 33.2, 0, "F"), "Q6": (62.5, 32.5, 0, "F"),
    "R10": (67.0, 30.5, 0, "F"), "D2": (67.0, 33.5, 180, "F"),
    # SIM holder (contacts face the module's USIM pads)
    "J3": (66.5, 14.0, 90, "F"),
    "R11": (56.6, 12.7, 0, "F"), "R12": (56.6, 14.0, 0, "F"), "R13": (56.6, 15.3, 0, "F"),
    "C10": (58.6, 23.6, 90, "F"), "C11": (59.9, 23.6, 90, "F"), "C12": (61.2, 23.6, 90, "F"),
    "R14": (56.6, 17.9, 0, "F"), "C13": (56.6, 22.0, 0, "F"),
    "U2": (65.0, 26.6, 0, "F"),
    # PWRKEY / RESET_N drivers above their pads (x 44.95 / 46.25, y 9.75)
    "Q1": (47.0, 5.0, 0, "F"), "R1": (43.5, 4.3, 90, "F"), "R2": (43.5, 7.0, 90, "F"), "C16": (41.5, 5.6, 90, "F"),
    "Q2": (55.0, 5.0, 0, "F"), "R3": (51.5, 4.3, 90, "F"), "R4": (51.5, 7.0, 90, "F"),
}

FAB_ONLY_REFERENCES = {"C3", "C4", "C5", "C6", "C7", "C8", "R11", "R12", "R13", "R14", "C10", "C11", "C12", "C13",
                       "C14", "R15", "J4", "R5", "R6", "R7", "R1", "R2", "R3", "R4", "C16", "R8", "R9", "C9", "R16"}

MOUNTING_HOLES = [
    ("H1", "MountingHole_2.7mm_M2.5", 3.5, 3.5),
    ("H2", "MountingHole_2.7mm_M2.5", 71.5, 46.5),
]

SILKSCREEN = [
    ("SGM MODEM v0.1  EC200U", 22.0, 4.0, 1.2, "F.SilkS"),
    ("U1 footprint: HW Design V1.0", 22.0, 6.2, 0.8, "F.SilkS"),
    ("ANT", 3.2, 27.0, 0.9, "F.SilkS"),
    ("SIM", 72.6, 22.6, 0.9, "F.SilkS"),
    ("NET", 67.0, 36.2, 0.9, "F.SilkS"),
    ("BOOT", 32.6, 6.0, 0.8, "F.SilkS"),
    ("J1 = carrier J6  (pin 1 MODEM_VIN)", 37.0, 49.0, 0.8, "B.SilkS"),
    ("Smart Gas Meter IoT modem v0.1 - bench use only", 37.0, 3.5, 1.0, "B.SilkS"),
]
