# -*- coding: utf-8 -*-
"""Parallel key connections: sections, geometry, forces and strength.

Pure maths. This module imports no FreeCAD and no Qt, so every line of it
is reachable from a plain Python test.

Units, everywhere, unless a name says otherwise:

    length          mm
    diameter        mm
    angle           degrees
    force           N
    torque          Nm          (the handbook's unit; converted where used)
    power           kW
    speed           rpm
    pressure        MPa = N/mm2
    stress          MPa

The calculation follows Autodesk's published "Key Joint Calculation
Formulas in Metric Units" (help.autodesk.com, Inventor help, GUID
C8B135A6-B558-4E53-A2FF-E257517007EB), its English-unit twin (GUID
C1F65F79-2FC9-483A-8307-22627F68C569), and the "Loading Conditions"
dialog page (GUID 05A9CE69-ABC8-4FC1-A083-C533886442C3) for the four
factors.

Three things on those pages are wrong, and are used corrected here. Each
correction is argued at the formula it belongs to, and each is checked in
DynFrame/tests/validate.py:

  1. d_min is printed with the torque in Nm and the answer in mm but with
     no conversion between them - short by 10^3 inside a cube root, so by
     a factor of 10 on the diameter. The English page repeats the error
     exactly (torque in lb ft, answer in inches, no factor of 12), while
     both pages carry the conversion two formulas later in F_s and F_h.
     See min_shaft_diameter().
  2. The hub's force-arm diameter is printed with "d/2 - h - t - s",
     which lands below the shaft surface. It is "+ h". See _arms().
  3. The minimum key length is printed as min(L_mins, L_minh). It is the
     max: a key has to satisfy the shaft flank and the hub flank, and at
     the min the governing side is below the safety the length was asked
     to deliver. See min_length().

Where this module departs from the published method on purpose rather
than to correct it, the departure is named in the Summary of Messages and
listed in DynFrame/VALIDATION.md.
"""

import math

# --------------------------------------------------------------------------
# Standards and sections
# --------------------------------------------------------------------------

STD_DIN = "DIN 6885-1"
STD_ANSI_SQ = "ANSI B17.1 square"
STD_ANSI_RE = "ANSI B17.1 rectangular"
STANDARDS = (STD_DIN, STD_ANSI_SQ, STD_ANSI_RE)

# DIN 6885-1, form A (both ends rounded), the tall key.
#
#   (d_over, d_upto, b, h, t1, t2, s)
#
# The band is "over d_over, up to and including d_upto". t1 is the groove
# depth in the shaft and t2 the groove depth in the hub, both measured off
# the surface they are cut into; s is the key's edge chamfer, taken here
# at the middle of the standard's range for the section.
#
# This table is a transcription. It has not been checked against the
# standard document, which this workbench cannot reach - but it is not
# left unchecked either: the standard builds t1 and t2 so that
# t1 + t2 - h is the fitting clearance over the key, and that clearance
# runs 0.2 mm for h <= 3, 0.3 mm for 4 <= h <= 10 and 0.4 mm for h >= 11.
# validate.py asserts exactly that over every row, which catches a
# mistyped depth. It cannot catch a row that is wrong in b or h.
DIN_6885_1 = (
    (6.0, 8.0, 2.0, 2.0, 1.2, 1.0, 0.25),
    (8.0, 10.0, 3.0, 3.0, 1.8, 1.4, 0.25),
    (10.0, 12.0, 4.0, 4.0, 2.5, 1.8, 0.25),
    (12.0, 17.0, 5.0, 5.0, 3.0, 2.3, 0.25),
    (17.0, 22.0, 6.0, 6.0, 3.5, 2.8, 0.25),
    (22.0, 30.0, 8.0, 7.0, 4.0, 3.3, 0.32),
    (30.0, 38.0, 10.0, 8.0, 5.0, 3.3, 0.32),
    (38.0, 44.0, 12.0, 8.0, 5.0, 3.3, 0.32),
    (44.0, 50.0, 14.0, 9.0, 5.5, 3.8, 0.50),
    (50.0, 58.0, 16.0, 10.0, 6.0, 4.3, 0.50),
    (58.0, 65.0, 18.0, 11.0, 7.0, 4.4, 0.50),
    (65.0, 75.0, 20.0, 12.0, 7.5, 4.9, 0.50),
    (75.0, 85.0, 22.0, 14.0, 9.0, 5.4, 0.50),
    (85.0, 95.0, 25.0, 14.0, 9.0, 5.4, 0.70),
    (95.0, 110.0, 28.0, 16.0, 10.0, 6.4, 0.70),
    (110.0, 130.0, 32.0, 18.0, 11.0, 7.4, 0.70),
    (130.0, 150.0, 36.0, 20.0, 12.0, 8.4, 0.70),
    (150.0, 170.0, 40.0, 22.0, 13.0, 9.4, 0.70),
    (170.0, 200.0, 45.0, 25.0, 15.0, 10.4, 0.70),
    (200.0, 230.0, 50.0, 28.0, 17.0, 11.4, 1.10),
    (230.0, 260.0, 56.0, 32.0, 20.0, 12.4, 1.10),
    (260.0, 290.0, 63.0, 32.0, 20.0, 12.4, 1.10),
    (290.0, 330.0, 70.0, 36.0, 22.0, 14.4, 1.10),
    (330.0, 380.0, 80.0, 40.0, 25.0, 15.4, 1.10),
    (380.0, 440.0, 90.0, 45.0, 28.0, 17.4, 1.10),
    # t2 was transcribed 19.5 and the clearance check in validate.py
    # caught it: every other section with h >= 11 clears the key by
    # 0.4 mm, and every other large t2 in the standard's own column
    # ends in .4. 19.4 is the only value that fits both.
    (440.0, 500.0, 100.0, 50.0, 31.0, 19.4, 1.80),
)

# ANSI B17.1 square and rectangular parallel keys, converted from the
# standard's inch sections. The standard gives the key by shaft band in
# inches; the millimetre figures here are those sections converted, not a
# metric standard of their own, and the generator says so when one is
# chosen. The groove depths follow the standard's rule: the shaft keyseat
# takes half the key height and the hub keyseat the other half, plus the
# standard's 1/64 in (0.397 mm) clearance over the key.
_IN = 25.4


def _ansi(dlo, dhi, b_in, h_in):
    b = b_in * _IN
    h = h_in * _IN
    t1 = h / 2.0
    t2 = h - t1 + _IN / 64.0
    return (dlo * _IN, dhi * _IN, b, h, t1, t2, 0.02 * _IN)


ANSI_B17_1_SQUARE = tuple(_ansi(*r) for r in (
    (0.3125, 0.4375, 3.0 / 32, 3.0 / 32),
    (0.4375, 0.5625, 1.0 / 8, 1.0 / 8),
    (0.5625, 0.875, 3.0 / 16, 3.0 / 16),
    (0.875, 1.25, 1.0 / 4, 1.0 / 4),
    (1.25, 1.375, 5.0 / 16, 5.0 / 16),
    (1.375, 1.75, 3.0 / 8, 3.0 / 8),
    (1.75, 2.25, 1.0 / 2, 1.0 / 2),
    (2.25, 2.75, 5.0 / 8, 5.0 / 8),
    (2.75, 3.25, 3.0 / 4, 3.0 / 4),
    (3.25, 3.75, 7.0 / 8, 7.0 / 8),
    (3.75, 4.5, 1.0, 1.0),
    (4.5, 5.5, 1.25, 1.25),
    (5.5, 6.5, 1.5, 1.5),
))

ANSI_B17_1_RECT = tuple(_ansi(*r) for r in (
    (0.5, 0.5625, 1.0 / 8, 3.0 / 32),
    (0.5625, 0.875, 3.0 / 16, 1.0 / 8),
    (0.875, 1.25, 1.0 / 4, 3.0 / 16),
    (1.25, 1.375, 5.0 / 16, 1.0 / 4),
    (1.375, 1.75, 3.0 / 8, 1.0 / 4),
    (1.75, 2.25, 1.0 / 2, 3.0 / 8),
    (2.25, 2.75, 5.0 / 8, 7.0 / 16),
    (2.75, 3.25, 3.0 / 4, 1.0 / 2),
    (3.25, 3.75, 7.0 / 8, 5.0 / 8),
    (3.75, 4.5, 1.0, 3.0 / 4),
    (4.5, 5.5, 1.25, 7.0 / 8),
    (5.5, 6.5, 1.5, 1.0),
))

TABLES = {STD_DIN: DIN_6885_1,
          STD_ANSI_SQ: ANSI_B17_1_SQUARE,
          STD_ANSI_RE: ANSI_B17_1_RECT}

# DIN 6885-1 length series (the R20 preferred numbers the standard uses).
DIN_LENGTHS = (6, 8, 10, 12, 14, 16, 18, 20, 22, 25, 28, 32, 36, 40, 45,
               50, 56, 63, 70, 80, 90, 100, 110, 125, 140, 160, 180, 200,
               220, 250, 280, 320, 360, 400)

# The length band each DIN section is made in, keyed by width b.
DIN_LENGTH_BAND = {2: (6, 20), 3: (6, 36), 4: (8, 45), 5: (10, 56),
                   6: (14, 70), 8: (18, 90), 10: (22, 110), 12: (28, 140),
                   14: (36, 160), 16: (45, 180), 18: (50, 200),
                   20: (56, 220), 22: (63, 250), 25: (70, 280),
                   28: (80, 320), 32: (90, 360), 36: (100, 400),
                   40: (110, 400), 45: (125, 400), 50: (140, 400),
                   56: (160, 400), 63: (180, 400), 70: (200, 400),
                   80: (220, 400), 90: (250, 400), 100: (280, 400)}

# ANSI B17.1 stocks keys in 1/4 in steps; this is that series in mm.
ANSI_LENGTHS = tuple(round(x * _IN / 4.0, 4) for x in range(2, 65))

TABLE_NOTE = (
    "The key sections are a transcription of the standard, not a reading "
    "of the standard document, which this workbench cannot reach. What is "
    "checked is that every row's shaft and hub groove depths add up to the "
    "key height plus the clearance the standard schedules over it, which "
    "catches a mistyped depth but not a mistyped width.")


def table(std):
    """The section table for a standard name, or DIN 6885-1 if unknown."""
    return TABLES.get(std, DIN_6885_1)


def section(std, d):
    """The standard section for a shaft of diameter d.

    Returns a dict with b, h, t1, t2, s and the band it came from, or None
    when d falls outside the standard's range. Outside is not clamped: a
    40 mm key silently handed to a 4 mm shaft is worse than a refusal.
    """
    rows = table(std)
    for (dlo, dhi, b, h, t1, t2, s) in rows:
        if dlo < d <= dhi:
            return {"b": b, "h": h, "t1": t1, "t2": t2, "s": s,
                    "band": (dlo, dhi)}
    return None


def lengths(std, b=None):
    """The standard key lengths, narrowed to the band for a section width."""
    if std in (STD_ANSI_SQ, STD_ANSI_RE):
        return list(ANSI_LENGTHS)
    band = DIN_LENGTH_BAND.get(int(round(b))) if b else None
    if band is None:
        return [float(x) for x in DIN_LENGTHS]
    return [float(x) for x in DIN_LENGTHS
            if band[0] <= x <= band[1]]


# --------------------------------------------------------------------------
# Loading conditions - the four factors
# --------------------------------------------------------------------------

# Ka, the application factor: ANSI B92.1's table, as Inventor prints it on
# the Loading Conditions page. Rows are the driving machine, columns the
# driven one.
KA_DRIVES = ("Uniform", "Light shocks", "Medium shocks")
KA_LOADS = ("Uniform", "Light shocks", "Intermittent shocks", "Heavy shocks")
KA_TABLE = {
    "Uniform": (1.0, 1.2, 1.5, 1.8),
    "Light shocks": (1.2, 1.3, 1.8, 2.1),
    "Medium shocks": (2.0, 2.2, 2.4, 2.8),
}

# Kf, the fatigue-life factor, by number of torque cycles. Used by a FIXED
# joint.
KF_CYCLES = (10000.0, 100000.0, 1000000.0, 10000000.0)
KF_TABLE = {"Unidirectional": (1.0, 0.5, 0.4, 0.3),
            "Fully bi-directional": (1.0, 0.4, 0.3, 0.2)}
KF_DIRECTIONS = ("Unidirectional", "Fully bi-directional")

# Kw, the wear-life factor, by total revolutions in millions. Used by a
# FLEXIBLE joint, and by nothing else - the page says so.
KW_REVS = (0.01, 0.1, 1.0, 10.0, 100.0, 1000.0, 10000.0)
KW_VALUES = (4.0, 2.8, 2.0, 1.4, 1.0, 0.7, 0.5)

JOINT_FIXED = "Fixed"
JOINT_FLEXIBLE = "Flexible"
JOINTS = (JOINT_FIXED, JOINT_FLEXIBLE)

KM_ONE_KEY = 1.0
KM_DEFAULT = 0.75
KM_MIN, KM_MAX = 0.6, 0.8

FACTOR_NOTE = (
    "Ka, Kf, Kw and Km are the Loading Conditions page's own tables. Kf "
    "belongs to a fixed joint and Kw to a flexible one; the formula page's "
    "symbol list swaps their names, calling Kf the wear-life factor and Kw "
    "an application factor, but its formulas use them the right way round "
    "and so does this.")


def _interp_log(xs, ys, x):
    """Linear interpolation in log(x). The three factor tables are decade
    tables, so reading one off at 3e5 cycles has to be done in logs or the
    answer is wrong by a tenth."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            f = (math.log(x) - math.log(xs[i - 1])) \
                / (math.log(xs[i]) - math.log(xs[i - 1]))
            return ys[i - 1] + f * (ys[i] - ys[i - 1])
    return ys[-1]


def ka(drive, load):
    """The application factor for a driving/driven pair."""
    row = KA_TABLE.get(drive)
    if row is None:
        return 1.0
    try:
        return row[KA_LOADS.index(load)]
    except ValueError:
        return row[0]


def kf(cycles, direction="Unidirectional"):
    """The fatigue-life factor at a number of torque cycles."""
    ys = KF_TABLE.get(direction, KF_TABLE["Unidirectional"])
    return _interp_log(KF_CYCLES, ys, float(cycles))


def kw(revolutions_millions):
    """The wear-life factor at a total number of revolutions, in millions."""
    return _interp_log(KW_REVS, KW_VALUES, float(revolutions_millions))


def km(n_key):
    """The load distribution factor. One key carries all of its own load;
    two or more cannot be made accurately enough to share equally."""
    return KM_ONE_KEY if int(n_key) <= 1 else KM_DEFAULT


# --------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------

# (name, Re [MPa], allowable pressure pD [MPa], allowable shear tauA [MPa])
#
# Re is carried for provenance, not as a panel field: Inventor's own
# material database offers only the allowable pressure and, for the shaft,
# the allowable shear. DIN 6892 sizes the allowable pressure of a key
# joint as f_s * Re with a support factor f_s of 1.5 for a ductile hub and
# 1.0 for a brittle one, divided by the joint's own safety; validate.py
# holds every row of this table to that band, so the numbers are traceable
# rather than asserted.
#
# Inventor's own warning on this database is worth repeating: it
# "determines the strength parameters of material empirically and reflects
# the minimum values applicable for a group of materials", and for a final
# calculation the producer's data should be used instead.
MATERIALS = (
    ("Structural steel E295 (St 50)", 295.0, 110.0, 40.0),
    ("Structural steel E335 (St 60)", 335.0, 125.0, 50.0),
    ("Structural steel S235JR", 235.0, 90.0, 32.0),
    ("Quenched alloy steel 42CrMo4", 650.0, 240.0, 90.0),
    ("Quenched alloy steel 34CrNiMo6", 800.0, 300.0, 110.0),
    ("Case-hardened steel 16MnCr5", 590.0, 220.0, 80.0),
    ("Cast steel GE240", 240.0, 90.0, 35.0),
    ("Nodular cast iron EN-GJS-500-7", 320.0, 120.0, 45.0),
    ("Grey cast iron EN-GJL-250", 165.0, 70.0, 25.0),
    ("Grey cast iron EN-GJL-200", 130.0, 55.0, 20.0),
    ("Aluminium alloy EN AW-6082 T6", 260.0, 65.0, 25.0),
    ("Bronze CuSn12", 150.0, 45.0, 18.0),
)

MATERIAL_NOTE = (
    "The material figures are indicative, not certified. They follow DIN "
    "6892's support-factor route - an allowable pressure of about 1.5 Re "
    "for a ductile part and about 1.0 Re for a brittle one, taken down by "
    "the joint's own safety - and Autodesk says the same of its own "
    "database: empirical, minimum for a group of materials, and to be "
    "replaced by the producer's data for a final calculation.")

BRITTLE = ("Grey cast iron",)


def material(name):
    """The database row for a material name, or None."""
    for row in MATERIALS:
        if row[0] == name:
            return {"name": row[0], "Re": row[1], "pD": row[2],
                    "tauA": row[3]}
    return None


def is_brittle(name):
    return any(str(name).startswith(p) for p in BRITTLE)


# --------------------------------------------------------------------------
# Grooves, calculation types, loads
# --------------------------------------------------------------------------

GROOVE_ROUND_BOTH = "Groove with rounded ends"
GROOVE_ROUND_ONE = "Groove with one rounded end"
GROOVE_PLAIN = "Plain groove"
GROOVES = (GROOVE_ROUND_BOTH, GROOVE_ROUND_ONE, GROOVE_PLAIN)

CALC_DESIGN = "Design Key Length"
CALC_CHECK = "Check Calculation"
CALC_SIMPLE = "Simplified calculation"
CALCS = (CALC_DESIGN, CALC_CHECK, CALC_SIMPLE)

LOAD_PS_T = "Power, Speed -> Torque"
LOAD_TS_P = "Torque, Speed -> Power"
LOAD_PT_N = "Power, Torque -> Speed"
LOADS = (LOAD_PS_T, LOAD_TS_P, LOAD_PT_N)

NEW_GROOVE = "Create New"
EXISTING_GROOVE = "Select Existing"
GROOVE_SOURCES = (NEW_GROOVE, EXISTING_GROOVE)

ANGLES = {1: (0.0,), 2: (180.0, 120.0), 3: (120.0,), 4: (90.0,)}


def angles_for(n_key):
    """The angles Inventor offers between n keys. Two keys may be opposite
    or at 120 degrees - the page says a non-symmetrical pair is used for a
    cyclical moment - and three and four have only one sensible answer
    each, which is why the panel picks it for you."""
    return ANGLES.get(int(n_key), (0.0,))


def _lf(l, b, groove):
    """The length of key that actually bears.

    A rounded end is a half-cylinder of radius b/2 whose flank falls away
    from the groove wall, so it carries nothing: a key rounded at both
    ends loses a whole width and one rounded at a single end loses half of
    one. A plain key bears over its whole length.
    """
    if groove == GROOVE_ROUND_BOTH:
        return l - b
    if groove == GROOVE_ROUND_ONE:
        return l - b / 2.0
    return l


functional_length = _lf


# --------------------------------------------------------------------------
# Loads
# --------------------------------------------------------------------------

def torque_from(power_kw, speed_rpm):
    """T [Nm] from P [kW] and n [rpm]: the page's 30 000 P / (pi n), which
    is P/omega written out with omega = pi n / 30."""
    if speed_rpm <= 0:
        return None
    return 30.0e3 * float(power_kw) / (math.pi * float(speed_rpm))


def power_from(torque_nm, speed_rpm):
    """P [kW] from T [Nm] and n [rpm]."""
    return math.pi * float(speed_rpm) * float(torque_nm) / 30.0e3


def speed_from(power_kw, torque_nm):
    """n [rpm] from P [kW] and T [Nm]."""
    if torque_nm <= 0:
        return None
    return 30.0e3 * float(power_kw) / (math.pi * float(torque_nm))


def resolve_load(m):
    """Fill in whichever of power, speed and torque the chosen mode
    derives, and return the message that says which one was derived.

    Returns (ok, message). Not a silent completion: which of the three is
    yours and which two follow is the whole content of the Loads group,
    and a panel that quietly recomputed all three would be lying about
    what the user typed.
    """
    mode = m.get("load", LOAD_PS_T)
    if mode == LOAD_PS_T:
        t = torque_from(m.get("power", 0.0), m.get("speed", 0.0))
        if t is None:
            return False, ("Torque is worked out from the power and the "
                           "speed, so the speed cannot be zero.")
        m["torque"] = t
        return True, ("Torque %.4g Nm is from the power and the speed."
                      % t)
    if mode == LOAD_TS_P:
        m["power"] = power_from(m.get("torque", 0.0), m.get("speed", 0.0))
        return True, ("Power %.4g kW is from the torque and the speed."
                      % m["power"])
    n = speed_from(m.get("power", 0.0), m.get("torque", 0.0))
    if n is None:
        return False, ("Speed is worked out from the power and the "
                       "torque, so the torque cannot be zero.")
    m["speed"] = n
    return True, "Speed %.4g rpm is from the power and the torque." % n


# --------------------------------------------------------------------------
# The minimum shaft diameter
# --------------------------------------------------------------------------

def min_shaft_diameter(T, Ka, Sv, tauA, Kf, dh=0.0):
    """d_min [mm] for a torque T [Nm], by the page's torsion sizing.

    The page prints

        d_min = cuberoot( 16 T Ka Sv / (pi tauA Kf) )   [mm]

    with T in Nm. That cannot be right: torsion is tau = 16 T / (pi d^3)
    with T in N mm, so a torque quoted in Nm needs a factor of 10^3 inside
    the root. Without it a 100 Nm shaft comes out 2.04 mm instead of
    20.4 mm - a factor of exactly 10, which is what dropping 10^3 under a
    cube root does.

    Three things settle it. The page's own F_s and F_h, two formulas
    later, carry that very factor to turn Nm into N mm. The English-unit
    page makes the identical omission in its own units - torque in lb ft,
    answer in inches, no factor of 12 - while its own F_s carries the 12.
    And the printed form is dimensionally impossible: N m / MPa has units
    of 10^3 mm^3, so its cube root is not a millimetre.

    The hollow-shaft rules are the page's, with one reading forced. It
    prints, for an inner diameter d_h > 0:

        b) if d_min <= d_h       -> d_min = 1.1 d_h
        c) if d_min <= 1.5 d_h   -> d_min = 1.5 d_h

    Read as alternatives, a shaft needing d_min = 0.9 d_h would be given
    1.1 d_h while one needing 1.1 d_h would be given 1.5 d_h: thinner
    shafts coming out thicker, which no sizing rule means. Read in
    sequence, (b) is always overtaken by (c) and the pair is simply a
    floor of 1.5 d_h. That is the reading used here.
    """
    if tauA <= 0 or Kf <= 0:
        return None
    d = (16.0 * float(T) * 1.0e3 * Ka * Sv / (math.pi * tauA * Kf)) ** (1.0 / 3.0)
    if dh and dh > 0:
        d = max(d, 1.5 * float(dh))
    return d


def hollow_exact(T, Ka, Sv, tauA, Kf, dh):
    """The outer diameter a hollow shaft really needs, solved rather than
    floored.

    For a tube, tau = 16 T d_o / (pi (d_o^4 - d_h^4)). This solves that
    for d_o by bisection and is used by validate.py to say where the
    page's 1.5 d_h floor is conservative and where it is not. It is not
    what the Results pane reports: that follows the published rule, so
    that a number from this panel can be compared with one from Inventor.
    """
    if tauA <= 0 or Kf <= 0 or dh < 0:
        return None
    tgt = 16.0 * float(T) * 1.0e3 * Ka * Sv / (math.pi * tauA * Kf)
    lo, hi = max(dh, 1e-6) * (1.0 + 1e-9), max(dh * 2.0, 10.0)
    for _ in range(400):
        if hi ** 4 - dh ** 4 > 0 and (hi ** 4 - dh ** 4) / hi >= tgt:
            break
        hi *= 2.0
    else:
        return None
    for _ in range(300):
        mid = 0.5 * (lo + hi)
        if (mid ** 4 - dh ** 4) / mid >= tgt:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


# --------------------------------------------------------------------------
# The general geometry: where the force acts and over what height
# --------------------------------------------------------------------------

def flank_heights(d, b, h, t1, s):
    """(h_s, h_h) - the heights of the shaft-side and hub-side flanks.

    The shaft's surface dips at the edge of the groove: at the half-width
    x = b/2 the shaft circle is at y = sqrt(d^2 - b^2)/2, not at d/2. The
    key's bottom sits at d/2 - t1, so the flank buried in the shaft runs
    from there to that dip, and the chamfer takes s off it:

        h_s = sqrt(d^2 - b^2)/2 + t1 - d/2 - s

    which is the page's formula exactly. The page then gives the hub's
    share as h_k = h - h_s - 2 s, so the two flanks and the two chamfers
    make up the key's height between them.
    """
    if d <= 0 or b <= 0 or b >= d:
        return None
    hs = math.sqrt(d * d - b * b) / 2.0 + t1 - d / 2.0 - s
    hh = h - hs - 2.0 * s
    return hs, hh


def _arms(d, b, h, t1, s):
    """(d_s, d_h) - the diameters at which the shaft and hub forces act.

    The page's shaft formula

        d_s = sqrt((d/2 - t1 + s)^2 + b^2/4) + d/2

    is the sum of the two radii at the ends of the shaft-side flank: the
    inner corner at (b/2, d/2 - t1 + s), and the outer end, which lies on
    the shaft circle and so is at exactly d/2. The force is taken to act
    at the mean radius, which is half that sum - hence a "diameter".

    The hub formula is printed

        d_s = sqrt((d/2 - h - t - s)^2 + b^2/4) + d/2

    with two errors. The subscript is the shaft's, and the page's own
    symbol list calls the quantity d_h. And the sign on h is wrong: the
    hub flank runs from the shaft surface out to the top of the key at
    d/2 + h - t1, less the chamfer, so the term is + h.

    Three things settle the sign. With - h the result lands below the
    shaft surface - on a 40 mm shaft with an 8 mm key it gives a force arm
    of 14.5 mm, inside a shaft whose radius is 20 - which is not a place a
    hub can touch. With + h the formula becomes the same construction as
    the shaft's, outer-corner radius plus inner-corner radius, which is
    what makes d_s readable at all. And the page's own h_k = h - h_s - 2 s
    puts the top of the hub flank at exactly d/2 + h - t1 - s, which is
    the radius that + h produces and - h does not.

    The English-unit page repeats both errors verbatim, so this is one
    mistake translated, not two independent ones.
    """
    rs_in = d / 2.0 - t1 + s
    ds = math.sqrt(rs_in * rs_in + b * b / 4.0) + d / 2.0
    rh_out = d / 2.0 + h - t1 - s
    dh_ = math.sqrt(rh_out * rh_out + b * b / 4.0) + d / 2.0
    return ds, dh_


def forces(T, d, b, h, t1, s):
    """(F_s, F_h, d_s, d_h) - the tangential force on each flank.

    F = 2 T / r, with the torque in N mm and the radius the mean radius of
    that flank. The page writes it as 2 T 10^3 / d with d the "diameter"
    built in _arms, which is the same thing.
    """
    ds, dh_ = _arms(d, b, h, t1, s)
    if ds <= 0 or dh_ <= 0:
        return None
    return (2.0 * float(T) * 1.0e3 / ds, 2.0 * float(T) * 1.0e3 / dh_,
            ds, dh_)


# --------------------------------------------------------------------------
# Lengths and pressures
# --------------------------------------------------------------------------

def _klife(m):
    """Kf for a fixed joint, Kw for a flexible one. The page's formulas
    make that swap and nothing else when the joint type changes."""
    if m.get("joint", JOINT_FIXED) == JOINT_FLEXIBLE:
        return float(m.get("Kw", 1.0)), "Kw"
    return float(m.get("Kf", 1.0)), "Kf"


def min_length(m):
    """(l_min, l_mins, l_minh) - the shortest functional key length that
    carries the torque at the desired safety.

    The page gives one length per flank,

        L_mins = F_s Ka Sv / (p_Dmins h_s N Km K)
        L_minh = F_h Ka Sv / (p_Dminh h_h N Km K)

    and then says L_min = min(L_mins, L_minh). It is the max.

    A key bears on the shaft flank and on the hub flank, and has to be
    long enough for both; the shorter of two requirements satisfies only
    one of them. The page contradicts itself here, which is what settles
    it: substitute its own L_min into its own pressure formula and the
    governing flank comes out at a safety of Sv * L_min / L_max, below the
    Sv the length was asked to deliver, so the Strength Check two
    paragraphs later fails on the length the design formula just produced.
    The max satisfies both flanks at exactly Sv on the governing one.
    """
    T = float(m.get("torque", 0.0))
    d = float(m.get("d", 0.0))
    b, h = float(m.get("b", 0.0)), float(m.get("h", 0.0))
    t1, s = float(m.get("t1", 0.0)), float(m.get("s", 0.0))
    fh = flank_heights(d, b, h, t1, s)
    fo = forces(T, d, b, h, t1, s) if fh else None
    if not fh or not fo:
        return None
    hs, hh = fh
    Fs, Fh, _, _ = fo
    if hs <= 0 or hh <= 0:
        return None
    N = max(1, int(m.get("n_key", 1)))
    Ka = float(m.get("Ka", 1.0))
    Sv = float(m.get("Sv", 1.5))
    Km = float(m.get("Km", km(N)))
    K, _ = _klife(m)
    pds = min(float(m.get("pD_key", 0.0)), float(m.get("pD_shaft", 0.0)))
    pdh = min(float(m.get("pD_key", 0.0)), float(m.get("pD_hub", 0.0)))
    if pds <= 0 or pdh <= 0 or Km <= 0 or K <= 0:
        return None
    ls = Fs * Ka * Sv / (pds * hs * N * Km * K)
    lh = Fh * Ka * Sv / (pdh * hh * N * Km * K)
    return max(ls, lh), ls, lh


def pressures(m, lf):
    """(p_s, p_h) - the flank pressures at a functional length lf."""
    T = float(m.get("torque", 0.0))
    d = float(m.get("d", 0.0))
    b, h = float(m.get("b", 0.0)), float(m.get("h", 0.0))
    t1, s = float(m.get("t1", 0.0)), float(m.get("s", 0.0))
    fh = flank_heights(d, b, h, t1, s)
    fo = forces(T, d, b, h, t1, s) if fh else None
    if not fh or not fo or lf <= 0:
        return None
    hs, hh = fh
    Fs, Fh, _, _ = fo
    if hs <= 0 or hh <= 0:
        return None
    N = max(1, int(m.get("n_key", 1)))
    Ka = float(m.get("Ka", 1.0))
    Km = float(m.get("Km", km(N)))
    K, _ = _klife(m)
    if Km <= 0 or K <= 0:
        return None
    return (Fs * Ka / (lf * hs * N * Km * K),
            Fh * Ka / (lf * hh * N * Km * K))


def simple_min_length(m):
    """The simplified calculation's minimum length.

    Inventor describes it exactly: force from the torque at d/2, no
    chamfer in the arm, and the bearing height taken as half the key. The
    page writes the height as h_st/2 with h_st = h - 2 s, so the chamfer
    is out of the height even though it is out of the arm.
    """
    T = float(m.get("torque", 0.0))
    d = float(m.get("d", 0.0))
    h, s = float(m.get("h", 0.0)), float(m.get("s", 0.0))
    hst = h - 2.0 * s
    N = max(1, int(m.get("n_key", 1)))
    Ka = float(m.get("Ka", 1.0))
    Sv = float(m.get("Sv", 1.5))
    Km = float(m.get("Km", km(N)))
    K, _ = _klife(m)
    pd = min(float(m.get("pD_key", 0.0)), float(m.get("pD_shaft", 0.0)),
             float(m.get("pD_hub", 0.0)))
    if d <= 0 or hst <= 0 or pd <= 0 or Km <= 0 or K <= 0:
        return None
    return T * 1.0e3 * Ka * Sv / ((d / 2.0) * pd * (hst / 2.0) * N * Km * K)


def simple_pressure(m, lf):
    """The simplified calculation's pressure at a functional length."""
    T = float(m.get("torque", 0.0))
    d = float(m.get("d", 0.0))
    h, s = float(m.get("h", 0.0)), float(m.get("s", 0.0))
    hst = h - 2.0 * s
    N = max(1, int(m.get("n_key", 1)))
    Ka = float(m.get("Ka", 1.0))
    Km = float(m.get("Km", km(N)))
    K, _ = _klife(m)
    if d <= 0 or hst <= 0 or lf <= 0 or Km <= 0 or K <= 0:
        return None
    return T * 1.0e3 * Ka / ((d / 2.0) * lf * (hst / 2.0) * N * Km * K)


def shear_stress(m, lf):
    """The key's shear stress across its own width.

    Not an Inventor output. A key is checked for pressure on its flanks
    and, separately, for shear across the plane of the shaft surface; the
    published method does the first and not the second, so this is
    reported beside it rather than folded into it, and the Summary says
    the published method leaves it out.
    """
    T = float(m.get("torque", 0.0))
    d, b = float(m.get("d", 0.0)), float(m.get("b", 0.0))
    N = max(1, int(m.get("n_key", 1)))
    Km = float(m.get("Km", km(N)))
    if d <= 0 or b <= 0 or lf <= 0 or Km <= 0:
        return None
    return 2.0 * T * 1.0e3 / (d * lf * b * N * Km)


# --------------------------------------------------------------------------
# Defaults and the whole check
# --------------------------------------------------------------------------

def defaults():
    """A model that computes: a 40 mm shaft, the DIN section for it, a
    fixed joint and one key."""
    sec = section(STD_DIN, 40.0)
    km_ = material("Structural steel E295 (St 50)")
    ms = material("Quenched alloy steel 42CrMo4")
    mh = material("Nodular cast iron EN-GJS-500-7")
    m = {
        "std": STD_DIN,
        "d": 40.0, "dh": 0.0,
        "b": sec["b"], "h": sec["h"], "t1": sec["t1"], "t2": sec["t2"],
        "s": sec["s"],
        # 80 mm, not the 63 the section's mid-list would give: at 63 the
        # key is 1.30 against a desired 1.50 and the panel would open on
        # a failing joint. A generator that opens red teaches nothing
        # about which control to move.
        "l": 80.0, "lg": 80.0,
        "groove": GROOVE_ROUND_BOTH, "source": NEW_GROOVE, "rtool": 8.0,
        "n_key": 1, "angle": 0.0,
        "calc": CALC_CHECK, "load": LOAD_PS_T,
        "power": 15.0, "speed": 1450.0, "torque": 0.0,
        "joint": JOINT_FIXED,
        "drive": "Uniform", "driven": "Light shocks",
        "cycles": 1.0e6, "direction": "Unidirectional",
        "revs": 100.0,
        "Ka": 1.2, "Kf": 0.4, "Kw": 1.0, "Km": 1.0, "Sv": 1.5,
        "mat_key": km_["name"], "pD_key": km_["pD"],
        "mat_shaft": ms["name"], "pD_shaft": ms["pD"],
        "tauA_shaft": ms["tauA"],
        "mat_hub": mh["name"], "pD_hub": mh["pD"],
        "make_key": True, "make_shaft_groove": True,
        "make_hub_groove": True,
    }
    resolve_load(m)
    return m


RESULT_ROWS = (
    ("dmin", "Min. Shaft Diameter", "d_min", "mm"),
    ("lmin", "Min. Functional Key Length", "l_min", "mm"),
    ("lf", "Functional Length", "l_f", "mm"),
    ("key_S", "Key: Deformation Safety", "S", ""),
    ("key_p", "Key: Calculated Pressure", "P_Ac", "MPa"),
    ("shaft_S", "Shaft Key Groove: Deformation Safety", "S", ""),
    ("shaft_p", "Shaft Key Groove: Calculated Pressure", "P_Ac", "MPa"),
    ("hub_S", "Hub Key Groove: Deformation Safety", "S", ""),
    ("hub_p", "Hub Key Groove: Calculated Pressure", "P_Ac", "MPa"),
)

# The rows the generator does not have, reported because leaving them out
# would be leaving a key half checked.
EXTRA_ROWS = (
    ("tau", "Key Shear Stress (not an Inventor output)", "tau", "MPa"),
    ("ds", "Shaft Force Arm Diameter", "d_s", "mm"),
    ("dh_arm", "Hub Force Arm Diameter", "d_h", "mm"),
    ("hs", "Shaft Flank Height", "h_s", "mm"),
    ("hh", "Hub Flank Height", "h_h", "mm"),
    ("Fs", "Force on Shaft", "F_s", "N"),
    ("Fh", "Force on Hub", "F_h", "N"),
)

DESIGN_ROWS = (
    ("std", "Standard", "", ""),
    ("d", "Shaft Diameter", "d", "mm"),
    ("b", "Key Width", "b", "mm"),
    ("h", "Key Height", "h", "mm"),
    ("t1", "Shaft Groove Depth", "t1", "mm"),
    ("t2", "Hub Groove Depth", "t2", "mm"),
    ("l", "Key Length", "l", "mm"),
    ("lg", "Keyway Length", "l_g", "mm"),
    ("n_key", "Number of Keys", "No", ""),
)


def check(m):
    """(results dict, messages list) for a key connection model.

    The dict has a "rows" sub-dict keyed by the first field of RESULT_ROWS
    and EXTRA_ROWS. A quantity that cannot be produced is absent from it,
    never present as zero: the Results pane leaves a row out rather than
    print a number nobody computed.
    """
    msgs = []
    rows = {}
    res = {"rows": rows, "ok": False}

    ok, lmsg = resolve_load(m)
    msgs.append(lmsg)
    if not ok:
        return res, msgs

    d = float(m.get("d", 0.0))
    b, h = float(m.get("b", 0.0)), float(m.get("h", 0.0))
    t1, t2 = float(m.get("t1", 0.0)), float(m.get("t2", 0.0))
    s = float(m.get("s", 0.0))
    l = float(m.get("l", 0.0))
    T = float(m.get("torque", 0.0))
    N = max(1, int(m.get("n_key", 1)))
    calc = m.get("calc", CALC_CHECK)
    groove = m.get("groove", GROOVE_ROUND_BOTH)

    if d <= 0:
        msgs.append("The shaft diameter has to be more than zero.")
        return res, msgs
    if b <= 0 or h <= 0:
        msgs.append("The key section has to be more than zero in both "
                    "width and height.")
        return res, msgs
    if b >= d:
        msgs.append("A %.3g mm key cannot be cut into a %.3g mm shaft: "
                    "the groove is as wide as the shaft." % (b, d))
        return res, msgs
    if t1 >= d / 2.0:
        msgs.append("A groove %.3g mm deep reaches the axis of a %.3g mm "
                    "shaft, so there is no shaft left under the key."
                    % (t1, d))
        return res, msgs

    # Is the section the standard one for this shaft?
    sec = section(m.get("std", STD_DIN), d)
    if sec is None:
        lo = table(m.get("std", STD_DIN))[0][0]
        hi = table(m.get("std", STD_DIN))[-1][1]
        msgs.append("A %.3g mm shaft is outside %s, which runs from over "
                    "%.3g mm to %.3g mm. The section you entered is used "
                    "as it stands and no standard size is suggested."
                    % (d, m.get("std", STD_DIN), lo, hi))
    elif abs(sec["b"] - b) > 1e-6 or abs(sec["h"] - h) > 1e-6:
        msgs.append("%s for a %.3g mm shaft is %g x %g; you have %g x %g. "
                    "The calculation uses what you entered."
                    % (m.get("std", STD_DIN), d, sec["b"], sec["h"], b, h))

    fh = flank_heights(d, b, h, t1, s)
    if fh is None:
        msgs.append("The flank heights cannot be worked out from this "
                    "section.")
        return res, msgs
    hs, hh = fh
    if hs <= 0:
        msgs.append("The shaft flank has no height: a %.3g mm groove in a "
                    "%.3g mm shaft with a %.3g mm chamfer leaves the key "
                    "nothing to bear on below the surface."
                    % (t1, d, s))
        return res, msgs
    if hh <= 0:
        msgs.append("The hub flank has no height: a %g x %g key sunk "
                    "%.3g mm into the shaft stands %.3g mm proud, and the "
                    "chamfers take more than that." % (b, h, t1, h - t1))
        return res, msgs
    rows["hs"], rows["hh"] = hs, hh

    fo = forces(T, d, b, h, t1, s)
    if fo:
        Fs, Fh, ds, dh_arm = fo
        rows["Fs"], rows["Fh"] = Fs, Fh
        rows["ds"], rows["dh_arm"] = ds, dh_arm

    # The minimum shaft diameter, which is about the shaft and not the key.
    Ka = float(m.get("Ka", 1.0))
    Sv = float(m.get("Sv", 1.5))
    tauA = float(m.get("tauA_shaft", 0.0))
    Kf = float(m.get("Kf", 1.0))
    dmin = min_shaft_diameter(T, Ka, Sv, tauA, Kf, m.get("dh", 0.0))
    if dmin:
        rows["dmin"] = dmin
        if d < dmin:
            msgs.append("The shaft is %.3g mm and needs at least %.3g mm "
                        "to carry %.4g Nm in torsion at the allowable "
                        "shear of %.4g MPa. The key cannot make up for "
                        "that." % (d, dmin, T, tauA))
        elif d < 1.2 * dmin:
            msgs.append("The shaft is %.3g mm against a minimum of "
                        "%.3g mm. Where a shaft also carries a radial "
                        "load - a gear or a pulley - the handbook asks "
                        "for 20 to 30 percent over the minimum, which "
                        "would be %.3g to %.3g mm."
                        % (d, dmin, 1.2 * dmin, 1.3 * dmin))
    if m.get("dh", 0.0) and float(m["dh"]) > 0:
        dh_in = float(m["dh"])
        if dh_in >= d:
            msgs.append("The bore is %.3g mm in a %.3g mm shaft, so there "
                        "is no wall." % (dh_in, d))
            return res, msgs
        ex = hollow_exact(T, Ka, Sv, tauA, Kf, dh_in)
        if ex and dmin:
            if ex > dmin * (1.0 + 1e-9):
                msgs.append("The published rule sizes a hollow shaft as a "
                            "solid one with a floor of 1.5 times the "
                            "bore, which gives %.3g mm here. Solving the "
                            "tube in torsion gives %.3g mm, so the rule "
                            "is %.1f percent light on this shaft and the "
                            "diameter above is not a safe minimum."
                            % (dmin, ex, 100.0 * (ex / dmin - 1.0)))
            else:
                msgs.append("The published hollow-shaft rule gives "
                            "%.3g mm; solving the tube in torsion gives "
                            "%.3g mm, so the rule is on the safe side "
                            "here." % (dmin, ex))

    # Functional length.
    lf = _lf(l, b, groove)
    if lf <= 0:
        msgs.append("A %.3g mm key with %s has no bearing length left: "
                    "the rounded ends take %.3g mm of it."
                    % (l, groove.lower(), l - lf))
        return res, msgs
    rows["lf"] = lf

    simple = (calc == CALC_SIMPLE)
    K, kname = _klife(m)
    Km = float(m.get("Km", km(N)))

    if simple:
        lmin = simple_min_length(m)
        p = simple_pressure(m, lf)
        if lmin is not None:
            rows["lmin"] = lmin + (l - lf)
        if p is not None:
            ps = ph = p
        else:
            ps = ph = None
        msgs.append("Simplified calculation: the force is taken at the "
                    "shaft radius, the bearing height as half the key "
                    "less its chamfers, and the shaft and hub flanks are "
                    "not told apart. The general calculation puts the "
                    "force where the flanks actually are.")
    else:
        ml = min_length(m)
        pr = pressures(m, lf)
        if ml is not None:
            lmin, ls, lh_ = ml
            rows["lmin"] = lmin + (l - lf)
            if abs(ls - lh_) > 1e-9:
                gov = "shaft" if ls > lh_ else "hub"
                msgs.append("The %s flank governs the length: it asks for "
                            "%.3g mm of bearing against the other's "
                            "%.3g mm. The published page takes the "
                            "smaller of the two; this takes the larger, "
                            "because a key has to satisfy both flanks."
                            % (gov, max(ls, lh_), min(ls, lh_)))
        ps, ph = pr if pr else (None, None)

    pD_key = float(m.get("pD_key", 0.0))
    pD_shaft = float(m.get("pD_shaft", 0.0))
    pD_hub = float(m.get("pD_hub", 0.0))

    if ps is not None and ph is not None:
        pkey = max(ps, ph)
        rows["key_p"], rows["shaft_p"], rows["hub_p"] = pkey, ps, ph
        if pD_key > 0:
            rows["key_S"] = pD_key / pkey
        if pD_shaft > 0:
            rows["shaft_S"] = pD_shaft / ps
        if pD_hub > 0:
            rows["hub_S"] = pD_hub / ph

    tau = shear_stress(m, lf)
    if tau is not None:
        rows["tau"] = tau

    # Verdict.
    safeties = [(nm, rows[k]) for k, nm in
                (("key_S", "key"), ("shaft_S", "shaft groove"),
                 ("hub_S", "hub groove")) if k in rows]
    if safeties:
        worst_name, worst = min(safeties, key=lambda x: x[1])
        res["ok"] = worst >= Sv
        if worst >= Sv:
            msgs.append("Strength check passed: the %s is the tightest at "
                        "a safety of %.2f against a desired %.2f."
                        % (worst_name, worst, Sv))
        else:
            msgs.append("Strength check FAILED: the %s has a safety of "
                        "%.2f against a desired %.2f. Lengthen the key, "
                        "take a bigger section, add a key, or use a "
                        "better material for that part."
                        % (worst_name, worst, Sv))

    if calc == CALC_DESIGN and "lmin" in rows:
        need = rows["lmin"]
        std_l = [x for x in lengths(m.get("std", STD_DIN), b) if x >= need]
        if std_l:
            msgs.append("Design: the shortest standard length that carries "
                        "this torque is %g mm (the calculation needs "
                        "%.3g mm of total length)." % (std_l[0], need))
        else:
            band = DIN_LENGTH_BAND.get(int(round(b)))
            msgs.append("Design: %.3g mm of key is needed and the longest "
                        "%g mm key the standard lists is %s mm. One key "
                        "of this section cannot do it."
                        % (need, b, band[1] if band else "?"))

    if N > 1:
        msgs.append("%d keys are taken to share through Km = %.2f, not "
                    "equally: the fits and the cutting are not good "
                    "enough for that. One key would have Km = 1.00."
                    % (N, Km))
    msgs.append("The joint is %s, so the life factor is %s = %.3g."
                % (m.get("joint", JOINT_FIXED).lower(), kname, K))
    if tau is not None:
        msgs.append("The key's shear stress across its width is %.4g MPa. "
                    "The published method checks pressure on the flanks "
                    "and not shear, so this is reported beside it rather "
                    "than folded into the safeties above." % tau)
    return res, msgs
