# -*- coding: utf-8 -*-
"""DynFrame shaft model and solver.

The shape of a shaft, its bores, its features, its loads and supports, and
the full strength calculation that goes with them - laid out to match the
Shaft Component Generator: sections built up one at a time, edge features on
the ends and middle features along the length, loads and supports placed at
position markers, and the calculation reported as the diagrams an engineer
reads.

Nothing here imports FreeCAD, Part or Qt. The whole module is numbers in and
numbers out, so every formula in it can be checked against a closed form
without a CAD kernel in the way - which is the only reason to trust any of
it.

Co-ordinates: z runs along the shaft from 0 at the left end. Bending happens
in two planes at once, named as the generator names them - YZ and XZ - and
every diagram is available for each plane and for the resultant.
"""

import math

# ── what a shaft is made of ──────────────────────────────────────────
# Section kinds. A cone takes no middle features and a polygon takes no
# edge features; that restriction is the generator's and it is enforced in
# `feature_allowed` rather than left to the caller to remember.
CYLINDER = "Cylinder"
CONE = "Cone"
POLYGON = "Polygon"
SECTION_KINDS = (CYLINDER, CONE, POLYGON)

# Edge features sit on one end face of a section; only one per edge.
LEFT_EDGE_FEATURES = ("Chamfer", "Fillet", "Lock Nut Groove", "Relief",
                      "Thread", "Plain Keyway Groove",
                      "Keyway Groove with one rounded end")
# The right edge offers fewer: a thread and the two keyway grooves are
# left-edge features only, which is what the generator's own two menus list.
RIGHT_EDGE_FEATURES = ("Chamfer", "Fillet", "Lock Nut Groove", "Relief")
# Middle features sit along a section; any number per section.
MIDDLE_FEATURES = ("Keyway Groove", "Retaining Ring", "Wrench Opening",
                   "Relief D", "Through Hole", "Groove - A", "Groove - B")

LOAD_KINDS = ("Radial Force", "Axial Force", "Continuous Load",
              "Bending Moment", "Torque", "Common Load")
SUPPORT_KINDS = ("Fixed Support", "Free Support")

# Reduced-stress theories offered on the Calculation tab.
HMH = "HMH"
TRESCA = "Tresca-Guest"
REDUCED_MODES = (HMH, TRESCA)

# The shear displacement ratio of a solid cylindrical profile. Radial force
# makes a profile bend AND slide; for a long thin shaft the sliding does not
# show and this can be switched off, but for a short thick one it does.
SHEAR_RATIO_CYLINDER = 1.18

# The stress the ideal-diameter graph solves for, in N/mm2. It is a fixed
# reference, not a material property: the graph shows the SHAPE a shaft
# would have at one constant stress, so it is deliberately independent of
# what the shaft is made of.
IDEAL_DIAMETER_STRESS = 50.0


def feature_allowed(section_kind, where, feature):
    """Whether `feature` may go on `where` ('left', 'right' or 'middle') of a
    section of this kind.

    A cone takes no middle features. A polygon takes no edge features at all
    and only a through hole in the middle. Everything else follows the
    generator's own lists."""
    if section_kind == POLYGON:
        return where == "middle" and feature == "Through Hole"
    if section_kind == CONE and where == "middle":
        return False
    if where == "left":
        return feature in LEFT_EDGE_FEATURES
    if where == "right":
        return feature in RIGHT_EDGE_FEATURES
    if where == "middle":
        return feature in MIDDLE_FEATURES
    return False


def new_section(kind=CYLINDER, L=50.0, d=40.0, d2=None, n=6):
    """One shaft section. `d` is the diameter (the circumscribed diameter of
    a polygon); `d2` is the far-end diameter of a cone; `n` the side count."""
    return {"kind": kind, "L": float(L), "d": float(d),
            "d2": float(d if d2 is None else d2), "n": int(n),
            "left": [], "right": [], "middle": []}


def section_label(s):
    """What the section tree shows for a section."""
    if s["kind"] == CONE:
        return "Cone %gx%g x %g" % (s["d"], s["d2"], s["L"])
    if s["kind"] == POLYGON:
        return "%d-Side %g x %g" % (s["n"], s["d"], s["L"])
    return "Cylinder %g x %g" % (s["d"], s["L"])


def total_length(sections):
    return sum(float(s["L"]) for s in sections)


def section_bounds(sections):
    """(z_start, z_end) of every section, laid end to end from z = 0."""
    out = []
    z = 0.0
    for s in sections:
        out.append((z, z + float(s["L"])))
        z += float(s["L"])
    return out


def position_markers(sections):
    """The z of every position marker: one at each end of a section and one
    in its middle, which is where a load or a support can be attached.

    The generator shows three per section and they are shared between
    neighbours, so a shaft of n sections has 2n+1 of them."""
    out = []
    for (a, b) in section_bounds(sections):
        for z in (a, 0.5 * (a + b)):
            if not out or abs(out[-1] - z) > 1e-9:
                out.append(z)
    L = total_length(sections)
    if not out or abs(out[-1] - L) > 1e-9:
        out.append(L)
    return out


def nearest_marker(sections, z):
    """The position marker a load dropped at z snaps to."""
    ms = position_markers(sections)
    if not ms:
        return float(z)
    return min(ms, key=lambda m: abs(m - float(z)))


# ── the shape at a station ───────────────────────────────────────────
def _d_of(s, a, b, z):
    """The outside diameter of one section at z, with a cone tapering
    linearly between its two ends."""
    if s["kind"] == CONE and b > a:
        t = (z - a) / (b - a)
        return s["d"] + (s["d2"] - s["d"]) * min(1.0, max(0.0, t))
    return float(s["d"])


def section_at(sections, z):
    """The section that governs at z, as (section, z_start, z_end).

    A station exactly on a step belongs to BOTH neighbours, and the one
    that governs is the one with the smaller diameter: the moment is the
    same on either side of the step, so the stress is higher on the thinner
    side, and reporting the thicker side's stress at a step - the very place
    a shaft fails - would understate it. The element stiffnesses are built
    from element MIDPOINTS, never from stations, so this choice decides what
    the stress diagrams say and nothing else."""
    if not sections:
        return None, 0.0, 0.0
    z = float(z)
    best = None
    for (s, (a, b)) in zip(sections, section_bounds(sections)):
        if a - 1e-9 <= z <= b + 1e-9:
            d = _d_of(s, a, b, z)
            if best is None or d < best[0] - 1e-12:
                best = (d, s, a, b)
    if best is None:
        s = sections[-1] if z > 0 else sections[0]
        bd = section_bounds(sections)
        a, b = bd[-1] if z > 0 else bd[0]
        return s, a, b
    return best[1], best[2], best[3]


def outer_at(sections, z):
    """The outside diameter at z. A polygon reports its circumscribed
    diameter, which is what the section properties below then correct."""
    if not sections:
        return 0.0
    s, a, b = section_at(sections, z)
    return _d_of(s, a, b, float(z))


def bore_at(bores_left, bores_right, L, z):
    """The bore diameter at z.

    A left bore is laid from z = 0 rightwards and a right bore from z = L
    leftwards, exactly as the two 'Bore on the ...' lists do. Where both
    reach the same station the larger wins, because the material is gone
    either way."""
    z = float(z)
    d = 0.0
    zz = 0.0
    for b in (bores_left or []):
        a, bb = zz, zz + float(b["L"])
        if a - 1e-9 <= z <= bb + 1e-9:
            if b["kind"] == CONE and bb > a:
                t = (z - a) / (bb - a)
                d = max(d, b["d"] + (b["d2"] - b["d"]) * t)
            else:
                d = max(d, float(b["d"]))
        zz = bb
    zz = float(L)
    for b in (bores_right or []):
        a, bb = zz - float(b["L"]), zz
        if a - 1e-9 <= z <= bb + 1e-9:
            if b["kind"] == CONE and bb > a:
                t = (bb - z) / (bb - a)
                d = max(d, b["d"] + (b["d2"] - b["d"]) * t)
            else:
                d = max(d, float(b["d"]))
        zz = a
    return d


def _poly_I(n, R):
    """Second moment of area of a regular n-gon of circumradius R about a
    centroidal axis, by exact integration of the polygon rather than a
    recalled coefficient.

    A regular polygon has the same second moment about EVERY centroidal
    axis - its inertia tensor is isotropic for n >= 3 - so one value serves
    both planes. As n grows this must approach the circle's pi R^4 / 4, and
    the suite checks that it does."""
    if n < 3 or R <= 0:
        return 0.0
    pts = [(R * math.cos(2.0 * math.pi * k / n),
            R * math.sin(2.0 * math.pi * k / n)) for k in range(n)]
    Ix = 0.0
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        cr = x1 * y2 - x2 * y1
        Ix += cr * (y1 * y1 + y1 * y2 + y2 * y2)
    return abs(Ix) / 12.0


def _poly_A(n, R):
    """Area of a regular n-gon of circumradius R."""
    if n < 3 or R <= 0:
        return 0.0
    return 0.5 * n * R * R * math.sin(2.0 * math.pi / n)


def props_at(sections, bores_left, bores_right, z):
    """(A, I, Ip, D, d) at z: area, second moment of area about a bending
    axis, polar second moment, outside diameter and bore.

    For a polygon the area and second moment are the polygon's, with the
    bore taken off as a circle - a hexagon bar with an axial hole is exactly
    that, and treating it as a round bar of the same width would overstate
    both."""
    L = total_length(sections)
    sec, _a, _b = section_at(sections, z)
    D = outer_at(sections, z)
    d = min(bore_at(bores_left, bores_right, L, z), max(0.0, D - 1e-9))
    kind = sec["kind"] if sec is not None else CYLINDER
    nsides = sec["n"] if sec is not None else 6
    if kind == POLYGON:
        A = _poly_A(nsides, D / 2.0) - math.pi * d * d / 4.0
        I = _poly_I(nsides, D / 2.0) - math.pi * d ** 4 / 64.0
        Ip = 2.0 * I
    else:
        A = math.pi * (D * D - d * d) / 4.0
        I = math.pi * (D ** 4 - d ** 4) / 64.0
        Ip = 2.0 * I
    return max(A, 1e-9), max(I, 1e-12), max(Ip, 1e-12), D, d


def breakpoints(sections, bores_left, bores_right):
    """Every z where the cross-section changes shape: the ends of every
    section and of every bore run. Between two consecutive breakpoints the
    area is a polynomial in z of degree at most two, which is what lets the
    volume below be integrated exactly instead of approximately."""
    L = total_length(sections)
    zs = {0.0, round(L, 9)}
    for (a, b) in section_bounds(sections):
        zs.add(round(a, 9)); zs.add(round(b, 9))
    zz = 0.0
    for b in (bores_left or []):
        zz += float(b["L"])
        zs.add(round(min(L, zz), 9))
    zz = L
    for b in (bores_right or []):
        zz -= float(b["L"])
        zs.add(round(max(0.0, zz), 9))
    return sorted(z for z in zs if -1e-9 <= z <= L + 1e-9)


# three-point Gauss-Legendre on [-1, 1]: exact for polynomials up to the
# fifth degree, and - unlike Simpson - it never samples an end point, so a
# step in diameter is never evaluated at the step itself
_GAUSS3 = ((-0.7745966692414834, 5.0 / 9.0), (0.0, 8.0 / 9.0),
           (0.7745966692414834, 5.0 / 9.0))


def volume(sections, bores_left, bores_right):
    """The shaft's volume in mm3, integrated exactly.

    The area is quadratic in z between breakpoints - constant along a
    cylinder or a prism, quadratic along a cone, because the diameter is
    linear and the area goes as its square - so three-point Gauss on each
    span is not an approximation here but the exact answer. A cone
    therefore contributes its true frustum volume, pi.h/12 (D1^2 + D1.D2 +
    D2^2), and not the mean-diameter cylinder it is often mistaken for."""
    zb = breakpoints(sections, bores_left, bores_right)
    vol = 0.0
    for i in range(len(zb) - 1):
        a, b = zb[i], zb[i + 1]
        h = 0.5 * (b - a)
        if h <= 0:
            continue
        c = 0.5 * (a + b)
        for (x, w) in _GAUSS3:
            vol += w * h * props_at(sections, bores_left, bores_right,
                                    c + h * x)[0]
    return vol


def mass(sections, bores_left, bores_right, density):
    """Mass in kg from a density in kg/m3."""
    if total_length(sections) <= 0 or density <= 0:
        return 0.0
    return volume(sections, bores_left, bores_right) * 1e-9 * float(density)


# ── the calculation ──────────────────────────────────────────────────
def new_model():
    """An empty shaft: one cylinder, no loads, no supports, and the
    calculation properties the Calculation tab starts with."""
    return {
        "sections": [new_section(CYLINDER, 60.0, 40.0),
                     new_section(CYLINDER, 120.0, 50.0),
                     new_section(CYLINDER, 60.0, 40.0)],
        "bores_left": [], "bores_right": [],
        "loads": [], "supports": [],
        "E": 206000.0, "G": 80000.0, "density": 7850.0,
        "use_density": True, "use_shear": True,
        "shear_ratio": SHEAR_RATIO_CYLINDER,
        "ndiv": 200, "reduced": HMH,
        "material": "Steel",
    }


def stations(model):
    """Every z the calculation is evaluated at: the ends of every section,
    every load and support position, and enough evenly spaced points in
    between to make up the division count asked for.

    Section ends are always nodes, so a step in diameter is never averaged
    across an element, and every load lands exactly on a node rather than
    being shuffled to the nearest one."""
    secs = model["sections"]
    L = total_length(secs)
    if L <= 0:
        return [0.0]
    zs = {0.0, L}
    for (a, b) in section_bounds(secs):
        zs.add(round(a, 9)); zs.add(round(b, 9))
    for ld in model.get("loads", []):
        zs.add(round(min(L, max(0.0, float(ld.get("z", 0.0)))), 9))
        if ld.get("kind") == "Continuous Load":
            zs.add(round(min(L, max(0.0, float(ld.get("z", 0.0))
                                    + float(ld.get("L", 0.0)))), 9))
    for sp in model.get("supports", []):
        zs.add(round(min(L, max(0.0, float(sp.get("z", 0.0)))), 9))
    n = max(2, int(model.get("ndiv", 200)))
    for i in range(n + 1):
        zs.add(round(L * i / float(n), 9))
    return sorted(zs)


def _elem_k(E, I, G, A, Le, beta):
    """Hermitian beam element with the shear displacement ratio folded in.

        Phi = 12 E I beta / (G A Le^2)

    Phi = 0 gives back the Euler-Bernoulli element exactly, so switching the
    ratio off leaves the answer the slender theory would have given - which
    is the point: for a long thin shaft the sliding does not show, and for a
    short thick one it does."""
    phi = 0.0
    if beta > 0.0 and G > 0.0 and A > 0.0 and Le > 0.0:
        phi = 12.0 * E * I * beta / (G * A * Le * Le)
    c = E * I / (Le ** 3 * (1.0 + phi))
    L2 = Le * Le
    return [[12.0 * c, 6.0 * Le * c, -12.0 * c, 6.0 * Le * c],
            [6.0 * Le * c, (4.0 + phi) * L2 * c, -6.0 * Le * c,
             (2.0 - phi) * L2 * c],
            [-12.0 * c, -6.0 * Le * c, 12.0 * c, -6.0 * Le * c],
            [6.0 * Le * c, (2.0 - phi) * L2 * c, -6.0 * Le * c,
             (4.0 + phi) * L2 * c]], phi


def _solve_plane(zs, eprops, E, G, beta, point, moment, udl, supports):
    """One bending plane: returns (w, theta, V, M, reactions).

    Two degrees of freedom per node, deflection and rotation. A free support
    holds the deflection; a fixed support holds the deflection and the
    rotation. Shear and moment are read back from the element end forces, so
    they satisfy equilibrium by construction instead of by integrating a
    curve.

    `eprops` carries one (A, I, Ip, D, d) per ELEMENT, taken at its
    midpoint. Averaging the two end stations instead looks equivalent and is
    not: a station sitting on a step belongs to both sides, so the average
    blends two diameters into the element next to the step - where the
    moment is largest - and a 40/30 stepped shaft then comes out 1.2 % stiff
    at 200 divisions and still 0.1 % stiff at 2000. Every section end is a
    station, so no element ever straddles a step and the midpoint is the
    exact value for a prismatic section at any division count."""
    import numpy as np
    n = len(zs)
    ndof = 2 * n
    K = np.zeros((ndof, ndof))
    F = np.zeros(ndof)
    kel = []
    for e in range(n - 1):
        Le = zs[e + 1] - zs[e]
        if Le <= 1e-12:
            kel.append((None, 0.0, 0.0)); continue
        A, I = eprops[e][0], eprops[e][1]
        k, phi = _elem_k(E, I, G, A, Le, beta)
        kel.append((k, Le, phi))
        for a in range(4):
            for b in range(4):
                K[2 * e + a, 2 * e + b] += k[a][b]
    for i, p in enumerate(point):
        F[2 * i] += p
    for i, m in enumerate(moment):
        F[2 * i + 1] += m
    # a distributed load becomes the element's consistent nodal loads, not a
    # pair of lumped forces: the fixed-end moments are what make a uniformly
    # loaded span come out at the textbook 5qL^4/384EI rather than low
    for e in range(n - 1):
        q = udl[e]
        if abs(q) < 1e-15:
            continue
        Le = zs[e + 1] - zs[e]
        F[2 * e] += q * Le / 2.0
        F[2 * e + 1] += q * Le * Le / 12.0
        F[2 * e + 2] += q * Le / 2.0
        F[2 * e + 3] -= q * Le * Le / 12.0
    fixed = []
    for (iz, kind) in supports:
        fixed.append(2 * iz)
        if kind == "Fixed Support":
            fixed.append(2 * iz + 1)
    fixed = sorted(set(fixed))
    free = [i for i in range(ndof) if i not in fixed]
    U = np.zeros(ndof)
    if free and fixed:
        Kff = K[np.ix_(free, free)]
        try:
            U[free] = np.linalg.solve(Kff, F[free])
        except Exception:
            U[free] = np.linalg.lstsq(Kff, F[free], rcond=None)[0]
    R = K.dot(U) - F
    V = [0.0] * n
    M = [0.0] * n
    for e in range(n - 1):
        k, Le, _phi = kel[e]
        if k is None:
            continue
        u = [U[2 * e], U[2 * e + 1], U[2 * e + 2], U[2 * e + 3]]
        fe = [sum(k[a][b] * u[b] for b in range(4)) for a in range(4)]
        q = udl[e]
        if abs(q) > 1e-15:
            fe[0] -= q * Le / 2.0
            fe[1] -= q * Le * Le / 12.0
            fe[2] -= q * Le / 2.0
            fe[3] += q * Le * Le / 12.0
        if e == 0:
            V[0] = fe[0]
            M[0] = -fe[1]
        # at an interior node the value reported is the one just to the LEFT,
        # which is the right-hand end of the element that finishes there: at a
        # point load the two sides genuinely differ and averaging them would
        # erase the step the diagram is meant to show
        V[e + 1] = -fe[2]
        M[e + 1] = fe[3]
    reac = {}
    for (iz, kind) in supports:
        reac[iz] = (R[2 * iz], R[2 * iz + 1] if kind == "Fixed Support" else 0.0)
    return ([U[2 * i] for i in range(n)], [U[2 * i + 1] for i in range(n)],
            V, M, reac)


def tau_max_circular(V, A, D, d):
    """Peak transverse shear stress on a circular section.

        tau = (4V/3A) (D^2 + Dd + d^2)/(D^2 + d^2)

    which is 4V/3A for a solid bar and tends to 2V/A for a thin tube - the
    two textbook results, from one expression. The suite checks both ends
    against the first-moment integral VQ/(I t) rather than against the
    formula itself."""
    if A <= 0 or D <= 0:
        return 0.0
    num = D * D + D * d + d * d
    den = D * D + d * d
    return (4.0 * V / (3.0 * A)) * (num / den if den > 0 else 1.0)


GRAPHS = (("Shear Force", True, "N"),
          ("Bending Moment", True, "N.mm"),
          ("Deflection Angle", True, "rad"),
          ("Deflection", True, "mm"),
          ("Bending Stress", True, "N/mm2"),
          ("Shear Stress", True, "N/mm2"),
          ("Torsion Stress", False, "N/mm2"),
          ("Tension Stress", False, "N/mm2"),
          ("Reduced Stress", False, "N/mm2"),
          ("Ideal Diameter", False, "mm"))
# Gravity in mm/s2. Paired with a density in tonne/mm3 it gives a force in
# newtons directly, because 1 N is 1 t.mm/s2 - which is the whole reason the
# mm-tonne-second system is the one FE work in millimetres uses. A density
# quoted in kg/m3 therefore needs 1e-12, not the 1e-9 that converts it to
# kg/mm3: getting that wrong makes the shaft weigh a thousand times too
# much, and the self-weight check below is what catches it.
GRAVITY = 9810.0


def solve(model):
    """The whole calculation: both bending planes, torsion, axial force, the
    stresses that follow and the diagrams they are read from.

    Returns a dict of per-station lists plus the maxima the Results pane
    shows. `warnings` carries anything the engineer has to be told rather
    than left to notice - an unsupported shaft, torques that do not balance,
    a shaft with no length."""
    secs = model.get("sections") or []
    L = total_length(secs)
    out = {"z": [], "warnings": [], "L": L}
    if L <= 0 or not secs:
        out["warnings"].append("The shaft has no length yet - add a section.")
        return out
    zs = stations(model)
    n = len(zs)
    bl, br = model.get("bores_left"), model.get("bores_right")
    props = [props_at(secs, bl, br, z) for z in zs]
    # one set per element, at its midpoint - see _solve_plane
    eprops = [props_at(secs, bl, br, 0.5 * (zs[e] + zs[e + 1]))
              for e in range(n - 1)]
    E = float(model.get("E", 206000.0))
    G = float(model.get("G", 80000.0))
    beta = (float(model.get("shear_ratio", SHEAR_RATIO_CYLINDER))
            if model.get("use_shear", True) else 0.0)

    def inode(z):
        z = min(L, max(0.0, float(z)))
        return min(range(n), key=lambda i: abs(zs[i] - z))

    sup = []
    for sp in model.get("supports", []):
        sup.append((inode(sp.get("z", 0.0)),
                    sp.get("kind", "Free Support")))
    if not sup:
        out["warnings"].append(
            "No supports: an unsupported shaft is a mechanism, not a "
            "structure. Add at least two (or one fixed) before the "
            "deflections mean anything.")
    elif len(sup) == 1 and sup[0][1] != "Fixed Support":
        out["warnings"].append(
            "One free support only: that still leaves the shaft free to "
            "rotate and translate. Add a second support, or make this one "
            "fixed.")

    # point loads, moments and distributed loads, resolved into the two
    # planes the generator names - YZ and XZ
    P = {"YZ": [0.0] * n, "XZ": [0.0] * n}
    Mo = {"YZ": [0.0] * n, "XZ": [0.0] * n}
    Q = {"YZ": [0.0] * (n - 1), "XZ": [0.0] * (n - 1)}
    axial = []
    torque = []
    for ld in model.get("loads", []):
        kind = ld.get("kind")
        z = min(L, max(0.0, float(ld.get("z", 0.0))))
        ang = math.radians(float(ld.get("angle", 0.0)))
        cy, cx = math.cos(ang), math.sin(ang)
        if kind == "Radial Force":
            F = float(ld.get("F", 0.0))
            P["YZ"][inode(z)] += F * cy
            P["XZ"][inode(z)] += F * cx
        elif kind == "Axial Force":
            axial.append((z, float(ld.get("F", 0.0))))
        elif kind == "Torque":
            torque.append((z, float(ld.get("T", 0.0))))
        elif kind == "Bending Moment":
            M = float(ld.get("M", 0.0))
            P_ = ld.get("plane", "YZ")
            Mo[P_ if P_ in Mo else "YZ"][inode(z)] += M
        elif kind in ("Continuous Load", "Common Load"):
            span = max(1e-9, float(ld.get("L", 0.0)))
            z2 = min(L, z + span)
            q = float(ld.get("q", 0.0))
            if kind == "Common Load":
                q = float(ld.get("F", 0.0)) / span
            for e in range(n - 1):
                a, b = zs[e], zs[e + 1]
                if b <= z + 1e-12 or a >= z2 - 1e-12 or b - a <= 1e-12:
                    continue
                frac = (min(b, z2) - max(a, z)) / (b - a)
                Q["YZ"][e] += q * cy * frac
                Q["XZ"][e] += q * cx * frac
    # self weight acts in the YZ plane, and only when density is in use
    if model.get("use_density", True) and float(model.get("density", 0)) > 0:
        rho = float(model["density"]) * 1e-12       # kg/m3 -> tonne/mm3
        for e in range(n - 1):
            A = 0.5 * (props[e][0] + props[e + 1][0])
            Q["YZ"][e] -= rho * A * GRAVITY

    res = {}
    for pl in ("YZ", "XZ"):
        res[pl] = _solve_plane(zs, eprops, E, G, beta, P[pl], Mo[pl],
                               Q[pl], sup)
    wy, ty, Vy, My, Ry = res["YZ"]
    wx, tx, Vx, Mx, Rx = res["XZ"]

    # torque along the shaft, and the twist it causes
    Tsum = sum(t for (_z, t) in torque)
    if torque and abs(Tsum) > 1e-6:
        out["warnings"].append(
            "The torques do not balance: they add up to %.0f N.mm, not zero. "
            "A shaft in equilibrium has one torque in and an equal one out, "
            "so the far end is being driven by nothing." % Tsum)
    Tz = []
    phi = []
    acc = 0.0
    tw = 0.0
    for i, z in enumerate(zs):
        acc = sum(t for (zt, t) in torque if zt <= z + 1e-9)
        Tz.append(acc)
        if i > 0:
            dz = zs[i] - zs[i - 1]
            Ip = eprops[i - 1][2]          # the element's own, as above
            tw += Tz[i - 1] * dz / (G * Ip) if G > 0 and Ip > 0 else 0.0
        phi.append(tw)
    # axial force: the loads to the left of a station, less whatever the one
    # axial support has already taken
    zax = None
    for sp in model.get("supports", []):
        if sp.get("kind") == "Fixed Support":
            zax = float(sp.get("z", 0.0)); break
    if zax is None and model.get("supports"):
        zax = float(model["supports"][0].get("z", 0.0))
    Ntot = sum(f for (_z, f) in axial)
    Nz = []
    for z in zs:
        v = sum(f for (za, f) in axial if za <= z + 1e-9)
        if zax is not None and zax <= z + 1e-9:
            v -= Ntot
        Nz.append(v)

    sb = []; ts = []; tt = []; st = []; sr = []; di = []
    for i, z in enumerate(zs):
        A, I, Ip, D, d = props[i]
        W = I / (D / 2.0) if D > 0 else 1e-12
        Wp = Ip / (D / 2.0) if D > 0 else 1e-12
        Mres = math.hypot(My[i], Mx[i])
        Vres = math.hypot(Vy[i], Vx[i])
        sb.append(Mres / W if W > 0 else 0.0)
        ts.append(tau_max_circular(Vres, A, D, d))
        tt.append(abs(Tz[i]) / Wp if Wp > 0 else 0.0)
        st.append(Nz[i] / A if A > 0 else 0.0)
        sn = sb[-1] + st[-1]
        k = 3.0 if model.get("reduced", HMH) == HMH else 4.0
        sr.append(math.sqrt(sn * sn + k * tt[-1] * tt[-1]))
        di.append((32.0 * Mres / (math.pi * IDEAL_DIAMETER_STRESS))
                  ** (1.0 / 3.0) if Mres > 0 else 0.0)

    out.update({
        "z": zs, "props": props,
        "V": {"YZ": Vy, "XZ": Vx,
              "sum": [math.hypot(a, b) for a, b in zip(Vy, Vx)]},
        "M": {"YZ": My, "XZ": Mx,
              "sum": [math.hypot(a, b) for a, b in zip(My, Mx)]},
        "theta": {"YZ": ty, "XZ": tx,
                  "sum": [math.hypot(a, b) for a, b in zip(ty, tx)]},
        "f": {"YZ": wy, "XZ": wx,
              "sum": [math.hypot(a, b) for a, b in zip(wy, wx)]},
        "sigma_b": sb, "tau_s": ts, "tau_t": tt, "sigma_t": st,
        "sigma_red": sr, "d_ideal": di, "T": Tz, "phi": phi, "N": Nz,
        "reactions": {"YZ": Ry, "XZ": Rx},
        "mass": mass(secs, bl, br, float(model.get("density", 0.0))
                     if model.get("use_density", True) else 0.0),
        "max": {
            "sigma_b": max([abs(v) for v in sb] or [0.0]),
            "tau_s": max([abs(v) for v in ts] or [0.0]),
            "tau_t": max([abs(v) for v in tt] or [0.0]),
            "sigma_t": max([abs(v) for v in st] or [0.0]),
            "sigma_red": max([abs(v) for v in sr] or [0.0]),
            "f": max([math.hypot(a, b) for a, b in zip(wy, wx)] or [0.0]),
            # the angle of twist of the WHOLE shaft - the far end
            # relative to the start - which is what the generator reports,
            # not the largest twist found at any station
            "phi": phi[-1] if phi else 0.0,
        },
    })
    return out


def graph_series(r, name, plane="sum"):
    """One diagram from a solved result, as (z list, value list, unit)."""
    if not r or not r.get("z"):
        return [], [], ""
    key = {"Shear Force": "V", "Bending Moment": "M",
           "Deflection Angle": "theta", "Deflection": "f"}.get(name)
    unit = dict((g[0], g[2]) for g in GRAPHS).get(name, "")
    if key:
        return r["z"], r[key].get(plane, r[key]["sum"]), unit
    if name == "Bending Stress":
        if plane == "sum":
            return r["z"], r["sigma_b"], unit
        W = [p[1] / (p[3] / 2.0) if p[3] > 0 else 1e-12 for p in r["props"]]
        src = r["M"][plane]
        return r["z"], [abs(m) / w for m, w in zip(src, W)], unit
    if name == "Shear Stress":
        if plane == "sum":
            return r["z"], r["tau_s"], unit
        src = r["V"][plane]
        return r["z"], [tau_max_circular(abs(v), p[0], p[3], p[4])
                        for v, p in zip(src, r["props"])], unit
    key = {"Torsion Stress": "tau_t", "Tension Stress": "sigma_t",
           "Reduced Stress": "sigma_red",
           "Ideal Diameter": "d_ideal"}.get(name)
    if key is None:
        # an unknown name draws nothing. Falling back to the station list
        # would plot the z axis against itself, which looks like a diagram
        # and is not one
        return [], [], ""
    return r["z"], r[key], unit
