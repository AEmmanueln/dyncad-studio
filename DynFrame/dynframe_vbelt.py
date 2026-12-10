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
    """The signed turning of the closed belt: plus or minus 2 pi.

    This is the check that does not care about the layout. A closed plane
    curve that does not cross itself turns through exactly one
    revolution, so sum(sigma_j * wrap_j) = 2 pi for every valid belt,
    whatever the number of pulleys and whichever side each is wrapped
    from. The sign is which way the whole drive runs - all clockwise
    gives -2 pi - so it is the magnitude that is the invariant.

    A sign error anywhere in the solver moves this off a revolution, and
    a two-pulley test will not notice. Nor is it only a test: a layout
    that wraps a pulley from the wrong side still solves, because the
    tangents are real and the loop closes, but what it closes into is a
    figure of eight, and a figure of eight turns through zero. check()
    reads this before it reports anything about the drive.
    """
    return sum(p[3] * w for p, w in zip(pulleys, wrap))


def belt_outline(pulleys, path=None):
    """The belt as a list of plane segments, in order round the loop.

    Returns a list of dicts, one per segment, alternating a wrap and the
    run that leaves it:

      {"kind": "arc",  "c": (x, y), "r": r, "sign": sigma,
       "p0": (x, y), "pm": (x, y), "p1": (x, y), "length": l}
      {"kind": "line", "p0": (x, y), "p1": (x, y), "length": l}

    This exists for two reasons. The builder needs real points to draw
    the belt with, and the points are a second, independent statement of
    the same trajectory: belt_path() gets its length from
    sqrt(L^2 - D^2) and r * wrap, while the length of a segment here is
    the distance between two points it computed from the tangency
    condition. If the solver has a sign wrong, the segments stop meeting
    - the end of one is not the start of the next - and the two lengths
    stop agreeing. Neither of those can be arranged by accident.

    The tangency point where the belt leaves pulley i is

        p = c_i - sigma_i * r_i * n_i,   n_i = (-sin th_i, cos th_i)

    with th_i the run direction out of belt_path(). That follows from the
    direction of travel: for a pulley turning counter-clockwise the
    centre lies to the left of the departing belt, and for one turning
    clockwise it lies to the right, which is exactly the sign flip.
    """
    if path is None:
        path = belt_path(pulleys)
    if path is None:
        return None
    n = len(pulleys)
    th = path["dirs"]
    nrm = [(-math.sin(t), math.cos(t)) for t in th]

    def tangent_point(i, k):
        """Where the line of direction th[k] touches pulley i."""
        x, y, r, s = pulleys[i]
        nx, ny = nrm[k]
        return (x - s * r * nx, y - s * r * ny)

    segs = []
    for i in range(n):
        x, y, r, s = pulleys[i]
        a = tangent_point(i, (i - 1) % n)     # where the belt arrived
        b = tangent_point(i, i)               # where it leaves again
        w = path["wrap"][i]
        ha = math.atan2(a[1] - y, a[0] - x) + s * 0.5 * w
        pm = (x + r * math.cos(ha), y + r * math.sin(ha))
        segs.append({"kind": "arc", "c": (x, y), "r": r, "sign": s,
                     "p0": a, "pm": pm, "p1": b, "length": r * w})
        j = (i + 1) % n
        e = tangent_point(j, i)
        segs.append({"kind": "line", "p0": b, "p1": e,
                     "length": math.hypot(e[0] - b[0], e[1] - b[1])})
    return segs


def outline_closes(segs):
    """The largest gap between the end of a segment and the start of the
    next, all the way round. Zero for a belt; anything else is a bug."""
    if not segs:
        return None
    worst = 0.0
    for k, s in enumerate(segs):
        t = segs[(k + 1) % len(segs)]
        worst = max(worst, math.hypot(t["p0"][0] - s["p1"][0],
                                      t["p0"][1] - s["p1"][1]))
    return worst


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

def interference(pulleys, allow=0.0):
    """Pairs of pulleys that occupy the same space.

    belt_path() asks only whether a common tangent exists, which it does
    whenever neither circle contains the other: L > |sigma_j r_j -
    sigma_i r_i|. That is a weaker condition than the pulleys fitting in
    the same machine. Two pulleys of 50 and 100 mm radius at 51 mm
    centres pass it - the small one pokes out of the big one, so the
    tangents are real - and the solver returns a perfectly good belt
    wrapped 360 degrees round the big pulley with the small one buried
    inside it. The length is right, the loop closes, the turning is 2 pi,
    and the drive cannot be built.

    So this is a separate check, and it has to be: no amount of care in
    the solver would catch it, because nothing is wrong with the curve.
    Returns a list of (i, j, L, needed) for every pair closer than the
    sum of their radii plus `allow` either side - `allow` being how far
    the rim stands proud of the datum line, which is what actually
    collides.
    """
    out = []
    n = len(pulleys)
    for i in range(n):
        for j in range(i + 1, n):
            xi, yi, ri, _ = pulleys[i]
            xj, yj, rj, _ = pulleys[j]
            L = math.hypot(xj - xi, yj - yi)
            need = ri + rj + 2.0 * allow
            if L < need:
                out.append((i, j, L, need))
    return out


def _slide_at(pulleys, idx, origin, direction):
    """A function of t: where pulley idx sits when slid t along a unit
    direction from origin, and the belt that results."""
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
    return at


def slide_inner(pulleys, idx, origin, direction, tol=1e-9, iters=300,
                reach=None, allow=0.0):
    """The innermost position on the slide that still has a belt.

    This is the shortest belt the drive can be given, and it is the
    number to quote when a chosen length will not go round: "no" is
    worth little without "the shortest that fits is this". The position
    has to clear the other pulleys as well as be wrappable, or the
    number quoted is a belt round a pulley with another one inside it -
    see interference(). Returns (t, path, pulleys) or None if no
    position on the line can be wrapped at all.
    """
    at = _slide_at(pulleys, idx, origin, direction)
    if at is None:
        return None

    def ok(t):
        res, p = at(t)
        if res is None:
            return None
        if interference(p, allow):
            return None
        return res, p

    if ok(0.0) is not None:
        res, p = ok(0.0)
        return 0.0, res, p
    far = max(1.0, reach or 0.0)
    for _ in range(200):
        if ok(far) is not None:
            break
        far *= 2.0
    else:
        return None
    a, b = 0.0, far
    for _ in range(iters):
        mid = 0.5 * (a + b)
        if ok(mid) is None:
            a = mid
        else:
            b = mid
        if b - a < tol:
            break
    r = ok(b)
    if r is None:
        return None
    return b, r[0], r[1]


def slide_to_length(pulleys, idx, origin, direction, target,
                    lo=0.0, hi=None, tol=1e-9, iters=300, allow=0.0):
    """Move pulley idx along `direction` from `origin` until the belt is
    `target` long. Returns (t, path, pulleys) or None.

    t is the distance along the unit direction, and `direction` must
    point away from the rest of the drive. Two things then hold, and the
    search rests on both: the pulley's distance to every other pulley
    rises with t, so once a position is far enough out to be wrappable
    it stays wrappable; and the belt length rises with t, so the
    position wanted can be bisected for.

    t = lo is normally not wrappable at all - at the centroid of the
    others the pulley is inside one of them and there is no belt - so
    the lower end of the bracket is found before it is used, rather
    than assumed. Returning None means one of two things, and they are
    different: no position on the line can be wrapped, or the shortest
    belt that can be is already longer than the target. The second is
    the one that matters in practice, and it means the standard length
    picked is too short for these pulleys.
    """
    at = _slide_at(pulleys, idx, origin, direction)
    if at is None:
        return None
    # the lower end of the bracket: the first t that has a belt at all
    if at(lo)[0] is None or interference(at(lo)[1], allow):
        inner = slide_inner(pulleys, idx, origin, direction, tol, iters,
                            reach=target, allow=allow)
        if inner is None:
            return None
        lo = inner[0]
    lo_res = at(lo)[0]
    if lo_res is None:
        return None
    if lo_res["length"] > target:
        return None
    if hi is None:
        hi = max(lo + 1.0, target)
        for _ in range(200):
            res = at(hi)[0]
            if res is not None and res["length"] >= target:
                break
            hi *= 2.0
        else:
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
    # At k1 = 1 this is the drive at the point of slipping: the least
    # slack tension that will carry Fp. The installer does not fit it
    # that way - k1 is how much more slack tension than the minimum goes
    # in, Autodesk's "commonly 1.0 up to 1.5". It multiplies the
    # INSTALLED part only. Multiplying F1 as well, which is the obvious
    # thing to write, breaks F1 - F2 = Fp and quietly invents power.
    F2 = (k1 if k1 else 1.0) * Fp / (k - 1.0) + Fc
    F1 = F2 + Fp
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


def max_tension(PR_kW, v):
    """Fmax = PR / v, the over-tensioning limit, in newtons.

    PR comes in as kilowatts because that is how every rating table
    prints it, so the conversion lives here rather than at each call -
    which is where it was missed first time, and produced a maximum
    allowable tension of 0.4 N.
    """
    if v <= 0.0:
        return None
    return PR_kW * 1000.0 / v


# ------------------------------------------------------------ the model
#
# One plain dict the panel edits and this module reads. Same arrangement
# as the gear and bearing generators: no Qt anywhere near the arithmetic,
# and the whole state of a drive is something you can print.

CALC_CHECK = "Strength Check"
CALC_DESIGN = "Design Number of Belts"
CALC_TYPES = (CALC_CHECK, CALC_DESIGN)

LOAD_PST = "Power, Speed -> Torque"
LOAD_PTS = "Power, Torque -> Speed"
LOAD_TSP = "Torque, Speed -> Power"
LOAD_TYPES = (LOAD_PST, LOAD_PTS, LOAD_TSP)

BELT_SKETCH = "Sketch"
BELT_SOLID = "Solid"

PLACE_XY = "Fixed position by coordinates"
PLACE_GEOM = "Fixed position by selected geometry"
PLACE_FREE = "Free sliding position"
PLACE_CTRL = "Controlled sliding position"
PLACE_ROT = "Rotation driven sliding position"
PLACEMENTS = (PLACE_XY, PLACE_GEOM, PLACE_FREE, PLACE_CTRL, PLACE_ROT)
SLIDING = (PLACE_FREE, PLACE_CTRL, PLACE_ROT)

KIND_COMPONENT = "Component"
KIND_EXISTING = "Existing"
KIND_VIRTUAL = "Virtual"
KINDS = (KIND_COMPONENT, KIND_EXISTING, KIND_VIRTUAL)

GROOVED = "Grooved"
FLAT = "Flat"


# The bare friction coefficient behind a 38 degree groove that makes
# the published slip curve's runaway point come out where it does. It is
# not a guess and it is not 0.5: taking 0.5 here puts the effective
# coefficient at 1.5, the tension ratio at 85, and the exploitation
# factor at 0.98 for every drive ever checked.
F_DEFAULT = PHI_RUNAWAY_F_EFF * math.sin(math.radians(38.0) / 2.0)


def new_pulley(x=0.0, y=0.0, dd=100.0, grooved=True, ratio=0.0,
               place=PLACE_XY, kind=KIND_COMPONENT, f=None, inside=True):
    if f is None:
        f = F_DEFAULT
    return {"x": float(x), "y": float(y), "dd": float(dd),
            "type": GROOVED if grooved else FLAT,
            "ratio": float(ratio), "place": place, "kind": kind,
            "f": float(f), "inside": bool(inside), "width": None}


def new_model():
    return {
        "section": "SPA",
        "Ld": None,                # the standard length chosen, mm
        "lock_length": False,
        "belt_as": BELT_SOLID,
        "z": 2,                    # number of belts
        "pulleys": [new_pulley(0.0, 0.0, 100.0, True, 1.0, PLACE_XY),
                    new_pulley(400.0, 0.0, 200.0, True, 1.0, PLACE_FREE)],
        "calc": CALC_CHECK,
        "load": LOAD_PST,
        "P": 7.5,                  # kW
        "n": 1450.0,               # rev/min, driver
        "T": None,                 # N m
        "machine": 1, "hours": 1, "driver_hard": False,
        "ki": 0.0, "ke": 0.0,
        "custom_c2": False, "c2": 1.3,
        "k1": 1.0,                 # tension factor
        "eta_t": 0.98,
        "f_mod": 0.0,
        "mprime": None,            # kg/m - not carried, see SECTIONS_NOTE
        "axis": "Z", "origin": (0.0, 0.0, 0.0), "offset": 0.0,
    }


def _radii(m):
    """The pulleys as the trajectory solver wants them: (x, y, r, sigma).

    A pulley inside the belt loop is wrapped one way and one outside it
    the other, which is the whole reason the solver takes a sign.
    """
    out = []
    for p in m["pulleys"]:
        sg = CCW if p.get("inside", True) else CW
        out.append((p["x"], p["y"], p["dd"] / 2.0, sg))
    return out


def nearest_length(section, L):
    """The standard datum length nearest L, or None if the section has
    no published list here."""
    s = SECTIONS.get(section)
    if not s or not s.get("lengths"):
        return None
    return min(s["lengths"], key=lambda x: abs(x - L))


# The groove angle of each section. There is more than one because a
# small pulley bends the belt hard enough that its flanks splay, so the
# groove is cut narrower to meet them square. The published tables give
# a diameter threshold per section as well; this carries the common
# value and the threshold is a refinement the module does not claim.
#
# It matters more than it looks: the capstan relation divides the
# friction coefficient by sin(beta/2), so 34 degrees instead of 38 is a
# twelve percent change in grip. Taking one number for every section
# would be a twelve percent error carried silently.
GROOVE_ANGLE = {"Z": 34.0, "A": 34.0, "B": 34.0, "C": 34.0,
                "D": 36.0, "E": 36.0,
                "SPZ": 36.0, "SPA": 36.0, "SPB": 36.0, "SPC": 36.0,
                "3V": 38.0, "5V": 38.0, "8V": 38.0}
GROOVE_ANGLE_DEFAULT = 38.0


def groove_angle(section):
    """The groove angle of a section in degrees, following a cogged
    variant back to the section it is cut from."""
    s = SECTIONS.get(section) or {}
    base = s.get("base") or section
    return float(GROOVE_ANGLE.get(section,
                 GROOVE_ANGLE.get(base, GROOVE_ANGLE_DEFAULT)))


def resolve_load(load, P, n, T):
    """The load triple, from whichever two of it are given.

    T = 9550 P / n with P in kW, n in rev/min and T in N m. Returns
    (P, n, T) or None if the two that were given do not determine the
    third. Inventor's Load group offers the same three choices, and the
    point of carrying the choice is that the third field is then output,
    not input: a panel that lets all three be typed lets them disagree.
    """
    try:
        P = float(P or 0.0)
        n = float(n or 0.0)
        T = float(T or 0.0)
    except (TypeError, ValueError):
        return None
    if load == LOAD_PTS:
        if P <= 0.0 or T <= 0.0:
            return None
        return P, 9550.0 * P / T, T
    if load == LOAD_TSP:
        if T <= 0.0 or n <= 0.0:
            return None
        return T * n / 9550.0, n, T
    if P <= 0.0 or n <= 0.0:
        return None
    return P, n, 9550.0 * P / n


def friction_at_speed(f, f_mod, v):
    """The friction coefficient at belt speed v.

        f(v) = f + f_mod v

    Autodesk's Calculation tab carries "Modify friction with belt
    speed"; this is what it modifies. Zero f_mod leaves the coefficient
    alone, which is what the published slip curve assumes. The result is
    floored just above zero: a coefficient driven negative by a large
    f_mod and a fast belt would make the capstan relation return a
    tension ratio below one, which reads as a belt that drives better
    the harder it is pulled backwards.
    """
    return max(1e-4, float(f) + float(f_mod or 0.0) * float(v))


def rim_allowance(section):
    """How far a pulley's rim stands proud of its datum circle, mm.

    _groove_profile cuts the rim to dd/2 + hd, so hd is what sticks out
    past the diameter every other number is quoted on, and it is hd that
    two pulleys collide on - not the datum diameter.
    """
    s = SECTIONS.get(section) or {}
    h = s.get("h") or 10.0
    return float(s.get("hd") or 0.3 * h)


def fit_standard_length(m, idx=None):
    """Pick the nearest standard length and slide a pulley to meet it.

    Inventor: "The generator automatically selects the closest belt
    length and calculates exact center pulley position to accomplish the
    belt length condition."

    Returns a dict in every case. `fit` says which case, and two of
    them are failures that have nothing to do with each other: returning
    None for both, as this once did, left the caller with one message to
    print and a one-in-two chance of printing the true one.

      Ld       the standard datum length chosen, or the locked one
      moved    index of the pulley that was slid, or None
      path     the trajectory of the fitted layout
      pulleys  the fitted layout, as (x, y, r, sigma) tuples
      fit      "exact", "no_slide", "too_short", "no_path" or
               "no_lengths"

    The pulleys come back because the slide moved one of them: the centre
    distance, and the belt the builder draws, belong to where the pulley
    ended up and not to where the user typed it.

    `fit` is the part a caller must not ignore. "exact" means the belt on
    the drive is the belt that was chosen. "no_slide" means no pulley was
    free to move, so the geometry keeps whatever length it had and the
    standard length is only the nearest one on the shelf. "too_short"
    means the chosen length is shorter than the shortest belt that can
    go round these pulleys at any position on the slide - there is no
    drive, and saying so is the only honest answer. "no_path" means the
    pulleys as placed have no common tangent at all: one of them reaches
    inside another. "no_lengths" means the section carries no published
    standard length list here, which is a gap in this module and not a
    fault in the drive - a quite different thing to tell someone.
    """
    pl = _radii(m)
    path = belt_path(pl)
    allow = rim_allowance(m.get("section"))
    if path is None:
        return {"Ld": None, "moved": None, "path": None, "pulleys": pl,
                "fit": "no_path", "clash": interference(pl, allow)}
    if m.get("lock_length") and m.get("Ld"):
        Ld = float(m["Ld"])
    else:
        Ld = nearest_length(m["section"], path["length"])
        if Ld is None:
            return {"Ld": None, "moved": None, "path": path,
                    "pulleys": pl, "fit": "no_lengths",
                    "clash": interference(pl, allow)}
    if idx is None:
        idx = next((i for i, p in enumerate(m["pulleys"])
                    if p.get("place") in SLIDING), None)
    if idx is None:
        return {"Ld": Ld, "moved": None, "path": path, "pulleys": pl,
                "fit": "exact" if abs(path["length"] - Ld) < 1e-6
                else "no_slide",
                "clash": interference(pl, allow)}
    p = m["pulleys"][idx]
    # the slide vector: away from the centroid of the others, which is
    # the direction that lengthens the belt, so the length is monotonic
    # along it and the solve cannot pick the wrong root
    k = max(1, len(m["pulleys"]) - 1)
    ox = sum(q["x"] for j, q in enumerate(m["pulleys"]) if j != idx) / k
    oy = sum(q["y"] for j, q in enumerate(m["pulleys"]) if j != idx) / k
    dx, dy = p["x"] - ox, p["y"] - oy
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        dx, dy = 1.0, 0.0
    nn = math.hypot(dx, dy)
    dx, dy = dx / nn, dy / nn
    # The slide runs outwards from the centroid of the other pulleys,
    # because that is the one direction in which both the clearance and
    # the belt length rise without turning round. Starting at the
    # centroid itself means t = 0 is inside the drive and has no belt,
    # which slide_to_length expects and handles; starting instead from
    # somewhere behind the pulley would put t = 0 on the far side of
    # the others, where the belt is long again and the bracket lies.
    r = slide_to_length(pl, idx, (ox, oy), (dx, dy), Ld, allow=allow)
    if r is None:
        inner = slide_inner(pl, idx, (ox, oy), (dx, dy), reach=Ld,
                            allow=allow)
        return {"Ld": Ld, "moved": None, "path": path, "pulleys": pl,
                "fit": "too_short",
                "L_min": inner[1]["length"] if inner else None,
                "clash": interference(pl, allow)}
    t, res, pp = r
    return {"Ld": Ld, "moved": idx, "path": res, "pulleys": pp,
            "fit": "exact", "clash": interference(pp, allow)}


def transmission(m, path):
    """Speeds, ratios and torques round the drive.

    The first pulley is the driver; the rest are driven or idlers. Slip
    happens at the driver, so every driven pulley sees the same slip -
    that is Autodesk's stated assumption and it is why one number does
    for the whole drive.
    """
    pl = m["pulleys"]
    d1 = pl[0]["dd"]
    n1 = float(m.get("n") or 0.0)
    v = belt_speed(d1, n1)
    out = []
    for i, p in enumerate(pl):
        iT = p["dd"] / d1 if d1 > 0 else None
        out.append({"i": i, "dd": p["dd"], "iT": iT,
                    "ratio": p.get("ratio", 0.0),
                    "wrap": math.degrees(path["wrap"][i])})
    return {"v": v, "n1": n1, "rows": out}


RESULT_ROWS = (
    ("section", "Belt section", "%s", "-"),
    ("Ld", "Belt datum length", "%.0f", "mm"),
    ("npul", "Number of pulleys", "%d", "-"),
    ("z", "Number of belts", "%d", "-"),
    ("C", "Centre distance", "%.2f", "mm"),
    ("L_geom", "Belt length from geometry", "%.2f", "mm"),
    ("turns", "Turning of the belt", "%+.6f", "rev"),
    ("beta", "Arc of contact, small pulley", "%.1f", "deg"),
    ("v", "Belt speed", "%.2f", "m/s"),
    ("v_max", "Maximum belt speed", "%.0f", "m/s"),
    ("fb", "Belt flex frequency", "%.1f", "1/s"),
    ("i", "Transmission ratio", "%.4f", "-"),
    ("iT", "Ideal transmission ratio", "%.4f", "-"),
    ("P", "Power to transmit", "%.3f", "kW"),
    ("n", "Driver speed", "%.1f", "1/min"),
    ("T", "Torque, driver", "%.2f", "N m"),
    ("f", "Friction coefficient used", "%.4f", "-"),
    ("beta_groove", "Groove angle", "%.0f", "deg"),
    ("n2", "Driven pulley speed", "%.1f", "1/min"),
    ("c2", "Service factor", "%.3f", "-"),
    ("Pd", "Design power", "%.3f", "kW"),
    ("Ps", "Basic power rating, one belt", "%.3f", "kW"),
    ("Pa", "Additional power for ratio", "%.3f", "kW"),
    ("c1", "Arc of contact factor", "%.4f", "-"),
    ("c3", "Belt length factor", "%.4f", "-"),
    ("c4", "Number of belts factor", "%.4f", "-"),
    ("c5", "Number of pulleys factor", "%.4f", "-"),
    ("PR", "Belt power rating", "%.3f", "kW"),
    ("cPR", "Resultant service factor", "%.3f", "-"),
    ("z_req", "Number of belts required", "%.2f", "-"),
    ("F1", "Tight side tension", "%.1f", "N"),
    ("F2", "Slack side tension", "%.1f", "N"),
    ("Fp", "Effective pull", "%.1f", "N"),
    ("Fc", "Centrifugal tension", "%.1f", "N"),
    ("Fmax", "Maximum allowable tension", "%.1f", "N"),
    ("phi", "Drive exploitation factor", "%.4f", "-"),
    ("slip", "Belt slip", "%.3f", "%"),
    ("eta", "Total drive efficiency", "%.4f", "-"),
)


def result_values(r):
    """RESULT_ROWS turned into (label, text, unit) triples, skipping rows
    with no value.

    A row that cannot be computed is left out rather than shown as zero.
    Nothing here substitutes a default: if the rating tables do not reach
    the drive, there is no Ps row at all, and the Summary of Messages
    says why.
    """
    out = []
    for key, label, fmt, unit in RESULT_ROWS:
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


def check(m):
    """Run the drive. Returns (results dict, list of messages).

    Anything that cannot be computed from what is carried comes back
    absent rather than guessed: no section data means no rating, and the
    messages say which.
    """
    r, msgs = {}, []
    sec = m.get("section")
    s = SECTIONS.get(sec)
    if s is None:
        return r, ["No belt section is selected."]
    r["section"] = sec
    pl = m["pulleys"]
    r["npul"] = len(pl)
    r["z"] = int(m.get("z") or 1)
    if len(pl) < 2:
        return r, ["A belt drive needs at least two pulleys."]

    fit = fit_standard_length(m)
    r["fit"] = fit["fit"]
    r["clash"] = fit.get("clash") or []
    Ld = fit["Ld"]
    moved, path, fpl = fit["moved"], fit["path"], fit["pulleys"]
    # Whatever happens to the LENGTH, the geometry that is solved is
    # reported. The two are separate questions and a module that throws
    # the first away because it could not answer the second makes the
    # panel say "no solved drive" about a drive it has solved.
    if path is not None:
        r["L_geom"] = path["length"]
        r["path"] = path
        r["pulleys"] = fpl
        r["C"] = math.hypot(fpl[1][0] - fpl[0][0], fpl[1][1] - fpl[0][1])
        r["beta"] = math.degrees(path["wrap"][0])
        r["turns"] = total_turning(fpl, path["wrap"]) / (2.0 * math.pi)
    if fit["fit"] == "no_path":
        msgs.append("The pulleys as placed cannot be wrapped by one belt: "
                    "one of them reaches inside another. Move them apart "
                    "or make one smaller.")
        return r, msgs
    if fit["fit"] == "no_lengths":
        msgs.append(
            "The geometry gives a belt of %.1f mm, but no standard length "
            "list is carried for %s in this module, so there is no belt "
            "to fit it to. That is a gap here and not a fault in the "
            "drive: the ratings, the widths and the minimum pulley for "
            "%s are all carried. The pulleys and the belt path can still "
            "be built, and the belt will be named for the length the "
            "geometry gives. Choose another section, or set the length "
            "yourself with the lock on, to have it rated."
            % (path["length"], sec, sec))
        return r, msgs
    r["Ld"] = Ld
    r["moved"] = moved
    for (i, j, L, need) in r["clash"]:
        msgs.append(
            "Pulleys %d and %d are %.1f mm apart and their rims need "
            "%.1f mm: they are inside one another. The belt below is a "
            "real curve round them, which is exactly why this has to be "
            "said separately - the trajectory is fine and the machine is "
            "not." % (i + 1, j + 1, L, need))
    if fit["fit"] == "too_short":
        r["L_min"] = fit.get("L_min")
        if fit.get("L_min"):
            msgs.append(
                "A %.0f mm belt will not go round these pulleys. With the "
                "sliding pulley run all the way in, the shortest belt "
                "that fits is %.0f mm. Unlock the length, or move a "
                "pulley, or fit a smaller one."
                % (Ld, fit["L_min"]))
        else:
            msgs.append(
                "A %.0f mm belt will not go round these pulleys, and no "
                "position on the slide can be wrapped either. The pulleys "
                "overlap: move them apart or make one smaller." % Ld)
        return r, msgs
    if fit["fit"] == "no_slide":
        msgs.append(
            "The pulleys are all fixed, so the belt is %.1f mm long by "
            "geometry and the nearest standard length is %.0f mm - a "
            "difference of %+.1f mm that the take-up has to absorb. Set "
            "one pulley to a sliding position to have that solved "
            "instead of accommodated."
            % (path["length"], Ld, Ld - path["length"]))
    # The turning invariant as a guard, not just as a test. See
    # total_turning: a wrong-side pulley gives a figure of eight, which
    # solves perfectly and is not a belt.
    turn = r["turns"]
    if abs(abs(turn) - 1.0) > 1e-6:
        msgs.append(
            "The belt as laid out turns through %.3f of a revolution "
            "instead of one, which means it crosses itself: at least one "
            "pulley is wrapped from the wrong side. Nothing below is a "
            "real drive until that is fixed." % turn)
        return r, msgs

    # --- speeds -------------------------------------------------------
    lt = resolve_load(m.get("load", LOAD_PST), m.get("P"), m.get("n"),
                      m.get("T"))
    if lt is None:
        msgs.append(
            "The load is not determined: \"%s\" needs both of the two "
            "figures it is named for. Nothing below the geometry can be "
            "worked out without them."
            % m.get("load", LOAD_PST))
        return r, msgs
    P, n1, T = lt
    r["load"] = m.get("load", LOAD_PST)
    v = belt_speed(pl[0]["dd"], n1)
    r["v"] = v
    r["v_max"] = s["v_max"]
    r["fb"] = flex_frequency(v, Ld, len(pl))
    r["iT"] = pl[1]["dd"] / pl[0]["dd"] if pl[0]["dd"] else None
    r["P"] = P
    r["n"] = n1
    r["T"] = T

    # --- the rating ---------------------------------------------------
    grooved = [p["dd"] for p in pl if p.get("type", GROOVED) == GROOVED]
    if not grooved:
        msgs.append(
            "Every pulley is flat, so nothing drives the belt and nothing "
            "the belt drives: a flat pulley rides on the belt's face and "
            "transmits no torque. The geometry above is real; there is no "
            "drive to rate. Make at least the driver and one driven "
            "pulley grooved.")
        return r, msgs
    dsmall = min(grooved)
    Ps = basic_power_rating(sec, dsmall, n1)
    if Ps is None:
        msgs.append(
            "The published rating tables for %s run from %d to %d mm and "
            "%d to %d rev/min; this drive is outside that, so there is no "
            "power rating. The term in (d n) is cubed, so extrapolating "
            "it would not go gently wrong - the number is withheld rather "
            "than invented."
            % (sec, s["PRB_dia"][0], s["PRB_dia"][-1],
               s["PRB_n"][0], s["PRB_n"][1]))
    else:
        Pa = additional_power_rating(sec, n1, r["iT"])
        c1 = c1_arc_of_contact(r["beta"])
        c3 = c3_belt_length(sec, Ld)
        c4 = c4_number_of_belts(r["z"])
        c5 = c5_number_of_pulleys(len(pl))
        r["Ps"], r["Pa"] = Ps, Pa
        r["c1"], r["c4"], r["c5"] = c1, c4, c5
        if c3 is None:
            c3 = 1.0
            msgs.append(
                "The belt length factor c3 is not published for a %s belt "
                "of %.0f mm, so it has been taken as 1.0. That is the "
                "factor at the base length, not a safe default: a belt "
                "well away from the base length is worth noticeably more "
                "or less than this says." % (sec, Ld))
        r["c3"] = c3
        PR = (Ps + Pa) * c1 * c3 * c4 * c5
        r["PR"] = PR
        if P > 0:
            r["cPR"] = r["z"] * PR / P
        if v > 0:
            r["Fmax"] = max_tension(PR, v)

    # --- the service factor and the belts needed ----------------------
    if m.get("custom_c2"):
        c2 = float(m.get("c2") or 1.0)
    else:
        c2 = service_factor(int(m.get("machine", 0)), int(m.get("hours", 0)),
                            bool(m.get("driver_hard")),
                            float(m.get("ki") or 0.0),
                            float(m.get("ke") or 0.0))
    r["c2"] = c2
    r["Pd"] = c2 * P
    if r.get("PR"):
        r["z_req"] = c2 * P / r["PR"]

    # --- forces, exploitation, slip -----------------------------------
    f0 = pl[0].get("f", F_DEFAULT)
    f = friction_at_speed(f0, m.get("f_mod"), v)
    beta_g = groove_angle(sec)
    r["f"] = f
    r["beta_groove"] = beta_g
    if abs(f - f0) > 1e-9:
        msgs.append(
            "The friction coefficient is being modified with belt speed: "
            "%.4f at rest becomes %.4f at %.1f m/s. Behind a %.0f degree "
            "groove that is an effective %.3f."
            % (f0, f, v, beta_g, f / math.sin(math.radians(beta_g) / 2.0)))
    mp = m.get("mprime")
    if v > 0 and P > 0:
        t = tensions(P * 1000.0 / max(1, r["z"]), v, path["wrap"][0],
                     f, beta_g, float(mp or 0.0),
                     float(m.get("k1") or 1.0))
        if t:
            F1, F2, Fp, Fc, _k = t
            r["F1"], r["F2"], r["Fp"], r["Fc"] = F1, F2, Fp, Fc
            phi = exploitation(Fp, F1, F2)
            r["phi"] = phi
            sl = slip(phi)
            if sl is None:
                msgs.append(
                    "The drive is asking for more than the belt can hold: "
                    "the exploitation factor is %.3f, past the %.3f where "
                    "the published slip curve runs away. The belt would "
                    "slip rather than drive. More wrap, more belts or a "
                    "larger section." % (phi, PHI_RUNAWAY))
            else:
                r["slip"] = sl * 100.0
                r["eta"] = efficiency(float(m.get("eta_t") or 1.0), sl)
                if r["iT"]:
                    r["i"] = r["iT"] / (1.0 - sl)
                    r["n2"] = driven_speed(n1, r["i"], 0.0)
    # Autodesk's over-tensioning inspection: the belt may not be pulled
    # harder than the power it is rated to carry implies.
    if r.get("Fmax") and r.get("F1") and r["F1"] > r["Fmax"]:
        msgs.append(
            "Over-tensioned: the tight side is %.0f N against the %.0f N "
            "the rating allows. A belt pulled this hard will not slip, it "
            "will fail in the cords, and it will load the shafts and "
            "bearings with it. Lower the tension factor or add a belt."
            % (r["F1"], r["Fmax"]))
    if mp is None:
        msgs.append(
            "Belt mass per metre is not carried for any section here, so "
            "the centrifugal tension is being taken as zero. At %.1f m/s "
            "that understates the tight side; put the figure from your "
            "maker's table in to get it right." % v)

    # --- the verdict ---------------------------------------------------
    if m.get("calc") == CALC_DESIGN:
        if r.get("z_req"):
            need = int(math.ceil(r["z_req"] - 1e-9))
            msgs.append("%d belts are needed (%.2f before rounding up)."
                        % (need, r["z_req"]))
            r["z_design"] = need
    else:
        if r.get("cPR") is not None:
            r["pass"] = r["cPR"] >= c2
            if not r["pass"]:
                msgs.append(
                    "Strength check FAILS: the resultant service factor is "
                    "%.3f against the %.3f this duty needs. %d belts carry "
                    "%.2f kW and the drive asks %.2f kW."
                    % (r["cPR"], c2, r["z"], r["z"] * r["PR"], P))

    # --- the things that fail on their own ------------------------------
    if v > s["v_max"]:
        msgs.append("Belt speed is %.1f m/s, over the %d m/s this section "
                    "is rated for." % (v, s["v_max"]))
    if r.get("fb") and r["fb"] > FB_MAX:
        msgs.append("The belt flexes %.0f times a second, over the %d that "
                    "is usually taken as the limit; it will heat and fail "
                    "early however good the power check looks."
                    % (r["fb"], FB_MAX))
    dmin = s["dd_min"]
    small = min(p["dd"] for p in pl if p.get("type", GROOVED) == GROOVED)
    if small < dmin:
        msgs.append("The smallest grooved pulley is %.0f mm, under the %d "
                    "mm recommended for %s. The belt is being bent tighter "
                    "than its section likes." % (small, dmin, sec))
    lo, hi = centre_range(pl[0]["dd"], pl[1]["dd"])
    if not (lo <= r["C"] <= hi):
        msgs.append("The centre distance %.0f mm is outside the "
                    "recommended %.0f to %.0f mm. %s"
                    % (r["C"], lo, hi, C_RANGE_NOTE.split(". ", 1)[-1]))
    if sum(1 for p in pl if p.get("type", GROOVED) == GROOVED) == 0:
        msgs.append("At least one pulley has to be grooved; a belt cannot "
                    "be driven by flat pulleys alone.")
    return r, msgs


FB_MAX = 100
