"""Rolling bearing selection and rating life. Pure math - no FreeCAD here.

Where the line is drawn
-----------------------
A bearing calculation is half mechanics and half catalogue, and the two
must never be confused. This module says, for every number it produces,
which side it came from:

  COMPUTED from the published equations
    the equivalent loads P and P0 (ISO 281, ISO 76), the load-spectrum
    mean, the basic rating life L10, the reliability factor a1 (from the
    Weibull slope, not the table - and it reproduces the table), the
    tapered-roller load factors (e = 1.5 tan a, Y = 0.4 cot a,
    Y0 = 0.22 cot a - these ARE the standard's own relations), the
    required viscosity nu1, the operating viscosity by ASTM D341, the
    viscosity ratio kappa, the fatigue load limit Pu from the contact
    mechanics, the friction moment and the power it burns.

  TABULATED because the standard's answer IS a table
    the deep-groove X/Y factors against Fa/C0, the temperature factor ft
    (ZKL 1978 and SKF 1994), the additional-force factors fd1/fd2/fd3,
    the limiting-speed factor fn against Fa/Fr, the allowable tilt, the
    shaft and housing fit recommendations, the guiding service lives,
    and the fc factor of the ISO 281 rating formula.

  CATALOGUE values that belong to a real bearing from a real maker
    C and C0. The boundary dimensions d, D, B are ISO 15 / ISO 104 and
    are the same for every maker; C and C0 are NOT. The ones here are
    representative of a standard-quality bearing of that designation and
    agree with the major makers to a few percent, which is close enough
    to choose a size and nowhere near good enough to certify one. Put
    your own maker's figures in before you believe a life.

  ASKED FOR, because no equation of mine would be honest
    a2 and a3 of the ISO 281-1990 route, and aSKF of the SKF route.
    Inventor does not compute these either: a2 is a materials-and-
    manufacture judgement and aSKF comes off one of four diagrams. What
    this module does instead is compute kappa, which is the hard half of
    reading that diagram, and then state the diagram's own bounds.
"""

import math

# ---------------------------------------------------------------- families
# alpha is the nominal contact angle in DEGREES (it is quoted in degrees
# everywhere in the bearing literature, so storing radians here would just
# invite the unit slip). p is the life exponent: 3 for a ball, 10/3 for a
# roller, and that is not a convention but the contact - a point contact
# against a line contact.
BALL = "ball"
ROLLER = "roller"

# dmn_grease and dmn_oil are the dm.n ceiling, mm/min, that stands in for
# a catalogue limiting speed when you have not entered one. They are
# CALIBRATED against published limiting speeds rather than taken from the
# old d.n rule of thumb, which runs about half of what real bearings do:
# a 6208 (dm = 60) is quoted at about 9500 rpm on grease, which is
# dm.n = 570000, and a 6220 (dm = 140) at about 3800, which is 530000.
# They remain a rule of thumb across a family, and a catalogue figure for
# the exact bearing beats them every time.

FAMILIES = {
    "DGBB": {
        "name": "Deep groove ball, single row", "kind": BALL, "p": 3.0,
        "alpha": 0.0, "rows": 1, "mu": 0.0015, "xy": "dgbb",
        "dmn_grease": 560000.0, "dmn_oil": 850000.0,
        "note": "The general-purpose bearing: radial load, some axial "
                "either way, high speed, quiet, cheap.",
    },
    "DGBB2": {
        "name": "Deep groove ball, double row", "kind": BALL, "p": 3.0,
        "alpha": 0.0, "rows": 2, "mu": 0.0015, "xy": "dgbb",
        "dmn_grease": 450000.0, "dmn_oil": 680000.0,
        "note": "Twice the rows for more radial capacity in the same bore.",
    },
    "SAB": {
        "name": "Self-aligning ball, double row", "kind": BALL, "p": 3.0,
        "alpha": 0.0, "rows": 2, "mu": 0.0010, "xy": "selfalign",
        "dmn_grease": 560000.0, "dmn_oil": 850000.0,
        "note": "The outer raceway is a sphere, so the inner assembly "
                "swivels: it forgives misalignment no other ball bearing "
                "will. Lowest friction of the lot.",
    },
    "ACBB": {
        "name": "Angular contact ball, single row", "kind": BALL, "p": 3.0,
        "alpha": 40.0, "rows": 1, "mu": 0.0020, "xy": "fixed",
        "e": 1.14, "X1": 1.0, "Y1": 0.0, "X2": 0.35, "Y2": 0.57,
        "X0": 0.5, "Y0": 0.26,
        "dmn_grease": 500000.0, "dmn_oil": 750000.0,
        "note": "Takes axial load in ONE direction only, so it is fitted "
                "in pairs. The 40 degree angle is the B design.",
    },
    "ACBB25": {
        "name": "Angular contact ball, single row, 25 deg", "kind": BALL,
        "p": 3.0, "alpha": 25.0, "rows": 1, "mu": 0.0020, "xy": "fixed",
        "e": 0.68, "X1": 1.0, "Y1": 0.0, "X2": 0.41, "Y2": 0.87,
        "X0": 0.5, "Y0": 0.38,
        "dmn_grease": 560000.0, "dmn_oil": 850000.0,
        "note": "The AC design: less axial capacity than 40 deg, more "
                "radial, and it runs faster.",
    },
    "ACBB15": {
        "name": "Angular contact ball, single row, 15 deg", "kind": BALL,
        "p": 3.0, "alpha": 15.0, "rows": 1, "mu": 0.0020, "xy": "fixed",
        "e": 0.38, "X1": 1.0, "Y1": 0.0, "X2": 0.44, "Y2": 1.47,
        "X0": 0.5, "Y0": 0.46,
        "dmn_grease": 630000.0, "dmn_oil": 1000000.0,
        "note": "The C design, for spindles: stiff radially and the "
                "fastest ball bearing there is.",
    },
    "ACBB2": {
        "name": "Angular contact ball, double row", "kind": BALL, "p": 3.0,
        "alpha": 25.0, "rows": 2, "mu": 0.0024, "xy": "fixed",
        "e": 0.68, "X1": 1.0, "Y1": 0.92, "X2": 0.67, "Y2": 1.41,
        "X0": 1.0, "Y0": 0.78,
        "dmn_grease": 420000.0, "dmn_oil": 630000.0,
        "note": "Two rows back to back in one bearing: axial load both "
                "ways and a moment, from a single seat.",
    },
    "QJ": {
        "name": "Four-point contact ball", "kind": BALL, "p": 3.0,
        "alpha": 35.0, "rows": 2, "mu": 0.0024, "xy": "fixed",
        "e": 0.95, "X1": 1.0, "Y1": 0.66, "X2": 0.60, "Y2": 1.07,
        "X0": 1.0, "Y0": 0.58,
        "dmn_grease": 420000.0, "dmn_oil": 630000.0,
        "note": "Split inner ring, 35 degrees: a thrust bearing that "
                "also guides. Needs a radial load to stay loaded.",
    },
    "CRB": {
        "name": "Cylindrical roller, NU / N (no axial)", "kind": ROLLER,
        "p": 10.0 / 3.0, "alpha": 0.0, "rows": 1, "mu": 0.0011,
        "xy": "radial_only",
        "dmn_grease": 560000.0, "dmn_oil": 850000.0,
        "note": "One ring has no flanges, so the shaft can grow: the "
                "classic non-locating bearing. Carries no axial load.",
    },
    "CRBA": {
        "name": "Cylindrical roller, NJ / NUP (some axial)", "kind": ROLLER,
        "p": 10.0 / 3.0, "alpha": 0.0, "rows": 1, "mu": 0.0011,
        "xy": "cyl_axial",
        "dmn_grease": 560000.0, "dmn_oil": 850000.0,
        "note": "Flanged, so it locates as well: P = Fr up to "
                "Fa/Fr = 0.12 and 0.92 Fr + 0.2 Fa above it.",
    },
    "CRB2": {
        "name": "Cylindrical roller, double row", "kind": ROLLER,
        "p": 10.0 / 3.0, "alpha": 0.0, "rows": 2, "mu": 0.0011,
        "xy": "radial_only",
        "dmn_grease": 380000.0, "dmn_oil": 600000.0,
        "note": "Very high radial capacity and very stiff; for machine "
                "tool spindles with a tapered bore for clearance set.",
    },
    "NRB": {
        "name": "Needle roller", "kind": ROLLER, "p": 10.0 / 3.0,
        "alpha": 0.0, "rows": 1, "mu": 0.0025, "xy": "radial_only",
        "dmn_grease": 330000.0, "dmn_oil": 530000.0,
        "note": "Rollers long and thin: the most radial capacity for the "
                "least radial space there is. No axial load, and it "
                "needs a hardened, ground shaft seat.",
    },
    "SRB": {
        "name": "Spherical roller, double row", "kind": ROLLER,
        "p": 10.0 / 3.0, "alpha": 0.0, "rows": 2, "mu": 0.0018,
        "xy": "spherical",
        "dmn_grease": 330000.0, "dmn_oil": 530000.0,
        "note": "Barrel rollers on a spherical outer raceway: enormous "
                "load, and it shrugs off misalignment and shaft "
                "deflection. The heavy-industry workhorse.",
    },
    "TRB": {
        "name": "Tapered roller, single row", "kind": ROLLER,
        "p": 10.0 / 3.0, "alpha": 14.0, "rows": 1, "mu": 0.0018,
        "xy": "tapered",
        "dmn_grease": 450000.0, "dmn_oil": 700000.0,
        "note": "Combined load in one direction, mounted in opposed "
                "pairs and set to a clearance or a preload. e, Y and Y0 "
                "are DERIVED from the contact angle, not looked up.",
    },
    "TBB": {
        "name": "Thrust ball, single direction", "kind": BALL, "p": 3.0,
        "alpha": 90.0, "rows": 1, "mu": 0.0013, "xy": "thrust_only",
        "dmn_grease": 200000.0, "dmn_oil": 320000.0,
        "note": "Axial load only, one way. It will not take a radial "
                "load at all - give it its own radial bearing.",
    },
    "TCRB": {
        "name": "Thrust cylindrical roller", "kind": ROLLER,
        "p": 10.0 / 3.0, "alpha": 90.0, "rows": 1, "mu": 0.0050,
        "xy": "thrust_only",
        "dmn_grease": 110000.0, "dmn_oil": 180000.0,
        "note": "Very high axial capacity in very little height. The "
                "rollers skid at their inner end, so friction is high "
                "and it wants flood lubrication.",
    },
    "TSRB": {
        "name": "Thrust spherical roller", "kind": ROLLER,
        "p": 10.0 / 3.0, "alpha": 45.0, "rows": 1, "mu": 0.0018,
        "xy": "thrust_spherical",
        "dmn_grease": 160000.0, "dmn_oil": 280000.0,
        "note": "The highest axial capacity of any bearing, plus "
                "self-alignment. Needs a minimum axial load of about "
                "0.0005 C0 to keep the rollers rolling.",
    },
}

FAMILY_ORDER = ["DGBB", "DGBB2", "SAB", "ACBB", "ACBB25", "ACBB15",
                "ACBB2", "QJ", "CRB", "CRBA", "CRB2", "NRB", "SRB",
                "TRB", "TBB", "TCRB", "TSRB"]


# --------------------------------------------------------------- catalogue
# Each row is  (designation, d, D, width, C, C0, extra)
#
#   d, D, width   mm, the ISO 15 (radial) or ISO 104 (thrust) boundary
#                 dimensions. These are the SAME for every maker - that
#                 is what the standard is for - so they are solid ground.
#                 For a tapered roller bearing the width is T, the
#                 assembly width, because that is what you have to leave
#                 room for; B and C of the separate rings are not here.
#   C, C0         kN, basic dynamic and basic static load rating.
#                 CATALOGUE values, representative of a standard-quality
#                 bearing of that designation. None means "I will not
#                 invent this" - the panel shows those as white fields
#                 for you to fill from your maker's table, exactly as
#                 Inventor does for missing manufacturer data.
#   extra         per-bearing calculation data that is genuinely
#                 per-bearing: "Y1"/"Y2"/"Y0" for the self-aligning and
#                 spherical families, "alpha" for a tapered roller
#                 bearing whose angle is not the family default.
_CAT = {}


def _rows(fam, rows):
    out = []
    for r in rows:
        ex = r[6] if len(r) > 6 else None
        out.append({"desig": r[0], "fam": fam, "d": float(r[1]),
                    "D": float(r[2]), "B": float(r[3]),
                    "C": (None if r[4] is None else float(r[4])),
                    "C0": (None if r[5] is None else float(r[5])),
                    "extra": (ex or {})})
    _CAT[fam] = out


# Deep groove ball - dimension series 10, 02, 03, 04 and the thin 18/19.
_rows("DGBB", [
    ("61800", 10, 19, 5, 1.56, 0.80), ("61801", 12, 21, 5, 1.72, 0.93),
    ("61802", 15, 24, 5, 1.98, 1.18), ("61803", 17, 26, 5, 2.12, 1.32),
    ("61804", 20, 32, 7, 3.38, 2.12), ("61805", 25, 37, 7, 4.03, 2.70),
    ("61806", 30, 42, 7, 4.49, 3.25), ("61807", 35, 47, 7, 4.75, 3.65),
    ("61808", 40, 52, 7, 4.95, 4.05), ("61809", 45, 58, 7, 6.37, 5.40),
    ("61810", 50, 65, 7, 6.63, 6.10), ("61811", 55, 72, 9, 9.56, 8.15),
    ("61812", 60, 78, 10, 11.9, 10.2), ("61813", 65, 85, 10, 12.4, 11.4),
    ("61814", 70, 90, 10, 12.7, 12.2), ("61815", 75, 95, 10, 13.0, 13.2),
    ("61816", 80, 100, 10, 13.3, 14.0),
    ("61900", 10, 22, 6, 2.70, 1.27), ("61901", 12, 24, 6, 2.89, 1.46),
    ("61902", 15, 28, 7, 4.30, 2.12), ("61903", 17, 30, 7, 4.49, 2.32),
    ("61904", 20, 37, 9, 6.37, 3.40), ("61905", 25, 42, 9, 7.02, 4.05),
    ("61906", 30, 47, 9, 7.28, 4.55), ("61907", 35, 55, 10, 9.56, 6.20),
    ("61908", 40, 62, 12, 13.8, 9.15), ("61909", 45, 68, 12, 14.1, 10.0),
    ("61910", 50, 72, 12, 14.6, 11.0), ("61911", 55, 80, 13, 16.5, 13.2),
    ("61912", 60, 85, 13, 16.8, 14.3), ("61913", 65, 90, 13, 17.4, 15.3),
    ("61914", 70, 100, 16, 23.8, 21.6), ("61915", 75, 105, 16, 24.2, 23.2),
    ("61916", 80, 110, 16, 24.9, 24.5),
    ("6000", 10, 26, 8, 4.75, 1.96), ("6001", 12, 28, 8, 5.40, 2.36),
    ("6002", 15, 32, 9, 5.85, 2.85), ("6003", 17, 35, 10, 6.05, 3.25),
    ("6004", 20, 42, 12, 9.95, 5.00), ("6005", 25, 47, 12, 11.9, 6.55),
    ("6006", 30, 55, 13, 13.8, 8.30), ("6007", 35, 62, 14, 16.8, 10.2),
    ("6008", 40, 68, 15, 17.8, 11.6), ("6009", 45, 75, 16, 22.1, 14.6),
    ("6010", 50, 80, 16, 22.9, 16.0), ("6011", 55, 90, 18, 29.6, 21.2),
    ("6012", 60, 95, 18, 30.7, 23.2), ("6013", 65, 100, 18, 32.5, 25.0),
    ("6014", 70, 110, 20, 39.7, 31.0), ("6015", 75, 115, 20, 41.6, 33.5),
    ("6016", 80, 125, 22, 49.4, 40.0), ("6017", 85, 130, 22, 50.1, 42.5),
    ("6018", 90, 140, 24, 58.5, 50.0), ("6019", 95, 145, 24, 60.5, 54.0),
    ("6020", 100, 150, 24, 62.4, 57.0),
    ("6200", 10, 30, 9, 5.07, 2.37), ("6201", 12, 32, 10, 6.89, 3.10),
    ("6202", 15, 35, 11, 7.80, 3.75), ("6203", 17, 40, 12, 9.56, 4.75),
    ("6204", 20, 47, 14, 12.7, 6.55), ("6205", 25, 52, 15, 14.0, 7.80),
    ("6206", 30, 62, 16, 19.5, 11.2), ("6207", 35, 72, 17, 25.5, 15.3),
    ("6208", 40, 80, 18, 30.7, 19.0), ("6209", 45, 85, 19, 33.2, 21.6),
    ("6210", 50, 90, 20, 35.1, 23.2), ("6211", 55, 100, 21, 46.2, 29.0),
    ("6212", 60, 110, 22, 52.7, 36.0), ("6213", 65, 120, 23, 60.5, 40.5),
    ("6214", 70, 125, 24, 63.7, 45.0), ("6215", 75, 130, 25, 66.3, 49.0),
    ("6216", 80, 140, 26, 72.8, 55.0), ("6217", 85, 150, 28, 83.2, 64.0),
    ("6218", 90, 160, 30, 95.6, 73.5), ("6219", 95, 170, 32, 108.0, 85.0),
    ("6220", 100, 180, 34, 122.0, 96.5),
    ("6300", 10, 35, 11, 8.06, 3.40), ("6301", 12, 37, 12, 9.75, 4.15),
    ("6302", 15, 42, 13, 11.4, 5.40), ("6303", 17, 47, 14, 13.5, 6.55),
    ("6304", 20, 52, 15, 15.9, 7.80), ("6305", 25, 62, 17, 22.5, 11.6),
    ("6306", 30, 72, 19, 28.1, 16.0), ("6307", 35, 80, 21, 33.2, 19.0),
    ("6308", 40, 90, 23, 42.3, 24.0), ("6309", 45, 100, 25, 55.3, 31.5),
    ("6310", 50, 110, 27, 65.0, 38.0), ("6311", 55, 120, 29, 74.1, 45.0),
    ("6312", 60, 130, 31, 85.2, 52.0), ("6313", 65, 140, 33, 92.3, 60.0),
    ("6314", 70, 150, 35, 104.0, 68.0), ("6315", 75, 160, 37, 112.0, 76.5),
    ("6316", 80, 170, 39, 124.0, 86.5), ("6317", 85, 180, 41, 133.0, 96.5),
    ("6318", 90, 190, 43, 143.0, 104.0),
    ("6319", 95, 200, 45, 153.0, 112.0),
    ("6320", 100, 215, 47, 174.0, 143.0),
    ("6403", 17, 62, 17, 22.9, 10.8), ("6404", 20, 72, 19, 30.7, 15.0),
    ("6405", 25, 80, 21, 35.8, 19.3), ("6406", 30, 90, 23, 43.6, 23.6),
    ("6407", 35, 100, 25, 55.3, 31.0), ("6408", 40, 110, 27, 63.7, 36.5),
    ("6409", 45, 120, 29, 76.1, 45.0), ("6410", 50, 130, 31, 87.1, 52.0),
    ("6411", 55, 140, 33, 99.5, 62.0), ("6412", 60, 150, 35, 108.0, 69.5),
])

# Deep groove ball, double row. Boundary dimensions are ISO; the
# capacities of this family I do not recall well enough to print.
_rows("DGBB2", [
    ("4200", 10, 30, 14, None, None), ("4201", 12, 32, 14, None, None),
    ("4202", 15, 35, 14, None, None), ("4203", 17, 40, 16, None, None),
    ("4204", 20, 47, 18, None, None), ("4205", 25, 52, 18, None, None),
    ("4206", 30, 62, 20, None, None), ("4207", 35, 72, 23, None, None),
    ("4208", 40, 80, 23, None, None), ("4209", 45, 85, 23, None, None),
    ("4210", 50, 90, 23, None, None), ("4211", 55, 100, 25, None, None),
    ("4212", 60, 110, 28, None, None), ("4213", 65, 120, 31, None, None),
])

# Self-aligning ball. Y1 is per bearing; Y2 and e follow from it (see
# load_factors - e is the CONTINUITY of P, not an independent lookup).
_rows("SAB", [
    ("1200", 10, 30, 9, 5.40, 1.16, {"Y1": 2.79, "Y0": 2.9}),
    ("1201", 12, 32, 10, 5.60, 1.25, {"Y1": 2.69, "Y0": 2.8}),
    ("1202", 15, 35, 11, 7.61, 1.70, {"Y1": 2.69, "Y0": 2.8}),
    ("1203", 17, 40, 12, 7.93, 1.86, {"Y1": 2.59, "Y0": 2.7}),
    ("1204", 20, 47, 14, 9.95, 2.60, {"Y1": 2.41, "Y0": 2.5}),
    ("1205", 25, 52, 15, 12.0, 3.35, {"Y1": 2.41, "Y0": 2.5}),
    ("1206", 30, 62, 16, 15.6, 4.75, {"Y1": 2.31, "Y0": 2.4}),
    ("1207", 35, 72, 17, 19.9, 6.30, {"Y1": 2.41, "Y0": 2.5}),
    ("1208", 40, 80, 18, 19.9, 6.95, {"Y1": 2.41, "Y0": 2.5}),
    ("1209", 45, 85, 19, 21.6, 7.80, {"Y1": 2.41, "Y0": 2.5}),
    ("1210", 50, 90, 20, 22.1, 8.50, {"Y1": 2.50, "Y0": 2.6}),
    ("1211", 55, 100, 21, 26.5, 10.4, {"Y1": 2.50, "Y0": 2.6}),
    ("1212", 60, 110, 22, 31.2, 12.5, {"Y1": 2.50, "Y0": 2.6}),
    ("1213", 65, 120, 23, 31.9, 13.4, {"Y1": 2.59, "Y0": 2.7}),
    ("2204", 20, 47, 18, 12.7, 3.20, {"Y1": 1.99, "Y0": 2.1}),
    ("2205", 25, 52, 18, 12.4, 3.35, {"Y1": 2.11, "Y0": 2.2}),
    ("2206", 30, 62, 20, 15.6, 4.40, {"Y1": 2.21, "Y0": 2.3}),
    ("2207", 35, 72, 23, 25.1, 7.20, {"Y1": 1.99, "Y0": 2.1}),
    ("2208", 40, 80, 23, 26.0, 8.00, {"Y1": 1.99, "Y0": 2.1}),
    ("2209", 45, 85, 23, 26.5, 8.80, {"Y1": 2.11, "Y0": 2.2}),
    ("2210", 50, 90, 23, 27.1, 9.65, {"Y1": 2.21, "Y0": 2.3}),
    ("2211", 55, 100, 25, 34.5, 12.5, {"Y1": 2.11, "Y0": 2.2}),
    ("2212", 60, 110, 28, 43.6, 15.6, {"Y1": 1.99, "Y0": 2.1}),
    ("2213", 65, 120, 31, 55.3, 19.6, {"Y1": 1.90, "Y0": 2.0}),
])

# Angular contact ball, 40 degrees (the B design).
_rows("ACBB", [
    ("7200 B", 10, 30, 9, 8.06, 4.05), ("7201 B", 12, 32, 10, 9.56, 4.90),
    ("7202 B", 15, 35, 11, 10.8, 5.70), ("7203 B", 17, 40, 12, 12.4, 6.80),
    ("7204 B", 20, 47, 14, 16.8, 9.30), ("7205 B", 25, 52, 15, 19.0, 11.0),
    ("7206 B", 30, 62, 16, 25.1, 15.3), ("7207 B", 35, 72, 17, 32.5, 20.4),
    ("7208 B", 40, 80, 18, 39.7, 25.5), ("7209 B", 45, 85, 19, 42.3, 28.5),
    ("7210 B", 50, 90, 20, 43.6, 31.0), ("7211 B", 55, 100, 21, 56.1, 39.0),
    ("7212 B", 60, 110, 22, 65.0, 46.5), ("7213 B", 65, 120, 23, 76.1, 54.0),
    ("7214 B", 70, 125, 24, 81.9, 60.0), ("7215 B", 75, 130, 25, 85.2, 64.0),
    ("7216 B", 80, 140, 26, 97.5, 73.5), ("7217 B", 85, 150, 28, 108.0, 83.0),
    ("7218 B", 90, 160, 30, 127.0, 100.0),
    ("7303 B", 17, 47, 14, 19.0, 10.0), ("7304 B", 20, 52, 15, 22.1, 12.0),
    ("7305 B", 25, 62, 17, 31.9, 18.0), ("7306 B", 30, 72, 19, 41.0, 23.6),
    ("7307 B", 35, 80, 21, 48.8, 29.0), ("7308 B", 40, 90, 23, 61.8, 37.5),
    ("7309 B", 45, 100, 25, 76.1, 47.5), ("7310 B", 50, 110, 27, 90.0, 57.0),
    ("7311 B", 55, 120, 29, 102.0, 67.0),
    ("7312 B", 60, 130, 31, 114.0, 78.0),
    ("7313 B", 65, 140, 33, 127.0, 88.0),
    ("7314 B", 70, 150, 35, 140.0, 100.0),
    ("7315 B", 75, 160, 37, 153.0, 112.0),
    ("7316 B", 80, 170, 39, 163.0, 125.0),
])

# 25 and 15 degree angular contact: same ISO boundary dimensions, but the
# capacity changes with the contact angle, so it is left for you to enter.
_rows("ACBB25", [
    ("7204 AC", 20, 47, 14, None, None), ("7205 AC", 25, 52, 15, None, None),
    ("7206 AC", 30, 62, 16, None, None), ("7207 AC", 35, 72, 17, None, None),
    ("7208 AC", 40, 80, 18, None, None), ("7209 AC", 45, 85, 19, None, None),
    ("7210 AC", 50, 90, 20, None, None), ("7211 AC", 55, 100, 21, None, None),
    ("7212 AC", 60, 110, 22, None, None), ("7305 AC", 25, 62, 17, None, None),
    ("7306 AC", 30, 72, 19, None, None), ("7307 AC", 35, 80, 21, None, None),
    ("7308 AC", 40, 90, 23, None, None), ("7309 AC", 45, 100, 25, None, None),
    ("7310 AC", 50, 110, 27, None, None),
])
_rows("ACBB15", [
    ("7004 C", 20, 42, 12, None, None), ("7005 C", 25, 47, 12, None, None),
    ("7006 C", 30, 55, 13, None, None), ("7007 C", 35, 62, 14, None, None),
    ("7008 C", 40, 68, 15, None, None), ("7009 C", 45, 75, 16, None, None),
    ("7010 C", 50, 80, 16, None, None), ("7011 C", 55, 90, 18, None, None),
    ("7012 C", 60, 95, 18, None, None), ("7204 C", 20, 47, 14, None, None),
    ("7205 C", 25, 52, 15, None, None), ("7206 C", 30, 62, 16, None, None),
    ("7207 C", 35, 72, 17, None, None), ("7208 C", 40, 80, 18, None, None),
    ("7209 C", 45, 85, 19, None, None), ("7210 C", 50, 90, 20, None, None),
])
_rows("ACBB2", [
    ("3204", 20, 47, 20.6, None, None), ("3205", 25, 52, 20.6, None, None),
    ("3206", 30, 62, 23.8, None, None), ("3207", 35, 72, 27.0, None, None),
    ("3208", 40, 80, 30.2, None, None), ("3209", 45, 85, 30.2, None, None),
    ("3210", 50, 90, 30.2, None, None), ("3211", 55, 100, 33.3, None, None),
    ("3212", 60, 110, 36.5, None, None), ("3304", 20, 52, 22.2, None, None),
    ("3305", 25, 62, 25.4, None, None), ("3306", 30, 72, 30.2, None, None),
    ("3307", 35, 80, 34.9, None, None), ("3308", 40, 90, 36.5, None, None),
])
_rows("QJ", [
    ("QJ 206", 30, 62, 16, None, None), ("QJ 207", 35, 72, 17, None, None),
    ("QJ 208", 40, 80, 18, None, None), ("QJ 209", 45, 85, 19, None, None),
    ("QJ 210", 50, 90, 20, None, None), ("QJ 211", 55, 100, 21, None, None),
    ("QJ 212", 60, 110, 22, None, None), ("QJ 214", 70, 125, 24, None, None),
    ("QJ 216", 80, 140, 26, None, None), ("QJ 218", 90, 160, 30, None, None),
])

# Cylindrical roller, single row. NU (and N) take no axial load at all;
# NJ and NUP are the same boundary dimensions with a flange, so they are
# listed under CRBA with the same capacities.
_CRB_ROWS = [
    ("204", 20, 47, 14, 25.1, 22.4), ("205", 25, 52, 15, 28.6, 27.0),
    ("206", 30, 62, 16, 44.0, 36.5), ("207", 35, 72, 17, 56.0, 48.0),
    ("208", 40, 80, 18, 70.4, 58.5), ("209", 45, 85, 19, 76.5, 68.0),
    ("210", 50, 90, 20, 82.0, 73.5), ("211", 55, 100, 21, 108.0, 100.0),
    ("212", 60, 110, 22, 127.0, 118.0), ("213", 65, 120, 23, 150.0, 140.0),
    ("214", 70, 125, 24, 156.0, 146.0), ("215", 75, 130, 25, 174.0, 166.0),
    ("216", 80, 140, 26, 190.0, 180.0), ("217", 85, 150, 28, 229.0, 216.0),
    ("218", 90, 160, 30, 270.0, 255.0), ("219", 95, 170, 32, 300.0, 290.0),
    ("220", 100, 180, 34, 340.0, 325.0),
    ("304", 20, 52, 15, 35.5, 29.0), ("305", 25, 62, 17, 48.4, 41.5),
    ("306", 30, 72, 19, 64.4, 55.0), ("307", 35, 80, 21, 86.5, 75.0),
    ("308", 40, 90, 23, 106.0, 95.0), ("309", 45, 100, 25, 137.0, 125.0),
    ("310", 50, 110, 27, 160.0, 150.0), ("311", 55, 120, 29, 190.0, 180.0),
    ("312", 60, 130, 31, 212.0, 200.0), ("313", 65, 140, 33, 250.0, 240.0),
    ("314", 70, 150, 35, 285.0, 275.0), ("315", 75, 160, 37, 310.0, 305.0),
    ("316", 80, 170, 39, 325.0, 320.0),
]
_rows("CRB", [("NU " + r[0],) + r[1:] for r in _CRB_ROWS])
_rows("CRBA", [("NJ " + r[0],) + r[1:] for r in _CRB_ROWS])
_rows("CRB2", [
    ("NN 3006", 30, 55, 19, None, None), ("NN 3007", 35, 62, 20, None, None),
    ("NN 3008", 40, 68, 21, None, None), ("NN 3009", 45, 75, 23, None, None),
    ("NN 3010", 50, 80, 23, None, None), ("NN 3011", 55, 90, 26, None, None),
    ("NN 3012", 60, 95, 26, None, None), ("NN 3013", 65, 100, 26, None, None),
    ("NN 3014", 70, 110, 30, None, None), ("NN 3016", 80, 125, 34, None, None),
    ("NN 3018", 90, 140, 37, None, None), ("NN 3020", 100, 150, 37, None, None),
])

# Needle roller with inner ring, the NA 49 series.
_rows("NRB", [
    ("NA 4900", 10, 22, 13, 10.8, 14.3),
    ("NA 4901", 12, 24, 13, 11.2, 15.6),
    ("NA 4902", 15, 28, 13, 12.5, 18.3),
    ("NA 4903", 17, 30, 13, 13.2, 20.0),
    ("NA 4904", 20, 37, 17, 22.0, 32.0),
    ("NA 4905", 25, 42, 17, 24.6, 38.0),
    ("NA 4906", 30, 47, 17, 26.0, 42.5),
    ("NA 4907", 35, 55, 20, 37.4, 61.0),
    ("NA 4908", 40, 62, 22, 45.5, 76.5),
    ("NA 4909", 45, 68, 22, 48.4, 85.0),
    ("NA 4910", 50, 72, 22, 50.0, 91.5),
    ("NA 4911", 55, 80, 25, 63.7, 118.0),
    ("NA 4912", 60, 85, 25, 67.1, 129.0),
])

# Spherical (self-aligning) roller, double row. Y1 per bearing again.
_rows("SRB", [
    ("22205", 25, 52, 18, 44.0, 43.0, {"Y1": 2.4, "Y0": 2.5}),
    ("22206", 30, 62, 20, 59.2, 58.5, {"Y1": 2.4, "Y0": 2.5}),
    ("22207", 35, 72, 23, 81.9, 81.5, {"Y1": 2.4, "Y0": 2.5}),
    ("22208", 40, 80, 23, 90.0, 93.0, {"Y1": 2.4, "Y0": 2.5}),
    ("22209", 45, 85, 23, 93.0, 98.0, {"Y1": 2.5, "Y0": 2.6}),
    ("22210", 50, 90, 23, 95.6, 104.0, {"Y1": 2.6, "Y0": 2.7}),
    ("22211", 55, 100, 25, 123.0, 137.0, {"Y1": 2.5, "Y0": 2.6}),
    ("22212", 60, 110, 28, 156.0, 173.0, {"Y1": 2.4, "Y0": 2.5}),
    ("22213", 65, 120, 31, 193.0, 216.0, {"Y1": 2.3, "Y0": 2.4}),
    ("22214", 70, 125, 31, 200.0, 228.0, {"Y1": 2.4, "Y0": 2.5}),
    ("22215", 75, 130, 31, 207.0, 245.0, {"Y1": 2.5, "Y0": 2.6}),
    ("22216", 80, 140, 33, 236.0, 280.0, {"Y1": 2.5, "Y0": 2.6}),
    ("22217", 85, 150, 36, 276.0, 335.0, {"Y1": 2.4, "Y0": 2.5}),
    ("22218", 90, 160, 40, 325.0, 390.0, {"Y1": 2.3, "Y0": 2.4}),
    ("22219", 95, 170, 43, 380.0, 455.0, {"Y1": 2.3, "Y0": 2.4}),
    ("22220", 100, 180, 46, 420.0, 510.0, {"Y1": 2.3, "Y0": 2.4}),
    ("22308", 40, 90, 33, 150.0, 150.0, {"Y1": 1.9, "Y0": 2.0}),
    ("22309", 45, 100, 36, 190.0, 193.0, {"Y1": 1.9, "Y0": 2.0}),
    ("22310", 50, 110, 40, 232.0, 240.0, {"Y1": 1.9, "Y0": 2.0}),
    ("22311", 55, 120, 43, 275.0, 290.0, {"Y1": 1.9, "Y0": 2.0}),
    ("22312", 60, 130, 46, 320.0, 340.0, {"Y1": 1.9, "Y0": 2.0}),
    ("22313", 65, 140, 48, 355.0, 390.0, {"Y1": 2.0, "Y0": 2.1}),
    ("22314", 70, 150, 51, 405.0, 450.0, {"Y1": 2.0, "Y0": 2.1}),
    ("22315", 75, 160, 55, 455.0, 510.0, {"Y1": 2.0, "Y0": 2.1}),
    ("22316", 80, 170, 58, 500.0, 570.0, {"Y1": 2.0, "Y0": 2.1}),
])

# Tapered roller, single row. The width is T, the assembly width.
# alpha is the nominal contact angle in degrees: 302xx and 303xx are
# shallow, 322xx and 313xx steep. e, Y and Y0 are DERIVED from it.
_rows("TRB", [
    ("30203", 17, 40, 13.25, 17.2, 17.0, {"alpha": 14.0}),
    ("30204", 20, 47, 15.25, 24.2, 24.5, {"alpha": 14.0}),
    ("30205", 25, 52, 16.25, 26.9, 27.5, {"alpha": 14.0}),
    ("30206", 30, 62, 17.25, 36.3, 37.5, {"alpha": 14.0}),
    ("30207", 35, 72, 18.25, 45.1, 48.0, {"alpha": 14.0}),
    ("30208", 40, 80, 19.75, 54.5, 58.0, {"alpha": 14.0}),
    ("30209", 45, 85, 20.75, 60.5, 65.5, {"alpha": 14.0}),
    ("30210", 50, 90, 21.75, 65.5, 73.5, {"alpha": 14.0}),
    ("30211", 55, 100, 22.75, 84.2, 95.0, {"alpha": 14.0}),
    ("30212", 60, 110, 23.75, 95.2, 108.0, {"alpha": 14.0}),
    ("30213", 65, 120, 24.75, 111.0, 127.0, {"alpha": 14.0}),
    ("30214", 70, 125, 26.25, 123.0, 140.0, {"alpha": 14.0}),
    ("30215", 75, 130, 27.25, 130.0, 150.0, {"alpha": 14.0}),
    ("30216", 80, 140, 28.25, 148.0, 173.0, {"alpha": 14.0}),
    ("30217", 85, 150, 30.5, 168.0, 200.0, {"alpha": 14.0}),
    ("30218", 90, 160, 32.5, 190.0, 228.0, {"alpha": 14.0}),
    ("30302", 15, 42, 14.25, 25.1, 23.2, {"alpha": 12.5}),
    ("30303", 17, 47, 15.25, 32.0, 30.5, {"alpha": 12.5}),
    ("30304", 20, 52, 16.25, 39.7, 38.0, {"alpha": 12.5}),
    ("30305", 25, 62, 18.25, 54.0, 52.0, {"alpha": 12.5}),
    ("30306", 30, 72, 20.75, 72.1, 69.5, {"alpha": 12.5}),
    ("30307", 35, 80, 22.75, 90.0, 88.0, {"alpha": 12.5}),
    ("30308", 40, 90, 25.25, 114.0, 114.0, {"alpha": 12.5}),
    ("30309", 45, 100, 27.25, 143.0, 140.0, {"alpha": 12.5}),
    ("30310", 50, 110, 29.25, 174.0, 173.0, {"alpha": 12.5}),
    ("30311", 55, 120, 31.5, 202.0, 204.0, {"alpha": 12.5}),
    ("30312", 60, 130, 33.5, 229.0, 236.0, {"alpha": 12.5}),
    ("30313", 65, 140, 36.0, 266.0, 280.0, {"alpha": 12.5}),
    ("30314", 70, 150, 38.0, 303.0, 320.0, {"alpha": 12.5}),
    ("30315", 75, 160, 40.0, 342.0, 365.0, {"alpha": 12.5}),
    ("32206", 30, 62, 21.25, 42.4, 44.0, {"alpha": 28.8}),
    ("32207", 35, 72, 24.25, 56.1, 60.0, {"alpha": 28.8}),
    ("32208", 40, 80, 24.75, 63.7, 69.5, {"alpha": 28.8}),
    ("32209", 45, 85, 24.75, 68.2, 76.5, {"alpha": 28.8}),
    ("32210", 50, 90, 24.75, 70.4, 81.5, {"alpha": 28.8}),
    ("32211", 55, 100, 26.75, 90.0, 104.0, {"alpha": 28.8}),
    ("32212", 60, 110, 29.75, 108.0, 129.0, {"alpha": 28.8}),
    ("32213", 65, 120, 32.75, 132.0, 160.0, {"alpha": 28.8}),
])

# Thrust ball, single direction. d, D, H per ISO 104; the width here is H.
_rows("TBB", [
    ("51100", 10, 24, 9, 10.0, 18.0), ("51101", 12, 26, 9, 10.4, 19.3),
    ("51102", 15, 28, 9, 11.0, 21.6), ("51103", 17, 30, 9, 11.4, 23.2),
    ("51104", 20, 35, 10, 16.3, 33.5), ("51105", 25, 42, 11, 19.9, 45.0),
    ("51106", 30, 47, 11, 20.8, 50.0), ("51107", 35, 52, 12, 22.1, 57.0),
    ("51108", 40, 60, 13, 29.1, 78.0), ("51109", 45, 65, 14, 31.9, 88.0),
    ("51110", 50, 70, 14, 33.2, 96.5), ("51111", 55, 78, 16, 44.9, 127.0),
    ("51112", 60, 85, 17, 48.4, 143.0), ("51113", 65, 90, 18, 50.1, 153.0),
    ("51114", 70, 95, 18, 51.0, 160.0), ("51115", 75, 100, 19, 58.5, 186.0),
    ("51116", 80, 105, 19, 60.5, 200.0),
    ("51200", 10, 26, 11, 12.7, 21.2), ("51201", 12, 28, 11, 13.8, 24.0),
    ("51202", 15, 32, 12, 17.0, 30.0), ("51203", 17, 35, 12, 18.2, 33.5),
    ("51204", 20, 40, 14, 22.4, 44.0), ("51205", 25, 47, 15, 27.6, 55.0),
    ("51206", 30, 52, 16, 28.1, 62.0), ("51207", 35, 62, 18, 39.7, 88.0),
    ("51208", 40, 68, 19, 46.2, 106.0), ("51209", 45, 73, 20, 47.5, 112.0),
    ("51210", 50, 78, 22, 55.3, 137.0), ("51211", 55, 90, 25, 73.5, 180.0),
    ("51212", 60, 95, 26, 76.1, 193.0),
])
_rows("TCRB", [
    ("81104", 20, 40, 12, None, None), ("81105", 25, 45, 12, None, None),
    ("81106", 30, 50, 13, None, None), ("81107", 35, 55, 13, None, None),
    ("81108", 40, 60, 13, None, None), ("81110", 50, 70, 14, None, None),
    ("81112", 60, 85, 17, None, None), ("81206", 30, 52, 16, None, None),
    ("81208", 40, 68, 19, None, None), ("81210", 50, 78, 22, None, None),
    ("81212", 60, 95, 26, None, None),
])
_rows("TSRB", [
    ("29412", 60, 130, 42, None, None), ("29413", 65, 140, 45, None, None),
    ("29414", 70, 150, 48, None, None), ("29415", 75, 160, 51, None, None),
    ("29416", 80, 170, 54, None, None), ("29418", 90, 190, 60, None, None),
    ("29420", 100, 210, 67, None, None), ("29320", 100, 170, 42, None, None),
    ("29322", 110, 190, 48, None, None), ("29324", 120, 210, 54, None, None),
])


def catalogue(fam=None):
    """Every bearing of a family, or all of them when fam is None."""
    if fam is None:
        out = []
        for f in FAMILY_ORDER:
            out.extend(_CAT.get(f, []))
        return out
    return list(_CAT.get(fam, []))


def find(desig, fam=None):
    """The catalogue entry with this designation, or None."""
    for b in catalogue(fam):
        if b["desig"] == desig:
            return b
    return None


# ------------------------------------------------------------ load factors
# The ISO 281 table for a single-row deep groove ball bearing. X is 0.56
# throughout; what changes with Fa/C0 is Y, because a bigger axial load
# tilts the contact and so changes how much of it the raceway feels.
#
# The published table has an e column too, and it is NOT independent
# data: e is where the two branches of P must agree. Below e,
# P = Fr; above it, P = 0.56 Fr + Y Fa. Setting them equal at
# Fa/Fr = e gives
#
#       Fr = 0.56 Fr + Y e Fr   ->   e = (1 - 0.56) / Y = 0.44 / Y
#
# and that reproduces all six published e values to two decimals. So e is
# derived here and the published column is kept only to check against.
# The same argument, with each family's own X, gives every other family's
# e - including the standard's own e = 1.5 tan(alpha) for a tapered
# roller bearing, which drops straight out of 0.6 / (0.4 cot alpha).
_DGBB_FaC0 = (0.025, 0.04, 0.07, 0.13, 0.25, 0.5)
_DGBB_Y = (2.0, 1.8, 1.6, 1.4, 1.2, 1.0)
_DGBB_E_PUBLISHED = (0.22, 0.24, 0.27, 0.31, 0.37, 0.44)


def _interp(x, xs, ys):
    """Linear interpolation, flat outside the ends."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            t = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + t * (ys[i] - ys[i - 1])
    return ys[-1]


def transition_point(b, Fr, C0=None, iters=40):
    """The axial load at which P changes branch, in N.

    For most families e is a constant and this is just Fr.e. For a deep
    groove ball bearing e depends on Fa itself, through Y(Fa/C0), so the
    transition is where Fa/Fr = e(Fa) - a fixed point, found by iteration.
    Probing at e(Fa = 0) instead lands in the wrong branch on both sides
    and makes a continuity check pass without testing anything."""
    Fr = abs(float(Fr))
    if Fr <= 0.0:
        return 0.0
    Fa = 0.0
    for _ in range(iters):
        f = load_factors(b, Fa, C0)
        if f["e"] is None:
            return None
        nxt = Fr * f["e"]
        if abs(nxt - Fa) < 1e-12 * max(1.0, Fa):
            return nxt
        Fa = 0.5 * (Fa + nxt)
    return Fa


def transition_e(X1, Y1, X2, Y2):
    """Where P's two branches meet: e = (X1 - X2) / (Y2 - Y1).

    This is not a lookup. Below e, P = X1 Fr + Y1 Fa; above it,
    P = X2 Fr + Y2 Fa. P must not jump, so at Fa/Fr = e the two agree,
    and solving for e gives this. Returns None when the branches are
    parallel (no transition)."""
    dY = Y2 - Y1
    if abs(dY) < 1e-12:
        return None
    return (X1 - X2) / dY


def load_factors(b, Fa=0.0, C0=None):
    """The X and Y factors for this bearing at this axial load.

    b is a catalogue entry. Fa in N and C0 in N are needed only for the
    deep groove family, whose Y depends on Fa/C0. Returns a dict with
    X1/Y1 (at or below the transition), X2/Y2 (above it), e, X0/Y0 for
    the static check, and "e_source" saying how e was arrived at."""
    fam = FAMILIES[b["fam"]]
    xy = fam["xy"]
    ex = b.get("extra") or {}
    o = {"xy": xy, "kind": fam["kind"], "p": fam["p"],
         "alpha": float(ex.get("alpha", fam["alpha"])),
         "rows": fam["rows"], "mu": fam["mu"]}
    if xy == "dgbb":
        cap = C0 if (C0 and C0 > 0) else ((b["C0"] or 0.0) * 1e3)
        r = (abs(Fa) / cap) if cap > 0 else 0.0
        Y = _interp(r, _DGBB_FaC0, _DGBB_Y)
        o.update({"X1": 1.0, "Y1": 0.0, "X2": 0.56, "Y2": Y,
                  "X0": 0.6, "Y0": 0.5, "FaC0": r, "radial": True})
    elif xy == "fixed":
        o.update({"X1": fam["X1"], "Y1": fam["Y1"], "X2": fam["X2"],
                  "Y2": fam["Y2"], "X0": fam["X0"], "Y0": fam["Y0"],
                  "radial": True})
    elif xy == "selfalign":
        # X = 0.65 above the transition; Y2 = 1.55 Y1 reproduces the
        # published pairs for this family to about 1 %.
        Y1 = float(ex.get("Y1", 2.4))
        o.update({"X1": 1.0, "Y1": Y1, "X2": 0.65, "Y2": 1.55 * Y1,
                  "X0": 1.0, "Y0": float(ex.get("Y0", Y1 + 0.1)),
                  "radial": True})
    elif xy == "spherical":
        Y1 = float(ex.get("Y1", 2.4))
        o.update({"X1": 1.0, "Y1": Y1, "X2": 0.67, "Y2": 1.5 * Y1,
                  "X0": 1.0, "Y0": float(ex.get("Y0", Y1 + 0.1)),
                  "radial": True})
    elif xy == "tapered":
        a = math.radians(o["alpha"])
        cot = (1.0 / math.tan(a)) if math.tan(a) > 1e-9 else 0.0
        o.update({"X1": 1.0, "Y1": 0.0, "X2": 0.4, "Y2": 0.4 * cot,
                  "X0": 0.5, "Y0": 0.22 * cot, "radial": True})
    elif xy == "cyl_axial":
        o.update({"X1": 1.0, "Y1": 0.0, "X2": 0.92, "Y2": 0.2,
                  "X0": 1.0, "Y0": 0.0, "radial": True})
    elif xy == "radial_only":
        o.update({"X1": 1.0, "Y1": 0.0, "X2": 1.0, "Y2": 0.0,
                  "X0": 1.0, "Y0": 0.0, "radial": True})
    elif xy == "thrust_only":
        o.update({"X1": 0.0, "Y1": 1.0, "X2": 0.0, "Y2": 1.0,
                  "X0": 0.0, "Y0": 1.0, "radial": False})
    elif xy == "thrust_spherical":
        o.update({"X1": 1.2, "Y1": 1.0, "X2": 1.2, "Y2": 1.0,
                  "X0": 2.7, "Y0": 1.0, "radial": False})
    else:
        raise ValueError("unknown load factor model %r" % xy)
    if xy == "cyl_axial":
        # The one family whose e is STATED rather than derived - and the
        # one family where P is therefore discontinuous. Continuity would
        # put the transition at (1 - 0.92)/0.2 = 0.4; the source says
        # 0.12, and at 0.12 the upper branch gives 0.92 + 0.2(0.12) =
        # 0.944 Fr against the lower branch's Fr. So P DROPS by 5.6 % as
        # the axial load crosses the threshold. That is in the source, not
        # here, and it means the rule is deliberately conservative below
        # the threshold rather than smooth across it.
        o["e"] = 0.12
        o["e_source"] = ("0.12, stated by the standard for NJ and NUP - "
                         "not a continuity point: P steps down 5.6 % "
                         "there, because continuity would have put it at "
                         "0.40")
        o["discontinuous"] = True
    else:
        e = transition_e(o["X1"], o["Y1"], o["X2"], o["Y2"])
        o["e"] = e
        o["e_source"] = ("e = (X1 - X2) / (Y2 - Y1), the point where P's "
                         "two branches meet" if e is not None else
                         "no transition: one branch throughout")
    return o


# --------------------------------------------------------- equivalent load
def equiv_dynamic(b, Fr, Fa, fd=1.0, C0=None):
    """Dynamic equivalent load P in N, per ISO 281.

    P = X Fr + Y Fa, with the branch chosen by Fa/Fr against e, then
    multiplied by the factor of additional forces fd. Fr and Fa in N.
    Returns (P, detail)."""
    Fr = abs(float(Fr)); Fa = abs(float(Fa))
    f = load_factors(b, Fa, C0)
    e = f["e"]
    ratio = (Fa / Fr) if Fr > 0 else float("inf")
    if f["xy"] == "thrust_only":
        P = Fa
        branch = "axial only"
    elif f["xy"] == "thrust_spherical":
        P = Fa + 1.2 * Fr
        branch = "P = Fa + 1.2 Fr"
    elif f["xy"] == "radial_only":
        P = Fr
        branch = "radial only"
    elif e is None or ratio <= e:
        P = f["X1"] * Fr + f["Y1"] * Fa
        branch = "Fa/Fr <= e"
    else:
        P = f["X2"] * Fr + f["Y2"] * Fa
        branch = "Fa/Fr > e"
    P *= float(fd)
    f.update({"P": P, "branch": branch, "ratio": ratio, "fd": float(fd)})
    return P, f


def equiv_static(b, Fr, Fa):
    """Static equivalent load P0 in N, per ISO 76.

    For a radial bearing P0 is the GREATER of X0 Fr + Y0 Fa and Fr - the
    second branch matters because at small axial load the formula can
    fall below the radial load itself, which would be nonsense."""
    Fr = abs(float(Fr)); Fa = abs(float(Fa))
    f = load_factors(b, Fa)
    if f["xy"] == "thrust_only":
        return Fa
    if f["xy"] == "thrust_spherical":
        return Fa + 2.7 * Fr
    if f["xy"] == "radial_only":
        return Fr
    return max(f["X0"] * Fr + f["Y0"] * Fa, Fr)


def spectrum_load(P_list, n_list, t_list, p=3.0):
    """The equivalent load of a duty cycle, and its mean speed.

    Fatigue damage goes as P^p, so the load that does the same damage as
    a varying one is the p-th power mean weighted by REVOLUTIONS, not by
    time: a period at 3000 rpm does ten times the revolutions of the same
    minutes at 300 rpm. Returns (P_eq, n_mean)."""
    num = 0.0; den = 0.0; tt = 0.0; rev = 0.0
    for P, n, t in zip(P_list, n_list, t_list):
        w = abs(float(n)) * abs(float(t))
        num += w * (abs(float(P)) ** p)
        den += w
        tt += abs(float(t))
        rev += w
    if den <= 0.0:
        return 0.0, 0.0
    return (num / den) ** (1.0 / p), (rev / tt if tt > 0 else 0.0)


# ------------------------------------------------------------------- life
WEIBULL_BETA = 1.5

RELIABILITIES = (90.0, 95.0, 96.0, 97.0, 98.0, 99.0)
A1_PUBLISHED = (1.0, 0.62, 0.53, 0.44, 0.33, 0.21)


def a1(R_percent, beta=WEIBULL_BETA):
    """Life adjustment factor for reliability.

    Bearing fatigue life is Weibull distributed with a slope of about
    1.5, so the life at reliability R relative to the 90 % life is
    (ln(1/R) / ln(1/0.9))^(1/beta). That is a derivation, and it
    reproduces the published a1 column to better than 1 % at every one of
    its six rows - which is as close as a two-decimal table can be read,
    and the reason this function is here instead of the table."""
    R = float(R_percent) / 100.0
    if not (0.0 < R < 1.0):
        return None
    return (math.log(1.0 / R) / math.log(1.0 / 0.9)) ** (1.0 / beta)


def basic_life(C, P, p=3.0):
    """Basic rating life L10 in MILLION revolutions, (C/P)^p. C, P in N."""
    if P <= 0.0 or C <= 0.0:
        return float("inf")
    return (C / P) ** p


def life_hours(L10_Mrev, rpm):
    """Million revolutions to hours."""
    if rpm <= 0.0:
        return float("inf")
    return L10_Mrev * 1e6 / (60.0 * abs(rpm))


def hours_to_Mrev(hours, rpm):
    """Hours to million revolutions - the inverse, for a required life."""
    return hours * 60.0 * abs(rpm) / 1e6


def fatigue_load_limit(C0, kind=BALL):
    """The fatigue load limit Pu in the same unit as C0.

    C0 is defined at a contact stress of 4200 MPa for a ball bearing and
    4000 MPa for a roller; Pu is the load at which the stress reaches
    about 1500 MPa, below which the steel does not fatigue at all.
    Hertz gives stress against load, so the ratio follows:

      point contact  p ~ Q^(1/3)  ->  Pu/C0 = (1500/4200)^3 = 1/22.0
      line contact   p ~ Q^(1/2)  ->  Pu/C0 = (1500/4000)^2 = 1/7.1

    Published values give about C0/23.7 for deep groove ball bearings and
    about C0/7.5 for cylindrical rollers, so this derivation lands within
    8 %. Use your maker's Pu if you have it; this is a stand-in."""
    if kind == BALL:
        return C0 * (1500.0 / 4200.0) ** 3
    return C0 * (1500.0 / 4000.0) ** 2


# ------------------------------------------------------------- lubrication
GREASE = "grease"
OIL = "oil"

# ISO 3448 viscosity grades. nu40 is the grade itself (that is what the
# number means); nu100 is typical of a mineral oil of viscosity index
# about 95. A synthetic of the same grade has a higher nu100, so if you
# know your oil's two data points, enter them instead of a grade.
VG_GRADES = {
    "ISO VG 10": (10.0, 2.6), "ISO VG 15": (15.0, 3.4),
    "ISO VG 22": (22.0, 4.3), "ISO VG 32": (32.0, 5.4),
    "ISO VG 46": (46.0, 6.8), "ISO VG 68": (68.0, 8.7),
    "ISO VG 100": (100.0, 11.4), "ISO VG 150": (150.0, 15.0),
    "ISO VG 220": (220.0, 19.4), "ISO VG 320": (320.0, 24.5),
    "ISO VG 460": (460.0, 30.5), "ISO VG 680": (680.0, 38.0),
    "ISO VG 1000": (1000.0, 48.0),
}
VG_ORDER = ["ISO VG 10", "ISO VG 15", "ISO VG 22", "ISO VG 32",
            "ISO VG 46", "ISO VG 68", "ISO VG 100", "ISO VG 150",
            "ISO VG 220", "ISO VG 320", "ISO VG 460", "ISO VG 680",
            "ISO VG 1000"]


def viscosity_required(dm_mm, rpm):
    """Required viscosity nu1 at operating temperature, mm2/s.

    The oil must be thick enough to hold the rolling elements off the
    raceway, and how thick depends on how fast the contact sweeps and how
    big it is. The published fits are

        n <  1000 rpm:  nu1 = 45000 n^-0.83 dm^-0.5
        n >= 1000 rpm:  nu1 =  4500 n^-0.5  dm^-0.5

    with dm = (d + D)/2 in mm. Note they do NOT meet exactly at 1000 rpm
    - the published curve is a pair of fits to one diagram, not one
    function, so there is a small step there and it is in the source."""
    dm = abs(float(dm_mm)); n = abs(float(rpm))
    if dm <= 0.0 or n <= 0.0:
        return None
    if n < 1000.0:
        return 45000.0 * (n ** -0.83) * (dm ** -0.5)
    return 4500.0 * (n ** -0.5) * (dm ** -0.5)


def viscosity_at(nu40, nu100, T_C):
    """Kinematic viscosity at T_C, by the ASTM D341 (Walther) equation.

    log10(log10(nu + 0.7)) = A - B log10(T) with T in KELVIN. Two data
    points fix A and B, so a grade's 40 and 100 degree values give the
    viscosity at any temperature. This is exact arithmetic on the
    published relation, not an interpolation."""
    nu40 = float(nu40); nu100 = float(nu100); T = float(T_C) + 273.15
    if nu40 <= 0.0 or nu100 <= 0.0 or T <= 0.0 or nu100 >= nu40:
        return None
    y1 = math.log10(math.log10(nu40 + 0.7))
    y2 = math.log10(math.log10(nu100 + 0.7))
    x1 = math.log10(40.0 + 273.15)
    x2 = math.log10(100.0 + 273.15)
    Bw = (y1 - y2) / (x2 - x1)
    Aw = y1 + Bw * x1
    y = Aw - Bw * math.log10(T)
    try:
        return 10.0 ** (10.0 ** y) - 0.7
    except OverflowError:
        return None


def viscosity_ratio(nu, nu1):
    """kappa = nu / nu1: how much thicker the oil is than it needs to be.

    Below 1 the film is thinner than the roughness and the surfaces touch;
    above about 4 there is nothing more to gain and the drag starts to
    cost more than the film is worth."""
    if not nu or not nu1 or nu1 <= 0.0:
        return None
    return nu / nu1


CONTAMINATION = {
    "Extreme cleanliness (particles the size of the film)": (0.8, 1.0),
    "High cleanliness (oil filtered, sealed-for-life bearing)": (0.6, 0.8),
    "Normal cleanliness (oil filtered, shielded bearing)": (0.5, 0.6),
    "Slight contamination": (0.3, 0.5),
    "Typical contamination (no seal, coarse filter, wear debris)": (0.1, 0.3),
    "Heavy contamination (dirty surroundings, poor seal)": (0.0, 0.1),
    "Very heavy contamination": (0.0, 0.0),
}
CONTAMINATION_ORDER = [
    "Extreme cleanliness (particles the size of the film)",
    "High cleanliness (oil filtered, sealed-for-life bearing)",
    "Normal cleanliness (oil filtered, shielded bearing)",
    "Slight contamination",
    "Typical contamination (no seal, coarse filter, wear debris)",
    "Heavy contamination (dirty surroundings, poor seal)",
    "Very heavy contamination",
]

ASKF_MIN = 0.1
ASKF_MAX = 50.0
ASKF_NOTE = (
    "aSKF comes off one of four diagrams against eta_c (Pu/P) and kappa, "
    "and this module will not pretend to a curve fit it cannot check. "
    "What it does compute is the hard half: kappa, from the oil you named "
    "and the speed and size of the bearing, by the published nu1 fit and "
    "the ASTM D341 viscosity equation. Read aSKF off the diagram at that "
    "kappa and the eta_c (Pu/P) shown, and type it in. The diagram's own "
    "bounds: aSKF tends to 0.1 as eta_c (Pu/P) tends to zero, a kappa "
    "above 4 is read on the kappa = 4 curve, and the source says it is "
    "not meaningful to use a value above 50.")


# ---------------------------------------------------- the factor tables
# Effect of temperature on the dynamic capacity. Two catalogues, and they
# disagree: ZKL starts derating at 100 C, SKF not until 150. Both are
# offered because which one you use is a decision, not a fact.
FT_TABLES = {
    "ZKL (1978)": ((100.0, 125.0, 150.0, 175.0, 200.0, 225.0, 250.0,
                    275.0, 300.0),
                   (1.0, 0.95, 0.9, 0.85, 0.8, 0.7, 0.6, 0.55, 0.5)),
    "SKF (1994)": ((150.0, 200.0, 250.0, 300.0), (1.0, 0.9, 0.75, 0.6)),
}
FT_ORDER = ["ZKL (1978)", "SKF (1994)"]


def ft(T_C, table="ZKL (1978)"):
    """Temperature factor: 1.0 up to the table's first temperature, then
    interpolated, then flat at the last value."""
    xs, ys = FT_TABLES[table]
    return _interp(float(T_C), xs, ys)


# Factors of additional forces. A gear or a belt does not pull on the
# shaft with the force the torque says it does: the teeth are not
# perfect, the driven machine kicks, and a belt has to be tensioned.
FD1 = [("Precision gears (pitch and shape deviation up to 0.02)", 1.05, 1.1),
       ("Common gears (pitch and shape deviation 0.02 to 0.1)", 1.1, 1.3)]
FD2 = [
    ("Electric machines, turbines, turbo-compressors (no shocks)", 1.0, 1.2),
    ("Railway and piston engines", 1.2, 1.5),
    ("Belt conveyors, rope ways, pumps, fans", 1.0, 1.2),
    ("Cranes, elevators, mine fans", 1.2, 1.4),
    ("Mine elevators and pumps", 1.5, 1.8),
    ("Piston pumps and compressors", 1.2, 1.5),
    ("Ball, tube and hammer mills, breakers", 1.5, 1.8),
    ("Soil removing and deep drilling machines", 1.5, 2.5),
    ("Drying drums", 1.3, 1.5),
    ("Paper and textile machines", 1.0, 1.5),
    ("Food processing machines", 1.1, 1.5),
    ("Grinding, drilling, milling, saws, wood-working", 1.1, 1.3),
    ("Lathes, planers, cutting machines with reversing", 1.4, 1.6),
    ("Reversing roller beds, wire drawing, cold mills, hammers", 1.3, 2.0),
    ("Roughing and sheet mills (gear shock loading)", 1.5, 3.0),
]
FD3 = [("V-belts", 2.0, 2.5),
       ("Single-ply belts with tightening pulley", 2.5, 3.0),
       ("Single-ply belts", 4.0, 5.0)]


def fd_mid(table, label):
    """The midpoint of a factor's published range - a starting point, not
    an answer. Pick within the range for your own machine."""
    for row in table:
        if row[0] == label:
            return 0.5 * (row[1] + row[2])
    return 1.0


# Limiting speed falls off when a radial bearing also carries axial load,
# because the contact angle opens and the balls start to spin as well as
# roll. fn multiplies the catalogue limiting speed.
FN_RATIOS = (0.25, 0.40, 0.60, 1.00, 1.60, 2.50, 4.00, 6.00, 10.00, 15.0)
FN_TABLE = {
    "ball": (1.0, 0.98, 0.96, 0.92, 0.89, 0.86, 0.82, 0.82, 0.81, 0.80),
    "ball_ac": (1.0, 1.0, 1.0, 1.0, 0.98, 0.97, 0.96, 0.96, 0.95, 0.95),
    "ball_sa": (0.98, 0.93, 0.85, 0.72, 0.62, 0.58, 0.45, 0.43, 0.38, 0.33),
    "roller_sph": (0.99, 0.95, 0.90, 0.82, 0.77, 0.72, 0.67, 0.64, 0.62,
                   0.60),
    "roller_tap": (0.98, 0.93, 0.88, 0.78, 0.69, 0.61, 0.55, 0.51, 0.48,
                   0.45),
}
_FN_FOR_FAMILY = {
    "DGBB": "ball", "DGBB2": "ball", "SAB": "ball_sa",
    "ACBB": "ball_ac", "ACBB25": "ball_ac", "ACBB15": "ball_ac",
    "ACBB2": "ball_ac", "QJ": "ball_ac", "SRB": "roller_sph",
    "TRB": "roller_tap",
}


def fn_speed(fam, Fa, Fr):
    """The limiting-speed factor fn, or None for a family the table does
    not cover (cylindrical and needle rollers take no axial load, so the
    question does not arise; thrust bearings take nothing else)."""
    key = _FN_FOR_FAMILY.get(fam)
    if key is None:
        return None
    Fr = abs(float(Fr))
    if Fr <= 0.0:
        return FN_TABLE[key][-1] if abs(Fa) > 0 else 1.0
    return _interp(abs(float(Fa)) / Fr, FN_RATIOS, FN_TABLE[key])


# Allowable tilt between the rings. Exceed it and the load piles onto one
# end of one rolling element.
TILT_ARCMIN = {
    "DGBB": 6.0, "DGBB2": 6.0, "SAB": 180.0, "ACBB": 2.0,
    "ACBB25": 2.0, "ACBB15": 2.0, "ACBB2": 2.0, "QJ": 2.0,
    "CRB": 6.0, "CRBA": 6.0, "CRB2": 2.0, "NRB": 2.0,
    "SRB": 90.0, "TRB": 2.0, "TBB": 2.0, "TCRB": 1.0, "TSRB": 120.0,
}


# ------------------------------------------- minimum load and friction
def minimum_load(C, kind=BALL):
    """The least load that keeps the rolling elements rolling, in the unit
    of C.

    Under too light a load a ball does not have the traction to accelerate
    into the contact, so it slides instead, scuffs the raceway and tears
    the oil film. The catalogue rule of thumb is 0.01 C for a ball bearing
    and 0.02 C for a roller, and that is what this is - a rule of thumb,
    not a derivation. A spring-preloaded pair or a belt tension is the
    usual way to supply it."""
    return C * (0.01 if kind == BALL else 0.02)


def friction(b, P, rpm, mu=None):
    """Friction moment in N.mm and the power it burns in W.

    The constant-coefficient estimate: M = 0.5 mu P d, with d the bore.
    It is deliberately crude - the real friction of a bearing is a load
    term plus a speed-and-viscosity term plus a seal term, and the
    speed term can dominate everything at high dm.n. Treat this as the
    load-dependent part only, which is the part that scales with P."""
    if mu is None:
        mu = FAMILIES[b["fam"]]["mu"]
    M = 0.5 * float(mu) * abs(float(P)) * b["d"]
    W = M * 2.0 * math.pi * abs(float(rpm)) / 60.0 / 1000.0
    return M, W


# ------------------------------- the ISO 281 / ISO 76 rating formulas
# fc for a radial ball bearing against Dw/Dpw, at bm = 1.3 (hardened,
# vacuum-degassed bearing steel). The curve peaks near 0.19 and falls
# away either side: a small ball has little contact area, a big one is
# so curved that the stress concentrates.
_FC_RATIO = (0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.12, 0.14, 0.16, 0.18,
             0.20, 0.22, 0.24, 0.26, 0.28, 0.30, 0.32, 0.34)
_FC_BALL = (46.7, 49.1, 51.1, 52.8, 54.3, 55.5, 57.5, 58.8, 59.6, 59.9,
            59.9, 59.6, 59.0, 58.2, 57.1, 56.0, 54.6, 53.2)

RATING_NOTE = (
    "These are the ISO 281 and ISO 76 rating formulas themselves, which "
    "need the INTERNAL geometry: how many rolling elements there are and "
    "how big they are. That is a design choice of the maker and is not "
    "in any standard, so the catalogue's C and C0 here are catalogue "
    "values and NOT computed from these. Use these only when you have "
    "the internal figures from a drawing or a sectioned bearing - then "
    "they are exact. Inverting them against a published C is also a fair "
    "way to find out what internal geometry a maker used.")


def rating_dynamic(Z, Dw_mm, Dpw_mm, alpha_deg=0.0, rows=1, bm=1.3,
                   kind=BALL, Lwe_mm=None):
    """Basic dynamic load rating C in N, per ISO 281.

      ball:   C = bm fc (i cos a)^0.7 Z^(2/3) Dw^1.8      (Dw <= 25.4)
      roller: C = bm fc (i Lwe cos a)^(7/9) Z^(3/4) Dwe^(29/27)

    Z is the number of rolling elements PER ROW, Dw their diameter, Dpw
    the pitch diameter they sit on, Lwe the effective roller length."""
    Z = float(Z); Dw = float(Dw_mm); Dpw = float(Dpw_mm)
    if Z <= 0 or Dw <= 0 or Dpw <= 0:
        return None
    ca = math.cos(math.radians(float(alpha_deg)))
    fc = _interp(Dw / Dpw, _FC_RATIO, _FC_BALL)
    if kind == BALL:
        return bm * fc * ((rows * ca) ** 0.7) * (Z ** (2.0 / 3.0)) * \
            (Dw ** 1.8)
    L = float(Lwe_mm or Dw)
    return bm * fc * ((rows * L * ca) ** (7.0 / 9.0)) * (Z ** 0.75) * \
        (Dw ** (29.0 / 27.0))


def rating_static(Z, Dw_mm, alpha_deg=0.0, rows=1, kind=BALL,
                  Lwe_mm=None, self_aligning=False):
    """Basic static load rating C0 in N, per ISO 76.

      ball:   C0 = f0 i Z Dw^2 cos a      f0 = 21.0  (12.3 self-aligning)
      roller: C0 = 44 i Z Lwe Dwe cos a

    f0 is the load per unit of projected contact area that brings the most
    heavily loaded contact to the defining stress - 4200 MPa for a ball,
    4000 for a roller. 21.0 is the figure usually quoted for a deep groove
    ball bearing, and it is a DEFAULT here, not a verified constant: feed
    this formula the reconstructed internals from build_geometry() and
    invert it against the catalogue's C0 and f0 comes out between about 12
    and 16 across the 62 and 63 series, not 21. One of the two is wrong and
    this module does not know which, which is exactly why the catalogue's
    C0 is a catalogue value and not computed from here."""
    Z = float(Z); Dw = float(Dw_mm)
    if Z <= 0 or Dw <= 0:
        return None
    ca = math.cos(math.radians(float(alpha_deg)))
    if kind == BALL:
        f0 = 12.3 if self_aligning else 21.0
        return f0 * rows * Z * Dw * Dw * ca
    L = float(Lwe_mm or Dw)
    return 44.0 * rows * Z * L * Dw * ca


# -------------------------------------------------------------- the fits
# A bearing ring that turns relative to its load must be a press fit, or
# it will creep round its seat and wear it away. A ring whose load always
# bears on the same spot can be looser - and one of the two SHOULD be, or
# there is nowhere for the shaft's thermal growth to go.
SHAFT_FITS = [
    ("Point load on inner ring, small and variable load",
     "electrical instruments, fans", "18-100 (ball), <40 (roller)", "j6"),
    ("Point load on inner ring, small and variable load",
     "cutting machines, conveyors", "100-200 (ball), 40-140 (roller)",
     "k6"),
    ("Point load on inner ring, medium and high load",
     "general loading, cutting machines", "<18 (ball)", "j5"),
    ("Point load on inner ring, medium and high load",
     "turbines, electric motors",
     "18-140 (ball), <40 (roller/spherical)", "k5"),
    ("Point load on inner ring, medium and high load",
     "gearboxes, combustion engines",
     "100-140 (ball), 40-100 (roller), 40-65 (tapered)", "m5"),
    ("Point load on inner ring, medium and high load", "pumps",
     "140-200 (ball), 100-140 (roller), 65-100 (tapered)", "m6"),
    ("Point load on inner ring, medium and high load", "-",
     "200-280 (ball), 140-200 (roller), 100-140 (tapered)", "n6"),
    ("High load with shocks", "axles of rail trucks",
     "50-140 (roller), 50-100 (tapered)", "n6"),
    ("High load with shocks", "traction motors, rolling mills",
     "140-500 (roller), 100-500 (tapered)", "p6"),
    ("High mounting precision", "cutting machines", "<18 (ball)", "h5"),
    ("High mounting precision", "-", "18-100 (ball), <40 (roller)", "j5"),
    ("High mounting precision", "-",
     "100-200 (ball), 40-140 (roller)", "k5"),
    ("Only axial load", "-", "all diameters", "j6"),
]
HOUSING_FITS = [
    ("Circumferential load on outer ring, high shock, ring not sliding",
     "wheel hubs, connecting rod bearings", "one-part", "P7"),
    ("Circumferential load on outer ring, ordinary and high load",
     "pulleys, crankshaft bearings", "one-part", "N7"),
    ("Circumferential load on outer ring, small and variable load",
     "transport and tightening pulleys", "one-part", "M7"),
    ("Indeterminate load, high shock, ring not sliding",
     "traction motors", "one-part", "M7"),
    ("Indeterminate load, high and ordinary, ring not sliding one way",
     "pump motors, crankshafts", "one-part", "K7"),
    ("Indeterminate load, ordinary and small, ring sliding one way",
     "pump motors, fans", "one-part", "J7"),
    ("Precision mounting, ordinary and small load, ring not sliding",
     "cutting machine bearings", "one-part", "K6"),
    ("Precision mounting, ordinary and small load, ring sliding",
     "ball bearings for grinding spindles", "one-part", "J6"),
    ("Precision mounting, ordinary and small load, ring easily sliding",
     "small electric motors", "one-part", "H6"),
    ("Point load on outer ring, high, ordinary and small load",
     "general machinery, axle bearings", "one or two part", "H8"),
    ("Point load on outer ring, high, ordinary and small load",
     "transmission shafting", "two part", "H8"),
    ("Point load on outer ring, heat supplied through the shaft",
     "large motors with spherical roller bearings", "one or two part",
     "G7"),
]
AXIAL_SHAFT_FITS = [
    ("Thrust ball", "axial load only", "all diameters", "j6"),
    ("Thrust spherical roller", "axial load only", "all diameters", "j6"),
    ("Thrust spherical roller", "axial and radial, point load",
     "all diameters", "j6"),
    ("Thrust spherical roller",
     "axial and radial, circumferential or indeterminate", "<200", "k6"),
    ("Thrust spherical roller",
     "axial and radial, circumferential or indeterminate", "200-400",
     "m6"),
    ("Thrust spherical roller",
     "axial and radial, circumferential or indeterminate", ">400", "n6"),
]
AXIAL_HOUSING_FITS = [
    ("Thrust ball",
     "axial load only; the seat ring may have radial clearance", "H8"),
    ("Thrust spherical roller",
     "axial load only; seat ring mounted with radial clearance", "H8"),
    ("Thrust spherical roller",
     "axial and radial; point or indeterminate load on the seat ring",
     "H7"),
    ("Thrust spherical roller",
     "axial and radial; circumferential load on the seat ring", "M7"),
]
FIT_LOAD_NOTE = ("In these tables the loading is called SMALL for "
                 "C/P > 15, COMMON for C/P = 7 to 15 and HIGH for "
                 "C/P < 7 - so the fit you need depends on the life "
                 "calculation, not just on the size.")

# Guiding service lives, for the Required Life field.
LIFE_PRESETS = [
    ("Instruments and tools, seldom used", 1000.0, 1000.0),
    ("Electrical household machines, small fans", 2000.0, 4000.0),
    ("Intermittent: hand tools, workshop cranes, agricultural machines",
     4000.0, 8000.0),
    ("Intermittent, high reliability: power station auxiliaries, "
     "conveyors, trucks, elevators", 8000.0, 15000.0),
    ("Rolling mills", 6000.0, 12000.0),
    ("8 to 16 hour duty: motors, gear drives, textile spindles, "
     "plastics machinery, cranes", 15000.0, 30000.0),
    ("Cutting machines generally", 20000.0, 30000.0),
    ("Continuous duty: motors, conveyors, roller beds, pumps, "
     "centrifuges, blowers, compressors, mills, breakers, presses, "
     "mine hoists", 40000.0, 60000.0),
    ("Continuous duty, high operating safety: paper machines, power "
     "stations, water works, ship machinery", 100000.0, 200000.0),
]


# ----------------------------------------------------------- the methods
METHOD_ISO = "ANSI/AFBMA 9-1990 (ISO 281-1990)"
METHOD_SKF = "SKF AG"
METHODS = [METHOD_ISO, METHOD_SKF]

METHOD_NOTE = {
    METHOD_ISO: "Lna = L10 a1 a2 a3. a1 is computed from the Weibull "
                "slope; a2 (material and manufacture) and a3 (operating "
                "conditions, chiefly lubrication) are yours to set. The "
                "source is explicit that if a3 < 1 then a2 may not be "
                "taken above 1 - a good oil film cannot be used to "
                "excuse a poor one.",
    METHOD_SKF: "Lna = L10 a1 aSKF ft. kappa is computed here from the "
                "oil, the temperature and the speed, and ft from the "
                "catalogue table you choose; aSKF you read off the "
                "diagram at that kappa.",
}

CALC_DESIGN = "design"
CALC_CHECK = "check"


def _N(kN):
    return float(kN) * 1e3


def check(b, m):
    """The full strength check of one bearing under one model.

    b is a catalogue entry (its C and C0 may be overridden by the model);
    m is the model dict that new_model() builds. Returns (results,
    messages) with every load in N and every life in hours as well as
    million revolutions, so nothing has to be converted twice."""
    fam = FAMILIES[b["fam"]]
    C = _N(m.get("C") or b["C"] or 0.0)
    C0 = _N(m.get("C0") or b["C0"] or 0.0)
    r = {"desig": b["desig"], "fam": b["fam"], "fam_name": fam["name"],
         "d": b["d"], "D": b["D"], "B": b["B"], "C": C, "C0": C0,
         "p": fam["p"], "kind": fam["kind"],
         "dm": 0.5 * (b["d"] + b["D"])}
    msgs = []
    if C <= 0.0:
        msgs.append("The dynamic capacity C is not known for %s, so there "
                    "is no life to compute. Take C and C0 from your "
                    "maker's table for this designation and enter them - "
                    "they are the two numbers this whole calculation "
                    "rests on." % b["desig"])
        return r, msgs

    # --- the factor of additional forces, from whichever sources apply
    fd = 1.0
    srcs = []
    for key, tbl, nm in (("fd1", FD1, "gear accuracy"),
                         ("fd2", FD2, "driven machine"),
                         ("fd3", FD3, "belt drive")):
        v = m.get(key)
        if v and float(v) > 0:
            fd *= float(v)
            srcs.append("%s %.2f" % (nm, float(v)))
    r["fd"] = fd
    r["fd_sources"] = srcs

    # --- the loads, constant or from the duty cycle
    if m.get("use_spectrum") and m.get("spectrum"):
        Ps = []; ns = []; ts = []
        for row in m["spectrum"]:
            Pi, _ = equiv_dynamic(b, _N(row.get("Fr", 0.0)),
                                  _N(row.get("Fa", 0.0)), fd, C0)
            Ps.append(Pi); ns.append(float(row.get("n", 0.0)))
            ts.append(float(row.get("t", 0.0)))
        P, n = spectrum_load(Ps, ns, ts, fam["p"])
        Fr = max((abs(float(x.get("Fr", 0.0))) for x in m["spectrum"]),
                 default=0.0) * 1e3
        Fa = max((abs(float(x.get("Fa", 0.0))) for x in m["spectrum"]),
                 default=0.0) * 1e3
        det = load_factors(b, Fa, C0)
        det.update({"P": P, "branch": "duty cycle, %d steps"
                    % len(m["spectrum"]), "ratio":
                    (Fa / Fr if Fr > 0 else float("inf")), "fd": fd})
        r["spectrum_steps"] = len(m["spectrum"])
        r["P_each"] = Ps
    else:
        Fr = _N(m.get("Fr", 0.0)); Fa = _N(m.get("Fa", 0.0))
        n = float(m.get("n", 0.0))
        P, det = equiv_dynamic(b, Fr, Fa, fd, C0)
    r.update({"Fr": Fr, "Fa": Fa, "n": n, "P": P, "e": det.get("e"),
              "e_source": det.get("e_source"), "branch": det["branch"],
              "FaFr": det["ratio"], "X1": det["X1"], "Y1": det["Y1"],
              "X2": det["X2"], "Y2": det["Y2"], "X0": det["X0"],
              "Y0": det["Y0"], "alpha": det["alpha"]})
    if det.get("FaC0") is not None:
        r["FaC0"] = det["FaC0"]

    # --- static
    P0 = equiv_static(b, Fr, Fa)
    r["P0"] = P0
    r["s0"] = (C0 / P0) if P0 > 0 else float("inf")
    r["s0_req"] = float(m.get("s0_req", 1.0))

    # --- basic life
    r["CP"] = (C / P) if P > 0 else float("inf")
    L10 = basic_life(C, P, fam["p"])
    r["L10"] = L10
    r["L10h"] = life_hours(L10, n)

    # --- lubrication, and so kappa
    nu = None
    if m.get("nu40") and m.get("nu100"):
        nu = viscosity_at(m["nu40"], m["nu100"], m.get("T", 70.0))
    nu1 = viscosity_required(r["dm"], n)
    r.update({"nu": nu, "nu1": nu1, "kappa": viscosity_ratio(nu, nu1),
              "T": float(m.get("T", 70.0)), "lub": m.get("lub", GREASE)})
    Pu = fatigue_load_limit(C0, fam["kind"]) if C0 > 0 else None
    r["Pu"] = Pu
    r["eta_c"] = float(m.get("eta_c", 0.5))
    r["etaPuP"] = (r["eta_c"] * Pu / P) if (Pu and P > 0) else None

    # --- adjusted life, by the chosen method
    method = m.get("method", METHOD_ISO)
    r["method"] = method
    av = a1(m.get("R_req", 90.0))
    r["a1"] = av if av is not None else 1.0
    if method == METHOD_SKF:
        r["ft"] = ft(r["T"], m.get("ft_table", FT_ORDER[0]))
        r["ft_table"] = m.get("ft_table", FT_ORDER[0])
        r["a_skf"] = float(m.get("a_skf", 1.0))
        r["a_total"] = r["a1"] * r["a_skf"] * r["ft"]
        r["a_terms"] = [("a1", r["a1"]), ("aSKF", r["a_skf"]),
                        ("ft", r["ft"])]
    else:
        r["a2"] = float(m.get("a2", 1.0))
        r["a3"] = float(m.get("a3", 1.0))
        r["a_total"] = r["a1"] * r["a2"] * r["a3"]
        r["a_terms"] = [("a1", r["a1"]), ("a2", r["a2"]), ("a3", r["a3"])]
    r["Lna"] = L10 * r["a_total"]
    r["Lnah"] = life_hours(r["Lna"], n)
    r["L_req"] = float(m.get("L_req", 0.0))
    r["L_req_Mrev"] = hours_to_Mrev(r["L_req"], n) if n > 0 else 0.0
    r["life_ok"] = (r["Lnah"] >= r["L_req"]) if r["L_req"] > 0 else True
    r["static_ok"] = r["s0"] >= r["s0_req"]

    # --- minimum load, speed, friction, tilt
    r["Fmin"] = minimum_load(C, fam["kind"])
    r["min_load_ok"] = P >= r["Fmin"]
    r["fn"] = fn_speed(b["fam"], Fa, Fr)
    dmn = fam["dmn_grease" if r["lub"] == GREASE else "dmn_oil"]
    nlim = dmn / r["dm"] if r["dm"] > 0 else None
    if nlim and r["fn"]:
        nlim *= r["fn"]
    r["n_lim"] = nlim
    r["n_lim_source"] = ("dm.n <= %.0f mm/min for this family on %s, "
                         "a rule of thumb - a catalogue limiting speed "
                         "for the exact bearing beats it"
                         % (dmn, r["lub"]))
    r["speed_ok"] = (nlim is None) or (n <= nlim)
    r["M_fric"], r["W_fric"] = friction(b, P, n)
    r["tilt"] = TILT_ARCMIN.get(b["fam"])

    # --- and now say what is wrong, in words
    if not r["life_ok"]:
        msgs.append("The adjusted life is %.0f h against the %.0f h asked "
                    "for. Either the bearing is too small, or the duty is "
                    "heavier than the life you want: C/P is %.2f and the "
                    "life goes as the %.3f power of it, so a 10 %% bigger "
                    "C buys %.0f %% more life."
                    % (r["Lnah"], r["L_req"], r["CP"], fam["p"],
                       100.0 * (1.1 ** fam["p"] - 1.0)))
    if not r["static_ok"]:
        msgs.append("Static safety C0/P0 = %.2f is below the %.2f you "
                    "required. This is not a fatigue question: the races "
                    "take a permanent indentation at the standstill load, "
                    "and the bearing is then noisy for the rest of its "
                    "life however long the fatigue calculation says that "
                    "is." % (r["s0"], r["s0_req"]))
    if not r["min_load_ok"]:
        msgs.append("The equivalent load %.0f N is below the minimum "
                    "%.0f N this bearing needs to keep its rolling "
                    "elements rolling. Under that, they slide instead, "
                    "and the wear that follows has nothing to do with "
                    "fatigue life. Preload it, or use a smaller bearing."
                    % (P, r["Fmin"]))
    if not r["speed_ok"]:
        msgs.append("%.0f rpm is above the %.0f rpm this size and family "
                    "will take on %s. %s"
                    % (n, nlim, r["lub"], r["n_lim_source"]))
    if P > 0.5 * C:
        msgs.append("P is over half of C. The life equation was fitted "
                    "over lighter loads than this and the contact is "
                    "yielding, not just fatiguing, so the answer is "
                    "optimistic by an unknown amount.")
    if r["kappa"] is not None and r["kappa"] < 1.0:
        msgs.append("kappa = %.2f: the oil film is thinner than the "
                    "surface roughness, so the raceways touch. The life "
                    "will be governed by wear and surface fatigue, not by "
                    "the sub-surface fatigue this calculation is about. "
                    "A thicker oil or a lower temperature is worth more "
                    "here than a bigger bearing." % r["kappa"])
    if (det["ratio"] > 0 and not det.get("radial", True)
            and r["Fr"] > 0):
        msgs.append("This is a thrust bearing and there is a radial load "
                    "on it. %s does not carry radial load - give it its "
                    "own radial bearing beside this one."
                    % fam["name"])
    if (fam["xy"] == "radial_only" and r["Fa"] > 0):
        msgs.append("There is an axial load of %.0f N but %s carries "
                    "none: one ring has no flange for it to push "
                    "against. It has been ignored in P, which means the "
                    "life above is for the radial load only. Use an NJ "
                    "or NUP, or locate the shaft elsewhere."
                    % (r["Fa"], fam["name"]))
    if method == METHOD_ISO and r.get("a3", 1.0) < 1.0 and \
            r.get("a2", 1.0) > 1.0:
        msgs.append("a3 is below 1 and a2 above it. The source forbids "
                    "that combination: a better steel cannot be credited "
                    "for a life the lubrication will not deliver. a2 has "
                    "been left as you set it, but the result is not "
                    "defensible.")
    # The panel's spin box is bounded to the same two numbers, so neither
    # of these can fire from the panel. They are here because this module
    # is driven directly from scripts as well, and an engine that trusts
    # its caller to have clamped the input is an engine that will one day
    # return a life computed from an aSKF of 500.
    if method == METHOD_SKF and r["a_skf"] > ASKF_MAX:
        msgs.append("aSKF = %.1f, above the %.0f the source calls the "
                    "limit of what is meaningful."
                    % (r["a_skf"], ASKF_MAX))
    if method == METHOD_SKF and r["a_skf"] < ASKF_MIN:
        msgs.append("aSKF = %.3f, below the %.1f the diagram bottoms out "
                    "at. The diagram does not go there, so neither does "
                    "this number." % (r["a_skf"], ASKF_MIN))
    # The allowable tilt is a real constraint and it is in the results, but
    # it does not belong in the messages: it is a property of the bearing,
    # not a finding about this duty, so a note would fire on every deep
    # groove and every roller bearing ever checked. A pane that always has
    # something in it is a pane people stop reading, which costs more than
    # the note is worth. tilt_note() puts it beside the family instead.
    return r, msgs


def tilt_note(fam):
    """The allowable tilt of a family, in words - for the family note
    rather than the message pane, because it is true of the bearing
    whatever you do with it."""
    t = TILT_ARCMIN.get(fam)
    if t is None:
        return ""
    if t >= 60.0:
        return ("Allowable tilt between the rings: %.3g degrees, so this "
                "family forgives misalignment." % (t / 60.0))
    return ("Allowable tilt between the rings: only %.0f arc minutes "
            "(%.3f degrees) - check the shaft's slope here and the "
            "alignment of the two housing bores, because at this "
            "tolerance they are a design constraint and not a fitting "
            "detail." % (t, t / 60.0))


def filter_catalogue(fam=None, d=None, D=None, B=None):
    """The Design tab's filter. Each of d, D, B is a (low, high) pair in
    mm; a None or a zero-width pair at the origin means no filter on that
    dimension."""
    out = []
    for b in catalogue(fam):
        ok = True
        for key, rng in (("d", d), ("D", D), ("B", B)):
            if not rng:
                continue
            lo, hi = float(rng[0] or 0.0), float(rng[1] or 0.0)
            if lo <= 0.0 and hi <= 0.0:
                continue
            if hi <= 0.0:
                hi = float("inf")
            if not (lo - 1e-9 <= b[key] <= hi + 1e-9):
                ok = False
                break
        if ok:
            out.append(b)
    return out


def select(m, candidates=None):
    """Bearing Design mode: the bearing whose adjusted life is nearest to
    the required life without falling under it.

    Returns (ranked, rows) where ranked is the candidate list sorted
    best-first and rows carries each candidate's adjusted life so the
    panel can show the extra column Inventor adds in this mode. A
    candidate with no C is skipped - it has no life to compare."""
    if candidates is None:
        candidates = filter_catalogue(m.get("fam"), m.get("f_d"),
                                      m.get("f_D"), m.get("f_B"))
    Lreq = float(m.get("L_req", 0.0))
    rows = []
    for b in candidates:
        if not b["C"]:
            rows.append((b, None, None))
            continue
        mm = dict(m)
        mm["C"] = b["C"]; mm["C0"] = b["C0"]
        try:
            r, _ = check(b, mm)
        except Exception:
            rows.append((b, None, None))
            continue
        rows.append((b, r["Lnah"], r))
    ok = [x for x in rows if x[1] is not None and x[1] >= Lreq]
    ok.sort(key=lambda x: x[1])
    under = [x for x in rows if x[1] is not None and x[1] < Lreq]
    under.sort(key=lambda x: -x[1])
    return ok + under, rows


# ------------------------------------------------------------- the model
def new_model():
    """Every control in the generator, as one plain dict.

    The panel edits this and the engine reads it: nothing is scraped back
    out of a widget when the Calculate button is pressed, so what was
    calculated is always what the dict said."""
    return {
        # --- Design tab
        "fam": "DGBB",
        "desig": "6208",
        "f_d": [0.0, 0.0],
        "f_D": [0.0, 0.0],
        "f_B": [0.0, 0.0],
        "flip": False,
        # --- bearing properties (grey when they came from the catalogue)
        "C": None,
        "C0": None,
        # --- type of strength calculation
        "calc": CALC_CHECK,
        # --- loads
        "Fr": 3.0,
        "Fa": 0.5,
        "n": 1450.0,
        "use_spectrum": False,
        "spectrum": [],
        "s0_req": 1.0,
        # --- factors of additional forces
        "fd1": None, "fd1_label": None,
        "fd2": None, "fd2_label": None,
        "fd3": None, "fd3_label": None,
        # --- lubrication
        "lub": GREASE,
        "vg": "ISO VG 46",
        "nu40": 46.0,
        "nu100": 6.8,
        "T": 70.0,
        "ft_table": FT_ORDER[0],
        "cont": CONTAMINATION_ORDER[2],
        "eta_c": 0.55,
        # --- bearing life calculation
        "method": METHOD_ISO,
        "L_req": 20000.0,
        "R_req": 90.0,
        "a2": 1.0,
        "a3": 1.0,
        "a_skf": 1.0,
        # --- what to build
        "build": True,
        "rollers": True,
        "axis": "+Z",
        "pos": [0.0, 0.0, 0.0],
    }


RESULT_ROWS = [
    ("branch", "Load case", "%s", ""),
    ("FaFr", "Fa / Fr", "%.4f", "-"),
    ("e", "Transition e", "%.4f", "-"),
    ("FaC0", "Fa / C0", "%.4f", "-"),
    ("X2", "X above e", "%.3f", "-"),
    ("Y2", "Y above e", "%.3f", "-"),
    ("fd", "Factor of additional forces fd", "%.3f", "-"),
    ("P", "Dynamic equivalent load P", "%.0f", "N"),
    ("P0", "Static equivalent load P0", "%.0f", "N"),
    ("CP", "C / P", "%.2f", "-"),
    ("s0", "Static safety C0 / P0", "%.2f", "-"),
    ("L10", "Basic rating life L10", "%.1f", "million rev"),
    ("L10h", "Basic rating life L10h", "%.0f", "h"),
    ("a1", "a1 (reliability)", "%.4f", "-"),
    ("a2", "a2 (bearing properties)", "%.3f", "-"),
    ("a3", "a3 (operating conditions)", "%.3f", "-"),
    ("a_skf", "aSKF (SKF life method)", "%.3f", "-"),
    ("ft", "ft (temperature)", "%.3f", "-"),
    ("a_total", "Combined life factor", "%.4f", "-"),
    ("Lna", "Adjusted rating life Lna", "%.1f", "million rev"),
    ("Lnah", "Adjusted rating life Lnah", "%.0f", "h"),
    ("L_req", "Required life", "%.0f", "h"),
    ("Fmin", "Minimum load", "%.0f", "N"),
    ("Pu", "Fatigue load limit Pu", "%.0f", "N"),
    ("etaPuP", "eta_c Pu / P", "%.4f", "-"),
    ("nu1", "Required viscosity nu1", "%.2f", "mm2/s"),
    ("nu", "Operating viscosity nu", "%.2f", "mm2/s"),
    ("kappa", "Viscosity ratio kappa", "%.2f", "-"),
    ("n_lim", "Limiting speed", "%.0f", "rpm"),
    ("fn", "Speed factor fn", "%.3f", "-"),
    ("M_fric", "Friction moment", "%.1f", "N.mm"),
    ("W_fric", "Power lost to friction", "%.1f", "W"),
    ("tilt", "Allowable tilt", "%.0f", "arc min"),
]

# Which rows belong to which method, so the panel shows only the factors
# that are actually in play - the same way Inventor's Results area does.
ROWS_ISO_ONLY = ("a2", "a3")
ROWS_SKF_ONLY = ("a_skf", "ft")


def result_values(r, method=None):
    """RESULT_ROWS turned into (label, text, unit) triples, skipping rows
    with no value and the factors the other method does not use."""
    method = method or r.get("method", METHOD_ISO)
    out = []
    for key, label, fmt, unit in RESULT_ROWS:
        if method == METHOD_SKF and key in ROWS_ISO_ONLY:
            continue
        if method == METHOD_ISO and key in ROWS_SKF_ONLY:
            continue
        v = r.get(key)
        if v is None:
            continue
        if isinstance(v, float):
            if v != v or v in (float("inf"), float("-inf")):
                out.append((label, "-", unit))
                continue
        try:
            out.append((label, fmt % v, unit))
        except (TypeError, ValueError):
            out.append((label, str(v), unit))
    return out


# Rows the audit flags as non-monotone that are nonetheless what the
# catalogue says, with the reason. A deliberate exception has to be listed
# here by name, so a NEW transposed digit still fails the audit - which is
# the only way the check stays a check.
_AUDIT_EXCEPTIONS = {
    ("22", "2205", "C"):
        "2204 and 2205 are both 18 mm wide with the same 13.5 mm annulus, "
        "so they take the same ball size and 2205 fits one fewer of them "
        "on its larger pitch circle. C falls slightly while C0 rises. "
        "Unverified against a maker's table, and a candidate for the "
        "first thing to replace with your own figures.",
}


def audit_exceptions():
    """The non-monotone rows the audit knowingly passes, and why."""
    return dict(_AUDIT_EXCEPTIONS)


def catalogue_audit():
    """Check the catalogue against itself, and report what it cannot
    check.

    This does NOT verify a single capacity against a maker's table - it
    cannot, and saying so is the point. What it does catch is the thing
    that actually goes wrong in a hand-typed table: a transposed digit.
    Within one dimension series, both C and C0 must rise with the bore,
    because a bigger bearing of the same proportions has bigger rolling
    elements in greater number. A row that breaks that is a typo.
    Returns a list of complaints; an empty list is a pass."""
    bad = []
    for fam, rows in _CAT.items():
        for b in rows:
            if b["D"] <= b["d"]:
                bad.append("%s: D %.1f is not above d %.1f"
                           % (b["desig"], b["D"], b["d"]))
            if b["B"] <= 0:
                bad.append("%s: width %.1f" % (b["desig"], b["B"]))
            if b["C"] and b["C0"] and b["C"] <= 0:
                bad.append("%s: C %.2f" % (b["desig"], b["C"]))
        # group by series: everything but the last two digits of the
        # designation, which are the bore code
        ser = {}
        for b in rows:
            key = b["desig"][:-2]
            ser.setdefault(key, []).append(b)
        for key, group in ser.items():
            group = [g for g in group if g["C"] and g["C0"]]
            group.sort(key=lambda g: g["d"])
            for i in range(1, len(group)):
                a, c = group[i - 1], group[i]
                for f in ("C", "C0"):
                    if c[f] < a[f] - 1e-9:
                        if (key, c["desig"], f) in _AUDIT_EXCEPTIONS:
                            continue
                        bad.append(
                            "%s series: %s has %s = %.2f kN but the "
                            "smaller %s has %.2f kN"
                            % (key, c["desig"], f, c[f], a["desig"], a[f]))
    return bad


# ------------------------------------------------- geometry for the solid
GEOMETRY_NOTE = (
    "These proportions are RECONSTRUCTED from the boundary dimensions, "
    "not read off a maker's drawing. Dw = 0.30 (D - d) and "
    "Z = round(pi dm / 1.6 Dw) reproduce the known internals of a 6204, "
    "6208 and 6305 to within a ball and a few tenths of a millimetre, "
    "which is enough to draw a bearing that looks and fits like the real "
    "one. It is NOT enough to compute a capacity from: invert ISO 76 "
    "against these and f0 scatters between 12 and 16, so the capacities "
    "stay catalogue values. Use this for the model, never for a rating.")


def build_geometry(b):
    """The proportions needed to draw this bearing as a solid.

    Returns a dict in mm: ring bore and outside, ring radial thickness,
    rolling element diameter and count, the pitch diameter they sit on,
    the groove depth, and for a roller family the roller length. See
    GEOMETRY_NOTE for what this is and is not good for."""
    fam = FAMILIES[b["fam"]]
    d = b["d"]; D = b["D"]; B = b["B"]
    dm = 0.5 * (d + D)
    ann = 0.5 * (D - d)
    g = {"d": d, "D": D, "B": B, "dm": dm, "annulus": ann,
         "kind": fam["kind"], "alpha": fam["alpha"], "rows": fam["rows"],
         "thrust": fam["alpha"] >= 89.0}
    if fam["kind"] == BALL:
        Dw = 0.30 * (D - d)
        # a double row has to fit two rows across the width, so the balls
        # shrink until they do
        if fam["rows"] > 1:
            Dw = min(Dw, 0.42 * B)
        Z = int(round(math.pi * dm / (1.6 * Dw))) if Dw > 0 else 0
        g.update({"Dw": Dw, "Z": max(3, Z), "Lwe": None,
                  "groove": 0.25 * Dw})
    else:
        # a roller fills more of the annulus than a ball, and its length
        # is most of the width less the flanges
        Dw = 0.34 * (D - d)
        if fam["rows"] > 1:
            Dw = min(Dw, 0.40 * B)
        Lwe = max(1.0, 0.62 * B)
        Z = int(round(math.pi * dm / (1.25 * Dw))) if Dw > 0 else 0
        g.update({"Dw": Dw, "Z": max(3, Z), "Lwe": Lwe,
                  "groove": 0.0})
    g["ring_t"] = max(0.8, 0.5 * (ann - g["Dw"]))
    g["d_in_out"] = d + 2.0 * g["ring_t"] + (g["Dw"] if False else 0.0)
    g["pitch"] = dm
    return g
