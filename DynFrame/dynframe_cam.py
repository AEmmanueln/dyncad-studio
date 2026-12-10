# -*- coding: utf-8 -*-
"""Disc cam engine for DynFrame.

Pure maths: no FreeCAD, no Qt, no drawing. Everything the Disc Cam
Component Generator needs to answer a question is in here, so it can be
checked against closed forms without a CAD kernel in the room.

The motion functions, the force chain and the specific-pressure formula are
Autodesk Inventor's, from the Engineer's Handbook page "Cam Calculation
Formulas" (GUID-944089A6-3061-405A-B250-0C774C474C5E). That page states a
table of maximum relative values for the eleven motions; `MAX_RELATIVE`
below carries it verbatim, and tests/validate.py measures every law against
it. Two of the published formulas are wrong on the page and are corrected
here; each correction is named at the formula and proved by integration.

Units, kept to throughout:

    lengths             mm
    cam angle           degrees for positions, radians inside the geometry
    speed               m/s           acceleration m/s^2      pulse m/s^3
    force               N             torque Nmm              pressure MPa
    cam speed           revolutions per second

Inventor's speed input is omega in revolutions per second: that is what
makes 360*omega/dl come out in 1/s in its speed formula, and what makes
omega the reciprocal of its Cycle Time. The panel shows rpm and converts.
"""

import math

# --------------------------------------------------------------------------
# Motion functions
# --------------------------------------------------------------------------
#
# Each law is a normalised lift f_y(z) on z in [0, 1], with f_v = df_y/dz,
# f_a = d2f_y/dz2 and f_j = d3f_y/dz3. The segment then scales them:
#
#     y_i = h0 + dh f_y(z)                                      [mm]
#     v_i = dh/1000 * (360 w / dl)   * f_v(z)                   [m/s]
#     a_i = dh/1000 * (360 w / dl)^2 * f_a(z)                   [m/s^2]
#     j_i = dh/1000 * (360 w / dl)^3 * f_j(z)                   [m/s^3]
#
# with z = (phi - l0)/dl, dl the segment's angular length in degrees and w
# the cam speed in rev/s. Those four are Inventor's, from the page named
# above; the first is in its text and the other three were only in pictures.

LAW_CYCLOIDAL = "Cycloidal (extended sinusoidal)"
LAW_HARMONIC = "Harmonic (sinusoidal)"
LAW_LINEAR = "Linear"
LAW_PARABOLIC = "Parabolic (Polynomial of 2nd degree)"
LAW_PARA_LINEAR = "Parabolic with linear part"
LAW_POLY3 = "Polynomial of 3rd degree (cubic parabola)"
LAW_POLY4 = "Polynomial of 4th degree"
LAW_POLY5 = "Polynomial of 5th degree"
LAW_POLY7 = "Polynomial of 7th degree"
LAW_NSPOLY5_1 = "Nonsymmetric Polynomial of 5th degree - part 1"
LAW_NSPOLY5_2 = "Nonsymmetric Polynomial of 5th degree - part 2"
LAW_DHARM_1 = "Double Harmonic - part 1"
LAW_DHARM_2 = "Double Harmonic - part 2"

#: The motion list in the order the handbook prints it. The last four are
#: the two "requires combination of part 1 and part 2" motions, which have
#: to be two entries because a segment carries one law: part 1 ends with
#: acceleration still on and part 2 starts with the same acceleration, so a
#: rise on part 1 followed by a fall on part 2 reverses the follower with no
#: step in acceleration and no dwell. That is the forced lift reversion the
#: page names, and it is only reachable if both parts can be chosen.
LAWS = (LAW_CYCLOIDAL, LAW_HARMONIC, LAW_LINEAR, LAW_PARABOLIC,
        LAW_PARA_LINEAR, LAW_POLY3, LAW_POLY4, LAW_POLY5, LAW_POLY7,
        LAW_NSPOLY5_1, LAW_NSPOLY5_2, LAW_DHARM_1, LAW_DHARM_2)

#: Laws that read the reverse ratio k_r, and those that read the linear
#: part ratio k_l. Inventor greys both fields for every other motion.
LAWS_KR = (LAW_PARABOLIC, LAW_PARA_LINEAR)
LAWS_KL = (LAW_PARA_LINEAR,)

KR_MIN, KR_MAX = 0.01, 0.99
KL_MIN, KL_MAX = 0.0, 0.99

#: "Comparison of maximal relative values" exactly as the handbook prints
#: it: max |f_v|, max |f_a|, max |f_j| over z in [0, 1], with None for the
#: infinite values the page writes as a lemniscate. Nothing in the engine
#: reads this table - it is here so tests/validate.py can hold every law
#: against a number DynFrame did not choose.
MAX_RELATIVE = {
    LAW_CYCLOIDAL: (2.0, 6.28, 39.5),
    LAW_HARMONIC: (1.57, 4.93, 15.5),
    LAW_LINEAR: (1.0, None, None),
    LAW_PARABOLIC: (2.0, 4.0, None),
    LAW_POLY3: (1.5, 6.0, 12.0),
    LAW_POLY4: (2.0, 6.0, 48.0),
    LAW_POLY5: (1.88, 5.77, 60.0),
    LAW_POLY7: (2.19, 7.51, 52.5),
    LAW_NSPOLY5_1: (1.73, 6.67, 40.0),
    LAW_NSPOLY5_2: (1.73, 6.67, 40.0),
    LAW_DHARM_1: (2.04, 9.87, 42.4),
    LAW_DHARM_2: (2.04, 9.87, 42.4),
}

_PI = math.pi
_TWOPI = 2.0 * math.pi


def _clamp01(z):
    return 0.0 if z < 0.0 else (1.0 if z > 1.0 else float(z))


def _parabolic(z, kr):
    """Parabolic, Inventor's nonsymmetrical form; k_r = 0.5 is its
    symmetrical one and the two agree exactly there, so only one is coded.

        z <= kr :  f_y = z^2/kr,          f_v = 2z/kr,       f_a =  2/kr
        z >= kr :  f_y = 1-(1-z)^2/(1-kr), f_v = 2(1-z)/(1-kr), f_a = -2/(1-kr)

    The pulse is a pair of Dirac spikes; the handbook says plainly that the
    calculation cannot carry an infinite value and uses zero, and so does
    this. That is a stated substitution, not a result: `MAX_RELATIVE` keeps
    the pulse as None for this law so nothing reports a pulse of 0 as if it
    were the real one."""
    kr = min(KR_MAX, max(KR_MIN, float(kr)))
    if z <= kr:
        return z * z / kr, 2.0 * z / kr, 2.0 / kr, 0.0
    u = 1.0 - z
    d = 1.0 - kr
    return 1.0 - u * u / d, 2.0 * u / d, -2.0 / d, 0.0


def _parabolic_linear(z, kr, kl):
    """Parabolic with a linear part in the middle.

        kz = 1 + kl/(1-kl)      kh = (1-kl)/(1+kl)

        z in [0, kr/kz]            f_y = kh z^2 kz^2 / kr
        z in [kr/kz, kr/kz+kl]     f_y = (z - 0.5 kr/kz) 2/(1+kl)
        z in [kr/kz+kl, 1]         f_y = 1 - kh (1-z)^2 kz^2 / (1-kr)

    The page writes the middle band's upper edge as "r/kz + kl"; kz = 1/(1-kl)
    makes kr/kz = kr(1-kl), and only "kr/kz + kl" joins the three pieces
    with no step in lift or speed, so the missing k is a typo. The joins are
    checked in tests/validate.py rather than taken on trust."""
    kr = min(KR_MAX, max(KR_MIN, float(kr)))
    kl = min(KL_MAX, max(KL_MIN, float(kl)))
    kz = 1.0 + kl / (1.0 - kl)
    kh = (1.0 - kl) / (1.0 + kl)
    za = kr / kz
    zb = za + kl
    if z <= za:
        c = kh * kz * kz / kr
        return c * z * z, 2.0 * c * z, 2.0 * c, 0.0
    if z <= zb:
        c = 2.0 / (1.0 + kl)
        return (z - 0.5 * za) * c, c, 0.0, 0.0
    u = 1.0 - z
    c = kh * kz * kz / (1.0 - kr)
    return 1.0 - c * u * u, 2.0 * c * u, -2.0 * c, 0.0


def _poly4(z):
    """Polynomial of the 4th degree, Inventor's two-piece form.

        z <= 0.5:  f_y = (1-z) 8z^3      f_j = 48 - 192z
        z >= 0.5:  f_y = 1 - 8z(1-z)^3   f_j = 192z - 144

    The handbook prints the second pulse as 194z - 144. It is a typo:
    f_a = (48 - 96z)(1 - z) = 96z^2 - 144z + 48, whose derivative is
    192z - 144, and only 192 makes the pulse join the first piece at
    z = 0.5 (both give -48) and reach +48 at z = 1, which is the 48 the
    page's own comparison table quotes for this motion. 194 would give
    50 at z = 1 and would not match the table it is printed beside."""
    if z <= 0.5:
        return ((1.0 - z) * 8.0 * z ** 3,
                (24.0 - 32.0 * z) * z * z,
                (48.0 - 96.0 * z) * z,
                48.0 - 192.0 * z)
    u = 1.0 - z
    return (1.0 - 8.0 * z * u ** 3,
            (32.0 * z - 8.0) * u * u,
            (48.0 - 96.0 * z) * u,
            192.0 * z - 144.0)


def _nspoly5(z):
    """Nonsymmetric polynomial of the 5th degree, part 2.

        f_y = (8z^3 - 15z^2 + 10) z^2 / 3
        f_v = (2z^3 - 3z^2 + 1) z 20/3
        f_a = (8z^3 - 9z^2 + 1) 20/3
        f_j = (4z^2 - 3z) 40

    It starts with acceleration 20/3 already on and ends at rest with zero
    acceleration: that is the forced reversion."""
    return ((8.0 * z ** 3 - 15.0 * z * z + 10.0) * z * z / 3.0,
            (2.0 * z ** 3 - 3.0 * z * z + 1.0) * z * 20.0 / 3.0,
            (8.0 * z ** 3 - 9.0 * z * z + 1.0) * 20.0 / 3.0,
            (4.0 * z * z - 3.0 * z) * 40.0)


def _dharmonic(z):
    """Double harmonic, part 2.

        f_y = 1 - cos(0.5 pi z)^4
        f_v = pi (0.5 sin(pi z) + 0.25 sin(2 pi z))
        f_a = 0.5 pi^2 (cos(pi z) + cos(2 pi z))
        f_j = -pi^3 (0.5 sin(pi z) + sin(2 pi z))
    """
    c = math.cos(0.5 * _PI * z)
    s1, s2 = math.sin(_PI * z), math.sin(_TWOPI * z)
    return (1.0 - c ** 4,
            _PI * (0.5 * s1 + 0.25 * s2),
            0.5 * _PI ** 2 * (math.cos(_PI * z) + math.cos(_TWOPI * z)),
            -_PI ** 3 * (0.5 * s1 + s2))


def _mirror(f):
    """A law's part 1 from its part 2.

    Part 1 is part 2 read backwards and upside down: f1(z) = 1 - f2(1-z).
    Differentiating three times in z gives +f_v(1-z), -f_a(1-z), +f_j(1-z),
    which is exactly what the handbook prints for both part 1 formulas, so
    the pair is one function and no second transcription can drift from it."""
    def g(z):
        y, v, a, j = f(1.0 - z)
        return 1.0 - y, v, -a, j
    return g


_nspoly5_1 = _mirror(_nspoly5)
_dharmonic_1 = _mirror(_dharmonic)


def motion(law, z, kr=0.5, kl=0.0, table=None):
    """(f_y, f_v, f_a, f_j) of one of Inventor's motions at relative
    position z in [0, 1]. `table` carries a user motion added through Add
    Motion; when it is given, `law` is only its name."""
    z = _clamp01(z)
    if table is not None:
        return table_motion(table, z)
    if law == LAW_CYCLOIDAL:
        w = _TWOPI * z
        return (z - 0.5 / _PI * math.sin(w),
                1.0 - math.cos(w),
                _TWOPI * math.sin(w),
                4.0 * _PI ** 2 * math.cos(w))
    if law == LAW_HARMONIC:
        return (0.5 * (1.0 - math.cos(_PI * z)),
                0.5 * _PI * math.sin(_PI * z),
                0.5 * _PI ** 2 * math.cos(_PI * z),
                -0.5 * _PI ** 3 * math.sin(_PI * z))
    if law == LAW_LINEAR:
        # The handbook: at z = 0 and z = 1 the true acceleration and pulse
        # are infinite, and the calculation uses zero. MAX_RELATIVE keeps
        # both as None so no report quotes the substitute as a result.
        return z, 1.0, 0.0, 0.0
    if law == LAW_PARABOLIC:
        return _parabolic(z, kr)
    if law == LAW_PARA_LINEAR:
        return _parabolic_linear(z, kr, kl)
    if law == LAW_POLY3:
        return ((3.0 - 2.0 * z) * z * z,
                (6.0 - 6.0 * z) * z,
                6.0 - 12.0 * z,
                -12.0)
    if law == LAW_POLY4:
        return _poly4(z)
    if law == LAW_POLY5:
        return ((6.0 * z * z - 15.0 * z + 10.0) * z ** 3,
                (z * z - 2.0 * z + 1.0) * 30.0 * z * z,
                (2.0 * z * z - 3.0 * z + 1.0) * 60.0 * z,
                (6.0 * z * z - 6.0 * z + 1.0) * 60.0)
    if law == LAW_POLY7:
        return ((-20.0 * z ** 3 + 70.0 * z * z - 84.0 * z + 35.0) * z ** 4,
                (-z ** 3 + 3.0 * z * z - 3.0 * z + 1.0) * 140.0 * z ** 3,
                (-2.0 * z ** 3 + 5.0 * z * z - 4.0 * z + 1.0) * 420.0 * z * z,
                (-5.0 * z ** 3 + 10.0 * z * z - 6.0 * z + 1.0) * 840.0 * z)
    if law == LAW_NSPOLY5_1:
        return _nspoly5_1(z)
    if law == LAW_NSPOLY5_2:
        return _nspoly5(z)
    if law == LAW_DHARM_1:
        return _dharmonic_1(z)
    if law == LAW_DHARM_2:
        return _dharmonic(z)
    raise ValueError("unknown motion function: %r" % (law,))


# --------------------------------------------------------------------------
# User motions (Add Motion)
# --------------------------------------------------------------------------

def parse_motion_file(text):
    """A user motion from the two-column file the Add Motion dialog takes.

    Inventor's rules, from its help: two columns separated by a tab, a
    semicolon or a vertical bar; the first value must be 0 and the last 1,
    and a last value that is not 1 scales the whole column by 1/last; the
    positions must ascend. Returns (rows, notes) or (None, notes)."""
    rows = []
    notes = []
    for ln, raw in enumerate(str(text).splitlines(), 1):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        for sep in ("\t", ";", "|", ","):
            if sep in s:
                parts = [p for p in s.split(sep) if p.strip() != ""]
                break
        else:
            parts = s.split()
        if len(parts) < 2:
            notes.append("line %d is not two columns: %r" % (ln, raw[:40]))
            return None, notes
        try:
            rows.append((float(parts[0]), float(parts[1])))
        except ValueError:
            notes.append("line %d is not two numbers: %r" % (ln, raw[:40]))
            return None, notes
    if len(rows) < 2:
        notes.append("a motion needs at least two points; this file has %d."
                     % len(rows))
        return None, notes
    for i in range(1, len(rows)):
        if rows[i][0] <= rows[i - 1][0]:
            notes.append("the first column must ascend; it does not at "
                         "row %d (%g after %g)."
                         % (i + 1, rows[i][0], rows[i - 1][0]))
            return None, notes
    x0, xn = rows[0][0], rows[-1][0]
    if abs(x0) > 1e-12:
        notes.append("the first position must be 0; it is %g." % x0)
        return None, notes
    if abs(xn - 1.0) > 1e-12:
        if xn <= 0.0:
            notes.append("the last position must be above 0; it is %g." % xn)
            return None, notes
        rows = [(x / xn, y) for (x, y) in rows]
        notes.append("the last position was %g, so every position was "
                     "scaled by 1/%g to reach 1." % (xn, xn))
    y0, yn = rows[0][1], rows[-1][1]
    if abs(yn - y0) < 1e-12:
        notes.append("the motion starts and ends at the same lift, so it "
                     "lifts nothing.")
        return None, notes
    rows = [(x, (y - y0) / (yn - y0)) for (x, y) in rows]
    return rows, notes


def table_motion(rows, z):
    """(f_y, f_v, f_a, f_j) of a user motion at z.

    The table states the lift only, so the three derivatives are differences
    of it, not formulas: a user motion is as smooth as the points it was
    given and no smoother, and a coarse table will show a ragged pulse. That
    is the table's property, not noise to be filtered away."""
    z = _clamp01(z)
    n = len(rows)

    def val(t):
        t = _clamp01(t)
        lo, hi = 0, n - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if rows[mid][0] <= t:
                lo = mid
            else:
                hi = mid
        x0, y0 = rows[lo]
        x1, y1 = rows[hi]
        if x1 - x0 < 1e-15:
            return y0
        return y0 + (y1 - y0) * (t - x0) / (x1 - x0)

    h = 1.0 / max(8.0, 4.0 * n)
    t = min(1.0 - 2.0 * h, max(2.0 * h, z))
    y = val(z)
    v = (val(t + h) - val(t - h)) / (2.0 * h)
    a = (val(t + h) - 2.0 * val(t) + val(t - h)) / (h * h)
    j = (val(t + 2 * h) - 2.0 * val(t + h) + 2.0 * val(t - h)
         - val(t - 2 * h)) / (2.0 * h ** 3)
    return y, v, a, j


# --------------------------------------------------------------------------
# Segments
# --------------------------------------------------------------------------
#
# A segment is Inventor's: a motion function, a start and end cam position
# in degrees and a start and end lift in mm, plus k_r and k_l where the
# motion reads them. Segments tile the revolution end to end, so only the
# end of each one is ever edited and `chain` carries the ends forward.

def new_segment(law=LAW_CYCLOIDAL, l=90.0, hmax=10.0, kr=0.5, kl=0.0):
    return {"law": law, "l0": 0.0, "l": float(l), "h0": 0.0,
            "hmax": float(hmax), "kr": float(kr), "kl": float(kl),
            "table": None}


def chain(segs, h_start=0.0):
    """Make the segment list consistent: every segment starts where the one
    before it ended, in both cam position and lift. Returns the list."""
    pos = 0.0
    lift = float(h_start)
    for s in segs:
        s["l0"] = pos
        s["h0"] = lift
        if s["l"] <= s["l0"]:
            s["l"] = s["l0"] + 1e-9
        pos = s["l"]
        lift = s["hmax"]
    return segs


def span(segs):
    """Total cam angle the segments cover, in degrees."""
    return (segs[-1]["l"] - segs[0]["l0"]) if segs else 0.0


def segment_at(segs, phi):
    """(index, z) of the segment holding cam position phi in degrees. The
    revolution wraps, so 360 and 0 are the same place."""
    if not segs:
        return None, 0.0
    total = span(segs)
    if total <= 0.0:
        return None, 0.0
    p = math.fmod(float(phi) - segs[0]["l0"], total)
    if p < 0.0:
        p += total
    p += segs[0]["l0"]
    for i, s in enumerate(segs):
        if p < s["l"] or i == len(segs) - 1:
            dl = s["l"] - s["l0"]
            return i, (0.0 if dl <= 0.0 else (p - s["l0"]) / dl)
    return len(segs) - 1, 1.0


def lift(segs, phi):
    """(y, dy/dphi, d2y/dphi2, idx, z, fv, fa, fj) at cam position phi.

    y is in mm; the two derivatives are per RADIAN of cam angle, which is
    what the geometry wants. The motion functions are differentiated in z,
    so each derivative picks up a factor 180/(pi dl) from dz/dphi."""
    i, z = segment_at(segs, phi)
    if i is None:
        return 0.0, 0.0, 0.0, None, 0.0, 0.0, 0.0, 0.0
    s = segs[i]
    dl = s["l"] - s["l0"]
    dh = s["hmax"] - s["h0"]
    fy, fv, fa, fj = motion(s["law"], z, s.get("kr", 0.5), s.get("kl", 0.0),
                            s.get("table"))
    k = 180.0 / (_PI * dl) if dl > 0.0 else 0.0
    return (s["h0"] + dh * fy, dh * fv * k, dh * fa * k * k,
            i, z, fv, fa, fj)


def derivatives(segs, phi, rev_s):
    """Inventor's speed, acceleration and pulse at cam position phi, in
    m/s, m/s^2 and m/s^3, for a cam turning at rev_s revolutions a second.

        v = dh/1000 (360 w / dl)   f_v        a = ... ^2 f_a
                                                j = ... ^3 f_j
    """
    i, z = segment_at(segs, phi)
    if i is None:
        return 0.0, 0.0, 0.0
    s = segs[i]
    dl = s["l"] - s["l0"]
    dh = s["hmax"] - s["h0"]
    if dl <= 0.0:
        return 0.0, 0.0, 0.0
    _fy, fv, fa, fj = motion(s["law"], z, s.get("kr", 0.5), s.get("kl", 0.0),
                             s.get("table"))
    k = 360.0 * float(rev_s) / dl
    return (dh / 1000.0 * k * fv,
            dh / 1000.0 * k * k * fa,
            dh / 1000.0 * k ** 3 * fj)


# --------------------------------------------------------------------------
# Follower geometry
# --------------------------------------------------------------------------

FOLLOWER_TRANSLATING = "Translating"
FOLLOWER_SWINGING = "Swinging Arm"
SHAPE_CYLINDER = "Cylinder"
SHAPE_SPHERE = "Sphere"
PATH_INNER = "Inner"
PATH_OUTER = "Outer"
PATH_BOTH = "Both"
DIR_CW = "Clockwise"
DIR_CCW = "Counterclockwise"
KIND_COMPONENT = "Component"
KIND_NO_MODEL = "No Model"


def _perp(v):
    return (-v[1], v[0])


def pivot(m):
    """Where the swinging arm's pivot sits, in the fixed frame.

    The roller centre starts at the top of the cam, a distance r0 + rr from
    the cam axis, exactly as it does for a translating follower; the pivot
    is then the point at `Pivot Distance` from the cam axis and `Arm Length`
    from that roller centre, taken on the +x side so the arm reaches back
    over the cam the way Inventor's picture draws it. Returns None when no
    such point exists, which is the honest answer when the arm cannot reach
    from the pivot to the cam."""
    y = float(m.get("y", 0.0))
    la = float(m.get("la", 0.0))
    rp = float(m.get("r0", 0.0)) + float(m.get("rr", 0.0))
    if y <= 0.0 or la <= 0.0 or rp <= 0.0:
        return None
    # pivot P: |P| = y, |P - (0, rp)| = la
    if y + la < rp - 1e-12 or abs(y - la) > rp + 1e-12:
        return None
    py = (y * y + rp * rp - la * la) / (2.0 * rp)
    r2 = y * y - py * py
    if r2 < -1e-9:
        return None
    px = math.sqrt(max(0.0, r2))
    return (px, py)


def centre(m, s):
    """The roller centre in the fixed frame at lift s, with its first and
    second derivatives taken with respect to the lift itself.

    Returns (C, dC/ds, d2C/ds2). Everything downstream turns those into
    derivatives with respect to the cam angle by the chain rule, so there
    is exactly one place that knows how a follower is mounted."""
    if m.get("follower", FOLLOWER_TRANSLATING) == FOLLOWER_SWINGING:
        P = m.get("_pivot") or pivot(m)
        if P is None:
            return None
        la = float(m["la"])
        rp = float(m.get("r0", 0.0)) + float(m.get("rr", 0.0))
        th0 = math.atan2(rp - P[1], 0.0 - P[0])       # arm to the roller
        # which way round the pivot takes the roller away from the cam axis
        d = -P[0] * math.sin(th0) + P[1] * math.cos(th0)
        sg = 1.0 if d > 0.0 else -1.0
        th = th0 + sg * float(s) / la
        u = (math.cos(th), math.sin(th))
        up = (-math.sin(th), math.cos(th))
        C = (P[0] + la * u[0], P[1] + la * u[1])
        dC = (sg * up[0], sg * up[1])
        d2C = (-u[0] / la, -u[1] / la)
        return C, dC, d2C
    e = float(m.get("e", 0.0))
    rp = float(m.get("r0", 0.0)) + float(m.get("rr", 0.0))
    if rp * rp - e * e <= 0.0:
        return None
    s0 = math.sqrt(rp * rp - e * e)
    return (e, s0 + float(s)), (0.0, 1.0), (0.0, 0.0)


def _frame(m, segs, phi):
    """The whole local picture at one cam position: roller centre, its
    motion, the contact normal, the pressure angle and the curvature.

    One construction serves both follower types. Writing the cam-frame
    pitch curve as Q(phi) = R(-sigma phi) C(phi), its tangent is
    R(-sigma phi) W with

        W = C' - sigma J C,          J = [[0,-1],[1,0]]

    so W is the contact point's velocity relative to the cam, written in
    the fixed frame. A rotation changes neither lengths nor angles, so the
    contact normal in the fixed frame is simply perpendicular to W, and the
    pitch curve's curvature can be read off W and

        Z = C'' - 2 sigma J C' - C

    without ever rotating anything. The pressure angle is then the angle
    between that normal and the direction the follower is free to move in.

    For a translating follower this reduces to Inventor's
    tan(gamma) = (ds/dphi - e)/(s0 + s) exactly; tests/validate.py holds the
    two against each other rather than assuming it."""
    s, dsdp, d2sdp2, idx, z, fv, fa, fj = lift(segs, phi)
    out = centre(m, s)
    if out is None:
        return None
    C, dCds, d2Cds2 = out
    # chain rule: d/dphi = dC/ds * s'   and   d2C/dphi2 = dC/ds s'' + d2C/ds2 s'^2
    Cp = (dCds[0] * dsdp, dCds[1] * dsdp)
    Cpp = (dCds[0] * d2sdp2 + d2Cds2[0] * dsdp * dsdp,
           dCds[1] * d2sdp2 + d2Cds2[1] * dsdp * dsdp)
    sg = -1.0 if m.get("dir", DIR_CCW) == DIR_CW else 1.0
    JC = (-C[1], C[0])
    JCp = (-Cp[1], Cp[0])
    W = (Cp[0] - sg * JC[0], Cp[1] - sg * JC[1])
    Z = (Cpp[0] - 2.0 * sg * JCp[0] - C[0],
         Cpp[1] - 2.0 * sg * JCp[1] - C[1])
    wl = math.hypot(W[0], W[1])
    if wl < 1e-12:
        return None
    n = _perp(W)
    n = (n[0] / wl, n[1] / wl)
    if n[0] * C[0] + n[1] * C[1] < 0.0:        # point it away from the axis
        n = (-n[0], -n[1])
    d = (dCds[0], dCds[1])                     # direction of rising lift
    dl_ = math.hypot(d[0], d[1]) or 1.0
    d = (d[0] / dl_, d[1] / dl_)
    # Multiplied by sigma so that turning the cam the other way mirrors the
    # geometry and changes no scalar result: with the rotation reversed the
    # parameter runs backwards round the pitch curve, which flips the sign
    # of both the pressure angle and the curvature although the cam is the
    # same shape read in a mirror.
    gam = sg * math.atan2(d[0] * n[1] - d[1] * n[0],
                          d[0] * n[0] + d[1] * n[1])
    # Curvature of the pitch curve, signed. Z x W rather than W x Z so that
    # a plain dwell arc of radius R comes out as +R: positive is the convex
    # case, where the centre of curvature lies on the cam side of the
    # contact and the roller has to climb over the bulge. A concave stretch
    # comes out negative. tests/validate.py holds the sign against the
    # polar formula, which has the same convention.
    cross = Z[0] * W[1] - Z[1] * W[0]
    rho = float("inf") if abs(cross) < 1e-15 else sg * wl ** 3 / cross
    return {"phi": phi, "s": s, "dsdp": dsdp, "d2sdp2": d2sdp2,
            "C": C, "n": n, "gamma": gam, "rho": rho, "idx": idx, "z": z,
            "sigma": sg, "W": W, "Z": Z}


def profile_point(m, fr, side):
    """The cam surface under a roller whose centre and contact normal are
    in `fr`. `side` is +1 for the outer flank (the roller rides on the
    outside of the cam, so the surface is a roller radius IN from the
    centre) and -1 for the inner flank.

    The offset is along the contact normal, never along the radius. The two
    agree wherever the pitch curve is an arc about the cam axis - at every
    dwell - and part company by rr(1 - cos gamma) in between, which is
    1.3 mm on a 10 mm roller at 30 degrees. A cam cut to the radial offset
    lifts its follower early and by the wrong amount."""
    rr = float(m.get("rr", 0.0))
    C, n = fr["C"], fr["n"]
    k = -rr if side > 0 else rr
    return (C[0] + k * n[0], C[1] + k * n[1])


def to_cam(m, phi, p):
    """A fixed-frame point written in the cam's own coordinates."""
    sg = -1.0 if m.get("dir", DIR_CCW) == DIR_CW else 1.0
    a = -sg * math.radians(phi)
    ca, sa = math.cos(a), math.sin(a)
    return (ca * p[0] - sa * p[1], sa * p[0] + ca * p[1])


def profile_radius(m, rho, side):
    """Radius of curvature of the cut surface, signed the same way as the
    pitch curve's: positive convex, negative concave.

    Offsetting a curve by rr towards its own centre of curvature takes rr
    off the radius, so the outer flank is rho - rr and the inner one
    rho + rr. When the result changes sign the offset has folded back
    through itself: that is undercut, and `check` names it."""
    if rho == float("inf"):
        return float("inf")
    rr = float(m.get("rr", 0.0))
    return rho - rr if side > 0 else rho + rr


# --------------------------------------------------------------------------
# Contact pressure
# --------------------------------------------------------------------------

def _elliptic_KE(e2):
    """Complete elliptic integrals K and E of modulus squared e2, by the
    arithmetic-geometric mean. Exact to machine precision in a handful of
    iterations, and no table to get wrong."""
    e2 = min(1.0 - 1e-16, max(0.0, float(e2)))
    a, b, c = 1.0, math.sqrt(1.0 - e2), math.sqrt(e2)
    s = 0.5 * c * c
    w = 1.0
    for _ in range(60):
        if abs(c) < 1e-17:
            break
        a, b, c = 0.5 * (a + b), math.sqrt(a * b), 0.5 * (a - b)
        s += w * c * c
        w *= 2.0
    K = _PI / (2.0 * a)
    return K, K * (1.0 - s)


def contact_stiffness(E1, mu1, E2, mu2):
    """1/E* = (1-mu1^2)/E1 + (1-mu2^2)/E2, the elastic term both Hertz
    formulas divide by. Returns E* in MPa, or None if either material is
    not usable."""
    if E1 <= 0.0 or E2 <= 0.0:
        return None
    d = (1.0 - mu1 * mu1) / E1 + (1.0 - mu2 * mu2) / E2
    if d <= 0.0:
        return None
    return 1.0 / d


def hertz_line(Fn, b, rr, rc, E1, mu1, E2, mu2):
    """Inventor's specific pressure, for a cylindrical roller.

        p = sqrt( Fn/(pi b) (1/rk - 1/rci) / ((1-m1^2)/E1 + (1-m2^2)/E2) )

    with b = min(cam width, roller width). The page's 1/rk - 1/rci is the
    textbook line contact 1/R = 1/r1 + 1/r2 written with rci carrying the
    opposite sign to the one used here, so this takes rc positive for a
    convex cam and adds. A roller sitting in a concave stretch wider than
    itself has no Hertzian line contact at all; that returns None rather
    than a number, because there is no pressure to quote."""
    Es = contact_stiffness(E1, mu1, E2, mu2)
    if Es is None or b <= 0.0 or rr <= 0.0 or Fn <= 0.0:
        return None
    inv = 1.0 / rr + (0.0 if rc == float("inf") else 1.0 / rc)
    if inv <= 1e-12:
        return None
    return math.sqrt(Fn * inv * Es / (_PI * b))


def hertz_point(Fn, rr, rc, E1, mu1, E2, mu2):
    """Specific pressure for a SPHERICAL follower: Hertz's elliptical point
    contact, solved exactly rather than from a table.

    A ball of radius rr on a cam face has relative curvatures 1/(2 rr)
    across the face and 1/(2 rr) + 1/(2 rc) around it. With A <= B the
    contact ellipse has k = b/a from

        B/A = (E(e)/k^2 - K(e)) / (K(e) - E(e)),   e^2 = 1 - k^2

    and then a^3 = 3 Fn E(e) / (2 pi k^2 E* (A+B)), p = 3Fn/(2 pi k a^2).
    At k = 1 that is the ball-on-flat closed form p = (6 Fn E*^2/(pi^3 R^2))
    ^(1/3), which tests/validate.py checks it against.

    Inventor's handbook gives only the line-contact formula, which is for a
    cylindrical roller; using it for a ball would spread the load over a
    width the ball does not have and under-read the pressure badly. This
    returns the real one and `check` says which was used."""
    Es = contact_stiffness(E1, mu1, E2, mu2)
    if Es is None or rr <= 0.0 or Fn <= 0.0:
        return None
    c1 = 0.5 / rr
    c2 = 0.5 / rr + (0.0 if rc == float("inf") else 0.5 / rc)
    out = hertz_ellipse(Fn, min(c1, c2), max(c1, c2), Es)
    return None if out is None else out[2]


def hertz_ellipse(Fn, A, B, Es):
    """(a, b, p_max) of a Hertzian elliptical contact: semi-axes in mm and
    peak pressure in MPa, for relative curvatures A <= B (both 1/mm) and
    contact modulus Es. Split out from `hertz_point` so the published Hertz
    coefficient table can be held against it directly."""
    if A <= 1e-15 or B < A or Fn <= 0.0 or Es is None or Es <= 0.0:
        return None
    ratio = B / A
    if ratio <= 1.0 + 1e-12:
        k, E = 1.0, _PI / 2.0
    else:
        lo, hi = 1e-7, 1.0
        for _ in range(200):
            k = 0.5 * (lo + hi)
            K, E = _elliptic_KE(1.0 - k * k)
            f = (E / (k * k) - K) / (K - E) if (K - E) > 1e-18 else 1e18
            if f > ratio:
                lo = k
            else:
                hi = k
        k = 0.5 * (lo + hi)
        _K, E = _elliptic_KE(1.0 - k * k)
    a3 = 3.0 * Fn * E / (2.0 * _PI * k * k * Es * (A + B))
    if a3 <= 0.0:
        return None
    a = a3 ** (1.0 / 3.0)
    return a, k * a, 3.0 * Fn / (2.0 * _PI * k * a * a)


# --------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------
#
# Inventor keeps its own cam material database, separate from the Inventor
# material library, and warns on the Calculation tab that its strength
# figures are empirical minima for a group of materials rather than a
# particular one. The same warning holds here, and `MATERIAL_NOTE` carries
# it to the panel. The modulus and Poisson's ratio of each row are the
# published values for the material; the allowable contact pressure is a
# design figure, and it is the one to replace from a material sheet.

MATERIALS = (
    # name, allowable Hertz pressure MPa, E MPa, Poisson's ratio
    ("Steel, case hardened (16MnCr5, 58 HRC)", 1200.0, 206000.0, 0.30),
    ("Steel, nitrided (31CrMoV9)", 1050.0, 206000.0, 0.30),
    ("Steel, hardened and tempered (42CrMo4)", 900.0, 206000.0, 0.30),
    ("Steel, through hardened (C45E)", 700.0, 206000.0, 0.30),
    ("Steel, structural (S235JR)", 400.0, 206000.0, 0.30),
    ("Cast iron, nodular (EN-GJS-600-3)", 500.0, 174000.0, 0.275),
    ("Cast iron, grey (EN-GJL-250)", 350.0, 110000.0, 0.26),
    ("Bronze (CuSn12)", 150.0, 100000.0, 0.34),
    ("Aluminium alloy (EN AW-7075 T6)", 250.0, 71000.0, 0.33),
    ("Polyamide PA6", 30.0, 3000.0, 0.39),
    ("Acetal POM-C", 40.0, 2900.0, 0.38),
)

MATERIAL_NOTE = (
    "The material database is not the Inventor material library. Its "
    "strength figures are empirical minima that hold for a group of "
    "materials; for a final calculation use the figures from the material "
    "sheet or the producer's specification. Clear the box to type your own.")


def material(name):
    """(pA, E, mu) of a database material, or None."""
    for n, pa, e, mu in MATERIALS:
        if n == name:
            return pa, e, mu
    return None


# --------------------------------------------------------------------------
# The model
# --------------------------------------------------------------------------

CYCLE_TIME = "Cycle Time"
CYCLE_SPEED = "Speed"
CYCLE_VELOCITY = "Velocity"


def defaults():
    """A disc cam that works: a 40 mm base circle, a 10 mm roller, and a
    rise-dwell-return-dwell cycle on cycloidal motion."""
    m = {
        "kind": KIND_COMPONENT,
        "r0": 40.0, "bc": 20.0,
        "rr": 10.0, "br": 12.0, "e": 0.0,
        "y": 90.0, "la": 60.0, "lr": 80.0,
        "follower": FOLLOWER_TRANSLATING, "shape": SHAPE_CYLINDER,
        "path": PATH_OUTER, "dir": DIR_CCW,
        "npts_calc": 360, "npts_model": 360,
        "cycle": CYCLE_SPEED, "t": 0.5, "n": 120.0, "vel": 0.0,
        "F": 200.0, "mass": 2.0, "spring": 5.0,
        "cam_mat": MATERIALS[0][0], "cam_db": True,
        "pA1": MATERIALS[0][1], "E1": MATERIALS[0][2], "mu1": MATERIALS[0][3],
        "fol_mat": MATERIALS[2][0], "fol_db": True,
        "pA2": MATERIALS[2][1], "E2": MATERIALS[2][2], "mu2": MATERIALS[2][3],
        "segs": [],
    }
    m["segs"] = chain([new_segment(LAW_CYCLOIDAL, 90.0, 12.0),
                       new_segment(LAW_LINEAR, 180.0, 12.0),
                       new_segment(LAW_CYCLOIDAL, 270.0, 0.0),
                       new_segment(LAW_LINEAR, 360.0, 0.0)])
    return m


def resolve_cycle(m):
    """(rev_s, cycle time s, speed rpm, note). Inventor's Cycle Data takes
    one of Cycle Time, Speed or Velocity; the other two follow from it.
    Velocity belongs to a linear cam - a disc cam has no linear speed to
    state - so choosing it here is reported rather than silently used."""
    which = m.get("cycle", CYCLE_SPEED)
    note = None
    if which == CYCLE_TIME:
        t = float(m.get("t", 0.0))
        if t <= 0.0:
            return None, t, 0.0, "The cycle time must be above zero."
        rev = 1.0 / t
    elif which == CYCLE_VELOCITY:
        return None, 0.0, 0.0, (
            "Velocity is the cycle datum of a linear cam, which travels; a "
            "disc cam turns, so its cycle is set by Cycle Time or Speed. "
            "Pick one of those.")
    else:
        n = float(m.get("n", 0.0))
        if n <= 0.0:
            return None, 0.0, n, "The speed must be above zero."
        rev = n / 60.0
    return rev, 1.0 / rev, rev * 60.0, note


def _sides(m):
    p = m.get("path", PATH_OUTER)
    if p == PATH_INNER:
        return (-1,)
    if p == PATH_BOTH:
        return (1, -1)
    return (1,)


def sample(m, n=None):
    """Every calculated point of one revolution.

    Each entry carries the cam position, the lift and its three time
    derivatives, the roller centre in both frames, the contact normal, the
    pressure angle, the pitch and profile curvature, the three forces, the
    torque and the specific pressure. Returns (rows, note); note is set and
    rows is None when the geometry cannot be built at all."""
    segs = m.get("segs") or []
    if not segs:
        return None, "The cam has no segments, so there is no motion to turn into a profile."
    if abs(span(segs) - 360.0) > 1e-6:
        return None, ("The segments cover %.4f degrees. A disc cam closes on "
                      "itself, so they have to cover exactly 360."
                      % span(segs))
    P = None
    if m.get("follower", FOLLOWER_TRANSLATING) == FOLLOWER_SWINGING:
        P = pivot(m)
        if P is None:
            return None, ("No arm of %g mm from a pivot %g mm off the cam "
                          "axis reaches a roller centre %g mm out. The arm "
                          "has to be at least %g mm and at most %g mm."
                          % (m.get("la", 0.0), m.get("y", 0.0),
                             float(m.get("r0", 0.0)) + float(m.get("rr", 0.0)),
                             abs(float(m.get("y", 0.0))
                                 - (float(m.get("r0", 0.0))
                                    + float(m.get("rr", 0.0)))),
                             float(m.get("y", 0.0))
                             + float(m.get("r0", 0.0))
                             + float(m.get("rr", 0.0))))
        m = dict(m)
        m["_pivot"] = P
    rp = float(m.get("r0", 0.0)) + float(m.get("rr", 0.0))
    if m.get("follower", FOLLOWER_TRANSLATING) == FOLLOWER_TRANSLATING:
        if rp * rp - float(m.get("e", 0.0)) ** 2 <= 0.0:
            return None, ("An eccentricity of %g mm is as wide as the roller "
                          "centre circle of %g mm, so the follower never "
                          "touches the cam."
                          % (abs(float(m.get("e", 0.0))), rp))
    rev, _t, _n, cnote = resolve_cycle(m)
    npts = int(n or m.get("npts_calc", 360) or 360)
    npts = max(24, min(100000, npts))
    rr = float(m.get("rr", 0.0))
    b = min(float(m.get("bc", 0.0)), float(m.get("br", 0.0))) \
        if m.get("shape", SHAPE_CYLINDER) == SHAPE_CYLINDER \
        else float(m.get("bc", 0.0))
    E1 = float(m.get("E1", 0.0)); mu1 = float(m.get("mu1", 0.0))
    E2 = float(m.get("E2", 0.0)); mu2 = float(m.get("mu2", 0.0))
    F0 = float(m.get("F", 0.0))
    ms = float(m.get("mass", 0.0))
    cs = float(m.get("spring", 0.0))
    sides = _sides(m)
    rows = []
    for i in range(npts):
        phi = 360.0 * i / float(npts)
        fr = _frame(m, segs, phi)
        if fr is None:
            return None, ("The follower stands still relative to the cam at "
                          "%.1f degrees, so the contact has no direction "
                          "there and no profile can be cut." % phi)
        v = a = j = 0.0
        if rev:
            v, a, j = derivatives(segs, phi, rev)
        F = F0 + ms * a + cs * fr["s"]
        cg = math.cos(fr["gamma"])
        Fn = F / cg if abs(cg) > 1e-12 else float("inf")
        T = F * fr["dsdp"]
        row = {"phi": phi, "s": fr["s"], "v": v, "a": a, "j": j,
               "gamma": fr["gamma"], "C": fr["C"],
               "Ccam": to_cam(m, phi, fr["C"]),
               "n": fr["n"], "rho": fr["rho"], "F": F, "Fn": Fn, "T": T,
               "idx": fr["idx"], "z": fr["z"], "prof": {}, "rc": {},
               "p": {}}
        for sd in sides:
            pt = profile_point(m, fr, sd)
            rc = profile_radius(m, fr["rho"], sd)
            row["prof"][sd] = to_cam(m, phi, pt)
            row["rc"][sd] = rc
            if m.get("shape", SHAPE_CYLINDER) == SHAPE_SPHERE:
                pr = hertz_point(abs(Fn), rr, rc, E1, mu1, E2, mu2)
            else:
                pr = hertz_line(abs(Fn), b, rr, rc, E1, mu1, E2, mu2)
            row["p"][sd] = pr
        rows.append(row)
    return rows, cnote


#: The Results pane, in Inventor's order. The Design tab shows the first
#: seven under "Results" and the rest under "Segment"; the Calculation tab
#: shows its own seventeen. Each entry is (key, label, unit, decimals).
RESULT_ROWS = (
    ("h_max", "Max. Lift", "mm", 4),
    ("h_min", "Min. Lift", "mm", 4),
    ("gam_max", "Max. Pressure Angle", "deg", 3),
    ("gam_min", "Min. Pressure Angle", "deg", 3),
    ("v_max", "Max. Speed", "m/s", 4),
    ("v_min", "Min. Speed", "m/s", 4),
    ("a_max", "Max. Acceleration", "m/s^2", 3),
    ("a_min", "Min. Acceleration", "m/s^2", 3),
    ("j_max", "Max. Pulse", "m/s^3", 2),
    ("j_min", "Min. Pulse", "m/s^3", 2),
    ("F_max", "Max. Follower Force", "N", 2),
    ("F_min", "Min. Follower Force", "N", 2),
    ("Fn_max", "Max. Normal Force", "N", 2),
    ("Fn_min", "Min. Normal Force", "N", 2),
    ("T_max", "Max. Torque", "Nmm", 2),
    ("Rc_min", "Min. Curvature Radius (+)", "mm", 4),
    ("Rc_min2", "Min. Curvature Radius (-)", "mm", 4),
    ("p_max", "Max. Specific Pressure", "MPa", 2),
)

DESIGN_ROWS = ("h_max", "h_min", "gam_max", "gam_min", "v_max",
               "a_max", "a_min")

CALC_ROWS = ("h_max", "v_max", "v_min", "a_max", "a_min", "j_max", "j_min",
             "gam_max", "gam_min", "F_max", "F_min", "Fn_max", "Fn_min",
             "T_max", "Rc_min", "Rc_min2", "p_max")

SEGMENT_ROWS = (
    ("l0", "Segment Motion Start Position", "deg", 3),
    ("h0", "Lift at Start", "mm", 4),
    ("a_max", "Max. Acceleration", "m/s^2", 3),
    ("a_min", "Min. Acceleration", "m/s^2", 3),
    ("j_max", "Max. Pulse", "m/s^3", 2),
    ("j_min", "Min. Pulse", "m/s^3", 2),
    ("F_max", "Max. Follower Force", "N", 2),
    ("F_min", "Min. Follower Force", "N", 2),
    ("Fn_max", "Max. Normal Force", "N", 2),
    ("Fn_min", "Min. Normal Force", "N", 2),
    ("T_max", "Max. Torque", "Nmm", 2),
    ("Rc_min", "Min. Curvature Radius (+)", "mm", 4),
    ("Rc_min2", "Min. Curvature Radius (-)", "mm", 4),
    ("p_max", "Max. Specific Pressure", "MPa", 2),
)

EXPORT_COLUMNS = (
    ("phi", "Cam position", "deg"),
    ("s", "Lift", "mm"),
    ("v", "Speed", "mps"),
    ("a", "Acceleration", "m/s2"),
    ("j", "Pulse", "m/s3"),
    ("gamma_deg", "Pressure Angle", "deg"),
    ("F", "Follower Force", "N"),
    ("Fn", "Normal Force", "N"),
    ("T_Nm", "Torque", "N m"),
    ("rc", "Radius of Curvature", "mm"),
    ("p", "Specific Pressure", "MPa"),
    ("prof_ang", "Profile angle", "deg"),
    ("prof_r", "Profile radius", "mm"),
    ("prof_x", "Profile X coordinate", "mm"),
    ("prof_y", "Profile Y coordinate", "mm"),
    ("path_ang", "Follower path angle", "deg"),
    ("path_r", "Follower path radius", "mm"),
    ("path_x", "Follower path X coordinate", "mm"),
    ("path_y", "Follower path Y coordinate", "mm"),
)


def _ext(rows, key, pick):
    vals = [r[key] for r in rows if r.get(key) is not None
            and r[key] == r[key] and abs(r[key]) != float("inf")]
    return pick(vals) if vals else None


def _curv_pair(rcs):
    """(tightest convex, tightest concave) out of a list of signed profile
    radii. Both are the dangerous ones: the smallest positive radius is the
    sharpest bulge, and the negative one of smallest magnitude is the
    tightest hollow the roller has to reach into."""
    pos = [r for r in rcs if r is not None and r != float("inf") and r > 0]
    neg = [r for r in rcs if r is not None and r != float("-inf") and r < 0]
    return (min(pos) if pos else None, max(neg) if neg else None)


def _block(rows, sides):
    """The eighteen limiting values over a set of sampled points."""
    deg = [math.degrees(r["gamma"]) for r in rows]
    rcs = []
    ps = []
    for r in rows:
        for sd in sides:
            rcs.append(r["rc"].get(sd))
            if r["p"].get(sd) is not None:
                ps.append(r["p"][sd])
    rcmin, rcmin2 = _curv_pair(rcs)
    return {
        "h_max": _ext(rows, "s", max), "h_min": _ext(rows, "s", min),
        "gam_max": max(deg) if deg else None,
        "gam_min": min(deg) if deg else None,
        "v_max": _ext(rows, "v", max), "v_min": _ext(rows, "v", min),
        "a_max": _ext(rows, "a", max), "a_min": _ext(rows, "a", min),
        "j_max": _ext(rows, "j", max), "j_min": _ext(rows, "j", min),
        "F_max": _ext(rows, "F", max), "F_min": _ext(rows, "F", min),
        "Fn_max": _ext(rows, "Fn", max), "Fn_min": _ext(rows, "Fn", min),
        "T_max": max([abs(r["T"]) for r in rows]) if rows else None,
        "Rc_min": rcmin, "Rc_min2": rcmin2,
        "p_max": max(ps) if ps else None,
    }


def undercut(rows, rr, side):
    """Where the cut profile folds back through itself.

    Offsetting the pitch curve by the roller radius only works while the
    curve's own radius of curvature is bigger than the roller on the side
    the offset goes. Outer flank: a convex stretch tighter than the roller
    (0 < rho <= rr) cannot be cut, because the cutter is wider than the
    hollow it would have to leave. Inner flank: the same, on concave
    stretches. Returns (count, worst rho, cam position of the worst)."""
    n = 0
    worst = None
    at = None
    for r in rows:
        rho = r["rho"]
        if rho == float("inf"):
            continue
        bad = (0.0 < rho <= rr) if side > 0 else (-rr <= rho < 0.0)
        if bad:
            n += 1
            if worst is None or abs(rho) < abs(worst):
                worst, at = rho, r["phi"]
    return n, worst, at


def check(m):
    """Everything the generator knows about this cam, and everything it
    cannot answer, in words. Returns (results, messages)."""
    msgs = []
    r = {}
    segs = m.get("segs") or []
    rows, note = sample(m, m.get("npts_calc", 360))
    if rows is None:
        msgs.append(note)
        return r, msgs
    if note:
        msgs.append(note)
    sides = _sides(m)
    rev, t, rpm, cnote = resolve_cycle(m)
    r["rev_s"] = rev
    r["t"] = t
    r["n"] = rpm
    r["rows"] = rows
    r["sides"] = sides
    r.update(_block(rows, sides))
    r["pivot"] = pivot(m) if m.get("follower") == FOLLOWER_SWINGING else None

    # per-segment limits, in Inventor's Segment group
    blocks = []
    for i, s in enumerate(segs):
        sub = [x for x in rows if x["idx"] == i]
        if not sub:
            blocks.append({"l0": s["l0"], "h0": s["h0"]})
            continue
        b = _block(sub, sides)
        b["l0"] = s["l0"]
        b["h0"] = s["h0"]
        b["law"] = s["law"]
        blocks.append(b)
    r["segments"] = blocks

    rr = float(m.get("rr", 0.0))
    # geometry the builder needs, at the model point count
    mrows, _ = sample(m, m.get("npts_model", 360))
    if mrows:
        r["path_pts"] = [x["Ccam"] for x in mrows]
        r["profile_pts"] = dict(
            (sd, [x["prof"][sd] for x in mrows]) for sd in sides)
        rmax = 0.0
        for sd in sides:
            for p in r["profile_pts"][sd]:
                rmax = max(rmax, math.hypot(p[0], p[1]))
        r["r_max"] = rmax
        # A cam that is only an inner track, or a groove, needs a blank to
        # cut it out of; its outside radius is not one of Inventor's
        # inputs, so this states one and `check` says what it chose rather
        # than letting a number nobody asked for go by unmentioned.
        outer_only = m.get("path", PATH_OUTER) == PATH_OUTER
        r["blank_r"] = rmax if outer_only else rmax + 2.0 * rr

    if r.get("blank_r") is not None and m.get("path", PATH_OUTER) != PATH_OUTER:
        what = ("A groove" if m.get("path") == PATH_BOTH
                else "An inner track")
        msgs.append(
            "%s is cut out of a blank, and the blank's outside radius is "
            "not one of the generator's inputs. This one is %.3f mm: the "
            "track's own widest point plus two roller radii."
            % (what, r["blank_r"]))
    # undercut
    for sd in sides:
        n, worst, at = undercut(rows, rr, sd)
        if n:
            which = "outer" if sd > 0 else "inner"
            msgs.append(
                "The %s flank cannot be cut: the follower path curves to "
                "%.4f mm radius at %.1f degrees, and a %.4f mm roller "
                "cannot sit in a curve tighter than itself, so the profile "
                "folds back through itself over %d of %d calculated points. "
                "Either open the motion out, raise the basic radius, or use "
                "a smaller roller." % (which, abs(worst), at, rr, n,
                                       len(rows)))
    # follower lift-off
    if r.get("F_min") is not None and r["F_min"] < 0.0:
        msgs.append(
            "The follower force goes to %.1f N, which is below zero: the "
            "spring cannot hold the roller against the cam through the "
            "acceleration, so the follower leaves the surface and comes "
            "back down on it. Raise the spring rating or the preload, or "
            "slow the cam." % r["F_min"])
    # pressure angle
    if r.get("gam_max") is not None:
        lim = 30.0 if m.get("follower") == FOLLOWER_TRANSLATING else 45.0
        worst = max(abs(r["gam_max"]), abs(r["gam_min"]))
        r["gam_worst"] = worst
        r["gam_limit"] = lim
        if worst > lim:
            msgs.append(
                "The pressure angle reaches %.1f degrees. The handbook sets "
                "no limit, so this is not a failure the generator can "
                "declare; customary practice stops at about %.0f degrees "
                "for a %s follower, past which the side load on the guide "
                "grows faster than the useful force and the follower starts "
                "to jam." % (worst, lim,
                             m.get("follower", FOLLOWER_TRANSLATING).lower()))
    # strength
    pa = None
    for k in ("pA1", "pA2"):
        v = float(m.get(k, 0.0) or 0.0)
        if v > 0.0:
            pa = v if pa is None else min(pa, v)
    r["pA"] = pa
    if r.get("p_max") is None:
        if m.get("shape") == SHAPE_CYLINDER and \
                min(float(m.get("bc", 0.0)), float(m.get("br", 0.0))) <= 0.0:
            msgs.append(
                "The specific pressure needs a contact width: it is the "
                "smaller of the cam width and the roller width, and one of "
                "them is zero.")
        else:
            msgs.append(
                "There is no Hertzian contact to rate anywhere on this "
                "profile: the roller sits in a hollow at least as wide as "
                "itself, so the two surfaces touch over an area the theory "
                "does not cover rather than along a line.")
    elif pa is None:
        msgs.append(
            "The specific pressure reaches %.1f MPa. No allowable pressure "
            "was given for either material, so there is nothing to check it "
            "against." % r["p_max"])
    else:
        r["safety"] = pa / r["p_max"] if r["p_max"] > 0 else None
        r["ok"] = r["p_max"] <= pa
        msgs.append(
            "Strength %s: %.1f MPa against an allowable %.1f MPa, a margin "
            "of %.2f." % ("check passed" if r["ok"] else "check FAILS",
                          r["p_max"], pa, r["safety"]))
    if m.get("shape") == SHAPE_SPHERE:
        msgs.append(
            "The follower is a ball, so the specific pressure above is "
            "Hertz's elliptical point contact, not the line-contact formula "
            "the handbook prints for a cylindrical roller. A ball touches "
            "at a point and carries far less load for the same pressure; "
            "the line formula would have spread it over a width the ball "
            "has not got.")
    if cnote:
        msgs.append(cnote)
    elif rev:
        msgs.append(
            "The cam turns at %.4g rpm, one revolution every %.4g s."
            % (rpm, t))
    if m.get("follower") == FOLLOWER_SWINGING:
        la = float(m.get("la", 0.0)) or 1.0
        lr = float(m.get("lr", 0.0))
        msgs.append(
            "The lift of a swinging follower is measured along the arm, as "
            "the arc the roller centre travels: %.4f mm on a %.4g mm arm is "
            "%.4f degrees of swing. The handbook does not say which arm its "
            "lift is read on, so this is stated rather than guessed. At the "
            "%.4g mm reaction arm the same swing is %.4f mm."
            % (r.get("h_max") or 0.0, la,
               math.degrees((r.get("h_max") or 0.0) / la), lr,
               (r.get("h_max") or 0.0) * lr / la))
    if m.get("kind") != KIND_COMPONENT:
        msgs.append(
            "Insert as is %s, so the calculation is kept and no solid is "
            "built." % m.get("kind", KIND_NO_MODEL))
    return r, msgs


def export_rows(m, r):
    """The tab-delimited table behind Save graph data to file: Inventor's
    nineteen columns, one row per calculated point."""
    rows = r.get("rows") or []
    sides = r.get("sides") or (1,)
    sd = sides[0]
    out = []
    for x in rows:
        prof = x["prof"].get(sd, (0.0, 0.0))
        path = x["Ccam"]
        rc = x["rc"].get(sd)
        p = x["p"].get(sd)
        out.append({
            "phi": x["phi"], "s": x["s"], "v": x["v"], "a": x["a"],
            "j": x["j"], "gamma_deg": math.degrees(x["gamma"]),
            "F": x["F"], "Fn": x["Fn"], "T_Nm": x["T"] / 1000.0,
            "rc": rc, "p": p,
            "prof_ang": math.degrees(math.atan2(prof[1], prof[0])) % 360.0,
            "prof_r": math.hypot(prof[0], prof[1]),
            "prof_x": prof[0], "prof_y": prof[1],
            "path_ang": math.degrees(math.atan2(path[1], path[0])) % 360.0,
            "path_r": math.hypot(path[0], path[1]),
            "path_x": path[0], "path_y": path[1],
        })
    return out


def export_text(m, r):
    """`export_rows` as the tab delimited text Inventor writes."""
    rows = export_rows(m, r)
    head = "\t".join("%s [%s]" % (lab, u) for _k, lab, u in EXPORT_COLUMNS)
    lines = [head]
    for x in rows:
        lines.append("\t".join(
            ("" if x.get(k) is None else "%.6f" % x[k])
            for k, _l, _u in EXPORT_COLUMNS))
    return "\n".join(lines) + "\n"


def result_values(r):
    """(label, text, unit) for every Results row that has a value."""
    out = []
    for key, lab, unit, dec in RESULT_ROWS:
        v = r.get(key)
        if v is None:
            continue
        out.append((lab, "%.*f" % (dec, v), unit))
    return out
