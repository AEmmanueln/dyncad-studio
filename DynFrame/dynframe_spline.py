# -*- coding: utf-8 -*-
"""Straight-sided (parallel) spline connections: sections and strength.

Pure maths. No FreeCAD, no Qt, no imports from dynframe_commands, so the
whole thing is unit-testable on its own and is driven by tests/validate.py
and tests/test_spline_panel.py.

UNITS, everywhere in this module
    length          mm
    angle           degrees
    force           N
    torque          Nm      (converted to N mm inside the formulas)
    power           kW
    speed           rpm
    stress/pressure MPa = N/mm^2

The method is the one Autodesk's Parallel Splines Component Generator
prints, so that a number from this panel can be put beside a number from
Inventor:

    Parallel Spline Calculation Formulas in Metric Units
        help.autodesk.com .. GUID-B502BB45-60F8-4523-A97C-F7BFD33B19E3
    Parallel Spline Calculation Formulas in English Units
        help.autodesk.com .. GUID-F1051D00-C288-446C-ACA3-DAE9840B37E7
    Loading Conditions dialog box
        help.autodesk.com .. GUID-F7107A92-F574-4DC6-8472-8CD55EDA0E57

THE ONE CORRECTION MADE TO THE PUBLISHED FORMULAS

    d_min is printed as cuberoot(16 T Ka Sv / (pi tauA Kf)) with T in Nm
    and the answer in mm. That is short by 10^3 - see the long note on
    dynframe_key.min_shaft_diameter, which this module calls rather than
    repeating. The spline page makes the identical omission in both its
    metric and its English form, which is the same pair of omissions the
    key pages make; the correction is the same one.

    The page's two hollow-shaft rules ("if d_min <= d_h -> 1.1 d_h", "if
    d_min <= 1.5 d_h -> 1.5 d_h") collapse to a single floor of 1.5 d_h,
    for the reason set out in that same note.

WHAT IS SHARED WITH THE KEY GENERATOR

    In Inventor the Loading Conditions dialog and the Material Database
    behind Key, Parallel Splines and Involute Splines are literally the
    same dialog and the same database - the help page for the spline
    Loading Conditions is reached from the Key generator too. So Ka, Kf,
    Kw, Km and the materials are imported from dynframe_key rather than
    copied. One table, one place to correct.

WHAT THIS MODULE DOES NOT CLAIM

    SECTION_NOTE and CHAMFER_NOTE below say, in the panel's own words,
    which numbers come from a standard and which are defaults this module
    chose. Read them before trusting a dimension.
"""

import math

import dynframe_key as _key

# The Loading Conditions dialog and the Material Database are Inventor's
# own shared ones. Re-exported so a caller never has to know they live in
# the key module.
KA_DRIVES = _key.KA_DRIVES
KA_LOADS = _key.KA_LOADS
KA_TABLE = _key.KA_TABLE
KF_CYCLES = _key.KF_CYCLES
KF_TABLE = _key.KF_TABLE
KF_DIRECTIONS = _key.KF_DIRECTIONS
KW_REVS = _key.KW_REVS
KW_VALUES = _key.KW_VALUES
JOINT_FIXED = _key.JOINT_FIXED
JOINT_FLEXIBLE = _key.JOINT_FLEXIBLE
JOINTS = _key.JOINTS
KM_DEFAULT = _key.KM_DEFAULT
FACTOR_NOTE = _key.FACTOR_NOTE
MATERIALS = _key.MATERIALS
MATERIAL_NOTE = _key.MATERIAL_NOTE
BRITTLE = _key.BRITTLE

ka = _key.ka
kf = _key.kf
kw = _key.kw
material = _key.material
is_brittle = _key.is_brittle
torque_from = _key.torque_from
power_from = _key.power_from
speed_from = _key.speed_from
min_shaft_diameter = _key.min_shaft_diameter
hollow_exact = _key.hollow_exact

LOAD_PS_T = _key.LOAD_PS_T
LOAD_TS_P = _key.LOAD_TS_P
LOAD_PT_N = _key.LOAD_PT_N
LOADS = _key.LOADS


# --------------------------------------------------------------------------
# Km for a spline
# --------------------------------------------------------------------------

def km(n_grooves):
    """Load distribution factor.

    The dialog's note "in cases of couplings with 1 key, the coefficient
    is equal to 1" cannot arise here: the smallest straight-sided spline
    in any standard has four grooves, so the factor is always the 0.6 to
    0.8 band and never the single-key 1.0. The key module's km() is NOT
    reused for that reason - reusing it would hand back 1.0 for a
    one-groove spline that no standard makes, and an engine that answers
    a question nobody can ask is an engine with an untested branch.
    """
    if int(n_grooves) < 2:
        return None
    return KM_DEFAULT


# --------------------------------------------------------------------------
# Standards
# --------------------------------------------------------------------------

STD_ISO14_LIGHT = "ISO 14 light series"
STD_ISO14_MEDIUM = "ISO 14 medium series"
STD_SAE_J499 = "SAE J499"
STANDARDS = (STD_ISO14_LIGHT, STD_ISO14_MEDIUM, STD_SAE_J499)

# ISO 14 (= DIN 5462 light, DIN 5463 medium): straight-sided splines for
# cylindrical shafts, centred on the inner diameter.
#
# Row: (N, d, D, B) - number of splines, inner diameter, outside
# diameter, spline width, all mm. The designation is written N x d x D.
ISO14_LIGHT = (
    (6, 23.0, 26.0, 6.0),
    (6, 26.0, 30.0, 6.0),
    (6, 28.0, 32.0, 7.0),
    (8, 32.0, 36.0, 6.0),
    (8, 36.0, 40.0, 7.0),
    (8, 42.0, 46.0, 8.0),
    (8, 46.0, 50.0, 9.0),
    (8, 52.0, 58.0, 10.0),
    (8, 56.0, 62.0, 10.0),
    (8, 62.0, 68.0, 12.0),
    (10, 72.0, 78.0, 12.0),
    (10, 82.0, 88.0, 12.0),
    (10, 92.0, 98.0, 14.0),
    (10, 102.0, 108.0, 16.0),
    (10, 112.0, 120.0, 18.0),
)

ISO14_MEDIUM = (
    (6, 11.0, 14.0, 3.0),
    (6, 13.0, 16.0, 3.5),
    (6, 16.0, 20.0, 4.0),
    (6, 18.0, 22.0, 5.0),
    (6, 21.0, 25.0, 5.0),
    (6, 23.0, 28.0, 6.0),
    (6, 26.0, 32.0, 6.0),
    (6, 28.0, 34.0, 7.0),
    (8, 32.0, 38.0, 6.0),
    (8, 36.0, 42.0, 7.0),
    (8, 42.0, 48.0, 8.0),
    (8, 46.0, 54.0, 9.0),
    (8, 52.0, 60.0, 10.0),
    (8, 56.0, 65.0, 10.0),
    (8, 62.0, 72.0, 12.0),
    (10, 72.0, 82.0, 12.0),
    (10, 82.0, 92.0, 12.0),
    (10, 92.0, 102.0, 14.0),
    (10, 102.0, 112.0, 16.0),
    (10, 112.0, 125.0, 18.0),
)

SECTION_NOTE = (
    "The ISO 14 light and medium tables here were not read off a licensed "
    "copy of the standard - no copy was reachable from this machine. They "
    "are checked against each other instead: ISO 14 gives the two series "
    "the same inner diameters, and for every diameter the two series "
    "share, the number of splines and the spline width must agree while "
    "the medium series must have the larger outside diameter. All 15 "
    "shared diameters agree. Each row is also checked for the teeth "
    "fitting round the shaft. That catches a mistyped width or tooth "
    "count; it would not catch an outside diameter wrong by a millimetre "
    "in both series at once. Check a dimension against the standard "
    "before you cut metal.")

# ---------------------------------------------------------------------
# SAE J499 - a ratio standard, not a table one
# ---------------------------------------------------------------------
#
# SAE J499 parallel-side splines do not tabulate a size list the way ISO
# 14 does: every dimension is a fixed fraction of the major diameter D,
# so the standard is four rows of ratios and the diameter is yours. That
# is how it is offered here - enter D, pick the number of splines and the
# fit, and the width and depth follow. Nothing is recalled from a
# catalogue, so nothing can be mistyped out of one.
#
# Row: fit -> (W/D, h/D, d/D)

SAE_PERMANENT = "Permanent fit"
SAE_SLIDE_FREE = "To slide, not under load"
SAE_SLIDE_LOAD = "To slide under load"
SAE_FITS = (SAE_PERMANENT, SAE_SLIDE_FREE, SAE_SLIDE_LOAD)

SAE_J499 = {
    4: {SAE_PERMANENT: (0.241, 0.075, 0.850),
        SAE_SLIDE_FREE: (0.241, 0.125, 0.750)},
    6: {SAE_PERMANENT: (0.250, 0.050, 0.900),
        SAE_SLIDE_FREE: (0.250, 0.075, 0.850),
        SAE_SLIDE_LOAD: (0.250, 0.100, 0.800)},
    10: {SAE_PERMANENT: (0.156, 0.045, 0.910),
         SAE_SLIDE_FREE: (0.156, 0.070, 0.860),
         SAE_SLIDE_LOAD: (0.156, 0.095, 0.810)},
    16: {SAE_PERMANENT: (0.098, 0.045, 0.910),
         SAE_SLIDE_FREE: (0.098, 0.070, 0.860),
         SAE_SLIDE_LOAD: (0.098, 0.095, 0.810)},
}
SAE_COUNTS = (4, 6, 10, 16)

SAE_NOTE = (
    "SAE J499 fixes every dimension as a fraction of the major diameter, "
    "so the major diameter is yours to enter and the width and depth "
    "follow from it. The eleven spline-count and fit combinations are "
    "checked against each other: the standard prints both the depth and "
    "the minor diameter as ratios, and d = D - 2h must hold for every "
    "one. All eleven do. A four-spline shaft has no slide-under-load "
    "fit in the standard, and none is offered.")


def sae_section(n_spl, fit, major_d):
    """(N, d, D, B) for a SAE J499 spline of major diameter major_d.

    Returns None for a combination the standard does not define - the
    four-spline slide-under-load fit is the one that does not exist, and
    offering it silently as something else would be inventing a spline.
    """
    row = SAE_J499.get(int(n_spl), {}).get(fit)
    if row is None or major_d <= 0:
        return None
    w_r, h_r, d_r = row
    big = float(major_d)
    return (int(n_spl), d_r * big, big, w_r * big)


TABLES = {STD_ISO14_LIGHT: ISO14_LIGHT,
          STD_ISO14_MEDIUM: ISO14_MEDIUM}


def is_ratio_standard(std):
    """True for a standard whose dimensions follow from a diameter you
    type rather than from a size list you pick."""
    return std == STD_SAE_J499


def table(std):
    """The size list for a table standard, or () for a ratio one."""
    return TABLES.get(std, ())


def sizes(std):
    """The designations of a table standard, in table order."""
    return tuple(designation(r) for r in table(std))


def designation(sec):
    """'8 x 32 x 36' - the way a straight-sided spline is written."""
    n, d, big, _b = sec
    return "%d x %s x %s" % (int(n), _num(d), _num(big))


def _num(x):
    """A dimension printed the way a drawing prints it: 3.5 stays 3.5,
    32.0 becomes 32."""
    x = float(x)
    if abs(x - round(x)) < 1e-9:
        return "%d" % int(round(x))
    return ("%.4f" % x).rstrip("0").rstrip(".")


def section(std, desig):
    """The (N, d, D, B) row of a table standard by its designation, or
    None. Never the nearest row: a spline that is not in the standard is
    not a spline the user can order."""
    for row in table(std):
        if designation(row) == desig:
            return row
    return None


def section_for_bore(std, d_bore):
    """The smallest row of a table standard whose inner diameter is at
    least d_bore, or None if the standard stops below it.

    Used by the panel to offer a section when the shaft diameter moves.
    It never clamps to the last row: off the end of the standard there is
    nothing to suggest, and saying so is the honest answer.
    """
    best = None
    for row in table(std):
        if row[1] >= float(d_bore) - 1e-9:
            if best is None or row[1] < best[1]:
                best = row
    return best


# --------------------------------------------------------------------------
# Section geometry
# --------------------------------------------------------------------------

CHAMFER_DEFAULT = 0.3

CHAMFER_NOTE = (
    "The chamfer s is not a table lookup. ISO 14 chamfers the tooth at "
    "the root and at the tip, and the published strength method takes "
    "both off the contact height: h_st = h - 2 s. This panel starts from "
    "0.3 mm, a common small-spline chamfer, and that is a default, not "
    "the standard's value. On a small spline it matters: a 6 x 16 x 20 "
    "has h = 2 mm, so 0.3 mm of chamfer removes 30 per cent of the "
    "contact height and 30 per cent of the capacity. Set s from your own "
    "drawing.")


def middle_diameter(sec):
    """d_s = (D + d) / 2 [mm] - where the published method puts the
    contact force."""
    _n, d, big, _b = sec
    return (big + d) / 2.0


def groove_height(sec):
    """h = (D - d) / 2 [mm] - the full radial height of a groove."""
    _n, d, big, _b = sec
    return (big - d) / 2.0


def contact_height(sec, s=CHAMFER_DEFAULT):
    """h_st = h - 2 s [mm] - the part of the height that really bears.

    Returns None when the chamfer has eaten the flank. An h_st of zero or
    less is not a very weak spline, it is not a spline, and the caller
    must say so rather than divide by it.
    """
    h = groove_height(sec)
    hst = h - 2.0 * float(s)
    if hst <= 0.0:
        return None
    return hst


def fill_ratio(sec):
    """N B / (pi d) - how much of the shaft's circumference is tooth.

    Not part of the strength method. It is what validate.py checks each
    tabulated row against, because a mistyped width or tooth count shows
    up here immediately and nowhere else.
    """
    n, d, _big, b = sec
    if d <= 0:
        return None
    return n * b / (math.pi * d)


# --------------------------------------------------------------------------
# Loads
# --------------------------------------------------------------------------

def resolve_load(m):
    """Fill in whichever of power, speed and torque the chosen mode
    derives. Returns (ok, message), exactly as the key module does."""
    return _key.resolve_load(m)


# --------------------------------------------------------------------------
# The strength method
# --------------------------------------------------------------------------

CALC_CHECK = "Check Calculation"
CALC_LENGTH = "Length Design"
CALC_DIAMETER = "Diameter Design"
CALCS = (CALC_CHECK, CALC_LENGTH, CALC_DIAMETER)

NEW_GROOVE = "Create New"
EXISTING_GROOVE = "Select Existing"
GROOVE_SOURCES = (NEW_GROOVE, EXISTING_GROOVE)


def life_factor(m):
    """The factor the joint type decides: K_f on a fixed joint, K_w on a
    flexible one.

    The page prints two forms of every length and pressure formula that
    differ in this one symbol, which is the whole of the fixed/flexible
    distinction in the method.
    """
    if m.get("joint", JOINT_FIXED) == JOINT_FLEXIBLE:
        return float(m.get("Kw", 1.0)), "Kw"
    return float(m.get("Kf", 1.0)), "Kf"


def _common(m):
    """The parts of the two formulas that do not depend on length, or a
    string saying which input stops the calculation."""
    sec = m.get("section")
    if not sec:
        return ("No spline section is chosen, so there is nothing to "
                "calculate. Pick one from the Spline list on the Design "
                "tab.")
    hst = contact_height(sec, m.get("s", CHAMFER_DEFAULT))
    if hst is None:
        return ("The chamfer %g mm takes the whole %g mm groove height, "
                "so there is no flank left to bear on."
                % (m.get("s", CHAMFER_DEFAULT), groove_height(sec)))
    ds = middle_diameter(sec)
    n = sec[0]
    k_life, k_name = life_factor(m)
    if not k_life:
        return "The %s life factor is zero, so nothing can bear load." % k_name
    k_m = km(n)
    if m.get("Km"):
        k_m = float(m["Km"])
    if not k_m:
        return "The load distribution factor is zero."
    return (ds, hst, n, k_life, k_name, k_m)


def min_length(m):
    """L_min [mm] - the shortest spline that carries the torque at the
    desired safety.

        L_min = T 10^3 Ka Sv / (d_s p_Dmin (h_st / 2) N Km K)

    with K the joint's life factor. Returns (L_min, p_Dmin, which) where
    `which` names the material that set p_Dmin, or a string on refusal.

    p_Dmin is the page's "allowable pressure on supporting surface of
    shaft or groove" - the lower of the two allowables, the dialog's
    "material with the least quality".
    """
    got = _common(m)
    if isinstance(got, str):
        return got
    ds, hst, n, k_life, _k_name, k_m = got
    p_s = m.get("pD_shaft") or 0.0
    p_h = m.get("pD_hub") or 0.0
    if p_s <= 0 and p_h <= 0:
        return ("Neither the shaft nor the hub has an allowable pressure, "
                "so there is nothing to design the length against.")
    if p_s <= 0:
        p_d, which = p_h, "hub"
    elif p_h <= 0:
        p_d, which = p_s, "shaft"
    elif p_s <= p_h:
        p_d, which = p_s, "shaft"
    else:
        p_d, which = p_h, "hub"
    t_nmm = float(m.get("torque", 0.0)) * 1.0e3
    denom = ds * p_d * (hst / 2.0) * n * k_m * k_life
    if denom <= 0:
        return "The length formula has a zero in its denominator."
    return (t_nmm * m.get("Ka", 1.0) * m.get("Sv", 1.5) / denom,
            p_d, which)


def pressure(m, lf):
    """p_min [MPa] - the pressure on the groove flanks at active length
    lf.

        p_min = T 10^3 Ka / (d_s l_f (h_st / 2) N Km K)

    One pressure, checked against both allowables: a straight-sided
    spline has only two parts, and the same flank bears on both.
    """
    got = _common(m)
    if isinstance(got, str):
        return got
    ds, hst, n, k_life, _k_name, k_m = got
    if lf <= 0:
        return "The active spline length is zero, so nothing bears load."
    t_nmm = float(m.get("torque", 0.0)) * 1.0e3
    denom = ds * float(lf) * (hst / 2.0) * n * k_m * k_life
    if denom <= 0:
        return "The pressure formula has a zero in its denominator."
    return t_nmm * m.get("Ka", 1.0) / denom


def active_length(m):
    """l_f [mm] - the spline length less whatever does not bear.

    Inventor's Design tab carries the spline length and its method uses
    an "active key length". They are the same number unless a run-out or
    an undercut keeps part of the spline out of contact, which is what
    `runout` is for. It defaults to zero, so the two agree until the user
    says otherwise.
    """
    return float(m.get("l", 0.0)) - float(m.get("runout", 0.0))


# --------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------

def allowables(m):
    """(p_shaft, p_hub, tau_shaft) as the model holds them."""
    return (m.get("pD_shaft") or 0.0,
            m.get("pD_hub") or 0.0,
            m.get("tauA_shaft") or 0.0)


# --------------------------------------------------------------------------
# Defaults
# --------------------------------------------------------------------------

def defaults():
    """A joint that opens passing.

    A 42 mm shaft on the ISO 14 medium series at 32 mm of length carries
    its 250 Nm with a safety above the 1.5 asked for. A generator that
    opens red teaches nothing about which control to move, so the opening
    state is a working design and not a broken one.
    """
    sec = section(STD_ISO14_MEDIUM, "8 x 42 x 48")
    return {
        "std": STD_ISO14_MEDIUM,
        "designation": "8 x 42 x 48",
        "section": sec,
        "sae_count": 6,
        "sae_fit": SAE_PERMANENT,
        "sae_major": 48.0,
        "l": 32.0,
        "runout": 0.0,
        "s": CHAMFER_DEFAULT,
        "dh": 0.0,

        "calc": CALC_CHECK,
        "load": LOAD_PS_T,
        "power": 30.0,
        "speed": 1150.0,
        "torque": 249.1,

        "joint": JOINT_FIXED,
        "Sv": 1.5,
        "Ka": 1.0,
        "drive": KA_DRIVES[0],
        "driven": KA_LOADS[0],
        "cycles": 1.0e6,
        "direction": KF_DIRECTIONS[0],
        "Kf": kf(1.0e6, KF_DIRECTIONS[0]),
        "revs": 1.0,
        "Kw": kw(1.0),
        "Km": KM_DEFAULT,

        "mat_shaft": "Quenched alloy steel 42CrMo4",
        "mat_hub": "Structural steel E335 (St 60)",
        "pD_shaft": None,
        "pD_hub": None,
        "tauA_shaft": None,

        "shaft_source": NEW_GROOVE,
        "gen_shaft": True,
        "gen_hub": True,
    }


RESULT_ROWS = (
    ("dmin", "Min. Shaft Diameter", "d_min", "mm"),
    ("lmin", "Min. Spline Length", "L_min", "mm"),
    ("lf", "Active Length", "l_f", "mm"),
    ("p", "Calculated Pressure", "p_min", "MPa"),
    ("s_shaft", "Shaft Safety", "S_s", "-"),
    ("s_hub", "Hub Safety", "S_h", "-"),
)

EXTRA_ROWS = (
    ("ds", "Middle Diameter", "d_s", "mm"),
    ("h", "Groove Height", "h", "mm"),
    ("hst", "Contact Height", "h_st", "mm"),
    ("n", "Number of Grooves", "N", "-"),
    ("klife", "Life Factor", "K", "-"),
    ("pd", "Governing Allowable", "p_Dmin", "MPa"),
    ("fill", "Circumferential Fill", "N B / pi d", "-"),
)


def check(m):
    """Run the method over the model and return
    {"rows": {...}, "msgs": [...], "ok": bool}.

    `rows` holds only the values that really came out. A row with no
    value is left out, never written as zero: a zero safety and an
    uncalculated safety are different statements and the Results pane
    must not conflate them.

    "ok" is False whenever anything failed. "fatal" separates the two
    reasons it can be False. A fatal refusal means the model does not
    describe a spline at all - no section, a bore as wide as the shaft,
    a chamfer that has eaten the flank - and there is nothing to build.
    A non-fatal failure means the spline is real and does not carry the
    load, which the generator shows in red and still lets you insert.
    Collapsing the two would either block a legitimate insert or build a
    solid from numbers that were never computed.
    """
    rows = {}
    msgs = []
    ok = True

    sec = m.get("section")
    if not sec:
        return {"rows": rows,
                "msgs": ["No spline section is chosen, so there is nothing "
                         "to calculate. Pick one from the Spline list on "
                         "the Design tab."], "ok": False, "fatal": True}

    n, d_in, d_out, b = sec
    rows["n"] = float(n)
    rows["ds"] = middle_diameter(sec)
    rows["h"] = groove_height(sec)
    fr = fill_ratio(sec)
    if fr is not None:
        rows["fill"] = fr

    s = m.get("s", CHAMFER_DEFAULT)
    hst = contact_height(sec, s)
    if hst is None:
        msgs.append("The chamfer %g mm takes the whole %g mm groove "
                    "height, so there is no flank left to bear on. "
                    "Lower the chamfer or choose a deeper section."
                    % (s, rows["h"]))
        return {"rows": rows, "msgs": msgs, "ok": False, "fatal": True}
    rows["hst"] = hst

    k_life, k_name = life_factor(m)
    if k_life:
        rows["klife"] = k_life

    bore = float(m.get("dh") or 0.0)
    if bore >= d_in:
        msgs.append("The %g mm bore is as wide as the %g mm spline inner "
                    "diameter, so there would be no shaft left between "
                    "them." % (bore, d_in))
        return {"rows": rows, "msgs": msgs, "ok": False, "fatal": True}

    tau = m.get("tauA_shaft") or 0.0
    if tau > 0 and k_life:
        dmin = min_shaft_diameter(m.get("torque", 0.0), m.get("Ka", 1.0),
                                  m.get("Sv", 1.5), tau, k_life, bore)
        if dmin is not None:
            rows["dmin"] = dmin
            if dmin > d_in + 1e-9:
                ok = False
                msgs.append(
                    "The shaft needs to be %.4g mm across in torsion and "
                    "the %s section leaves only %.4g mm under the "
                    "grooves. Move up a size, or raise the allowable "
                    "shear stress if the shaft material carries it."
                    % (dmin, designation(sec), d_in))
            if bore > 0:
                exact = hollow_exact(m.get("torque", 0.0), m.get("Ka", 1.0),
                                     m.get("Sv", 1.5), tau, k_life, bore)
                msgs.append(
                    "The %g mm bore puts a floor of 1.5 x %g = %.4g mm "
                    "under the minimum diameter, which is the published "
                    "rule. Solving the tube in torsion instead asks for "
                    "%.4g mm." % (bore, bore, 1.5 * bore,
                                  exact if exact else float("nan")))
    else:
        msgs.append("No allowable shear stress is set for the shaft, so "
                    "the minimum shaft diameter is not calculated.")

    got = min_length(m)
    if isinstance(got, str):
        msgs.append(got)
        ok = False
    else:
        lmin, p_d, which = got
        rows["lmin"] = lmin
        rows["pd"] = p_d
        msgs.append("The allowable pressure is set by the %s at %.4g MPa, "
                    "the lower of the two." % (which, p_d))

    lf = active_length(m)
    if lf > 0:
        rows["lf"] = lf
    p = pressure(m, lf)
    if isinstance(p, str):
        msgs.append(p)
        ok = False
    else:
        rows["p"] = p
        p_s, p_h, _t = allowables(m)
        want = m.get("Sv", 1.5)
        for key, allow, label in (("s_shaft", p_s, "shaft"),
                                  ("s_hub", p_h, "hub")):
            if allow and allow > 0:
                safety = allow / p
                rows[key] = safety
                if safety < want - 1e-12:
                    ok = False
                    msgs.append(
                        "The %s is at %.4g MPa against %.4g MPa allowable, "
                        "a safety of %.4g where %.4g was asked for. "
                        "Lengthen the spline to %.4g mm, or choose a "
                        "stronger %s."
                        % (label, p, allow, safety, want,
                           lf * want / safety if safety > 0 else 0.0,
                           label))

    if "lmin" in rows and lf > 0 and lf + 1e-9 < rows["lmin"]:
        ok = False
        msgs.append("The %.4g mm of active length is short of the %.4g mm "
                    "the torque needs." % (lf, rows["lmin"]))

    if m.get("joint") == JOINT_FLEXIBLE:
        msgs.append("A flexible joint slides under load, so the method "
                    "reads the wear-life factor Kw = %.4g off the "
                    "revolutions, not the fatigue factor Kf."
                    % (k_life or 0.0))

    return {"rows": rows, "msgs": msgs, "ok": ok, "fatal": False}


# --------------------------------------------------------------------------
# The two design modes
# --------------------------------------------------------------------------

def design_length(m):
    """Length Design: the shortest length that carries the load.

    Returns (length, message) or (None, why). The length is the one the
    method asks for, rounded up to the next whole millimetre - a spline
    is cut to a drawing dimension, not to 58.9372 mm.
    """
    got = min_length(m)
    if isinstance(got, str):
        return None, got
    lmin, _p_d, which = got
    want = math.ceil(lmin - 1e-9)
    return want, ("%.4g mm is the shortest spline that carries %.4g Nm at "
                  "a safety of %.4g against the %s; rounded up to %d mm."
                  % (lmin, m.get("torque", 0.0), m.get("Sv", 1.5),
                     which, want))


def design_section(m):
    """Diameter Design: the smallest section in the chosen standard that
    passes at the length already entered.

    Returns (section, message) or (None, why). It walks the standard's
    own size list in order and stops at the first row that passes the
    whole check, so the answer is always a spline that can be ordered.
    """
    rows = table(m.get("std"))
    if not rows:
        return None, ("%s sizes follow from the major diameter you type, "
                      "so there is no size list to search. Use Length "
                      "Design, or move to a table standard."
                      % m.get("std"))
    lf = active_length(m)
    if lf <= 0:
        return None, ("Diameter Design works at the length you have "
                      "entered, and that length is zero.")
    tried = 0
    for row in rows:
        tried += 1
        trial = dict(m)
        trial["section"] = row
        trial["designation"] = designation(row)
        res = check(trial)
        if res["ok"]:
            return row, ("%s is the smallest %s section that carries "
                         "%.4g Nm over %.4g mm at a safety of %.4g; %d "
                         "smaller one%s did not."
                         % (designation(row), m.get("std"),
                            m.get("torque", 0.0), lf,
                            m.get("Sv", 1.5), tried - 1,
                            "" if tried == 2 else "s"))
    return None, ("No section in %s carries %.4g Nm over %.4g mm at a "
                  "safety of %.4g - all %d were tried. Lengthen the "
                  "spline, lower the safety, or use a stronger hub."
                  % (m.get("std"), m.get("torque", 0.0), lf,
                     m.get("Sv", 1.5), tried))
