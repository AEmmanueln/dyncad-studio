"""Spur and helical gear pairs, external and internal, for the Spur Gears
Component Generator.

Pure arithmetic: no FreeCAD, no Part, no Qt. Everything here is testable
from a plain interpreter, which is the only reason any of it can be checked
against a closed form.

What this module is and is not. The geometry is complete and exact - normal
and transverse planes, helix angle, internal meshing, profile shift and the
five directions the generator's Design Guide can solve in. The strength
check is ISO 6336 / DIN 3990 Method B in its LOAD path - the application,
dynamic, face-load and transverse-load factors, the zone, elasticity,
contact-ratio and helix factors, and the safety factors - wrapped around
the workbench's own tooth-root and Hertzian stresses, which are measured
off the real tooth section rather than read from a form-factor table. It is
NOT a full ISO 6336: the long tail of life, lubricant, roughness,
work-hardening and size factors is exposed and defaults to 1.0, and
`notes()` says so rather than letting a 1.0 pass for a calculation.

Sign and naming conventions follow the generator: subscript 1 is the
pinion, 2 the wheel; `n` is the normal plane and `t` the transverse; an
internal pair has the wheel internal and the pinion inside it.
"""
import math

# ── what the generator offers ────────────────────────────────────────
# The Design Guide: which quantity the generator solves FOR. Everything
# else on the Design tab is then an input.
GUIDE_MODULE_TEETH = "Module and Number of Teeth"
GUIDE_TEETH = "Number of Teeth"
GUIDE_CENTRE = "Center Distance"
GUIDE_CORRECTION = "Total Unit Correction"
GUIDE_MODULE = "Module"
DESIGN_GUIDES = (GUIDE_MODULE_TEETH, GUIDE_TEETH, GUIDE_CENTRE,
                 GUIDE_CORRECTION, GUIDE_MODULE)

# How the total unit correction is split between the two gears.
CORR_NONE = "Without tapering"
CORR_USER = "User"
CORR_BALANCED = "Balanced specific slips"
CORR_PINION = "To the pinion"
CORR_EQUAL = "Equally"
CORRECTION_METHODS = (CORR_NONE, CORR_USER, CORR_BALANCED, CORR_PINION,
                      CORR_EQUAL)

# Reaching the centre distance: which quantity is bent to hit it.
REACH_CORRECTION = "Teeth Correction"
REACH_HELIX = "Helix Angle"
REACH_METHODS = (REACH_CORRECTION, REACH_HELIX)

# What the model side of the generator produces for each gear.
MODEL_COMPONENT = "Component"
MODEL_FEATURE = "Feature"
MODEL_NONE = "No Model"
MODEL_KINDS = (MODEL_COMPONENT, MODEL_FEATURE, MODEL_NONE)

# Which of power, speed and torque is calculated from the other two.
LOAD_PST = "Power, Speed -> Torque"
LOAD_TSP = "Torque, Speed -> Power"
LOAD_PTS = "Power, Torque -> Speed"
LOAD_TYPES = (LOAD_PST, LOAD_TSP, LOAD_PTS)

# What the strength calculation is asked to do.
STRENGTH_CHECK = "Check calculation"
STRENGTH_MATERIAL = "Material Design"
STRENGTH_GEOMETRY = "Geometry Design"
STRENGTH_TYPES = (STRENGTH_CHECK, STRENGTH_MATERIAL, STRENGTH_GEOMETRY)

METHOD_ISO = "ISO 6336:1996"
METHOD_DIN = "DIN 3990"
METHOD_ANSI = "ANSI/AGMA 2001-D04"
METHOD_CSN = "CSN 01 4686"
METHOD_NONE = "Geometric calculation only"
STRENGTH_METHODS = (METHOD_ISO, METHOD_DIN, METHOD_ANSI, METHOD_CSN,
                    METHOD_NONE)

ACCURACY_STANDARDS = ("ISO 1328", "DIN 3961", "AGMA 2000-A88", "CSN 01 4682")
# ISO/DIN grades run 1 (finest) to 12; AGMA's Qv runs the other way, 15
# (finest) to 3, which is exactly the kind of thing that gets transcribed
# wrong, so each standard carries its own list and its own direction.
ACCURACY_GRADES = {
    "ISO 1328": tuple(range(1, 13)),
    "DIN 3961": tuple(range(1, 13)),
    "AGMA 2000-A88": tuple(range(15, 2, -1)),
    "CSN 01 4682": tuple(range(1, 13)),
}

SIZE_MODULE = "Module"
SIZE_DP = "Diametral Pitch"
SIZE_TYPES = (SIZE_MODULE, SIZE_DP)

INPUT_RATIO = "Gear ratio"
INPUT_TEETH = "Number of Teeth"
INPUT_TYPES = (INPUT_RATIO, INPUT_TEETH)

# The standard module series, R20 and R40 of ISO 54, so a solved module can
# be rounded to one a cutter exists for.
MODULE_SERIES_1 = (1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0,
                   12.0, 16.0, 20.0, 25.0, 32.0, 40.0, 50.0)
MODULE_SERIES_2 = (1.125, 1.375, 1.75, 2.25, 2.75, 3.5, 4.5, 5.5, 7.0, 9.0,
                   11.0, 14.0, 18.0, 22.0, 28.0, 36.0, 45.0)


def nearest_module(m, series=None):
    """The nearest module in the standard series - the one a hob exists
    for. A solved module is almost never a stock one, and quietly cutting a
    gear at 3.17 module is not an option."""
    opts = list(series or (MODULE_SERIES_1 + MODULE_SERIES_2))
    if not opts or m <= 0:
        return float(m)
    return min(opts, key=lambda v: abs(v - float(m)))


# ── the involute ─────────────────────────────────────────────────────
def inv(a):
    """The involute function, tan a - a."""
    return math.tan(a) - a


def inv_inverse(v, tol=1e-14, it=80):
    """The angle whose involute is v, by Newton on tan a - a - v.

    d/da (tan a - a) = tan^2 a, which is zero at a = 0, so the iteration is
    started away from it and clamped below pi/2."""
    if v <= 0:
        return 0.0
    a = max(0.02, (3.0 * v) ** (1.0 / 3.0))     # the small-angle estimate
    for _ in range(it):
        t = math.tan(a)
        f = t - a - v
        d = t * t
        if d <= 1e-30:
            break
        step = f / d
        a -= step
        if a <= 0:
            a = 1e-6
        if a >= 1.5533:                          # 89 degrees
            a = 1.5533
        if abs(step) < tol:
            break
    return a


# ── normal and transverse planes ─────────────────────────────────────
def transverse_module(mn, beta_deg):
    """m_t = m_n / cos(beta). A helical gear is cut with a normal-module hob
    but meshes in the transverse plane, and the transverse module is the one
    the diameters are built from."""
    b = math.radians(float(beta_deg))
    return float(mn) / math.cos(b)


def transverse_pressure_angle(alpha_n_deg, beta_deg):
    """tan(alpha_t) = tan(alpha_n) / cos(beta)."""
    an = math.radians(float(alpha_n_deg))
    b = math.radians(float(beta_deg))
    return math.atan(math.tan(an) / math.cos(b))


def base_helix_angle(beta_deg, alpha_t):
    """sin(beta_b) = sin(beta) cos(alpha_n), written through the transverse
    angle: tan(beta_b) = tan(beta) cos(alpha_t)."""
    b = math.radians(float(beta_deg))
    return math.atan(math.tan(b) * math.cos(alpha_t))


def virtual_teeth(z, beta_deg):
    """The equivalent spur gear a helical tooth is checked as: z_n = z /
    cos^3(beta). A helical tooth is stronger than its tooth count suggests
    because the section it breaks across is cut at an angle to the load."""
    b = math.radians(float(beta_deg))
    c = math.cos(b)
    return float(z) / (c ** 3) if c > 0 else float(z)


# ── a pair's geometry ────────────────────────────────────────────────
def working_angle(alpha_t, z1, z2, x1, x2, internal=False):
    """The working transverse pressure angle of a shifted pair.

    External:  inv(a_wt) = inv(a_t) + 2 (x1 + x2) tan(a_t) / (z1 + z2)
    Internal:  inv(a_wt) = inv(a_t) + 2 (x2 - x1) tan(a_t) / (z2 - z1)

    The two differ by more than a sign: an internal pair's centre distance
    is the DIFFERENCE of the radii, so it is the difference of the shifts
    that opens the mesh up, and using the external form on an internal pair
    gets the centre distance wrong in the direction that makes the teeth
    interfere."""
    if internal:
        dz = float(z2) - float(z1)
        if abs(dz) < 1e-12:
            return alpha_t
        v = inv(alpha_t) + 2.0 * (x2 - x1) * math.tan(alpha_t) / dz
    else:
        sz = float(z1) + float(z2)
        if sz <= 0:
            return alpha_t
        v = inv(alpha_t) + 2.0 * (x1 + x2) * math.tan(alpha_t) / sz
    return inv_inverse(v) if v > 0 else 0.0


def centre_distance(mn, z1, z2, beta_deg, alpha_n_deg, x1, x2,
                    internal=False):
    """The working centre distance of a pair, from the involute rather than
    from the shifts added to the reference distance - they are not the same
    number and the difference is the tip shortening."""
    mt = transverse_module(mn, beta_deg)
    at = transverse_pressure_angle(alpha_n_deg, beta_deg)
    awt = working_angle(at, z1, z2, x1, x2, internal)
    a0 = mt * (float(z2) - float(z1)) / 2.0 if internal \
        else mt * (float(z1) + float(z2)) / 2.0
    if awt <= 0:
        return a0
    return a0 * math.cos(at) / math.cos(awt)


def geometry(mn, z1, z2, beta_deg=0.0, alpha_n_deg=20.0, x1=0.0, x2=0.0,
             ha=1.0, c=0.25, internal=False, b1=None, b2=None):
    """Everything geometric about one pair.

    `mn` is the NORMAL module, `beta_deg` the helix angle at the reference
    cylinder, `x1`/`x2` the unit corrections, `ha` the addendum and `c` the
    bottom clearance, both in modules. `internal` makes the wheel an
    internal gear with the pinion running inside it.

    Returns a dict. The tip diameters carry the tip shortening k, so a
    shifted pair still has its bottom clearance; leaving k out is the
    classic way to end up with teeth that bottom out."""
    mn = float(mn)
    z1 = int(z1); z2 = int(z2)
    if mn <= 0 or z1 < 1 or z2 < 1:
        return None
    if internal and z2 <= z1:
        return None
    mt = transverse_module(mn, beta_deg)
    at = transverse_pressure_angle(alpha_n_deg, beta_deg)
    an = math.radians(float(alpha_n_deg))
    beta = math.radians(float(beta_deg))
    bb = base_helix_angle(beta_deg, at)
    awt = working_angle(at, z1, z2, x1, x2, internal)

    d1 = mt * z1
    d2 = mt * z2
    db1 = d1 * math.cos(at)
    db2 = d2 * math.cos(at)
    # an internal pair's centres are the DIFFERENCE of the radii apart
    a0 = (d2 - d1) / 2.0 if internal else (d1 + d2) / 2.0
    aw = a0 * math.cos(at) / math.cos(awt) if awt > 0 else a0
    y = (aw - a0) / mn                            # centre-distance change
    xs = (x2 - x1) if internal else (x1 + x2)
    k = xs - y                                    # tip shortening

    da1 = d1 + 2.0 * mn * (ha + x1 - k)
    df1 = d1 - 2.0 * mn * (ha + c - x1)
    if internal:
        # the internal wheel's material is OUTSIDE its reference circle, so
        # its tip circle is the smaller one and its root the larger
        da2 = d2 - 2.0 * mn * (ha - x2 - k)
        df2 = d2 + 2.0 * mn * (ha + c + x2)
    else:
        da2 = d2 + 2.0 * mn * (ha + x2 - k)
        df2 = d2 - 2.0 * mn * (ha + c - x2)

    # transverse contact ratio from the path of contact over the base pitch
    pbt = math.pi * mt * math.cos(at)
    g1 = math.sqrt(max(0.0, (da1 / 2.0) ** 2 - (db1 / 2.0) ** 2))
    g2 = math.sqrt(max(0.0, (da2 / 2.0) ** 2 - (db2 / 2.0) ** 2))
    if internal:
        path = g1 - g2 + aw * math.sin(awt)
    else:
        path = g1 + g2 - aw * math.sin(awt)
    eps_a = path / pbt if pbt > 0 else 0.0
    bw = min([v for v in (b1, b2) if v] or [0.0])
    eps_b = (bw * math.tan(abs(bb)) / pbt) if (pbt > 0 and bw > 0) else 0.0
    eps_g = eps_a + eps_b

    zmin = 2.0 * ha / (math.sin(at) ** 2) if at > 0 else 0.0
    out = {
        "mn": mn, "mt": mt, "z1": z1, "z2": z2,
        "beta": beta, "beta_b": bb, "alpha_n": an, "alpha_t": at,
        "alpha_wt": awt, "internal": bool(internal),
        "x1": float(x1), "x2": float(x2), "x_sum": xs, "y": y, "k": k,
        "d1": d1, "d2": d2, "db1": db1, "db2": db2,
        "da1": da1, "da2": da2, "df1": df1, "df2": df2,
        "dw1": 2.0 * aw / (float(z2) / z1 + (-1.0 if internal else 1.0)),
        "a0": a0, "aw": aw, "pbt": pbt, "path": path,
        "eps_alpha": eps_a, "eps_beta": eps_b, "eps_gamma": eps_g,
        "u": float(z2) / float(z1),
        "ratio": float(z2) / float(z1),
        "zn1": virtual_teeth(z1, beta_deg),
        "zn2": virtual_teeth(z2, beta_deg),
        "zmin": zmin,
        "xmin1": ha - z1 * math.sin(at) ** 2 / 2.0,
        "xmin2": ha - z2 * math.sin(at) ** 2 / 2.0,
        "b1": float(b1) if b1 else 0.0,
        "b2": float(b2) if b2 else 0.0,
        "ha": float(ha), "c": float(c),
    }
    out["dw2"] = out["dw1"] * out["u"]
    return out


def tooth_thickness(mn, z, alpha_t, beta_deg, x, dy):
    """Transverse tooth thickness on the circle of diameter dy.

    At the reference circle the NORMAL thickness is m_n(pi/2 + 2x tan a_n),
    so the transverse thickness there is that over cos(beta); carrying it to
    another radius is pure involute geometry. None inside the base circle,
    where there is no involute to carry."""
    mt = transverse_module(mn, beta_deg)
    an = math.atan(math.tan(alpha_t) * math.cos(math.radians(beta_deg)))
    d = mt * float(z)
    db = d * math.cos(alpha_t)
    if dy < db or dy <= 0:
        return None
    b = math.radians(float(beta_deg))
    s = mn * (math.pi / 2.0 + 2.0 * float(x) * math.tan(an)) / math.cos(b)
    ay = math.acos(min(1.0, db / dy))
    return dy * (s / d + inv(alpha_t) - inv(ay))


def tip_thickness(g, which=1):
    """Transverse thickness at the tip. Below about 0.2 m_n the tip is a
    knife edge that will not survive hardening, which is the practical
    limit on how far a gear can be shifted."""
    z = g["z1"] if which == 1 else g["z2"]
    x = g["x1"] if which == 1 else g["x2"]
    da = g["da1"] if which == 1 else g["da2"]
    return tooth_thickness(g["mn"], z, g["alpha_t"], math.degrees(g["beta"]),
                           x, da)


# ── the five directions the Design Guide solves in ───────────────────
def distribute_correction(method, x_sum, z1, z2, alpha_t, x1_user=0.0,
                          internal=False):
    """Split a total unit correction between the two gears.

    'Balanced specific slips' is the one worth having: the specific slip at
    the two ends of the path of contact is equalised, which is what evens
    out scuffing and pitting wear between pinion and wheel. It has no closed
    form, so it is bisected on the slip difference. The others are what
    their names say."""
    x_sum = float(x_sum)
    if method == CORR_NONE:
        return 0.0, 0.0
    if method == CORR_USER:
        x1 = float(x1_user)
        return x1, x_sum - x1
    if method == CORR_EQUAL:
        return x_sum / 2.0, x_sum / 2.0
    if method == CORR_PINION:
        return x_sum, 0.0
    if method == CORR_BALANCED:
        return _balance_slips(x_sum, z1, z2, alpha_t, internal)
    return x_sum / 2.0, x_sum / 2.0


def specific_slips(z1, z2, alpha_t, x1, x2, ha=1.0, internal=False):
    """Specific slip at the two ends of the path of contact, as
    (slip at the pinion root, slip at the wheel root).

    Derivation, because this is easy to half-remember. Measure the contact
    position by l, the distance along the line of action from the pinion's
    base-tangency point T1; then the two flank curvature radii there are
    rho1 = l and rho2 = T - l, where T = a_w sin(a_wt) is the whole
    base-tangent length. The surface speeds are w1.rho1 and w2.rho2, so the
    sliding speed is w1.l - w2.(T - l), which is zero at the pitch point and
    grows either side of it. Normalising by each surface's own rolling speed:

        zeta1 = | 1 - (T - l) / (u l) |        on the pinion
        zeta2 = | u l / (T - l) - 1 |          on the wheel

    Contact starts at l = T - g2 (pinion root against wheel tip) and ends at
    l = g1 (pinion tip against wheel root), so the pinion-root slip is zeta1
    at the first and the wheel-root slip is zeta2 at the second. Those are
    the two numbers 'balanced specific slips' equalises - it is the ends of
    the path that scuff, not the middle, where there is no sliding at all.

    Scale-free: the module cancels, so this takes tooth counts alone."""
    z1 = float(z1); z2 = float(z2)
    d1, d2 = z1, z2                            # m_t = 1; slips are ratios
    awt = working_angle(alpha_t, z1, z2, x1, x2, internal)
    a0 = (d2 - d1) / 2.0 if internal else (d1 + d2) / 2.0
    aw = a0 * math.cos(alpha_t) / math.cos(awt) if awt > 0 else a0
    rb1 = d1 * math.cos(alpha_t) / 2.0
    rb2 = d2 * math.cos(alpha_t) / 2.0
    y = aw - a0
    k = ((x2 - x1) if internal else (x1 + x2)) - y
    ra1 = d1 / 2.0 + (ha + x1 - k)
    ra2 = (d2 / 2.0 - (ha - x2 - k)) if internal \
        else (d2 / 2.0 + (ha + x2 - k))
    g1 = math.sqrt(max(0.0, ra1 ** 2 - rb1 ** 2))
    g2 = math.sqrt(max(0.0, ra2 ** 2 - rb2 ** 2))
    T = aw * math.sin(awt)
    u = z2 / z1
    if T <= 1e-12:
        return float("inf"), float("inf")
    if internal:
        # the internal wheel's tip is inside its reference circle, so its
        # contribution to the path is subtracted rather than added
        lA = g2
        lE = g1
    else:
        lA = T - g2
        lE = g1
    if lA <= 1e-12 or abs(T - lE) <= 1e-12:
        return float("inf"), float("inf")
    zeta1 = abs(1.0 - (T - lA) / (u * lA))
    zeta2 = abs(u * lE / (T - lE) - 1.0)
    return zeta1, zeta2


def _balance_slips(x_sum, z1, z2, alpha_t, internal=False, it=200):
    """Find the x1 at which the slip at the pinion root and the slip at the
    wheel root come out equal.

    There is no closed form: the two slips depend on the tip radii, which
    depend on the tip shortening, which depends on the correction being
    solved for. So the difference is scanned and then bisected.

    Scanned, not bisected straight away, for two reasons that both bite.
    The ends of a wide bracket are often DEGENERATE - push the correction
    far enough and the path of contact stops existing, and the slip is
    infinite rather than large - so a bracket chosen by its ends alone gets
    thrown away even when the root is sitting in the middle of it. And the
    slips are magnitudes, so the difference can change sign more than once;
    the first crossing is the one that matters, because past it the pinion
    tip has gone beyond where the slip reverses.

    Falls back to an even split only if there is genuinely no crossing, in
    which case the caller is no worse off than with 'Equally'."""
    def diff(x1):
        a, b = specific_slips(z1, z2, alpha_t, x1, x_sum - x1,
                              internal=internal)
        for v in (a, b):
            if v != v or v == float("inf"):     # NaN or a degenerate mesh
                return None
        return a - b

    c = x_sum / 2.0
    n = 161
    lo_x, hi_x = c - 2.0, c + 2.0
    grid = [lo_x + (hi_x - lo_x) * i / float(n - 1) for i in range(n)]
    prev = None
    bracket = None
    for x in grid:
        d = diff(x)
        if d is None:
            prev = None
            continue
        if d == 0.0:
            return x, x_sum - x
        if prev is not None and prev[1] * d < 0:
            bracket = (prev[0], x, prev[1], d)
            break
        prev = (x, d)
    if bracket is None:
        return x_sum / 2.0, x_sum / 2.0
    lo, hi, flo, _fhi = bracket
    for _ in range(it):
        mid = 0.5 * (lo + hi)
        fm = diff(mid)
        if fm is None:
            break
        if flo * fm <= 0:
            hi = mid
        else:
            lo, flo = mid, fm
    x1 = 0.5 * (lo + hi)
    return x1, x_sum - x1


def solve_design(guide, mn, z1, z2, aw_target, ratio, beta_deg,
                 alpha_n_deg=20.0, x_sum=0.0, internal=False,
                 reach=REACH_CORRECTION, snap_module=False):
    """Solve for whichever quantity the Design Guide names.

    Returns (mn, z1, z2, beta_deg, x_sum, aw, notes) - the centre distance
    among them, because three of the five guides change it. Everything
    passed in that is not being solved for is returned unchanged, so the
    caller can put the answer straight back on the Design tab."""
    notes = []
    mn = float(mn); z1 = int(z1); z2 = int(z2)
    beta_deg = float(beta_deg)
    x_sum = float(x_sum)
    aw_target = float(aw_target)
    sgn = -1.0 if internal else 1.0

    if guide == GUIDE_CENTRE:
        aw = centre_distance(mn, z1, z2, beta_deg, alpha_n_deg,
                             x_sum / 2.0, x_sum / 2.0, internal)
        return mn, z1, z2, beta_deg, x_sum, aw, notes

    if guide == GUIDE_MODULE:
        # a_w scales with m_n at fixed teeth, shifts and helix, so one
        # evaluation gives the module exactly
        a1 = centre_distance(1.0, z1, z2, beta_deg, alpha_n_deg,
                             x_sum / 2.0, x_sum / 2.0, internal)
        if a1 <= 0:
            notes.append("The centre distance came out zero, so no module "
                         "can be solved for.")
            return mn, z1, z2, beta_deg, x_sum, aw_target, notes
        mn = aw_target / a1
        if snap_module:
            m2 = nearest_module(mn)
            notes.append("Module %.4f rounded to the standard %.4g; the "
                         "centre distance is now %.4f, not %.4f."
                         % (mn, m2, a1 * m2, aw_target))
            mn = m2
        return mn, z1, z2, beta_deg, x_sum, a1 * mn, notes

    if guide == GUIDE_TEETH:
        # hold the module and the ratio, pick the tooth counts that land
        # nearest the target centre distance
        best = None
        for zz1 in range(max(5, z1 - 40), z1 + 41):
            zz2 = int(round(zz1 * ratio))
            if zz2 < 5 or (internal and zz2 <= zz1):
                continue
            a = centre_distance(mn, zz1, zz2, beta_deg, alpha_n_deg,
                                x_sum / 2.0, x_sum / 2.0, internal)
            e = abs(a - aw_target)
            if best is None or e < best[0]:
                best = (e, zz1, zz2, a)
        if best is None:
            notes.append("No tooth pair fits that ratio.")
            return mn, z1, z2, beta_deg, x_sum, aw_target, notes
        _e, z1, z2, aw = best
        got = float(z2) / z1
        if abs(got - ratio) > 1e-9:
            notes.append("Tooth counts are whole numbers, so the ratio is "
                         "%d/%d = %.6f and not the %.6f asked for - a "
                         "%.3f %% difference."
                         % (z2, z1, got, ratio,
                            100.0 * (got / ratio - 1.0)))
        if abs(aw - aw_target) > 1e-9:
            notes.append(
                "%d/%d teeth at module %.4g put the centres %.4f mm apart, "
                "not the %.4f asked for: tooth counts are whole numbers and "
                "no pair of them lands exactly there. Solve for Total Unit "
                "Correction next to close the last %.4f mm."
                % (z1, z2, mn, aw, aw_target, aw_target - aw))
        return mn, z1, z2, beta_deg, x_sum, aw, notes

    if guide == GUIDE_MODULE_TEETH:
        # Hold the centre distance and the ratio; choose the module and the
        # tooth counts, then bend either the correction or the helix angle
        # to land exactly on the distance.
        #
        # The rule is NOT "whichever module happens to hit the distance
        # exactly" - that picks the finest one in the series, and a fine
        # module is a weak tooth. It is "the LARGEST module in the series
        # that still gives a pinion big enough not to undercut and needs
        # only a modest correction to reach the distance", which is the
        # choice an engineer would make and the one that carries the most
        # load for a given size.
        at0 = transverse_pressure_angle(alpha_n_deg, beta_deg)
        zmin = 2.0 / (math.sin(at0) ** 2)        # no undercut at x = 0
        z1_floor = max(5, int(math.ceil(zmin - 1e-9)))
        cands = []
        for m in sorted(set(MODULE_SERIES_1 + MODULE_SERIES_2),
                        reverse=True):
            mt = transverse_module(m, beta_deg)
            if mt <= 0:
                continue
            tot = 2.0 * aw_target / mt           # z2 + z1, or z2 - z1
            if internal:
                if ratio <= 1.0:
                    continue
                zz1 = int(round(tot / (ratio - 1.0)))
            else:
                zz1 = int(round(tot / (1.0 + ratio)))
            zz2 = int(round(zz1 * ratio))
            if zz1 < z1_floor or zz2 < z1_floor:
                continue
            if internal and zz2 - zz1 < 10:
                continue
            xs, _n = _correction_for_centre(m, zz1, zz2, beta_deg,
                                            alpha_n_deg, aw_target, internal)
            cands.append((m, zz1, zz2, xs, _n))
        pick = None
        for (m, zz1, zz2, xs, _n) in cands:
            if abs(xs) <= 1.0 and not _n:
                pick = (m, zz1, zz2, xs, _n)
                break
        if pick is None and cands:
            # nothing within a modest correction: take the one needing the
            # least, and say that is what happened
            pick = min(cands, key=lambda t: abs(t[3]))
            notes.append(
                "No standard module reaches %.4f mm with a correction under "
                "1.0 at this ratio, so module %.4g was taken as the one "
                "needing the least (%+.4f). Either accept the correction or "
                "move the centre distance."
                % (aw_target, pick[0], pick[3]))
        if pick is None:
            notes.append("No module and tooth-count pair fits that centre "
                         "distance and ratio: the pinion would be below the "
                         "%d teeth it needs to escape undercut." % z1_floor)
            return mn, z1, z2, beta_deg, x_sum, aw_target, notes
        mn, z1, z2, x_sum, _n = pick
        notes += [t for t in _n if t not in notes]
        if reach == REACH_HELIX:
            beta2 = _helix_for_centre(mn, z1, z2, aw_target, alpha_n_deg,
                                      internal)
            if beta2 is None:
                notes.append("No helix angle up to 55 degrees reaches that "
                             "centre distance, so the correction was used "
                             "instead.")
            else:
                beta_deg = beta2
                x_sum = 0.0
                notes.append("Helix angle %.4f degrees reaches the centre "
                             "distance with no correction at all. Round it "
                             "to a whole number if the tooling wants one "
                             "and solve for the correction after."
                             % beta_deg)
        aw = centre_distance(mn, z1, z2, beta_deg, alpha_n_deg,
                             x_sum / 2.0, x_sum / 2.0, internal)
        got = float(z2) / z1
        if abs(got - ratio) > 1e-9:
            notes.append("The ratio is %d/%d = %.6f, not the %.6f asked "
                         "for - a %.3f %% difference, which whole tooth "
                         "counts cannot avoid."
                         % (z2, z1, got, ratio,
                            100.0 * (got / ratio - 1.0)))
        return mn, z1, z2, beta_deg, x_sum, aw, notes

    if guide == GUIDE_CORRECTION:
        x_sum, _n = _correction_for_centre(mn, z1, z2, beta_deg,
                                           alpha_n_deg, aw_target, internal)
        notes += _n
        aw = centre_distance(mn, z1, z2, beta_deg, alpha_n_deg,
                             x_sum / 2.0, x_sum / 2.0, internal)
        return mn, z1, z2, beta_deg, x_sum, aw, notes

    notes.append("Unknown design guide %r." % guide)
    return mn, z1, z2, beta_deg, x_sum, aw_target, notes


def _correction_for_centre(mn, z1, z2, beta_deg, alpha_n_deg, aw_target,
                           internal=False):
    """The total unit correction that puts the pair at a given centre
    distance, inverted exactly rather than searched for.

    cos(a_wt) = a_0 cos(a_t) / a_w gives the working angle the distance
    demands, and the involute relation then gives the correction in one
    step."""
    notes = []
    mt = transverse_module(mn, beta_deg)
    at = transverse_pressure_angle(alpha_n_deg, beta_deg)
    a0 = mt * ((z2 - z1) if internal else (z1 + z2)) / 2.0
    if aw_target <= 0 or a0 <= 0:
        return 0.0, ["The centre distance has to be positive."]
    cw = a0 * math.cos(at) / aw_target
    if cw >= 1.0:
        notes.append("A centre distance of %.4f is below the pair's own "
                     "reference distance %.4f, which no amount of negative "
                     "correction reaches: the teeth would have to pass "
                     "through each other. Clamped to the reference "
                     "distance." % (aw_target, a0))
        return 0.0, notes
    awt = math.acos(cw)
    dz = (z2 - z1) if internal else (z1 + z2)
    xs = (inv(awt) - inv(at)) * dz / (2.0 * math.tan(at))
    return xs, notes


def _helix_for_centre(mn, z1, z2, aw_target, alpha_n_deg, internal=False,
                      it=200):
    """The helix angle that reaches a centre distance with no correction, by
    bisection on beta from 0 to 55 degrees - the generator's own limit.

    a_w grows with beta, monotonically, because m_t = m_n/cos(beta) does."""
    def f(b):
        return centre_distance(mn, z1, z2, b, alpha_n_deg, 0.0, 0.0,
                               internal) - aw_target
    lo, hi = 0.0, 55.0
    flo, fhi = f(lo), f(hi)
    if flo > 0 or fhi < 0:
        return None
    for _ in range(it):
        mid = 0.5 * (lo + hi)
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ── loads ────────────────────────────────────────────────────────────
def loads(kind, power_kw, speed_rpm, torque_nm, efficiency=1.0):
    """Whichever of power, speed and torque is missing, from the other two.

        P [W] = T [N.m] * omega [rad/s],  omega = 2 pi n / 60

    Returns (power_kW, speed_rpm, torque_Nm). Efficiency is applied to the
    OUTPUT side, so the pinion carries the full input torque and the wheel
    carries eta times what the ratio would give."""
    P = float(power_kw) * 1000.0
    n = float(speed_rpm)
    T = float(torque_nm)
    if kind == LOAD_TSP:
        P = T * 2.0 * math.pi * n / 60.0
    elif kind == LOAD_PTS:
        n = P * 60.0 / (2.0 * math.pi * T) if T != 0 else 0.0
    else:
        w = 2.0 * math.pi * n / 60.0
        T = P / w if w != 0 else 0.0
    return P / 1000.0, n, T


def tangential_force(torque_nm, d_mm):
    """F_t = 2T/d, with T in N.m and d in mm, giving newtons."""
    if d_mm <= 0:
        return 0.0
    return 2000.0 * float(torque_nm) / float(d_mm)


def force_components(Ft, alpha_t, beta):
    """(tangential, radial, axial) from the tangential force.

        F_r = F_t tan(a_t),  F_a = F_t tan(beta)

    The axial force is the price of a helix: a 20 degree helix puts 36 % of
    the tangential force into the bearings along the shaft, which is why a
    helical pair needs a thrust bearing and a spur pair does not."""
    return (Ft, Ft * math.tan(alpha_t), Ft * math.tan(beta))


# ── the ISO 6336 / DIN 3990 load factors ─────────────────────────────
def agma_qv(iso_grade):
    """The AGMA quality number Qv for an ISO 1328 / DIN 3961 grade.

    The two scales run in OPPOSITE directions: ISO grade 1 is the finest and
    12 the coarsest, while AGMA Qv 15 is the finest and 3 the coarsest. The
    accepted correspondence is Qv = 17 - grade, so ISO 6 is Qv 11 and ISO 10
    is Qv 7.

    This exists as its own function because getting it backwards is not a
    small error - it inverts the dynamic factor, so the coarse gear comes
    out gentler than the fine one - and because something inverted in a
    named function with its own check is a great deal easier to see than
    something inverted inside a formula."""
    return 17.0 - float(iso_grade)


def dynamic_factor(v, quality):
    """K_v, the dynamic factor, by the AGMA 2001 / ISO 6336 Method B form:

        K_v = ( (A + sqrt(200 v)) / A ) ^ B
        A   = 50 + 56 (1 - B)
        B   = 0.25 (12 - Qv) ^ 0.667

    with v the pitch line velocity in m/s and `quality` the accuracy grade
    on the ISO 1328 / DIN 3961 scale, where 1 is finest. It is converted to
    AGMA's Qv first, because B is written in terms of Qv and the two scales
    run opposite ways.

    B grows as the gear gets COARSER, so a grade-10 gear at 5 m/s picks up
    about 33 % extra load and a grade-6 one about 8 %. That is the whole
    reason the accuracy grade is on the Calculation tab.

    The formula's stated range is Qv 6 to 11, so Qv is clamped there; a
    finer gear than grade 6 is treated as grade 6 rather than extrapolated
    to a dynamic factor of exactly 1, which the unclamped formula would
    give at Qv 12 for any velocity at all."""
    Qv = max(6.0, min(11.0, agma_qv(quality)))
    B = 0.25 * (12.0 - Qv) ** 0.667
    A = 50.0 + 56.0 * (1.0 - B)
    return ((A + math.sqrt(200.0 * max(0.0, v))) / A) ** B


def face_load_factor(b, d1, stiff="medium"):
    """K_Hbeta, the face load factor, from the b/d ratio.

    A wide thin pinion twists under load and the tooth contact shifts to one
    end: that is the whole content of this factor. The three stiffness cases
    bracket what ISO 6336 Annex C gives for a pinion between bearings, one
    overhung, and one on a stiff straddle mount."""
    if d1 <= 0 or b <= 0:
        return 1.0
    r = b / d1
    base = {"stiff": 0.10, "medium": 0.18, "soft": 0.30}.get(stiff, 0.18)
    return 1.0 + base * r + 0.02 * r * r


def transverse_load_factor(eps_gamma, quality):
    """K_Halpha, the transverse load factor: how unevenly the load is shared
    between the teeth in contact at once.

    One when a single pair carries everything, and growing both with the
    contact ratio - more teeth to share between means more chance of sharing
    it badly - and with a coarser grade."""
    e = max(1.0, float(eps_gamma))
    q = max(1.0, min(12.0, float(quality)))
    rate = 0.02 + (0.012 * (q - 5.0) if q > 5.0 else 0.0)
    return 1.0 + (e - 1.0) * rate


def zone_factor(alpha_t, alpha_wt, beta_b):
    """Z_H, the zone factor:

        Z_H = sqrt( 2 cos(beta_b) cos(a_wt) / (cos^2(a_t) sin(a_wt)) )

    For a 20 degree spur pair with no shift this is 2.495, which is the
    number every textbook quotes, and the suite checks it comes out."""
    if alpha_wt <= 0:
        return 0.0
    return math.sqrt(2.0 * math.cos(beta_b) * math.cos(alpha_wt)
                     / (math.cos(alpha_t) ** 2 * math.sin(alpha_wt)))


def elasticity_factor(E1, nu1, E2, nu2):
    """Z_E, the elasticity factor:

        Z_E = sqrt( 1 / (pi ((1-nu1^2)/E1 + (1-nu2^2)/E2)) )

    Steel on steel at 206000 N/mm2 and nu 0.3 gives 189.8, which is the
    tabulated value."""
    s = (1.0 - nu1 ** 2) / float(E1) + (1.0 - nu2 ** 2) / float(E2)
    if s <= 0:
        return 0.0
    return math.sqrt(1.0 / (math.pi * s))


def contact_ratio_factor_H(eps_a, eps_b):
    """Z_epsilon, the contact ratio factor for pitting.

    Two branches, and which one applies depends on the overlap ratio:
        eps_b < 1 : sqrt( (4 - eps_a)/3 (1 - eps_b) + eps_b / eps_a )
        eps_b >= 1: sqrt( 1 / eps_a )
    A spur pair has eps_b = 0 and falls on the first."""
    ea = max(1e-9, float(eps_a))
    eb = max(0.0, float(eps_b))
    if eb < 1.0:
        return math.sqrt((4.0 - ea) / 3.0 * (1.0 - eb) + eb / ea)
    return math.sqrt(1.0 / ea)


def helix_factor_H(beta):
    """Z_beta = sqrt(cos(beta))."""
    return math.sqrt(math.cos(beta))


def contact_ratio_factor_F(eps_a):
    """Y_epsilon = 0.25 + 0.75/eps_alpha, the contact ratio factor for root
    bending."""
    ea = max(1e-9, float(eps_a))
    return 0.25 + 0.75 / ea


def helix_factor_F(beta, eps_b):
    """Y_beta, the helix factor for bending. Capped at eps_beta = 1 and at
    beta = 30 degrees, as ISO 6336-3 does."""
    eb = min(1.0, max(0.0, float(eps_b)))
    bd = min(30.0, abs(math.degrees(beta)))
    y = 1.0 - eb * bd / 120.0
    return max(0.75, y)


DEFAULT_FACTORS = {
    "KA": 1.0,          # application factor: the duty, not the gear
    "Kv": None,         # None means "work it out from the velocity"
    "KHbeta": None,     # None means "work it out from b/d"
    "KHalpha": None,
    "KFbeta": None,
    "KFalpha": None,
    "SHmin": 1.0,       # minimum safety against pitting
    "SFmin": 1.5,       # minimum safety against tooth breakage
    "ZNT": 1.0, "ZL": 1.0, "ZV": 1.0, "ZR": 1.0, "ZW": 1.0, "ZX": 1.0,
    "YNT": 1.0, "YdrelT": 1.0, "YRrelT": 1.0, "YX": 1.0,
    "Kf": 1.6,          # fillet stress concentration for the direct route
    "stiffness": "medium",
}

# Which of the above are left at 1.0 unless the user sets them, and what
# each one actually covers. The panel shows this; a factor silently at 1.0
# is the difference between a calculation and a number.
UNSET_FACTOR_MEANING = {
    "KA": "application factor - shock and duty from the driven machine, not "
          "a property of the gear. 1.0 is a uniform drive; 1.25 to 1.75 "
          "covers most machinery.",
    "ZNT": "life factor for pitting - 1.0 is the endurance limit at 5e7 "
           "cycles; a short life allows more.",
    "ZL": "lubricant factor.",
    "ZV": "velocity factor.",
    "ZR": "roughness factor.",
    "ZW": "work hardening factor - a hardened pinion running against a "
          "softer wheel work-hardens it.",
    "ZX": "size factor for pitting.",
    "YNT": "life factor for bending.",
    "YdrelT": "relative notch sensitivity.",
    "YRrelT": "relative surface factor of the root fillet.",
    "YX": "size factor for bending.",
}


def root_bending(mn, zn, alpha_n, x, df, b, Ft, Kf=1.6, ha=1.0):
    """Tooth root bending stress from the real tooth section, in the normal
    plane and on the VIRTUAL spur gear a helical tooth breaks across.

    The tooth is a cantilever: the tangential force acts near the tip and
    the section that fails is at the root, so

        sigma = Kf . 6 F h / (b s^2)

    with s the tooth thickness at that section and h the height above it.

    One honest limitation, the same one the spur routine in the workbench
    has. On a small gear the ROOT circle falls INSIDE the base circle - a
    20-tooth 20-degree gear has its root at 0.875 d and its base at
    0.940 d - and below the base circle there is no involute: the flank
    there is the trochoid the cutter leaves, which depends on the cutter and
    not on the gear. Rather than extrapolate an involute where none exists,
    the section is taken at the base circle in that case. The tooth is
    thinner there than at the true root, so the stress comes out HIGH -
    the safe direction to be wrong in - and `clipped` says it happened.

    Returns (sigma, s, h, d_section, clipped, YFYS) where YFYS is the
    product of form and stress-correction factors this stress IMPLIES,
    sigma b m_n / F_t, so it can be set beside the 4.0 to 4.8 an ISO 6336
    chart gives for a tooth of that size."""
    d = mn * float(zn)
    db = d * math.cos(alpha_n)
    dsec = float(df)
    clipped = False
    if dsec < db:
        dsec = db
        clipped = True
    s_t = tooth_thickness(mn, zn, alpha_n, 0.0, x, dsec)
    if s_t is None or s_t <= 0 or b <= 0:
        return None
    da = d + 2.0 * mn * (ha + float(x))
    h = (da - dsec) / 2.0
    if h <= 0:
        return None
    sig = float(Kf) * 6.0 * float(Ft) * h / (float(b) * s_t * s_t)
    yfys = sig * float(b) * mn / float(Ft) if Ft else 0.0
    return sig, s_t, h, dsec, clipped, yfys


def hertz_line(w, R1, R2, E1, nu1, E2, nu2):
    """Peak Hertzian pressure for two cylinders in line contact under a load
    per unit length w:

        p = sqrt( w / (pi R* ((1-nu1^2)/E1 + (1-nu2^2)/E2)) )

    with 1/R* = 1/R1 + 1/R2. A negative radius is a concave surface, which
    is what the internal gear's flank is, and that is exactly why internal
    gears carry more load for the same size - R* is larger."""
    if R1 == 0 or R2 == 0:
        return 0.0
    inv_R = 1.0 / R1 + 1.0 / R2
    if inv_R <= 0:
        return 0.0
    cs = (1.0 - nu1 ** 2) / float(E1) + (1.0 - nu2 ** 2) / float(E2)
    if cs <= 0:
        return 0.0
    return math.sqrt(float(w) * inv_R / (math.pi * cs))


def check(g, torque1_nm, material1, material2, factors=None, quality=7,
          method=METHOD_ISO, b=None, speed1_rpm=None):
    """The strength check: contact (pitting) and tooth root bending, both
    gears.

    `material1`/`material2` are dicts carrying sigma_Hlim, sigma_Flim, E and
    nu. Returns a dict of the forces, every factor that went into the
    answer, the stresses, the permissible stresses and the safety factors,
    plus `notes` - which says what was assumed and names every factor still
    sitting at 1.0.

    Both stresses are computed twice on purpose. The contact stress comes
    from the ISO zone, elasticity, contact-ratio and helix factors AND from
    the direct Hertzian line solution at the pitch point; the root stress
    from the ISO form AND from the tooth measured as a real cantilever. One
    number with nothing to compare it against is not a check, so where the
    two routes disagree by more than a few percent the notes say so."""
    f = dict(DEFAULT_FACTORS)
    f.update(factors or {})
    notes = []
    bw = float(b or min([v for v in (g["b1"], g["b2"]) if v] or [0.0]))
    if bw <= 0:
        return {"notes": ["No face width, so there is nothing to check."]}
    d1, d2 = g["d1"], g["d2"]
    Ft = tangential_force(torque1_nm, d1)
    Ft, Fr, Fa = force_components(Ft, g["alpha_t"], g["beta"])
    out = {"Ft": Ft, "Fr": Fr, "Fa": Fa, "b": bw, "notes": notes,
           "method": method, "quality": quality,
           "torque1": float(torque1_nm),
           "torque2": float(torque1_nm) * g["u"]}

    v = None
    if speed1_rpm:
        v = math.pi * d1 * 1e-3 * float(speed1_rpm) / 60.0   # m/s
        out["v"] = v
        out["speed2"] = float(speed1_rpm) / g["u"]

    KA = float(f["KA"])
    if f["Kv"] is not None:
        Kv = float(f["Kv"])
    elif v is not None:
        Kv = dynamic_factor(v, quality)
    else:
        Kv = 1.0
        notes.append("K_v is 1.0: no pitch line velocity was given, so this "
                     "is a static check. Enter the speed and it is worked "
                     "out from the velocity and the accuracy grade.")
    KHb = float(f["KHbeta"]) if f["KHbeta"] is not None \
        else face_load_factor(bw, d1, f["stiffness"])
    KHa = float(f["KHalpha"]) if f["KHalpha"] is not None \
        else transverse_load_factor(g["eps_gamma"], quality)
    KFb = float(f["KFbeta"]) if f["KFbeta"] is not None else KHb
    KFa = float(f["KFalpha"]) if f["KFalpha"] is not None else KHa
    Kall_H = KA * Kv * KHb * KHa
    Kall_F = KA * Kv * KFb * KFa
    out.update({"KA": KA, "Kv": Kv, "KHbeta": KHb, "KHalpha": KHa,
                "KFbeta": KFb, "KFalpha": KFa,
                "K_H": Kall_H, "K_F": Kall_F})

    # ---- contact, the ISO route ----
    ZH = zone_factor(g["alpha_t"], g["alpha_wt"], g["beta_b"])
    ZE = elasticity_factor(material1["E"], material1["nu"],
                           material2["E"], material2["nu"])
    Ze = contact_ratio_factor_H(g["eps_alpha"], g["eps_beta"])
    Zb = helix_factor_H(g["beta"])
    u = g["u"]
    sgn = -1.0 if g["internal"] else 1.0
    sH0 = ZH * ZE * Ze * Zb * math.sqrt(
        max(0.0, Ft / (d1 * bw) * (u + sgn) / u))
    sH = sH0 * math.sqrt(Kall_H)
    out.update({"ZH": ZH, "ZE": ZE, "Zeps": Ze, "Zbeta": Zb,
                "sigma_H0": sH0, "sigma_H": sH})

    # ---- contact, the direct Hertzian route, at the pitch point ----
    # the flanks there are cylinders of radius d sin(a_wt)/2; the internal
    # wheel's is concave, so its radius is negative
    R1 = g["dw1"] * math.sin(g["alpha_wt"]) / 2.0
    R2 = sgn * g["dw2"] * math.sin(g["alpha_wt"]) / 2.0
    Fn = Ft / math.cos(g["alpha_wt"]) / math.cos(g["beta_b"])
    pH = hertz_line(Fn * Kall_H / bw, R1, R2, material1["E"],
                    material1["nu"], material2["E"], material2["nu"])
    out["sigma_H_hertz"] = pH
    # The two routes are not two opinions: they are the same stress, and
    # the factor between them is known in closed form.
    #
    #   sigma_H(ISO) / p(Hertz) = Z_eps . Z_beta . cos(beta_b)
    #                             . sqrt(cos(a_wt)/cos(a_t))
    #
    # Z_eps and Z_beta share the load over more than one tooth pair, which
    # the single-line Hertzian solution does not; cos(beta_b) is the
    # contact line lengthening with the helix; and the square root is
    # because ISO writes sigma_H0 on the REFERENCE diameter while the
    # flank curvature is on the WORKING one. For an unshifted spur pair all
    # three collapse and the ratio is exactly Z_eps.
    #
    # So this is a real check rather than a comparison of guesses: it holds
    # to machine precision for spur, shifted, helical and internal pairs
    # alike, and if it ever stops holding, one of the two routes has a bug.
    ratio_expected = (Ze * Zb * math.cos(g["beta_b"])
                      * math.sqrt(math.cos(g["alpha_wt"])
                                  / math.cos(g["alpha_t"])))
    out["H_route_ratio"] = (sH / pH) if pH > 0 else 0.0
    out["H_route_ratio_expected"] = ratio_expected
    if pH > 0 and ratio_expected > 0 \
            and abs(out["H_route_ratio"] / ratio_expected - 1.0) > 1e-6:
        notes.append(
            "The ISO contact stress and the direct Hertzian solution are "
            "out of step by %.4g %% more than the Z_eps . Z_beta . "
            "cos(beta_b) . sqrt(cos a_wt / cos a_t) that should relate them "
            "exactly (%.6f against %.6f). One of the two routes is wrong - "
            "do not use this contact stress."
            % (100.0 * abs(out["H_route_ratio"] / ratio_expected - 1.0),
               out["H_route_ratio"], ratio_expected))

    # ---- root bending, from the real tooth section ----
    Ye = contact_ratio_factor_F(g["eps_alpha"])
    Yb = helix_factor_F(g["beta"], g["eps_beta"])
    out.update({"Yeps": Ye, "Ybeta": Yb})
    bd = math.degrees(g["beta"])
    for (i, mat) in ((1, material1), (2, material2)):
        zn = g["zn1"] if i == 1 else g["zn2"]
        x = g["x1"] if i == 1 else g["x2"]
        # the root diameter in the normal plane of the virtual spur gear
        dfn = g["mn"] * zn - 2.0 * g["mn"] * (g["ha"] + g["c"] - x)
        r = root_bending(g["mn"], zn, g["alpha_n"], x, dfn, bw, Ft,
                         f["Kf"], g["ha"])
        if r is None:
            notes.append("Gear %d's root section could not be measured, so "
                         "it has no bending stress." % i)
            continue
        sig0, s_t, h, dsec, clipped, yfys = r
        sF = sig0 * Ye * Yb * Kall_F
        out["sigma_F%d" % i] = sF
        out["sigma_F0_%d" % i] = sig0
        out["YFYS%d" % i] = yfys
        out["s_root%d" % i] = s_t
        out["h_root%d" % i] = h
        out["d_section%d" % i] = dsec
        if clipped:
            notes.append(
                "Gear %d's root circle (%.3f mm) is inside its base circle "
                "(%.3f mm), where there is no involute - the flank there is "
                "the trochoid the cutter leaves. The section was taken at "
                "the base circle instead, which is thinner than the real "
                "root, so gear %d's bending stress is on the high side."
                % (i, g["mn"] * zn - 2.0 * g["mn"] * (g["ha"] + g["c"] - x),
                   g["mn"] * zn * math.cos(g["alpha_n"]), i))
        if not (3.5 <= yfys <= 6.0):
            notes.append(
                "Gear %d's implied Y_F.Y_S is %.2f, well outside the 4.0 to "
                "4.8 an ISO 6336 chart gives for a tooth of this size. That "
                "is not automatically wrong - a strongly shifted or a very "
                "small tooth leaves the chart - but check it before "
                "trusting gear %d's bending number." % (i, yfys, i))
        elif clipped and yfys > 4.8:
            notes.append(
                "Gear %d's implied Y_F.Y_S is %.2f against the 4.0 to 4.8 "
                "of an ISO 6336 chart. It reads high because the root "
                "section had to be taken at the base circle, which is "
                "thinner than the real root - so the bending stress is "
                "conservative by roughly that margin, not wrong."
                % (i, yfys))

    # ---- permissible stresses and safety factors ----
    for (i, mat) in ((1, material1), (2, material2)):
        sHP = (float(mat["sigma_Hlim"]) * f["ZNT"] * f["ZL"] * f["ZV"]
               * f["ZR"] * f["ZW"] * f["ZX"])
        sFP = (float(mat["sigma_Flim"]) * f["YNT"] * f["YdrelT"]
               * f["YRrelT"] * f["YX"])
        out["sigma_HP%d" % i] = sHP / max(1e-9, f["SHmin"])
        out["sigma_FP%d" % i] = sFP / max(1e-9, f["SFmin"])
        out["SH%d" % i] = (sHP / sH) if sH > 0 else float("inf")
        sF = out.get("sigma_F%d" % i)
        out["SF%d" % i] = (sFP / sF) if sF else float("inf")

    out["SH_min"] = min(out["SH1"], out["SH2"])
    out["SF_min"] = min(out["SF1"], out["SF2"])
    out["SHmin_req"] = float(f["SHmin"])
    out["SFmin_req"] = float(f["SFmin"])
    out["ok_H"] = out["SH_min"] >= float(f["SHmin"])
    out["ok_F"] = out["SF_min"] >= float(f["SFmin"])
    out["ok"] = bool(out["ok_H"] and out["ok_F"])

    if not out["ok_H"]:
        notes.append("Pitting: the lower contact safety is %.3f against the "
                     "%.3f asked for." % (out["SH_min"], f["SHmin"]))
    if not out["ok_F"]:
        notes.append("Tooth breakage: the lower bending safety is %.3f "
                     "against the %.3f asked for."
                     % (out["SF_min"], f["SFmin"]))

    unset = [k for k in UNSET_FACTOR_MEANING
             if abs(float(f.get(k, 1.0)) - 1.0) < 1e-12]
    out["unset_factors"] = unset
    if method == METHOD_NONE:
        notes.append("Geometric calculation only: no strength check was "
                     "asked for, so the stresses above are not a verdict.")
    elif unset:
        notes.append(
            "These factors are at 1.0 because nothing was entered for them, "
            "so the answer is a %s calculation only to that extent: %s. "
            "Each is explained in the Factors dialog."
            % (method, ", ".join(sorted(unset))))
    return out


def load_sharing_ratio(g):
    """AGMA's load sharing ratio m_N.

    For a spur gear AGMA sets it to 1 and puts the whole tangential load on
    one tooth. For a helical gear it is p_N/(0.95.Z), the normal base pitch
    over the length of the line of action, which is how AGMA credits the
    overlap - so it is NOT 1 continued to helical gears, and treating it as
    1 there overstates the contact stress."""
    if abs(g["beta"]) < 1e-12:
        return 1.0
    Z = g["path"]
    pN = math.pi * g["mn"] * math.cos(g["alpha_n"])
    if Z <= 0:
        return 1.0
    return pN / (0.95 * Z)


def agma_geometry_factor_I(g, mN=None):
    """AGMA's pitting geometry factor Z_I (the old I).

        Z_I = cos(awt).sin(awt)/(2.mN) . u/(u +- 1)

    This is the Hertzian geometry at the pitch point and nothing else,
    which is why the AGMA contact stress comes out as the direct Hertz
    solution - see agma_check."""
    if mN is None:
        mN = load_sharing_ratio(g)
    u = g["u"]
    den = (u - 1.0) if g["internal"] else (u + 1.0)
    if den == 0 or mN <= 0:
        return 0.0
    return (math.cos(g["alpha_wt"]) * math.sin(g["alpha_wt"])
            / (2.0 * mN)) * (u / den)


def agma_geometry_factor_J(g, which, YFYS, Yeps=1.0, Ybeta=1.0):
    """AGMA's bending geometry factor Y_J, derived from the tooth this
    pair actually has rather than read off a chart.

    Equating the unfactored AGMA and ISO root stresses,

        (Ft/(b.mt)).(1/YJ) = (Ft/(b.mn)).YF.YS.Yb.Ye
        =>  YJ = cos(beta)/(YF.YS.Yb.Ye)

    so both routes measure the same root section and differ only in their
    factors. AGMA's charted J instead assumes the load at the highest point
    of single tooth contact with its own tip relief, so a value off the
    chart can sit 20 to 40 per cent above this one."""
    d = YFYS * Yeps * Ybeta
    if d <= 0:
        return 0.0
    return math.cos(g["beta"]) / d


AGMA_FACTORS = {
    "Ko": 1.0,          # overload - the duty, AGMA's name for KA
    "Kv": None,         # dynamic, from Qv; None means work it out
    "Ks": 1.0,          # size
    "KH": None,         # load distribution; None means work it out from b/d
    "KB": 1.0,          # rim thickness - thin-rimmed gears only
    "ZR": 1.0,          # surface condition
    "ZN": 1.0,          # stress cycle, pitting
    "YN": 1.0,          # stress cycle, bending
    "ZW": 1.0,          # hardness ratio
    "Ytheta": 1.0,      # temperature
    "YZ": 1.0,          # reliability
    "SH": 1.0,
    "SF": 1.0,
}

AGMA_FACTOR_MEANING = {
    "Ko": "overload factor - shock and duty from the driven machine. 1.0 "
          "is a uniform drive.",
    "Ks": "size factor - AGMA leaves it at 1.0 until there is evidence for "
          "more; a coarse-pitch gear may want 1.25 to 1.5.",
    "KB": "rim thickness factor - above 1.0 only for a thin-rimmed gear "
          "whose rim bends under the tooth load.",
    "ZR": "surface condition factor for pitting - above 1.0 for a rough or "
          "damaged flank.",
    "ZN": "stress cycle factor for pitting - 1.0 is 1e7 cycles; fewer "
          "cycles allow more stress.",
    "YN": "stress cycle factor for bending - 1.0 is 3e6 cycles.",
    "ZW": "hardness ratio factor - a hard pinion work-hardens a softer "
          "wheel, which only helps the wheel.",
    "Ytheta": "temperature factor - 1.0 below about 120 C.",
    "YZ": "reliability factor - 1.0 is one failure in 100; 1.25 is one in "
          "10000.",
}


def agma_check(g, torque1_nm, material1, material2, factors=None, quality=7,
               b=None, speed1_rpm=None):
    """The ANSI/AGMA 2001-D04 / 2101-D04 strength check.

    This is a different calculation from ISO 6336, not the same one with
    different labels: the stresses are built from AGMA's own geometry
    factors Z_I and Y_J and its own K factors, and the allowables are
    divided rather than multiplied by the safety factor.

        sH = ZE.sqrt( Ft.Ko.Kv.Ks.(KH/(dw1.b)).(ZR/ZI) )
        sF = Ft.Ko.Kv.Ks.(1/(b.mt)).(KH.KB/YJ)
        sHP = sHlim.ZN.ZW/(SH.Yt.YZ)      sFP = sFlim.YN/(SF.Yt.YZ)

    Returns the same shape of dict as check(), plus the identity below.

    The one thing worth knowing: with ZR = 1 and a spur gear, AGMA's
    pitting equation is ALGEBRAICALLY the direct Hertz line solution at the
    pitch point. Substituting ZI and dw1 = d1.cos(at)/cos(awt) gives

        sH(AGMA)^2 = ZE^2.Ft.K.2.(u+1)/(d1.b.u.cos(at).sin(awt))

    which is the Hertz pressure for two cylinders of radius
    (d/2).sin(awt). So the ratio sH(ISO)/sH(AGMA) must come out as
    Ze.Zb.cos(bb).sqrt(cos(awt)/cos(at)) - exactly the ISO-to-Hertz ratio.
    That identity is checked here, and a breach means one of the two
    routes is wrong."""
    f = dict(AGMA_FACTORS)
    f.update(factors or {})
    notes = []
    bw = float(b or min([v for v in (g["b1"], g["b2"]) if v] or [0.0]))
    if bw <= 0:
        return {"notes": ["No face width, so there is nothing to check."]}
    d1 = g["d1"]
    Ft0 = tangential_force(torque1_nm, d1)
    Ft, Fr, Fa = force_components(Ft0, g["alpha_t"], g["beta"])
    out = {"Ft": Ft, "Fr": Fr, "Fa": Fa, "b": bw, "notes": notes,
           "method": METHOD_ANSI, "quality": quality,
           "torque1": float(torque1_nm), "torque2": float(torque1_nm) * g["u"]}
    v = None
    if speed1_rpm:
        v = math.pi * d1 * 1e-3 * float(speed1_rpm) / 60.0
        out["v"] = v
        out["speed2"] = float(speed1_rpm) / g["u"]

    Ko = float(f["Ko"])
    Kv = float(f["Kv"]) if f["Kv"] is not None else (
        dynamic_factor(v, quality) if v else 1.0)
    Ks = float(f["Ks"])
    KH = float(f["KH"]) if f["KH"] is not None else face_load_factor(
        bw, d1, f.get("stiffness", "medium"))
    KB = float(f["KB"])
    ZR = float(f["ZR"])
    mN = load_sharing_ratio(g)
    ZI = agma_geometry_factor_I(g, mN)
    ZE = elasticity_factor(material1["E"], material1["nu"],
                           material2["E"], material2["nu"])
    out.update({"Ko": Ko, "Kv": Kv, "Ks": Ks, "KH": KH, "KB": KB,
                "ZR": ZR, "mN": mN, "ZI": ZI, "ZE": ZE,
                # the ISO names too, so one Results pane serves both routes
                "KA": Ko, "KHbeta": KH, "KHalpha": 1.0, "ZEfactor": ZE})
    dw1 = g["dw1"]
    if ZI <= 0 or dw1 <= 0:
        notes.append("AGMA's pitting geometry factor came out at zero, so "
                     "there is no contact stress to report.")
        return out
    sH = ZE * math.sqrt(Ft * Ko * Kv * Ks * (KH / (dw1 * bw)) * (ZR / ZI))
    out["sigma_H"] = sH

    # ---- the identity: AGMA's pitting equation IS the Hertz solution --
    # Substituting ZI and the true normal load per unit length,
    # w = Ft.K/(b.cos(awt).cos(bb)), every term cancels except
    #
    #     sH(AGMA) / p(Hertz) = sqrt( mN . ZR . cos(bb) )
    #
    # so for a spur gear with ZR = 1 the two are the SAME NUMBER, and a
    # helical gear differs only by the overlap credit mN and the base
    # helix. Anything else means one of the two is wrong.
    rho1 = 0.5 * g["dw1"] * math.sin(g["alpha_wt"])
    rho2 = (-1.0 if g["internal"] else 1.0) * \
        0.5 * g["dw2"] * math.sin(g["alpha_wt"])
    w = (Ft * Ko * Kv * Ks * KH
         / (bw * math.cos(g["alpha_wt"]) * math.cos(g["beta_b"])))
    pH = hertz_line(w, rho1, rho2, material1["E"], material1["nu"],
                    material2["E"], material2["nu"])
    out["sigma_H_hertz"] = pH
    if pH > 0:
        ratio = sH / pH
        expect = math.sqrt(mN * ZR * math.cos(g["beta_b"]))
        out["H_route_ratio"] = ratio
        out["H_route_ratio_expected"] = expect
        if expect > 0 and abs(ratio / expect - 1.0) > 1e-9:
            notes.append(
                "AGMA's pitting equation and the direct Hertzian solution "
                "come out %.6f apart where the algebra says %.6f. They are "
                "the same formula rearranged, so one of the two is wrong - "
                "do not use this contact stress." % (ratio, expect))

    # bending: the same real tooth section the ISO route measures
    for i in (1, 2):
        zn = g["zn%d" % i]
        rb = root_bending(g["mn"], zn, g["alpha_n"], g["x%d" % i],
                          g["df%d" % i], bw, Ft, f.get("Kf", 1.6),
                          g["ha"])
        if rb is None:
            notes.append("The tooth root section of gear %d could not be "
                         "found, so its bending stress is missing." % i)
            continue
        YFYS = rb[5]
        YJ = agma_geometry_factor_J(g, i, YFYS,
                                    contact_ratio_factor_F(g["eps_alpha"]),
                                    helix_factor_F(g["beta"], g["eps_beta"]))
        out["YJ%d" % i] = YJ
        out["YFYS%d" % i] = YFYS
        if YJ <= 0:
            continue
        out["sigma_F%d" % i] = (Ft * Ko * Kv * Ks
                                * (1.0 / (bw * g["mt"]))
                                * (KH * KB / YJ))

    Yt = float(f["Ytheta"]); YZ = float(f["YZ"])
    SH = float(f["SH"]); SF = float(f["SF"])
    ZN = float(f["ZN"]); YN = float(f["YN"]); ZW = float(f["ZW"])
    for (i, mat) in ((1, material1), (2, material2)):
        out["sigma_HP%d" % i] = (mat["sigma_Hlim"] * ZN * (ZW if i == 2
                                                           else 1.0)
                                 / (SH * Yt * YZ))
        out["sigma_FP%d" % i] = mat["sigma_Flim"] * YN / (SF * Yt * YZ)
        if out.get("sigma_H"):
            out["SH%d" % i] = out["sigma_HP%d" % i] / out["sigma_H"]
        sf = out.get("sigma_F%d" % i)
        if sf:
            out["SF%d" % i] = out["sigma_FP%d" % i] / sf
    notes.append(
        "AGMA's bending geometry factor YJ is derived from the tooth root "
        "section this pair actually has (YJ1 = %.4f, YJ2 = %.4f), not read "
        "off AGMA's J chart. The chart assumes the load at the highest "
        "point of single tooth contact with AGMA's own tip relief, so a "
        "charted J can sit 20 to 40 per cent above these and give a lower "
        "bending stress." % (out.get("YJ1", 0.0), out.get("YJ2", 0.0)))
    unset = [k for k in AGMA_FACTOR_MEANING
             if abs(float(f.get(k, 1.0)) - 1.0) < 1e-12]
    out["unset_factors"] = unset
    if unset:
        notes.append(
            "These AGMA factors are at 1.0 because nothing was entered for "
            "them: %s. Each is explained in the Factors dialog."
            % ", ".join(sorted(unset)))
    return out


def strength(g, torque1_nm, material1, material2, factors=None, quality=7,
             method=METHOD_ISO, b=None, speed1_rpm=None):
    """The strength check for whichever method the panel names.

    ANSI/AGMA 2001-D04 is a genuinely different formulation and goes to
    agma_check; everything else goes to the ISO 6336 Method B route in
    check(). Offering four names for one calculation would be four labels
    on one answer, so the note this adds says exactly what each name gets
    you here.

    ISO 6336 was developed from DIN 3990, and the Method B equations the
    two share - the zone, elasticity, contact-ratio and helix factors, the
    dynamic factor, the face and transverse load factors, and the tooth
    form - are the ones used here. What separates them in practice is the
    life and material data: DIN 3990's own Z_NT and Y_NT curves and its
    Part 41 annex for vehicle gears, and CSN 01 4686's material tables.
    None of that is implemented, every life factor is at 1.0, and so the
    three names return the same numbers. That is said out loud rather than
    left to be discovered."""
    if method == METHOD_ANSI:
        return agma_check(g, torque1_nm, material1, material2, factors,
                          quality, b, speed1_rpm)
    out = check(g, torque1_nm, material1, material2, factors, quality,
                method, b, speed1_rpm)
    notes = out.setdefault("notes", [])
    if method == METHOD_DIN:
        notes.append(
            "DIN 3990 shares its Method B equations with ISO 6336, which is "
            "what ran. The two part company over the life and material data "
            "- DIN's own Z_NT and Y_NT curves and its Part 41 annex for "
            "vehicle gears - and none of that is implemented, so this "
            "answer is identical to the ISO 6336 one.")
    elif method == METHOD_CSN:
        notes.append(
            "CSN 01 4686 follows DIN 3990's formulas with its own material "
            "and factor tables. The formulas ran; the CSN tables are not "
            "implemented, so this answer is identical to the ISO 6336 one. "
            "The accuracy grades under CSN do come from its own table.")
    return out


# Which factors the Factors dialog offers, per method: the key in the
# factors dict, the label, the range and the number of decimals. The sets
# are different because the methods are different - an AGMA calculation
# has no K_Halpha and an ISO one has no rim thickness factor.
FACTOR_ROWS_ISO = (
    ("KA", "Application Factor (KA)", 0.5, 5.0, 3),
    ("Kv", "Dynamic Factor (Kv)", 0.0, 5.0, 4),
    ("KHbeta", "Face Load Factor, contact (KHb)", 0.0, 5.0, 4),
    ("KHalpha", "Transverse Load Factor, contact (KHa)", 0.0, 5.0, 4),
    ("KFbeta", "Face Load Factor, bending (KFb)", 0.0, 5.0, 4),
    ("KFalpha", "Transverse Load Factor, bending (KFa)", 0.0, 5.0, 4),
    ("ZNT", "Life Factor, pitting (ZNT)", 0.1, 5.0, 4),
    ("ZL", "Lubricant Factor (ZL)", 0.1, 2.0, 4),
    ("ZV", "Velocity Factor (ZV)", 0.1, 2.0, 4),
    ("ZR", "Roughness Factor (ZR)", 0.1, 2.0, 4),
    ("ZW", "Work Hardening Factor (ZW)", 0.1, 2.0, 4),
    ("ZX", "Size Factor, pitting (ZX)", 0.1, 2.0, 4),
    ("YNT", "Life Factor, bending (YNT)", 0.1, 5.0, 4),
    ("YdrelT", "Relative Notch Sensitivity (YdrelT)", 0.1, 2.0, 4),
    ("YRrelT", "Relative Surface Factor (YRrelT)", 0.1, 2.0, 4),
    ("YX", "Size Factor, bending (YX)", 0.1, 2.0, 4),
    ("Kf", "Root Fillet Stress Concentration (Kf)", 1.0, 4.0, 3),
    ("SHmin", "Minimal Factor of Safety, contact", 0.1, 10.0, 3),
    ("SFmin", "Minimal Factor of Safety, bending", 0.1, 10.0, 3),
)

FACTOR_ROWS_AGMA = (
    ("Ko", "Overload Factor (Ko)", 0.5, 5.0, 3),
    ("Kv", "Dynamic Factor (Kv)", 0.0, 5.0, 4),
    ("Ks", "Size Factor (Ks)", 0.5, 3.0, 4),
    ("KH", "Load Distribution Factor (KH)", 0.0, 5.0, 4),
    ("KB", "Rim Thickness Factor (KB)", 1.0, 3.0, 4),
    ("ZR", "Surface Condition Factor (ZR)", 0.5, 3.0, 4),
    ("ZN", "Stress Cycle Factor, pitting (ZN)", 0.1, 5.0, 4),
    ("YN", "Stress Cycle Factor, bending (YN)", 0.1, 5.0, 4),
    ("ZW", "Hardness Ratio Factor (ZW)", 0.5, 2.0, 4),
    ("Ytheta", "Temperature Factor (Yt)", 0.5, 3.0, 4),
    ("YZ", "Reliability Factor (YZ)", 0.5, 3.0, 4),
    ("Kf", "Root Fillet Stress Concentration (Kf)", 1.0, 4.0, 3),
    ("SH", "Factor of Safety, pitting (SH)", 0.1, 10.0, 3),
    ("SF", "Factor of Safety, bending (SF)", 0.1, 10.0, 3),
)

# The Legacy ANSI set: AGMA 218.01 / 2001-B88, where the geometry factors
# are I and J and the elastic coefficient is Cp.
FACTOR_ROWS_LEGACY = (
    ("Ko", "Overload Factor (Ko)", 0.5, 5.0, 3),
    ("Kv", "Dynamic Factor (Kv)", 0.0, 5.0, 4),
    ("Ks", "Size Factor (Ks)", 0.5, 3.0, 4),
    ("KH", "Load Distribution Factor (Km)", 0.0, 5.0, 4),
    ("KB", "Rim Thickness Factor (KB)", 1.0, 3.0, 4),
    ("ZR", "Surface Condition Factor (Cf)", 0.5, 3.0, 4),
    ("Kf", "Root Fillet Stress Concentration (Kf)", 1.0, 4.0, 3),
    ("SH", "Factor of Safety, pitting (SH)", 0.1, 10.0, 3),
    ("SF", "Factor of Safety, bending (SF)", 0.1, 10.0, 3),
)


def factor_rows(method):
    """The Factors dialog's rows for one method, and the dict of defaults
    they edit."""
    if method == METHOD_ANSI:
        return FACTOR_ROWS_AGMA, dict(AGMA_FACTORS)
    return FACTOR_ROWS_ISO, dict(DEFAULT_FACTORS)


def factor_meaning(method):
    """What each factor left at 1.0 actually covers, for the method named."""
    if method == METHOD_ANSI:
        return dict(AGMA_FACTOR_MEANING)
    return dict(UNSET_FACTOR_MEANING)


def geometry_warnings(g):
    """Everything about a pair's geometry that an engineer has to be told
    rather than left to notice: undercut, a knife-edge tip, a contact ratio
    that lets go, and interference on an internal pair."""
    out = []
    if g is None:
        return ["The pair's geometry could not be worked out."]
    for i in (1, 2):
        z = g["z%d" % i]
        x = g["x%d" % i]
        xmin = g["xmin%d" % i]
        if g["internal"] and i == 2:
            continue                     # an internal gear does not undercut
        if x < xmin - 1e-9:
            out.append(
                "Gear %d has %d teeth and a unit correction of %+.4f, below "
                "the %+.4f it needs to escape undercut: the cutter is "
                "digging into the flank below the base circle and the tooth "
                "is thinner at the root than the geometry says."
                % (i, z, x, xmin))
        sa = tip_thickness(g, i)
        if sa is not None and sa < 0.2 * g["mn"]:
            out.append(
                "Gear %d's tip is %.4f mm thick, under 0.2 of the %.4g "
                "module. A tip that thin will not survive case hardening - "
                "it burns through - so take some correction off it."
                % (i, sa, g["mn"]))
        elif sa is not None and sa <= 0:
            out.append("Gear %d's teeth come to a point: the correction has "
                       "run out of tooth." % i)
    # A tip circle that does not reach the base circle contributes nothing
    # to the path of contact, and the sqrt is clamped to zero to keep it
    # real. That clamp makes the contact ratio read HIGHER than the teeth
    # can deliver, so it has to be said rather than left in the number.
    for i in (1, 2):
        ra = g["da%d" % i] / 2.0
        rb = g["db%d" % i] / 2.0
        if (g["internal"] and i == 2 and ra < rb) or \
                (not (g["internal"] and i == 2) and ra < rb):
            out.append(
                "Gear %d's tip circle (%.4f mm diameter) is inside its base "
                "circle (%.4f mm), so none of its tip is an involute and "
                "none of it reaches the line of action. The path of contact "
                "has been clamped at that end, which makes the contact "
                "ratio below read higher than these teeth can deliver."
                % (i, g["da%d" % i], g["db%d" % i]))
    if g["eps_alpha"] <= 0.0:
        out.append(
            "The transverse contact ratio is %.4f. A contact ratio cannot "
            "be negative or zero: the path of contact came out %.4f mm, "
            "which means the tip circles never reach the line of action and "
            "these two gears would not touch at all. This is not a gear "
            "pair - the inputs that produced it are wrong, most often a "
            "correction or a centre distance that the tooth counts cannot "
            "reach." % (g["eps_alpha"], g["path"]))
    elif g["eps_alpha"] < 1.0:
        out.append(
            "The transverse contact ratio is %.4f, below 1: one pair of "
            "teeth lets go before the next takes over, so the drive hammers "
            "once per tooth. Lengthen the teeth or add teeth."
            % g["eps_alpha"])
    elif g["eps_alpha"] < 1.2:
        out.append(
            "The transverse contact ratio is %.4f. Above 1 the drive is "
            "continuous, but under about 1.2 there is no margin for tip "
            "relief, wear or centre-distance error." % g["eps_alpha"])
    if g["internal"] and g["z2"] - g["z1"] < 10:
        out.append(
            "An internal pair with only %d teeth of difference will not "
            "assemble: the pinion tips foul the wheel tips as they pass. "
            "About 10 is the practical minimum for a 20 degree pair."
            % (g["z2"] - g["z1"]))
    if abs(g["k"]) > 1.0:
        out.append(
            "The tip shortening has come out at %.4f of the module. A real "
            "one is a few hundredths: anything approaching a whole module "
            "means the total correction and the centre distance do not "
            "belong to the same pair, and the tip diameters above are "
            "nonsense rather than shortened teeth." % g["k"])
    elif abs(g["k"]) > 1e-9:
        out.append(
            "The tips are shortened by %.4f of the module (k = %.4f) so the "
            "pair keeps its bottom clearance at the opened-up centre "
            "distance. Leave k out and the teeth bottom out."
            % (g["k"], g["k"]))
    return out


# What the Results pane shows, in the generator's order: (label, key, unit).
# ---------------------------------------------------------------------------
# Materials
#
# Indicative ISO 6336-5 figures for material quality MQ at the hardness
# named, which is what a generator can offer before anyone has chosen a
# supplier. They are close to measured values for these grades, but they are
# a group minimum and not a certificate: a final calculation belongs on the
# producer's own data, and the panel says so where it offers them. Each
# entry is (sigma_Hlim, sigma_Flim, E, nu, hardness note).
# ---------------------------------------------------------------------------
GEAR_MATERIALS = {
    "S235 (St 37), normalized": (315.0, 125.0, 206000.0, 0.30, "120 HB"),
    "E295 (St 50), normalized": (375.0, 140.0, 206000.0, 0.30, "160 HB"),
    "C45, normalized": (450.0, 160.0, 206000.0, 0.30, "190 HB"),
    "C45, quenched and tempered": (530.0, 180.0, 206000.0, 0.30, "220 HB"),
    "42CrMo4, quenched and tempered": (680.0, 220.0, 206000.0, 0.30,
                                       "280 HB"),
    "34CrNiMo6, quenched and tempered": (740.0, 240.0, 206000.0, 0.30,
                                         "310 HB"),
    "16MnCr5, case hardened": (1500.0, 430.0, 206000.0, 0.30, "60 HRC"),
    "18CrNiMo7-6, case hardened": (1500.0, 460.0, 206000.0, 0.30, "60 HRC"),
    "42CrMo4, nitrided": (1250.0, 425.0, 206000.0, 0.30, "600 HV"),
    "42CrMo4, induction hardened": (1140.0, 310.0, 206000.0, 0.30, "55 HRC"),
    "GJL-250 (grey cast iron)": (320.0, 70.0, 118000.0, 0.26, "180 HB"),
    "GJS-600-3 (nodular iron)": (490.0, 185.0, 173000.0, 0.28, "230 HB"),
    "GS-52 (cast steel)": (320.0, 140.0, 206000.0, 0.30, "150 HB"),
    "CuSn12 (tin bronze)": (230.0, 70.0, 110000.0, 0.35, "90 HB"),
    "PA66 (polyamide)": (35.0, 30.0, 3000.0, 0.40, "-"),
}

DEFAULT_MATERIAL = "42CrMo4, quenched and tempered"

MATERIAL_WARNING = (
    "These are indicative ISO 6336-5 figures for material quality MQ at the "
    "hardness shown. They are a minimum for a group of materials, not a "
    "certificate for the one you will buy: for a final calculation clear "
    "the box and enter the producer's own values."
)

# The treatment decides which flank strength applies and which of the ISO
# factors are no longer 1.0 - a nitrided flank, for instance, must not be
# given the work-hardening credit a soft wheel gets.
HEAT_TREATMENTS = (
    "Without heat treatment",
    "Through hardened",
    "Case hardened (carburized)",
    "Nitrided",
    "Nitrocarburized",
    "Flame or induction hardened, root hardened",
    "Flame or induction hardened, root not hardened",
)

# Service life presets, in hours - the values the Required Life field's
# drop-down offers.
LIFE_PRESETS = (
    ("Household machines", 2000.0),
    ("Hand tools", 1000.0),
    ("Agricultural machinery", 4000.0),
    ("Machine tools", 20000.0),
    ("Industrial gear units", 25000.0),
    ("Continuous process plant", 100000.0),
    ("Marine main drives", 50000.0),
    ("Lifting gear", 8000.0),
)


def material(name):
    """One material as the strength check wants it, by name.

    An unknown name comes back as the default rather than as None, because
    a missing material must not silently zero the permissible stress - that
    would read as a safety factor of zero rather than as a mistake."""
    v = GEAR_MATERIALS.get(name)
    if v is None:
        v = GEAR_MATERIALS[DEFAULT_MATERIAL]
    return {"name": name if name in GEAR_MATERIALS else DEFAULT_MATERIAL,
            "sigma_Hlim": v[0], "sigma_Flim": v[1], "E": v[2], "nu": v[3],
            "hardness": v[4]}


def new_model():
    """The panel's state, as a plain dict.

    Everything the generator holds lives here and nothing is scraped back
    out of a widget, so the solver reads exactly what the panel shows."""
    return {
        # --- Design tab, Common -------------------------------------
        "guide": GUIDE_MODULE_TEETH,
        "ratio": 2.0,
        "internal": False,
        "size_type": SIZE_MODULE,
        "mn": 3.0,
        "dp": 8.0,                     # diametral pitch, 1/in
        "aw": 90.0,                    # desired centre distance
        "alpha_n": 20.0,
        "beta": 0.0,
        "beta_left": False,            # helix hand, the Flip button
        "corr_method": CORR_NONE,
        "x_sum": 0.0,
        "x1": 0.0, "x2": 0.0,
        "input_type": INPUT_RATIO,
        "reach": REACH_CORRECTION,
        "snap_module": True,
        # --- Design tab, the two gears ------------------------------
        "kind1": MODEL_COMPONENT, "kind2": MODEL_COMPONENT,
        "z1": 18, "z2": 36,
        "b1": 30.0, "b2": 30.0,
        "face1": "", "face2": "",
        "plane1": "", "plane2": "",
        "flip1": False, "flip2": False,
        # --- Unit tooth sizes (More) --------------------------------
        "ha": 1.0, "c": 0.25, "rf": 0.38,
        "gear2_sizes": False,
        "ha2": 1.0, "c2": 0.25, "rf2": 0.38,
        # --- Calculation tab ----------------------------------------
        "method": METHOD_ISO,
        "load_type": LOAD_PST,
        "strength_type": STRENGTH_CHECK,
        "power": 10.0, "speed": 1500.0, "torque": 63.66,
        "efficiency": 0.98,
        "mat1": DEFAULT_MATERIAL, "mat2": DEFAULT_MATERIAL,
        "mat1_locked": True, "mat2_locked": True,
        "sHlim1": 0.0, "sFlim1": 0.0, "E1": 0.0, "nu1": 0.0,
        "sHlim2": 0.0, "sFlim2": 0.0, "E2": 0.0, "nu2": 0.0,
        "heat1": "Through hardened", "heat2": "Through hardened",
        "life": 25000.0,
        "acc_standard": ACCURACY_STANDARDS[0],
        "quality": 7,
        "factors": dict(DEFAULT_FACTORS),
        "SHmin": 1.0, "SFmin": 1.5,
        # --- placement ----------------------------------------------
        "centre": [0.0, 0.0, 0.0],
        "axis": "Z",
        # --- Preview dialog ------------------------------------------
        "pin1": 0.0, "pin2": 0.0,       # 0 = use the recommended pin
        "spank1": 0, "spank2": 0,       # 0 = use the recommended count
        "show_wires": False,
    }


def model_materials(model):
    """The two materials the check should use: the library entry while the
    row is locked, and whatever the user typed once it is not."""
    out = []
    for i in (1, 2):
        m = material(model.get("mat%d" % i))
        if not model.get("mat%d_locked" % i, True):
            for (k, mk) in (("sigma_Hlim", "sHlim%d"), ("sigma_Flim", "sFlim%d"),
                            ("E", "E%d"), ("nu", "nu%d")):
                v = model.get(mk % i)
                if v:
                    m[k] = float(v)
            m["name"] = "user"
        out.append(m)
    return out


def pitches(g):
    """The four circular pitches the Preview dialog lists.

    `p` is the normal circular pitch, the arc from one tooth to the next
    measured in the normal plane; `pt` is the same arc in the plane of
    rotation; `pbt` is the transverse base pitch, which is also the
    spacing of the contact points along the line of action, and `pb` the
    normal base pitch, which is what a span measurement divides into."""
    if g is None:
        return {}
    return {
        "p": math.pi * g["mn"],
        "pt": math.pi * g["mt"],
        "pbt": math.pi * g["mt"] * math.cos(g["alpha_t"]),
        "pb": math.pi * g["mn"] * math.cos(g["alpha_n"]),
    }


def _gear_part(g, which):
    """The one gear's own numbers, so the measurement helpers below do not
    each have to spell out the 1/2 suffixes."""
    i = 2 if int(which) == 2 else 1
    return {
        "z": g["z%d" % i], "x": g["x%d" % i],
        "d": g["d%d" % i], "db": g["db%d" % i],
        "da": g["da%d" % i], "df": g["df%d" % i],
        "b": g["b%d" % i], "zn": g["zn%d" % i],
        "internal": bool(g["internal"]) and i == 2,
    }


def span_teeth(g, which):
    """How many teeth a span measurement should reach across.

    The jaws of a gear-tooth micrometer sit on a line tangent to the base
    circle, so the two outermost flanks are touched at the radius

        d_M = sqrt(db^2 + W^2)

    and the span is only worth taking if that radius falls on the working
    part of the flank. Choosing the count so d_M lands on the reference
    circle puts it in the middle of the flank, which is why this solves
    W = d sin(at) for the count and then rounds."""
    if g is None:
        return 0
    p = _gear_part(g, which)
    if p["internal"] or p["db"] <= 0:
        return 0
    mn = g["mn"]; an = g["alpha_n"]; at = g["alpha_t"]
    target = p["d"] * math.sin(at)
    denom = mn * math.cos(an)
    if denom <= 0:
        return 0
    k = 0.5 + (target / denom - p["z"] * inv(at)
               - 2.0 * p["x"] * math.tan(an)) / math.pi
    k = int(round(k))
    return max(1, min(p["z"] // 2 if p["z"] > 2 else 1, k))


def span_measurement(g, which, k=None):
    """The base tangent length over `k` teeth, the count used, and the
    diameter at which the jaws touch.

    This is DIN 3960's

        W = mn.cos(an).[pi.(k - 0.5) + z.inv(at)] + 2.x.mn.sin(an)

    measured in the normal plane, so a helical gear's reading is taken
    with the micrometer turned to the helix. The contact diameter comes
    back with it because a span whose contact falls below the active root
    or above the tip is a reading that cannot be taken, and the caller
    has no other way to know."""
    if g is None:
        return None
    p = _gear_part(g, which)
    if p["internal"] or p["db"] <= 0:
        return None
    if k is None:
        k = span_teeth(g, which)
    k = int(k)
    if k < 1:
        return None
    mn = g["mn"]; an = g["alpha_n"]; at = g["alpha_t"]
    W = (mn * math.cos(an) * (math.pi * (k - 0.5) + p["z"] * inv(at))
         + 2.0 * p["x"] * mn * math.sin(an))
    dM = math.sqrt(p["db"] ** 2 + W ** 2)
    return {"W": W, "k": k, "dM": dM,
            "reachable": (p["df"] < dM < p["da"])}


def best_pin(g, which):
    """The pin or ball diameter that touches the flank at the reference
    circle, which is where a measurement is least sensitive to the pin
    being slightly the wrong size.

    Setting the contact pressure angle to at in the relation below turns
    the transcendental involute equation into the closed form

        aM = at + pi/(2.z) - 2.x.tan(an)/z

    and the pin follows from dp = db.(tan(aM) - tan(at)). For a 20 degree
    uncorrected gear this lands near 1.73 modules, which is the figure the
    pin tables give."""
    if g is None:
        return 0.0
    p = _gear_part(g, which)
    if p["db"] <= 0 or p["z"] < 1:
        return 0.0
    an = g["alpha_n"]; at = g["alpha_t"]
    sgn = -1.0 if p["internal"] else 1.0
    aM = at + sgn * (math.pi / (2.0 * p["z"])
                     - 2.0 * p["x"] * math.tan(an) / p["z"])
    if not (0.0 < aM < math.pi / 2.0):
        return 0.0
    return abs(p["db"] * (math.tan(aM) - math.tan(at)))


def over_wires(g, which, pin_d=None):
    """The dimension over (for an internal gear, between) two wires.

    A pin of radius r nestled in a tooth space has its centre on an
    involute of the same base circle, rotated by r/rb, so the centre sits
    at the pressure angle given by

        inv(aM) = dp/db + inv(at) + 2.x.tan(an)/z - pi/(2.z)

    An odd tooth count has no space diametrically opposite, so the two
    pins are one half-space off and the reading closes by cos(pi/(2.z))."""
    if g is None:
        return None
    p = _gear_part(g, which)
    if p["db"] <= 0 or p["z"] < 1:
        return None
    if pin_d is None:
        pin_d = best_pin(g, which)
    pin_d = float(pin_d)
    if pin_d <= 0:
        return None
    an = g["alpha_n"]; at = g["alpha_t"]
    sgn = -1.0 if p["internal"] else 1.0
    invM = (sgn * (pin_d / p["db"] - math.pi / (2.0 * p["z"]))
            + inv(at) + 2.0 * p["x"] * math.tan(an) / p["z"])
    if invM <= 0:
        return None
    aM = inv_inverse(invM)
    if aM is None:
        return None
    # the circle the pin CENTRES sit on - this is a property of one pin and
    # the flank, and has nothing to do with how many teeth there are
    d_centre = p["db"] / math.cos(aM)
    odd = (p["z"] % 2) == 1
    # ...whereas the distance the two pins actually straddle depends on
    # whether there is a space opposite. These are deliberately two names:
    # one value doing both jobs reads correctly and is wrong for odd counts.
    chord = d_centre * math.cos(math.pi / (2.0 * p["z"])) if odd else d_centre
    M = chord - pin_d if p["internal"] else chord + pin_d
    return {"M": M, "pin": pin_d, "alpha_M": aM,
            "alpha_M_deg": math.degrees(aM),
            "d_centre": d_centre, "chord": chord, "odd": odd}


def chordal(g, which):
    """The chordal thickness and chordal addendum - what a gear-tooth
    caliper reads, the chord across one tooth at the reference circle and
    the depth setting that puts the jaws there.

    The arc thickness st subtends 2.st/d at the centre, so the chord is
    d.sin(st/d) and the height from chord to tip is da/2 - (d/2).cos(st/d)."""
    if g is None:
        return None
    p = _gear_part(g, which)
    if p["d"] <= 0:
        return None
    an = g["alpha_n"]; beta = g["beta"]
    sn = g["mn"] * (math.pi / 2.0 + 2.0 * p["x"] * math.tan(an))
    st = sn / math.cos(beta) if math.cos(beta) != 0 else sn
    psi = st / p["d"]
    tc = p["d"] * math.sin(psi)
    ac = p["da"] / 2.0 - (p["d"] / 2.0) * math.cos(psi)
    if p["internal"]:
        # the internal wheel's tooth points inward, so the caliper depth
        # is measured the other way
        ac = (p["d"] / 2.0) * math.cos(psi) - p["da"] / 2.0
    return {"sn": sn, "st": st, "tc": tc, "ac": ac}


def measurements(g, which, pin_d=None, span_k=None):
    """Every per-gear production measurement the Preview dialog lists,
    flattened into one dict of display-ready values."""
    if g is None:
        return {}
    out = dict(_gear_part(g, which))
    out.update(pitches(g))
    out["alpha_t_deg"] = math.degrees(g["alpha_t"])
    out["alpha_w_deg"] = math.degrees(g["alpha_n"])
    out["alpha_wt_deg"] = math.degrees(g["alpha_wt"])
    sp = span_measurement(g, which, span_k)
    if sp:
        out["W"] = sp["W"]; out["zW"] = sp["k"]
        out["W_dM"] = sp["dM"]; out["W_ok"] = sp["reachable"]
    else:
        out["W"] = 0.0; out["zW"] = 0; out["W_dM"] = 0.0; out["W_ok"] = False
    ow = over_wires(g, which, pin_d)
    if ow:
        out["M"] = ow["M"]; out["pin"] = ow["pin"]
        out["M_alpha_deg"] = ow["alpha_M_deg"]; out["M_odd"] = ow["odd"]
    else:
        out["M"] = 0.0; out["pin"] = 0.0
        out["M_alpha_deg"] = 0.0; out["M_odd"] = False
    ch = chordal(g, which)
    if ch:
        out.update(ch)
    return out


PREVIEW_ROWS = (
    ("Base Circular Pitch (ptb)", "pbt", "mm"),
    ("Circular Pitch (p)", "p", "mm"),
    ("Tangential Circular Pitch (pt)", "pt", "mm"),
    ("Tangential Pressure Angle (at)", "alpha_t_deg", "deg"),
    ("Operating Pressure Angle (aw)", "alpha_w_deg", "deg"),
    ("Tangential Operating Pressure Angle (atw)", "alpha_wt_deg", "deg"),
    ("Pitch Diameter (d)", "d", "mm"),
    ("Base Circle Diameter (db)", "db", "mm"),
    ("Root Diameter (df)", "df", "mm"),
    ("Chordal Dimension W", "W", "mm"),
    ("Chordal Dimension Teeth (zW)", "zW", ""),
    ("Dimension Over (Between) Wires (M)", "M", "mm"),
    ("Wire Diameter (dp)", "pin", "mm"),
    ("Chordal Thickness (tc)", "tc", "mm"),
    ("Chordal Addendum (ac)", "ac", "mm"),
)


RESULT_ROWS = (
    ("Center Distance (a)", "aw", "mm"),
    ("Transverse Module (mt)", "mt", "mm"),
    ("Transverse Pressure Angle (at)", "alpha_t_deg", "deg"),
    ("Working Pressure Angle (awt)", "alpha_wt_deg", "deg"),
    ("Base Helix Angle (bb)", "beta_b_deg", "deg"),
    ("Gear Ratio (u)", "u", ""),
    ("Total Unit Correction (xs)", "x_sum", ""),
    ("Centre Distance Change (y)", "y", ""),
    ("Tip Shortening (k)", "k", ""),
    ("Transverse Contact Ratio (ea)", "eps_alpha", ""),
    ("Overlap Ratio (eb)", "eps_beta", ""),
    ("Total Contact Ratio (eg)", "eps_gamma", ""),
)

GEAR_RESULT_ROWS = (
    ("Number of Teeth (z)", "z", ""),
    ("Unit Correction (x)", "x", ""),
    ("Pitch Diameter (d)", "d", "mm"),
    ("Outside Diameter (da)", "da", "mm"),
    ("Root Diameter (df)", "df", "mm"),
    ("Base Circle Diameter (db)", "db", "mm"),
    ("Work Pitch Diameter (dw)", "dw", "mm"),
    ("Facewidth (b)", "b", "mm"),
    ("Virtual Number of Teeth (zn)", "zn", ""),
    ("Tip Tooth Thickness (sa)", "sa", "mm"),
)

CHECK_RESULT_ROWS = (
    ("Tangential Force (Ft)", "Ft", "N"),
    ("Radial Force (Fr)", "Fr", "N"),
    ("Axial Force (Fa)", "Fa", "N"),
    ("Pitch Line Velocity (v)", "v", "m/s"),
    ("Zone Factor (ZH)", "ZH", ""),
    ("Elasticity Factor (ZE)", "ZE", "sqrt(N/mm2)"),
    ("Contact Ratio Factor (Ze)", "Zeps", ""),
    ("Helix Factor (Zb)", "Zbeta", ""),
    ("Dynamic Factor (Kv)", "Kv", ""),
    ("Face Load Factor (KHb)", "KHbeta", ""),
    ("Transverse Load Factor (KHa)", "KHalpha", ""),
    ("Contact Stress (sH)", "sigma_H", "N/mm2"),
    ("Contact Stress, direct Hertz", "sigma_H_hertz", "N/mm2"),
    ("Bending Stress, gear 1 (sF1)", "sigma_F1", "N/mm2"),
    ("Bending Stress, gear 2 (sF2)", "sigma_F2", "N/mm2"),
    ("Implied YF.YS, gear 1", "YFYS1", ""),
    ("Implied YF.YS, gear 2", "YFYS2", ""),
    ("Contact Safety, gear 1 (SH1)", "SH1", ""),
    ("Contact Safety, gear 2 (SH2)", "SH2", ""),
    ("Bending Safety, gear 1 (SF1)", "SF1", ""),
    ("Bending Safety, gear 2 (SF2)", "SF2", ""),
)


def result_values(g):
    """The geometry results with the derived, display-ready entries added -
    the angles in degrees and the per-gear tip thicknesses."""
    if g is None:
        return {}
    r = dict(g)
    r["alpha_t_deg"] = math.degrees(g["alpha_t"])
    r["alpha_wt_deg"] = math.degrees(g["alpha_wt"])
    r["beta_b_deg"] = math.degrees(g["beta_b"])
    r["beta_deg"] = math.degrees(g["beta"])
    for i in (1, 2):
        sa = tip_thickness(g, i)
        r["sa%d" % i] = sa if sa is not None else 0.0
    return r
