# -*- coding: utf-8 -*-
"""dynframe_spring - the engine behind the four Spring Component Generators.

Autodesk Inventor's Spring panel (Design tab > Spring) carries four
generators - Compression, Extension, Torsion and Belleville. Each has a
Design tab (the spring's shape and where it goes) and a Calculation tab
(the strength calculation), and they compute by the formulas Inventor
publishes in its Engineer's Handbook. This module is those formulas, the
design procedures the Handbook describes in words, and the charts it
prints, kept apart from Qt and FreeCAD so every number can be checked
without either.

What is digitized rather than computed is said where it is done: the
compression spring's buckling chart and its basic endurance limit chart
are pictures on the page, read off pixel by pixel from the page's own
images (the grid lines located, the curve pixels averaged) and stored as
tables. Nothing here claims more precision than a chart has.

Units: mm, N, MPa, kg/m^3, degrees where the page uses degrees.
"""
import math

# ======================================================== shared data
# ---------------------------------------------------------- materials
# The metric spring wires of the compression and extension material
# tables ("Compression Spring Materials", "Extension Spring Materials":
# the two tables are the same), with the torsion table's modulus of
# elasticity in tension for the same six wires ("Torsion Spring
# Materials"). G is the shear modulus, tauA_f the allowable torsional
# stress as a fraction of the ultimate tensile stress, rho the density.
#
# The tables give tau_A as a FRACTION of the ultimate tensile stress and
# never give the ultimate stress itself, because it is not a property of
# the grade: drawn spring wire gets stronger as it gets thinner. The su
# figures below are therefore only typical values for wire of about 2 mm,
# put there so the generator opens on a working example; the material
# dialog says so, and they are to be replaced by the figure on the wire's
# certificate. The same goes for the torsion spring's allowable bending
# stress, which the torsion page asks for as an input and does not
# tabulate: sA_f = 0.7 is the static allowance of DIN EN 13906-3 for
# torsion springs, not a value from the page.
MAT_PATENTED = "Draw patented from carbon steel"
MAT_HT_CARBON = "Heat treated from carbon steel"
MAT_ALLOY = ("Heat treated or annealed from alloy steel (Si-Cr, Mn-Cr-V) "
             "14260 and 15260")
MAT_STAINLESS = ("Hardened by drawing from chrome-nickel stainless "
                 "austenitic steel 17242")
MAT_BRONZE = "Hardened by drawing from tin-bronze 423016 and 423018"
MAT_BRASS = "Hardened by drawing from brass 423210 and 423213"
MAT_USER = "User material"

_MATS = (
    # name, G, tauA_f, rho, E, su (typical, ~2 mm wire)
    (MAT_PATENTED, 80500.0, 0.50, 7850.0, 205000.0, 1800.0),
    (MAT_HT_CARBON, 78500.0, 0.60, 7850.0, 200000.0, 1700.0),
    (MAT_ALLOY, 78500.0, 0.60, 7850.0, 200000.0, 1800.0),
    (MAT_STAINLESS, 68500.0, 0.50, 7850.0, 175000.0, 1600.0),
    (MAT_BRONZE, 41500.0, 0.45, 8800.0, 105000.0, 800.0),
    (MAT_BRASS, 34500.0, 0.45, 8430.0, 85000.0, 600.0),
)
TORSION_SA_F = 0.7


def material_names():
    return [x[0] for x in _MATS]


def material(name):
    """{'G', 'tauA_f', 'rho', 'E', 'su', 'sA_f'} of a database wire, or
    None for a name the database does not hold."""
    for row in _MATS:
        if row[0] == name:
            return {"name": row[0], "G": row[1], "tauA_f": row[2],
                    "rho": row[3], "E": row[4], "su": row[5],
                    "sA_f": TORSION_SA_F}
    return None


# --------------------------------------------- curvature correction
# "Method of Stress Curvature Correction": the page explains why there
# is one (the wire of a coil is a curved bar, so the torsion stress on
# the inside of the coil is higher than in a straight bar) and that
# "several different coefficients are commonly used", recommends Goehner
# for a static check (it prints "Gahner") and says that for static
# loading corrections are usually not made - but it does not list the
# methods. These four are the ones this module offers: no correction,
# and the three whose formulas are established. validate.py solves the
# elasticity problem of a closed coil of round wire - the torsion of a
# ring - by finite differences and checks all three against it.
CORR_NONE = "None"
CORR_WAHL = "Wahl"
CORR_BERG = "Bergstrasser"
CORR_GOEHNER = "Goehner"
CORRECTIONS = (CORR_NONE, CORR_WAHL, CORR_BERG, CORR_GOEHNER)


def correction(method, c):
    """Stress correction factor for spring index c = D/d.

    Wahl:         (4c - 1)/(4c - 4) + 0.615/c   (the one the page prints)
    Bergstrasser: (c + 0.5)/(c - 0.75)
    Goehner:      1 + 5/(4c) + 7/(8c^2) + 1/c^3
    None:         1
    """
    if c <= 1.0:
        return float("inf")
    if method == CORR_NONE:
        return 1.0
    if method == CORR_BERG:
        return (c + 0.5) / (c - 0.75)
    if method == CORR_GOEHNER:
        return 1.0 + 1.25 / c + 0.875 / (c * c) + 1.0 / c ** 3
    return (4.0 * c - 1.0) / (4.0 * c - 4.0) + 0.615 / c


def wahl(c):
    return correction(CORR_WAHL, c)


# ----------------------------------------------------- wire diameters
# The design procedures walk "all the spring wire diameters ... from the
# smallest to the biggest". The page does not print its list. This is
# the ISO 3 R40 series of preferred numbers from 0.1 to 16 mm, the series
# spring-wire standards draw their sizes from; validate.py checks every
# member against 10^(i/40).
R40 = (1.00, 1.06, 1.12, 1.18, 1.25, 1.32, 1.40, 1.50, 1.60, 1.70,
       1.80, 1.90, 2.00, 2.12, 2.24, 2.36, 2.50, 2.65, 2.80, 3.00,
       3.15, 3.35, 3.55, 3.75, 4.00, 4.25, 4.50, 4.75, 5.00, 5.30,
       5.60, 6.00, 6.30, 6.70, 7.10, 7.50, 8.00, 8.50, 9.00, 9.50)
WIRE_MIN = 0.1
WIRE_MAX = 16.0


def wire_series():
    out = []
    for dec in (0.1, 1.0, 10.0):
        for v in R40:
            d = round(v * dec, 4)
            if WIRE_MIN - 1e-9 <= d <= WIRE_MAX + 1e-9:
                out.append(d)
    return out


# ============================================================ charts
def _interp(table, x):
    """Linear interpolation in a sorted [(x, y)] table; None outside."""
    if not table or x < table[0][0] - 1e-12 or x > table[-1][0] + 1e-12:
        return None
    for (x0, y0), (x1, y1) in zip(table[:-1], table[1:]):
        if x0 - 1e-12 <= x <= x1 + 1e-12:
            if x1 == x0:
                return y0
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return table[-1][1]


# ----------------------------------------------------------- buckling
# "Checking Compression Springs for Buckling": the allowable working
# deflection as a percentage of the free length, 100 s8/L0, against the
# slenderness L0/D. Curve 1 is for parallel ground ends and guided
# mounting, curve 2 for no guide or ends not parallel and ground. Read
# off the page's chart (grid at 30 px per unit and per 10 %): the curves
# start at L0/D = 0.73 and end at 7.87 (curve 1) and 7.17 (curve 2).
BUCK_GUIDED = "Parallel ground ends and guided mounting"
BUCK_FREE = "Without guided mounting or without parallel ground ends"
BUCKLING = (BUCK_GUIDED, BUCK_FREE)
_BUCK = {
    BUCK_GUIDED: ((0.73, 72.3), (1.0, 72.0), (1.5, 71.3), (2.0, 70.0),
                  (2.5, 68.3), (3.0, 66.0), (3.5, 63.3), (4.0, 60.0),
                  (4.5, 55.0), (5.0, 50.0), (5.5, 44.5), (6.0, 39.0),
                  (6.5, 32.5), (7.0, 26.0), (7.5, 20.5), (7.87, 16.7)),
    BUCK_FREE: ((0.73, 54.3), (1.0, 54.0), (1.5, 53.3), (2.0, 52.0),
                (2.5, 49.3), (3.0, 46.0), (3.5, 41.7), (4.0, 37.0),
                (4.5, 30.5), (5.0, 24.0), (5.5, 18.0), (6.0, 12.0),
                (6.5, 7.7), (7.0, 3.0), (7.17, 1.7)),
}


def buckling_limit(curve, slender):
    """Allowable 100 s8/L0 [%] at L0/D = slender, from the chart.

    Below the chart's first point the first value holds (a squat spring
    does not buckle). Past its last point there is no allowable at all -
    the curve has reached the axis - and None is returned: the spring
    cannot be made buckling-safe on that mounting."""
    tab = _BUCK.get(curve, _BUCK[BUCK_GUIDED])
    if slender <= tab[0][0]:
        return tab[0][1]
    return _interp(tab, slender)


def buckling_table(curve):
    return tuple(_BUCK.get(curve, _BUCK[BUCK_GUIDED]))


# ------------------------------------------------------------ fatigue
# "Checking Compression Springs for Fatigue Load": the basic endurance
# limit in shear for zero mean stress, tau_e0, as a percentage of the
# ultimate tensile stress, against the life in cycles, on log-log axes.
# Curve 0 is the theoretical curve for steel springs, curve 1 the
# maximum recommended for shot-peened springs and curve 2 for springs
# not shot-peened. Read off the page's chart (92 px per decade of life;
# the stress axis fitted through its six labelled grid lines to 0.2 px).
# Curves 1 and 2 begin at 10^4 cycles; past 10^7.5 the chart ends and
# every curve is flat there, so the last value holds.
FAT_PEENED = "Shot-peened spring (curve 1)"
FAT_PLAIN = "Not shot-peened spring (curve 2)"
FAT_THEORY = "Theoretical curve for steel springs (curve 0)"
FATIGUE = (FAT_PEENED, FAT_PLAIN, FAT_THEORY)
_FAT = {
    FAT_THEORY: ((3.0, 76.1), (3.25, 73.1), (3.5, 69.8), (3.75, 67.1),
                 (4.0, 64.1), (4.25, 61.1), (4.5, 58.3), (4.75, 55.7),
                 (5.0, 53.1), (5.25, 51.1), (5.5, 48.8), (5.75, 46.5),
                 (6.0, 44.4), (6.25, 44.1), (6.5, 43.7), (6.75, 43.7),
                 (7.0, 43.4), (7.5, 43.4)),
    FAT_PEENED: ((4.0, 45.8), (4.25, 44.8), (4.5, 43.7), (4.75, 42.7),
                 (5.0, 41.7), (5.25, 40.8), (5.5, 39.8), (5.75, 38.9),
                 (6.0, 38.0), (6.25, 37.1), (6.5, 36.8), (6.75, 36.3),
                 (7.0, 35.7), (7.25, 35.4), (7.5, 35.4)),
    FAT_PLAIN: ((4.0, 43.7), (4.25, 41.4), (4.5, 39.2), (4.75, 37.7),
                (5.0, 36.3), (5.25, 35.4), (5.5, 34.3), (5.75, 33.5),
                (6.0, 32.5), (6.25, 31.8), (6.5, 31.3), (6.75, 30.5),
                (7.0, 30.1), (7.25, 29.8), (7.5, 29.8)),
}


def endurance_pct(curve, cycles):
    """tau_e0 as % of the ultimate tensile stress at `cycles`, or None
    when the life is below where the curve begins. Interpolated linearly
    on the chart's own log-log axes."""
    tab = _FAT.get(curve, _FAT[FAT_PEENED])
    if cycles <= 0:
        return None
    lg = math.log10(cycles)
    if lg < tab[0][0] - 1e-9:
        return None
    if lg >= tab[-1][0]:
        return tab[-1][1]
    for (x0, y0), (x1, y1) in zip(tab[:-1], tab[1:]):
        if x0 - 1e-12 <= lg <= x1 + 1e-12:
            ly = math.log10(y0) + (math.log10(y1) - math.log10(y0)) * \
                (lg - x0) / (x1 - x0)
            return 10.0 ** ly
    return tab[-1][1]


def fatigue_table(curve):
    return tuple(_FAT.get(curve, _FAT[FAT_PEENED]))


def endurance_limit(te0, ratio, su):
    """The endurance limit tau_e of the page's fatigue diagram.

    The diagram plots tau_max against tau_min. Its limit line runs from
    (0, tau_e0) - a cycle from zero - to (0.8 su, 0.8 su) on the diagonal
    where the cycle has no amplitude left; the spring's load line runs
    from the origin with tau_max/tau_min = tau8/tau1 = F8/F1. tau_e is
    where they cross:

        tau_e = tau_e0 / (1 - r (1 - tau_e0/(0.8 su))),   r = tau1/tau8.

    The page draws the construction and does not print this formula;
    validate.py intersects the two lines numerically and compares."""
    top = 0.8 * su
    r = max(0.0, min(1.0, ratio))
    den = 1.0 - r * (1.0 - te0 / top)
    if den <= 0:
        return top
    return te0 / den


# ====================================================== helical springs
CALC_CHECK = "Spring Check Calculation"
CALC_FORCES = "Work Forces Calculation"

DIA_OUTER = "Outer"
DIA_MEAN = "Median"
DIA_INNER = "Inner"
DIAMETER_INPUTS = (DIA_OUTER, DIA_MEAN, DIA_INNER)
DIA_LABEL = {DIA_OUTER: "Outside Diameter", DIA_MEAN: "Mean Diameter",
             DIA_INNER: "Inside Diameter"}

INST_MIN = "Min. Load"
INST_WORK = "Work Load"
INST_MAX = "Max. Load"
INST_CUSTOM = "Custom"
INSTALLED = (INST_MIN, INST_WORK, INST_MAX, INST_CUSTOM)

COIL_RIGHT = "Right"
COIL_LEFT = "Left"

ROUNDING = (0.1, 0.25, 0.5, 1.0)

AI_H_L1 = "H, L1 -> L8"
AI_H_L8 = "H, L8 -> L1"
AI_L1_L8 = "L1, L8 -> H"
ASSEMBLY_INPUTS = (AI_H_L1, AI_H_L8, AI_L1_L8)

SA_MIN_INCH = 31.5 * 25.4         # "L0 <= 31.5 in"


def mean_diameter(kind, value, d):
    """D from the one diameter the Design tab asks for."""
    if kind == DIA_OUTER:
        return value - d
    if kind == DIA_INNER:
        return value + d
    return value


def shown_diameter(kind, D, d):
    if kind == DIA_OUTER:
        return D + d
    if kind == DIA_INNER:
        return D - d
    return D


def round_coils(n, step, up=True):
    if step <= 0:
        return n
    q = n / step
    k = math.ceil(q - 1e-9) if up else math.floor(q + 1e-9)
    return k * step


def shear_stress(F, D, d, K):
    """tau = 8 F D K/(pi d^3)."""
    return 8.0 * F * D * K / (math.pi * d ** 3)


def axial_rate(G, d, D, n):
    """k = G d^4/(8 D^3 n)."""
    return G * d ** 4 / (8.0 * D ** 3 * n)


def surge_frequency(d, D, n, G, rho):
    """f = d/(2 pi n D^2) sqrt(G/(2 rho)) 10^6 [Hz] - the page's form,
    with G in MPa and rho in kg/m^3."""
    return d / (2.0 * math.pi * n * D * D) * math.sqrt(G / (2.0 * rho)) \
        * 1e6


def critical_speed(tau_a, tau_b, rho, G, K=1.0):
    """Critical (limit) spring speed [m/s]: the impact speed whose stress
    wave closes the margin between the working stress and the solid
    stress, v = (tau9 - tau8)/(K sqrt(2 rho G)) 10^3.

    The page prints v = (tau9 - tau8)/sqrt(2 rho G) 10^3 with the
    CORRECTED stresses tau = 8 F D K_w/(pi d^3). The wave relation it
    comes from - a velocity v sent down the coil as down a rod of
    impedance sqrt(k m) carries a force sqrt(k m) v, and so a wire stress
    v sqrt(2 rho G) - is a relation for the NOMINAL stress, so the
    correction factor has to come out of the margin; left in, it
    overstates the safe speed by the factor itself (14 % at c = 10).
    validate.py derives the impedance form and compares."""
    return (tau_a - tau_b) / K / math.sqrt(2.0 * rho * G) * 1e3


def wire_mass(l, d, rho):
    """m = pi l d^2 rho/(4 10^9) [kg]."""
    return math.pi * l * d * d * rho / 4e9


# ===================================================== compression
COMP_DESIGN = "Compression Spring Design"
COMP_CALCS = (COMP_DESIGN, CALC_CHECK, CALC_FORCES)

DT_C_ASSY = "F, Assembly Dimensions -> d, L0, n, D"
DT_C_D = "F, D -> d, L0, n, Assembly Dimensions"
DT_C_F8 = "F8, D, Assembly Dim. -> d, L0, n, F1"
COMP_DESIGN_TYPES = (DT_C_ASSY, DT_C_D, DT_C_F8)

AD_ALL = "Design of All Assembly Dimensions L1, L8, H"
AD_L1 = "Min. Load Length L1 is Specified"
AD_L8 = "Max. Load Length L8 is Specified"
ASSEMBLY_DESIGNS = (AD_ALL, AD_L1, AD_L8)

DW_NONE = "Not Specified"
DW_MIN = "Minimum Working Deflection"
DW_MAX = "Maximum Working Deflection"
DW_RANGE = "Deflective Range"
DEFLECTION_DESIGNS = (DW_NONE, DW_MIN, DW_MAX, DW_RANGE)

DD_NONE = "Not Specified"
DD_MIN = "Minimum Diameter"
DD_MAX = "Maximum Diameter"
DD_RANGE = "Diameter Range"
DIAMETER_DESIGNS = (DD_NONE, DD_MIN, DD_MAX, DD_RANGE)

LI_L0_T = "L0, t -> n"
LI_L0_N = "L0, n -> t"
LI_T_N = "t, n -> L0"
LENGTH_INPUTS = (LI_L0_T, LI_L0_N, LI_T_N)


def comp_defaults():
    mat = material(MAT_PATENTED)
    return {
        "kind": "compression",
        # Design tab
        "installed": INST_WORK, "Lcustom": 40.0, "coil": COIL_RIGHT,
        "d": 2.0,
        "nz1": 1.0, "nt1": 0.5, "zo1": 0.75,
        "nz2": 1.0, "nt2": 0.5, "zo2": 0.75,
        "len_in": LI_L0_N, "L0": 60.0, "t": 7.125, "n": 8.0,
        "dia_in": DIA_MEAN, "Dval": 20.0,
        # Calculation tab
        "calc": CALC_CHECK, "design_type": DT_C_ASSY,
        "corr": CORR_WAHL, "assy_design": AD_ALL,
        "F1": 30.0, "F8": 80.0,
        "assy_in": AI_L1_L8, "L1": 48.0, "L8": 28.0, "H": 20.0,
        "round": 0.5,
        "mat": MAT_PATENTED, "mat_db": True,
        "su": mat["su"], "tauA": mat["tauA_f"] * mat["su"],
        "G": mat["G"], "rho": mat["rho"], "us": 0.85,
        "buckling": False, "buck_curve": BUCK_GUIDED,
        "fatigue": False, "fat_curve": FAT_PEENED, "N": 1000.0,
        "kf": 1.2,
        # More
        "defl_design": DW_NONE, "Hmin": 10.0, "Hmax": 30.0, "Hreq": 20.0,
        "dia_design": DD_NONE, "D2min": 10.0, "D1max": 30.0,
        "Dreq": 20.0,
    }


def sync_material(m):
    """Fill the material fields from the database when the material is a
    database one; leave them alone for a user material."""
    mat = material(m.get("mat"))
    if mat is None or not m.get("mat_db", True):
        return m
    m["G"] = mat["G"]
    m["rho"] = mat["rho"]
    if m.get("kind") == "torsion":
        m["E"] = mat["E"]
        m["sA"] = mat["sA_f"] * float(m.get("su", mat["su"]))
    else:
        m["tauA"] = mat["tauA_f"] * float(m.get("su", mat["su"]))
    return m


def comp_ends(m):
    """(nz, zo, e): closed end coils and ground coils summed over both
    ends, and the end allowance e of L0 = t n + e d."""
    nz = float(m.get("nz1", 1.0)) + float(m.get("nz2", 1.0))
    zo = float(m.get("zo1", 0.75)) + float(m.get("zo2", 0.75))
    return nz, zo, nz + 1.0 - zo


def comp_lengths(m, d, n=None, L0=None, t=None):
    """Resolve the Spring Length inputs: two of L0, t, n give the third.
    Returns (L0, t, n) or a message."""
    nz, zo, e = comp_ends(m)
    li = m.get("len_in", LI_L0_N)
    n = float(m.get("n", 0.0)) if n is None else n
    L0 = float(m.get("L0", 0.0)) if L0 is None else L0
    t = float(m.get("t", 0.0)) if t is None else t
    if li == LI_L0_T:
        if t <= 0:
            return "The pitch t must be positive."
        n = (L0 - e * d) / t
    elif li == LI_T_N:
        L0 = t * n + e * d
    else:
        if n <= 0:
            return "The number of active coils n must be positive."
        t = (L0 - e * d) / n
    return L0, t, n


def comp_dims(m):
    """(d, D, n, L0, t) of the Design tab, or a message."""
    d = float(m.get("d", 0.0))
    if d <= 0:
        return "The wire diameter d must be positive."
    D = mean_diameter(m.get("dia_in", DIA_MEAN), float(m.get("Dval", 0)), d)
    if D <= d:
        return ("The mean diameter %.4g mm is not larger than the wire "
                "%.4g mm: there is no coil." % (D, d))
    got = comp_lengths(m, d)
    if isinstance(got, str):
        return got
    L0, t, n = got
    if n <= 0:
        return ("The free length leaves no room for active coils: "
                "n = %.4g." % n)
    return d, D, n, L0, t


def _L9max(L9, n, nz, zo, d):
    if zo <= 1e-12:                        # ends not ground
        return 1.03 * L9
    if n + nz <= 10.5:
        return (n + nz) * d
    return 1.05 * L9


def comp_state(m, d, D, n, L0, F1, F8):
    """Every output of the page's "Calculation of spring output
    parameters" for one spring and its two working forces, with the
    checks. rows: values; checks: name -> (ok, message)."""
    G = float(m["G"])
    rho = float(m["rho"])
    tauA = float(m["tauA"])
    us = float(m["us"])
    nz, zo, e = comp_ends(m)
    c = D / d
    K = correction(m.get("corr", CORR_WAHL), c)
    k = axial_rate(G, d, D, n)
    L9 = (n + nz + 1.0 - zo) * d
    L9max = _L9max(L9, n, nz, zo, d)
    Samin = d * max(c, 5.0) * n / 50.0
    LminF = L9max + Samin
    s9 = L0 - L9
    F9 = k * s9
    a = s9 / n
    t = a + d
    s1 = F1 / k
    s8 = F8 / k
    L1 = L0 - s1
    L8 = L0 - s8
    H = L1 - L8
    tau1 = shear_stress(F1, D, d, K)
    tau8 = shear_stress(F8, D, d, K)
    tau9 = shear_stress(F9, D, d, K)
    l = 3.2 * D * (n + nz)
    rows = {
        "c": c, "D": D, "D1": D + d, "D2": D - d,
        "a": a, "t": t, "K": K, "k": k,
        "s1": s1, "s8": s8, "s9": s9, "H": H,
        "smax": L0 - LminF, "LminF": LminF, "L9": L9, "F9": F9,
        "tau1": tau1, "tau8": tau8, "tau9": tau9,
        "v": critical_speed(tau9, tau8, rho, G, K),
        "f": surge_frequency(d, D, n, G, rho),
        "W8": F8 * s8 / 2000.0,
        "l": l, "m": wire_mass(l, d, rho),
        "L0": L0, "L1": L1, "L8": L8, "F1": F1, "F8": F8,
        "n": n, "d": d, "tauA": tauA, "us_tauA": us * tauA,
    }
    checks = {}
    checks["strength"] = (
        tau8 <= us * tauA * (1 + 1e-12),
        "Max. load stress tau8 = %.4g MPa %s the allowable u_s tau_A = "
        "%.4g x %.4g = %.4g MPa."
        % (tau8, "is within" if tau8 <= us * tauA * (1 + 1e-12)
           else "EXCEEDS", us, tauA, us * tauA))
    checks["length"] = (
        LminF <= L8 * (1 + 1e-12),
        "Fully loaded length L8 = %.4g mm %s the limit test length "
        "L_minF = %.4g mm." % (L8, "is not below" if LminF <= L8 *
                               (1 + 1e-12) else "is BELOW", LminF))
    if m.get("buckling"):
        cur = m.get("buck_curve", BUCK_GUIDED)
        lam = L0 / D
        lim = buckling_limit(cur, lam)
        pct = 100.0 * s8 / L0
        rows["slender"] = lam
        rows["s8pct"] = pct
        if lim is None:
            checks["buckling"] = (
                False, "Buckling: L0/D = %.4g is past the end of the "
                "chart's curve for %s - no deflection is buckling-safe. "
                "Guide the spring on a pin or in a housing, or divide it "
                "into several short springs." % (lam, cur.lower()))
        else:
            rows["s8pct_allow"] = lim
            ok = pct <= lim + 1e-9
            checks["buckling"] = (
                ok, "Buckling: 100 s8/L0 = %.4g %% %s the %.4g %% the "
                "chart allows at L0/D = %.4g (%s)."
                % (pct, "is within" if ok else "EXCEEDS", lim, lam,
                   cur.lower()))
    if m.get("fatigue"):
        cur = m.get("fat_curve", FAT_PEENED)
        cycles = 1000.0 * float(m.get("N", 0.0))
        pct = endurance_pct(cur, cycles)
        if pct is None:
            checks["fatigue"] = (
                False, "Fatigue: a life of %.4g cycles is below where "
                "the %s begins on the chart (10^4 cycles); the fatigue "
                "check is for lives over 10^5 working strokes."
                % (cycles, cur.lower()))
        else:
            su = float(m["su"])
            te0 = pct * su / 100.0
            r_ = (tau1 / tau8) if tau8 > 0 else 0.0
            te = endurance_limit(te0, r_, su)
            kf = float(m.get("kf", 1.2))
            rows["tau_e0"] = te0
            rows["tau_e"] = te
            rows["kf_got"] = te / tau8 if tau8 > 0 else float("inf")
            ok = tau8 <= te / kf * (1 + 1e-12)
            checks["fatigue"] = (
                ok, "Fatigue: tau8 = %.4g MPa %s tau_e/k_f = %.4g/%.4g = "
                "%.4g MPa (tau_e0 = %.4g %% of the ultimate stress at "
                "%.4g cycles, %s)."
                % (tau8, "is within" if ok else "EXCEEDS", te, kf,
                   te / kf, pct, cycles, cur.lower()))
    return rows, checks


def comp_warnings(m, rows):
    """The page's recommended geometry, reported rather than enforced on a
    spring that is checked: it is the design's rule, not a failure."""
    out = []
    c, D, d = rows["c"], rows["D"], rows["d"]
    L0, t, n = rows["L0"], rows["t"], rows["n"]
    if c < 4 or c > 16:
        out.append("Spring index c = D/d = %.4g is outside the recommended "
                   "4 ... 16." % c)
    if L0 < D or L0 > 10 * D:
        out.append("Free length L0 = %.4g mm is outside the recommended "
                   "D ... 10 D = %.4g ... %.4g mm." % (L0, D, 10 * D))
    if L0 > SA_MIN_INCH:
        out.append("Free length L0 = %.4g mm is over the 31.5 in (800.1 mm) "
                   "the page sets." % L0)
    if n < 2:
        out.append("Active coils n = %.4g is under the recommended 2." % n)
    if t < 1.2 * d or t >= D:
        out.append("Pitch t = %.4g mm is outside 1.2 d ... D = %.4g ... "
                   "%.4g mm." % (t, 1.2 * d, D))
    elif t < 0.3 * D or t > 0.6 * D:
        out.append("Pitch t = %.4g mm is outside the recommended 0.3 D ... "
                   "0.6 D = %.4g ... %.4g mm." % (t, 0.3 * D, 0.6 * D))
    return out


def _design_ok(m, d, D, n, L0, F1, F8, pitch_band):
    """The design procedures' conditions, all of them, for one candidate.
    Returns (rows, checks) when the candidate passes, else None."""
    if F1 < -1e-9 or F8 <= F1:
        return None
    c = D / d
    if c < 4 - 1e-9 or c > 16 + 1e-9 or n < 2 - 1e-9:
        return None
    if L0 < D - 1e-9 or L0 > 10 * D + 1e-9 or L0 > SA_MIN_INCH + 1e-9:
        return None
    nz, zo, e = comp_ends(m)
    t = (L0 - e * d) / n
    if t < 1.2 * d - 1e-9 or t >= D:
        return None
    if pitch_band and (t < 0.3 * D - 1e-9 or t > 0.6 * D + 1e-9):
        return None
    rows, checks = comp_state(m, d, D, n, L0, F1, F8)
    if not all(ok for ok, _ in checks.values()):
        return None
    return rows, checks


def _preferred_wire(m, D, F8, frac=0.85):
    """The wire the page's formula asks for first:
    d = 2 (F8 D K/(pi tau8))^(1/3) with tau8 = 0.85 tau_A (0.9 tau_A in
    the extension spring's F8 design), solved with the correction factor
    taken at its own index, then rounded UP to the series (a thinner
    wire would be stressed past that)."""
    tau = frac * float(m["tauA"])
    if tau <= 0 or F8 <= 0 or D <= 0:
        return None
    meth = m.get("corr", CORR_WAHL)
    d = 2.0 * (F8 * D / (math.pi * tau)) ** (1.0 / 3.0)
    for _ in range(60):
        K = correction(meth, D / d) if D / d > 1.0 else 2.0
        dn = 2.0 * (F8 * D * K / (math.pi * tau)) ** (1.0 / 3.0)
        if abs(dn - d) < 1e-12:
            break
        d = dn
    for w in wire_series():
        if w >= d - 1e-9:
            return w
    return None


def _wires_first(pref):
    ser = wire_series()
    return ([pref] if pref is not None else []) + \
        [w for w in ser if w != pref]


def _assembly(m):
    """(L1, L8, H) from the Assembly Dimensions inputs, or a message."""
    ai = m.get("assy_in", AI_L1_L8)
    L1 = float(m.get("L1", 0.0))
    L8 = float(m.get("L8", 0.0))
    H = float(m.get("H", 0.0))
    if ai == AI_H_L1:
        L8 = L1 - H
    elif ai == AI_H_L8:
        L1 = L8 + H
    else:
        H = L1 - L8
    if H <= 0:
        return ("The working deflection H = L1 - L8 = %.4g mm must be "
                "positive: the fully loaded spring is the shorter one."
                % H)
    if L8 <= 0:
        return "The fully loaded length L8 must be positive."
    return L1, L8, H


def comp_design(m):
    """The three design procedures of "Spring Design Calculation".

    Returns {'d','D','n','L0','F1','F8', ...} of the designed spring, or a
    message saying why nothing passes. Wires are walked from the
    smallest up (after the one the page's formula prefers, where there is
    one) and coils from the fewest up, so the spring found has the least
    wire and the least coils - the page's own rule - unless a range
    option asks for the nearest value instead."""
    dt = m.get("design_type", DT_C_ASSY)
    step = float(m.get("round", 0.5)) or 0.5
    G = float(m["G"])
    nz, zo, e = comp_ends(m)
    F1 = float(m.get("F1", 0.0))
    F8 = float(m.get("F8", 0.0))
    if F8 <= 0:
        return "The maximum working force F8 must be positive."
    if dt != DT_C_F8 and (F1 < 0 or F1 >= F8):
        return ("The working forces must satisfy 0 <= F1 < F8 (F1 = %.4g, "
                "F8 = %.4g N)." % (F1, F8))
    found = []

    if dt == DT_C_ASSY:
        asm = _assembly(m)
        if isinstance(asm, str):
            return asm
        L1, L8, H = asm
        k = (F8 - F1) / H
        L0 = L8 + F8 / k
        dd = m.get("dia_design", DD_NONE)
        want = float(m.get("Dreq", 0.0))
        for d in wire_series():
            # n grows from 2 until the coil gets tighter than D = 4 d
            nmax = G * d / (512.0 * k)
            if nmax < 2:
                continue
            n = round_coils(2.0, step)
            cands = []
            while n <= nmax + 1e-9:
                D = (G * d ** 4 / (8.0 * k * n)) ** (1.0 / 3.0)
                ok = _design_ok(m, d, D, n, L0, F1, F8, False)
                if ok and dd == DD_MIN and D - d < float(m["D2min"]):
                    ok = None
                if ok and dd == DD_MAX and D + d > float(m["D1max"]):
                    ok = None
                if ok:
                    cands.append(_rec(d, D, n, L0, F1, F8, ok[0]))
                    if dd != DD_RANGE:
                        break
                n += step
            if _settle(cands, found, dd == DD_RANGE, "D", want):
                break
        if not found:
            return ("No spring of the wire series (%.4g ... %.4g mm) "
                    "carries F1 = %.4g / F8 = %.4g N between L1 = %.4g and "
                    "L8 = %.4g mm within the design conditions."
                    % (WIRE_MIN, WIRE_MAX, F1, F8, L1, L8))
        return _best(found, dd == DD_RANGE, "D", want)

    D = mean_diameter(m.get("dia_in", DIA_MEAN), float(m.get("Dval", 0)),
                      float(m.get("d", 1.0)))
    if m.get("dia_in", DIA_MEAN) != DIA_MEAN:
        # an outer or inner diameter holds the wire inside it, so D is
        # found again for each wire tried
        Dfix = None
    else:
        Dfix = D
    pref = _preferred_wire(m, D, F8)

    if dt == DT_C_D:
        ad = m.get("assy_design", AD_ALL)
        dw = m.get("defl_design", DW_NONE)
        want = float(m.get("Hreq", 0.0))
        for d in _wires_first(pref):
            Dd = Dfix if Dfix is not None else mean_diameter(
                m.get("dia_in"), float(m.get("Dval", 0)), d)
            if Dd <= d:
                continue
            c = Dd / d
            if c < 4 - 1e-9 or c > 16 + 1e-9:
                continue
            if shear_stress(F8, Dd, d, correction(m.get("corr"), c)) > \
                    float(m["us"]) * float(m["tauA"]):
                continue
            n = round_coils(2.0, step)
            cands = []
            for _ in range(4000):
                k = axial_rate(G, d, Dd, n)
                s1, s8 = F1 / k, F8 / k
                H = s8 - s1
                if dw == DW_MAX and H > float(m["Hmax"]) + 1e-9:
                    break                    # H only grows with n
                if L0_too_long(Dd, n, e, d):
                    break
                if dw == DW_MIN and H < float(m["Hmin"]) - 1e-9:
                    n += step
                    continue
                if ad == AD_L1:
                    L0 = float(m["L1"]) + s1
                    band = False
                elif ad == AD_L8:
                    L0 = float(m["L8"]) + s8
                    band = False
                else:
                    L9 = (n + nz + 1.0 - zo) * d
                    LminF = _L9max(L9, n, nz, zo, d) + \
                        d * max(c, 5.0) * n / 50.0
                    t_lo = max(0.3 * Dd, 1.2 * d,
                               (LminF + s8 - e * d) / n)
                    L0 = t_lo * n + e * d
                    band = True
                ok = _design_ok(m, d, Dd, n, L0, F1, F8, band)
                if ok:
                    cands.append(_rec(d, Dd, n, L0, F1, F8, ok[0]))
                    if dw != DW_RANGE:
                        break
                n += step
            if _settle(cands, found, dw == DW_RANGE, "H", want):
                break
        if not found:
            return ("No spring of the wire series carries F1 = %.4g / F8 = "
                    "%.4g N on a coil of D = %.4g mm within the design "
                    "conditions%s." % (F1, F8, D, "" if dw == DW_NONE else
                                       " and the working deflection asked "
                                       "for"))
        return _best(found, dw == DW_RANGE, "H", want)

    # DT_C_F8: the maximum force, the diameter and the assembly dimensions
    asm = _assembly(m)
    if isinstance(asm, str):
        return asm
    L1, L8, H = asm
    for d in _wires_first(pref):
        Dd = Dfix if Dfix is not None else mean_diameter(
            m.get("dia_in"), float(m.get("Dval", 0)), d)
        if Dd <= d:
            continue
        c = Dd / d
        if c < 4 - 1e-9 or c > 16 + 1e-9:
            continue
        if shear_stress(F8, Dd, d, correction(m.get("corr"), c)) > \
                float(m["us"]) * float(m["tauA"]):
            continue
        n = round_coils(2.0, step)
        for _ in range(4000):
            if L0_too_long(Dd, n, e, d):
                break
            k = axial_rate(G, d, Dd, n)
            s8 = F8 / k
            s1 = s8 - H
            L0 = L8 + s8
            if s1 >= 0:
                F1_ = k * s1
                ok = _design_ok(m, d, Dd, n, L0, F1_, F8, False)
                if ok:
                    found.append(_rec(d, Dd, n, L0, F1_, F8, ok[0]))
                    break
            n += step
        if found:
            break
    if not found:
        return ("No spring of the wire series carries F8 = %.4g N on a coil "
                "of D = %.4g mm between L1 = %.4g and L8 = %.4g mm within "
                "the design conditions." % (F8, D, L1, L8))
    return found[0]


def _rec(d, D, n, L0, F1, F8, rows):
    return {"d": d, "D": D, "n": n, "L0": L0, "F1": F1, "F8": F8,
            "L1": rows["L1"], "L8": rows["L8"], "H": rows["H"],
            "t": rows["t"]}


def _settle(cands, found, ranged, key, want):
    """Book one wire's passing candidates; True ends the walk over wires.

    Without a range option the first passing spring of the first wire
    that has one is the design - the least wire and the least coils.
    With one ("Diameter Range", "Deflective Range") the walk still goes
    from the least wire up, and stops at the first wire whose passing
    springs straddle the value asked for, taking the nearest of them: a
    thicker wire with many coils can always get a hair nearer, and the
    page's rule is the least wire. If no wire straddles it, the nearest
    found anywhere is taken."""
    if not cands:
        return False
    if not ranged:
        found.append(cands[0])
        return True
    best = min(cands, key=lambda x: (abs(x[key] - want), x["n"]))
    found.append(best)
    lo = min(x[key] for x in cands)
    hi = max(x[key] for x in cands)
    return lo - 1e-9 <= want <= hi + 1e-9


def _best(found, ranged, key, want):
    if not ranged:
        return found[0]
    last = found[-1]
    near = min(found, key=lambda x: (abs(x[key] - want), x["d"], x["n"]))
    return last if abs(last[key] - want) <= abs(near[key] - want) + 1e-9 \
        else near


def L0_too_long(D, n, e, d):
    """Once even the closed-up coils of n turns pass 10 D or 31.5 in, more
    coils cannot help: the search over n stops there."""
    solid = (n + e) * d
    return solid > 10 * D + 1e-9 or solid > SA_MIN_INCH + 1e-9


COMP_ROWS = (
    ("a", "Space between Coils of Free Spring", "a", "mm"),
    ("t", "Pitch of Free Spring", "t", "mm"),
    ("K", "Wahl Correction Factor", "Kw", "-"),
    ("k", "Spring Constant", "k", "N/mm"),
    ("s1", "Min. Load Spring Deflection", "s1", "mm"),
    ("s8", "Total Spring Deflection", "s8", "mm"),
    ("s9", "Limit Spring Deflection", "s9", "mm"),
    ("H", "Working Spring Deflection", "s_work", "mm"),
    ("smax", "Max. Allowable Spring Deflection", "s_max", "mm"),
    ("LminF", "Limit Test Length of Spring", "L_minF", "mm"),
    ("L9", "Theoretical Limit Length of Spring", "L9", "mm"),
    ("F9", "Spring Limit Force", "F9", "N"),
    ("tau1", "Min. Load Stress", "tau1", "MPa"),
    ("tau8", "Max. Load Stress", "tau8", "MPa"),
    ("tau9", "Solid Length Stress", "tau9", "MPa"),
    ("v", "Critical Speed of Springs", "v", "m/s"),
    ("f", "Natural Frequency of Spring Surge", "f", "Hz"),
    ("W8", "Deformation Energy", "W8", "J"),
    ("l", "Wire Length", "l", "mm"),
    ("m", "Spring Mass", "m", "kg"),
)
COMP_EXTRA = (
    ("slender", "Slenderness Ratio", "L0/D", "-"),
    ("s8pct", "Working Deflection to Free Length", "100 s8/L0", "%"),
    ("s8pct_allow", "Allowable by the Buckling Chart", "100 s8/L0", "%"),
    ("tau_e0", "Basic Endurance Limit", "tau_e0", "MPa"),
    ("tau_e", "Endurance Limit", "tau_e", "MPa"),
    ("kf_got", "Safety at the Fatigue Limit", "tau_e/tau8", "-"),
)
DESIGN_ROWS = (
    ("c", "Spring Index", "c", "-"),
    ("D", "Mean Spring Diameter", "D", "mm"),
    ("D1", "Outside Spring Diameter", "D1", "mm"),
    ("D2", "Inside Spring Diameter", "D2", "mm"),
)


def row_label(key, label, sym, method):
    """The Results pane names the correction factor after its method."""
    if key == "K" and method != CORR_WAHL:
        return "Correction Factor (%s)" % method, "K"
    if key in ("Kf", "Kr") and method != CORR_WAHL:
        return "%s (%s)" % (label, method), sym
    return label, sym


def comp_calculate(m):
    """Run the calculation the Calculation tab asks for.

    r = {'ok', 'fatal', 'msgs', 'rows', 'checks', 'apply', 'red'}:
    'apply' carries the values a design or a work-forces calculation
    writes back into the tabs (Inventor fills the fields it computed);
    'red' names the inputs that fail, which the panel paints red."""
    m = sync_material(dict(m))
    calc = m.get("calc", CALC_CHECK)
    msgs = []
    apply = {}
    red = set()
    if float(m.get("G", 0)) <= 0 or float(m.get("rho", 0)) <= 0:
        return {"ok": False, "fatal": True, "msgs": [
            "The material needs a positive shear modulus G and density."],
            "rows": {}, "checks": {}, "apply": {}, "red": {"G", "rho"}}
    if float(m.get("tauA", 0)) <= 0 or float(m.get("us", 0)) <= 0:
        return {"ok": False, "fatal": True, "msgs": [
            "The allowable stress tau_A and the utilization factor u_s "
            "must be positive."], "rows": {}, "checks": {}, "apply": {},
            "red": {"tauA", "us"}}
    if calc == COMP_DESIGN:
        des = comp_design(m)
        if isinstance(des, str):
            return {"ok": False, "fatal": True, "msgs": [des], "rows": {},
                    "checks": {}, "apply": {}, "red": {"F8"}}
        d, D, n, L0 = des["d"], des["D"], des["n"], des["L0"]
        F1, F8 = des["F1"], des["F8"]
        apply.update({"d": d, "n": n, "L0": L0, "t": des["t"],
                      "Dval": shown_diameter(m.get("dia_in", DIA_MEAN),
                                             D, d),
                      "F1": F1, "L1": des["L1"], "L8": des["L8"],
                      "H": des["H"]})
        msgs.append("Designed: wire d = %.4g mm, D = %.4g mm, n = %.4g "
                    "active coils, L0 = %.4g mm (%s)."
                    % (d, D, n, L0, m.get("design_type")))
    else:
        dims = comp_dims(m)
        if isinstance(dims, str):
            return {"ok": False, "fatal": True, "msgs": [dims], "rows": {},
                    "checks": {}, "apply": {}, "red": {"d", "Dval", "L0"}}
        d, D, n, L0, t = dims
        nz, zo, e = comp_ends(m)
        if L0 <= (n + nz + 1.0 - zo) * d + 1e-9:
            return {"ok": False, "fatal": True, "msgs": [
                "The free length L0 = %.4g mm is not longer than the "
                "solid length L9 = %.4g mm: the coils would overlap."
                % (L0, (n + nz + 1.0 - zo) * d)], "rows": {}, "checks": {},
                "apply": {}, "red": {"L0", "t", "n"}}
        if calc == CALC_FORCES:
            asm = _assembly(m)
            if isinstance(asm, str):
                return {"ok": False, "fatal": True, "msgs": [asm],
                        "rows": {}, "checks": {}, "apply": {},
                        "red": {"L1", "L8", "H"}}
            L1, L8, H = asm
            if L1 > L0 + 1e-9:
                return {"ok": False, "fatal": True, "msgs": [
                    "The pre loaded length L1 = %.4g mm is longer than the "
                    "free length L0 = %.4g mm: a compression spring there "
                    "is not loaded but pulled." % (L1, L0)], "rows": {},
                    "checks": {}, "apply": {}, "red": {"L1"}}
            k = axial_rate(float(m["G"]), d, D, n)
            F1 = (L0 - L1) * k
            F8 = (L0 - L8) * k
            apply.update({"F1": F1, "F8": F8, "L1": L1, "L8": L8, "H": H})
        else:
            F1 = float(m.get("F1", 0.0))
            F8 = float(m.get("F8", 0.0))
            if F1 < 0 or F8 <= F1:
                return {"ok": False, "fatal": True, "msgs": [
                    "The working forces must satisfy 0 <= F1 < F8 (F1 = "
                    "%.4g, F8 = %.4g N)." % (F1, F8)], "rows": {},
                    "checks": {}, "apply": {}, "red": {"F1", "F8"}}
    rows, checks = comp_state(m, d, D, n, L0, F1, F8)
    if calc == CALC_CHECK:
        apply.update({"L1": rows["L1"], "L8": rows["L8"], "H": rows["H"]})
    if calc != COMP_DESIGN:
        apply.update({"t": rows["t"], "n": n, "L0": L0})
    for name, (ok, txt) in sorted(checks.items()):
        msgs.append(txt)
        if not ok:
            red.update({"strength": {"F8", "us"}, "length": {"L8", "F8"},
                        "buckling": {"L0"}, "fatigue": {"kf"}}[name])
    msgs.extend(comp_warnings(m, rows))
    ok = all(v for v, _ in checks.values())
    msgs.insert(0, "The spring passes the calculation." if ok else
                "The spring does NOT pass: %s."
                % ", ".join(sorted(n_ for n_, (v, _) in checks.items()
                                   if not v)))
    return {"ok": ok, "fatal": False, "msgs": msgs, "rows": rows,
            "checks": checks, "apply": apply, "red": red}


def comp_installed_length(m, r):
    """The length the 3D model is built at: the Design tab's Installed
    Length. Min. Load is the pre loaded state 1 (L1), Work Load the fully
    loaded state 8 under the working force F8 (L8), Max. Load the limit
    state 9 with the coils touching (L9), Custom the length typed."""
    rows = r.get("rows") or {}
    inst = m.get("installed", INST_WORK)
    if inst == INST_MIN and "L1" in rows:
        return rows["L1"]
    if inst == INST_WORK and "L8" in rows:
        return rows["L8"]
    if inst == INST_MAX and "L9" in rows:
        return rows["L9"]
    if inst == INST_CUSTOM:
        return float(m.get("Lcustom", 0.0))
    return rows.get("L0", float(m.get("L0", 0.0)))


# ======================================================= coil geometry
def coil_profile(d, D, n, nz1, nz2, nt1, nt2, zo1, zo2, L, per_turn=24):
    """The wire centreline of a compression spring as a list of
    (theta [rad], z [mm]) - the coil's angle and height - built so the
    spring stands at overall length L.

    Closed end coils lie at pitch d (touching). The active coils make up
    the rest; their pitch ramps smoothly from d to the active pitch over
    nt transition coils at each end, inside the active coils, so the
    count of active coils is the one the calculation used. The active
    pitch is then whatever makes the ends land at the right height. The
    ground coils are ground away afterwards: the raw centreline starts
    zo1 d below the bottom face and ends zo2 d above the top one, which
    is why L0 = t n + (nz1 + nz2 + 1 - zo1 - zo2) d. Returns
    (points, info) or a message."""
    if d <= 0:
        return "the wire diameter %.4g mm is not a wire" % d
    if D <= d:
        return ("the mean diameter %.4g mm is not larger than the wire "
                "%.4g mm: there is no coil" % (D, d))
    if n <= 0:
        return "there are no active coils (n = %.4g)" % n
    if L <= 0:
        return ("the spring cannot stand at %.4g mm: a length has to be "
                "positive - the load compresses it past solid" % L)
    nt1 = max(0.0, min(nt1, 0.5 * n))
    nt2 = max(0.0, min(nt2, 0.5 * n))
    # centreline rise over the active coils
    rise = L + (zo1 + zo2) * d - d - (nz1 + nz2) * d
    # with a linear ramp over nt coils the ramp coils average (d + t)/2
    # rise = nt1 (d + t)/2 + nt2 (d + t)/2 + (n - nt1 - nt2) t
    a_ = 0.5 * (nt1 + nt2) + (n - nt1 - nt2)
    b_ = 0.5 * (nt1 + nt2) * d
    if a_ <= 0:
        return "there are no active coils (n = %.4g)" % n
    t = (rise - b_) / a_
    if t < d - 1e-9:
        return ("the spring cannot stand at %.4g mm: its coils would "
                "overlap (active pitch %.4g mm under the wire %.4g mm)"
                % (L, t, d))

    def zof(u):
        """Centreline height after u coils: the integral of the pitch,
        exact on every piece (constant, then linear on the ramps)."""
        z = 0.5 * d - zo1 * d
        seg = min(u, nz1)
        z += d * seg
        if u <= nz1:
            return z
        v = min(u - nz1, nt1)
        if nt1 > 0:
            z += d * v + (t - d) * v * v / (2.0 * nt1)
        if u <= nz1 + nt1:
            return z
        w = min(u, nz1 + n - nt2) - (nz1 + nt1)
        z += t * w
        if u <= nz1 + n - nt2:
            return z
        w = min(u, nz1 + n) - (nz1 + n - nt2)
        if nt2 > 0:
            z += t * w + (d - t) * w * w / (2.0 * nt2)
        if u <= nz1 + n:
            return z
        return z + d * (min(u, nz1 + n + nz2) - (nz1 + n))

    total = nz1 + n + nz2
    steps = max(8, int(math.ceil(total * per_turn)))
    pts = [(2.0 * math.pi * total * i / steps, zof(total * i / steps))
           for i in range(steps + 1)]
    z = pts[-1][1]
    info = {"t_active": t, "z_end": z, "turns": total,
            "top": L, "raw_top": L + zo2 * d}
    return pts, info


def _segment_area(r, h):
    """Area of a disc of radius r beyond the chord at signed distance h
    from its centre."""
    if h <= -r:
        return math.pi * r * r
    if h >= r:
        return 0.0
    return r * r * math.acos(h / r) - h * math.sqrt(r * r - h * h)


def coil_volume(prof, D, d, zlo=None, zhi=None, sub=16):
    """Volume [mm^3] of a wire of diameter d coiled on the mean diameter D
    along the centreline prof [(theta, z)] (coil_profile's), kept between
    the planes z = zlo and z = zhi - the seats a ground spring is cut
    flat to (None: no plane).

    Each step of prof is a helix of its own pitch c = dz/dtheta, of
    length w |dtheta|, w = sqrt(R^2 + c^2). A plane z = const cuts the
    wire's circle - square to the wire - along a chord parallel to the
    principal normal, which on a helix is level, at the distance
    (z - z_c) w / R from the centre along the binormal. The part kept is
    then symmetric about the binormal, so the curvature term of a
    swept circle's volume element, (1 - kappa rho cos phi), integrates
    out over it exactly as over the whole circle (Pappus), and the
    volume is the kept area integrated along the wire (Simpson's rule
    where a plane cuts it)."""
    R = 0.5 * D
    r = 0.5 * d
    lo = -1e300 if zlo is None else zlo
    hi = 1e300 if zhi is None else zhi
    tot = 0.0
    for (t0, z0), (t1, z1) in zip(prof, prof[1:]):
        dth = t1 - t0
        if dth == 0.0:
            continue
        c = (z1 - z0) / dth
        w = math.sqrt(R * R + c * c)
        rise = r * R / w               # how far the circle reaches in z
        seg = w * abs(dth)
        if min(z0, z1) - rise >= lo and max(z0, z1) + rise <= hi:
            tot += math.pi * r * r * seg
            continue
        if max(z0, z1) + rise <= lo or min(z0, z1) - rise >= hi:
            continue
        acc = 0.0
        for k in range(sub + 1):
            zc = z0 + (z1 - z0) * k / sub
            a = _segment_area(r, (lo - zc) * w / R) - \
                _segment_area(r, (hi - zc) * w / R)
            acc += (1 if k in (0, sub) else (4 if k % 2 else 2)) * a
        tot += acc * seg / (3.0 * sub)
    return tot


# ======================================================= extension
EXT_DESIGN = "Extension Spring Design"
EXT_CALCS = (EXT_DESIGN, CALC_CHECK, CALC_FORCES)

# The five design types as the Calculation tab lists them ("->" stands
# for the page's arrow).
DT_E_ASSY = "F, Assembly Dimensions -> d, L0, n, D, Hook"
DT_E_ASSY_HOOK = "F, Assembly Dimensions, Hook -> d, L0, n, D"
DT_E_D = "F, D -> d, L0, n, Assembly Dimensions, Hook"
DT_E_D_HOOK = "F, D, Hook -> d, L0, n, Assembly Dimensions"
DT_E_F8 = "F8, D, Assembly Dimensions, Hook -> d, L0, n, F1"
EXT_DESIGN_TYPES = (DT_E_ASSY, DT_E_ASSY_HOOK, DT_E_D, DT_E_D_HOOK,
                    DT_E_F8)

# "Spring Prestress". The pages name two entries of its drop-down list:
# "Without Pre-stress" (the Design tab's Coil Pitch is enabled only with
# it) and "Free Pre-stress" (the Free State Stress field is enabled only
# with it). The design procedure speaks of "the tau0 stress according to
# the formula" - tau0 = 300/c + 30 MPa - so a spring pre-stressed by the
# formula is the third entry; no page this module was written from
# prints its name, and "Recommended Pre-stress" is this module's.
PS_NONE = "Without Pre-stress"
PS_REC = "Recommended Pre-stress"
PS_FREE = "Free Pre-stress"
PRESTRESS = (PS_NONE, PS_REC, PS_FREE)

# "Most frequently used hooks of extension springs", in the hook page's
# order, and the entry the Design tab adds for an end with no hook.
HK_HALF = "Half hook"
HK_FULL = "Full loop"
HK_SIDE = "Full loop on side"
HK_INSIDE = "Full loop inside"
HK_RAISED = "Raised hook"
HK_DOUBLE = "Double twisted full loop"
HK_DOUBLE_SIDE = "Double twisted full loop on side"
HK_NONE = "Non-specified"
HOOKS = (HK_HALF, HK_FULL, HK_SIDE, HK_INSIDE, HK_RAISED, HK_DOUBLE,
         HK_DOUBLE_SIDE, HK_NONE)
# "The basic hook type is selected by first investigating the full loop,
# then the full loop inside, and then other types of hooks."
HOOK_ORDER = (HK_FULL, HK_INSIDE, HK_HALF, HK_SIDE, HK_RAISED, HK_DOUBLE,
              HK_DOUBLE_SIDE)

LIE_N_O = "n, o -> L0"
LIE_L0_O = "L0, o -> n"
LIE_L0_N = "L0, n -> o"
EXT_LENGTH_INPUTS = (LIE_N_O, LIE_L0_O, LIE_L0_N)

COIL_GAP = 1.03                    # L_z = 1.03 (n + 1) d, pre-stressed
PITCH_LO, PITCH_REC, PITCH_HI = 0.30, 0.35, 0.40   # t/D, no pre-stress

# The hook page's recommended heights. Where it gives a band the band is
# used; where it writes "o ~ D2" or "o ~ D", this module reads +-10 %.
# Every band is cut to the design's d <= o <= 30 d.
HOOK_APPROX = 0.10
_HOOK_BAND = {
    HK_HALF: ((0.55, "D2"), (0.80, "D2")),
    HK_FULL: ((0.80, "D2"), (1.10, "D2")),
    HK_SIDE: ((1.0 - HOOK_APPROX, "D2"), (1.0 + HOOK_APPROX, "D2")),
    HK_INSIDE: ((1.05, "D2"), (1.20, "D2")),
    HK_RAISED: ((1.20, "D2"), (30.0, "d")),
    HK_DOUBLE: ((1.0 - HOOK_APPROX, "D"), (1.0 + HOOK_APPROX, "D")),
    HK_DOUBLE_SIDE: ((1.0 - HOOK_APPROX, "D2"),
                     (1.0 + HOOK_APPROX, "D2")),
    HK_NONE: ((1.0, "d"), (30.0, "d")),
}
HOOK_RULE = {
    HK_HALF: "o = 0.55 ... 0.8 D2", HK_FULL: "o = 0.8 ... 1.1 D2",
    HK_SIDE: "o ~ D2", HK_INSIDE: "o = 1.05 ... 1.2 D2",
    HK_RAISED: "o = 1.2 D2 ... 30 d", HK_DOUBLE: "o ~ D",
    HK_DOUBLE_SIDE: "o ~ D2", HK_NONE: "d <= o <= 30 d",
}


def ext_tau0(c):
    """(low, formula, high) free-state stress [MPa] of a pre-stressed
    spring of index c: tau0 = 300/c + 30, recommended 300/c ... 300/c +
    60."""
    b = 300.0 / c
    return b, b + 30.0, b + 60.0


def hook_band(kind, d, D):
    """(lo, hi): the hook height o the hook page recommends for the type,
    within the design's d <= o <= 30 d (empty when lo > hi)."""
    ref = {"D2": D - d, "D": D, "d": d}
    (f1, r1), (f2, r2) = _HOOK_BAND.get(kind, _HOOK_BAND[HK_NONE])
    return max(f1 * ref[r1], d), min(f2 * ref[r2], 30.0 * d)


def hook_target(kind, d, D):
    """The height a design gives a hook when nothing else fixes it: the
    middle of the type's band."""
    lo, hi = hook_band(kind, d, D)
    return 0.5 * (lo + hi)


def hook_dev_length(kind, o, d, D):
    """Developed wire length of ONE hook: half the page's l0, which it
    prints for the spring's two hooks of a type together (a full loop's
    2 (pi D - 2 d) is two loops of about pi D each)."""
    pi = math.pi
    if kind == HK_HALF:
        both = pi * D + 4.0 * o - 2.0 * D - 2.0 * d
    elif kind in (HK_FULL, HK_SIDE):
        both = 2.0 * (pi * D - 2.0 * d)
    elif kind == HK_INSIDE:
        both = 2.0 * (pi * D - d)
    elif kind == HK_RAISED:
        both = pi * D + 2.0 * o - D + 3.0 * d
    elif kind in (HK_DOUBLE, HK_DOUBLE_SIDE):
        both = 4.0 * pi * D
    else:
        both = 0.0
    return 0.5 * both


def split_hooks(h1, h2, O, d, D):
    """(o1, o2) from their sum O. Hooks of one type get the same height
    (the page: "If you select the same hook type of both spring ends
    their lengths are the same"); hooks of two types are each put at the
    same place within their own recommended band."""
    if h1 == h2:
        return 0.5 * O, 0.5 * O
    a1, b1 = hook_band(h1, d, D)
    a2, b2 = hook_band(h2, d, D)
    w = (b1 - a1) + (b2 - a2)
    lam = (O - a1 - a2) / w if w > 1e-12 else 0.5
    o1 = min(max(a1 + lam * (b1 - a1), 0.0), max(O, 0.0))
    return o1, O - o1


def coiled_length(pre, d, n, t):
    """L_z: 1.03 (n + 1) d with initial tension, t n + d without."""
    return COIL_GAP * (n + 1.0) * d if pre else t * n + d


def ext_defaults():
    mat = material(MAT_PATENTED)
    return {
        "kind": "extension",
        # Design tab
        "installed": INST_WORK, "Lcustom": 80.0, "coil": COIL_RIGHT,
        "d": 2.0, "dia_in": DIA_MEAN, "Dval": 16.0,
        "hook1": HK_FULL, "o1": 13.0, "hook2": HK_FULL, "o2": 13.0,
        "len_in": LIE_N_O, "L0": 58.96, "n": 15.0, "t": 5.6,
        # Calculation tab
        "calc": CALC_CHECK, "design_type": DT_E_ASSY, "corr": CORR_WAHL,
        "prestress": PS_REC, "tau0": 67.5,
        "F1": 30.0, "F8": 100.0,
        "assy_in": AI_L1_L8, "L1": 66.0, "L8": 93.0, "H": 27.0,
        "round": 0.5,
        "mat": MAT_PATENTED, "mat_db": True,
        "su": mat["su"], "tauA": mat["tauA_f"] * mat["su"],
        "G": mat["G"], "rho": mat["rho"], "us": 0.9,
        # More
        "defl_design": DW_NONE, "Hmin": 20.0, "Hmax": 40.0, "Hreq": 30.0,
        "dia_design": DD_NONE, "D2min": 10.0, "D1max": 25.0,
        "Dreq": 16.0,
    }


def ext_assembly(m):
    """(L1, L8, H) from the Assembly Dimensions inputs, or a message. An
    extension spring is the longer under the greater load: H = L8 - L1."""
    ai = m.get("assy_in", AI_L1_L8)
    L1 = float(m.get("L1", 0.0))
    L8 = float(m.get("L8", 0.0))
    H = float(m.get("H", 0.0))
    if ai == AI_H_L1:
        L8 = L1 + H
    elif ai == AI_H_L8:
        L1 = L8 - H
    else:
        H = L8 - L1
    if H <= 0:
        return ("The working deflection H = L8 - L1 = %.4g mm must be "
                "positive: the fully loaded extension spring is the longer "
                "one." % H)
    if L1 <= 0:
        return "The pre loaded length L1 must be positive."
    return L1, L8, H


def ext_free_stress(m, c):
    """tau0 [MPa] of the Spring Prestress setting for index c."""
    ps = m.get("prestress", PS_REC)
    if ps == PS_NONE:
        return 0.0
    if ps == PS_FREE:
        return float(m.get("tau0", 0.0))
    return ext_tau0(c)[1]


def ext_lengths(m, d, D):
    """Resolve the Spring Length inputs - two of L0, n and the hook
    heights give the third. Returns (L0, n, o1, o2) or a message."""
    pre = m.get("prestress", PS_REC) != PS_NONE
    t = float(m.get("t", 0.0))
    if not pre and t <= 0:
        return "The coil pitch t must be positive."
    li = m.get("len_in", LIE_N_O)
    n = float(m.get("n", 0.0))
    L0 = float(m.get("L0", 0.0))
    o1 = float(m.get("o1", 0.0))
    o2 = float(m.get("o2", 0.0))
    h1 = m.get("hook1", HK_FULL)
    h2 = m.get("hook2", HK_FULL)
    if h1 == h2:
        o2 = o1
    if li == LIE_L0_O:
        Lz = L0 - o1 - o2
        n = (Lz / (COIL_GAP * d) - 1.0) if pre else (Lz - d) / t
    else:
        if n <= 0:
            return "The number of active coils n must be positive."
        if li == LIE_N_O:
            L0 = coiled_length(pre, d, n, t) + o1 + o2
        else:
            o1, o2 = split_hooks(h1, h2, L0 - coiled_length(pre, d, n, t),
                                 d, D)
    return L0, n, o1, o2


def ext_dims(m):
    """(d, D, n, L0, o1, o2, t) of the Design tab, or a message; t is the
    pitch of the coiled part (the typed one without pre-stress)."""
    d = float(m.get("d", 0.0))
    if d <= 0:
        return "The wire diameter d must be positive."
    D = mean_diameter(m.get("dia_in", DIA_MEAN), float(m.get("Dval", 0)), d)
    if D <= d:
        return ("The mean diameter %.4g mm is not larger than the wire "
                "%.4g mm: there is no coil." % (D, d))
    got = ext_lengths(m, d, D)
    if isinstance(got, str):
        return got
    L0, n, o1, o2 = got
    if n <= 0:
        return ("The free length leaves no room for active coils: "
                "n = %.4g." % n)
    pre = m.get("prestress", PS_REC) != PS_NONE
    t = float(m.get("t", 0.0))
    Lz = coiled_length(pre, d, n, t)
    if o1 < -1e-9 or o2 < -1e-9:
        return ("The free length L0 = %.4g mm is shorter than the coiled "
                "part L_z = %.4g mm and the hooks need: o1 = %.4g, o2 = "
                "%.4g mm - a hook cannot be negative." % (L0, Lz, o1, o2))
    if not pre and t < d - 1e-9:
        return ("The coil pitch t = %.4g mm is under the wire d = %.4g mm: "
                "the coils would overlap." % (t, d))
    return d, D, n, L0, max(o1, 0.0), max(o2, 0.0), \
        (t if not pre else (Lz - d) / n)


def ext_state(m, d, D, n, L0, o1, o2, t, F1, F8):
    """Every output of the page's "Calculation of spring output
    parameters" for one spring and its two working forces, with the
    check. rows: values; checks: name -> (ok, message)."""
    G = float(m["G"])
    rho = float(m["rho"])
    tauA = float(m["tauA"])
    us = float(m["us"])
    pre = m.get("prestress", PS_REC) != PS_NONE
    c = D / d
    K = correction(m.get("corr", CORR_WAHL), c)
    k = axial_rate(G, d, D, n)
    tau0 = ext_free_stress(m, c)
    beta = math.pi * d ** 3 / (8.0 * D * K)      # force per MPa
    F0 = beta * tau0
    Lz = coiled_length(pre, d, n, t)
    # under a force below F0 a pre-stressed spring does not open
    s1 = max(F1 - F0, 0.0) / k
    s8 = max(F8 - F0, 0.0) / k
    F9 = beta * tauA
    h1 = m.get("hook1", HK_FULL)
    h2 = m.get("hook2", HK_FULL)
    l = 3.2 * D * n + hook_dev_length(h1, o1, d, D) + \
        hook_dev_length(h2, o2, d, D)
    tau8 = shear_stress(F8, D, d, K)
    rows = {
        "c": c, "D": D, "D1": D + d, "D2": D - d,
        "K": K, "k": k, "Lz": Lz, "s1": s1, "s8": s8, "F0": F0, "F9": F9,
        "tau1": shear_stress(F1, D, d, K), "tau8": tau8,
        "f": surge_frequency(d, D, n, G, rho),
        "W8": (F8 + F0) * s8 / 2000.0,
        "l": l, "m": wire_mass(l, d, rho),
        "ko1": o1 / (D - d), "ko2": o2 / (D - d),
        "L0": L0, "L1": L0 + s1, "L8": L0 + s8, "H": s8 - s1,
        "F1": F1, "F8": F8, "n": n, "d": d, "o1": o1, "o2": o2, "t": t,
        "tauA": tauA, "us_tauA": us * tauA,
    }
    if pre:
        rows["tau0"] = tau0
    checks = {}
    ok = tau8 <= us * tauA * (1 + 1e-12)
    checks["strength"] = (
        ok, "Max. load stress tau8 = %.4g MPa %s the allowable u_s tau_A = "
        "%.4g x %.4g = %.4g MPa." % (tau8, "is within" if ok else
                                     "EXCEEDS", us, tauA, us * tauA))
    if F9 > F0 * (1 + 1e-12):
        rows["s9"] = (F9 - F0) / k
        rows["L9"] = L0 + rows["s9"]
    else:
        checks["limit"] = (
            False, "The initial tension F0 = %.4g N is not below the spring "
            "limit force F9 = %.4g N: the free-state stress tau0 = %.4g MPa "
            "is not below the allowable tau_A = %.4g MPa, so the spring is "
            "over-stressed at rest and has no limit deflection."
            % (F0, F9, tau0, tauA))
    return rows, checks


def ext_warnings(m, rows):
    """The page's recommended geometry and the hook page's ranges,
    reported rather than enforced on a spring that is checked."""
    out = []
    c, D, d = rows["c"], rows["D"], rows["d"]
    L0, n = rows["L0"], rows["n"]
    if c < 4 or c > 16:
        out.append("Spring index c = D/d = %.4g is outside the recommended "
                   "4 ... 16." % c)
    if n < 2:
        out.append("Active coils n = %.4g is under the recommended 2." % n)
    if L0 < D:
        out.append("Free length L0 = %.4g mm is shorter than the mean "
                   "diameter D = %.4g mm (the design asks for L0 >= D)."
                   % (L0, D))
    if L0 > SA_MIN_INCH:
        out.append("Free length L0 = %.4g mm is over the 31.5 in (800.1 mm) "
                   "the page sets." % L0)
    if rows["F0"] >= rows["F8"] * (1 - 1e-12):
        out.append("The initial tension F0 = %.4g N is not below the max. "
                   "load F8 = %.4g N: the spring does not open under its "
                   "working loads at all, it stays at its free length (L1 "
                   "= L8 = L0 = %.4g mm)." % (rows["F0"], rows["F8"], L0))
    elif rows["F0"] > rows["F1"] * (1 + 1e-12) + 1e-12:
        out.append("The initial tension F0 = %.4g N is above the min. load "
                   "F1 = %.4g N: under F1 the spring does not open, it "
                   "stays at its free length (L1 = L0 = %.4g mm)."
                   % (rows["F0"], rows["F1"], L0))
    ps = m.get("prestress", PS_REC)
    if ps == PS_FREE:
        lo, mid, hi = ext_tau0(c)
        t0 = rows["tau0"]
        if t0 < lo - 1e-9 or t0 > hi + 1e-9:
            out.append("Free-state stress tau0 = %.4g MPa is outside the "
                       "recommended 300/c ... 300/c + 60 = %.4g ... %.4g "
                       "MPa." % (t0, lo, hi))
    elif ps == PS_NONE:
        t = rows["t"]
        if t < PITCH_LO * D - 1e-9 or t > PITCH_HI * D + 1e-9:
            out.append("Pitch t = %.4g mm is outside the recommended "
                       "0.3 D ... 0.4 D = %.4g ... %.4g mm."
                       % (t, PITCH_LO * D, PITCH_HI * D))
    for tag, hk, o in (("Start", m.get("hook1", HK_FULL), rows["o1"]),
                       ("End", m.get("hook2", HK_FULL), rows["o2"])):
        if hk == HK_NONE and o <= 1e-9:
            continue                             # a natural end
        lo, hi = hook_band(hk, d, D)
        if o < lo - 1e-9 or o > hi + 1e-9:
            out.append("%s hook (%s): height o = %.4g mm is outside its "
                       "recommended %.4g ... %.4g mm (%s, and d <= o <= "
                       "30 d)." % (tag, hk.lower(), o, lo, hi,
                                   HOOK_RULE[hk]))
        if hk == HK_HALF and (d > 6.3 or D < 3.15 or c < 9):
            out.append("%s hook: half hooks are usually made with d <= 6.3 "
                       "mm, D >= 3.15 mm and c >= 9." % tag)
        if hk == HK_INSIDE and (d > 10 or c < 7):
            out.append("%s hook: full loops inside are usually made with "
                       "d <= 10 mm and c >= 7." % tag)
        if hk == HK_RAISED and (d < 0.5 or d > 4 or o > 100):
            out.append("%s hook: raised hooks are usually made with d = "
                       "0.5 ... 4 mm and o <= 100 mm." % tag)
    return out


# ------------------------------------------------------ the design
def _ext_free(m, d, D, corrected):
    """(x0, lo, hi) of a design pass's free parameter x - the free-state
    stress tau0 of a pre-stressed spring, the pitch t of one without:
    the value the page prefers, and the range a corrected pass may move
    it in. A stress the user typed (Free Pre-stress) is not moved."""
    ps = m.get("prestress", PS_REC)
    if ps == PS_FREE:
        v = float(m.get("tau0", 0.0))
        return v, v, v
    if ps == PS_NONE:
        lo, x0, hi = PITCH_LO * D, PITCH_REC * D, PITCH_HI * D
    else:
        lo, x0, hi = ext_tau0(D / d)
    return (x0, lo, hi) if corrected else (x0, x0, x0)


def _ext_eval(m, dt, d, D, n, ha, hb, x, F1, F8, L1, L8):
    """One candidate of a design at the free parameter x. Returns
    (record, margins) - the candidate passes when every margin is >= 0,
    and each margin is linear in x, which is what lets a corrected pass
    find its x exactly - or (None, None) for a candidate no x can save."""
    pre = m.get("prestress", PS_REC) != PS_NONE
    c = D / d
    if c < 4.0 - 1e-9 or c > 16.0 + 1e-9 or n < 2.0 - 1e-9:
        return None, None
    a1, b1 = hook_band(ha, d, D)
    a2, b2 = hook_band(hb, d, D)
    if a1 > b1 + 1e-12 or a2 > b2 + 1e-12:
        return None, None
    K = correction(m.get("corr", CORR_WAHL), c)
    k = axial_rate(float(m["G"]), d, D, n)
    beta = math.pi * d ** 3 / (8.0 * D * K)
    tau0 = x if pre else 0.0
    t = None if pre else x
    F0 = beta * tau0
    Lz = coiled_length(pre, d, n, t)
    g = [float(m["us"]) * float(m["tauA"]) - shear_stress(F8, D, d, K)]
    if dt in (DT_E_D, DT_E_D_HOOK):
        o1, o2 = hook_target(ha, d, D), hook_target(hb, d, D)
        L0 = Lz + o1 + o2
        L1 = L0 + (F1 - F0) / k
        L8 = L0 + (F8 - F0) / k
    else:
        if dt == DT_E_F8:
            L0 = L8 - (F8 - F0) / k
            F1 = F0 + (L1 - L0) * k
        else:
            L0 = L1 - (F1 - F0) / k
        O = L0 - Lz
        g += [O - a1 - a2, b1 + b2 - O]
        o1, o2 = split_hooks(ha, hb, O, d, D)
    g += [F1 - F0, L0 - D, SA_MIN_INCH - L0]
    if not pre:
        g.append(t - d)
    rec = {"d": d, "D": D, "n": n, "L0": L0, "F1": F1, "F8": F8,
           "L1": L1, "L8": L8, "H": L8 - L1, "hook1": ha, "hook2": hb,
           "o1": o1, "o2": o2, "tau0": tau0, "F0": F0,
           "t": t if not pre else (Lz - d) / n}
    return rec, g


def _fit(ga, gb, lo, hi, x0):
    """The x nearest x0 within [lo, hi] at which every margin is >= 0,
    from the margins at the two ends (each linear in x), or None."""
    xa, xb = lo, hi
    for u, v in zip(ga, gb):
        s = (v - u) / (hi - lo)
        if s == 0.0:
            if u < -1e-9:
                return None
            continue
        r_ = lo - u / s
        if s > 0:
            xa = max(xa, r_)
        else:
            xb = min(xb, r_)
    if xa > xb + 1e-12:
        return None
    return min(max(x0, xa), xb)


def _ext_try(m, dt, d, D, n, ha, hb, F1, F8, L1, L8, corrected):
    x0, lo, hi = _ext_free(m, d, D, corrected)
    x = x0
    if hi > lo:
        ga = _ext_eval(m, dt, d, D, n, ha, hb, lo, F1, F8, L1, L8)[1]
        if ga is None:
            return None
        gb = _ext_eval(m, dt, d, D, n, ha, hb, hi, F1, F8, L1, L8)[1]
        x = _fit(ga, gb, lo, hi, x0)
        if x is None:
            return None
    rec, g = _ext_eval(m, dt, d, D, n, ha, hb, x, F1, F8, L1, L8)
    if rec is None or min(g) < -1e-7:
        return None
    rec["x"] = x
    return rec


_HOOK_PLURAL = {
    HK_HALF: "half hooks", HK_FULL: "full loops",
    HK_SIDE: "full loops on side", HK_INSIDE: "full loops inside",
    HK_RAISED: "raised hooks", HK_DOUBLE: "double twisted full loops",
    HK_DOUBLE_SIDE: "double twisted full loops on side",
    HK_NONE: "non-specified ends",
}


def hooks_text(ha, hb):
    """The two hooks named for a sentence: "full loops", or "a half hook
    and a full loop"."""
    if ha == hb:
        return _HOOK_PLURAL.get(ha, ha.lower())
    return "a %s and a %s" % (ha.lower(), hb.lower())


def _ext_walk(m, dt, corrected):
    """One pass of a design: wires from the smallest up (after the one
    the page's formula prefers, where there is one), then the hook types
    in the page's order where the design chooses the hook, then coils
    from the fewest up - so the spring found has the least wire, the
    first basic hook type that fits it, and the least coils."""
    G = float(m["G"])
    step = float(m.get("round", 0.5)) or 0.5
    pre = m.get("prestress", PS_REC) != PS_NONE
    F1 = float(m.get("F1", 0.0))
    F8 = float(m.get("F8", 0.0))
    us_tA = float(m["us"]) * float(m["tauA"])
    meth = m.get("corr", CORR_WAHL)
    if dt in (DT_E_ASSY, DT_E_D):
        pairs = [(h, h) for h in HOOK_ORDER]
    else:
        pairs = [(m.get("hook1", HK_FULL), m.get("hook2", HK_FULL))]
    found = []

    def lz_low(d, D, n):
        # the shortest coiled part any x of this pass gives
        return coiled_length(pre, d, n, _ext_free(m, d, D, corrected)[1])

    if dt in (DT_E_ASSY, DT_E_ASSY_HOOK):
        L1, L8, H = ext_assembly(m)
        k = (F8 - F1) / H
        dd = m.get("dia_design", DD_NONE)
        want = float(m.get("Dreq", 0.0))
        ranged = dd == DD_RANGE
        for d in wire_series():
            nmax = G * d / (512.0 * k)          # D >= 4 d
            if nmax < 2.0 - 1e-9:
                continue
            done = False
            for ha, hb in pairs:
                cands = []
                n = round_coils(2.0, step)
                while n <= nmax + 1e-9:
                    D = (G * d ** 4 / (8.0 * k * n)) ** (1.0 / 3.0)
                    # L0 <= L1 and both hooks are at least d: past this
                    # no more coils can help
                    if lz_low(d, D, n) + 2.0 * d > L1 + 1e-9:
                        break
                    rec = _ext_try(m, dt, d, D, n, ha, hb, F1, F8, L1, L8,
                                   corrected)
                    if rec and dd == DD_MIN and \
                            D - d < float(m["D2min"]) - 1e-9:
                        rec = None
                    if rec and dd == DD_MAX and \
                            D + d > float(m["D1max"]) + 1e-9:
                        rec = None
                    if rec:
                        cands.append(rec)
                        if not ranged:
                            break
                    n += step
                if cands:
                    done = _settle(cands, found, ranged, "D", want)
                    break
            if done:
                break
        if not found:
            return ("No spring of the wire series (%.4g ... %.4g mm) carries "
                    "F1 = %.4g / F8 = %.4g N between L1 = %.4g and L8 = %.4g "
                    "mm with %s within the design conditions."
                    % (WIRE_MIN, WIRE_MAX, F1, F8, L1, L8,
                       "any basic hook type" if dt == DT_E_ASSY else
                       hooks_text(*pairs[0])))
        return _best(found, ranged, "D", want)

    D0 = mean_diameter(m.get("dia_in", DIA_MEAN), float(m.get("Dval", 0)),
                       float(m.get("d", 1.0)))

    def coil_D(d):
        if m.get("dia_in", DIA_MEAN) == DIA_MEAN:
            return D0
        return mean_diameter(m.get("dia_in"), float(m.get("Dval", 0)), d)

    def wire_ok(d, Dd):
        if Dd <= d:
            return False
        c = Dd / d
        if c < 4 - 1e-9 or c > 16 + 1e-9:
            return False
        return shear_stress(F8, Dd, d, correction(meth, c)) <= us_tA

    if dt in (DT_E_D, DT_E_D_HOOK):
        dw = m.get("defl_design", DW_NONE)
        want = float(m.get("Hreq", 0.0))
        ranged = dw == DW_RANGE
        for d in _wires_first(_preferred_wire(m, D0, F8, 0.85)):
            Dd = coil_D(d)
            if not wire_ok(d, Dd):
                continue
            Hn = (F8 - F1) * 8.0 * Dd ** 3 / (G * d ** 4)   # H = n Hn
            n0 = 2.0
            if dw == DW_MIN:
                n0 = max(n0, float(m["Hmin"]) / Hn)
            done = False
            for ha, hb in pairs:
                cands = []
                n = round_coils(n0, step)
                for _ in range(4000):
                    H = Hn * n
                    if dw == DW_MAX and H > float(m["Hmax"]) + 1e-9:
                        break                      # H only grows with n
                    if lz_low(d, Dd, n) > SA_MIN_INCH:
                        break
                    rec = _ext_try(m, dt, d, Dd, n, ha, hb, F1, F8, 0.0,
                                   0.0, corrected)
                    if rec:
                        cands.append(rec)
                        if not ranged or H >= want - 1e-9:
                            break
                    n += step
                if cands:
                    done = _settle(cands, found, ranged, "H", want)
                    break
            if done:
                break
        if not found:
            return ("No spring of the wire series carries F1 = %.4g / F8 = "
                    "%.4g N on a coil of D = %.4g mm with %s within the "
                    "design conditions%s."
                    % (F1, F8, D0, "any basic hook type" if dt == DT_E_D
                       else hooks_text(*pairs[0]),
                       "" if dw == DW_NONE else
                       " and the working deflection asked for"))
        return _best(found, ranged, "H", want)

    # DT_E_F8: the maximum force, the diameter, the assembly dimensions
    # and the hooks
    L1, L8, H = ext_assembly(m)
    ha, hb = pairs[0]
    for d in _wires_first(_preferred_wire(m, D0, F8, 0.9)):
        Dd = coil_D(d)
        if not wire_ok(d, Dd):
            continue
        n = round_coils(2.0, step)
        for _ in range(4000):
            if lz_low(d, Dd, n) + 2.0 * d > L8 + 1e-9:
                break
            rec = _ext_try(m, dt, d, Dd, n, ha, hb, 0.0, F8, L1, L8,
                           corrected)
            if rec:
                found.append(rec)
                break
            n += step
        if found:
            break
    if not found:
        return ("No spring of the wire series carries F8 = %.4g N on a coil "
                "of D = %.4g mm between L1 = %.4g and L8 = %.4g mm with %s "
                "within the design conditions."
                % (F8, D0, L1, L8, hooks_text(ha, hb)))
    return found[0]


def ext_design(m):
    """The five design procedures of "Spring Design Calculation".

    A pre-stressed spring is designed first with the free-state stress of
    the formula, one without pre-stress with the pitch t = 0.35 D; when
    no wire gives a spring that way, the page repeats the design "with
    the corrected stress value in a free state within the recommended
    range" (or the corrected pitch within 0.3 D ... 0.4 D): each
    candidate then takes the value nearest the preferred one that makes
    it pass. Returns the designed spring's record ('corrected' says
    whether the second pass found it) or a message."""
    dt = m.get("design_type", DT_E_ASSY)
    F1 = float(m.get("F1", 0.0))
    F8 = float(m.get("F8", 0.0))
    if F8 <= 0:
        return "The maximum working force F8 must be positive."
    if dt != DT_E_F8 and (F1 < 0 or F1 >= F8):
        return ("The working forces must satisfy 0 <= F1 < F8 (F1 = %.4g, "
                "F8 = %.4g N)." % (F1, F8))
    if dt in (DT_E_ASSY, DT_E_ASSY_HOOK, DT_E_F8):
        asm = ext_assembly(m)
        if isinstance(asm, str):
            return asm
    passes = (False,) if m.get("prestress", PS_REC) == PS_FREE \
        else (False, True)
    got = None
    for corrected in passes:
        got = _ext_walk(m, dt, corrected)
        if not isinstance(got, str):
            got["corrected"] = corrected
            return got
    return got


EXT_ROWS = (
    ("K", "Wahl Correction Factor", "Kw", "-"),
    ("k", "Spring Constant", "k", "N/mm"),
    ("Lz", "Length of Coiled Spring Part", "Lz", "mm"),
    ("L9", "Theoretic Limit Length of Spring", "L9", "mm"),
    ("s1", "Min. Load Spring Deflection", "s1", "mm"),
    ("s8", "Total Spring Deflection", "s8", "mm"),
    ("s9", "Limit Spring Deflection", "s9", "mm"),
    ("F0", "Initial Extension", "F0", "N"),
    ("F9", "Spring Limit Force", "F9", "N"),
    ("tau1", "Min. Load Stress", "tau1", "MPa"),
    ("tau8", "Max. Load Stress", "tau8", "MPa"),
    ("f", "Natural Frequency of Spring Surge", "f", "Hz"),
    ("W8", "Deformation Energy", "W8", "J"),
    ("l", "Developed Wire Length", "l", "mm"),
    ("m", "Spring Mass", "m", "kg"),
)
EXT_EXTRA = (
    ("tau0", "Free State Stress", "tau0", "MPa"),
    ("ko1", "Start Hook Height Factor", "ko1", "-"),
    ("ko2", "End Hook Height Factor", "ko2", "-"),
)


def ext_calculate(m):
    """Run the calculation the Calculation tab asks for.

    r = {'ok', 'fatal', 'msgs', 'rows', 'checks', 'apply', 'red'} as
    comp_calculate returns it."""
    m = sync_material(dict(m))
    calc = m.get("calc", CALC_CHECK)
    msgs = []
    apply = {}
    red = set()

    def fatal(txt, keys):
        return {"ok": False, "fatal": True, "msgs": [txt], "rows": {},
                "checks": {}, "apply": {}, "red": set(keys)}
    if float(m.get("G", 0)) <= 0 or float(m.get("rho", 0)) <= 0:
        return fatal("The material needs a positive shear modulus G and "
                     "density.", ("G", "rho"))
    if float(m.get("tauA", 0)) <= 0 or float(m.get("us", 0)) <= 0:
        return fatal("The allowable stress tau_A and the utilization factor "
                     "u_s must be positive.", ("tauA", "us"))
    ps = m.get("prestress", PS_REC)
    if ps == PS_FREE and float(m.get("tau0", 0)) < 0:
        return fatal("The free-state stress tau0 cannot be negative.",
                     ("tau0",))
    if calc == EXT_DESIGN:
        des = ext_design(m)
        if isinstance(des, str):
            return fatal(des, ("F8",))
        d, D, n, L0 = des["d"], des["D"], des["n"], des["L0"]
        F1, F8 = des["F1"], des["F8"]
        o1, o2, t = des["o1"], des["o2"], des["t"]
        m.update({"hook1": des["hook1"], "hook2": des["hook2"]})
        apply.update({"d": d, "n": n, "L0": L0, "o1": o1, "o2": o2,
                      "hook1": des["hook1"], "hook2": des["hook2"],
                      "Dval": shown_diameter(m.get("dia_in", DIA_MEAN),
                                             D, d),
                      "F1": F1, "L1": des["L1"], "L8": des["L8"],
                      "H": des["H"]})
        if ps == PS_NONE:
            apply["t"] = t
        if des.get("corrected"):
            if ps == PS_NONE:
                msgs.append("No wire fits the pitch t = 0.35 D = %.4g mm: "
                            "the design was repeated with the pitch "
                            "corrected within 0.3 D ... 0.4 D, to t = %.4g "
                            "mm." % (PITCH_REC * D, t))
            else:
                # the formula would give another value on a re-check:
                # the stress used is carried as a free one
                m.update({"prestress": PS_FREE, "tau0": des["tau0"]})
                apply.update({"prestress": PS_FREE, "tau0": des["tau0"]})
                msgs.append("No wire fits the free-state stress of the "
                            "formula, tau0 = 300/c + 30 = %.4g MPa: the "
                            "design was repeated with it corrected within "
                            "the recommended range, to tau0 = %.4g MPa. The "
                            "Spring Prestress is now Free Pre-stress at "
                            "that value." % (ext_tau0(D / d)[1],
                                             des["tau0"]))
        msgs.append("Designed: wire d = %.4g mm, D = %.4g mm, n = %.4g "
                    "active coils, L0 = %.4g mm, %s with o1 = %.4g and o2 = "
                    "%.4g mm (%s)." % (d, D, n, L0,
                                       hooks_text(des["hook1"],
                                                   des["hook2"]),
                                       o1, o2, m.get("design_type")))
    else:
        dims = ext_dims(m)
        if isinstance(dims, str):
            dd_ = float(m.get("d", 0.0))
            bad = dd_ <= 0 or mean_diameter(
                m.get("dia_in", DIA_MEAN), float(m.get("Dval", 0)),
                dd_) <= dd_
            return fatal(dims, ("d", "Dval") if bad else
                         ("L0", "n", "o1", "o2", "t"))
        d, D, n, L0, o1, o2, t = dims
        if calc == CALC_FORCES:
            asm = ext_assembly(m)
            if isinstance(asm, str):
                return fatal(asm, ("L1", "L8", "H"))
            L1, L8, H = asm
            if L1 < L0 - 1e-9:
                return fatal("The pre loaded length L1 = %.4g mm is shorter "
                             "than the free length L0 = %.4g mm: an "
                             "extension spring there is not pulled but "
                             "pushed." % (L1, L0), ("L1",))
            k = axial_rate(float(m["G"]), d, D, n)
            c = D / d
            F0 = math.pi * d ** 3 * ext_free_stress(m, c) / (
                8.0 * D * correction(m.get("corr", CORR_WAHL), c))
            F1 = F0 + (L1 - L0) * k
            F8 = F0 + (L8 - L0) * k
            apply.update({"F1": F1, "F8": F8, "L1": L1, "L8": L8, "H": H})
        else:
            F1 = float(m.get("F1", 0.0))
            F8 = float(m.get("F8", 0.0))
            if F1 < 0 or F8 <= F1:
                return fatal("The working forces must satisfy 0 <= F1 < F8 "
                             "(F1 = %.4g, F8 = %.4g N)." % (F1, F8),
                             ("F1", "F8"))
    rows, checks = ext_state(m, d, D, n, L0, o1, o2, t, F1, F8)
    if calc == CALC_CHECK:
        apply.update({"L1": rows["L1"], "L8": rows["L8"], "H": rows["H"]})
    if calc != EXT_DESIGN:
        apply.update({"n": n, "L0": L0, "o1": o1, "o2": o2})
    if m.get("prestress", PS_REC) != PS_NONE:
        # a pre-stressed spring is close-coiled: the locked Coil Pitch
        # field shows the pitch of its coiled part, L_z = t n + d
        apply["t"] = rows["t"]
    if m.get("prestress", PS_REC) == PS_REC:
        apply["tau0"] = rows["tau0"]
    for name, (ok, txt) in sorted(checks.items()):
        msgs.append(txt)
        if not ok:
            red.update({"strength": {"F8", "us"},
                        "limit": {"tauA", "tau0"}}[name])
    msgs.extend(ext_warnings(m, rows))
    ok = all(v for v, _ in checks.values())
    msgs.insert(0, "The spring passes the calculation." if ok else
                "The spring does NOT pass: %s."
                % ", ".join(sorted(n_ for n_, (v, _) in checks.items()
                                   if not v)))
    return {"ok": ok, "fatal": False, "msgs": msgs, "rows": rows,
            "checks": checks, "apply": apply, "red": red}


def ext_installed_length(m, r):
    """The length the 3D model is built at, between the insides of its
    hooks (where L0, L1 and L8 are measured): Min. Load is L1, Work Load
    L8, Max. Load the limit length L9, Custom the length typed. None when
    the state asked for has no length (no L9: see the limit check)."""
    rows = r.get("rows") or {}
    inst = m.get("installed", INST_WORK)
    if inst == INST_CUSTOM:
        return float(m.get("Lcustom", 0.0))
    key = {INST_MIN: "L1", INST_WORK: "L8", INST_MAX: "L9"}.get(inst)
    return rows.get(key)


# --------------------------------------------------- hook geometry
def _loop_gap(d, rl, phi=0.0):
    """The angle a loop of centreline radius rl, started at the angle phi
    above level, stops short of a whole turn so that its end lies 1.15 d
    above its start: 0.15 d of air between the two wires. None when the
    loop is too small for it."""
    q = math.cos(phi) - 1.15 * d / rl
    if q <= -1.0:
        return None
    return phi + math.acos(q)


def _hook_local(kind, o, d, D, ds, p=0.0):
    """One hook's centreline in its end's own frame, as (r, t, h) points
    from the end P = (0, 0, 0) of the coiled part: r radial (outward at
    P), t the way the wire travels at P, h along the axis away from the
    coils; p is the pitch the coils arrive at P with. The hook height o
    runs from the end face of the coiled part to the inside of the hook,
    where the load bears: the centreline's far point lies at h = o + d.
    Returns the points or a message.

    Every hook leaves P in the coil's own direction, climbing at its
    pitch angle. Central hooks first cross the coil's end to the axis on
    a half circle of radius D/4 that keeps climbing as the coil does and
    eases to level (so it stays a pitch clear of the coil below it); a
    loop is then a circle in the plane of the axis, stopped short of
    closing by _loop_gap; a half hook stops at three quarters of it; a
    double twisted loop makes two turns, the second 1.05 d beside the
    first (away from the coil's end). A raised hook bends up the axis on
    radius 0.3 D, runs straight, and turns over on radius 0.3 D so its
    top lies on the axis. Hooks on the side rise straight off the coil's
    end in the plane tangent to the coil there. A non-specified end of
    height 0 is the coil's natural end; of height o, the wire is bent up
    parallel to the axis to end o above the coils."""
    R = 0.5 * D
    phi = math.atan2(p, math.pi * D)        # the coil's pitch angle at P
    pts = [(0.0, 0.0, 0.0)]

    def run(f, a0, a1, length, turn=0.0):
        # no step longer than ds, none turning more than 15 degrees
        N = max(4, int(math.ceil(abs(length) / ds)),
                int(math.ceil(abs(turn) / (math.pi / 12.0))))
        for i in range(1, N + 1):
            pts.append(f(a0 + (a1 - a0) * i / N))

    if kind == HK_NONE:
        if o <= 1e-9:
            return pts
        top = o + 0.5 * d
        rb = max(0.6 * d, min(1.5 * d, 0.5 * o))
        ct, ch = -rb * math.sin(phi), rb * math.cos(phi)
        # bend from the pitch angle up to the axis' direction, or as far
        # as the height allows
        bmax = 0.5 * math.pi
        if ch >= top:
            bmax = math.acos((ch - top) / rb)
        run(lambda b: (0.0, ct + rb * math.sin(b), ch - rb * math.cos(b)),
            phi, bmax, rb * (bmax - phi), bmax - phi)
        h0 = ch - rb * math.cos(bmax)
        if top > h0 + 1e-9:
            t0 = ct + rb * math.sin(bmax)
            run(lambda z: (0.0, t0, z), h0, top, top - h0)
        return pts
    if kind in (HK_SIDE, HK_DOUBLE_SIDE):
        rl = (o + d) / (1.0 + math.cos(phi))
        gap = _loop_gap(d, rl, phi)
        if gap is None:
            return ("the hook height o = %.4g mm is too small for a loop of "
                    "%.4g mm wire" % (o, d))
        two = kind == HK_DOUBLE_SIDE
        kd = 1.05 * d / (2.0 * math.pi) if two else 0.0
        amax = (4.0 if two else 2.0) * math.pi - gap
        ct, ch = -rl * math.sin(phi), rl * math.cos(phi)

        def f(a):
            # the second turn 1.05 d beside the first: k (a - sin a) moves
            # 2 pi k a turn, and leaves P with no sideways slope
            return (kd * (a - math.sin(a)), ct + rl * math.sin(a + phi),
                    ch - rl * math.cos(a + phi))
        # sampled in pieces that end on each far point, so the swept
        # wire's inside lies exactly at the length it is built at
        cuts = [0.0] + [x - phi for x in (math.pi, 3.0 * math.pi)
                        if x - phi < amax] + [amax]
        for a0, a1 in zip(cuts, cuts[1:]):
            run(f, a0, a1, rl * (a1 - a0), a1 - a0)
        return pts
    if R < 0.6 * d:
        return ("the coil is too tight to turn the wire to the axis: the "
                "turn's radius D/4 = %.4g mm is not over the wire's radius"
                % (0.5 * R))
    # the half circle to the axis, climbing at the pitch angle at P and
    # level at the axis: h = (p/4)(u - u^2/2), u = psi/pi
    run(lambda u: (-0.5 * R + 0.5 * R * math.cos(math.pi * u),
                   0.5 * R * math.sin(math.pi * u),
                   0.25 * p * (u - 0.5 * u * u)), 0.0, 1.0,
        0.5 * math.pi * R, math.pi)
    h0 = 0.125 * p
    if kind == HK_RAISED:
        rb = rh = 0.3 * D
        if rb + rh > o + d - h0:
            rb = rh = 0.5 * (o + d - h0)
        run(lambda b: (-R, -rb * math.sin(b), h0 + rb - rb * math.cos(b)),
            0.0, 0.5 * math.pi, 0.5 * math.pi * rb, 0.5 * math.pi)
        sh = o + d - rh
        if sh > h0 + rb + 1e-9:
            run(lambda z: (-R, -rb, z), h0 + rb, sh, sh - h0 - rb)
        for g0, g1 in ((0.0, 0.5 * math.pi), (0.5 * math.pi,
                                               1.25 * math.pi)):
            run(lambda g: (-R, -rb + rh - rh * math.cos(g),
                           sh + rh * math.sin(g)), g0, g1, rh * (g1 - g0),
                g1 - g0)
        return pts
    rl = 0.5 * (o + d - h0)
    gap = _loop_gap(d, rl)
    if gap is None:
        return ("the hook height o = %.4g mm is too small for a loop of "
                "%.4g mm wire" % (o, d))
    if kind == HK_HALF:
        amax, kd = 1.5 * math.pi, 0.0
    elif kind == HK_DOUBLE:
        amax, kd = 4.0 * math.pi - gap, -1.05 * d / (2.0 * math.pi)
    else:
        amax, kd = 2.0 * math.pi - gap, 0.0
    cuts = [0.0] + [x for x in (math.pi, 3.0 * math.pi) if x < amax] + \
        [amax]
    for a0, a1 in zip(cuts, cuts[1:]):
        run(lambda a: (-R + kd * (a - math.sin(a)), -rl * math.sin(a),
                       h0 + rl - rl * math.cos(a)), a0, a1, rl * (a1 - a0),
            a1 - a0)
    return pts


def _seg_gap(p1, q1, p2, q2):
    """Least distance between the segments p1-q1 and p2-q2."""
    d1 = [q1[i] - p1[i] for i in range(3)]
    d2 = [q2[i] - p2[i] for i in range(3)]
    r_ = [p1[i] - p2[i] for i in range(3)]
    a = sum(x * x for x in d1)
    e = sum(x * x for x in d2)
    f = sum(d2[i] * r_[i] for i in range(3))
    if a <= 1e-18 and e <= 1e-18:
        s = t = 0.0
    elif a <= 1e-18:
        s, t = 0.0, min(max(f / e, 0.0), 1.0)
    else:
        c = sum(d1[i] * r_[i] for i in range(3))
        if e <= 1e-18:
            t, s = 0.0, min(max(-c / a, 0.0), 1.0)
        else:
            b = sum(d1[i] * d2[i] for i in range(3))
            den = a * e - b * b
            s = min(max((b * f - c * e) / den, 0.0), 1.0) if den > 1e-18 \
                else 0.0
            t = (b * s + f) / e
            if t < 0.0:
                t, s = 0.0, min(max(-c / a, 0.0), 1.0)
            elif t > 1.0:
                t, s = 1.0, min(max((b - c) / a, 0.0), 1.0)
    return math.sqrt(sum((p1[i] + d1[i] * s - p2[i] - d2[i] * t) ** 2
                         for i in range(3)))


def wire_clearance(pts, d, sep=None):
    """Least distance between two stretches of a polyline centreline that
    lie more than sep (3 d) apart along the wire - closer than that they
    are one piece of wire bending - and so the least gap the swept wire
    leaves, plus d. Returns (distance, i, j) with the segment indices."""
    sep = 3.0 * d if sep is None else sep
    s = [0.0]
    for i in range(1, len(pts)):
        s.append(s[-1] + math.sqrt(sum((pts[i][k] - pts[i - 1][k]) ** 2
                                       for k in range(3))))
    mids = [tuple(0.5 * (pts[i][k] + pts[i + 1][k]) for k in range(3))
            for i in range(len(pts) - 1)]
    half = [0.5 * (s[i + 1] - s[i]) for i in range(len(pts) - 1)]
    best = (float("inf"), -1, -1)
    for i in range(len(mids)):
        for j in range(i + 1, len(mids)):
            if s[j] - s[i + 1] < sep:
                continue
            reach = half[i] + half[j] + best[0]
            dx = mids[i][0] - mids[j][0]
            if abs(dx) > reach:
                continue
            dy = mids[i][1] - mids[j][1]
            if abs(dy) > reach:
                continue
            dz = mids[i][2] - mids[j][2]
            if dx * dx + dy * dy + dz * dz > reach * reach:
                continue
            g = _seg_gap(pts[i], pts[i + 1], pts[j], pts[j + 1])
            if g < best[0]:
                best = (g, i, j)
    return best


def _to_global(loc, P, er, et, ez):
    return [tuple(P[k] + r * er[k] + t * et[k] + h * ez[k]
                  for k in range(3)) for r, t, h in loc]


def ext_path(d, D, n, hook1, o1, hook2, o2, L, per_turn=24, refuse=True):
    """The wire centreline of an extension spring standing at length L -
    between the insides of its hooks, where L0, L1 and L8 are measured -
    as a list of (x, y, z) points [mm]: the axis along z, the start hook's
    inside at z = 0 and the end hook's at z = L, the coils right-hand
    (mirror y for a left-hand coil). The coiled part keeps its n turns
    and stretches between o1 and L - o2. Returns (points, info) or a
    message - also when a hook would run into the wire (refuse=False
    returns that path anyway, for checking the check)."""
    if d <= 0:
        return "the wire diameter %.4g mm is not a wire" % d
    if D <= d:
        return ("the mean diameter %.4g mm is not larger than the wire "
                "%.4g mm: there is no coil" % (D, d))
    if n <= 0:
        return "there are no active coils (n = %.4g)" % n
    if L <= 0:
        return ("the spring cannot stand at %.4g mm: a length has to be "
                "positive" % L)
    R = 0.5 * D
    za = o1 + 0.5 * d
    zb = L - o2 - 0.5 * d
    p = (zb - za) / n
    if p < d - 1e-9:
        return ("the spring cannot stand at %.4g mm: its coils would "
                "overlap (pitch %.4g mm under the wire %.4g mm)" % (L, p, d))
    ds = math.pi * D / per_turn

    def body(u0, u1, step):
        k_ = max(1, int(math.ceil(abs(u1 - u0) / step)))
        out = []
        for i in range(k_ + 1):
            u = u0 + (u1 - u0) * i / k_
            th = 2.0 * math.pi * u
            out.append((R * math.cos(th), R * math.sin(th), za + p * u))
        return out
    th = 2.0 * math.pi * n
    frames = (((R, 0.0, za), (1.0, 0.0, 0.0), (0.0, -1.0, 0.0),
               (0.0, 0.0, -1.0)),
              ((R * math.cos(th), R * math.sin(th), zb),
               (math.cos(th), math.sin(th), 0.0),
               (-math.sin(th), math.cos(th), 0.0), (0.0, 0.0, 1.0)))
    hooks = ((hook1, o1, "start"), (hook2, o2, "end"))
    locs = []
    for (kind, o, tag), fr in zip(hooks, frames):
        loc = _hook_local(kind, o, d, D, ds, p)
        if isinstance(loc, str):
            return "the %s hook: %s" % (tag, loc)
        locs.append(_to_global(loc, *fr))
    pts = list(reversed(locs[0][1:])) + body(0.0, n, 1.0 / per_turn) + \
        locs[1][1:]
    # Does a hook run into the wire? Each hook is checked finely against
    # its own wire and the coils beside it (a turn and a quarter of
    # them), the whole spring at once when it is that short.
    fine = 0.25 * d
    lf = [_to_global(_hook_local(kind, o, d, D, fine, p), *fr)
          for (kind, o, tag), fr in zip(hooks, frames)]
    stretch = 1.25
    per = fine / (math.pi * D)
    clear = []
    if n <= 2.0 * stretch + 0.5:
        whole = list(reversed(lf[0][1:])) + body(0.0, n, per) + lf[1][1:]
        g = wire_clearance(whole, d)[0]
        clear = [g, g]
    else:
        ends = (list(reversed(lf[0][1:])) + body(0.0, stretch, per),
                body(n - stretch, n, per) + lf[1][1:])
        clear = [wire_clearance(e, d)[0] for e in ends]
    for (kind, o, tag), g in zip(hooks, clear):
        if refuse and g < d * (1.0 - 1e-6):
            return ("the %s hook (%s, o = %.4g mm) would run into the wire: "
                    "%.4g mm between centrelines is under the wire's %.4g mm"
                    % (tag, kind.lower(), o, g, d))
    zs = [q[2] for q in pts]
    length = n * math.sqrt((math.pi * D) ** 2 + p * p)
    for loc in lf:
        for i in range(1, len(loc)):
            length += math.sqrt(sum((loc[i][k] - loc[i - 1][k]) ** 2
                                    for k in range(3)))
    info = {"pitch": p, "turns": n, "z_min": min(zs), "z_max": max(zs),
            "length": length, "clear": tuple(clear), "za": za, "zb": zb}
    return pts, info


# ========================================================== torsion
# "Torsion Spring Calculations in Metric Units": a coil of n turns that
# a torque about its axis winds up or unwinds, carried in by two arms -
# the working arm, whose force F acts at R1 from the axis, and the
# support arm, held at R2. The states are the free one (index 0), pre
# loaded (1: M1, phi1), fully loaded (8: M8, phi8) and the limit (9: the
# limit test angle phi_max, where the bending stress reaches sigma_A).
#
# The page names the arms by what they do (R1 and r1 the working arm, R2
# and r2 the support arm), the Design tab by where they are (Start Arm,
# End Arm), and Inventor's other spring generators number the start 1
# and the end 2 (the extension spring's hooks o1 and o2): here the start
# arm is the working arm and the end arm the support arm.
#
# Lengths along an arm are measured the way the page's figure measures
# R1, Lr1, R2 and Lr2: along the arm, from the foot of the perpendicular
# dropped from the spring axis onto the arm's line - for a tangential arm
# the point where it leaves the coil, for a radial one (nearly) the axis.
# A force square to the arm at R along it then has the moment F R about
# the axis, the page's M = F R/1000, exactly. An axial arm runs along
# the axis: its length is how far it stands out past the end of the
# coil, and a force on it acts at the radius it stands at.
TOR_DESIGN = "Torsion Spring Design"
TOR_CALCS = (TOR_DESIGN, CALC_CHECK, CALC_FORCES)

LOAD_COILS = "A Load Coils the Spring"
LOAD_UNCOILS = "A Load Uncoils the Spring"
LOAD_DIRECTIONS = (LOAD_COILS, LOAD_UNCOILS)

PHI = "\u03c6"
DT_T_ASSY = "F8, Assembly Dimensions -> d, n, D, F1"
DT_T_STROKE = "F, %sh -> d, n, D, Deflections" % PHI
DT_T_D = "F, D -> d, n, Assembly Dimensions"
DT_T_F8 = "F8, D, %s*h -> d, n, F1, Deflections" % PHI
TOR_DESIGN_TYPES = (DT_T_ASSY, DT_T_STROKE, DT_T_D, DT_T_F8)

# "Method of Stress curvature correction": the torsion page prints one
# factor, K_f = (4 i^2 - i - 1)/(4 i (i - 1)) - Wahl's for a bar bent
# round, here "Wahl" - and copies its words about the choice from the
# compression page. A torsion spring's wire is bent, not twisted, so the
# compression spring's factors do not apply: the list is no correction,
# the page's factor, and the one DIN EN 13906-3 gives for the same bar,
# q = (i + 0.07)/(i - 0.75). validate.py checks both against the
# curved bar's own stress (the Winkler-Bach theory) for a round wire.
CORR_DIN = "DIN EN 13906-3"
TOR_CORRECTIONS = (CORR_NONE, CORR_WAHL, CORR_DIN)

LD_MOMENTS = "Calculate the Moments"
LD_FORCES = "Calculate the Forces"
LOAD_INPUTS = (LD_MOMENTS, LD_FORCES)

TINST_WORK = "Working Load"
TOR_MODELS = (INST_MIN, TINST_WORK, INST_MAX, INST_CUSTOM)

ARM_TANGENTIAL = "Tangential Straight"
ARM_RADIAL_EXT = "Radial External"
ARM_AXIAL = "Axial Straight"
ARM_RADIAL_INT = "Radial Internal"
ARM_TYPES = (ARM_TANGENTIAL, ARM_RADIAL_EXT, ARM_AXIAL, ARM_RADIAL_INT)

TLI_L0_T = "L0, t -> n"
TLI_T_N = "t, n -> L0"
TOR_LENGTH_INPUTS = (TLI_L0_T, TLI_T_N)

TAI_P1_PH = "%s1, %sh -> %s8" % (PHI, PHI, PHI)
TAI_P8_PH = "%s8, %sh -> %s1" % (PHI, PHI, PHI)
TAI_P1_P8 = "%s1, %s8 -> %sh" % (PHI, PHI, PHI)
TOR_ASSEMBLY_INPUTS = (TAI_P1_PH, TAI_P8_PH, TAI_P1_P8)

SW_NONE = "Not Specified"
SW_MIN = "Minimum Angle"
SW_MAX = "Maximum Angle"
SW_RANGE = "Angular Range"
STROKE_DESIGNS = (SW_NONE, SW_MIN, SW_MAX, SW_RANGE)

TOR_CLOSE = 1.05        # L0 = (1.05 n + 1) d: the close-wound pitch
TOR_K = 3660.0          # phi = 3660 M 1000 (pi D n + R1/3 + R2/3)/(pi E d^4)
TOR_N_MIN = 1.5         # "at least one and a half coils"
TOR_X = {True: 16.0, False: 10.0}    # 4 <= D/d <= X: close, loose
TOR_PHI1 = 2.0          # design type 4: phi1 "equaling about 2 deg"
TOR_WIRE = 3.2          # l = 3.2 D n + l_R
# A bent arm runs this many wire diameters straight out of the coil
# before its bend: the bend is then a bend of its own, not a kink in the
# coil's last turn. The page leaves the shape of the arms to the model.
ARM_LEAD = 0.5


def tor_factor(method, i):
    """Stress concentration factor of a wire bent to index i - i = D/d
    in the coils, i = 2 r/d + 1 at an arm's bend of inside radius r.

    Wahl:           (4 i^2 - i - 1)/(4 i (i - 1))   (the page's K_f)
    DIN EN 13906-3: (i + 0.07)/(i - 0.75)
    None:           1
    """
    if i <= 1.0:
        return float("inf")
    if method == CORR_NONE:
        return 1.0
    if method == CORR_DIN:
        return (i + 0.07) / (i - 0.75)
    return (4.0 * i * i - i - 1.0) / (4.0 * i * (i - 1.0))


def bend_index(r, d):
    """i = 2 r/d + 1 of a bend of inside radius r: twice its centreline
    radius r + d/2 over the wire."""
    return 2.0 * r / d + 1.0


def tor_rate(E, d, D, n, R1, R2):
    """k_phi [Nm/deg] = M/phi by the page's
    phi = 3660 M 1000 (pi D n + R1/3 + R2/3)/(pi E d^4): the coil's wire
    bent by M along its length pi D n, and each arm a cantilever under
    the force M/R at R, which turns it as R/3 more wire would."""
    return math.pi * E * d ** 4 / (TOR_K * 1000.0 * (
        math.pi * D * n + (R1 + R2) / 3.0))


def tor_coils(E, d, D, M, phi, R1, R2):
    """n = (pi phi E d^4 - 1220 M (R1 + R2) 1000)/(3660 pi D M 1000): the
    page's coil count that turns phi under M."""
    return (math.pi * phi * E * d ** 4 - TOR_K / 3.0 * M * (R1 + R2)
            * 1000.0) / (TOR_K * math.pi * D * M * 1000.0)


def tor_stress(M, K, d):
    """sigma = 32 M K 1000/(pi d^3) [MPa], M in Nm."""
    return 32.0 * M * K * 1000.0 / (math.pi * d ** 3)


def tor_pitch(m, d):
    """The pitch of the free coil: 1.05 d close-wound, else as typed."""
    return TOR_CLOSE * d if m.get("close", True) else float(m.get("t", 0))


# --------------------------------------------------------------- arms
def arm_bent(kind):
    return kind != ARM_TANGENTIAL


def arm_rho(kind, r, d):
    """Centreline radius of an arm's bend, r + d/2 - the page's bend
    index i = 2 r/d + 1 is twice it over d. A tangential arm has none."""
    return r + 0.5 * d if arm_bent(kind) else 0.0


def arm_leg(kind, Lr, r, D, d):
    """Length of an arm's straight leg after its bend (a tangential arm:
    the whole arm), from the free spring of mean diameter D, or a
    message when the arm cannot be made."""
    if Lr <= 0:
        return "its length %.4g mm is not a length" % Lr
    if kind == ARM_TANGENTIAL:
        return Lr
    if r <= 0:
        return ("its bending radius %.4g mm leaves the wire no room to "
                "bend" % r)
    rho = arm_rho(kind, r, d)
    if kind == ARM_RADIAL_EXT:
        s = Lr - 0.5 * D - rho
        if s < -1e-9:
            return ("its length %.4g mm does not reach past its bend, which "
                    "ends %.4g mm out (D/2 + r + d/2)" % (Lr, 0.5 * D + rho))
        return max(s, 0.0)
    if kind == ARM_RADIAL_INT:
        top = 0.5 * D - rho
        if top <= 0:
            return ("its bend (r + d/2 = %.4g mm) does not fit inside the "
                    "coil's mean radius %.4g mm" % (rho, 0.5 * D))
        s = top - Lr
        if s < -1e-9:
            return ("its length %.4g mm is more than the %.4g mm (D/2 - r - "
                    "d/2) an inward arm leaves inside its bend"
                    % (Lr, top))
        return max(s, 0.0)
    s = Lr - r                                  # axial
    if s < -1e-9:
        return ("its length %.4g mm is shorter than its bending radius "
                "%.4g mm: it would not stand out past the coil" % (Lr, r))
    return max(s, 0.0)


def arm_span(kind, Lr, r, D, d):
    """(lo, hi): where along the arm - from the foot of the perpendicular
    from the axis - its straight part runs, so where a force square to it
    can act; for an axial arm the reach of a force on its wire, at the
    radius the leg stands at give or take d/2. A message when the arm
    cannot be made."""
    s = arm_leg(kind, Lr, r, D, d)
    if isinstance(s, str):
        return s
    rho = arm_rho(kind, r, d)
    if kind == ARM_TANGENTIAL:
        return 0.0, Lr
    if kind == ARM_RADIAL_EXT:
        return 0.5 * D + rho, Lr
    if kind == ARM_RADIAL_INT:
        return Lr, 0.5 * D - rho
    Rl = math.hypot(0.5 * D, ARM_LEAD * d + rho)
    return Rl - 0.5 * d, Rl + 0.5 * d


def arm_local(kind, Lr, r, D, d, ds=None):
    """An arm's centreline in its root's frame - (u, t, h): u along the
    coil radius at the root, t the way the wire leaves the coil, h along
    the axis away from the coil - from the root (0, 0, 0) to its end. The
    arm is the free spring's (mean diameter D): a loaded coil changes its
    diameter, not its arms. Straight stretches get three points, bends a
    point every ds (and 15 deg at least). A message when it cannot be
    made."""
    s = arm_leg(kind, Lr, r, D, d)
    if isinstance(s, str):
        return s
    if kind == ARM_TANGENTIAL:
        return [(0.0, 0.0, 0.0), (0.0, 0.5 * Lr, 0.0), (0.0, Lr, 0.0)]
    rho = arm_rho(kind, r, d)
    e = ARM_LEAD * d
    ds = 0.25 * d if ds is None else ds
    k = max(6, int(math.ceil(0.5 * math.pi * rho / ds)))
    pts = [(0.0, 0.0, 0.0), (0.0, 0.5 * e, 0.0), (0.0, e, 0.0)]
    sg = -1.0 if kind == ARM_RADIAL_INT else 1.0
    for i in range(1, k + 1):
        a = 0.5 * math.pi * i / k
        c_, s_ = rho * (1.0 - math.cos(a)), e + rho * math.sin(a)
        if kind == ARM_AXIAL:
            pts.append((0.0, s_, c_))
        else:
            pts.append((sg * c_, s_, 0.0))
    if s > 0.01 * d:
        u, t, h = pts[-1]
        for f in (0.5, 1.0):
            if kind == ARM_AXIAL:
                pts.append((u, t, h + f * s))
            else:
                pts.append((u + sg * f * s, t, h))
    return pts


def arm_wire(kind, Lr, r, D, d):
    """The page's l_R of one arm, with R the distance from the axis to
    the arm's end: a straight torsion arm sqrt(R^2 - (D/2)^2) + 2 d - the
    arm itself, Lr, and 2 d - and a hook arm R - D1/2 + 2 d. The page has
    no formula for an inward or an axial arm; the same reading gives
    D2/2 - R + 2 d and Lr + 2 d."""
    if kind == ARM_TANGENTIAL:
        R = math.hypot(Lr, 0.5 * D)
        return math.sqrt(max(R * R - 0.25 * D * D, 0.0)) + 2.0 * d
    if kind == ARM_AXIAL:
        return Lr + 2.0 * d
    R = math.hypot(Lr, ARM_LEAD * d + arm_rho(kind, r, d))
    if kind == ARM_RADIAL_INT:
        return 0.5 * (D - d) - R + 2.0 * d
    return R - 0.5 * (D + d) + 2.0 * d


def arm_length(kind, Lr, r, D, d):
    """The true centreline length of an arm as arm_local draws it."""
    s = arm_leg(kind, Lr, r, D, d)
    if isinstance(s, str):
        return None
    if kind == ARM_TANGENTIAL:
        return Lr
    return ARM_LEAD * d + 0.5 * math.pi * arm_rho(kind, r, d) + s


def tor_arms(m):
    """((kind, Lr, r), (kind, Lr, r)) of the start (working) and end
    (support) arms."""
    return ((m.get("arm1", ARM_TANGENTIAL), float(m.get("Lr1", 0.0)),
             float(m.get("r1", 0.0))),
            (m.get("arm2", ARM_TANGENTIAL), float(m.get("Lr2", 0.0)),
             float(m.get("r2", 0.0))))


def tor_free_angle(n, coils=True):
    """alpha0, the angle between the arms of the free spring [deg],
    measured about the axis between the points where they leave the
    coil: from the working (start) arm round to the support (end) arm the
    way the load turns the working arm - the angle the load closes. The
    coil's ends are 360 n deg apart, and a load that turns the working
    arm by phi turns them phi further apart or nearer, so the angle there
    is alpha0 - phi exactly, whatever the shape of the arms - the coil's
    shrinking as it winds up moves the arms' ends a little more, and does
    not turn them."""
    return (-360.0 * n * (1.0 if coils else -1.0)) % 360.0


def tor_loaded(d, D, n, L0, close, phi, coils=True):
    """(Dk, nk, Lk): the coil turned by phi deg. The wire keeps its
    length, so D n = Dk nk with nk = n + phi/360 wound up (n - phi/360
    unwound); a close-wound coil gains (or loses) d phi/360 of length -
    the page's L_Z8 = L_Z + d phi8/360 - and a loose one keeps its own. A
    message when the coil would unwind completely."""
    x = phi / 360.0
    nk = n + x if coils else n - x
    if nk <= 1e-9:
        return ("the coil would unwind completely: %.4g deg is more than "
                "its %.4g turns" % (phi, n))
    Lk = L0
    if close:
        Lk = L0 + (d * x if coils else -d * x)
    return D * n / nk, nk, Lk


# ----------------------------------------------------------- calculation
def tor_defaults():
    mat = material(MAT_PATENTED)
    return {
        "kind": "torsion",
        # Design tab
        "installed": TINST_WORK, "acustom": 90.0, "coil": COIL_RIGHT,
        "d": 2.0, "dia_in": DIA_MEAN, "Dval": 20.0,
        "arm1": ARM_TANGENTIAL, "Lr1": 35.0, "r1": 2.0,
        "arm2": ARM_TANGENTIAL, "Lr2": 30.0, "r2": 2.0,
        "len_in": TLI_T_N, "L0": 13.025, "close": True, "t": 6.0,
        "n": 5.25,
        # Calculation tab
        "calc": CALC_CHECK, "load_dir": LOAD_COILS,
        "design_type": DT_T_ASSY, "corr": CORR_WAHL,
        "loads_in": LD_MOMENTS, "F1": 8.0, "F8": 20.0, "M1": 0.24,
        "M8": 0.6, "R1": 30.0, "R2": 25.0,
        "mount": False, "rod": 15.0, "hous": 26.0, "hous_L": 25.0,
        "round": 0.25,
        "mat": MAT_PATENTED, "mat_db": True, "su": mat["su"],
        "sA": mat["sA_f"] * mat["su"], "E": mat["E"], "G": mat["G"],
        "rho": mat["rho"], "us": 0.9,
        "assy_in": TAI_P1_P8, "p1": 30.0, "p8": 75.0, "ph": 45.0,
        # More
        "stroke_design": SW_NONE, "phmin": 30.0, "phmax": 60.0,
        "phreq": 45.0,
        "dia_design": DD_NONE, "D2min": 15.0, "D1max": 26.0, "Dreq": 20.0,
    }


def tor_dims(m):
    """(d, D, n, L0, t) of the Design tab, or a message: the Spring Length
    inputs give n from L0 and the pitch, or L0 from the pitch and n."""
    d = float(m.get("d", 0.0))
    if d <= 0:
        return "The wire diameter d must be positive."
    D = mean_diameter(m.get("dia_in", DIA_MEAN), float(m.get("Dval", 0)), d)
    if D <= d:
        return ("The mean diameter %.4g mm is not larger than the wire "
                "%.4g mm: there is no coil." % (D, d))
    t = tor_pitch(m, d)
    if t <= 0:
        return "The coil pitch t must be positive."
    if t < d - 1e-9:
        return ("The coil pitch t = %.4g mm is under the wire d = %.4g mm: "
                "the coils would overlap." % (t, d))
    if m.get("len_in", TLI_T_N) == TLI_L0_T:
        L0 = float(m.get("L0", 0.0))
        n = (L0 - d) / t
    else:
        n = float(m.get("n", 0.0))
        L0 = t * n + d
    if n <= 0:
        return ("The spring has no active coils (n = %.4g): the loose spring "
                "length L0 has to be longer than the wire." % n)
    return d, D, n, L0, t


def tor_loads(m):
    """(M1, M8, F1, F8) of the Loads group - "Calculate the Moments" takes
    the forces and gives the moments, M = F R1/1000 [Nm]; "Calculate the
    Forces" the other way - or a message."""
    R1 = float(m.get("R1", 0.0))
    if R1 <= 0:
        return "The arm of the working force R1 must be positive."
    if m.get("loads_in", LD_MOMENTS) == LD_FORCES:
        M1 = float(m.get("M1", 0.0))
        M8 = float(m.get("M8", 0.0))
        return M1, M8, M1 * 1000.0 / R1, M8 * 1000.0 / R1
    F1 = float(m.get("F1", 0.0))
    F8 = float(m.get("F8", 0.0))
    return F1 * R1 / 1000.0, F8 * R1 / 1000.0, F1, F8


def tor_assembly(m):
    """(phi1, phi8, phih) of the Assembly Dimensions inputs, or a
    message."""
    ai = m.get("assy_in", TAI_P1_P8)
    p1 = float(m.get("p1", 0.0))
    p8 = float(m.get("p8", 0.0))
    ph = float(m.get("ph", 0.0))
    if ai == TAI_P1_PH:
        p8 = p1 + ph
    elif ai == TAI_P8_PH:
        p1 = p8 - ph
    else:
        ph = p8 - p1
    if ph <= 0:
        return ("The working stroke %sh = %s8 - %s1 = %.4g deg must be "
                "positive: the fully loaded arm is turned the further."
                % (PHI, PHI, PHI, ph))
    if p1 < 0:
        return ("The pre loaded deflection %s1 = %.4g deg cannot be "
                "negative." % (PHI, p1))
    return p1, p8, ph


def _arm_check(m, which, D, d, R):
    """(ok, text) for one arm: it can be made and the force acts on it."""
    kind, Lr, r = tor_arms(m)[which]
    name = ("start (working) arm", "end (support) arm")[which]
    sym = "R%d" % (which + 1)
    sp = arm_span(kind, Lr, r, D, d)
    if isinstance(sp, str):
        return False, "The %s (%s) cannot be made: %s." % (name,
                                                           kind.lower(), sp)
    lo, hi = sp
    if lo - 1e-9 <= R <= hi + 1e-9:
        return True, ("The %s's force acts on it: %s = %.4g mm lies within "
                      "%.4g ... %.4g mm." % (name, sym, R, lo, hi))
    if kind == ARM_AXIAL:
        return False, ("The %s is axial: a force on it acts where it stands, "
                       "%.4g ... %.4g mm from the axis, not at %s = %.4g mm."
                       % (name, lo, hi, sym, R))
    return False, ("The %s's force would act off it: %s = %.4g mm is outside "
                   "the %.4g ... %.4g mm its straight part runs over."
                   % (name, sym, R, lo, hi))


def tor_state(m, d, D, n, L0, t, M1, M8):
    """Every output of the page's "Calculation of spring output
    parameters" for one spring and its two torques, with the checks.
    Returns (rows, checks) or a message when the spring cannot carry
    the load at all (it would unwind completely)."""
    E = float(m["E"])
    sA = float(m["sA"])
    us = float(m["us"])
    rho = float(m["rho"])
    R1 = float(m.get("R1", 0.0))
    R2 = float(m.get("R2", 0.0))
    meth = m.get("corr", CORR_WAHL)
    coils = m.get("load_dir", LOAD_COILS) == LOAD_COILS
    close = bool(m.get("close", True))
    arms = tor_arms(m)
    c = D / d
    Kf = tor_factor(meth, c)
    kphi = tor_rate(E, d, D, n, R1, R2)
    p1, p8 = M1 / kphi, M8 / kphi
    s1, s8 = tor_stress(M1, Kf, d), tor_stress(M8, Kf, d)
    got = tor_loaded(d, D, n, L0, close, p8, coils)
    if isinstance(got, str):
        return "The spring cannot carry M8 = %.4g Nm: %s." % (M8, got)
    D8, n8, L8 = got
    rows = {"d": d, "D": D, "n": n, "L0": L0, "t": t, "c": c,
            "D1": D + d, "D2": D - d, "M1": M1, "M8": M8,
            "F1": M1 * 1000.0 / R1, "F8": M8 * 1000.0 / R1,
            "R1": R1, "R2": R2,
            "phi1": p1, "phi8": p8, "phih": p8 - p1,
            "s1": s1, "s8": s8, "Kf": Kf, "kphi": kphi,
            "L8": L8, "D28": D8 - d, "D18": D8 + d,
            "phimax": p8 * sA / s8 if s8 > 0 else float("inf"),
            "W8": math.pi * p8 * M8 / 360.0}
    if not close:
        rows["a"] = t - d
    bent = [r for kind, Lr, r in arms if arm_bent(kind)]
    if bent:
        rb = min(bent)
        if rb > 0:
            Kr = tor_factor(meth, bend_index(rb, d))
            rows.update({"Kr": Kr, "rb": rb, "s1r": tor_stress(M1, Kr, d),
                         "s8r": tor_stress(M8, Kr, d)})
    lR = sum(arm_wire(kind, Lr, r, D, d) for kind, Lr, r in arms)
    rows["l"] = TOR_WIRE * D * n + lR
    rows["m"] = wire_mass(rows["l"], d, rho)
    a0 = tor_free_angle(n, coils)
    rows["alpha0"] = a0
    rows["alpha1"] = (a0 - p1) % 360.0
    rows["alpha8"] = (a0 - p8) % 360.0
    if rows["phimax"] != float("inf"):
        rows["alpha9"] = (a0 - rows["phimax"]) % 360.0
    checks = {}
    lim = us * sA
    if "s8r" in rows:
        ok = s8 <= lim + 1e-9 and rows["s8r"] <= lim + 1e-9 and \
            rows["Kr"] != float("inf")
        txt = ("Max. load stress in the coils %s8 = %.4g MPa and at the arm "
               "bend %s8r = %.4g MPa %s u_s %sA = %.4g MPa."
               % ("\u03c3", s8, "\u03c3", rows["s8r"],
                  "<=" if ok else "exceed", "\u03c3", lim))
    else:
        ok = s8 <= lim + 1e-9
        txt = ("Max. load stress %s8 = %.4g MPa %s u_s %sA = %.4g MPa."
               % ("\u03c3", s8, "<=" if ok else ">", "\u03c3", lim))
    checks["strength"] = (ok, txt)
    checks["start arm"] = _arm_check(m, 0, D, d, R1)
    checks["end arm"] = _arm_check(m, 1, D, d, R2)
    if m.get("mount"):
        rod = float(m.get("rod", 0.0))
        hous = float(m.get("hous", 0.0))
        hl = float(m.get("hous_L", 0.0))
        di = min(D - d, rows["D28"])
        do = max(D + d, rows["D18"])
        lz = max(L0, L8)
        bad = []
        if di <= rod:
            bad.append("the inside diameter falls to %.4g mm on a rod of "
                       "%.4g mm" % (di, rod))
        if do >= hous:
            bad.append("the outside diameter grows to %.4g mm in a housing "
                       "of %.4g mm" % (do, hous))
        if lz > hl + 1e-9:
            bad.append("the coiled part is %.4g mm long in a housing %.4g mm "
                       "long" % (lz, hl))
        checks["mounting"] = (not bad, "Spring mounting: " + (
            "; ".join(bad) if bad else
            "the inside diameter stays over the rod (%.4g > %.4g mm), the "
            "outside one inside the housing (%.4g < %.4g mm) and the coiled "
            "part within its length (%.4g <= %.4g mm)"
            % (di, rod, do, hous, lz, hl)) + ".")
    return rows, checks


def tor_warnings(m, rows):
    """The page's recommended geometry, reported rather than enforced on a
    spring that is checked: it is the design's rule, not a failure."""
    out = []
    close = bool(m.get("close", True))
    X = TOR_X[close]
    c, D, d = rows["c"], rows["D"], rows["d"]
    L0, t, n = rows["L0"], rows["t"], rows["n"]
    if c < 4 or c > X:
        out.append("Spring index c = D/d = %.4g is outside the recommended "
                   "4 ... %g for %s coils." % (c, X, "close-wound" if close
                                              else "loose-wound"))
    if n < TOR_N_MIN:
        out.append("Active coils n = %.4g: a torsion spring has at least one "
                   "and a half." % n)
    if L0 > 10 * D:
        out.append("The coiled part L0 = %.4g mm is longer than the "
                   "recommended 10 D = %.4g mm." % (L0, 10 * D))
    if L0 > SA_MIN_INCH:
        out.append("The coiled part L0 = %.4g mm is over the 31.5 in (800.1 "
                   "mm) the page sets." % L0)
    if not close:
        if t < 1.2 * d or t >= D:
            out.append("Pitch t = %.4g mm is outside 1.2 d ... D = %.4g ... "
                       "%.4g mm." % (t, 1.2 * d, D))
        elif t < 0.3 * D or t > 0.5 * D:
            out.append("Pitch t = %.4g mm is outside the recommended 0.3 D "
                       "... 0.5 D = %.4g ... %.4g mm of a loose-wound spring."
                       % (t, 0.3 * D, 0.5 * D))
    for i, (kind, Lr, r) in enumerate(tor_arms(m)):
        if arm_bent(kind) and r < d - 1e-9:
            out.append("The %s arm's bending radius r%d = %.4g mm is under "
                       "the wire: the page designs r >= d."
                       % (("start", "end")[i], i + 1, r))
    return out


def tor_bend_radius(meth, d, M8, lim):
    """The least inside bending radius r >= d (the page's design
    condition) at which a bend under M8 stays within lim, to 0.01 mm up;
    None when none does."""
    if M8 <= 0:
        return d
    kmax = lim * math.pi * d ** 3 / (32.0 * M8 * 1000.0)
    if tor_factor(meth, bend_index(d, d)) <= kmax:
        return d
    if kmax <= 1.0:
        return None
    lo, hi = bend_index(d, d), 3.0
    while tor_factor(meth, hi) > kmax:
        hi *= 2.0
        if hi > 1e7:
            return None
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if tor_factor(meth, mid) > kmax:
            lo = mid
        else:
            hi = mid
    r = 0.5 * (hi - 1.0) * d
    r = math.ceil(r * 100.0 - 1e-6) / 100.0
    while tor_factor(meth, bend_index(r, d)) > kmax:
        r += 0.01
    return max(r, d)


def _tor_c_min(meth, kmax):
    """The least spring index whose stress factor stays within kmax (the
    factor falls as the index grows); None when none does."""
    if meth == CORR_NONE:
        return 1.0 if kmax >= 1.0 else None
    if kmax <= 1.0:
        return None
    lo, hi = 1.0, 2.0
    while tor_factor(meth, hi) > kmax:
        lo, hi = hi, hi * 2.0
        if hi > 1e7:
            return None
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if tor_factor(meth, mid) > kmax:
            lo = mid
        else:
            hi = mid
    return hi


def _tor_try(m, d, D, n, t, M1, M8, r_b):
    """All the design conditions for one candidate, with the bent arms at
    the designed radius r_b. Returns (rows, the arms' radii) or None."""
    close = bool(m.get("close", True))
    X = TOR_X[close]
    c = D / d
    if c < 4.0 - 1e-9 or c > X + 1e-9 or n < TOR_N_MIN - 1e-9:
        return None
    L0 = t * n + d
    if L0 > 10.0 * D + 1e-9 or L0 > SA_MIN_INCH + 1e-9:
        return None
    if not close and (t < 1.2 * d - 1e-9 or t >= D or
                      t < 0.3 * D - 1e-9 or t > 0.5 * D + 1e-9):
        return None
    mm = dict(m)
    radii = {}
    for i, (kind, Lr, r) in enumerate(tor_arms(m)):
        if arm_bent(kind):
            radii["r%d" % (i + 1)] = r_b
    mm.update(radii)
    got = tor_state(mm, d, D, n, L0, t, M1, M8)
    if isinstance(got, str):
        return None
    rows, checks = got
    if not all(ok for ok, _ in checks.values()):
        return None
    return rows, radii


def _tor_rec(rows, radii):
    rec = {k: rows[k] for k in ("d", "D", "n", "L0", "t", "M1", "M8",
                                "phi1", "phi8", "phih")}
    rec.update(radii)
    return rec


def _tor_pitch_for(m, d, D):
    """The free pitch a design gives a coil of D: 1.05 d close-wound, and
    a loose one the least the page allows - 0.3 D, and 1.2 d at least.
    The pitch is none of the design types' inputs, and taking it from
    the field would let each design start from the last one's; the
    least keeps the coiled part short."""
    if m.get("close", True):
        return TOR_CLOSE * d
    return max(0.3 * D, 1.2 * d)


def tor_design(m):
    """The four design procedures of "Spring Design Calculation".

    Returns the designed spring as {'d', 'D', 'n', 'L0', 't', 'M1', 'M8',
    'phi1', 'phi8', 'phih', 'r1'/'r2' of its bent arms}, or a message
    saying why nothing passes. Wires are walked from the smallest up and
    coils from the fewest up, so the spring found has the least wire and
    the least coils - the page's own rule - unless a range option asks
    for the nearest value instead; the bent arms get the least bending
    radius r >= d their bend stress allows."""
    dt = m.get("design_type", DT_T_ASSY)
    step = float(m.get("round", 0.25)) or 0.25
    E = float(m["E"])
    lim = float(m["us"]) * float(m["sA"])
    meth = m.get("corr", CORR_WAHL)
    R1 = float(m.get("R1", 0.0))
    R2 = float(m.get("R2", 0.0))
    lo = tor_loads(m)
    if isinstance(lo, str):
        return lo
    M1, M8 = lo[0], lo[1]
    if M8 <= 0:
        return "The maximum load (F8, M8) must be positive."
    found = []

    def radius(d):
        return tor_bend_radius(meth, d, M8, lim)

    if dt in (DT_T_ASSY, DT_T_STROKE):
        if dt == DT_T_ASSY:
            asm = tor_assembly(m)
            if isinstance(asm, str):
                return asm
            p1, p8, ph = asm
            if p8 <= 0:
                return "The fully loaded deflection %s8 must be positive." \
                    % PHI
            # the page's minimum load for the maximum one and the angles
            M1 = M8 * p1 / p8
        else:
            if M1 < 0 or M1 >= M8:
                return ("The working loads must satisfy 0 <= M1 < M8 (M1 = "
                        "%.4g, M8 = %.4g Nm)." % (M1, M8))
            ph = float(m.get("ph", 0.0))
            if ph <= 0:
                return "The working stroke %sh must be positive." % PHI
            p8 = M8 * ph / (M8 - M1)
        kreq = M8 / p8
        dd = m.get("dia_design", DD_NONE)
        want = float(m.get("Dreq", 0.0))
        X = TOR_X[bool(m.get("close", True))]
        for d in wire_series():
            r_b = radius(d)
            cmin = _tor_c_min(meth, lim * math.pi * d ** 3 /
                              (32.0 * M8 * 1000.0))
            if r_b is None or cmin is None:
                continue
            cmin = max(4.0, cmin)
            # the rate asks for D n = Q: D falls as the coils are added,
            # from X d down to the least index the stress allows
            Q = (math.pi * E * d ** 4 / (TOR_K * 1000.0 * kreq)
                 - (R1 + R2) / 3.0) / math.pi
            if Q < cmin * d * TOR_N_MIN - 1e-9:
                continue
            n0 = round_coils(max(TOR_N_MIN, Q / (X * d)), step)
            cands = []
            for j in range(100000):
                n = n0 + j * step
                D = Q / n
                t = _tor_pitch_for(m, d, D)
                if D < cmin * d - 1e-9 or \
                        t * n + d > min(10.0 * D, SA_MIN_INCH) + 1e-9:
                    break
                got = _tor_try(m, d, D, n, t, M1, M8, r_b)
                if got and dd == DD_MIN and D - d < float(m["D2min"]):
                    got = None
                if got and dd == DD_MAX and D + d > float(m["D1max"]):
                    got = None
                if got:
                    cands.append(_tor_rec(*got))
                    if dd != DD_RANGE:
                        break
            if _settle(cands, found, dd == DD_RANGE, "D", want):
                break
        if not found:
            return ("No spring of the wire series (%.4g ... %.4g mm) turns "
                    "%.4g deg under M8 = %.4g Nm within the design conditions"
                    "%s." % (WIRE_MIN, WIRE_MAX, p8, M8,
                             "" if dd == DD_NONE else
                             " and the spring diameter asked for"))
        return _best(found, dd == DD_RANGE, "D", want)

    if dt == DT_T_D and (M1 < 0 or M1 >= M8):
        return ("The working loads must satisfy 0 <= M1 < M8 (M1 = %.4g, M8 "
                "= %.4g Nm)." % (M1, M8))
    ph_req = float(m.get("ph", 0.0))
    if dt == DT_T_F8 and ph_req <= 0:
        return "The working stroke %s*h must be positive." % PHI
    dia_in = m.get("dia_in", DIA_MEAN)
    sw = m.get("stroke_design", SW_NONE)
    want = float(m.get("phreq", 0.0))
    for d in wire_series():
        D = mean_diameter(dia_in, float(m.get("Dval", 0.0)), d)
        if D <= d:
            continue
        c = D / d
        if c < 4.0 - 1e-9 or c > TOR_X[bool(m.get("close", True))] + 1e-9:
            continue
        if tor_stress(M8, tor_factor(meth, c), d) > lim + 1e-9:
            continue
        r_b = radius(d)
        if r_b is None:
            continue
        t = _tor_pitch_for(m, d, D)
        if dt == DT_T_F8:
            # the least phi8 with phi1 about 2 deg: the least coils that
            # turn phi*h + 2 deg or more
            ne = tor_coils(E, d, D, M8, ph_req + TOR_PHI1, R1, R2)
            n = round_coils(max(ne, TOR_N_MIN), step)
            k = tor_rate(E, d, D, n, R1, R2)
            p8 = M8 / k
            got = _tor_try(m, d, D, n, t, M8 * (p8 - ph_req) / p8, M8, r_b)
            if got:
                found.append(_tor_rec(*got))
                break
            continue
        n0 = round_coils(TOR_N_MIN, step)
        cands = []
        for j in range(100000):
            n = n0 + j * step
            if t * n + d > min(10.0 * D, SA_MIN_INCH) + 1e-9:
                break
            k = tor_rate(E, d, D, n, R1, R2)
            ph = (M8 - M1) / k
            if sw == SW_MAX and ph > float(m["phmax"]) + 1e-9:
                break                       # the stroke grows with n
            if sw == SW_MIN and ph < float(m["phmin"]) - 1e-9:
                continue
            got = _tor_try(m, d, D, n, t, M1, M8, r_b)
            if got:
                cands.append(_tor_rec(*got))
                if sw != SW_RANGE:
                    break
        if _settle(cands, found, sw == SW_RANGE, "phih", want):
            break
    if not found:
        D = mean_diameter(dia_in, float(m.get("Dval", 0.0)),
                          float(m.get("d", 1.0)))
        return ("No spring of the wire series carries M8 = %.4g Nm on a coil "
                "of D = %.4g mm within the design conditions%s."
                % (M8, D, "" if (dt == DT_T_F8 or sw == SW_NONE) else
                   " and the working stroke asked for"))
    return _best(found, dt == DT_T_D and sw == SW_RANGE, "phih", want)


TOR_ROWS = (
    ("s1", "Min. Load Bending Stress of the Spring Material", "\u03c31",
     "MPa"),
    ("s8", "Max. Load Bending Stress of the Spring Material", "\u03c38",
     "MPa"),
    ("L8", "Length of Max. Load Coiled Part", "L8", "mm"),
    ("D28", "Spring Max. Load Inside Diameter", "D28", "mm"),
    ("Kf", "Stress Concentration Factor", "kf", "-"),
    ("kphi", "Spring Rate", "k\u03c6", "Nm/\u00b0"),
    ("phimax", "Limit Test Angle Deflection of Working Arm", "\u03c6max",
     "\u00b0"),
    ("W8", "Deformation Energy", "W8", "J"),
    ("l", "Wire Length", "l", "mm"),
    ("m", "Spring Mass", "m", "kg"),
)
TOR_EXTRA = (
    ("s1r", "Min. Load Bending Stress at the Arm Bend", "\u03c31r", "MPa"),
    ("s8r", "Max. Load Bending Stress at the Arm Bend", "\u03c38r", "MPa"),
    ("Kr", "Stress Concentration Factor at the Arm Bend", "kf r", "-"),
    ("D18", "Spring Max. Load Outside Diameter", "D18", "mm"),
    ("a", "Space between Coils of Free Spring", "a", "mm"),
    ("alpha1", "Angle between Arms, Min. Load", "\u03b11", "\u00b0"),
    ("alpha8", "Angle between Arms, Max. Load", "\u03b18", "\u00b0"),
    ("alpha9", "Angle between Arms, Limit Test", "\u03b19", "\u00b0"),
)
TOR_DESIGN_ROWS = (
    ("alpha0", "Angle between Arms for the Free State", "\u03b10",
     "\u00b0"),
    ("c", "Spring Index", "c", "-"),
    ("D", "Mean Spring Diameter", "D", "mm"),
    ("D1", "Outside Spring Diameter", "D1", "mm"),
    ("D2", "Inside Spring Diameter", "D2", "mm"),
)
_TOR_RED = {"strength": ("F8", "M8", "us"),
            "start arm": ("R1", "Lr1", "r1"),
            "end arm": ("R2", "Lr2", "r2"),
            "mounting": ("rod", "hous", "hous_L")}


def tor_calculate(m):
    """Run the calculation the Calculation tab asks for.

    r = {'ok', 'fatal', 'msgs', 'rows', 'checks', 'apply', 'red'} as
    comp_calculate returns it."""
    m = sync_material(dict(m))
    calc = m.get("calc", CALC_CHECK)
    msgs = []
    apply = {}
    red = set()

    def fatal(txt, keys):
        return {"ok": False, "fatal": True, "msgs": [txt], "rows": {},
                "checks": {}, "apply": {}, "red": set(keys)}
    if float(m.get("E", 0)) <= 0 or float(m.get("rho", 0)) <= 0:
        return fatal("The material needs a positive modulus of elasticity E "
                     "and density.", ("E", "rho"))
    if float(m.get("sA", 0)) <= 0 or float(m.get("us", 0)) <= 0:
        return fatal("The allowable bending stress %sA and the utilization "
                     "factor u_s must be positive." % "\u03c3", ("sA", "us"))
    if float(m.get("R1", 0)) <= 0 or float(m.get("R2", 0)) <= 0:
        return fatal("The arms of the working and the support force, R1 and "
                     "R2, must be positive.", ("R1", "R2"))
    loads_key = ("M1", "M8") if m.get("loads_in") == LD_FORCES else \
        ("F1", "F8")
    if calc == TOR_DESIGN:
        des = tor_design(m)
        if isinstance(des, str):
            return fatal(des, (loads_key[1],))
        d, D, n, L0, t = des["d"], des["D"], des["n"], des["L0"], des["t"]
        M1, M8 = des["M1"], des["M8"]
        radii = {k: des[k] for k in ("r1", "r2") if k in des}
        m.update(radii)
        m["t"] = t
        apply.update(radii)
        apply.update({"d": d, "n": n, "L0": L0,
                      "Dval": shown_diameter(m.get("dia_in", DIA_MEAN),
                                             D, d)})
        if not m.get("close", True):
            apply["t"] = t
        msgs.append("Designed: wire d = %.4g mm, D = %.4g mm, n = %.4g "
                    "active coils, L0 = %.4g mm%s (%s)."
                    % (d, D, n, L0, "".join(
                        ", r%s = %.4g mm" % (k[1], v)
                        for k, v in sorted(radii.items())),
                       m.get("design_type")))
    else:
        dims = tor_dims(m)
        if isinstance(dims, str):
            dd_ = float(m.get("d", 0.0))
            bad = dd_ <= 0 or mean_diameter(
                m.get("dia_in", DIA_MEAN), float(m.get("Dval", 0)),
                dd_) <= dd_
            return fatal(dims, ("d", "Dval") if bad else ("L0", "n", "t"))
        d, D, n, L0, t = dims
        if calc == CALC_FORCES:
            asm = tor_assembly(m)
            if isinstance(asm, str):
                return fatal(asm, ("p1", "p8", "ph"))
            k = tor_rate(float(m["E"]), d, D, n, float(m["R1"]),
                         float(m["R2"]))
            M1, M8 = k * asm[0], k * asm[1]
        else:
            lo = tor_loads(m)
            if isinstance(lo, str):
                return fatal(lo, ("R1",))
            M1, M8 = lo[0], lo[1]
            if M1 < 0 or M8 <= M1:
                return fatal("The working loads must satisfy 0 <= M1 < M8 "
                             "(M1 = %.4g, M8 = %.4g Nm; F1 = %.4g, F8 = %.4g "
                             "N)." % lo, loads_key)
    got = tor_state(m, d, D, n, L0, t, M1, M8)
    if isinstance(got, str):
        return fatal(got, loads_key + ("n",))
    rows, checks = got
    apply.update({"M1": rows["M1"], "M8": rows["M8"], "F1": rows["F1"],
                  "F8": rows["F8"], "p1": rows["phi1"], "p8": rows["phi8"],
                  "ph": rows["phih"]})
    if calc != TOR_DESIGN:
        # a close-wound spring's pitch, 1.05 d, is shown by the panel; the
        # field keeps the loose pitch typed for when it is cleared
        apply.update({"n": n, "L0": L0})
    for name, (ok, txt) in sorted(checks.items()):
        msgs.append(txt)
        if not ok:
            red.update(_TOR_RED[name])
    msgs.extend(tor_warnings(m, rows))
    ok = all(v for v, _ in checks.values())
    msgs.insert(0, "The spring passes the calculation." if ok else
                "The spring does NOT pass: %s."
                % ", ".join(sorted(n_ for n_, (v, _) in checks.items()
                                   if not v)))
    return {"ok": ok, "fatal": False, "msgs": msgs, "rows": rows,
            "checks": checks, "apply": apply, "red": red}


def tor_model_phi(m, r):
    """(phi, alpha): the working arm's deflection [deg] the 3D model is
    built at and the angle between the arms there - the Design tab's
    Model. Min. Load is the pre loaded state (phi1), Working Load the
    fully loaded one (phi8), Max. Load the limit test angle phi_max (the
    bending stress at sigma_A), Custom the angle typed (phi = alpha0 -
    alpha, taken 0 ... 360). None when the state has no value."""
    rows = (r or {}).get("rows") or {}
    a0 = rows.get("alpha0")
    if a0 is None:
        return None
    inst = m.get("installed", TINST_WORK)
    if inst == INST_CUSTOM:
        al = float(m.get("acustom", 0.0)) % 360.0
        return (a0 - al) % 360.0, al
    key = {INST_MIN: "phi1", TINST_WORK: "phi8",
           INST_MAX: "phimax"}.get(inst)
    if key not in rows or rows[key] == float("inf"):
        return None
    return rows[key], (a0 - rows[key]) % 360.0


# --------------------------------------------------------- the 3D wire
def tor_path(d, D, n, L0, close, arms, phi=0.0, coils=True, per_turn=24,
             refuse=True):
    """The wire centreline of a torsion spring turned by phi deg from its
    free state, as (points, info): the axis along z, the coiled part from
    the start plane z = 0 up, its first turn leaving the start (working)
    arm at 0 deg and its last the end (support) arm, the coil right-hand
    (mirror y for a left-hand one). Points run from the start arm's end
    to the end arm's end; the arms are the free spring's and the coil the
    turned one (tor_loaded). A message when it cannot be made - also
    when an arm would run into the coil (refuse=False returns that path
    anyway, for checking the check)."""
    if d <= 0:
        return "the wire diameter %.4g mm is not a wire" % d
    if D <= d:
        return ("the mean diameter %.4g mm is not larger than the wire "
                "%.4g mm: there is no coil" % (D, d))
    if n <= 0:
        return "there are no active coils (n = %.4g)" % n
    got = tor_loaded(d, D, n, L0, close, phi, coils)
    if isinstance(got, str):
        return got
    Dk, nk, Lk = got
    R = 0.5 * Dk
    za, zb = 0.5 * d, Lk - 0.5 * d
    p = (zb - za) / nk
    if p < d - 1e-9:
        return ("its coils would overlap (pitch %.4g mm under the wire %.4g "
                "mm)" % (p, d))

    def body(u0, u1, step):
        k_ = max(1, int(math.ceil(abs(u1 - u0) / step - 1e-9)))
        out = []
        for i in range(k_ + 1):
            u = u0 + (u1 - u0) * i / k_
            th = 2.0 * math.pi * u
            out.append((R * math.cos(th), R * math.sin(th), za + p * u))
        return out
    th = 2.0 * math.pi * nk
    frames = (((R, 0.0, za), (1.0, 0.0, 0.0), (0.0, -1.0, 0.0),
               (0.0, 0.0, -1.0)),
              ((R * math.cos(th), R * math.sin(th), zb),
               (math.cos(th), math.sin(th), 0.0),
               (-math.sin(th), math.cos(th), 0.0), (0.0, 0.0, 1.0)))
    names = ("start", "end")
    locs = []
    fine = []
    for (kind, Lr, r), fr, tag in zip(arms, frames, names):
        loc = arm_local(kind, Lr, r, D, d, math.pi * D / per_turn)
        if isinstance(loc, str):
            return "the %s arm (%s): %s" % (tag, kind.lower(), loc)
        locs.append(_to_global(loc, *fr))
        lf = arm_local(kind, Lr, r, D, d, 0.25 * d)
        # the straight stretches finely too, for the clearance check
        dense = [lf[0]]
        for q in lf[1:]:
            a = dense[-1]
            k_ = max(1, int(math.ceil(math.sqrt(sum(
                (q[j] - a[j]) ** 2 for j in range(3))) / (0.25 * d))))
            dense.extend(tuple(a[j] + (q[j] - a[j]) * i / k_
                               for j in range(3)) for i in range(1, k_ + 1))
        fine.append(_to_global(dense, *fr))
    pts = list(reversed(locs[0][1:])) + body(0.0, nk, 1.0 / per_turn) + \
        locs[1][1:]
    # Does an arm run into the coil? Each is checked finely against its
    # own wire and the turn and a quarter beside it (the whole spring at
    # once when it is that short).
    per = 0.25 * d / (math.pi * Dk)
    stretch = 1.25
    whole = nk <= 2.0 * stretch + 0.5
    if whole:
        whole = list(reversed(fine[0][1:])) + body(0.0, nk, per) + \
            fine[1][1:]
        g = wire_clearance(whole, d)[0]
        clear = [g, g]
    else:
        ends = (list(reversed(fine[0][1:])) + body(0.0, stretch, per),
                body(nk - stretch, nk, per) + fine[1][1:])
        clear = [wire_clearance(e, d)[0] for e in ends]
    if refuse and whole and clear[0] < d * (1.0 - 1e-6):
        return ("on %.4g turns the arms would run into each other or the "
                "coil: %.4g mm between centrelines is under the wire's %.4g "
                "mm" % (nk, clear[0], d))
    for (kind, Lr, r), g, tag in zip(arms, clear, names):
        if refuse and g < d * (1.0 - 1e-6):
            return ("the %s arm (%s, %.4g mm) would run into the coil: %.4g "
                    "mm between centrelines is under the wire's %.4g mm"
                    % (tag, kind.lower(), Lr, g, d))
    zs = [q[2] for q in pts]
    length = nk * math.sqrt((math.pi * Dk) ** 2 + p * p) + sum(
        arm_length(kind, Lr, r, D, d) for kind, Lr, r in arms)
    info = {"pitch": p, "turns": nk, "D": Dk, "L": Lk, "z_min": min(zs),
            "z_max": max(zs), "length": length, "clear": tuple(clear),
            "tips": (locs[0][-1], locs[1][-1]),
            "roots": (locs[0][0], locs[1][0])}
    return pts, info
