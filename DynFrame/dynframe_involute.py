# -*- coding: utf-8 -*-
"""dynframe_involute - the engine behind the Involute Splines Component
Generator.

Autodesk Inventor's Involute Splines generator (Design tab > Power
Transmission > Involute Splines) designs and checks a splined shaft-hub
joint whose teeth are involutes of 30, 37.5 or 45 degrees. Its help pages
give, and this module follows:

  * the spline types, picked in a Splines Type dialog by standard: ISO
    4156, ANSI B92.2M (ANSI metric), DIN 5480, CSN 01 4952 and GOST 6033
    on the metric side and ANSI B92.1 on the English side;
  * the names, symbols and relations of each standard - pitch and base
    diameters, the major and minor diameters inside and out, the form
    diameter, the space width and the tooth thickness;
  * three strength methods: the ANSI method (ANSI splines only), the
    Common method (the parallel-spline pressure formula) and the Metric
    method of CSN 01 4950 (30-degree metric splines);
  * the Loading Conditions dialog shared with the key and the parallel
    splines, plus the Crowned joint and the factor of tooth side contact
    K_s, and a Loading Conditions - Metric dialog for the CSN method;
  * a Tolerances dialog per standard.

Six things on those pages are wrong, and each is corrected here with its
proof in the function that carries it and checked in validate.py:

  1. CSN 01 4950: the printed minimum length L2 carries the spline length
     L where the allowable pressure p_D belongs - it is the pressure
     formula again and comes out in MPa, not mm (metric_method).
  2. ANSI, hollow shaft: the shear under the roots has D_re cubed in its
     numerator. Torsion of a tube has D_re to the first power; the
     printed form is a force, not a stress, and does not fall back to
     the solid-shaft formula when the bore closes (ansi_method).
  3. ANSI, bursting: the radial-load stress needs the RADIAL wall
     thickness, (D_oi - D_ri) / 2, as the page's own variable list says;
     the formula block drops the /2 and halves the stress.
  4. ANSI, beam loading: 4 T / (D^2 L_f Y K_s) counts the "half the teeth
     carry" allowance twice - once in the 4 and again in K_s. The
     pitch-line shear formula on the same page generalises the same
     allowance correctly as 2 / K_s, and the Lewis equation gives
     2 T / (D^2 L_f Y K_s).
  5. ANSI, every stress: K_m sits in the numerator. The dialog defines
     K_m as 0.6 to 0.8, the share of the theoretical bearing surface that
     really bears; a factor below one in a numerator makes a WORSE
     distribution give a LOWER stress. It belongs in the denominator,
     where the Common method on the same pages has it.
  6. Loading Conditions - Metric: the tooth-side pressure table is
     labelled kg/mm3 (it is kgf/mm2) and its two columns are labelled the
     wrong way round - read as printed, hardened flanks may not slide
     under load and get lower allowables than soft ones. The MPa table on
     the Allowable Pressure page has them the right way round and is the
     one used.

Nothing here imports FreeCAD: geometry comes out as plain point lists, so
validate.py can check it with no CAD kernel.
"""

import math

import dynframe_key as _key
import dynframe_spline as _spl


# --------------------------------------------------------------------------
# The Loading Conditions dialog - the same dialog, and so the same tables,
# as the key and the parallel splines
# --------------------------------------------------------------------------

KA_DRIVES = _key.KA_DRIVES
KA_LOADS = _key.KA_LOADS
KA_TABLE = _key.KA_TABLE
KF_CYCLES = _key.KF_CYCLES
KF_TABLE = _key.KF_TABLE
KF_DIRECTIONS = _key.KF_DIRECTIONS
KW_REVS = _key.KW_REVS
KW_VALUES = _key.KW_VALUES
KM_DEFAULT = _key.KM_DEFAULT
FACTOR_NOTE = _key.FACTOR_NOTE
MATERIALS = _key.MATERIALS
MATERIAL_NOTE = _key.MATERIAL_NOTE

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
resolve_load = _key.resolve_load

LOAD_PS_T = _key.LOAD_PS_T
LOAD_TS_P = _key.LOAD_TS_P
LOAD_PT_N = _key.LOAD_PT_N
LOADS = _key.LOADS

JOINT_FIXED = _key.JOINT_FIXED
JOINT_FLEXIBLE = _key.JOINT_FLEXIBLE
JOINT_CROWNED = "Crowned"
JOINTS = (JOINT_FIXED, JOINT_FLEXIBLE, JOINT_CROWNED)

# Factor of tooth side contact. "At a common and higher mounting accuracy,
# it is assumed that half of the teeth carry the load (K_s = 0.5). For
# splines with higher production inaccuracy, the load is only carried by
# one third of the teeth (K_s = 0.3)." The CSN formulas call it phi.
KS_COMMON = 0.5
KS_LOW = 0.3
KS_CHOICES = (
    (KS_COMMON, "0.5 - common and higher mounting accuracy"),
    (KS_LOW, "0.3 - lower production and assembly accuracy"),
)

# Crown relief A at the tooth ends of a crowned spline. The ANSI page uses
# it (r_2 = F^2 / 8 A) but no dialog on the help pages says where it is
# entered, so the Loading Conditions dialog carries it beside Crowned.
CROWN_A_DEFAULT = 0.05


# --------------------------------------------------------------------------
# Standards and spline types
# --------------------------------------------------------------------------

STD_ISO = "ISO 4156"
STD_ANSI_M = "ANSI B92.2M"
STD_DIN = "DIN 5480"
STD_CSN = "CSN 01 4952"
STD_GOST = "GOST 6033"
STD_ANSI = "ANSI B92.1"
STANDARDS = (STD_ISO, STD_ANSI_M, STD_DIN, STD_CSN, STD_GOST, STD_ANSI)

UNIT_METRIC = "Metric"
UNIT_ENGLISH = "English"

# How a standard sizes its splines.
FAMILY_MODULE = "module"    # module and tooth count, no profile shift
FAMILY_SHIFT = "shift"      # nominal diameter, module, teeth; shift follows
FAMILY_PITCH = "pitch"      # diametral pitch and tooth count (inches)

ROOT_FLAT = "flat root"
ROOT_FILLET = "fillet root"
FIT_SIDE = "side fit"
FIT_MAJOR = "major diameter fit"

STD_FAMILY = {STD_ISO: FAMILY_MODULE, STD_ANSI_M: FAMILY_MODULE,
              STD_DIN: FAMILY_SHIFT, STD_CSN: FAMILY_SHIFT,
              STD_GOST: FAMILY_SHIFT, STD_ANSI: FAMILY_PITCH}
STD_UNIT = {s: (UNIT_ENGLISH if s == STD_ANSI else UNIT_METRIC)
            for s in STANDARDS}


def _deg(a):
    return ("%g" % a)


def _type_name(std, alpha, root, fit=None):
    s = "%s - %s deg %s" % (std, _deg(alpha), root)
    if fit:
        s += " " + fit
    return s


def _make_types():
    out = []
    for std in (STD_ISO, STD_ANSI_M):
        for alpha, root in ((30.0, ROOT_FLAT), (30.0, ROOT_FILLET),
                            (37.5, ROOT_FILLET), (45.0, ROOT_FILLET)):
            out.append({"name": _type_name(std, alpha, root), "std": std,
                        "alpha": alpha, "root": root, "fit": FIT_SIDE})
    for std in (STD_DIN, STD_CSN, STD_GOST):
        for root in (ROOT_FLAT, ROOT_FILLET):
            out.append({"name": _type_name(std, 30.0, root), "std": std,
                        "alpha": 30.0, "root": root, "fit": FIT_SIDE})
    for alpha, root, fit in ((30.0, ROOT_FLAT, FIT_SIDE),
                             (30.0, ROOT_FLAT, FIT_MAJOR),
                             (30.0, ROOT_FILLET, FIT_SIDE),
                             (37.5, ROOT_FILLET, FIT_SIDE),
                             (45.0, ROOT_FILLET, FIT_SIDE)):
        out.append({"name": _type_name(STD_ANSI, alpha, root, fit),
                    "std": STD_ANSI, "alpha": alpha, "root": root,
                    "fit": fit})
    for t in out:
        t["family"] = STD_FAMILY[t["std"]]
        t["unit"] = STD_UNIT[t["std"]]
    return tuple(out)


TYPES = _make_types()
TYPE_NAMES = tuple(t["name"] for t in TYPES)


def type_info(name):
    """The type row for a name, or None."""
    for t in TYPES:
        if t["name"] == name:
            return t
    return None


def types_for(std):
    return tuple(t["name"] for t in TYPES if t["std"] == std)


# Modules offered. ISO 4156 and ANSI B92.2M share one series; DIN 5480,
# CSN 01 4952 and GOST 6033 add the 0.6 and 0.8 modules. Below 0.5 mm the
# tooth is finer than any shaft this workbench models.
MODULES_ISO = (0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0, 5.0,
               6.0, 8.0, 10.0)
MODULES_SHIFT = (0.5, 0.6, 0.75, 0.8, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0,
                 4.0, 5.0, 6.0, 8.0, 10.0)

# ANSI B92.1 diametral pitches, written P/Ps (pitch over stub pitch, the
# stub pitch being 2P as the relations page says), and the pitch range the
# relations page heads each column with.
PITCHES = ("2.5/5", "3/6", "4/8", "5/10", "6/12", "8/16", "10/20", "12/24",
           "16/32", "20/40", "24/48", "32/64", "40/80", "48/96", "64/128",
           "80/160", "128/256")
PITCH_RANGE = {
    (30.0, ROOT_FLAT, FIT_SIDE): ("2.5/5", "32/64"),
    (30.0, ROOT_FLAT, FIT_MAJOR): ("3/6", "16/32"),
    (30.0, ROOT_FILLET, FIT_SIDE): ("2.5/5", "48/96"),
    (37.5, ROOT_FILLET, FIT_SIDE): ("2.5/5", "48/96"),
    (45.0, ROOT_FILLET, FIT_SIDE): ("10/20", "128/256"),
}

Z_MIN = 6
Z_MAX = 100

_IN = 25.4


def pitch_value(ptxt):
    """The diametral pitch P [1/in] of a 'P/Ps' string, or None."""
    try:
        p, ps = str(ptxt).split("/")
        p = float(p)
        ps = float(ps)
    except Exception:
        return None
    if p <= 0 or abs(ps - 2.0 * p) > 1e-9:
        return None
    return p


def modules_for(name):
    """The module (or pitch) choices of a type."""
    t = type_info(name)
    if t is None:
        return ()
    if t["family"] == FAMILY_PITCH:
        lo, hi = PITCH_RANGE[(t["alpha"], t["root"], t["fit"])]
        i0, i1 = PITCHES.index(lo), PITCHES.index(hi)
        return PITCHES[i0:i1 + 1]
    if t["family"] == FAMILY_SHIFT:
        return MODULES_SHIFT
    return MODULES_ISO


def _num(x):
    s = "%.4f" % float(x)
    s = s.rstrip("0").rstrip(".")
    return s


# --------------------------------------------------------------------------
# ISO 286 fundamental deviations - the fit classes of the Tolerances dialog
# --------------------------------------------------------------------------

# ISO 286-1 fundamental deviations es [um] of shafts, by nominal size step
# (each value is "over the previous bound, up to and including this one").
# The tooth thickness modification es of an involute spline is the
# fundamental deviation of its fit class taken at the pitch diameter
# ("selected from ISO R286", the ANSI metric Tolerances page says).
ISO286_STEPS = (3, 6, 10, 18, 30, 50, 80, 120, 180, 250, 315, 400, 500)
ISO286_SHAFT = {
    "d": (-20, -30, -40, -50, -65, -80, -100, -120, -145, -170, -190, -210,
          -230),
    "e": (-14, -20, -25, -32, -40, -50, -60, -72, -85, -100, -110, -125,
          -135),
    "f": (-6, -10, -13, -16, -20, -25, -30, -36, -43, -50, -56, -62, -68),
    "g": (-2, -4, -5, -6, -7, -9, -10, -12, -14, -15, -17, -18, -20),
    "h": (0,) * 13,
}
# The formulas ISO 286 derives those rows from, |es| = a D^b with D the
# geometric mean of the size step - validate.py holds the table to them.
ISO286_FORMULA = {"d": (16.0, 0.44), "e": (11.0, 0.41), "f": (5.5, 0.41),
                  "g": (2.5, 0.34)}


def iso286_es(letter, D):
    """es [um] for a shaft deviation letter at nominal size D [mm], or
    None past the end of the table."""
    row = ISO286_SHAFT.get(str(letter))
    if row is None or D <= 0:
        return None
    if str(letter) == "h":
        # h is the zero line at every size, so it needs no table.
        return 0.0
    for ub, v in zip(ISO286_STEPS, row):
        if D <= ub + 1e-9:
            return float(v)
    return None


FITS_ISO = ("H/h", "H/f", "H/e", "H/d")
DEVIATIONS_SHIFT = ("h", "g", "f", "e", "d")
TOL_CLASSES = (4, 5, 6, 7)
GRADES = (5, 6, 7, 8, 9, 10, 11)

CENTER_SIDES = "Centering to groove sides"
CENTER_OUTSIDE = "Centering to outside"
CENTERINGS = (CENTER_SIDES, CENTER_OUTSIDE)

SPLINE_STRAIGHT = "Straight-toothed spline"
SPLINE_CROWNED = "Crowned spline - flexible"
ANSI_SPLINE_TYPES = (SPLINE_STRAIGHT, SPLINE_CROWNED)


# --------------------------------------------------------------------------
# Involute helpers
# --------------------------------------------------------------------------

def inv(a):
    """The involute function, tan a - a."""
    return math.tan(a) - a


def inv_inverse(v):
    """The angle whose involute is v (Newton, from a cube-root start)."""
    if v <= 0:
        return 0.0
    a = (3.0 * v) ** (1.0 / 3.0)
    for _ in range(60):
        f = math.tan(a) - a - v
        d = math.tan(a) ** 2
        if d <= 0:
            break
        step = f / d
        a -= step
        if a <= 0:
            a = 1e-9
        if abs(step) < 1e-15:
            break
    return a


def form_diameter(D, Db, alpha, hs, es=0.0):
    """D_Fe - the external form diameter, as both the ISO and the ANSI
    metric relations pages print it:

        D_Fe = 2 sqrt( (0.5 Db)^2
                       + (0.5 D sin a - (h_s - 0.5 es / tan a) / sin a)^2 )

    It is where the line of action, entered h_s deep below the pitch
    point, meets the involute: the point of the external flank the mating
    internal tooth tip can reach, plus the form clearance. ISO writes es
    signed (negative for f, e, d) and subtracts it; the ANSI metric page
    writes its magnitude and adds it - the same thing. Below the base
    circle there is no involute, so a form point that would fall inside
    it is held at the base circle.
    """
    v = 0.5 * D * math.sin(alpha) - (hs - 0.5 * es / math.tan(alpha)) \
        / math.sin(alpha)
    if v <= 0:
        return Db
    return 2.0 * math.sqrt((0.5 * Db) ** 2 + v ** 2)


# --------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------

# ISO 4156 / ANSI B92.2M, per (pressure angle, root): the addendum of the
# external tooth (from the maximum major diameters m(z+1), m(z+0.9),
# m(z+0.8)) and the root coefficient k of the internal major diameter
# m(z+k) and the external minor diameter m(z-k).
ISO_ADDENDUM = {30.0: 0.5, 37.5: 0.45, 45.0: 0.4}
ISO_ROOT_K = {(30.0, ROOT_FLAT): 1.5, (30.0, ROOT_FILLET): 1.8,
              (37.5, ROOT_FILLET): 1.4, (45.0, ROOT_FILLET): 1.2}
# The form clearance of the metric standards, c_F = 0.1 m. The relations
# pages use c_F and h_s but do not print their values; only their
# difference enters the hub's minor diameter, D_ii = D_Fe + 2 c_F, and for
# a large tooth count that difference is fixed by the published majors:
# D_ii must come to the pitch diameter less two addenda, m(z - 1),
# m(z - 0.9), m(z - 0.8). validate.py holds it to exactly that.
ISO_CF = 0.1

# ANSI B92.1 coefficients, read off the relations page column by column.
ANSI_INT_MAJOR = {(30.0, ROOT_FLAT, FIT_SIDE): 1.35,
                  (30.0, ROOT_FLAT, FIT_MAJOR): 1.0,
                  (30.0, ROOT_FILLET, FIT_SIDE): 1.8,
                  (37.5, ROOT_FILLET, FIT_SIDE): 1.6,
                  (45.0, ROOT_FILLET, FIT_SIDE): 1.4}
ANSI_INT_MINOR = {30.0: 1.0, 37.5: 0.8, 45.0: 0.6}
ANSI_SPACE = {30.0: 0.0, 37.5: 0.1, 45.0: 0.2}   # (0.5 pi + this) / P


def _ansi_ext_minor(alpha, root, P):
    if root == ROOT_FLAT:
        return 1.35
    if alpha == 30.0:
        return 1.8 if P <= 12.0 else 2.0
    if alpha == 37.5:
        return 1.3
    return 1.0


def half_angle(r, g, s):
    """psi(r) [rad]: half the angle a tooth subtends at radius r, for a
    tooth whose circular thickness at the pitch radius is s.

        psi(r) = s / D + inv a - inv a_r,      cos a_r = r_b / r

    Below the base circle there is no involute; the flank is taken
    radial there, at the base-circle angle, which is the usual
    approximation and the one Inventor's own "close approximation" of the
    curve stands for.
    """
    r_b = 0.5 * g["Db"]
    base = s / g["D"] + inv(g["alpha"])
    if r <= r_b:
        return base
    return base - inv(math.acos(r_b / r))


def geometry(m):
    """Every dimension of the spline in force, as a dict, or a string
    saying what stops it.

    Keys: std, family, unit, alpha (rad), alpha_deg, root, fit, m (module
    in mm - 25.4/P for an inch spline), z, D (pitch), Db (base), p
    (circular pitch), x (profile shift factor), es (tooth thickness
    modification, mm, signed), D_ee and D_ie (external major and minor),
    D_ei and D_ii (internal major and minor), D_Fe (external form
    diameter, None where the standard has none), S (external tooth
    thickness at the pitch circle), E (internal space width there),
    h_eng (radial overlap of the two tooth forms), s_tip (external tooth
    thickness at the major diameter, chordal-free arc), designation.
    """
    t = type_info(m.get("itype"))
    if t is None:
        return ("No involute spline type is chosen. Open the Splines Type "
                "dialog on the Design tab and pick one.")
    try:
        z = int(m.get("z", 0))
    except Exception:
        z = 0
    if z < Z_MIN or z > Z_MAX:
        return ("%s teeth is outside the %d to %d this generator offers."
                % (m.get("z"), Z_MIN, Z_MAX))
    fam = t["family"]
    alpha_deg = t["alpha"]
    a = math.radians(alpha_deg)
    ta = math.tan(a)
    if fam == FAMILY_PITCH:
        P = pitch_value(m.get("pitch"))
        if P is None:
            return "No diametral pitch is chosen."
        mod = _IN / P
    else:
        P = None
        try:
            mod = float(m.get("m", 0.0))
        except Exception:
            mod = 0.0
        if mod <= 0:
            return "No module is chosen."
    D = mod * z
    Db = D * math.cos(a)
    g = {"std": t["std"], "family": fam, "unit": t["unit"],
         "type": t["name"], "alpha": a, "alpha_deg": alpha_deg,
         "root": t["root"], "fit": t["fit"], "m": mod, "z": z, "P": P,
         "D": D, "Db": Db, "p": math.pi * mod, "x": 0.0, "es": 0.0,
         "D_Fe": None}

    if fam == FAMILY_MODULE:
        fit = str(m.get("fit", "H/h"))
        if fit not in FITS_ISO:
            fit = "H/h"
        dev = fit.split("/")[1]
        es_um = iso286_es(dev, D)
        if es_um is None:
            return ("The fit %s needs an ISO 286 deviation at a %.4g mm "
                    "pitch diameter, past the 500 mm this table ends at. "
                    "Use H/h, or a smaller spline." % (fit, D))
        es = es_um / 1000.0
        add = ISO_ADDENDUM[alpha_deg] * mod
        k = ISO_ROOT_K[(alpha_deg, t["root"])]
        cF = ISO_CF * mod
        hs = add + cF
        g["es"] = es
        g["fit_class"] = fit
        g["D_ee"] = D + 2.0 * add + es / ta
        g["D_ie"] = mod * (z - k) + es / ta
        g["D_ei"] = mod * (z + k)
        # Note 2 of the ISO page: D_ii always takes the H/h form diameter.
        g["D_ii"] = form_diameter(D, Db, a, hs, 0.0) + 2.0 * cF
        g["D_Fe"] = form_diameter(D, Db, a, hs, es)
        g["S"] = 0.5 * math.pi * mod + es
        g["E"] = 0.5 * math.pi * mod
        g["cF"] = cF
        g["hs"] = hs
    elif fam == FAMILY_SHIFT:
        try:
            Dn = float(m.get("D_nom", 0.0))
        except Exception:
            Dn = 0.0
        if Dn <= 0:
            return "No nominal diameter is given."
        xm = 0.5 * (Dn - mod * z - 1.1 * mod)
        dev = str(m.get("dev_shaft", "h"))
        if dev not in DEVIATIONS_SHIFT:
            dev = "h"
        es_um = iso286_es(dev, D)
        if es_um is None:
            return ("The deviation %s needs an ISO 286 value at a %.4g mm "
                    "pitch diameter, past the 500 mm this table ends at."
                    % (dev, D))
        es = es_um / 1000.0
        sides = (m.get("centering", CENTER_SIDES) != CENTER_OUTSIDE
                 or t["std"] == STD_DIN)
        flat = (t["root"] == ROOT_FLAT)
        g["D_nom"] = Dn
        g["x"] = xm / mod
        g["es"] = es
        g["centering"] = CENTER_SIDES if sides else CENTER_OUTSIDE
        g["D_ee"] = (Dn - 0.2 * mod if sides else Dn) + es / ta
        g["D_ie"] = (Dn - 2.2 * mod if flat else Dn - 2.76 * mod) + es / ta
        g["D_ii"] = Dn - 2.0 * mod
        g["D_ei"] = Dn if flat else Dn + 0.44 * mod
        g["S"] = 0.5 * math.pi * mod + 2.0 * xm * ta + es
        g["E"] = 0.5 * math.pi * mod + 2.0 * xm * ta
    else:
        key = (alpha_deg, t["root"], t["fit"])
        lo, hi = PITCH_RANGE[key]
        i = PITCHES.index(m.get("pitch")) if m.get("pitch") in PITCHES \
            else -1
        if i < PITCHES.index(lo) or i > PITCHES.index(hi):
            return ("The %s pitch is outside the %s to %s range the "
                    "relations page gives for a %s."
                    % (m.get("pitch"), lo, hi, t["name"]))
        D_in = z / P
        cF_in = min(0.010, max(0.002, 0.001 * D_in))
        cF = cF_in * _IN
        g["cF"] = cF
        g["D_ee"] = mod * (z + 1.0)
        g["D_ie"] = mod * (z - _ansi_ext_minor(alpha_deg, t["root"], P))
        g["D_ei"] = mod * (z + ANSI_INT_MAJOR[key])
        g["D_ii"] = mod * (z - ANSI_INT_MINOR[alpha_deg])
        # The form diameter column for the flat-root side fit prints
        # "- cF" where every other column prints "- 2cF"; it is read as
        # printed.
        n_cf = 1.0 if (t["root"] == ROOT_FLAT and t["fit"] == FIT_SIDE) \
            else 2.0
        g["D_Fe"] = mod * (z - ANSI_INT_MINOR[alpha_deg]) - n_cf * cF
        g["E"] = (0.5 * math.pi + ANSI_SPACE[alpha_deg]) * mod
        # Side fit: zero minimum effective clearance, so the external
        # tooth at its maximum effective size fills the minimum space.
        g["S"] = g["E"]
        g["tol_class"] = int(m.get("tol_class", 5))

    g["h_eng"] = 0.5 * (g["D_ee"] - g["D_ii"])
    g["designation"] = designation(m, g)

    # Can the two tooth forms be made at all?
    if g["D_ie"] >= g["D_ii"]:
        return ("The shaft's root diameter %.4g mm is not inside the hub's "
                "tooth tips at %.4g mm - the two would collide."
                % (g["D_ie"], g["D_ii"]))
    # Equal majors are not a collision: that is a major-diameter fit (the
    # ANSI major diameter fit, or CSN centring on the outside), where the
    # two parts locate on exactly that diameter.
    if g["D_ee"] > g["D_ei"] + 1e-9:
        return ("The shaft's tooth tips at %.4g mm are outside the "
                "hub's root diameter %.4g mm - the two would collide."
                % (g["D_ee"], g["D_ei"]))
    if g["h_eng"] <= 0:
        return ("The shaft's teeth do not reach the hub's: major %.4g mm "
                "against the hub minor %.4g mm, so nothing engages."
                % (g["D_ee"], g["D_ii"]))
    if g["S"] <= 0 or g["E"] <= 0:
        return "The tooth thickness comes out zero or less."
    psi_tip = half_angle(0.5 * g["D_ee"], g, g["S"])
    g["s_tip"] = g["D_ee"] * psi_tip
    if psi_tip <= 0:
        return ("The shaft teeth come to a point below their %.4g mm "
                "major diameter (profile shift x = %.3g). Choose another "
                "tooth count for this diameter." % (g["D_ee"], g["x"]))
    root_gap = 2.0 * math.pi / z - 2.0 * half_angle(0.5 * g["D_ie"], g,
                                                    g["S"])
    if root_gap <= 0:
        return ("The shaft teeth run into each other above their %.4g mm "
                "root diameter." % g["D_ie"])
    hub_tooth = 2.0 * math.pi / z - 2.0 * half_angle(0.5 * g["D_ii"], g,
                                                     g["E"])
    g["s_hub_tip"] = 0.5 * g["D_ii"] * hub_tooth
    if hub_tooth <= 0:
        return ("The hub teeth come to a point above their %.4g mm minor "
                "diameter." % g["D_ii"])
    return g


def designation(m, g):
    """The spline's designation in its own standard's style."""
    std = g["std"]
    fam = g["family"]
    if fam == FAMILY_MODULE:
        code = {(30.0, ROOT_FLAT): "30P", (30.0, ROOT_FILLET): "30R",
                (37.5, ROOT_FILLET): "37.5", (45.0, ROOT_FILLET): "45"}[
            (g["alpha_deg"], g["root"])]
        cls = int(m.get("tol_class", 5))
        fit = str(m.get("fit", "H/h"))
        hub, shaft = fit.split("/") if "/" in fit else ("H", "h")
        return ("%s INT/EXT %dz x %sm x %s x %d%s/%d%s"
                % (std, g["z"], _num(g["m"]), code, cls, hub, cls, shaft))
    if fam == FAMILY_SHIFT:
        gs = int(m.get("grade_shaft", 8))
        gh = int(m.get("grade_hub", 9))
        dev = str(m.get("dev_shaft", "h"))
        if std == STD_DIN:
            return ("DIN 5480 N/W %s x %s x %d x %dH/%d%s"
                    % (_num(g["D_nom"]), _num(g["m"]), g["z"], gh, gs, dev))
        return ("%s %s x %s x %d, %s, %dH/%d%s"
                % (std, _num(g["D_nom"]), _num(g["m"]), g["z"],
                   "sides" if g.get("centering") != CENTER_OUTSIDE
                   else "outside", gh, gs, dev))
    return ("ANSI B92.1 INT/EXT %dT %sDP %s deg %s %s, class %d%s"
            % (g["z"], m.get("pitch"), _deg(g["alpha_deg"]), g["root"],
               g["fit"], int(m.get("tol_class", 5)),
               ", crowned" if m.get("joint") == JOINT_CROWNED else ""))


def outline(g, part="shaft", k=8, arc=3):
    """The spline's end-on outline as one closed list of (x, y) points.

    part "shaft": the external spline - teeth of thickness S at the pitch
    circle standing from the minor diameter D_ie to the major D_ee.

    part "hub": the HOLE an internal spline leaves in the hub, which is
    what a hub groove tool has to be. Its spaces are external-tooth
    shaped - thickness E at the pitch circle, from the hub's minor
    diameter D_ii out to its major D_ei - because the space of an
    internal gear is the conjugate of the external tooth that fills it.

    Each flank is the involute itself, sampled at k + 1 radii plus the
    base and pitch circles where they fall inside - a polyline, the
    "close approximation" Inventor's own note admits to - with short
    polyline arcs across the tips and roots. If the hub's spaces would
    close to a point before its major diameter (a fillet-root major is a
    clearance diameter, not a working one), the tool is cut off just
    short of the point and g["hub_cut"] says at what radius.
    """
    z = g["z"]
    if part == "shaft":
        r_lo, r_hi, s = 0.5 * g["D_ie"], 0.5 * g["D_ee"], g["S"]
    else:
        r_lo, r_hi, s = 0.5 * g["D_ii"], 0.5 * g["D_ei"], g["E"]
        g.pop("hub_cut", None)
        floor = 0.02 * math.pi / z
        if half_angle(r_hi, g, s) <= floor:
            lo, hi = r_lo, r_hi
            for _ in range(200):
                mid = 0.5 * (lo + hi)
                if half_angle(mid, g, s) > floor:
                    lo = mid
                else:
                    hi = mid
            r_hi = lo
            g["hub_cut"] = 2.0 * r_hi
    radii = [r_lo + (r_hi - r_lo) * i / float(k) for i in range(k + 1)]
    for extra in (0.5 * g["Db"], 0.5 * g["D"]):
        if r_lo < extra < r_hi and all(abs(extra - r) > 1e-9 for r in radii):
            radii.append(extra)
    radii.sort()
    psi = [half_angle(r, g, s) for r in radii]
    pts = []
    step = 2.0 * math.pi / z
    for i in range(z):
        c = step * i
        for r, ps in zip(radii, psi):
            pts.append((r * math.cos(c - ps), r * math.sin(c - ps)))
        p_hi = psi[-1]
        for j in range(1, arc + 1):
            th = c - p_hi + 2.0 * p_hi * j / float(arc + 1)
            pts.append((r_hi * math.cos(th), r_hi * math.sin(th)))
        for r, ps in zip(reversed(radii), reversed(psi)):
            pts.append((r * math.cos(c + ps), r * math.sin(c + ps)))
        p_lo = psi[0]
        a0 = c + p_lo
        a1 = c + step - p_lo
        for j in range(1, arc + 1):
            th = a0 + (a1 - a0) * j / float(arc + 1)
            pts.append((r_lo * math.cos(th), r_lo * math.sin(th)))
    return pts


# --------------------------------------------------------------------------
# Measurement over pins (the DIN Tolerances dialog's test dimension)
# --------------------------------------------------------------------------

def ideal_pin(g):
    """The pin diameter that touches the flanks on the pitch circle.

    For a pin in a space of an external spline, the pin centre sits on a
    circle whose pressure angle phi satisfies

        inv phi = S / D + inv a + d_p / Db - pi / z

    and the pin touches each flank where the flank's own pressure angle
    a_c has tan a_c = tan phi - d_p / Db. Contact on the pitch circle is
    a_c = a, which turns the pair into phi = a + pi / z - S / D and
    d_p = Db (tan phi - tan a).
    """
    a = g["alpha"]
    phi = a + math.pi / g["z"] - g["S"] / g["D"]
    return g["Db"] * (math.tan(phi) - math.tan(a))


def over_pins(g, d_pin):
    """M [mm] - the dimension over two pins of diameter d_pin laid in
    opposite spaces of the external spline.

        inv phi = S / D + inv a + d_pin / Db - pi / z
        M = Db / cos phi + d_pin                    (even z)
        M = Db / cos phi * cos(pi / 2z) + d_pin     (odd z)

    Returns (M, phi) or None when the pin is too small to reach the
    involute (it would sit on the root).
    """
    if d_pin <= 0:
        return None
    a = g["alpha"]
    v = g["S"] / g["D"] + inv(a) + d_pin / g["Db"] - math.pi / g["z"]
    if v <= 0:
        return None
    phi = inv_inverse(v)
    rc = 0.5 * g["Db"] / math.cos(phi)
    # contact must be on the involute, above the base circle and inside
    # the major diameter
    tan_c = math.tan(phi) - d_pin / g["Db"]
    if tan_c <= 0:
        return None
    r_contact = 0.5 * g["Db"] / math.cos(math.atan(tan_c))
    if r_contact > 0.5 * g["D_ee"] or r_contact < 0.5 * g["D_ie"]:
        return None
    if g["z"] % 2 == 0:
        M = 2.0 * rc + d_pin
    else:
        M = 2.0 * rc * math.cos(math.pi / (2.0 * g["z"])) + d_pin
    return M, phi


# --------------------------------------------------------------------------
# Calculation methods
# --------------------------------------------------------------------------

METHOD_ANSI = "ANSI Method"
METHOD_COMMON = "Common Method"
METHOD_METRIC = "Metric Method"
METHODS = (METHOD_ANSI, METHOD_COMMON, METHOD_METRIC)

CALC_CHECK = "Check Calculation"
CALC_LENGTH = "Length Design"
CALCS = (CALC_CHECK, CALC_LENGTH)

NEW_GROOVE = "Create New"
EXISTING_GROOVE = "Select Existing"
GROOVE_SOURCES = (NEW_GROOVE, EXISTING_GROOVE)


def methods_for(itype):
    """The strength methods a type offers.

    "ANSI Method ... is available only if you select ANSI spline"; the
    Metric method is CSN 01 4950, whose tooth heights are all for a
    30-degree profile, so it is offered on the 30-degree metric types -
    the dialog note says "ISO or CSN spline type". Common is always
    there."""
    t = type_info(itype)
    if t is None:
        return (METHOD_COMMON,)
    out = []
    if t["std"] in (STD_ANSI, STD_ANSI_M):
        out.append(METHOD_ANSI)
    out.append(METHOD_COMMON)
    if t["unit"] == UNIT_METRIC and t["alpha"] == 30.0:
        out.append(METHOD_METRIC)
    return tuple(out)


def cutter_runout(g, R):
    """L_r [mm] - how far a cutter of radius R runs out of the shaft's
    tooth spaces where the groove ends; 0 for no radius, or a string
    when a cutter that small cannot cut the spaces at all.

        L_r = sqrt(h_t (2 R - h_t)),       h_t = (D_ee - D_ie) / 2

    A hob or disc cutter fed along the shaft cuts every space to full
    depth up to the point where its centre stops. Past that point its
    edge rises along its own circle, whose lowest point is on the root,
    and the space is gone where that circle crosses the major diameter,
    h_t above the root. That is the arc the Radius field of the Shaft
    Groove draws; zero radius is a groove that runs straight off the end
    of the shaft."""
    R = float(R or 0.0)
    if R <= 0:
        return 0.0
    ht = 0.5 * (g["D_ee"] - g["D_ie"])
    if R < ht:
        return ("A cutter of %.4g mm radius cannot cut %.4g mm deep tooth "
                "spaces: its radius has to be at least their depth. Set "
                "the Radius to %.4g mm or more, or to 0 for a groove that "
                "runs straight off the end of the shaft." % (R, ht, ht))
    return math.sqrt(ht * (2.0 * R - ht))


def runout_length(m, g):
    """The length at the end of the spline that does not bear [mm]: the
    cutter's run-out when the shaft groove has a radius, otherwise the
    run-out typed in (an undercut, a lead-in chamfer). A string when the
    cutter cannot cut the groove."""
    R = float(m.get("cutter_r", 0.0) or 0.0)
    if R > 0:
        return cutter_runout(g, R)
    return float(m.get("runout", 0.0) or 0.0)


def active_length(m, g=None):
    """The length that bears: the spline length less its run-out. With
    no geometry (or a cutter that cannot cut) only the typed run-out is
    taken off."""
    run = runout_length(m, g) if g is not None \
        else float(m.get("runout", 0.0) or 0.0)
    if isinstance(run, str):
        run = float(m.get("runout", 0.0) or 0.0)
    return float(m.get("l", 0.0)) - run


def torque_nmm(m):
    return float(m.get("torque", 0.0)) * 1.0e3


def _ks(m):
    try:
        v = float(m.get("Ks", KS_COMMON))
    except Exception:
        v = KS_COMMON
    return v


# ---- the Common method ---------------------------------------------------

def common_model(m, g):
    """The parallel-spline model the Common method is run on.

    "Performs calculation according to the basic formula when pressure
    equals force on plane": the page's formulas are the parallel-spline
    ones word for word - d_s = (D + d) / 2, h = (D - d) / 2, h_st = h - 2 s
    - so they are run by the parallel-spline engine itself rather than
    copied. For an involute spline D is the shaft's major diameter and d
    the hub's minor: the flanks bear between them. The involute generator
    has no chamfer field, so s = 0 and the contact height is that radial
    overlap. A crowned spline is a flexible one ("Crowned Spline -
    flexible"), so its life factor is K_w.
    """
    jm = m.get("joint", JOINT_FIXED)
    return {
        "section": (g["z"], g["D_ii"], g["D_ee"], g["S"]),
        "s": 0.0,
        "torque": m.get("torque", 0.0),
        "Ka": m.get("Ka", 1.0), "Kf": m.get("Kf", 1.0),
        "Kw": m.get("Kw", 1.0), "Km": m.get("Km", KM_DEFAULT),
        "joint": JOINT_FIXED if jm == JOINT_FIXED else JOINT_FLEXIBLE,
        "Sv": m.get("Sv", 1.5),
        "pD_shaft": m.get("pD_shaft"), "pD_hub": m.get("pD_hub"),
        "l": m.get("l", 0.0),
        "runout": float(m.get("l", 0.0)) - active_length(m, g),
    }


# ---- the ANSI method -----------------------------------------------------

# Lewis form factor - "The Y = 1.5 value is used in the calculation."
LEWIS_Y = 1.5
# Steel, for the two stresses whose constant carries a material: the
# centrifugal hoop stress (the page's 1.656) and the crowned-tooth contact
# stress (the page's 2290). Both are derived from these in SI rather than
# converted, and validate.py checks that they give the printed constants.
STEEL_RHO = 7850.0          # kg/m3
STEEL_NU = 0.3
STEEL_E = 206000.0          # MPa


def hertz_constant(E=STEEL_E, nu=STEEL_NU):
    """sqrt(E* / pi) [sqrt(MPa)] with E* = E / (2 (1 - nu^2)), the
    constant of line contact between two bodies of the same steel. In
    psi it is the page's 2290."""
    return math.sqrt(E / (2.0 * math.pi * (1.0 - nu * nu)))


def centrifugal_stress(n_rpm, D_oi, D_ri, rho=STEEL_RHO, nu=STEEL_NU):
    """S_2 [MPa] - the hoop stress at the bore of a spinning ring.

    A rotating annulus of outer radius b and inner radius a carries, at
    its bore, sigma = (3 + nu) / 4 rho w^2 (b^2 + (1 - nu) / (3 + nu) a^2).
    With nu = 0.3 the second coefficient is 0.212 - the page's own 0.212 -
    and in diameters the leading constant is (3 + nu) / 16 rho w^2, which
    for steel in psi, rpm and inches is the page's 1.656 / 10^6.
    """
    w = 2.0 * math.pi * float(n_rpm) / 60.0
    Do = float(D_oi) / 1000.0
    Dr = float(D_ri) / 1000.0
    sig = (3.0 + nu) / 16.0 * rho * w * w * (Do * Do
                                               + (1.0 - nu) / (3.0 + nu)
                                               * Dr * Dr)
    return sig / 1.0e6


def ansi_depth(g):
    """h - the depth of engagement the ANSI formulas use: 0.9 / P for a
    flat root and 1 / P for a filleted one, as the page approximates it.
    In module terms that is 0.9 m and 1.0 m."""
    return (0.9 if g["root"] == ROOT_FLAT else 1.0) * g["m"]


def ansi_method(m, g, L):
    """The ANSI method's stresses at spline length L [mm], as a dict, or
    a string saying what stops it.

    Every formula is the page's, in consistent SI (N mm, mm, MPa), so the
    printed lb ft against inch-pound stresses - a factor of 12 the page
    never applies - does not arise. Five of them are corrected, each for
    a reason that can be shown:

      root shear, hollow:  16 T D_re Ka / (pi (D_re^4 - D_h^4) Kf)
          (printed with D_re^3: dimensionally a force, and four times
          the solid value at D_re = 2 with no bore at all)
      pitch-line shear:    2 T Ka / (D L_f N t Kf Ks Km)
      compressive, flex:   2 T Ka / (D L_f N h Kw Km)
      compressive, fixed:  2 T Ka / (9 D L_f N h Kf Km)
          (K_m printed in the numerator - see the module docstring)
      radial bursting:     T tan a / (pi D L t_w),  t_w = (D_oi - D_ri)/2
      centrifugal:         see centrifugal_stress
      beam loading:        2 T / (D^2 L_f Y Ks)   (printed 4 T)
      total bursting:      (Ka (S_1 + S_3) / Km + S_2) / Kf
      crowned contact:     C sqrt(2 T / (D N h r_2)),  r_2 = F^2 / (8 A)

    L_f is the spline length capped at the maximum effective length L_e
    when one is given.
    """
    T = torque_nmm(m)
    if T <= 0:
        return "The torque is zero, so there is nothing to check."
    Ka = float(m.get("Ka", 1.0))
    Km = float(m.get("Km", KM_DEFAULT))
    Kf = float(m.get("Kf", 1.0))
    Kw = float(m.get("Kw", 1.0))
    Ks = _ks(m)
    if Km <= 0 or Kf <= 0 or Kw <= 0 or Ks <= 0:
        return "A loading factor is zero, so nothing can bear load."
    if L <= 0:
        return "The active spline length is zero, so nothing bears load."
    Le = None
    if m.get("Le_on") and float(m.get("Le", 0.0)) > 0:
        Le = float(m["Le"])
    Lf = min(L, Le) if Le else L
    D = g["D"]
    N = g["z"]
    Dre = g["D_ie"]
    Dri = g["D_ei"]
    t = g["S"]
    h = ansi_depth(g)
    a = g["alpha"]
    Dh = float(m.get("dh", 0.0) or 0.0)
    Doi = float(m.get("Doi", 0.0) or 0.0)
    out = {"L": L, "Lf": Lf, "h": h}
    if Dh > 0:
        if Dh >= Dre:
            return ("The bore %.4g mm is not inside the shaft's %.4g mm "
                    "root diameter - there is no shaft left under the "
                    "teeth." % (Dh, Dre))
        out["ss_root"] = 16.0 * T * Dre * Ka / (
            math.pi * (Dre ** 4 - Dh ** 4) * Kf)
    else:
        out["ss_root"] = 16.0 * T * Ka / (math.pi * Dre ** 3 * Kf)
    out["ss_pitch"] = 2.0 * T * Ka / (D * Lf * N * t * Kf * Ks * Km)
    joint = m.get("joint", JOINT_FIXED)
    if joint == JOINT_CROWNED:
        A = float(m.get("crown_A", CROWN_A_DEFAULT) or 0.0)
        if A <= 0:
            return ("A crowned spline needs its crown relief A to have a "
                    "radius of crowning; it is zero.")
        r2 = Lf * Lf / (8.0 * A)
        out["r2"] = r2
        out["r1"] = r2 * math.tan(a)
        out["sc"] = hertz_constant() * math.sqrt(2.0 * T / (D * N * h * r2))
    elif joint == JOINT_FLEXIBLE:
        out["sc"] = 2.0 * T * Ka / (D * Lf * N * h * Kw * Km)
    else:
        out["sc"] = 2.0 * T * Ka / (9.0 * D * Lf * N * h * Kf * Km)
    if Doi > 0:
        if Doi <= Dri:
            return ("The hub's outside diameter %.4g mm is not outside its "
                    "%.4g mm major diameter - there is no wall to burst."
                    % (Doi, Dri))
        tw = 0.5 * (Doi - Dri)
        out["tw"] = tw
        out["s1"] = T * math.tan(a) / (math.pi * D * L * tw)
        out["s2"] = centrifugal_stress(m.get("speed", 0.0), Doi, Dri)
        out["s3"] = 2.0 * T / (D * D * Lf * LEWIS_Y * Ks)
        out["st"] = (Ka * (out["s1"] + out["s3"]) / Km + out["s2"]) / Kf
    return out


ANSI_MATERIALS = (
    # name, shear, compressive straight, compressive crowned, tensile [psi]
    ("Steel 160-200 HB", 20000.0, 1500.0, 6000.0, 22000.0),
    ("Steel 230-260 HB", 30000.0, 2000.0, 8000.0, 32000.0),
    ("Steel 302-351 HB (33-38 HRC)", 40000.0, 3000.0, 12000.0, 45000.0),
    ("Surface-hardened steel 48-53 HRC", 40000.0, 4000.0, 16000.0,
     45000.0),
    ("Case-hardened steel 58-63 HRC", 50000.0, 5000.0, 20000.0, 55000.0),
    ("Through-hardened steel, aircraft quality 42-46 HRC", 45000.0, None,
     None, 50000.0),
)
PSI = 0.0068947572931783     # MPa per psi
ANSI_MATERIAL_NOTE = (
    "The ANSI method's allowables are the help pages' three tables in psi, "
    "converted to MPa. Two slips on those pages are corrected: the "
    "compressive table prints the third steel as 302 - 251 HB where the "
    "shear and tensile tables print 302 - 351, and the tensile table's "
    "column is headed 'Maximum Allowable Shear'. The compressive table "
    "has no aircraft-quality row, so that steel has no compressive "
    "allowable here and the compressive check is left out for it rather "
    "than run against a guess.")


def ansi_material(name):
    """An ANSI hardness class as a dict of MPa allowables, or None."""
    for row in ANSI_MATERIALS:
        if row[0] == name:
            return {"name": row[0], "tau": row[1] * PSI,
                    "sc_straight": None if row[2] is None else row[2] * PSI,
                    "sc_crowned": None if row[3] is None else row[3] * PSI,
                    "st": row[4] * PSI}
    return None


def ansi_allowables(m):
    """(tau_shaft, sc, st_hub) in MPa as the model holds them, sc being
    the lower of the shaft's and the hub's compressive allowables."""
    tau = m.get("ansi_tau_shaft") or 0.0
    scs = [v for v in (m.get("ansi_sc_shaft"), m.get("ansi_sc_hub")) if v]
    sc = min(scs) if scs else 0.0
    st = m.get("ansi_st_hub") or 0.0
    return float(tau), float(sc), float(st)


# ---- the Metric method (CSN 01 4950) -------------------------------------

MJ_SLIDE_LOAD = "Sliding when loaded"
MJ_SLIDE_FREE = "Sliding without loading"
MJ_FIXED = "Non-sliding"
MJOINTS = (MJ_SLIDE_LOAD, MJ_SLIDE_FREE, MJ_FIXED)
MCOND = ("Adverse", "Medium", "Favourable")
MFLANK = ("Non-hardened", "Hardened")

# Allowable pressure p_a [MPa] on the tooth sides, from the help's
# "Allowable Pressure for Involute Splines" page: (non-hardened,
# hardened), each a (low, high) range, None where the table has a dash -
# soft flanks must not slide under load.
METRIC_PD = {
    (MJ_SLIDE_LOAD, "Adverse"): (None, (3.0, 10.0)),
    (MJ_SLIDE_LOAD, "Medium"): (None, (5.0, 15.0)),
    (MJ_SLIDE_LOAD, "Favourable"): (None, (10.0, 20.0)),
    (MJ_SLIDE_FREE, "Adverse"): ((15.0, 20.0), (20.0, 35.0)),
    (MJ_SLIDE_FREE, "Medium"): ((20.0, 30.0), (30.0, 60.0)),
    (MJ_SLIDE_FREE, "Favourable"): ((25.0, 40.0), (40.0, 70.0)),
    (MJ_FIXED, "Adverse"): ((35.0, 50.0), (40.0, 70.0)),
    (MJ_FIXED, "Medium"): ((60.0, 100.0), (100.0, 140.0)),
    (MJ_FIXED, "Favourable"): ((80.0, 120.0), (120.0, 200.0)),
}


def metric_pd_range(mjoint, mcond, mflank):
    """The recommended (low, high) allowable pressure, or None where the
    table forbids the combination."""
    row = METRIC_PD.get((mjoint, mcond))
    if row is None:
        return None
    return row[1 if mflank == "Hardened" else 0]


# CSN 01 4950's chordal tooth thickness at the shaft's dedendum, s_sf =
# 2.17 m, and its tooth heights.
CSN_SSF = 2.17


def csn_heights(g):
    """(h, h_n) [mm] for the CSN formulas.

    h is the tooth height of the bending formula: 1.1 m - 0.05 centred on
    the tooth sides with a flat groove bottom, 1.28 m - 0.05 with a round
    one, 1.2 m centred on the outside diameter. h_n = 0.9 m - 0.05 is the
    load-bearing height - the 0.9 m radial overlap of a CSN profile (shaft
    tip D - 0.2 m against hub tip D - 2 m) less 0.05 mm. A 30-degree ISO
    or ANSI-metric spline is taken as side-centred, flat or round as its
    root is."""
    mod = g["m"]
    if g.get("centering") == CENTER_OUTSIDE:
        h = 1.2 * mod
    elif g["root"] == ROOT_FLAT:
        h = 1.1 * mod - 0.05
    else:
        h = 1.28 * mod - 0.05
    return h, 0.9 * mod - 0.05


def metric_method(m, g, L):
    """CSN 01 4950: the bending stress at the shaft tooth root and the
    pressure on the flanks at active length L [mm], and the minimum
    length.

        sigma = 12 1000 T h / (phi m L N^2 s_sf^2)
              = 2548.3659 T h / (phi L N^2 m^3)          [MPa]
        p     = 2 1000 T / (phi m h_n L N^2)              [MPa]
        L1    = 2548.3659 T h / (phi sigma_D N^2 m^3)    [mm]
        L2    = 2 1000 T / (phi m h_n p_D N^2)           [mm]

    with T in N m and phi the factor of tooth side contact. Both stresses
    are statics: the torque at the pitch radius m N / 2 is shared by phi N
    teeth, each a cantilever of height h on a root section s_sf by L
    (bending), bearing on h_n by L (pressure). 12 / 2.17^2 is the
    printed 2548.3659.

    The page prints L2 = 2 1000 M_k / (phi m h_n L z^2) - with the spline
    length L where the allowable pressure belongs. That is the pressure
    formula again: it comes out in MPa, not mm, and it would make the
    minimum length depend on the length. Solving p = p_D for L gives the
    form used here.
    """
    T = float(m.get("torque", 0.0))
    if T <= 0:
        return "The torque is zero, so there is nothing to check."
    phi = _ks(m)
    if phi <= 0:
        return "The factor of tooth side contact is zero."
    if L <= 0:
        return "The active spline length is zero, so nothing bears load."
    mod = g["m"]
    N = g["z"]
    h, hn = csn_heights(g)
    if hn <= 0:
        return ("The module %g mm is too small for CSN 01 4950's 0.05 mm "
                "allowance: the bearing height h_n comes out zero."
                % mod)
    ssf = CSN_SSF * mod
    out = {"h": h, "hn": hn, "ssf": ssf, "L": L}
    out["sigma"] = 12.0 * 1000.0 * T * h / (phi * mod * L * N * N
                                            * ssf * ssf)
    out["p"] = 2.0 * 1000.0 * T / (phi * mod * hn * L * N * N)
    sd = float(m.get("sigmaD", 0.0) or 0.0)
    pd = float(m.get("pD_metric", 0.0) or 0.0)
    if sd > 0:
        out["L1"] = 12.0 * 1000.0 * T * h / (phi * sd * N * N * mod
                                             * ssf * ssf)
    if pd > 0:
        out["L2"] = 2.0 * 1000.0 * T / (phi * mod * hn * pd * N * N)
    return out


# --------------------------------------------------------------------------
# Results
# --------------------------------------------------------------------------

COMMON_ROWS = (
    ("dmin", "Minimum shaft diameter", "d_min", "mm"),
    ("lmin", "Minimum spline length", "L_min", "mm"),
    ("lf", "Active spline length", "l_f", "mm"),
    ("p", "Calculated pressure", "p", "MPa"),
    ("s_shaft", "Shaft safety", "p_Ds/p", "-"),
    ("s_hub", "Hub safety", "p_Dh/p", "-"),
)
ANSI_ROWS = (
    ("dmin", "Minimum shaft diameter", "d_min", "mm"),
    ("lmin", "Minimum spline length", "L_min", "mm"),
    ("lf", "Calculated spline length", "L_f", "mm"),
    ("ss_root", "Shear stress under the roots", "S_s", "MPa"),
    ("ss_pitch", "Shear stress at the pitch line", "S_s", "MPa"),
    ("sc", "Compressive stress on the flanks", "S_c", "MPa"),
    ("st", "Total bursting stress", "S_T", "MPa"),
    ("k_root", "Root shear check", "tau_A/S_s", "-"),
    ("k_pitch", "Pitch-line shear check", "tau_A/S_s", "-"),
    ("k_comp", "Compressive check", "S_cA/S_c", "-"),
    ("k_burst", "Bursting check", "S_tA/S_T", "-"),
)
METRIC_ROWS = (
    ("dmin", "Minimum shaft diameter", "d_min", "mm"),
    ("lmin", "Minimum spline length", "L_min", "mm"),
    ("lf", "Active spline length", "L", "mm"),
    ("sigma", "Bending stress", "sigma", "MPa"),
    ("p", "Pressure on the flanks", "p", "MPa"),
    ("k_bend", "Bending check", "sigma_D/sigma", "-"),
    ("k_press", "Pressure check", "p_D/p", "-"),
)
GEOM_ROWS = (
    ("D", "Pitch diameter", "D", "mm"),
    ("Db", "Base diameter", "D_b", "mm"),
    ("D_ee", "Major diameter, external", "D_ee", "mm"),
    ("D_ie", "Minor diameter, external", "D_ie", "mm"),
    ("D_ei", "Major diameter, internal", "D_ei", "mm"),
    ("D_ii", "Minor diameter, internal", "D_ii", "mm"),
    ("D_Fe", "Form diameter, external", "D_Fe", "mm"),
    ("S", "Tooth thickness at the pitch circle", "S", "mm"),
    ("E", "Space width at the pitch circle", "E", "mm"),
    ("s_tip", "Tooth thickness at the major diameter", "s_a", "mm"),
    ("h_eng", "Radial engagement", "h", "mm"),
    ("x", "Profile shift factor", "x", "-"),
    ("es", "Tooth thickness modification", "es", "mm"),
    ("pin", "Pin diameter", "d_p", "mm"),
    ("M", "Dimension over pins", "M", "mm"),
    ("runout", "Cutter run-out (not bearing)", "L_r", "mm"),
)
METHOD_EXTRA = {
    METHOD_COMMON: (
        ("ds", "Middle diameter", "d_s", "mm"),
        ("hst", "Contact height", "h_st", "mm"),
        ("klife", "Life factor", "Kf/Kw", "-"),
        ("pd", "Allowable pressure used", "p_D", "MPa"),
    ),
    METHOD_ANSI: (
        ("h", "Depth of engagement", "h", "mm"),
        ("tw", "Hub wall thickness", "t_w", "mm"),
        ("s1", "Radial-load tensile stress", "S_1", "MPa"),
        ("s2", "Centrifugal tensile stress", "S_2", "MPa"),
        ("s3", "Beam-loading tensile stress", "S_3", "MPa"),
        ("r2", "Crowning radius", "r_2", "mm"),
    ),
    METHOD_METRIC: (
        ("h", "Tooth height (bending)", "h", "mm"),
        ("hn", "Load-bearing height", "h_n", "mm"),
        ("L1", "Length for bending", "L_1", "mm"),
        ("L2", "Length for pressure", "L_2", "mm"),
        ("pd", "Allowable pressure", "p_D", "MPa"),
    ),
}


def result_rows(method):
    return {METHOD_ANSI: ANSI_ROWS, METHOD_METRIC: METRIC_ROWS}.get(
        method, COMMON_ROWS)


def _geom_rows(m, g):
    rows = {}
    for key in ("D", "Db", "D_ee", "D_ie", "D_ei", "D_ii", "S", "E",
                "s_tip", "h_eng"):
        rows[key] = g[key]
    if g.get("D_Fe") is not None:
        rows["D_Fe"] = g["D_Fe"]
    if g["family"] == FAMILY_SHIFT:
        rows["x"] = g["x"]
    if g["family"] != FAMILY_PITCH:
        rows["es"] = g["es"]
    if g["std"] == STD_DIN:
        d_pin = (float(m.get("pin_d", 0.0) or 0.0) if m.get("pin_user")
                 else ideal_pin(g))
        rows["pin"] = d_pin
        got = over_pins(g, d_pin)
        if got is not None:
            rows["M"] = got[0]
    return rows


def _dmin(m, method, rows, msgs):
    """The minimum shaft diameter - the page's torsion sizing, the same
    for every method, from the shaft's allowable shear stress. Its life
    factor is the joint's, K_f fixed and K_w flexible, exactly as the
    parallel-spline engine reads the same formula off the same page."""
    tau = (m.get("ansi_tau_shaft") if method == METHOD_ANSI
           else m.get("tauA_shaft")) or 0.0
    if tau <= 0:
        msgs.append("The shaft has no allowable shear stress, so the "
                    "minimum shaft diameter is not worked out.")
        return
    k_life = float(m.get("Kf", 1.0))
    if m.get("joint", JOINT_FIXED) != JOINT_FIXED:
        k_life = float(m.get("Kw", 1.0))
    d = min_shaft_diameter(float(m.get("torque", 0.0)),
                           float(m.get("Ka", 1.0)), float(m.get("Sv", 1.5)),
                           float(tau), k_life,
                           float(m.get("dh", 0.0) or 0.0))
    if d is not None:
        rows["dmin"] = d


def check(m):
    """Run the chosen method on the spline in force.

    Returns {"rows", "geom", "msgs", "ok", "fatal", "method"}: rows the
    method's results (a row with no value is left out, never zero), geom
    the spline's dimensions, ok whether every check made passes, fatal
    whether the spline cannot even be built.
    """
    msgs = []
    g = geometry(m)
    if isinstance(g, str):
        return {"rows": {}, "geom": {}, "msgs": [g], "ok": False,
                "fatal": True, "method": m.get("method")}
    geom = _geom_rows(m, g)
    run = runout_length(m, g)
    if isinstance(run, str):
        return {"rows": {}, "geom": geom, "msgs": [run], "ok": False,
                "fatal": True, "method": m.get("method")}
    if float(m.get("cutter_r", 0.0) or 0.0) > 0:
        geom["runout"] = run
    if g.get("D_Fe") is not None and g["D_Fe"] < g["D_ie"]:
        msgs.append("The form diameter %.4g mm falls below the shaft's "
                    "root %.4g mm; the involute is not complete there."
                    % (g["D_Fe"], g["D_ie"]))
    method = m.get("method", METHOD_COMMON)
    if method not in methods_for(m.get("itype")):
        msgs.append("%s is not offered for %s, so the Common Method is "
                    "used." % (method, g["type"]))
        method = METHOD_COMMON
    rows = {}
    _dmin(m, method, rows, msgs)
    lf = float(m.get("l", 0.0)) - run
    ok = True
    if method == METHOD_COMMON:
        cm = common_model(m, g)
        p = _spl.pressure(cm, lf)
        if isinstance(p, str):
            msgs.append(p)
            return {"rows": rows, "geom": geom, "msgs": msgs, "ok": False,
                    "fatal": False, "method": method}
        rows["lf"] = lf
        rows["p"] = p
        rows["ds"] = 0.5 * (g["D_ee"] + g["D_ii"])
        rows["hst"] = g["h_eng"]
        rows["klife"] = _spl.life_factor(cm)[0]
        got = _spl.min_length(cm)
        if not isinstance(got, str):
            rows["lmin"] = got[0]
            rows["pd"] = got[1]
        sv = float(m.get("Sv", 1.5))
        for side in ("shaft", "hub"):
            pdv = m.get("pD_" + side) or 0.0
            if pdv > 0 and p > 0:
                rows["s_" + side] = pdv / p
                if rows["s_" + side] < sv:
                    ok = False
                    msgs.append("The %s flank pressure %.4g MPa against an "
                                "allowable %.4g MPa gives a safety of %.3g, "
                                "below the %.3g asked for."
                                % (side, p, pdv, rows["s_" + side], sv))
        if "s_shaft" not in rows and "s_hub" not in rows:
            ok = False
            msgs.append("Neither material has an allowable pressure, so "
                        "the pressure is not checked.")
    elif method == METHOD_ANSI:
        r = ansi_method(m, g, lf)
        if isinstance(r, str):
            msgs.append(r)
            return {"rows": rows, "geom": geom, "msgs": msgs, "ok": False,
                    "fatal": False, "method": method}
        rows["lf"] = r["Lf"]
        for key in ("ss_root", "ss_pitch", "sc", "st", "h", "tw", "s1",
                    "s2", "s3", "r2"):
            if key in r:
                rows[key] = r[key]
        tau, sc, st = ansi_allowables(m)
        crowned = (m.get("joint") == JOINT_CROWNED)
        for key, stress, allow, what in (
                ("k_root", "ss_root", tau, "shear under the roots"),
                ("k_pitch", "ss_pitch", tau, "shear at the pitch line"),
                ("k_comp", "sc", sc, "%s compressive stress"
                 % ("crowned" if crowned else "flank")),
                ("k_burst", "st", st, "total bursting stress")):
            if stress not in rows:
                continue
            if allow <= 0:
                msgs.append("There is no allowable for the %s, so it is "
                            "worked out but not checked." % what)
                continue
            rows[key] = allow / rows[stress]
            if rows[key] < 1.0:
                ok = False
                msgs.append("The %s, %.4g MPa, is over its %.4g MPa "
                            "allowable." % (what, rows[stress], allow))
        if "st" not in rows:
            msgs.append("No hub outside diameter is given, so the bursting "
                        "stresses are not worked out.")
        lm = ansi_min_length(m, g)
        if isinstance(lm, str):
            msgs.append(lm)
        else:
            rows["lmin"] = lm
        if not any(k in rows for k in ("k_root", "k_pitch", "k_comp",
                                       "k_burst")):
            ok = False
    else:
        r = metric_method(m, g, lf)
        if isinstance(r, str):
            msgs.append(r)
            return {"rows": rows, "geom": geom, "msgs": msgs, "ok": False,
                    "fatal": False, "method": method}
        rows["lf"] = lf
        for key in ("sigma", "p", "h", "hn", "L1", "L2"):
            if key in r:
                rows[key] = r[key]
        sd = float(m.get("sigmaD", 0.0) or 0.0)
        pd = float(m.get("pD_metric", 0.0) or 0.0)
        if pd > 0:
            rows["pd"] = pd
            rows["k_press"] = pd / r["p"]
            if rows["k_press"] < 1.0:
                ok = False
                msgs.append("The flank pressure %.4g MPa is over the %.4g "
                            "MPa allowed." % (r["p"], pd))
        else:
            ok = False
            msgs.append("No allowable pressure is set in the Loading "
                        "Conditions - Metric dialog, so the pressure is "
                        "not checked.")
        if sd > 0:
            rows["k_bend"] = sd / r["sigma"]
            if rows["k_bend"] < 1.0:
                ok = False
                msgs.append("The bending stress %.4g MPa is over the %.4g "
                            "MPa allowed." % (r["sigma"], sd))
        else:
            msgs.append("No allowable bending stress is given for the "
                        "shaft, so the bending check is not made. CSN 01 "
                        "4950 takes it from its own material tables, "
                        "which are not on the help pages - enter it from "
                        "yours.")
        Ls = [r[k] for k in ("L1", "L2") if k in r]
        if Ls:
            rows["lmin"] = max(Ls)
        Dn = g["D_ee"]
        if not (0.8 * Dn - 1e-9 <= lf <= 1.6 * Dn + 1e-9):
            msgs.append("CSN 01 4950 recommends a length of 0.8 to 1.6 "
                        "times the spline diameter, %.4g to %.4g mm here; "
                        "%.4g mm is outside it."
                        % (0.8 * Dn, 1.6 * Dn, lf))
    if "dmin" in rows and rows["dmin"] > g["D_ie"] + 1e-9:
        ok = False
        msgs.append("The shaft needs %.4g mm in torsion but its root "
                    "diameter is %.4g mm." % (rows["dmin"], g["D_ie"]))
    if ok:
        msgs.append("The spline passes every check the %s makes."
                    % method)
    return {"rows": rows, "geom": geom, "msgs": msgs, "ok": ok,
            "fatal": False, "method": method}


def ansi_min_length(m, g):
    """The shortest spline that passes every length-dependent ANSI check,
    by bisection on the length; or a string saying why no length can.

    Root shear and the centrifugal stress do not depend on the length -
    if either fails, no length helps, and that is what the message says.
    With a maximum effective length the three L_f stresses stop falling
    at L_e, which can also leave no answer."""
    tau, sc, st = ansi_allowables(m)
    if tau <= 0 and sc <= 0 and st <= 0:
        return "There are no ANSI allowables, so no length is designed."

    def passes(L):
        r = ansi_method(m, g, L)
        if isinstance(r, str):
            return None
        for stress, allow in (("ss_pitch", tau), ("sc", sc), ("st", st)):
            if allow > 0 and stress in r and r[stress] > allow:
                return False
        return True

    r0 = ansi_method(m, g, 1.0)
    if isinstance(r0, str):
        return r0
    if tau > 0 and r0["ss_root"] > tau:
        return ("The shear under the roots, %.4g MPa, is over its %.4g MPa "
                "allowable at any length - it does not depend on the "
                "length. A bigger spline is needed." % (r0["ss_root"], tau))
    if st > 0 and "s2" in r0 and r0["s2"] / float(m.get("Kf", 1.0)) >= st:
        return ("The centrifugal stress alone takes the hub past its "
                "tensile allowable at this speed - no length helps.")
    hi = 1.0
    for _ in range(60):
        ok = passes(hi)
        if ok:
            break
        hi *= 2.0
        if hi > 1.0e6:
            return ("No length up to a kilometre passes - the effective "
                    "length cap holds the stresses up.")
    else:
        return "No length passes."
    lo = 0.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mid <= 0:
            break
        if passes(mid):
            hi = mid
        else:
            lo = mid
    return hi


def min_length(m):
    """(L_min, message) for the method in force, or (None, reason)."""
    g = geometry(m)
    if isinstance(g, str):
        return None, g
    method = m.get("method", METHOD_COMMON)
    if method not in methods_for(m.get("itype")):
        method = METHOD_COMMON
    if method == METHOD_COMMON:
        got = _spl.min_length(common_model(m, g))
        if isinstance(got, str):
            return None, got
        return got[0], ("The Common Method needs %.4g mm, set by the %s's "
                        "allowable pressure." % (got[0], got[2]))
    if method == METHOD_ANSI:
        got = ansi_min_length(m, g)
        if isinstance(got, str):
            return None, got
        return got, "The ANSI checks need %.4g mm." % got
    r = metric_method(m, g, 1.0)
    if isinstance(r, str):
        return None, r
    Ls = [(r[k], k) for k in ("L1", "L2") if k in r]
    if not Ls:
        return None, ("Neither an allowable bending stress nor an allowable "
                      "pressure is set, so no length is designed.")
    L, which = max(Ls)
    return L, ("CSN 01 4950 needs %.4g mm, set by %s."
               % (L, "bending (L1)" if which == "L1" else "pressure (L2)"))


def design_length(m):
    """Length Design: the minimum length rounded up to a whole mm plus
    whatever run-out the spline has. Returns (length, message) or (None,
    reason)."""
    L, msg = min_length(m)
    if L is None:
        return None, msg
    g = geometry(m)
    run = runout_length(m, g)
    if isinstance(run, str):
        return None, run
    # Rounded up as a whole: the bearing part must reach L, so the total
    # is the first whole millimetre at or past L plus the run-out.
    want = float(math.ceil(L + run - 1e-9))
    tail = ""
    if run > 0:
        tail = (" %.4g mm of it is the %s and does not bear."
                % (run, "cutter's run-out"
                   if float(m.get("cutter_r", 0.0) or 0.0) > 0
                   else "run-out"))
    return want, ("%s The spline length is set to %g mm.%s"
                  % (msg, want, tail))


def suggest_for_face(m, d_face):
    """The spline of the current type and module that fits a shaft face
    d_face [mm] across, as a dict of model keys, or None.

    Module standards: the most teeth whose major diameter is inside the
    face. Shift standards: the face IS the nominal diameter, and the
    tooth count is the one that keeps the profile shift between -0.05 and
    +0.45 - z = ceil(D / m - 2). Pitch standards: the most teeth whose
    major diameter (N + 1) / P is inside the face."""
    t = type_info(m.get("itype"))
    if t is None or d_face <= 0:
        return None
    if t["family"] == FAMILY_PITCH:
        P = pitch_value(m.get("pitch"))
        if P is None:
            return None
        z = int(math.floor(d_face / _IN * P - 1.0 + 1e-9))
        out = {"z": z}
    elif t["family"] == FAMILY_SHIFT:
        mod = float(m.get("m", 0.0))
        if mod <= 0:
            return None
        z = int(math.ceil(d_face / mod - 2.0 - 1e-9))
        out = {"z": z, "D_nom": float(d_face)}
    else:
        mod = float(m.get("m", 0.0))
        if mod <= 0:
            return None
        add = ISO_ADDENDUM[t["alpha"]]
        z = int(math.floor(d_face / mod - 2.0 * add + 1e-9))
        out = {"z": z}
    if out["z"] < Z_MIN or out["z"] > Z_MAX:
        return None
    trial = dict(m)
    trial.update(out)
    if isinstance(geometry(trial), str):
        return None
    return out


# --------------------------------------------------------------------------
# Defaults
# --------------------------------------------------------------------------

def defaults():
    """A joint that opens passing: an ISO 4156 30-degree flat-root spline,
    module 2 with 22 teeth (pitch diameter 44 mm, major 46 mm, root
    41 mm), 32 mm long, carrying the parallel spline's own 30 kW at
    1150 rpm on the Common Method. Twenty teeth would leave a 37 mm root
    under a shaft that needs 37.5 mm in torsion, and a generator that
    opens red teaches nothing about which control to move."""
    m = {
        "itype": _type_name(STD_ISO, 30.0, ROOT_FLAT),
        "m": 2.0, "z": 22, "pitch": "12/24", "D_nom": 46.0,
        "l": 32.0, "runout": 0.0,
        "fit": "H/h", "tol_class": 5, "dev_shaft": "f",
        "grade_shaft": 8, "grade_hub": 9, "centering": CENTER_SIDES,
        "pin_user": False, "pin_d": 0.0,
        "ansi_spline": SPLINE_STRAIGHT,
        "method": METHOD_COMMON, "calc": CALC_CHECK,
        "load": LOAD_PS_T, "power": 30.0, "speed": 1150.0, "torque": 0.0,
        "dh": 0.0, "Doi": 85.0, "Le_on": False, "Le": 0.0,
        "Sv": 1.5,
        "joint": JOINT_FIXED, "drive": KA_DRIVES[0], "driven": KA_LOADS[0],
        "Ka": ka(KA_DRIVES[0], KA_LOADS[0]),
        "cycles": 1.0e6, "direction": KF_DIRECTIONS[0],
        "Kf": kf(1.0e6, KF_DIRECTIONS[0]),
        "revs": 1.0, "Kw": kw(1.0), "Km": KM_DEFAULT, "Ks": KS_COMMON,
        "crown_A": CROWN_A_DEFAULT,
        "mat_shaft": "Quenched alloy steel 42CrMo4",
        "mat_hub": "Structural steel E335 (St 60)",
        "pD_shaft": None, "pD_hub": None,
        "tauA_shaft": None, "tauA_hub": None,
        "ansi_shaft": "Steel 302-351 HB (33-38 HRC)",
        "ansi_hub": "Steel 230-260 HB",
        "ansi_tau_shaft": None, "ansi_sc_shaft": None, "ansi_sc_hub": None,
        "ansi_st_hub": None,
        "mjoint": MJ_FIXED, "mcond": "Medium", "mflank": "Non-hardened",
        "pD_metric": None, "sigmaD": 0.0,
        "shaft_source": NEW_GROOVE, "gen_shaft": True, "gen_hub": True,
        "cutter_r": 0.0,
    }
    seed_materials(m)
    rng = metric_pd_range(m["mjoint"], m["mcond"], m["mflank"])
    m["pD_metric"] = rng[0] if rng else None
    resolve_load(m)
    return m


def seed_materials(m):
    """Fill every allowable from its database row."""
    ms = material(m.get("mat_shaft"))
    mh = material(m.get("mat_hub"))
    if ms:
        m["pD_shaft"] = ms["pD"]
        m["tauA_shaft"] = ms["tauA"]
    if mh:
        m["pD_hub"] = mh["pD"]
        m["tauA_hub"] = mh["tauA"]
    seed_ansi(m)


def seed_ansi(m):
    crowned = (m.get("joint") == JOINT_CROWNED)
    col = "sc_crowned" if crowned else "sc_straight"
    a_s = ansi_material(m.get("ansi_shaft"))
    a_h = ansi_material(m.get("ansi_hub"))
    if a_s:
        m["ansi_tau_shaft"] = a_s["tau"]
        m["ansi_sc_shaft"] = a_s[col]
    if a_h:
        m["ansi_sc_hub"] = a_h[col]
        m["ansi_st_hub"] = a_h["st"]
