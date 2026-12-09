"""V-belt drives: trajectory, factors and strength. Pure math - no FreeCAD.

Where the line is drawn
-----------------------
Same discipline as the bearing module: every number says which side it
came from.

  COMPUTED from the published equations
    The whole belt trajectory. Given any number of pulleys at any
    positions, with any of them wrapped from inside or outside, this
    module solves the taut closed belt: every tangent run, every wrap
    angle, the belt length, and the position a sliding pulley must take
    to make the length come out at a standard value. Also the arc of
    contact, the correction factors c1/c4/c5, the belt speed, the flex
    frequency, the force system (F1, F2, Fp, Fc) through the capstan
    relation with the V-groove wedge, the drive exploitation factor, the
    slip, the driven speeds and the efficiency.

  TABULATED because the source's answer IS a table
    c4 against the number of belts and c5 against the number of pulleys,
    both exactly as Autodesk publishes them, linearly interpolated as
    Autodesk says to; and the belt slip against the exploitation factor,
    read off the published curve (see SLIP_NOTE - it was measured off the
    curve, not remembered, and the reading error is stated).

  CATALOGUE values that belong to a real belt from a real maker
    The section dimensions (DIN 2215 / ISO 4184 classical, DIN 7753 /
    ISO 4184 narrow, and the ANSI wedge sections), 724 standard datum
    lengths, the service factor tables and the length factor c3 - all
    transcribed from a maker's published tables. Autodesk keeps the
    same things in XML files per belt and says of them: "The base power
    formulas and factors are defined according to standard
    recommendations and they may differ from real manufacturer data."
    That is true here too: these are one maker's figures, close to the
    standard, and not a substitute for the catalogue you will buy from.

  FITTED, and the fit is reported
    The base power rating. It is not stored as a table but as the ISO
    5292 closed form with four coefficients per section, fitted to
    14106 published values across 21 sections. Worst disagreement
    anywhere: 0.006 kW, against tables printed to 0.01 kW. See
    PRB_NOTE. What is still NOT carried is belt mass per metre, so the
    centrifugal tension takes it as an argument rather than guessing.

What is checked against what
----------------------------
The general trajectory solver and the two-pulley closed form share no
code, and the closed form is the one already in the workbench. They agree
to 5e-13 mm. Separately, every layout the solver produces must turn
through exactly 2 pi, because a closed curve does - that check does not
care how many pulleys there are or which way they are wrapped, which is
why it catches the sign errors that a two-pulley check cannot.

Autodesk's own belt length formula,

    Ld = 2 C sin(b/2) + (pi/2)(Dd1 + Dd2) + (pi/180)(90 - b/2)(Dd2 - Dd1)

with b = 2 arccos((Dd2 - Dd1)/(2C)), looks nothing like the exact
open-belt length, and IS it: substituting g = 90 - b/2 turns the first
term into 2 C cos g and the last into 2 g (R2 - R1). So Inventor uses the
exact length, not the series expansion, and this module asserts the two
forms equal rather than taking either on trust.
"""

import math

# ------------------------------------------------------------- trajectory
#
# A belt is a closed taut loop round a set of circles. The standard way to
# get this wrong is to treat it as a two-pulley problem repeated, which
# silently assumes every pulley is wrapped the same way and breaks the
# moment there is an idler on the outside of the run.
#
# Do it properly with SIGNED radii. Let the belt run round pulley i in
# direction sigma_i (+1 anticlockwise, -1 clockwise). On a straight run
# with unit direction u and left normal n, the centre of a pulley the belt
# turns anticlockwise around lies one radius to the LEFT of the run, and
# one radius to the RIGHT if it turns clockwise. So for the run from i to
# j, both tangent points lie on one line exactly when
#
#     (c_j - c_i) . n = sigma_j r_j - sigma_i r_i
#
# Writing d = c_j - c_i, L = |d|, D = sigma_j r_j - sigma_i r_i and
# phi = atan2(d), this is L sin(phi - theta) = D, and the run length is
# L cos(phi - theta). Taking the root with cos >= 0 picks the run that
# travels from i towards j, so
#
#     theta = phi - asin(D / L),   run length = sqrt(L^2 - D^2)
#
# One expression, all four tangent cases, no branching on which pulley is
# bigger and no special case for an outside idler: the signs do it.

CW = -1.0
CCW = 1.0


def belt_path(pulleys):
    """Solve the taut closed belt over any number of pulleys.

    pulleys is a sequence of (x, y, r, sigma) in belt-plane coordinates,
    in the order the belt visits them; sigma is CCW or CW.

    Returns a dict with the belt length, the wrap angle on each pulley,
    the length of each straight run, and the direction of each run, or
    None if the layout is impossible (one pulley reaches inside another
    by more than the belt can bridge).
    """
    n = len(pulleys)
    if n < 2:
        return None
    th = []
    runs = []
    for i in range(n):
        xi, yi, ri, si = pulleys[i]
        xj, yj, rj, sj = pulleys[(i + 1) % n]
        dx, dy = xj - xi, yj - yi
        L = math.hypot(dx, dy)
        D = sj * rj - si * ri
        if L <= abs(D):
            return None
        th.append(math.atan2(dy, dx) - math.asin(D / L))
        runs.append(math.sqrt(L * L - D * D))
    wrap = []
    for j in range(n):
        a = th[(j - 1) % n]
        b = th[j]
        wrap.append(((b - a) if pulleys[j][3] > 0 else (a - b))
                    % (2.0 * math.pi))
    arc = [p[2] * w for p, w in zip(pulleys, wrap)]
    return {"length": sum(runs) + sum(arc),
            "wrap": wrap,
            "runs": runs,
            "arcs": arc,
            "dirs": th}


def total_turning(pulleys, wrap):
    """The signed turning of the closed belt, which must be 2 pi.

    This is the check that does not care about the layout. A closed plane
    curve that does not cross itself turns through exactly one revolution,
    so sum(sigma_j * wrap_j) = 2 pi for every valid belt, whatever the
    number of pulleys and whichever side each is wrapped from. A sign
    error anywhere in the solver moves this off 2 pi, and a two-pulley
    test will not notice.
    """
    return sum(p[3] * w for p, w in zip(pulleys, wrap))


# ------------------------------------------------- the two-pulley closed form
#
# Kept as a separate construction on purpose: it is what the solver above
# is checked against, so it must not call it.

def arc_of_contact(Dd1, Dd2, C):
    """Arc of contact on the SMALL pulley, in degrees.

        beta = 2 arccos((Dd2 - Dd1) / (2 C))

    which is Autodesk's own form. Equal pulleys give arccos(0) = 90, so
    beta = 180 exactly - the formula carries its own reference condition.
    """
    if C <= 0.0:
        return None
    q = (Dd2 - Dd1) / (2.0 * C)
    if q <= -1.0 or q >= 1.0:
        return None
    return math.degrees(2.0 * math.acos(q))


def datum_length(Dd1, Dd2, C):
    """Belt datum length over two pulleys, by Autodesk's published form.

        Ld = 2 C sin(b/2) + (pi/2)(Dd1 + Dd2)
             + (pi/180)(90 - b/2)(Dd2 - Dd1)

    This is the exact open-belt length wearing a disguise, not the series
    approximation - see the module docstring, and validate.py asserts it.
    """
    b = arc_of_contact(Dd1, Dd2, C)
    if b is None:
        return None
    return (2.0 * C * math.sin(math.radians(b / 2.0))
            + math.pi / 2.0 * (Dd1 + Dd2)
            + math.pi / 180.0 * (90.0 - b / 2.0) * (Dd2 - Dd1))


def exact_length(Dd1, Dd2, C):
    """The same length written the way a geometer writes it: two tangents
    plus two arcs. Here so the two forms can be compared; if they ever
    disagree, one of them has been edited."""
    R, r = Dd2 / 2.0, Dd1 / 2.0
    if C <= abs(R - r):
        return None
    g = math.asin((R - r) / C)
    return (2.0 * C * math.cos(g) + (math.pi + 2.0 * g) * R
            + (math.pi - 2.0 * g) * r)


def centre_distance(Dd1, Dd2, Ld, tol=1e-10, iters=200):
    """The centre distance that gives datum length Ld, by bisection.

    Ld rises strictly with C, so bisection cannot pick the wrong root and
    needs no derivative. Returns None if Ld is shorter than the belt that
    fits with the pulleys touching.
    """
    lo = (Dd1 + Dd2) / 2.0 * 1.0000001
    L_lo = datum_length(Dd1, Dd2, lo)
    if L_lo is None or Ld <= L_lo:
        return None
    hi = max(lo * 2.0, Ld)
    for _ in range(100):
        if datum_length(Dd1, Dd2, hi) >= Ld:
            break
        hi *= 2.0
    else:
        return None
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        if datum_length(Dd1, Dd2, mid) < Ld:
            lo = mid
        else:
            hi = mid
        if hi - lo < tol:
            break
    return 0.5 * (lo + hi)


C_MIN_FACTOR = 0.7
C_MAX_FACTOR = 2.0
C_RANGE_NOTE = ("The recommended centre distance for a new drive is "
                "0.7 (Dd1 + Dd2) <= C <= 2 (Dd1 + Dd2). Below it the "
                "small pulley loses wrap and the belt flexes too often; "
                "above it the slack side whips. Both ends are guidance, "
                "not a limit - a drive outside them is reported, not "
                "refused.")


def centre_range(Dd1, Dd2):
    """(low, high) of the recommended centre distance, in the same units
    as the diameters."""
    s = Dd1 + Dd2
    return C_MIN_FACTOR * s, C_MAX_FACTOR * s


# ------------------------------------------------------ sliding pulley
#
# Autodesk: "The calculation uses iteration solution to find appropriate
# sliding pulley position what is closest to desired (or current) sliding
# pulley position." That is what this does: the pulley runs along a fixed
# unit vector, the belt length rises monotonically with how far out it
# goes, and the position wanted is the one that hits the standard length.

def slide_to_length(pulleys, idx, origin, direction, target,
                    lo=0.0, hi=None, tol=1e-9, iters=300):
    """Move pulley idx along `direction` from `origin` until the belt is
    `target` long. Returns (t, path) or None.

    t is the distance along the unit direction. The length is monotonic in
    t for a pulley being pushed away from the loop, so this bisects.
    """
    ux, uy = direction
    m = math.hypot(ux, uy)
    if m <= 0.0:
        return None
    ux, uy = ux / m, uy / m
    r, sg = pulleys[idx][2], pulleys[idx][3]

    def at(t):
        p = list(pulleys)
        p[idx] = (origin[0] + ux * t, origin[1] + uy * t, r, sg)
        return belt_path(p), p

    if hi is None:
        hi = max(1.0, target)
        for _ in range(100):
            res = at(hi)[0]
            if res is not None and res["length"] >= target:
                break
            hi *= 2.0
        else:
            return None
    lo_res = at(lo)[0]
    if lo_res is None or lo_res["length"] > target:
        return None
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        res = at(mid)[0]
        if res is None or res["length"] < target:
            lo = mid
        else:
            hi = mid
        if hi - lo < tol:
            break
    t = 0.5 * (lo + hi)
    res, p = at(t)
    return t, res, p


# -------------------------------------------------------- pulley diameters
#
# Autodesk's relations, verbatim. bw/Dw is the nominal (datum or effective)
# width and diameter, hw the nominal height above the datum line and a the
# pitch line offset. For a belt measured on effective (outside) diameters
# a is negative and hw is zero, which is what makes one set of formulas
# cover both measuring systems.

DATUM = "datum"
EFFECTIVE = "effective"


def groove_pulley_diameters(Dw, hw, a):
    """(De, Dp, Dd) for a grooved pulley of nominal diameter Dw."""
    return Dw + 2.0 * hw, Dw + 2.0 * a, Dw


def flat_pulley_diameters(D, h, hw, a, clockwise=True):
    """(De, Dp, Dd) for a flat pulley of diameter D under a belt of
    height h.

    The two cases are not a convention: a flat pulley inside the loop
    rides on the belt's inner face and one outside rides on its back, so
    the belt's thickness sits on opposite sides of the contact and the
    datum line moves with it.
    """
    if clockwise:
        return D + 2.0 * h, D + 2.0 * (h - hw + a), D + 2.0 * (h - hw)
    return D, D + 2.0 * (hw - a), D + 2.0 * hw


# ---------------------------------------------------------------- factors

def c1_arc_of_contact(beta_deg):
    """Arc of contact correction factor.

        c1 = 5/4 (1 - 5^(-beta/180))

    At beta = 180 this is 1.25 (1 - 1/5) = 1 exactly, so the formula
    states its own reference condition instead of relying on a table
    being normalised. Below 180 it falls away; the power a belt can carry
    goes with the wrap it has.
    """
    if beta_deg is None or beta_deg <= 0.0:
        return None
    return 1.25 * (1.0 - 5.0 ** (-beta_deg / 180.0))


# Autodesk publishes these two as tables with linear interpolation
# between the listed points, so that is exactly how they are stored and
# exactly how they are read. The trailing 999 and 100 rows are in the
# source: they hold the factor flat above the last real entry rather than
# letting an extrapolation run off.
C4_TABLE = ((1.0, 1.00), (3.0, 0.95), (6.0, 0.90), (999.0, 0.85))
C5_TABLE = ((2.0, 1.00), (3.0, 0.91), (4.0, 0.86), (5.0, 0.81),
            (6.0, 0.78), (7.0, 0.76), (8.0, 0.75), (100.0, 0.70))


def _interp(table, x):
    if x <= table[0][0]:
        return table[0][1]
    if x >= table[-1][0]:
        return table[-1][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x0 <= x <= x1:
            if x1 == x0:
                return y0
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return table[-1][1]


def c4_number_of_belts(z):
    """Correction for uneven load sharing between belts. Several belts
    are never the same length to the micron and the shafts bend, so the
    set carries less than z times what one belt carries."""
    return _interp(C4_TABLE, float(z))


def c5_number_of_pulleys(k):
    """Correction for the number of pulleys. Every extra pulley is
    another bending cycle per revolution of the belt, and an idler that
    bends it backwards costs more than one that does not."""
    return _interp(C5_TABLE, float(k))


IDLER_NOTE = ("Avoid an idler where the layout allows it. An idler "
              "inside the loop should be at least as large as the "
              "smallest power-transmitting pulley; one outside the loop "
              "bends the belt the wrong way and should be at least 50 % "
              "larger than it.")


# ------------------------------------------------------------- belt slip
#
# Autodesk defines slip by a built-in table against the drive
# exploitation factor phi = Fp/(F1 + F2) and publishes it as a curve.
# The numbers below were MEASURED off that curve - the published image was
# read pixel by pixel and resampled - not remembered. The reading error
# is the chart's own resolution, stated in SLIP_NOTE, and it is larger
# than the difference it makes to anything downstream.

SLIP_TABLE = ((0.00, 0.0000), (0.05, 0.00062), (0.10, 0.00132),
              (0.15, 0.00186), (0.20, 0.00251), (0.25, 0.00310),
              (0.30, 0.00383), (0.35, 0.00434), (0.40, 0.00502),
              (0.45, 0.00655), (0.50, 0.00796), (0.55, 0.01498),
              (0.60, 0.02383), (0.65, 0.05445))

PHI_RUNAWAY = 0.652

# Read backwards through the capstan relation, phi_max = (k-1)/(k+1),
# the runaway point names the effective friction coefficient the curve
# was drawn for. Inverting it and putting it back is a round trip and
# proves nothing; what is worth knowing is the VALUE it lands on, which
# is 0.496 at 180 degrees of wrap. For a 38 degree groove that is a bare
# coefficient of 0.496 sin(19) = 0.161, rubber on cast iron, which is a
# sensible design figure. So the chart is consistent with the mechanics
# rather than derived from it, and validate.py says exactly that rather
# than dressing the round trip up as a check.
PHI_RUNAWAY_F_EFF = (math.log((1.0 + PHI_RUNAWAY) / (1.0 - PHI_RUNAWAY))
                     / math.pi)

SLIP_NOTE = (
    "Belt slip comes from the published curve of slip against the drive "
    "exploitation factor phi = Fp/(F1+F2). The curve was measured off "
    "the source image rather than recalled: one pixel of it is 0.002 in "
    "phi and 0.025 percent in slip, so the table below phi = 0.5 is good "
    "to about 0.03 percent absolute, and the knee above 0.6 to rather "
    "less, because there the curve is nearly vertical and a pixel is "
    "worth a lot. Usual working slip is 1 to 2 percent. The curve runs "
    "away at phi = " + ("%.3f" % PHI_RUNAWAY) + ", and that number is "
    "not arbitrary: it is the capstan limit, phi_max = (k-1)/(k+1) with "
    "k the tension ratio at the point of slipping, so the curve implies "
    "an effective friction coefficient of "
    + ("%.3f" % PHI_RUNAWAY_F_EFF) + " at 180 degrees of wrap.")


def slip(phi):
    """Belt slip as a fraction, from the exploitation factor."""
    if phi is None or phi <= 0.0:
        return 0.0
    if phi >= PHI_RUNAWAY:
        return None             # past the capstan limit: the belt slips
    return _interp(SLIP_TABLE, phi)


def exploitation(Fp, F1, F2):
    """phi = Fp / (F1 + F2), what the drive is using of what it has."""
    s = F1 + F2
    if s <= 0.0:
        return None
    return Fp / s


def phi_limit(f, beta_deg, wrap_rad):
    """The exploitation factor at the point of slipping, from the capstan
    relation with the V-groove wedge:

        k = exp(f * wrap / sin(beta/2)),  phi_max = (k - 1)/(k + 1)

    This is the independent construction behind the runaway in the slip
    curve, and it is why a V-belt beats a flat one: the wedge divides the
    friction coefficient by sin(beta/2), which for a 38 degree groove is
    a factor of three.
    """
    sb = math.sin(math.radians(beta_deg) / 2.0)
    if sb <= 0.0:
        return None
    k = math.exp(f * wrap_rad / sb)
    return (k - 1.0) / (k + 1.0)


# -------------------------------------------------------------- mechanics

def belt_speed(Dd, n):
    """Belt speed in m/s from a datum diameter in mm and rev/min."""
    return math.pi * (Dd / 1000.0) * (n / 60.0)


def flex_frequency(v, Ld, k):
    """Belt flex frequency in Hz: the belt passes k pulleys per lap, and
    it does v/Ld laps a second. v in m/s, Ld in mm."""
    if Ld <= 0.0:
        return None
    return k * v / (Ld / 1000.0)


def tensions(P, v, wrap_rad, f, beta_deg, mprime, k1=1.0):
    """(F1, F2, Fp, Fc, ratio) for a V-belt at the point of slipping.

    Fp = P/v is the effective pull, the only part of the tension that does
    any work. Fc = m' v^2 is carried by the belt and does none, which is
    why a drive can be limited by its speed rather than its load.
    """
    if v <= 0.0:
        return None
    Fc = mprime * v * v
    sb = math.sin(math.radians(beta_deg) / 2.0)
    if sb <= 0.0:
        return None
    k = math.exp(f * wrap_rad / sb)
    if k <= 1.0:
        return None
    Fp = P / v
    F2 = Fp / (k - 1.0) + Fc
    F1 = F2 + Fp
    if k1 and k1 != 1.0:
        F1 *= k1
        F2 *= k1
    return F1, F2, Fp, Fc, k


def driven_speed(n1, i, s):
    """n_i = n1 / i * (1 - s) - Autodesk's relation. The slip is taken at
    the driver, so every driven pulley sees the same one."""
    if i == 0.0:
        return None
    return n1 / i * (1.0 - s)


def efficiency(eta_t, s):
    """eta = eta_t (1 - s). The torque factor and the slip are separate
    losses and multiply; Autodesk keeps them apart for the same reason,
    because only one of them is the user's to judge."""
    return eta_t * (1.0 - s)


# --------------------------------------------------------------- sections
#
# This is the part of a V-belt calculation that no formula supplies.
#
# Autodesk keeps it in an XML file per belt type and says of it: "The base
# power formulas and factors are defined according to standard
# recommendations and they may differ from real manufacturer data." So
# even there it is catalogue data wearing a standard's name.
#
# What belongs in each row:
#   bw  nominal (datum) width, mm          h   belt height, mm
#   a   pitch line offset, mm              hw  nominal height, mm
#   b   top width, mm                      alpha  belt flank angle, deg
#   mprime  mass per metre, kg/m           Dd_min  smallest pulley, mm
#   lengths  the standard datum length series, mm
#   PRB  the base power rating, a function of (n, Dp, i)
#   c3   the length factor against datum length
#
# Every one of those is None here, and the check below refuses to produce
# a power rating without them rather than inventing one. That is the same
# rule the bearing module applies to C and C0, for the same reason: a
# number with no source behind it is worse than a blank, because a blank
# gets filled in.

SECTION_FIELDS = ("family", "cogged", "base", "system", "bo", "bd", "h",
                  "hd", "dd_min", "v_max", "PRB", "PRB_offset", "C5",
                  "lengths")

SECTIONS = {
    "Z": {
        "family": "classical", "cogged": False, "base": "Z",
        "system": "datum",
        "bo": 10.0, "bd": 8.5, "h": 6.0, "hd": 2.500,
        "dd_min": 45, "v_max": 30,
        "PRB": (2.02973850e-02, -4.27339017e-04, -3.72772294e-09, -3.54007858e-03),
        "PRB_offset": 0.0, "PRB_cells": 690, "PRB_maxerr": 0.0052,
        "PRB_dia": [45, 50, 56, 63, 71, 75, 80, 90, 100, 112],
        "PRB_n": (100, 8400),
        "C5": (4.036580e-06, 2.621280e-05, 3.733373e-05, 4.591760e-05),
        "lengths": (
            537, 552, 582, 607, 632, 652, 682, 707, 732, 752, 787, 812,
            842, 862, 887, 912, 937, 962, 987, 1012, 1038, 1063, 1082,
            1112, 1142, 1162, 1187, 1216, 1247, 1272, 1292
        ),
    },
    "A": {
        "family": "classical", "cogged": False, "base": "A",
        "system": "datum",
        "bo": 13.0, "bd": 11.0, "h": 8.0, "hd": 3.300,
        "dd_min": 71, "v_max": 30,
        "PRB": (5.07816760e-02, -1.96749401e-03, -1.43315973e-08, -7.52842169e-03),
        "PRB_offset": 0.0, "PRB_cells": 874, "PRB_maxerr": 0.0052,
        "PRB_dia": [71, 75, 80, 90, 95, 100, 106, 112, 118, 125, 132, 140, 150, 160, 180],
        "PRB_n": (100, 6000),
        "C5": (1.862661e-05, 1.209608e-04, 1.716883e-04, 2.111053e-04),
        "lengths": (
            538, 565, 590, 615, 640, 660, 690, 716, 740, 760, 797, 817,
            843, 868, 894, 919, 944, 970, 995, 1020, 1046, 1071, 1090,
            1130, 1150, 1173, 1198, 1230, 1250, 1280, 1300, 1330, 1350,
            1380, 1405, 1430, 1452, 1480, 1505, 1530, 1555, 1580, 1605,
            1630, 1655, 1680, 1706, 1730, 1755, 1780, 1805, 1830, 1855,
            1884, 1910, 1930, 1960, 1986, 2010, 2030, 2062, 2090, 2113,
            2140, 2164, 2190, 2210, 2240, 2270, 2290, 2316, 2340, 2367,
            2390, 2418, 2443, 2468, 2494, 2530, 2545, 2570, 2621, 2697,
            2773, 2830, 2875, 2951, 3030, 3078, 3130, 3205, 3280, 3330,
            3455, 3580, 3840, 4094, 4348, 4602
        ),
    },
    "B": {
        "family": "classical", "cogged": False, "base": "B",
        "system": "datum",
        "bo": 17.0, "bd": 14.0, "h": 11.0, "hd": 4.200,
        "dd_min": 112, "v_max": 30,
        "PRB": (8.08274349e-02, -4.35487624e-03, -2.23608228e-08, -1.20802996e-02),
        "PRB_offset": 0.0, "PRB_cells": 664, "PRB_maxerr": 0.0051,
        "PRB_dia": [112, 125, 132, 140, 150, 160, 170, 180, 190, 200, 212, 224, 236, 250, 280],
        "PRB_n": (100, 5000),
        "C5": (4.138041e-05, 2.675704e-04, 3.799524e-04, 4.673751e-04),
        "lengths": (
            673, 703, 729, 753, 778, 805, 828, 856, 881, 908, 932, 958,
            983, 1008, 1034, 1059, 1083, 1103, 1133, 1163, 1193, 1218,
            1243, 1258, 1293, 1318, 1343, 1363, 1393, 1415, 1443, 1468,
            1493, 1518, 1543, 1568, 1593, 1618, 1643, 1668, 1693, 1718,
            1743, 1768, 1793, 1818, 1843, 1868, 1893, 1923, 1943, 1973,
            1993, 2024, 2043, 2075, 2103, 2126, 2143, 2177, 2203, 2243,
            2253, 2283, 2303, 2329, 2343, 2380, 2403, 2431, 2456, 2481,
            2508, 2543, 2558, 2583, 2643, 2710, 2743, 2793, 2843, 2888,
            2964, 3043, 3091, 3142, 3218, 3293, 3343, 3393, 3468, 3543,
            3593, 3718, 3853, 3980, 4108
        ),
    },
    "C": {
        "family": "classical", "cogged": False, "base": "C",
        "system": "datum",
        "bo": 22.0, "bd": 19.0, "h": 14.0, "hd": 5.700,
        "dd_min": 180, "v_max": 30,
        "PRB": (1.34550531e-01, -1.01959619e-02, -3.64504610e-08, -1.97701830e-02),
        "PRB_offset": 0.0, "PRB_cells": 683, "PRB_maxerr": 0.0051,
        "PRB_dia": [180, 200, 212, 224, 236, 250, 265, 280, 300, 315, 335, 355, 375, 400, 450],
        "PRB_n": (100, 3250),
        "C5": (9.716433e-05, 6.266933e-04, 8.896502e-04, 1.094162e-03),
        "lengths": (
            1052, 1127, 1202, 1272, 1322, 1347, 1372, 1402, 1427, 1452,
            1477, 1502, 1527, 1552, 1577, 1602, 1627, 1652, 1677, 1702,
            1727, 1752, 1777, 1802, 1827, 1852, 1881, 1906, 1932, 1952,
            1982, 2008, 2033, 2052, 2084, 2112, 2135, 2160, 2187, 2211,
            2236, 2262, 2292, 2313, 2338, 2363, 2389, 2412, 2440, 2465,
            2490, 2517, 2552, 2577, 2592, 2643, 2719, 2802, 2852, 2897,
            2973, 3052, 3102, 3152, 3227, 3302, 3352, 3402, 3552, 3602,
            3652, 3802, 3862, 3989, 4116, 4370, 4624, 4877, 5002, 5052,
            5132, 5386, 5652, 5894, 6148, 6402, 6652, 6910
        ),
    },
    "D": {
        "family": "classical", "cogged": False, "base": "D",
        "system": "datum",
        "bo": 32.0, "bd": 27.0, "h": 20.0, "hd": 8.100,
        "dd_min": 315, "v_max": 30,
        "PRB": (2.47415131e-01, -2.93640584e-02, -7.19777248e-08, -3.46990385e-02),
        "PRB_offset": 0.0, "PRB_cells": 783, "PRB_maxerr": 0.0052,
        "PRB_dia": [315, 355, 375, 400, 425, 450, 500, 560, 630, 670, 710, 750, 800, 900],
        "PRB_n": (100, 1450),
        "C5": (2.792380e-04, 1.805078e-03, 2.561926e-03, 3.150905e-03),
        "lengths": (
            2615, 2750, 2875, 3000, 3123, 3375, 3500, 3625, 3885, 4000,
            4135, 4275, 4395, 4645, 4900, 5155, 5405, 5675, 5925, 6171,
            6425, 6675, 6925, 7175, 7695, 7950, 8455, 9219
        ),
    },
    "E": {
        "family": "classical", "cogged": False, "base": "E",
        "system": "datum",
        "bo": 40.0, "bd": 32.0, "h": 25.0, "hd": 12.000,
        "dd_min": 450, "v_max": 30,
        "PRB": (3.18339414e-01, -4.96120362e-02, -9.73496937e-08, -4.59440538e-02),
        "PRB_offset": 0.0, "PRB_cells": 516, "PRB_maxerr": 0.0051,
        "PRB_dia": [450, 500, 560, 630, 670, 710, 750, 800, 850, 900, 950, 1000],
        "PRB_n": (100, 1450),
        "C5": (4.715173e-04, 3.049162e-03, 4.329240e-03, 5.323567e-03),
        "lengths": None,
    },
    "SPZ": {
        "family": "narrow", "cogged": False, "base": "SPZ",
        "system": "datum",
        "bo": 9.7, "bd": 8.5, "h": 8.0, "hd": 2.000,
        "dd_min": 63, "v_max": 40,
        "PRB": (4.36798169e-02, -1.50536055e-03, -9.95866606e-09, -5.21181603e-03),
        "PRB_offset": 0.0, "PRB_cells": 823, "PRB_maxerr": 0.0055,
        "PRB_dia": [63, 71, 80, 85, 90, 95, 100, 112, 125, 132, 140, 150, 160, 180, 200],
        "PRB_n": (100, 8400),
        "C5": (1.431975e-05, 9.250220e-05, 1.313270e-04, 1.615655e-04),
        "lengths": (
            487, 512, 562, 587, 612, 630, 637, 662, 670, 687, 710, 722,
            737, 750, 760, 762, 772, 787, 800, 812, 825, 837, 850, 862,
            875, 887, 900, 912, 925, 937, 950, 962, 1000, 1010, 1012,
            1024, 1037, 1047, 1060, 1077, 1080, 1087, 1100, 1112, 1120,
            1137, 1140, 1162, 1180, 1187, 1200, 1202, 1212, 1237, 1250,
            1262, 1270, 1287, 1300, 1312, 1320, 1337, 1340, 1362, 1387,
            1400, 1412, 1420, 1437, 1462, 1487, 1500, 1512, 1520, 1537,
            1562, 1587, 1600, 1612, 1637, 1662, 1687, 1700, 1737, 1762,
            1787, 1800, 1812, 1837, 1862, 1887, 1900, 1937, 1987, 2000,
            2030, 2037, 2087, 2120, 2137, 2160, 2187, 2200, 2240, 2280,
            2337, 2410, 2500, 2540, 2650, 2690, 2840, 3070, 3150, 3170,
            3200, 3250, 3350, 3450, 3550, 3660, 3750, 4000, 4500
        ),
    },
    "SPA": {
        "family": "narrow", "cogged": False, "base": "SPA",
        "system": "datum",
        "bo": 12.7, "bd": 11.0, "h": 10.0, "hd": 2.800,
        "dd_min": 90, "v_max": 40,
        "PRB": (7.29488007e-02, -3.50198083e-03, -1.68601374e-08, -8.59874208e-03),
        "PRB_offset": 0.0, "PRB_cells": 698, "PRB_maxerr": 0.0050,
        "PRB_dia": [90, 100, 112, 118, 125, 132, 140, 150, 160, 180, 200, 224, 250, 280, 315],
        "PRB_n": (100, 7000),
        "C5": (3.329966e-05, 2.152825e-04, 3.056599e-04, 3.756770e-04),
        "lengths": (
            732, 742, 757, 782, 800, 807, 832, 850, 857, 882, 900, 907,
            932, 950, 957, 967, 982, 1000, 1032, 1057, 1082, 1107, 1120,
            1132, 1157, 1182, 1207, 1232, 1250, 1257, 1272, 1282, 1300,
            1307, 1320, 1332, 1357, 1367, 1382, 1407, 1432, 1457, 1482,
            1500, 1507, 1532, 1557, 1582, 1600, 1607, 1632, 1657, 1682,
            1700, 1707, 1732, 1757, 1782, 1800, 1807, 1832, 1857, 1882,
            1900, 1907, 1932, 1957, 1982, 2000, 2032, 2057, 2082, 2120,
            2132, 2182, 2232, 2240, 2307, 2360, 2432, 2650, 2800, 3000,
            3082, 3132, 3150, 3382, 3482, 3500, 3550, 3650, 4300, 4500,
            4600, 4750, 4865, 5000
        ),
    },
    "SPB": {
        "family": "narrow", "cogged": False, "base": "SPB",
        "system": "datum",
        "bo": 16.3, "bd": 14.0, "h": 13.0, "hd": 3.500,
        "dd_min": 140, "v_max": 40,
        "PRB": (1.16556852e-01, -7.55475466e-03, -2.67647595e-08, -1.36638506e-02),
        "PRB_offset": 0.0, "PRB_cells": 492, "PRB_maxerr": 0.0053,
        "PRB_dia": [140, 150, 160, 180, 190, 200, 212, 224, 236, 250, 280, 315, 355, 375, 400],
        "PRB_n": (100, 5400),
        "C5": (7.176887e-05, 4.643671e-04, 6.591707e-04, 8.106887e-04),
        "lengths": (
            1250, 1320, 1340, 1400, 1410, 1500, 1510, 1590, 1600, 1690,
            1700, 1750, 1800, 1850, 1900, 1950, 2000, 2030, 2060, 2120,
            2150, 2180, 2240, 2280, 2310, 2360, 2410, 2425, 2500, 2530,
            2650, 2680, 2800, 2840, 3000, 3070, 3150, 3170, 3175, 3200,
            3238, 3250, 3280, 3328, 3340, 3350, 3400, 3412, 3425, 3450,
            3500, 3550, 3650, 3675, 3700, 3750, 3770, 3800, 3850, 3870,
            3875, 4000, 4060, 4100, 4120, 4250, 4260, 4296, 4310, 4318,
            4370, 4500, 4560, 4600, 4620, 4720, 4750, 4820, 4870, 5000,
            5070, 5300, 5380, 5500, 5600, 5680, 5800, 5990, 6000, 6300,
            6340, 6700, 6720, 7100, 7500, 8000, 8500, 9000
        ),
    },
    "SPC": {
        "family": "narrow", "cogged": False, "base": "SPC",
        "system": "datum",
        "bo": 22.0, "bd": 19.0, "h": 18.0, "hd": 4.800,
        "dd_min": 224, "v_max": 40,
        "PRB": (2.15056022e-01, -2.08681295e-02, -5.07101483e-08, -2.45400682e-02),
        "PRB_offset": 0.0, "PRB_cells": 512, "PRB_maxerr": 0.0060,
        "PRB_dia": [224, 250, 280, 300, 315, 335, 355, 375, 400, 450, 500, 560, 630, 710],
        "PRB_n": (100, 3100),
        "C5": (2.000000e-04, 1.282891e-03, 1.820854e-03, 2.239199e-03),
        "lengths": (
            2000, 2120, 2360, 2500, 3100, 3150, 3200, 3220, 3320, 3350,
            3375, 3420, 3430, 3450, 3500, 3520, 3550, 3600, 3620, 3670,
            3700, 3750, 3770, 3800, 3810, 3970, 4000, 4050, 4100, 4200,
            4250, 4300, 4350, 4380, 4400, 4420, 4445, 4450, 4500, 4530,
            4650, 4720, 4750, 4850, 4900, 4970, 5000, 5030, 5070, 5200,
            5300, 5330, 5400, 5500, 5600, 5700, 6000, 6200, 6300, 6480,
            6500, 6700
        ),
    },
    "3V": {
        "family": "wedge", "cogged": False, "base": "3V",
        "system": "effective",
        "bo": 9.5, "bd": None, "h": 8.0, "hd": 0.600,
        "dd_min": 63, "v_max": 40,
        "PRB": (4.58422564e-02, -1.53300427e-03, -9.88595610e-09, -5.58631163e-03),
        "PRB_offset": 1.2, "PRB_cells": 844, "PRB_maxerr": 0.0052,
        "PRB_dia": [63, 71, 80, 85, 90, 95, 100, 112, 125, 132, 140, 150, 160, 180, 200],
        "PRB_n": (100, 8400),
        "C5": (1.954334e-05, 1.263744e-04, 1.794251e-04, 2.205749e-04),
        "lengths": None,
    },
    "5V": {
        "family": "wedge", "cogged": False, "base": "5V",
        "system": "effective",
        "bo": 16.0, "bd": None, "h": 13.5, "hd": 1.300,
        "dd_min": 140, "v_max": 40,
        "PRB": (1.33338745e-01, -8.67883465e-03, -3.02057257e-08, -1.57068477e-02),
        "PRB_offset": 2.6, "PRB_cells": 465, "PRB_maxerr": 0.0051,
        "PRB_dia": [140, 150, 160, 180, 190, 200, 212, 224, 236, 250, 280, 315, 355, 375, 400],
        "PRB_n": (100, 5400),
        "C5": (8.259099e-05, 5.333412e-04, 7.572617e-04, 9.313201e-04),
        "lengths": None,
    },
    "8V": {
        "family": "wedge", "cogged": False, "base": "8V",
        "system": "effective",
        "bo": 25.5, "bd": None, "h": 23.0, "hd": 2.500,
        "dd_min": 335, "v_max": 40,
        "PRB": (3.61787630e-01, -4.41288128e-02, -8.26968981e-08, -4.11014606e-02),
        "PRB_offset": 5.0, "PRB_cells": 397, "PRB_maxerr": 0.0053,
        "PRB_dia": [315, 335, 355, 375, 400, 425, 450, 475, 500, 530, 560, 600, 630, 710, 800],
        "PRB_n": (100, 2250),
        "C5": (4.194305e-04, 2.712716e-03, 3.850736e-03, 4.735134e-03),
        "lengths": None,
    },
    "ZX": {
        "family": "classical", "cogged": True, "base": "Z",
        "system": "datum",
        "bo": 10.0, "bd": 8.5, "h": 6.0, "hd": 2.500,
        "dd_min": 40, "v_max": 30,
        "PRB": (2.28267249e-02, -3.39662715e-04, -3.75949767e-09, -4.71604331e-03),
        "PRB_offset": 0.0, "PRB_cells": 760, "PRB_maxerr": 0.0054,
        "PRB_dia": [40, 45, 50, 56, 63, 71, 75, 80, 90, 100, 112],
        "PRB_n": (100, 8400),
        "C5": (3.246744e-06, 2.087607e-05, 2.963877e-05, 3.642105e-05),
        "lengths": (
            537, 552, 582, 607, 632, 652, 682, 707, 732, 752, 787, 812,
            842, 862, 887, 912, 937, 962, 987, 1012, 1038, 1063, 1082,
            1112, 1142, 1162, 1187, 1216, 1247, 1272, 1292
        ),
    },
    "AX": {
        "family": "classical", "cogged": True, "base": "A",
        "system": "datum",
        "bo": 13.0, "bd": 11.0, "h": 8.0, "hd": 3.300,
        "dd_min": 63, "v_max": 30,
        "PRB": (5.84844667e-02, -1.48270284e-03, -1.00193307e-08, -1.19214616e-02),
        "PRB_offset": 0.0, "PRB_cells": 865, "PRB_maxerr": 0.0053,
        "PRB_dia": [63, 71, 80, 90, 95, 100, 106, 112, 118, 125, 132, 140, 150, 160, 180],
        "PRB_n": (100, 6000),
        "C5": (1.402554e-05, 9.111443e-05, 1.294352e-04, 1.591303e-04),
        "lengths": (
            538, 565, 590, 615, 640, 660, 690, 716, 740, 760, 797, 817,
            843, 868, 894, 919, 944, 970, 995, 1020, 1046, 1071, 1090,
            1130, 1150, 1173, 1198, 1230, 1250, 1280, 1300, 1330, 1350,
            1380, 1405, 1430, 1452, 1480, 1505, 1530, 1555, 1580, 1605,
            1630, 1655, 1680, 1706, 1730, 1755, 1780, 1805, 1830, 1855,
            1884, 1910, 1930, 1960, 1986, 2010, 2030, 2062, 2090, 2113,
            2140, 2164, 2190, 2210, 2240, 2270, 2290, 2316, 2340, 2367,
            2390, 2418, 2443, 2468, 2494, 2530, 2545, 2570, 2621, 2697,
            2773, 2830, 2875, 2951, 3030, 3078, 3130, 3205, 3280, 3330,
            3455, 3580, 3840, 4094, 4348, 4602
        ),
    },
    "BX": {
        "family": "classical", "cogged": True, "base": "B",
        "system": "datum",
        "bo": 17.0, "bd": 14.0, "h": 11.0, "hd": 4.200,
        "dd_min": 90, "v_max": 30,
        "PRB": (8.15113448e-02, -2.27678589e-03, -1.41211035e-08, -1.62116218e-02),
        "PRB_offset": 0.0, "PRB_cells": 741, "PRB_maxerr": 0.0053,
        "PRB_dia": [90, 100, 106, 112, 118, 125, 132, 140, 160, 180, 190, 200, 212, 224, 250, 280],
        "PRB_n": (100, 5000),
        "C5": (2.165301e-05, 1.400128e-04, 1.987011e-04, 2.443131e-04),
        "lengths": (
            673, 703, 729, 753, 778, 805, 828, 856, 881, 908, 932, 958,
            983, 1008, 1034, 1059, 1083, 1103, 1133, 1163, 1193, 1218,
            1243, 1258, 1293, 1318, 1343, 1363, 1393, 1415, 1443, 1468,
            1493, 1518, 1543, 1568, 1593, 1618, 1643, 1668, 1693, 1718,
            1743, 1768, 1793, 1818, 1843, 1868, 1893, 1923, 1943, 1973,
            1993, 2024, 2043, 2075, 2103, 2126, 2143, 2177, 2203, 2243,
            2253, 2283, 2303, 2329, 2343, 2380, 2403, 2431, 2456, 2481,
            2508, 2543, 2558, 2583, 2643, 2710, 2743, 2793, 2843, 2888,
            2964, 3043, 3091, 3142, 3218, 3293, 3343, 3393, 3468, 3543,
            3593, 3718, 3853, 3980, 4108
        ),
    },
    "CX": {
        "family": "classical", "cogged": True, "base": "C",
        "system": "datum",
        "bo": 22.0, "bd": 19.0, "h": 14.0, "hd": 5.700,
        "dd_min": 140, "v_max": 30,
        "PRB": (1.29213198e-01, -4.28342526e-03, -2.41323072e-08, -2.47010411e-02),
        "PRB_offset": 0.0, "PRB_cells": 660, "PRB_maxerr": 0.0054,
        "PRB_dia": [140, 150, 160, 180, 200, 224, 250, 280, 315, 335, 355, 400, 450, 500, 630],
        "PRB_n": (100, 3500),
        "C5": (4.065202e-05, 2.632745e-04, 3.737593e-04, 4.596253e-04),
        "lengths": (
            1052, 1127, 1202, 1272, 1322, 1347, 1372, 1402, 1427, 1452,
            1477, 1502, 1527, 1552, 1577, 1602, 1627, 1652, 1677, 1702,
            1727, 1752, 1777, 1802, 1827, 1852, 1881, 1906, 1932, 1952,
            1982, 2008, 2033, 2052, 2084, 2112, 2135, 2160, 2187, 2211,
            2236, 2262, 2292, 2313, 2338, 2363, 2389, 2412, 2440, 2465,
            2490, 2517, 2552, 2577, 2592, 2643, 2719, 2802, 2852, 2897,
            2973, 3052, 3102, 3152, 3227, 3302, 3352, 3402, 3552, 3602,
            3652, 3802, 3862, 3989, 4116, 4370, 4624, 4877, 5002, 5052,
            5132, 5386, 5652, 5894, 6148, 6402, 6652, 6910
        ),
    },
    "SPZX": {
        "family": "narrow", "cogged": True, "base": "SPZ",
        "system": "datum",
        "bo": 9.7, "bd": 8.5, "h": 8.0, "hd": 2.000,
        "dd_min": 56, "v_max": 40,
        "PRB": (5.18717207e-02, -1.30074581e-03, -7.12513813e-09, -7.86267011e-03),
        "PRB_offset": 0.0, "PRB_cells": 846, "PRB_maxerr": 0.0053,
        "PRB_dia": [56, 60, 63, 71, 80, 85, 90, 95, 100, 112, 125, 140, 160, 180, 200],
        "PRB_n": (100, 8400),
        "C5": (1.233247e-05, 8.002312e-05, 1.134532e-04, 1.395021e-04),
        "lengths": (
            487, 512, 562, 587, 612, 630, 637, 662, 670, 687, 710, 722,
            737, 750, 760, 762, 772, 787, 800, 812, 825, 837, 850, 862,
            875, 887, 900, 912, 925, 937, 950, 962, 1000, 1010, 1012,
            1024, 1037, 1047, 1060, 1077, 1080, 1087, 1100, 1112, 1120,
            1137, 1140, 1162, 1180, 1187, 1200, 1202, 1212, 1237, 1250,
            1262, 1270, 1287, 1300, 1312, 1320, 1337, 1340, 1362, 1387,
            1400, 1412, 1420, 1437, 1462, 1487, 1500, 1512, 1520, 1537,
            1562, 1587, 1600, 1612, 1637, 1662, 1687, 1700, 1737, 1762,
            1787, 1800, 1812, 1837, 1862, 1887, 1900, 1937, 1987, 2000,
            2030, 2037, 2087, 2120, 2137, 2160, 2187, 2200, 2240, 2280,
            2337, 2410, 2500, 2540, 2650, 2690, 2840, 3070, 3150, 3170,
            3200, 3250, 3350, 3450, 3550, 3660, 3750, 4000, 4500
        ),
    },
    "SPAX": {
        "family": "narrow", "cogged": True, "base": "SPA",
        "system": "datum",
        "bo": 12.7, "bd": 11.0, "h": 10.0, "hd": 2.800,
        "dd_min": 71, "v_max": 40,
        "PRB": (7.66147673e-02, -3.08169886e-03, -1.30210795e-08, -7.99024109e-03),
        "PRB_offset": 0.0, "PRB_cells": 720, "PRB_maxerr": 0.0051,
        "PRB_dia": [71, 75, 80, 90, 100, 112, 118, 125, 140, 160, 180, 200, 224, 250, 280],
        "PRB_n": (100, 7000),
        "C5": (2.928205e-05, 1.894988e-04, 2.688840e-04, 3.306219e-04),
        "lengths": (
            732, 742, 757, 782, 800, 807, 832, 850, 857, 882, 900, 907,
            932, 950, 957, 967, 982, 1000, 1032, 1057, 1082, 1107, 1120,
            1132, 1157, 1182, 1207, 1232, 1250, 1257, 1272, 1282, 1300,
            1307, 1320, 1332, 1357, 1367, 1382, 1407, 1432, 1457, 1482,
            1500, 1507, 1532, 1557, 1582, 1600, 1607, 1632, 1657, 1682,
            1700, 1707, 1732, 1757, 1782, 1800, 1807, 1832, 1857, 1882,
            1900, 1907, 1932, 1957, 1982, 2000, 2032, 2057, 2082, 2120,
            2132, 2182, 2232, 2240, 2307, 2360, 2432, 2650, 2800, 3000,
            3082, 3132, 3150, 3382, 3482, 3500, 3550, 3650, 4300, 4500,
            4600, 4750, 4865, 5000
        ),
    },
    "SPBX": {
        "family": "narrow", "cogged": True, "base": "SPB",
        "system": "datum",
        "bo": 16.3, "bd": 14.0, "h": 13.0, "hd": 3.500,
        "dd_min": 112, "v_max": 40,
        "PRB": (1.09244021e-01, -6.65438924e-03, -1.96563781e-08, -6.91631326e-03),
        "PRB_offset": 0.0, "PRB_cells": 562, "PRB_maxerr": 0.0058,
        "PRB_dia": [112, 118, 125, 132, 140, 150, 160, 180, 200, 224, 250, 280, 315, 355, 400],
        "PRB_n": (100, 6000),
        "C5": (6.323888e-05, 4.090082e-04, 5.806716e-04, 7.140177e-04),
        "lengths": (
            1250, 1320, 1340, 1400, 1410, 1500, 1510, 1590, 1600, 1690,
            1700, 1750, 1800, 1850, 1900, 1950, 2000, 2030, 2060, 2120,
            2150, 2180, 2240, 2280, 2310, 2360, 2410, 2425, 2500, 2530,
            2650, 2680, 2800, 2840, 3000, 3070, 3150, 3170, 3175, 3200,
            3238, 3250, 3280, 3328, 3340, 3350, 3400, 3412, 3425, 3450,
            3500, 3550, 3650, 3675, 3700, 3750, 3770, 3800, 3850, 3870,
            3875, 4000, 4060, 4100, 4120, 4250, 4260, 4296, 4310, 4318,
            4370, 4500, 4560, 4600, 4620, 4720, 4750, 4820, 4870, 5000,
            5070, 5300, 5380, 5500, 5600, 5680, 5800, 5990, 6000, 6300,
            6340, 6700, 6720, 7100, 7500, 8000, 8500, 9000
        ),
    },
    "SPCX": {
        "family": "narrow", "cogged": True, "base": "SPC",
        "system": "datum",
        "bo": 22.0, "bd": 19.0, "h": 18.0, "hd": 4.800,
        "dd_min": 180, "v_max": 40,
        "PRB": (1.49404877e-01, -1.14011052e-02, -3.66475551e-08, -5.23189915e-03),
        "PRB_offset": 0.0, "PRB_cells": 511, "PRB_maxerr": 0.0053,
        "PRB_dia": [180, 200, 224, 250, 280, 315, 335, 355, 400, 450, 500, 560, 630, 710],
        "PRB_n": (100, 3150),
        "C5": (1.084814e-04, 7.011783e-04, 9.949790e-04, 1.223321e-03),
        "lengths": (
            2000, 2120, 2360, 2500, 3100, 3150, 3200, 3220, 3320, 3350,
            3375, 3420, 3430, 3450, 3500, 3520, 3550, 3600, 3620, 3670,
            3700, 3750, 3770, 3800, 3810, 3970, 4000, 4050, 4100, 4200,
            4250, 4300, 4350, 4380, 4400, 4420, 4445, 4450, 4500, 4530,
            4650, 4720, 4750, 4850, 4900, 4970, 5000, 5030, 5070, 5200,
            5300, 5330, 5400, 5500, 5600, 5700, 6000, 6200, 6300, 6480,
            6500, 6700
        ),
    },
}

FAMILY_OF = dict((k, v["family"]) for k, v in SECTIONS.items())
SECTION_ORDER = ('Z', 'A', 'B', 'C', 'D', 'E', 'SPZ', 'SPA', 'SPB', 'SPC', '3V', '5V', '8V', 'ZX', 'AX', 'BX', 'CX', 'SPZX', 'SPAX', 'SPBX', 'SPCX')


SECTIONS_NOTE = (
    "Section dimensions and standard datum lengths are DIN 2215 / ISO "
    "4184 (classical) and DIN 7753 / ISO 4184 (narrow), transcribed from "
    "a maker's published tables; the wedge sections 3V/5V/8V are quoted "
    "on effective diameters, which is why their bd is None. What is NOT "
    "carried: belt mass per metre, which the centrifugal tension needs - "
    "tensions() takes it as an argument and will not guess it.")

PRB_NOTE = (
    "The base power rating is not a table here, it is the ISO 5292 "
    "closed form\n\n"
    "    Ps = (C1 - C2/dp - C3 (dp n)^2 - C4 lg(dp n)) dp n\n\n"
    "with the four coefficients FITTED, per section, to a maker's "
    "published rating tables - 14106 values over 21 sections. The worst "
    "disagreement anywhere is 0.006 kW, which is below the 0.01 kW the "
    "tables are printed to, so the form reproduces them exactly as far "
    "as they can be read. That fit is also what caught the extraction "
    "errors: a mis-read cell shows up as a 70 kW residual, not a "
    "plausible one. The three wedge sections needed a fixed diameter "
    "offset to join the other eighteen, which is the effective-to-pitch "
    "difference and is stored as PRB_offset; recovering it from the "
    "ratings is how its value was found.")


def _sec(name):
    s = SECTIONS.get(name)
    if s is None:
        raise KeyError("no such belt section: %r" % (name,))
    return s


def have_section(name):
    return name in SECTIONS


def pitch_diameter_of(name, dd):
    """The diameter the rating formula is written in, from the diameter
    the section is quoted in."""
    return dd - _sec(name)["PRB_offset"]


def basic_power_rating(name, dd, n):
    """Ps in kW for one belt, at small pulley diameter dd (mm) and speed
    n (rev/min). Outside the span of the published tables this returns
    None rather than extrapolating: the dd n term is cubed, so an
    extrapolation does not go gently wrong."""
    s = _sec(name)
    lo, hi = s["PRB_n"]
    if n < lo or n > hi:
        return None
    dmin, dmax = s["PRB_dia"][0], s["PRB_dia"][-1]
    if dd < dmin or dd > dmax:
        return None
    v = (dd - s["PRB_offset"]) * n / 1000.0
    if v <= 0.0:
        return None
    c = s["PRB"]
    return (c[0] * v + c[1] * n + c[2] * v ** 3
            + c[3] * v * math.log10(v))


# The speed-ratio bands of the published tables. The additional power is
# exactly proportional to speed in every band of every section (worst
# residual 0.005 kW, which is the printing again), and the shape across
# the four bands is common to all 21 sections - so this is C5 n g(i),
# the standard's own form, not 84 unrelated numbers.
RATIO_BANDS = ((1.00, 1.05), (1.06, 1.26), (1.27, 1.57), (1.57, 1e9))


def ratio_band(i):
    """Which speed-ratio band a ratio falls in."""
    if i is None:
        return 0
    i = abs(i)
    if i < 1.0 and i > 0.0:
        i = 1.0 / i
    for k, (lo, hi) in enumerate(RATIO_BANDS):
        if i <= hi:
            return k
    return len(RATIO_BANDS) - 1


def additional_power_rating(name, n, i):
    """Pa in kW: the credit for a drive that is not 1:1. A belt bends
    less on the large pulley than on the small one, so a step-up drive
    carries more than the small pulley alone would suggest."""
    return _sec(name)["C5"][ratio_band(i)] * n


def power_rating(name, dd, n, i):
    """Pr = Ps + Pa, the published rating before layout corrections."""
    ps = basic_power_rating(name, dd, n)
    if ps is None:
        return None
    return ps + additional_power_rating(name, n, i)


KTHETA_TABLE = (
    (0.00, 180, 1.00),
    (0.10, 174, 0.99),
    (0.20, 169, 0.97),
    (0.30, 163, 0.96),
    (0.40, 157, 0.94),
    (0.50, 151, 0.93),
    (0.60, 145, 0.91),
    (0.70, 139, 0.89),
    (0.80, 133, 0.87),
    (0.90, 127, 0.85),
    (1.00, 120, 0.82),
    (1.10, 113, 0.80),
    (1.20, 106, 0.77),
    (1.30, 99, 0.73),
    (1.40, 91, 0.70),
    (1.50, 83, 0.65),
)

KL_CLASSICAL = (
    (20, 25, {'A': 0.77, 'B': 0.72}),
    (26, 30, {'A': 0.82, 'B': 0.76}),
    (31, 34, {'A': 0.85, 'B': 0.79}),
    (35, 37, {'A': 0.87, 'B': 0.81, 'C': 0.71}),
    (38, 41, {'A': 0.89, 'B': 0.83, 'C': 0.73}),
    (42, 45, {'A': 0.91, 'B': 0.85, 'C': 0.75}),
    (46, 50, {'A': 0.93, 'B': 0.87, 'C': 0.77}),
    (51, 54, {'A': 0.94, 'B': 0.89, 'C': 0.78}),
    (55, 59, {'A': 0.96, 'B': 0.91, 'C': 0.8}),
    (60, 67, {'A': 0.98, 'B': 0.93, 'C': 0.82}),
    (68, 74, {'A': 1.01, 'B': 0.95, 'C': 0.84}),
    (75, 79, {'A': 1.03, 'B': 0.97, 'C': 0.86}),
    (80, 84, {'A': 1.04, 'B': 0.98, 'C': 0.87}),
    (85, 89, {'A': 1.05, 'B': 0.99, 'C': 0.89}),
    (90, 95, {'A': 1.07, 'B': 1.01, 'C': 0.9}),
    (96, 104, {'A': 1.08, 'B': 1.03, 'C': 0.91, 'D': 0.81}),
    (105, 111, {'A': 1.1, 'B': 1.04, 'C': 0.93, 'D': 0.82}),
    (112, 119, {'A': 1.12, 'B': 1.06, 'C': 0.94, 'D': 0.84}),
    (120, 127, {'A': 1.13, 'B': 1.07, 'C': 0.96, 'D': 0.85}),
    (128, 144, {'A': 1.15, 'B': 1.09, 'C': 0.98, 'D': 0.87, 'E': 0.85}),
    (145, 154, {'A': 1.18, 'B': 1.11, 'C': 1.0, 'D': 0.89, 'E': 0.87}),
    (155, 169, {'A': 1.19, 'B': 1.13, 'C': 1.02, 'D': 0.91, 'E': 0.88}),
    (170, 179, {'A': 1.21, 'B': 1.15, 'C': 1.03, 'D': 0.92, 'E': 0.9}),
    (180, 194, {'A': 1.23, 'B': 1.17, 'C': 1.05, 'D': 0.94, 'E': 0.91}),
    (195, 209, {'A': 1.25, 'B': 1.18, 'C': 1.07, 'D': 0.95, 'E': 0.93}),
    (210, 239, {'A': 1.27, 'B': 1.21, 'C': 1.09, 'D': 0.98, 'E': 0.95}),
    (240, 269, {'A': 1.3, 'B': 1.24, 'C': 1.12, 'D': 1.0, 'E': 0.98}),
    (270, 299, {'A': 1.33, 'B': 1.26, 'C': 1.14, 'D': 1.03, 'E': 1.0}),
    (300, 329, {'A': 1.35, 'B': 1.29, 'C': 1.17, 'D': 1.05, 'E': 1.02}),
    (330, 359, {'A': 1.38, 'B': 1.31, 'C': 1.19, 'D': 1.07, 'E': 1.04}),
    (360, 389, {'A': 1.4, 'B': 1.33, 'C': 1.21, 'D': 1.09, 'E': 1.06}),
    (390, 419, {'B': 1.35, 'C': 1.22, 'D': 1.11, 'E': 1.08}),
    (420, 479, {'B': 1.38, 'C': 1.25, 'D': 1.13, 'E': 1.1}),
    (480, 539, {'B': 1.41, 'C': 1.28, 'D': 1.16, 'E': 1.13}),
    (540, 600, {'B': 1.44, 'C': 1.31, 'D': 1.18, 'E': 1.16}),
    (601, 660, {'B': 1.46, 'C': 1.33, 'D': 1.21, 'E': 1.18}),
)

KL_NARROW = (
    (487, 670, {'SPZ': 0.8}),
    (671, 755, {'SPA': 0.79, 'SPZ': 0.84}),
    (756, 850, {'SPA': 0.81, 'SPZ': 0.86}),
    (851, 950, {'SPA': 0.83, 'SPZ': 0.89}),
    (951, 1060, {'SPA': 0.85, 'SPZ': 0.91}),
    (1061, 1185, {'SPA': 0.87, 'SPZ': 0.93}),
    (1186, 1325, {'SPA': 0.89, 'SPB': 0.82, 'SPZ': 0.95}),
    (1326, 1500, {'SPA': 0.91, 'SPB': 0.84, 'SPZ': 0.98}),
    (1501, 1700, {'SPA': 0.93, 'SPB': 0.86, 'SPZ': 1.0}),
    (1701, 1900, {'SPA': 0.95, 'SPB': 0.88, 'SPZ': 1.02}),
    (1901, 2120, {'SPA': 0.96, 'SPB': 0.9, 'SPC': 0.82, 'SPZ': 1.05}),
    (2121, 2370, {'SPA': 0.98, 'SPB': 0.92, 'SPC': 0.84, 'SPZ': 1.07}),
    (2371, 2650, {'SPA': 1.0, 'SPB': 0.94, 'SPC': 0.86, 'SPZ': 1.09}),
    (2651, 2975, {'SPA': 1.02, 'SPB': 0.96, 'SPC': 0.88, 'SPZ': 1.11}),
    (2976, 3350, {'SPA': 1.04, 'SPB': 0.98, 'SPC': 0.9, 'SPZ': 1.13}),
    (3351, 3775, {'SPA': 1.06, 'SPB': 1.0, 'SPC': 0.92, 'SPZ': 1.16}),
    (3776, 4250, {'SPA': 1.08, 'SPB': 1.02, 'SPC': 0.94, 'SPZ': 1.18}),
    (4251, 4750, {'SPA': 1.1, 'SPB': 1.04, 'SPC': 0.96, 'SPZ': 1.2}),
    (4751, 5300, {'SPA': 1.12, 'SPB': 1.06, 'SPC': 0.98}),
    (5301, 5950, {'SPB': 1.08, 'SPC': 1.0}),
    (5951, 6700, {'SPB': 1.1, 'SPC': 1.02}),
    (6701, 7550, {'SPB': 1.12, 'SPC': 1.04}),
    (7551, 8500, {'SPB': 1.14, 'SPC': 1.06}),
    (8501, 9500, {'SPB': 1.16, 'SPC': 1.08}),
    (9501, 10000, {'SPB': 1.17, 'SPC': 1.1}),
)


KTHETA_NOTE = (
    "The arc of contact factor is published two ways and they are one "
    "function. A maker gives KTHETA_TABLE against the wrap angle; "
    "Autodesk gives the closed form c1 = 5/4 (1 - 5^(-beta/180)). Over "
    "all sixteen published rows they agree to 0.005, which is the "
    "table's own two decimals, so this module computes c1 and keeps the "
    "table to check it with.")


def _kl_row(table, x):
    for lo, hi, vals in table:
        if lo <= x <= hi:
            return vals
    return None


def c3_belt_length(name, Ld):
    """The belt length factor c3 (a maker calls it K_L).

    A long belt runs cooler and bends less often per lap, so it is
    allowed more power than the base length; a short one less. The
    classical table is indexed by the inch length designation and the
    narrow one by the datum length in mm, which is why there are two.
    Returns None where the published table does not reach, rather than
    holding the last value.
    """
    s = _sec(name)
    base = s["base"]
    if s["family"] == "classical":
        bo_h = SECTIONS[base]
        li = Ld - bo_h["hd"] * 0.0 - (LI_OFFSET.get(base) or 0)
        row = _kl_row(KL_CLASSICAL, int(round(li / 25.4)))
    elif s["family"] == "narrow":
        row = _kl_row(KL_NARROW, Ld)
    else:
        return None
    if not row:
        return None
    return row.get(base)


# Ld - Li per classical section, Table 1-5: the published length
# designation is the INNER length in inches, so getting from a datum
# length to a designation means taking this back off first.
LI_OFFSET = {"Z": 22, "A": 30, "B": 43, "C": 52, "D": 75, "E": 82}


# ------------------------------------------------------- service factor
#
# A maker's Ks = Ko + Ki + Ke, which is a different shape from Autodesk's
# single c2 but the same idea and the same place in the arithmetic: it
# inflates the power to be transmitted, it does not change what the belt
# can carry. Both are offered, because a user with a catalogue in front
# of them will have one or the other.

DRIVER_SOFT = "Max power 300% of rated power or less"
DRIVER_HARD = "Max power over 300% of rated power"
DRIVERS = (DRIVER_SOFT, DRIVER_HARD)

MACHINE_CLASSES = (
    ("Agitator for liquid, small centrifugal blower, fan up to 7.5 kW, "
     "light-duty conveyor", (1.0, 1.1, 1.2, 1.1, 1.2, 1.3)),
    ("Belt conveyor, dough mixer, fan over 7.5 kW, generator, machine "
     "tool, punching/pressing/shearing/printing machine, positive "
     "displacement rotary pump, vibrating and rotary screen",
     (1.1, 1.2, 1.3, 1.2, 1.3, 1.4)),
    ("Brick-making machinery, bucket elevator, piston compressor, screw "
     "conveyor, hammer mill, hollander, piston pump, positive "
     "displacement blower, crusher, woodworking, textile machinery",
     (1.2, 1.3, 1.4, 1.4, 1.5, 1.6)),
    ("Gyratory and jaw-roll crusher, ball or rod mill, heavy-load hoist, "
     "rolling mill or calender for rubber and plastics",
     (1.3, 1.4, 1.5, 1.5, 1.6, 1.8)),
)

HOURS = ("3 to 5 hours/day", "8 to 12 hours/day", "16 to 24 hours/day")

IDLER_KI = (("No idler", 0.0),
            ("Slack side, inside of belt", 0.0),
            ("Slack side, outside of belt", 0.1),
            ("Tight side, inside of belt", 0.1),
            ("Tight side, outside of belt", 0.2))

ENVIRONMENT_KE = (("Frequent start and stop of machine", 0.2),
                  ("Hard to conduct maintenance checkup", 0.2),
                  ("Dusty environment", 0.2),
                  ("High temperature", 0.2),
                  ("Oil or water splashing", 0.2))


def service_factor(machine, hours, driver_hard=False, ki=0.0, ke=0.0):
    """Ks = Ko + Ki + Ke. machine indexes MACHINE_CLASSES, hours indexes
    HOURS, and ki/ke are the idler and environment additions."""
    row = MACHINE_CLASSES[machine][1]
    ko = row[(3 if driver_hard else 0) + hours]
    return ko + ki + ke


# ------------------------------------------------------- strength check

def belt_power_rating(PRB, c1, c3, c4, c5):
    """PR = PRB c1 c3 c4 c5, per Autodesk. Note what is NOT in it: the
    service factor c2 corrects the power to be transmitted, not the
    power the belt can carry, and multiplying it in here would apply it
    twice."""
    if PRB is None:
        return None
    return PRB * c1 * c3 * c4 * c5


def resultant_service_factor(z, PR, P):
    """cPR = z PR / P. The drive passes when cPR >= c2."""
    if PR is None or P <= 0.0:
        return None
    return z * PR / P


def belts_required(c2, P, PR):
    """z_er = c2 P / PR, rounded up: you cannot fit two thirds of a belt."""
    if PR is None or PR <= 0.0:
        return None
    return c2 * P / PR


def max_tension(PR, v):
    """Fmax = PR / v, the over-tensioning limit."""
    if v <= 0.0:
        return None
    return PR / v
