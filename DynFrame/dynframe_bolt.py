# -*- coding: utf-8 -*-
"""dynframe_bolt - the engine behind the Bolted Connection Component
Generator.

Autodesk Inventor's Bolted Connection generator (Design tab > Fasten >
Bolted Connection) places a fastener stack - bolt, washers, holes, nut -
and designs or checks a PRESTRESSED bolted connection loaded by an axial
force, a tangential force or both. Its help pages give, and this module
follows:

  * four strength calculations: Bolt Diameter Design, Bolt Number Design,
    Bolt Material Design and Check Calculation;
  * the inputs - maximum axial force F_a, maximum tangent force F_t, the
    tightness factor, the force input factor n, the joint friction factor
    f, the required safety k_s, the plates' modulus E_2, the functional
    width L, the number of bolts z, the thread d x p with its mean and
    minimum diameters d_s and d_min, the bolt's yield strength S_y,
    modulus E_1 and allowable thread pressure p_A, and the thread and
    head friction factors f_1 and f_2;
  * the formulas of "Basic Calculations for Bolted Connections":

        F_max = k/z (F_a + F_t/f)                       working force
        F_o   = F_max - c_2/(c_1 + c_2) F_a/z           prestress
        c_10  = (L + 0.8 d) / (E_1 pi d_s^2/4)          bolt
        c_20  = L / (E_2 pi/4 ((1.5 d + L/a)^2 - 1.05 d^2))   plates
        c_1 = c_10 + (1 - n) c_20,   c_2 = n c_20
        M_u   = F_o [d_2/2 tan(...) + 0.7 d f_2]        tightening moment
        sigma_t = 4 F_o/(pi d_min^2),  sigma_max = 4 F_max/(pi d_min^2)
        sigma_red = sqrt(sigma_t^2 + 3 tau_k^2)
        p_c = 4 F_max / (pi (d^2 - D_1^2) 0.8 d/p)

    and the check sigma_red <= S_y/k_s, sigma_max <= S_y/k_s, p_c <= p_A;
  * the tables behind the dialogs: joint friction, thread friction, the
    force input factor and the allowable thread pressure;
  * the fatigue calculation: an endurance limit sigma_e = sigma'_e k_e k_f
    with sigma'_e ~ 0.4 S_u, a finite-life limit below 10^6 cycles, mean
    and upper loads F_m = (F_h + F_n)/2, F_a = (F_h - F_n)/2, a dynamic
    stroke factor, Haigh diagrams (modified Goodman, Gerber, virtual mean
    stress with sigma_F = sigma_e/psi) and the safety n_c = sigma_A/sigma_a.

Four things on those pages are wrong or missing, and each is handled
here with its reason in the function that carries it and its proof in
validate.py:

  1. The torsion stress in the bolt is printed as tau_k = 16 M_u/(pi
     d_min^3), with M_u the WHOLE tightening moment. The 0.7 d f_2 part of
     M_u is friction under the head or nut: it is reacted by the plate
     the turning part bears on and never passes through the shank. The
     shank carries the thread torque M_G alone (a free body of either the
     nut or the bolt shows it), so tau_k = 16 M_G/(pi d_min^3). As printed
     it roughly doubles tau and reports a bolt yielding at tightening that
     is not (check).
  2. The thread term is printed tan(p/(pi d_2) + f_1/cos 30), adding the
     TANGENTS of the lead angle and the friction angle as if they were the
     angles. The helix-and-friction relation is tan(gamma + rho') with
     tan gamma = p/(pi d_2) and tan rho' = f_1/cos 30; the printed form is
     its small-angle version, 0.7 % low at f_1 = 0.14 and worse as the
     friction rises. The exact one is used (thread_torque).
  3. The tightness factor is given three ways: "Psi = 1.2 to 2.2" (2014),
     "Psi = 0.5 to 1.5" (2026) and, on the Factors Reference page,
     k = 1 + Psi with the ADDITIONAL factor Psi = 0.5 to 1.5. The joint
     diagram settles it: the clamp left under load is drawn as Psi F, so
     F_max = F + Psi F = k F and the field the formula reads is k. Its
     floor is 1, at which the joint is on the point of opening.
  4. The allowable-pressure table prints "250K" for a class 12.9 bolt in
     a steel nut. Every other steel entry is 0.21 to 0.23 of the class's
     yield strength and 250 MPa is 0.231 of 1080: it is 250, and the K is
     the "12K" column heading leaking into the cell.

What the pages leave out is supplied and said: the finite-life fatigue
limit (Basquin's line from 0.9 S_u at 10^3 cycles to sigma_e at 10^6), the
recommended dynamic stroke factors (the application factors of ISO
6336-1), and the bolt's mean and upper fatigue stresses, which are read
off the joint diagram with the preload held - the static formulas with
F_o fixed - not by redesigning the preload at each load.

Units: N, mm, MPa (N/mm2); moments in N.mm inside, N.m on the panel.
Nothing here imports FreeCAD, so validate.py can check it as it stands.
"""

import math

SQ3 = math.sqrt(3.0)
COS30 = math.cos(math.radians(30.0))
_IN = 25.4

# --------------------------------------------------------------------------
# Threads - the Thread group of the Design tab
# --------------------------------------------------------------------------

THREAD_ISO = "ISO Metric profile"
THREAD_UN = "ANSI Unified Screw Threads"
THREAD_TYPES = (THREAD_ISO, THREAD_UN)

# ISO 261 coarse series: designation, d [mm], P [mm].
ISO_COARSE = (
    ("M3", 3.0, 0.5), ("M4", 4.0, 0.7), ("M5", 5.0, 0.8), ("M6", 6.0, 1.0),
    ("M8", 8.0, 1.25), ("M10", 10.0, 1.5), ("M12", 12.0, 1.75),
    ("M14", 14.0, 2.0), ("M16", 16.0, 2.0), ("M18", 18.0, 2.5),
    ("M20", 20.0, 2.5), ("M22", 22.0, 2.5), ("M24", 24.0, 3.0),
    ("M27", 27.0, 3.0), ("M30", 30.0, 3.5), ("M33", 33.0, 3.5),
    ("M36", 36.0, 4.0), ("M39", 39.0, 4.0), ("M42", 42.0, 4.5),
    ("M45", 45.0, 4.5), ("M48", 48.0, 5.0), ("M52", 52.0, 5.0),
    ("M56", 56.0, 5.5), ("M60", 60.0, 5.5), ("M64", 64.0, 6.0))

# ASME B1.1 coarse series (UNC): designation, d [in], threads per inch.
UNC = (
    ("#4-40 UNC", 0.1120, 40.0), ("#5-40 UNC", 0.1250, 40.0),
    ("#6-32 UNC", 0.1380, 32.0), ("#8-32 UNC", 0.1640, 32.0),
    ("#10-24 UNC", 0.1900, 24.0), ("#12-24 UNC", 0.2160, 24.0),
    ("1/4-20 UNC", 0.2500, 20.0), ("5/16-18 UNC", 0.3125, 18.0),
    ("3/8-16 UNC", 0.3750, 16.0), ("7/16-14 UNC", 0.4375, 14.0),
    ("1/2-13 UNC", 0.5000, 13.0), ("9/16-12 UNC", 0.5625, 12.0),
    ("5/8-11 UNC", 0.6250, 11.0), ("3/4-10 UNC", 0.7500, 10.0),
    ("7/8-9 UNC", 0.8750, 9.0), ("1-8 UNC", 1.0000, 8.0),
    ("1 1/8-7 UNC", 1.1250, 7.0), ("1 1/4-7 UNC", 1.2500, 7.0),
    ("1 3/8-6 UNC", 1.3750, 6.0), ("1 1/2-6 UNC", 1.5000, 6.0))

# The 60-degree basic profile is common to ISO 68-1 and ASME B1.1, so the
# internal thread's minor diameter and the pitch diameter are the same
# fractions of the fundamental triangle H = sqrt(3)/2 P for both:
#   D_1 = d - 2 (5/8) H = d - 1.082532 P   (the page's 1.082531)
#   d_2 = d - 2 (3/8) H = d - 0.649519 P
# The EXTERNAL thread's root differs: ISO 724 rounds it H/6 below D_1,
# d_3 = d - 2 (17/24) H = d - 1.226869 P; ASME's UNR root sits H/8
# below D_1, d_3 = d - 2 (3/4) H = d - 1.299038 P - which is what makes
# ASME's stress-area formula (d - 0.9743 P) the mean of d_2 and d_3.
K_D1 = 5.0 * SQ3 / 8.0
K_D2 = 3.0 * SQ3 / 8.0
K_D3 = {THREAD_ISO: 17.0 * SQ3 / 24.0, THREAD_UN: 3.0 * SQ3 / 4.0}


def thread_series(ttype):
    """[(designation, d mm, P mm)] of a thread type, ascending."""
    if ttype == THREAD_UN:
        return [(n, d * _IN, _IN / tpi) for n, d, tpi in UNC]
    return [(n, d, p) for n, d, p in ISO_COARSE]


def thread_names(ttype):
    return [n for n, _d, _p in thread_series(ttype)]


def thread_lookup(ttype, name):
    for n, d, p in thread_series(ttype):
        if n == name:
            return d, p
    return None


def thread_geometry(d, p, ttype=THREAD_ISO):
    """The diameters of a d x p thread [mm].

    D1  the internal (nut) thread's minor diameter, which bounds the
        bearing annulus of the thread pressure;
    d2  the pitch diameter, on which the thread torque acts;
    d3  the external thread's minor (root) diameter: the bolt's weakest
        section and the default minimum bolt diameter d_min;
    ds  the mean of d2 and d3, whose circle is the tensile stress area
        A_s of ISO 898-1 and ASME B1.1 - the default mean bolt diameter."""
    d = float(d)
    p = float(p)
    k3 = K_D3.get(ttype, K_D3[THREAD_ISO])
    D1 = d - K_D1 * p
    d2 = d - K_D2 * p
    d3 = d - k3 * p
    ds = 0.5 * (d2 + d3)
    return {"d": d, "p": p, "D1": D1, "d2": d2, "d3": d3, "ds": ds,
            "As": math.pi / 4.0 * ds * ds}


# --------------------------------------------------------------------------
# Materials - Bolt Material and Plates Material
# --------------------------------------------------------------------------

# The allowable thread pressure table, "Allowable Pressure in Threads of
# Bolted Connections": the strength class of the bolt (CSN and ISO names
# side by side) against the nut material, p_A in MPa. "250K" in the steel
# row is 250 - see the module notes.
PA_CLASSES = ("3.6", "4.6", "4.8", "5.6", "5.8", "6.8", "6.9", "8.8",
              "10.9", "12.9")
PA_CSN = ("4A", "4D", "4S", "5D", "5S", "6S", "6G", "8G, 8E", "10K, 10G",
          "12K")
NUT_STEEL = "steel"
NUT_CAST = "gray cast iron"
NUT_LIGHT = "light alloys"
NUT_MATERIALS = (NUT_STEEL, NUT_CAST, NUT_LIGHT)
PA_TABLE = {
    NUT_STEEL: (40.0, 50.0, 75.0, 70.0, 90.0, 110.0, 120.0, 150.0, 200.0,
                250.0),
    NUT_CAST: (25.0, 30.0, 45.0, 40.0, 55.0, 70.0, 80.0, 90.0, 125.0,
               150.0),
    NUT_LIGHT: (18.0, 20.0, 30.0, 27.0, 35.0, 45.0, 50.0, 60.0, 80.0,
                90.0),
}

E_STEEL = 206000.0


def class_strengths(cls):
    """(R_m, R_e) of a property class, read off its NAME.

    ISO 898-1 names a class by two numbers whose meaning is the data: the
    first is a hundredth of the nominal tensile strength and the product
    of the two, times ten, is the nominal yield strength - 8.8 is 800 MPa
    and 640 MPa, 10.9 is 1000 and 900. Nothing is tabulated that the name
    already says."""
    a, b = str(cls).split(".")
    a = float(a)
    b = float(b)
    return 100.0 * a, 10.0 * a * b


def allowable_thread_pressure(cls, nut=NUT_STEEL):
    row = PA_TABLE.get(nut, PA_TABLE[NUT_STEEL])
    if cls in PA_CLASSES:
        return row[PA_CLASSES.index(cls)]
    return None


def bolt_materials():
    """The bolt material database: one row per strength class of the
    allowable-pressure table, ascending in yield strength - the order Bolt
    Material Design walks."""
    out = []
    for cls in PA_CLASSES:
        Rm, Re = class_strengths(cls)
        out.append({"name": "Steel, class %s" % cls, "cls": cls,
                    "Su": Rm, "Sy": Re, "E": E_STEEL})
    out.sort(key=lambda r: (r["Sy"], r["Su"]))
    return out


BOLT_MATERIALS = bolt_materials()


def bolt_material(name):
    for r in BOLT_MATERIALS:
        if r["name"] == name:
            return r
    return None


# The plates: their modulus and the cone factor a the plates formula
# takes for them - "for steel a = 10, for cast iron a = 8, for aluminum
# and its alloys a = 6" - and the nut-material row of the allowable
# pressure table they stand for when the bolt is screwed into them.
PLATE_MATERIALS = (
    {"name": "Steel", "E": E_STEEL, "a": 10.0, "nut": NUT_STEEL},
    {"name": "Gray cast iron", "E": 110000.0, "a": 8.0, "nut": NUT_CAST},
    {"name": "Aluminum alloy", "E": 70000.0, "a": 6.0, "nut": NUT_LIGHT},
)


def plate_material(name):
    for r in PLATE_MATERIALS:
        if r["name"] == name:
            return r
    return None


def cone_factor(E2):
    """a for a plate material typed by its modulus alone: the page gives
    a = 10 for steel, 8 for cast iron and 6 for aluminium alloys, and the
    three are told apart by stiffness - steels above 150 GPa, cast irons
    from 90 GPa, light alloys below."""
    E2 = float(E2)
    if E2 >= 150000.0:
        return 10.0
    if E2 >= 90000.0:
        return 8.0
    return 6.0


def nut_row_for(E2):
    a = cone_factor(E2)
    return {10.0: NUT_STEEL, 8.0: NUT_CAST}.get(a, NUT_LIGHT)


# --------------------------------------------------------------------------
# The factor tables behind the Calculation tab's buttons
# --------------------------------------------------------------------------

# "Friction Factor for Bolted Connections": material pair, non-lubricated,
# lubricated. The page prints "steel - brass" twice with different
# figures; both rows are kept as printed and the second is marked.
JOINT_FRICTION = (
    ("steel - steel", "0.8", "0.16"),
    ("steel - cast iron", "0.4", "0.21"),
    ("steel - brass", "0.35", "0.19"),
    ("steel - brass (printed twice)", "0.13", "0.16"),
    ("cast iron - cast iron", "1", "0.15 - 0.20"),
    ("cast iron - bronze", "0.25", "0.08"),
    ("bronze - bronze", "0.25", "0.10"),
    ("aluminum - aluminum", "1.35", "0.30"),
    ("copper - copper", "1", "0.08"),
    ("steel - plexiglas", "0.4 - 0.5", "0.4 - 0.5"),
    ("plexiglas - plexiglas", "0.8", "0.8"),
)

# "Friction Factor in Thread F1": thread surface, non-lubricated,
# lubricated. The same coatings are on the head's or the nut's bearing
# face, which is why the head friction dialog offers this table too.
THREAD_FRICTION = (
    ("black or phosphate coating", "0.14 to 0.21", "0.12 to 0.15"),
    ("galvanic zinc coating", "0.13 to 0.18", "0.12 to 0.17"),
    ("cadmium plating", "0.08 to 0.12", "0.08 to 0.11"),
)

# "Force Input Factor n": where the working load enters the plates, as a
# fraction L_F / L of the functional width.
FORCE_INPUT = (
    (1.0, "n = 1 (L_F = L): the load enters under the head and the nut"),
    (0.75, "n = 0.75 (L_F = 0.75 L)"),
    (0.5, "n = 0.5 (L_F = 0.5 L): the load enters at mid-depth"),
    (0.25, "n = 0.25 (L_F = 0.25 L): the load enters near the joint "
           "face"),
)

TIGHTNESS_NOTE = (
    "Tightness factor k = 1 + Psi. With a prestressed connection a gap "
    "between the plates is undesirable, and Psi - the additional "
    "tightness factor, 0.5 to 1.5 - is the clamp kept under load as a "
    "fraction of the working force. Recommended k: 1.5 for bigger bolts, "
    "2.5 for smaller ones. k = 1 ignores it: the joint is designed to be "
    "on the point of opening.")


def table_value(cell, mode="low"):
    """A figure out of a printed cell: a single number, or a range
    "a - b" / "a to b" read at its low end (mode "low") or its middle
    ("mid"). The low end is the safe reading of a JOINT friction factor -
    slip is what it guards against; the middle is the fair reading of a
    thread or head friction factor, whose scatter runs both ways."""
    s = str(cell).replace(" to ", "-").replace(" ", "")
    parts = [x for x in s.split("-") if x]
    try:
        vals = [float(x) for x in parts]
    except ValueError:
        return None
    if not vals:
        return None
    if len(vals) == 1 or mode == "low":
        return vals[0]
    return 0.5 * (vals[0] + vals[-1])


# --------------------------------------------------------------------------
# Strength calculation types
# --------------------------------------------------------------------------

CALC_DIAMETER = "Bolt Diameter Design"
CALC_NUMBER = "Bolt Number Design"
CALC_MATERIAL = "Bolt Material Design"
CALC_CHECK = "Check Calculation"
CALC_TYPES = (CALC_DIAMETER, CALC_NUMBER, CALC_MATERIAL, CALC_CHECK)

CONN_THROUGH = "Through All"
CONN_BLIND = "Blind Connection"
CONN_TYPES = (CONN_THROUGH, CONN_BLIND)

Z_MAX = 200

RESULT_ROWS = (
    ("d", "Thread Parameter", "d", "mm"),
    ("p", "Thread Pitch", "p", "mm"),
    ("ds", "Mean Bolt Diameter", "d_s", "mm"),
    ("dmin", "Minimum Bolt Diameter", "d_min", "mm"),
    ("dc", "Calculated Minimum Thread Diameter", "d_c", "mm"),
    ("Fo", "Prestress Force", "F_v", "N"),
    ("Fmax", "Working Force", "F_max", "N"),
    ("Mu", "Required Tightening Moment", "M_u", "N.m"),
    ("z", "Bolt Number", "z", "-"),
    ("sig_t", "Tensile Stress", "sigma_t", "MPa"),
    ("tau_k", "Torsions Stress", "tau_k", "MPa"),
    ("sig_red", "Reduced Stress", "sigma_red", "MPa"),
    ("sig_max", "Stress from Maximum Force", "sigma_max", "MPa"),
    ("pc", "Thread Pressure", "p_c", "MPa"),
)

EXTRA_ROWS = (
    ("allow", "Allowable stress S_y / k_s", "sigma_A", "MPa"),
    ("c1", "Bolt yielding constant", "c_1", "mm/N"),
    ("c2", "Plates yielding constant", "c_2", "mm/N"),
    ("Phi", "Share of F_a/z reaching the bolt, c_2/(c_1 + c_2)", "Phi",
     "-"),
    ("a", "Cone factor of the plates", "a", "-"),
    ("FK", "Clamping force left under load", "F_K", "N"),
    ("slip", "Safety against slip, F_K f z / F_t", "k_slip", "-"),
    ("MG", "Thread torque (twists the shank)", "M_G", "N.m"),
    ("MK", "Head friction torque (does not)", "M_K", "N.m"),
    ("tau_printed", "Torsion as printed, from all of M_u", "tau_u",
     "MPa"),
    ("D1", "Nut thread minor diameter", "D_1", "mm"),
    ("d2", "Pitch diameter", "d_2", "mm"),
)


def defaults():
    """The model the generator opens on: an M10 class 8.8 through
    connection of four bolts clamping 30 mm of steel, with an axial force
    and a tangent force both present, so every formula has something to
    act on - and it opens passing."""
    mat = bolt_material("Steel, class 8.8")
    return {
        # Design tab
        "conn": CONN_THROUGH,
        "placement": "Concentric",
        "ttype": THREAD_ISO,
        "thread": "M10",
        # Calculation tab
        "calc_on": True,
        "calc": CALC_CHECK,
        "Fa": 20000.0, "Ft": 4000.0,
        "k": 1.5, "n": 1.0, "f": 0.16, "ks": 1.5,
        "plate_db": True, "plate": "Steel", "E2": E_STEEL,
        "L": 30.0, "L_auto": False,
        "z": 4,
        "ds_auto": True, "dmin_auto": True, "ds": 0.0, "dmin": 0.0,
        "bolt_db": True, "bolt": mat["name"], "Sy": mat["Sy"],
        "Su": mat["Su"], "E1": mat["E"],
        "pA": allowable_thread_pressure(mat["cls"], NUT_STEEL),
        "f1": 0.14, "f2": 0.14,
        # Fatigue Calculation tab
        "fat_on": False,
        "load_type": "Repeated",
        "Fa_min": 0.0,
        "eta": 1.0,
        "life": 1000,
        "nf": 1.75,
        "fmethod": "Modified Goodman",
        "psi": 0.2,
        "se_auto": True, "se_basic": 0.0,
        "ke": 1.0 / 3.0,
        "kf": 1.0,
    }


def nut_material(m):
    """The row of the allowable-pressure table the bolt's thread bears
    against: a steel nut on a through connection, the threaded plate on a
    blind one."""
    if m.get("conn") == CONN_BLIND:
        if m.get("plate_db"):
            pm = plate_material(m.get("plate"))
            if pm:
                return pm["nut"]
        return nut_row_for(m.get("E2", E_STEEL))
    return NUT_STEEL


def plate_cone(m):
    if m.get("plate_db"):
        pm = plate_material(m.get("plate"))
        if pm:
            return pm["a"]
    return cone_factor(m.get("E2", E_STEEL))


def thread_of(m):
    """(d, p, geometry) of the model's thread, or a sentence."""
    ttype = m.get("ttype", THREAD_ISO)
    dp = thread_lookup(ttype, m.get("thread"))
    if dp is None:
        return "No thread is chosen: pick a thread type and a diameter."
    d, p = dp
    g = thread_geometry(d, p, ttype)
    g["name"] = m.get("thread")
    g["ttype"] = ttype
    return g


def diameters(m, g):
    """(d_s, d_min) in force: the thread's own when the More boxes are
    ticked, the typed ones when they are cleared."""
    ds = g["ds"] if m.get("ds_auto", True) else float(m.get("ds", 0.0))
    dm = g["d3"] if m.get("dmin_auto", True) else float(m.get("dmin", 0.0))
    return ds, dm


# --------------------------------------------------------------------------
# The calculation
# --------------------------------------------------------------------------

def thread_torque(F, p, d2, f1):
    """Torque [N.mm] to turn a nut on a 60-degree thread under axial
    force F, raising the load: F (d_2/2) tan(gamma + rho').

    gamma is the lead angle on the pitch circle, tan gamma = p/(pi d_2);
    rho' the friction angle raised by the flank, tan rho' = f_1/cos 30.
    The page writes tan(p/(pi d_2) + f_1/cos 30) - the two TANGENTS added
    as if they were the angles. That is the small-angle form of this one;
    validate.py rebuilds the torque from the forces on the flank itself
    and agrees with this, not with the printed form."""
    gam = math.atan(p / (math.pi * d2))
    rho = math.atan(f1 / COS30)
    return F * 0.5 * d2 * math.tan(gam + rho)


def thread_torque_printed(F, p, d2, f1):
    return F * 0.5 * d2 * math.tan(p / (math.pi * d2) + f1 / COS30)


def head_torque(F, d, f2):
    """Friction torque under the head or nut, F f_2 0.7 d: the page's
    effective friction radius 0.7 d."""
    return F * 0.7 * d * f2


def compliances(m, g, ds):
    """(c_10, c_20, c_1, c_2, Phi, a) - the yielding constants [mm/N].

    c_10 is the bolt: its length between the head and the nut's bearing
    faces plus 0.4 d for each of them (L + 0.8 d) at the mean diameter.
    c_20 is the plates: a cylinder of outer diameter 1.5 d + L/a and bore
    sqrt(1.05) d, the cone of material the clamp spreads into. n moves
    part of the plates over to the bolt's side - the load entering inside
    the plates relieves only the plates between the two load planes -
    and Phi = c_2/(c_1 + c_2) = n c_20/(c_10 + c_20) is the share of each
    bolt's working load that reaches the bolt."""
    d = g["d"]
    L = float(m.get("L", 0.0))
    E1 = float(m.get("E1", E_STEEL))
    E2 = float(m.get("E2", E_STEEL))
    n = float(m.get("n", 1.0))
    a = plate_cone(m)
    c10 = (L + 0.8 * d) / (E1 * math.pi * ds * ds / 4.0)
    c20 = L / (E2 * math.pi / 4.0 * ((1.5 * d + L / a) ** 2
                                     - 1.05 * d * d))
    c1 = c10 + (1.0 - n) * c20
    c2 = n * c20
    return c10, c20, c1, c2, c2 / (c1 + c2), a


def _fatal(msgs, rows=None):
    return {"rows": rows or {}, "msgs": msgs, "ok": False, "fatal": True}


def check(m):
    """The strength calculation of the model as it stands. Returns
    {"rows", "msgs", "ok", "fatal", "fails"}: rows keyed as RESULT_ROWS and
    EXTRA_ROWS (a row with no value is absent, never zero), messages in
    sentences, ok when all three checks hold, fatal when nothing could be
    calculated."""
    g = thread_of(m)
    if isinstance(g, str):
        return _fatal([g])
    msgs = []
    d, p = g["d"], g["p"]
    try:
        z = int(m.get("z", 1))
    except (TypeError, ValueError):
        z = 0
    if z < 1:
        return _fatal(["The number of bolts must be 1 or more."])
    ds, dmin = diameters(m, g)
    if ds <= 0 or dmin <= 0:
        return _fatal(["The mean and the minimum bolt diameter must both "
                       "be more than zero. Tick their boxes under More to "
                       "take them from the thread."])
    if dmin > d + 1e-9:
        return _fatal(["A minimum bolt diameter of %.4g mm is more than "
                       "the %.4g mm thread it belongs to. The minimum "
                       "diameter is the bolt's weakest section; it cannot "
                       "be wider than the thread." % (dmin, d)])
    Fa = float(m.get("Fa", 0.0))
    Ft = float(m.get("Ft", 0.0))
    if Fa < 0 or Ft < 0:
        return _fatal(["Forces are entered as magnitudes: a negative "
                       "axial force would press the plates together, "
                       "which is no load on the bolt at all."])
    if Fa == 0 and Ft == 0:
        return _fatal(["With no axial and no tangent force the method "
                       "designs no prestress at all: there is nothing to "
                       "check. Enter the working loads."])
    f = float(m.get("f", 0.0))
    if Ft > 0 and f <= 0:
        return _fatal(["A tangent force is carried by friction between "
                       "the plates, and a joint friction factor of zero "
                       "carries none: no clamp is enough. Enter the joint "
                       "friction factor."])
    L = float(m.get("L", 0.0))
    if L <= 0:
        return _fatal(["The functional width - the thickness clamped - "
                       "must be more than zero."])
    k = float(m.get("k", 1.0))
    ks = float(m.get("ks", 1.0))
    Sy = float(m.get("Sy", 0.0))
    pA = float(m.get("pA", 0.0))
    if ks <= 0 or Sy <= 0:
        return _fatal(["The yield strength and the required safety factor "
                       "must both be more than zero."])
    E1 = float(m.get("E1", 0.0))
    E2 = float(m.get("E2", 0.0))
    if E1 <= 0 or E2 <= 0:
        return _fatal(["Both moduli of elasticity must be more than "
                       "zero."])
    n = float(m.get("n", 1.0))
    if not 0.0 < n <= 1.0:
        return _fatal(["The force input factor is a fraction of the "
                       "functional width: more than 0 and at most 1."])
    f1 = float(m.get("f1", 0.0))
    f2 = float(m.get("f2", 0.0))

    Fmax = k / z * (Fa + (Ft / f if Ft > 0 else 0.0))
    c10, c20, c1, c2, Phi, a = compliances(m, g, ds)
    Fo = Fmax - Phi * Fa / z
    MG = thread_torque(Fo, p, g["d2"], f1)
    MK = head_torque(Fo, d, f2)
    Mu = MG + MK
    A_min = math.pi * dmin * dmin / 4.0
    sig_t = Fo / A_min
    tau_k = 16.0 * MG / (math.pi * dmin ** 3)
    tau_pr = 16.0 * Mu / (math.pi * dmin ** 3)
    sig_red = math.sqrt(sig_t * sig_t + 3.0 * tau_k * tau_k)
    sig_max = Fmax / A_min
    ann = math.pi * (d * d - g["D1"] * g["D1"]) / 4.0
    turns = 0.8 * d / p
    pc = Fmax / (ann * turns)
    allow = Sy / ks
    FK = Fo - (1.0 - Phi) * Fa / z
    dc = math.sqrt(4.0 * ks * Fmax / (math.pi * Sy))
    rows = {"d": d, "p": p, "ds": ds, "dmin": dmin, "dc": dc, "Fo": Fo,
            "Fmax": Fmax, "Mu": Mu / 1000.0, "z": float(z), "sig_t": sig_t,
            "tau_k": tau_k, "sig_red": sig_red, "sig_max": sig_max,
            "pc": pc, "allow": allow, "c1": c1, "c2": c2, "Phi": Phi,
            "a": a, "FK": FK, "MG": MG / 1000.0, "MK": MK / 1000.0,
            "tau_printed": tau_pr, "D1": g["D1"], "d2": g["d2"]}
    if Ft > 0:
        rows["slip"] = FK * f * z / Ft
    fails = []
    # k >= 1 keeps both of these: the clamp left is (k - 1) F_a/z +
    # k F_t/(f z) and the safety against slip is k + (k - 1) F_a f/F_t.
    # Below 1 one of them gives way, and which one is the message.
    if FK < 0:
        fails.append("open")
        msgs.append("A tightness factor of %.3g designs a joint that OPENS "
                    "under the working load: the clamp left would be %.4g "
                    "N. k = 1 is the point of opening; the recommended "
                    "values are 1.5 to 2.5." % (k, FK))
    elif Ft > 0 and FK * f * z < Ft * (1.0 - 1e-12):
        fails.append("slip")
        msgs.append("A tightness factor of %.3g designs a joint that SLIPS: "
                    "the clamp left, %.4g N a bolt, carries %.4g N of the "
                    "%.4g N tangent force by friction. The recommended "
                    "values are 1.5 to 2.5." % (k, FK, FK * f * z, Ft))
    if sig_red > allow * (1.0 + 1e-12):
        fails.append("sig_red")
        msgs.append("At tightening the reduced stress %.4g MPa is above "
                    "the allowable %.4g MPa (S_y %.4g / k_s %.3g)."
                    % (sig_red, allow, Sy, ks))
    if sig_max > allow * (1.0 + 1e-12):
        fails.append("sig_max")
        msgs.append("Under the working force the bolt stress %.4g MPa is "
                    "above the allowable %.4g MPa." % (sig_max, allow))
    if pA <= 0:
        fails.append("pA")
        msgs.append("No allowable thread pressure is given, so the thread "
                    "cannot be checked.")
    elif pc > pA * (1.0 + 1e-12):
        fails.append("pc")
        msgs.append("The thread pressure %.4g MPa is above the allowable "
                    "%.4g MPa for this bolt in a %s nut thread."
                    % (pc, pA, nut_material(m)))
    if dmin < g["d3"] - 1e-9 and not m.get("dmin_auto", True):
        msgs.append("The minimum bolt diameter %.4g mm is below the "
                    "thread's root diameter %.4g mm: a reduced-shank bolt "
                    "is being calculated." % (dmin, g["d3"]))
    if tau_pr > tau_k * 1.01:
        msgs.append("The torsion is that of the thread torque M_G = %.4g "
                    "N.m. The printed formula twists the shank with the "
                    "whole tightening moment, %.4g N.m, which would read "
                    "tau = %.4g MPa: the head friction never passes "
                    "through the shank." % (MG / 1000.0, Mu / 1000.0,
                                            tau_pr))
    return {"rows": rows, "msgs": msgs, "ok": not fails, "fatal": False,
            "fails": fails, "geom": g}


# --------------------------------------------------------------------------
# The three design calculations
# --------------------------------------------------------------------------

def design_diameter(m):
    """(thread name, result, note) - the smallest thread of the type in
    force that passes with the loads, the bolt count and the material as
    they stand. The mean and minimum diameters are taken from each thread
    tried, since a typed diameter belongs to one size only."""
    ttype = m.get("ttype", THREAD_ISO)
    skipped = 0
    for name, _d, _p in thread_series(ttype):
        trial = dict(m)
        trial.update({"thread": name, "ds_auto": True, "dmin_auto": True})
        r = check(trial)
        if r.get("fatal"):
            return None, r, r["msgs"][0]
        if r["ok"]:
            note = ("Bolt Diameter Design: %s is the smallest %s thread "
                    "that passes" % (name, ttype))
            note += ("; %d smaller did not." % skipped) if skipped else "."
            return name, r, note
        skipped += 1
    return None, None, ("No thread of the %s series passes with these "
                        "loads, %d bolts and this material. Add bolts or "
                        "choose a stronger material."
                        % (ttype, int(m.get("z", 1))))


def design_number(m):
    """(z, result, note) - the fewest bolts of the size in force that
    pass."""
    for z in range(1, Z_MAX + 1):
        trial = dict(m)
        trial["z"] = z
        r = check(trial)
        if r.get("fatal"):
            return None, r, r["msgs"][0]
        if r["ok"]:
            note = ("Bolt Number Design: %d bolt%s of %s carr%s the load"
                    % (z, "" if z == 1 else "s", m.get("thread"),
                       "ies" if z == 1 else "y"))
            note += (". %d would not." % (z - 1)) if z > 1 else "."
            return z, r, note
    return None, None, ("Even %d bolts of %s do not pass. Choose a bigger "
                        "thread or a stronger material."
                        % (Z_MAX, m.get("thread")))


def design_material(m):
    """(material row, result, note) - the weakest class of the database
    that passes, with the allowable thread pressure of that class in the
    nut material in force."""
    nut = nut_material(m)
    weaker = 0
    for mat in BOLT_MATERIALS:
        trial = dict(m)
        trial.update({"bolt_db": True, "bolt": mat["name"],
                      "Sy": mat["Sy"], "Su": mat["Su"], "E1": mat["E"],
                      "pA": allowable_thread_pressure(mat["cls"], nut)})
        r = check(trial)
        if r.get("fatal"):
            return None, r, r["msgs"][0]
        if r["ok"]:
            note = ("Bolt Material Design: class %s is the weakest that "
                    "passes" % mat["cls"])
            note += ("; %d weaker did not." % weaker) if weaker else "."
            return mat, r, note
        weaker += 1
    return None, None, ("No class of the database passes: even 12.9 is "
                        "not enough for %d bolts of %s. Add bolts or "
                        "choose a bigger thread."
                        % (int(m.get("z", 1)), m.get("thread")))


def calculate(m):
    """Run the calculation type in force. Returns (result, changes) -
    changes are the model keys the design changed, for the panel to take
    over, with a note in the result's messages."""
    calc = m.get("calc", CALC_CHECK)
    changes = {}
    if calc == CALC_DIAMETER:
        name, r, note = design_diameter(m)
        if name is not None:
            changes = {"thread": name, "ds_auto": True, "dmin_auto": True}
            r = dict(r)
            r["msgs"] = [note] + list(r["msgs"])
            return r, changes
        if r is None:
            r = check(m)
            r = dict(r)
            r["msgs"] = [note] + list(r["msgs"])
            r["ok"] = False
        return r, changes
    if calc == CALC_NUMBER:
        z, r, note = design_number(m)
        if z is not None:
            changes = {"z": z}
            r = dict(r)
            r["msgs"] = [note] + list(r["msgs"])
            return r, changes
        if r is None:
            r = dict(check(m))
            r["msgs"] = [note] + list(r["msgs"])
            r["ok"] = False
        return r, changes
    if calc == CALC_MATERIAL:
        mat, r, note = design_material(m)
        if mat is not None:
            changes = {"bolt_db": True, "bolt": mat["name"],
                       "Sy": mat["Sy"], "Su": mat["Su"], "E1": mat["E"],
                       "pA": allowable_thread_pressure(mat["cls"],
                                                       nut_material(m))}
            r = dict(r)
            r["msgs"] = [note] + list(r["msgs"])
            return r, changes
        if r is None:
            r = dict(check(m))
            r["msgs"] = [note] + list(r["msgs"])
            r["ok"] = False
        return r, changes
    return check(m), changes


# --------------------------------------------------------------------------
# Fatigue
# --------------------------------------------------------------------------

LOAD_REPEATED = "Repeated"
LOAD_FLUCTUATED = "Fluctuated"
LOAD_TYPES = (LOAD_REPEATED, LOAD_FLUCTUATED)

FM_GOODMAN = "Modified Goodman"
FM_GERBER = "Gerber"
FM_VIRTUAL = "Virtual Mean Stress"
FATIGUE_METHODS = (FM_GOODMAN, FM_GERBER, FM_VIRTUAL)

# "Life of a Joint in Thousands Deflections": preset values. 1000
# thousand is 10^6 cycles, where the finite-life line meets the endurance
# limit; nothing past it is offered because nothing past it changes.
LIFE_PRESETS = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000)

# "Recommended value of dynamic stroke factor". The page gives the
# factor's use (F_max = F_m + eta F_a) but no values. These are the
# application factors of ISO 6336-1 for a uniformly running driver, by
# the shocks of the driven side - the published table for the same idea.
STROKE_FACTORS = (
    (1.00, "Uniform operation, no strokes"),
    (1.25, "Light strokes"),
    (1.50, "Moderate strokes"),
    (1.75, "Heavy strokes"),
)

# Fatigue-strength reduction factors K of threaded parts (Shigley,
# Mechanical Engineering Design, table "Fatigue stress-concentration
# factors for threaded elements"), for the Modifying Factor of Stress
# Concentration k_e = 1/K.
K_THREADS = (
    ("Classes 3.6 to 5.8 (SAE 0-2), rolled threads", 2.2),
    ("Classes 3.6 to 5.8 (SAE 0-2), cut threads", 2.8),
    ("Classes 3.6 to 5.8 (SAE 0-2), fillet under the head", 2.1),
    ("Classes 6.8 to 12.9 (SAE 4-8), rolled threads", 3.0),
    ("Classes 6.8 to 12.9 (SAE 4-8), cut threads", 3.8),
    ("Classes 6.8 to 12.9 (SAE 4-8), fillet under the head", 2.3),
)

FATIGUE_ROWS = (
    ("se", "Corrected Endurance Limit", "sigma_e", "MPa"),
    ("sF", "Virtual Mean Stress (S_e / Psi)", "sigma_F", "MPa"),
    ("sM", "Mean Fatigue Strength of the Joint", "sigma_M", "MPa"),
    ("sA", "Amplitude of Joint Fatigue Strength", "sigma_A", "MPa"),
    ("sm", "Mean Cycle Stress of the Joint", "sigma_m", "MPa"),
    ("sa", "Cycle Stress Amplitude", "sigma_a", "MPa"),
    ("nc", "Calculated Safety Degree", "n_c", "-"),
)

FATIGUE_EXTRA = (
    ("sf", "Finite-life fatigue limit at the life chosen", "sigma_f",
     "MPa"),
    ("Fh", "Upper cycle load (joint)", "F_h", "N"),
    ("Fn", "Lower cycle load (joint)", "F_n", "N"),
    ("Fm", "Mean cycle load", "F_m", "N"),
    ("Fa", "Load amplitude", "F_a", "N"),
    ("Fx", "Maximum calculated load F_m + eta F_a", "F_max", "N"),
    ("Fbm", "Mean bolt force", "F_bm", "N"),
    ("Fbh", "Upper bolt force", "F_bh", "N"),
    ("sh", "Upper cycle stress", "sigma_h", "MPa"),
    ("ph", "Pressure in the nut thread at the upper load", "p_h", "MPa"),
    ("r", "Cycle asymmetry factor sigma_n / sigma_h", "r", "-"),
    ("nf_lo", "Recommended safety at this r, from", "n_f", "-"),
    ("nf_hi", "Recommended safety at this r, to", "n_f", "-"),
    ("sy_cut", "Yield line reached first", "-", "-"),
)


def recommended_nf(r):
    """The hatched band of "Safety Factor of Fatigue Loading": n_f from 2
    to 3 for reversed and repeated loading (r <= 0), narrowing linearly to
    1.5 to 2 as the cycle asymmetry r = sigma_n/sigma_h reaches +1."""
    r = max(-1.0, min(1.0, float(r)))
    if r <= 0.0:
        return 2.0, 3.0
    return 2.0 - 0.5 * r, 3.0 - r


def finite_life(se, Su, N):
    """The finite-life fatigue limit [MPa] at N cycles. The page says it
    is calculated below 10^6 cycles but not how: Basquin's line through
    0.9 S_u at 10^3 cycles and sigma_e at 10^6 (Shigley) is used."""
    N = float(N)
    if N >= 1.0e6 or se <= 0:
        return se
    N = max(N, 1.0e3)
    hi = 0.9 * Su
    if hi <= se:
        return se
    b = -math.log10(hi / se) / 3.0
    a = hi * hi / se
    return a * N ** b


def haigh_amplitude(method, sm, se, Su, Sy, psi):
    """The amplitude the fatigue curve allows at a mean stress sm, cut by
    the yield (Langer) line sigma_a + sigma_m = S_y the Haigh charts draw.
    Used to draw the curve; the safety itself is found along the load
    line by haigh_strength."""
    if method == FM_GERBER:
        fa = se * (1.0 - (sm / Su) ** 2) if Su > 0 else 0.0
    elif method == FM_VIRTUAL:
        fa = se - psi * sm
    else:
        fa = se * (1.0 - sm / Su) if Su > 0 else 0.0
    return max(0.0, min(fa, Sy - sm))


def haigh_strength(method, q, se, Su, Sy, psi):
    """(sigma_M, sigma_A, yield_first) where the load line sigma_a = q
    sigma_m, through the origin, meets the curve. q is the ratio of the
    cycle's amplitude to its mean - the Haigh charts' load line."""
    if q <= 0:
        return Sy, 0.0, True
    if method == FM_GERBER:
        # se is reached at sm = 0; the parabola sa/se + (sm/Su)^2 = 1
        # with sa = q sm: (1/Su^2) sm^2 + (q/se) sm - 1 = 0.
        A = 1.0 / (Su * Su)
        B = q / se
        smf = (-B + math.sqrt(B * B + 4.0 * A)) / (2.0 * A)
    elif method == FM_VIRTUAL:
        # sa/se + sm/sF = 1 with sF = se/psi: sa + psi sm = se.
        smf = se / (q + psi)
    else:
        # sa/se + sm/Su = 1.
        smf = 1.0 / (q / se + 1.0 / Su)
    smy = Sy / (1.0 + q)
    if smy < smf:
        return smy, q * smy, True
    return smf, q * smf, False


def fatigue(m, r=None):
    """The fatigue check of the model, on the static result r (its
    prestress, load share and diameters). Returns {"rows", "msgs", "ok",
    "fatal"} keyed as FATIGUE_ROWS and FATIGUE_EXTRA."""
    if r is None:
        r = check(m)
    if r.get("fatal"):
        return _fatal(["The fatigue calculation needs the static one, "
                       "which did not calculate."])
    rows = r["rows"]
    z = int(rows["z"])
    Fo, Phi, dmin = rows["Fo"], rows["Phi"], rows["dmin"]
    d, p, D1 = rows["d"], rows["p"], rows["D1"]
    Fh = float(m.get("Fa", 0.0))
    Fn = (float(m.get("Fa_min", 0.0))
          if m.get("load_type") == LOAD_FLUCTUATED else 0.0)
    if Fh <= 0:
        return _fatal(["Fatigue needs a cyclic axial force, and the "
                       "maximum axial force is zero: the bolt sees its "
                       "prestress and nothing that varies."])
    if Fn < 0 or Fn > Fh:
        return _fatal(["The lower cycle load must lie between zero and "
                       "the maximum axial force (%.4g N)." % Fh])
    eta = float(m.get("eta", 1.0))
    if eta < 1.0:
        return _fatal(["A dynamic stroke factor below 1 would make strokes "
                       "lighten the load. It is 1 for no strokes and more "
                       "for strokes."])
    Fm = 0.5 * (Fh + Fn)
    Famp = 0.5 * (Fh - Fn)
    Fx = Fm + eta * Famp
    Fbm = Fo + Phi * Fm / z
    Fbh = Fo + Phi * Fx / z
    A = math.pi * dmin * dmin / 4.0
    sm = Fbm / A
    sh = Fbh / A
    sa = sh - sm
    s_lo = sm - sa
    ph = Fbh / (math.pi * (d * d - D1 * D1) / 4.0 * 0.8 * d / p)
    Su = float(m.get("Su", 0.0))
    Sy = float(m.get("Sy", 0.0))
    if Su <= 0 or Sy <= 0:
        return _fatal(["The fatigue calculation needs the bolt's ultimate "
                       "and yield strengths."])
    se0 = 0.4 * Su if m.get("se_auto", True) \
        else float(m.get("se_basic", 0.0))
    ke = float(m.get("ke", 1.0))
    kf = float(m.get("kf", 1.0))
    se = se0 * ke * kf
    if se <= 0:
        return _fatal(["The corrected endurance limit is zero: the basic "
                       "endurance limit and both factors must be more "
                       "than zero."])
    life = float(m.get("life", 1000))
    sf = finite_life(se, Su, life * 1000.0)
    psi = float(m.get("psi", 0.2))
    meth = m.get("fmethod", FM_GOODMAN)
    if meth not in FATIGUE_METHODS:
        meth = FM_GOODMAN
    q = sa / sm if sm > 0 else 0.0
    sM, sA, ycut = haigh_strength(meth, q, sf, Su, Sy, psi)
    nc = sA / sa if sa > 0 else float("inf")
    rcy = s_lo / sh if sh > 0 else 0.0
    lo, hi = recommended_nf(rcy)
    nf = float(m.get("nf", 2.0))
    out = {"se": se, "sM": sM, "sA": sA, "sm": sm, "sa": sa, "sh": sh,
           "sf": sf, "Fh": Fh, "Fn": Fn, "Fm": Fm, "Fa": Famp, "Fx": Fx,
           "Fbm": Fbm, "Fbh": Fbh, "ph": ph, "r": rcy, "nf_lo": lo,
           "nf_hi": hi}
    if meth == FM_VIRTUAL and psi > 0:
        out["sF"] = sf / psi
    if sa > 0:
        out["nc"] = nc
    msgs = []
    if ycut:
        msgs.append("The load line meets the yield line before the "
                    "fatigue curve: with this much prestress the joint's "
                    "fatigue strength is set by yield, sigma_A + sigma_M = "
                    "S_y.")
        out["sy_cut"] = 1.0
    ok = True
    if sa <= 0:
        msgs.append("The bolt stress does not vary: there is no fatigue "
                    "to check.")
    elif nc < nf:
        ok = False
        msgs.append("Fatigue: the safety degree %.3g is below the %.3g "
                    "required." % (nc, nf))
    if not lo - 1e-9 <= nf <= hi + 1e-9:
        msgs.append("The required safety degree %.3g is outside the "
                    "recommended %.3g to %.3g for a cycle asymmetry of "
                    "%.3g." % (nf, lo, hi, rcy))
    if sh >= Sy:
        ok = False
        msgs.append("At the upper load the bolt stress %.4g MPa reaches "
                    "the yield strength." % sh)
    return {"rows": out, "msgs": msgs, "ok": ok, "fatal": False,
            "method": meth}


# --------------------------------------------------------------------------
# The fastener library - what "Click to add a fastener" offers
# --------------------------------------------------------------------------

CAT_HEX = "Hex Head Bolts"
CAT_SOCKET = "Socket Head Bolts"
CAT_WASHER = "Washers"
CAT_NUT = "Nuts"
BOLT_CATEGORIES = (CAT_HEX, CAT_SOCKET)

# Nominal sizes the library carries (ISO first and second choice to M36).
LIB_SIZES = (3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 27, 30, 33, 36)

# ISO 4014 / ISO 4017 hexagon head: width across flats s, head height k.
HEX_HEAD = {3: (5.5, 2.0), 4: (7.0, 2.8), 5: (8.0, 3.5), 6: (10.0, 4.0),
            8: (13.0, 5.3), 10: (16.0, 6.4), 12: (18.0, 7.5),
            14: (21.0, 8.8), 16: (24.0, 10.0), 18: (27.0, 11.5),
            20: (30.0, 12.5), 22: (34.0, 14.0), 24: (36.0, 15.0),
            27: (41.0, 17.0), 30: (46.0, 18.7), 33: (50.0, 21.0),
            36: (55.0, 22.5)}
# ISO 4762 socket head cap screw: head diameter d_k, head height k (= d),
# hexagon socket s.
SOCKET_HEAD = {3: (5.5, 3.0, 2.5), 4: (7.0, 4.0, 3.0), 5: (8.5, 5.0, 4.0),
               6: (10.0, 6.0, 5.0), 8: (13.0, 8.0, 6.0),
               10: (16.0, 10.0, 8.0), 12: (18.0, 12.0, 10.0),
               14: (21.0, 14.0, 12.0), 16: (24.0, 16.0, 14.0),
               18: (27.0, 18.0, 14.0), 20: (30.0, 20.0, 17.0),
               22: (33.0, 22.0, 17.0), 24: (36.0, 24.0, 19.0),
               27: (40.0, 27.0, 19.0), 30: (45.0, 30.0, 22.0),
               33: (50.0, 33.0, 24.0), 36: (54.0, 36.0, 27.0)}
# ISO 4032 hexagon nut style 1 and ISO 4035 thin nut: height m.
NUT_4032 = {3: 2.4, 4: 3.2, 5: 4.7, 6: 5.2, 8: 6.8, 10: 8.4, 12: 10.8,
            14: 12.8, 16: 14.8, 18: 15.8, 20: 18.0, 22: 19.4, 24: 21.5,
            27: 23.8, 30: 25.6, 33: 28.7, 36: 31.0}
NUT_4035 = {3: 1.8, 4: 2.2, 5: 2.7, 6: 3.2, 8: 4.0, 10: 5.0, 12: 6.0,
            14: 7.0, 16: 8.0, 18: 9.0, 20: 10.0, 22: 11.0, 24: 12.0,
            27: 13.5, 30: 15.0, 33: 16.5, 36: 18.0}
# ISO 7089 (normal series) and ISO 7092 (small series) plain washers:
# bore d1, outside d2, thickness h.
WASHER_7089 = {3: (3.2, 7.0, 0.5), 4: (4.3, 9.0, 0.8), 5: (5.3, 10.0, 1.0),
               6: (6.4, 12.0, 1.6), 8: (8.4, 16.0, 1.6),
               10: (10.5, 20.0, 2.0), 12: (13.0, 24.0, 2.5),
               14: (15.0, 28.0, 2.5), 16: (17.0, 30.0, 3.0),
               18: (19.0, 34.0, 3.0), 20: (21.0, 37.0, 3.0),
               22: (23.0, 39.0, 3.0), 24: (25.0, 44.0, 4.0),
               27: (28.0, 50.0, 4.0), 30: (31.0, 56.0, 4.0),
               33: (34.0, 60.0, 5.0), 36: (37.0, 66.0, 5.0)}
WASHER_7092 = {3: (3.2, 6.0, 0.5), 4: (4.3, 8.0, 0.5), 5: (5.3, 9.0, 1.0),
               6: (6.4, 11.0, 1.6), 8: (8.4, 15.0, 1.6),
               10: (10.5, 18.0, 1.6), 12: (13.0, 20.0, 2.0),
               14: (15.0, 24.0, 2.5), 16: (17.0, 28.0, 2.5),
               18: (19.0, 30.0, 3.0), 20: (21.0, 34.0, 3.0),
               22: (23.0, 37.0, 3.0), 24: (25.0, 39.0, 4.0),
               27: (28.0, 44.0, 4.0), 30: (31.0, 50.0, 4.0),
               33: (34.0, 56.0, 5.0), 36: (37.0, 60.0, 5.0)}
# ISO 273 clearance holes: close (fine), normal (medium), loose (coarse).
HOLE_FITS = ("Close", "Normal", "Loose")
CLEARANCE = {3: (3.2, 3.4, 3.6), 4: (4.3, 4.5, 4.8), 5: (5.3, 5.5, 5.8),
             6: (6.4, 6.6, 7.0), 8: (8.4, 9.0, 10.0),
             10: (10.5, 11.0, 12.0), 12: (13.0, 13.5, 14.5),
             14: (15.0, 15.5, 16.5), 16: (17.0, 17.5, 18.5),
             18: (19.0, 20.0, 21.0), 20: (21.0, 22.0, 24.0),
             22: (23.0, 24.0, 26.0), 24: (25.0, 26.0, 28.0),
             27: (28.0, 30.0, 32.0), 30: (31.0, 33.0, 35.0),
             33: (34.0, 36.0, 38.0), 36: (37.0, 39.0, 42.0)}
# ISO 888 preferred nominal lengths.
LENGTHS = (6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70,
           80, 90, 100, 110, 120, 130, 140, 150, 160, 180, 200, 220, 240,
           260, 280, 300)

FASTENERS = (
    {"id": "ISO 4014", "cat": CAT_HEX, "std": "ISO",
     "title": "Hexagon head bolt, partly threaded"},
    {"id": "ISO 4017", "cat": CAT_HEX, "std": "ISO",
     "title": "Hexagon head screw, threaded to the head"},
    {"id": "ISO 4762", "cat": CAT_SOCKET, "std": "ISO",
     "title": "Hexagon socket head cap screw"},
    {"id": "ISO 7089", "cat": CAT_WASHER, "std": "ISO",
     "title": "Plain washer, normal series"},
    {"id": "ISO 7092", "cat": CAT_WASHER, "std": "ISO",
     "title": "Plain washer, small series"},
    {"id": "ISO 4032", "cat": CAT_NUT, "std": "ISO",
     "title": "Hexagon nut, style 1"},
    {"id": "ISO 4035", "cat": CAT_NUT, "std": "ISO",
     "title": "Hexagon thin nut"},
)


def fastener(fid):
    for f in FASTENERS:
        if f["id"] == fid:
            return f
    return None


def lib_size(m):
    """The library's nominal size for the thread in force, or None: the
    library is ISO metric, so an ANSI thread or a size past M36 has no
    fasteners in it - the holes and the calculation still work."""
    if m.get("ttype", THREAD_ISO) != THREAD_ISO:
        return None
    dp = thread_lookup(THREAD_ISO, m.get("thread"))
    if dp is None:
        return None
    d = int(round(dp[0]))
    return d if d in LIB_SIZES else None


def offered(slot, stack, m):
    """The fasteners "Click to add a fastener" offers at a slot of the
    stack: "top" (above the holes) or "bottom" (below them). The
    generator filters by position: the first thing above the holes is a
    bolt, then washers between it and the plate; below the holes of a
    through connection washers and then a nut; nothing below a blind
    connection, whose last plate is threaded."""
    if lib_size(m) is None:
        return []
    top = [x for x in stack if x["slot"] == "top"]
    bot = [x for x in stack if x["slot"] == "bottom"]
    if slot == "top":
        if not any(x["kind"] == "bolt" for x in top):
            return [f for f in FASTENERS if f["cat"] in BOLT_CATEGORIES]
        return [f for f in FASTENERS if f["cat"] == CAT_WASHER]
    if m.get("conn") == CONN_BLIND:
        return []
    if any(x["kind"] == "nut" for x in bot):
        return []
    return [f for f in FASTENERS if f["cat"] in (CAT_WASHER, CAT_NUT)]


def kind_of(fid):
    f = fastener(fid)
    if f is None:
        return None
    return {CAT_HEX: "bolt", CAT_SOCKET: "bolt", CAT_WASHER: "washer",
            CAT_NUT: "nut"}[f["cat"]]


def item_dims(fid, size):
    """The dimensions a fastener needs to be drawn and stacked."""
    k = kind_of(fid)
    if k is None or size not in LIB_SIZES:
        return None
    if fid in ("ISO 4014", "ISO 4017"):
        s, kh = HEX_HEAD[size]
        return {"kind": "bolt", "head": "hex", "s": s, "k": kh}
    if fid == "ISO 4762":
        dk, kh, sk = SOCKET_HEAD[size]
        return {"kind": "bolt", "head": "socket", "dk": dk, "k": kh,
                "sk": sk}
    if fid in ("ISO 7089", "ISO 7092"):
        tab = WASHER_7089 if fid == "ISO 7089" else WASHER_7092
        d1, d2, h = tab[size]
        return {"kind": "washer", "d1": d1, "d2": d2, "h": h}
    if fid in ("ISO 4032", "ISO 4035"):
        tab = NUT_4032 if fid == "ISO 4032" else NUT_4035
        return {"kind": "nut", "s": HEX_HEAD[size][0], "m": tab[size]}
    return None


def thread_length(fid, d, l):
    """b, the threaded length of a bolt [mm]: ISO 4014 and ISO 4762 are
    threaded 2d + 6 (l <= 125), 2d + 12 (to 200) and 2d + 25 beyond - or
    to the head when that is shorter; ISO 4017 is threaded to the head."""
    if fid == "ISO 4017":
        return float(l)
    if l <= 125:
        b = 2.0 * d + 6.0
    elif l <= 200:
        b = 2.0 * d + 12.0
    else:
        b = 2.0 * d + 25.0
    return min(float(l), b)


def lengths_for(fid, size):
    """The lengths offered for a bolt: ISO 888's preferred series from 2d
    to 10d, at most 300 mm."""
    return [l for l in LENGTHS if 2 * size <= l <= min(10 * size, 300)]


ENGAGE = {NUT_STEEL: 1.0, NUT_CAST: 1.25, NUT_LIGHT: 2.0}


def stack_lengths(m, stack, grip):
    """The length the bolt has to reach and the one it should not pass,
    from the stack and the grip [mm]. Through: grip, washers, the nut and
    two pitches standing proud of it. Blind: grip and washers, then an
    engagement into the threaded plate of 1.0 d in steel, 1.25 d in cast
    iron and 2.0 d in light alloys."""
    size = lib_size(m)
    if size is None:
        return None
    dp = thread_lookup(THREAD_ISO, m.get("thread"))
    d, p = dp
    above = sum(item_dims(x["id"], size)["h"] for x in stack
                if x["slot"] == "top" and x["kind"] == "washer")
    below = sum(item_dims(x["id"], size)["h"] for x in stack
                if x["slot"] == "bottom" and x["kind"] == "washer")
    nut = [item_dims(x["id"], size)["m"] for x in stack
           if x["kind"] == "nut"]
    if m.get("conn") == CONN_BLIND:
        e = ENGAGE[nut_material(m)] * d
        return {"need": grip + above + e, "engage": e, "shank_room":
                grip + above, "above": above, "below": 0.0}
    return {"need": grip + above + below + (nut[0] if nut else 0.0)
            + 2.0 * p, "engage": 0.0, "shank_room": grip + above,
            "above": above, "below": below}


def fit_length(m, stack, grip):
    """(length, note): the shortest offered length that reaches through
    the stack - and, for a partly threaded bolt, whose plain shank ends
    inside the clamp so the nut can tighten. None with a sentence when no
    offered length will do."""
    bolt = [x for x in stack if x["kind"] == "bolt"]
    if not bolt:
        return None, "No bolt in the stack."
    size = lib_size(m)
    if size is None:
        return None, "The library has no fasteners for this thread."
    fid = bolt[0]["id"]
    need = stack_lengths(m, stack, grip)
    for l in lengths_for(fid, size):
        if l + 1e-9 < need["need"]:
            continue
        b = thread_length(fid, size, l)
        if l - b > need["shank_room"] + 1e-9:
            continue
        return l, ""
    return None, ("No %s M%d length in the library reaches %.4g mm with "
                  "its thread inside the clamp. Change the bolt, the "
                  "washers or the plates." % (fid, size, need["need"]))


def blind_hole(m, stack, grip, l):
    """(thread depth, hole depth) of the tapped hole under a blind
    connection's bolt: the thread runs two pitches past the bolt's end and
    the drill three pitches past the thread, for the tap's lead."""
    _d, p = thread_lookup(THREAD_ISO, m.get("thread"))
    need = stack_lengths(m, stack, grip)
    inside = l - need["shank_room"]
    td = inside + 2.0 * p
    return td, td + 3.0 * p


def designation(x, m, l=None):
    size = lib_size(m)
    k = x["kind"]
    if k == "bolt":
        return "%s M%d x %g" % (x["id"], size, l if l else 0)
    if k == "washer":
        return "%s - %d" % (x["id"], size)
    if k == "nut":
        return "%s M%d" % (x["id"], size)
    return x["id"]


def hole_diameter(m, fit="Normal"):
    size = lib_size(m)
    if size is not None:
        return CLEARANCE[size][HOLE_FITS.index(fit) if fit in HOLE_FITS
                               else 1]
    g = thread_of(m)
    if isinstance(g, str):
        return None
    # No ISO 273 row for this thread: the medium series is about 1.1 d.
    return round(1.1 * g["d"] * 2.0) / 2.0


def tap_drill(m):
    g = thread_of(m)
    if isinstance(g, str):
        return None
    return g["d"] - g["p"]


# --------------------------------------------------------------------------
# The fastener stack - what the right side of the Design tab holds
# --------------------------------------------------------------------------

def stack_add(stack, fid, slot):
    """A new stack with fastener `fid` added at `slot`. Above the holes
    the bolt comes first and each washer goes under what is there, nearer
    the plate; below them each washer or the nut goes under what is
    there, further from it. Returns (stack, sentence) - the sentence is
    empty when the fastener went in, and says why when it did not."""
    k = kind_of(fid)
    if k is None:
        return list(stack), "%s is not in the library." % fid
    top = [x for x in stack if x["slot"] == "top"]
    bot = [x for x in stack if x["slot"] == "bottom"]
    item = {"id": fid, "kind": k, "slot": slot}
    if slot == "top":
        if k == "bolt":
            if any(x["kind"] == "bolt" for x in top):
                return list(stack), "The connection has a bolt already."
            return [item] + top + bot, ""
        if k != "washer":
            return list(stack), "Only a bolt and washers go above the holes."
        if not any(x["kind"] == "bolt" for x in top):
            return list(stack), "Add the bolt first: a washer goes under it."
        return top + [item] + bot, ""
    if k not in ("washer", "nut"):
        return list(stack), "Only washers and a nut go below the holes."
    if any(x["kind"] == "nut" for x in bot):
        return list(stack), "Nothing goes below the nut."
    return top + bot + [item], ""


def stack_remove(stack, i):
    """The stack without item i. Deleting the bolt deletes every fastener
    with it, as the generator does: there is nothing for them to sit on."""
    if not 0 <= i < len(stack):
        return list(stack)
    if stack[i]["kind"] == "bolt":
        return []
    return [x for j, x in enumerate(stack) if j != i]


def stack_replace(stack, i, fid):
    """The stack with item i swapped for `fid` of the same kind - the
    change button's filtered list offers nothing else."""
    if not 0 <= i < len(stack) or kind_of(fid) != stack[i]["kind"]:
        return list(stack)
    out = [dict(x) for x in stack]
    out[i]["id"] = fid
    return out


def clean_stack(stack):
    """A stack read back from a template, with anything the library does
    not have or that is out of order dropped, rebuilt through stack_add so
    the result obeys the same rules as one made by hand."""
    out = []
    for x in stack or []:
        try:
            fid, slot = x["id"], x["slot"]
        except (KeyError, TypeError):
            continue
        out, _why = stack_add(out, fid, slot)
    return out


# --------------------------------------------------------------------------
# Templates Library
# --------------------------------------------------------------------------

TEMPLATE_KEYS = ("conn", "placement", "ttype", "thread", "stack",
                 "hole_fit")


def template_pack(m):
    import json
    return json.dumps({k: m.get(k) for k in TEMPLATE_KEYS},
                      sort_keys=True)


def template_unpack(text):
    """{model keys} out of a stored template, or None when it is not one:
    a template is the Design tab's content - the connection type, the
    placement type, the thread and the fastener stack - and nothing of
    the calculation."""
    import json
    try:
        d = json.loads(text)
    except (ValueError, TypeError):
        return None
    if not isinstance(d, dict):
        return None
    out = {}
    if d.get("conn") in CONN_TYPES:
        out["conn"] = d["conn"]
    if d.get("placement") in PLACEMENTS:
        out["placement"] = d["placement"]
    tt = d.get("ttype")
    if tt in THREAD_TYPES and thread_lookup(tt, d.get("thread")):
        out["ttype"] = tt
        out["thread"] = d["thread"]
    if d.get("hole_fit") in HOLE_FITS:
        out["hole_fit"] = d["hole_fit"]
    out["stack"] = clean_stack(d.get("stack"))
    return out


# --------------------------------------------------------------------------
# Placement - the geometry the Design tab's selections give
# --------------------------------------------------------------------------

PLACE_LINEAR = "Linear"
PLACE_CONCENTRIC = "Concentric"
PLACE_POINT = "On Point"
PLACE_HOLE = "By Hole"
PLACEMENTS = (PLACE_LINEAR, PLACE_CONCENTRIC, PLACE_POINT, PLACE_HOLE)

# What each placement asks for, in the order the generator prompts for
# it, after the start plane and before the termination.
PLACE_REFS = {
    PLACE_LINEAR: ("Linear Edge 1", "Linear Edge 2"),
    PLACE_CONCENTRIC: ("Circular Reference",),
    PLACE_POINT: ("Point",),
    PLACE_HOLE: ("Existing Hole",),
}


def _v(a):
    return (float(a[0]), float(a[1]), float(a[2]))


def _vsub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _vadd(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _vmul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def _vdot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _vcross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _vlen(a):
    return math.sqrt(_vdot(a, a))


def _vunit(a):
    ln = _vlen(a)
    if ln < 1e-12:
        return None
    return (a[0] / ln, a[1] / ln, a[2] / ln)


# Two planes are taken as parallel within half a degree: faces modelled
# parallel come out of the kernel parallel to 1e-12, and anything further
# out is a different face that was picked.
PARALLEL_COS = math.cos(math.radians(0.5))


def plane(point, normal):
    """A plane through `point` with unit normal `normal`, or a sentence."""
    n = _vunit(_v(normal))
    if n is None:
        return "The plane picked has no normal."
    return {"p": _v(point), "n": n}


def project(pt, pl):
    """`pt` dropped onto plane `pl` along its normal."""
    pt = _v(pt)
    return _vsub(pt, _vmul(pl["n"], _vdot(_vsub(pt, pl["p"]), pl["n"])))


def grip(start, end):
    """(L, axis) between the start plane and the termination: the distance
    between the two planes and the direction from the first towards the
    second, along the start plane's normal. A sentence when they are not
    parallel or are the same plane - there is nothing to clamp."""
    c = _vdot(start["n"], end["n"])
    if abs(c) < PARALLEL_COS:
        return ("The termination is not parallel to the start plane "
                "(%.3g deg apart). A bolt is square to both faces it "
                "clamps; pick the face on the far side of the plates."
                % math.degrees(math.acos(max(-1.0, min(1.0, abs(c))))))
    t = _vdot(_vsub(end["p"], start["p"]), start["n"])
    if abs(t) < 1e-9:
        return ("The termination is the start plane itself: there is no "
                "thickness between them to clamp.")
    ax = start["n"] if t > 0 else _vmul(start["n"], -1.0)
    return abs(t), ax


def concentric_center(start, center):
    """The hole of a Concentric placement is at the circle's centre,
    dropped onto the start plane."""
    return project(center, start)


def linear_center(start, e1, e2, o1, o2, inside):
    """The centre of a Linear placement: the point of the start plane that
    is o1 from edge 1 and o2 from edge 2, on the side of each edge that
    `inside` (a point of the start face) is on. Edges are (point, point).
    Three planes meet there - the start plane and one parallel to each
    edge at its distance - and the system is solved for it directly."""
    n = start["n"]
    rows = []
    rhs = []
    for (a, b), o in ((e1, o1), (e2, o2)):
        a = project(a, start)
        b = project(b, start)
        t = _vunit(_vsub(b, a))
        if t is None:
            return "An edge picked has no length in the start plane."
        mm = _vunit(_vcross(n, t))
        if _vdot(_vsub(project(inside, start), a), mm) < 0:
            mm = _vmul(mm, -1.0)
        rows.append(mm)
        rhs.append(_vdot(a, mm) + float(o))
    rows.append(n)
    rhs.append(_vdot(start["p"], n))
    det = _vdot(rows[0], _vcross(rows[1], rows[2]))
    if abs(det) < 1e-9:
        return ("The two edges are parallel: they fix the hole's distance "
                "from one line twice and its place along it not at all. "
                "Pick two edges that meet.")
    # Cramer's rule, in the vector form x = (b0 (r1 x r2) + b1 (r2 x r0)
    # + b2 (r0 x r1)) / det.
    x = _vadd(_vadd(_vmul(_vcross(rows[1], rows[2]), rhs[0]),
                    _vmul(_vcross(rows[2], rows[0]), rhs[1])),
              _vmul(_vcross(rows[0], rows[1]), rhs[2]))
    return _vmul(x, 1.0 / det)


def edge_distance(pt, e, pl):
    """Distance from `pt` to the line of edge e, measured in plane pl."""
    a = project(e[0], pl)
    b = project(e[1], pl)
    t = _vunit(_vsub(b, a))
    d = _vsub(project(pt, pl), a)
    return _vlen(_vsub(d, _vmul(t, _vdot(d, t))))


def pattern_centers(start, holes, radius, tol=1e-6, on_plane=False):
    """The centres of every hole of a pattern, on the start plane: holes
    are (point on the axis, axis direction, radius); those of the picked
    radius whose axes are square to the start plane are kept, and a hole
    the kernel split into two half-cylinders counts once. With on_plane,
    circular EDGES are being read, and only those lying in the start
    plane count - the same hole's edge on the far face is the same hole,
    and a circle of that size anywhere else is not one."""
    out = []
    for pt, axis, r in holes:
        if abs(float(r) - float(radius)) > max(tol, 1e-9 * radius):
            continue
        u = _vunit(_v(axis))
        if u is None or abs(_vdot(u, start["n"])) < PARALLEL_COS:
            continue
        if on_plane and abs(_vdot(_vsub(_v(pt), start["p"]),
                                  start["n"])) > max(tol, 1e-9 * _vlen(
                                      _v(pt))):
            continue
        c = project(pt, start)
        if all(_vlen(_vsub(c, q)) > max(1e-6, tol) for q in out):
            out.append(c)
    return out


def max_thread_for_hole(m, hole_d, fit="Normal"):
    """The biggest thread of the type in force whose clearance hole (the
    fit in force) fits a hole of diameter hole_d - By Hole locks the
    maximum bolt diameter to the hole picked."""
    best = None
    for name, _d, _p in thread_series(m.get("ttype", THREAD_ISO)):
        trial = dict(m)
        trial["thread"] = name
        dh = hole_diameter(trial, fit)
        if dh is not None and dh <= hole_d + 1e-9:
            best = name
    return best


def frame(axis):
    """(u, v, w): w along `axis`, u and v across it, orthonormal and
    right-handed (u x v = w) by construction."""
    w = _vunit(_v(axis))
    seed = (1.0, 0.0, 0.0) if abs(w[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = _vunit(_vcross(seed, w))
    v = _vcross(w, u)
    return u, v, w


def stack_layout(m, stack, grip_len, length):
    """Where every part of the stack sits along the bolt axis: a list of
    (role, item or None, t0, t1, dims) with t measured from the start
    plane INTO the plates (the termination is at t = grip). The head and
    the washers under it are at negative t, the nut and its washers past
    the grip. A blind connection's bolt ends inside the threaded part."""
    size = lib_size(m)
    out = []
    if size is None:
        return out
    top = [x for x in stack if x["slot"] == "top"]
    bot = [x for x in stack if x["slot"] == "bottom"]
    t = 0.0
    for x in reversed([y for y in top if y["kind"] == "washer"]):
        h = item_dims(x["id"], size)["h"]
        out.append(("washer", x, t - h, t, item_dims(x["id"], size)))
        t -= h
    bolt = [x for x in top if x["kind"] == "bolt"]
    if bolt:
        dims = item_dims(bolt[0]["id"], size)
        out.append(("head", bolt[0], t - dims["k"], t, dims))
        if length:
            out.append(("shank", bolt[0], t, t + float(length), dims))
    if m.get("conn") == CONN_BLIND:
        return out
    t = float(grip_len)
    for x in bot:
        dims = item_dims(x["id"], size)
        h = dims["h"] if x["kind"] == "washer" else dims["m"]
        out.append((x["kind"], x, t, t + h, dims))
        t += h
    return out
