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
    The section dimensions, the standard datum lengths, the base power
    rating PRB and the length factor c3. Autodesk keeps these in XML
    files per belt and says so, in these words: "The base power formulas
    and factors are defined according to standard recommendations and
    they may differ from real manufacturer data." This module does not
    have them. SECTIONS carries the structure and the fields are None.
    Nothing here invents a rating: with no PRB there is no power rating,
    and the check says so instead of producing a number.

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

SECTION_FIELDS = ("bw", "b", "h", "a", "hw", "alpha", "mprime",
                  "Dd_min", "lengths", "PRB", "c3")

SECTIONS = {}

SECTIONS_NOTE = (
    "No belt section data is carried. The section dimensions, the "
    "standard datum lengths, the base power rating PRB and the length "
    "factor c3 are catalogue data: they are not derivable, they differ "
    "between makers, and Autodesk itself keeps them in a per-belt data "
    "file rather than in its formulas. Until a section is filled in, "
    "this module solves the trajectory, the arc of contact, the forces, "
    "the slip and the factors c1, c4 and c5 - everything that is "
    "geometry or mechanics - and declines to produce a power rating, "
    "because that is the one part that is neither.")


def have_section(name):
    s = SECTIONS.get(name)
    if not s:
        return False
    return s.get("PRB") is not None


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
