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


def _preferred_wire(m, D, F8):
    """The wire the page's formula asks for first:
    d = 2 (F8 D K/(pi tau8))^(1/3) with tau8 = 0.85 tau_A, solved with the
    correction factor taken at its own index, then rounded UP to the
    series (a thinner wire would be stressed past 0.85 tau_A)."""
    tau = 0.85 * float(m["tauA"])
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
