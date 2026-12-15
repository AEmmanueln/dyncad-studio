"""Torsion Spring Component Generator panel test: build the real panel
against the Qt stand-in and check it is the generator Inventor's is,
control for control - the Design tab with the Spring Reference Image,
the placement (axis, start plane, Flip), the Model with the angle
between the arms and the coil direction, the wire, the diameter, the
start and end arms with their types, lengths and bending radii, and the
spring length with the close pitch; the Calculation tab with its three
strength calculations, the direction of the load, the four design types,
the curvature correction, the loads with the force arms, the spring
mounting, the dimensions, the coils, the material with its database lock
and utilization, the assembly dimensions and the More options; the switch
that turns the calculation off; the Results pane, the Summary of
Messages, the preview, the reference image, and an OK that sweeps the
right wire - coil and arms - in the right state and place.

Run from the repository root:
    python3 DynFrame/tests/test_torsion_panel.py

The mechanics are validated in validate.py; what can only be caught here
is a panel that parses but cannot be opened, a field that is an input
when the calculation fills it (or the other way round), a design that is
not taken back into the fields, a dialog whose OK changes nothing, a
Model state that builds another state, or a builder that sweeps a wire
somewhere other than where the axis is or turned otherwise than asked.
"""
import sys, os, math, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qtstub import (W, Tabs, Tree, FreeCAD, FreeCADGui,   # noqa
                    FakeDoc, Shape)                          # noqa
import Part
PART_LOG = Part.PART_LOG

import dynframe_commands as C
import dynframe_spring as S

_errs = []
C.err = lambda *a: _errs.append(" ".join(str(x) for x in a))
C.info = lambda *a: None
_painterrs = []
FreeCAD.Console.PrintError = lambda *a: _painterrs.append(
    " ".join(str(x) for x in a))
_warns = []
FreeCAD.Console.PrintWarning = lambda *a: _warns.append(
    " ".join(str(x) for x in a))

ui_cls, task_cls, dlg_cls = C._spr_classes("torsion")
closed = {"n": 0}


def fresh():
    return ui_cls(lambda: closed.__setitem__("n", closed["n"] + 1))


ui = fresh()
print("panel built")

FAIL = []


def ck(label, cond, extra=""):
    if not cond:
        FAIL.append("%s %s" % (label, extra))


def near(a, b, tol=1e-9):
    return abs(float(a) - float(b)) <= tol * max(1.0, abs(float(b)))


def _walk(w, out=None, depth=0):
    out = [] if out is None else out
    if depth > 40:
        return out
    out.append(w)
    for c in getattr(w, "children", []):
        _walk(c, out, depth + 1)
    for (_t, p) in (w.pages if isinstance(w, Tabs) else []):
        _walk(p, out, depth + 1)
    return out


def _texts(ws):
    out = []
    for w in ws:
        if isinstance(w, str):
            out.append(w)
            continue
        for a in ("_text", "_tip", "_wtitle"):
            v = getattr(w, a, "")
            if v:
                out.append(str(v))
        for row in getattr(w, "form_rows", []) or []:
            for x in row:
                if isinstance(x, str):
                    out.append(x)
    return out


def items(cb):
    return [cb.itemText(i) for i in range(cb.count())]


def pick(cb, text):
    """Choose an entry the way a person does: by what it says."""
    i = items(cb).index(text)
    cb.setCurrentIndex(i)


def spin(u, key, i=0):
    return u.spins[key][i]


def type_in(u, key, val):
    spin(u, key).setValue(val)


def tree_rows(u):
    """{top label: [(label, value, unit)]} of the Results pane."""
    t = u.res_tree
    out = {}
    for i in range(t.topLevelItemCount()):
        top = t.topLevelItem(i)
        out[top.text(0)] = [(top.child(j).text(0), top.child(j).text(1),
                             top.child(j).text(2))
                            for j in range(top.childCount())]
    return out


def messages(u):
    return u.msg_box.toPlainText()


def style(u, key):
    """'red', 'grey' or 'white' for every box showing the key, or the
    mixture if they disagree (which would itself be a defect)."""
    got = set()
    for sp in u.spins[key]:
        ss = sp.styleSheet()
        got.add("red" if "6a2b2b" in ss else
                "grey" if "4a4e57" in ss else
                "white" if "2b2f36" in ss else ss)
    return got.pop() if len(got) == 1 else tuple(sorted(got))


def locked(u, key):
    ro = set(sp.isReadOnly() for sp in u.spins[key])
    return ro.pop() if len(ro) == 1 else None


def enabled(u, key):
    en = set(sp.isEnabled() for sp in u.spins[key])
    return en.pop() if len(en) == 1 else None


class _Rec(object):
    """A painter that records what it is asked to draw, and with which
    pen colour each line is drawn."""

    def __init__(s):
        s.lines, s.texts, s.rects, s.pens = [], [], [], []
        s.cur = None

    def drawLine(s, *a):
        s.lines.append(tuple(a))
        s.pens.append(s.cur)

    def drawText(s, *a):
        s.texts.append(a[-1])

    def fillRect(s, *a):
        s.rects.append(a[:4])

    def __getattr__(s, k):
        return lambda *a, **kw: None


def paint(widget):
    """Paint a widget with a recording painter, noting each pen colour
    its drawing asks for."""
    rec = _Rec()
    orig = widget._pen

    def pen(p, rgb, width=1.0, dotted=False):
        rec.cur = (tuple(rgb), dotted)
        orig(p, rgb, width, dotted)
    widget._pen = pen
    try:
        widget._paint(rec)
    finally:
        del widget._pen
    return rec


PHI, SIG, ALF, DEG = "φ", "σ", "α", "°"

# The default spring from the formulas of "Torsion Spring Calculations
# in Metric Units", not from the engine: d 2, D 20, n 5.25 close-wound,
# tangential arms Lr 35 and 30, F1 8 and F8 20 N at R1 30, R2 25 mm, a
# patented carbon steel wire (E 205 GPa, sigma_A = 0.7 x 1800 MPa).
d_, D_, n_ = 2.0, 20.0, 5.25
E_, sA_, us_, rho_ = 205000.0, 0.7 * 1800.0, 0.9, 7850.0
R1_, R2_ = 30.0, 25.0
L0_ = (1.05 * n_ + 1.0) * d_                       # 13.025
kphi_ = math.pi * E_ * d_ ** 4 / (3660.0 * 1000.0 * (
    math.pi * D_ * n_ + (R1_ + R2_) / 3.0))
M1_, M8_ = 8.0 * R1_ / 1000.0, 20.0 * R1_ / 1000.0   # 0.24, 0.6 Nm
p1_, p8_ = M1_ / kphi_, M8_ / kphi_
c_ = D_ / d_
Kf_ = (4 * c_ * c_ - c_ - 1) / (4 * c_ * (c_ - 1))   # 389/360
s1_ = 32.0 * M1_ * 1000.0 * Kf_ / (math.pi * d_ ** 3)
s8_ = 32.0 * M8_ * 1000.0 * Kf_ / (math.pi * d_ ** 3)
pmax_ = p8_ * sA_ / s8_
a0_ = 270.0                     # -360 x 5.25 = -1890 = 270 (mod 360)
Dk8_ = D_ * n_ / (n_ + p8_ / 360.0)                  # the wire's length
L8_ = L0_ + d_ * p8_ / 360.0
l_ = 3.2 * D_ * n_ + (35.0 + 2 * d_) + (30.0 + 2 * d_)  # 409 mm
m_ = math.pi * l_ * d_ * d_ * rho_ / 4e9
W8_ = math.pi * p8_ * M8_ / 360.0
ARMS_ = ((S.ARM_TANGENTIAL, 35.0, 2.0), (S.ARM_TANGENTIAL, 30.0, 2.0))

# 1 -------------------------------------------------------------- frame
ALL = _texts(_walk(ui.root))
ck("the panel is named as Inventor names it",
   ui.root.windowTitle() == "Torsion Spring Component Generator",
   ui.root.windowTitle())
ck("two tabs, Design and Calculation",
   [ui.tabs.tabText(i) for i in range(ui.tabs.count())]
   == ["Design", "Calculation"])
ck("the calculation switch says what Inventor's tooltip says",
   ui.btn_calc_on.toolTip() == "Enables/disables calculation"
   and ui.btn_calc_on.isChecked())
for lab in ("Spring Reference Image", "Placement", "Axis", "Start Plane",
            "Flip", "Model", "Angle Between Spring Arms (deg)",
            "Coil Direction", "Spring Wire", "Wire Diameter d (mm)",
            "Spring Diameter", "Start Arm", "End Arm", "Arm Type",
            "Arm Length Lr1 (mm)", "Arm Length Lr2 (mm)",
            "Bending Radius r1 (mm)", "Bending Radius r2 (mm)",
            "Spring Length", "Length Inputs", "Loose Spring Length L0 (mm)",
            "Close Pitch", "Active Coils Number n",
            "Spring Strength Calculation", "Calculation Option",
            "Direction of Spring Load", "Design Type",
            "Method of Stress Curvature Correction", "Loads",
            "Min. Load F1 (N)", "Max. Load F8 (N)",
            "Min. Load Torque M1 (Nm)", "Max. Load Torque M8 (Nm)",
            "Arm of Working Force R1 (mm)", "Arm of Support Force R2 (mm)",
            "Spring Mounting", "Rod Diameter (mm)",
            "Housing Diameter (mm)", "Housing Length (mm)", "Dimensions",
            "Spring Coils", "Rounding of Coil Number", "Spring Material",
            "Material", "Allowable Bending Stress (MPa)",
            "Modulus of Elasticity (MPa)", "Density (kg/m3)",
            "Utilization of Material", "Assembly Dimensions",
            "Min. Load Deflection %s1 (deg)" % PHI,
            "Max. Load Deflection %s8 (deg)" % PHI,
            "Working Stroke %sh (deg)" % PHI, "More >>", "More Options",
            "Design of Working Stroke Angle", "Design of Spring Diameter",
            "Calculate", "OK", "Cancel", "Results",
            "Summary of Messages"):
    ck("the panel shows %r" % lab, lab in ALL)
for lab in ("Closed End Coils", "Ground Coils", "Hook Type",
            "Spring Prestress", "Installed Length",
            "Ultimate Tensile Stress (MPa)",
            "Allowable Torsional Stress (MPa)",
            "Modulus of Elasticity in Shear (MPa)",
            "Utilization Factor of Material", "Design of Working Deflection",
            "Min. Load Length L1 (mm)", "Working Stroke H (mm)"):
    ck("another spring's control %r is not on it" % lab, lab not in ALL)
for cb, want in ((ui.cb_inst, S.TOR_MODELS),
                 (ui.cb_coil, (S.COIL_RIGHT, S.COIL_LEFT)),
                 (ui.cb_diain, S.DIAMETER_INPUTS),
                 (ui.cb_arm1, S.ARM_TYPES), (ui.cb_arm2, S.ARM_TYPES),
                 (ui.cb_lenin, S.TOR_LENGTH_INPUTS),
                 (ui.cb_calc, S.TOR_CALCS),
                 (ui.cb_ld, S.LOAD_DIRECTIONS),
                 (ui.cb_dt, S.TOR_DESIGN_TYPES),
                 (ui.cb_corr, S.TOR_CORRECTIONS),
                 (ui.cb_ldin, S.LOAD_INPUTS),
                 (ui.cb_ai, S.TOR_ASSEMBLY_INPUTS),
                 (ui.cb_dw, S.STROKE_DESIGNS),
                 (ui.cb_dd, S.DIAMETER_DESIGNS)):
    ck("a combo offers exactly the engine's list %r" % (want[:1],),
       items(cb) == list(want), items(cb))
ck("the three strength calculations, named as Inventor names them",
   items(ui.cb_calc) == ["Torsion Spring Design",
                         "Spring Check Calculation",
                         "Work Forces Calculation"])
ck("the four design types, as the Calculation tab page lists them",
   items(ui.cb_dt) == ["F8, Assembly Dimensions -> d, n, D, F1",
                       "F, %sh -> d, n, D, Deflections" % PHI,
                       "F, D -> d, n, Assembly Dimensions",
                       "F8, D, %s*h -> d, n, F1, Deflections" % PHI])
ck("the two load directions", items(ui.cb_ld) ==
   ["A Load Coils the Spring", "A Load Uncoils the Spring"])
ck("the four arm types of the Design tab page",
   items(ui.cb_arm1) == ["Tangential Straight", "Radial External",
                         "Axial Straight", "Radial Internal"])
ck("the two length inputs", items(ui.cb_lenin) ==
   ["L0, t -> n", "t, n -> L0"])
ck("the Model offers Min. Load, Working Load, Max. Load, Custom",
   items(ui.cb_inst) == ["Min. Load", "Working Load", "Max. Load",
                         "Custom"])
ck("the loads: Calculate the Moments, Calculate the Forces",
   items(ui.cb_ldin) == ["Calculate the Moments", "Calculate the Forces"])
ck("the assembly dimensions: two angles give the third",
   items(ui.cb_ai) == ["%s1, %sh -> %s8" % (PHI, PHI, PHI),
                       "%s8, %sh -> %s1" % (PHI, PHI, PHI),
                       "%s1, %s8 -> %sh" % (PHI, PHI, PHI)])
ck("the curvature correction: none, the page's (Wahl), DIN EN 13906-3",
   items(ui.cb_corr) == ["None", "Wahl", "DIN EN 13906-3"])
ck("the material list is the database and a user material",
   items(ui.cb_mat) == S.material_names() + [S.MAT_USER])
ck("the Results pane and the Summary start hidden",
   not ui.results.isVisible() and not ui.messages.isVisible())
ui.btn_chev.clicked.emit()
ck("the chevron shows the Results", ui.results.isVisible()
   and ui.btn_chev.text() == "<<")
ui.btn_msg.clicked.emit()
ck("the other chevron the Summary", ui.messages.isVisible()
   and ui.btn_msg.text() == "^")
ck("More options start folded", not ui.box_more.isVisible())
ui.btn_more.clicked.emit()
ck("More >> unfolds them", ui.box_more.isVisible()
   and ui.btn_more.text() == "<< Less")
ui.btn_more.clicked.emit()
print("frame                : two tabs, the calculation switch, the "
      "chevrons, More options; every combo offers the engine's list, and "
      "no other spring's control is left on it")


# 2 ----------------------------------------------------------- defaults
r = ui.res
ck("the default spring is calculated and passes",
   r is not None and not r["fatal"] and r["ok"])
ref = S.tor_calculate(copy.deepcopy(ui.model))
ck("the panel's rows are the engine's rows",
   set(r["rows"]) == set(ref["rows"]) and
   all(near(r["rows"][k], ref["rows"][k]) for k in ref["rows"]))
rw = r["rows"]
ck("L0 = (1.05 n + 1) d = 13.025 mm, close-wound",
   near(rw["L0"], L0_) and near(L0_, 13.025) and near(rw["t"], 2.1))
ck("M = F R1: 0.24 and 0.6 Nm shown in the locked torque fields",
   near(spin(ui, "M1").value(), M1_) and near(spin(ui, "M8").value(), M8_))
ck("k_phi = pi E d^4/(3660 (pi D n + R1/3 + R2/3)) by the page",
   near(rw["kphi"], kphi_), (rw["kphi"], kphi_))
ck("phi = M/k_phi: the deflections fill the assembly dimensions",
   near(spin(ui, "p1").value(), p1_) and near(spin(ui, "p8").value(), p8_)
   and near(spin(ui, "ph").value(), p8_ - p1_))
ck("sigma = 32 M kf/(pi d^3) with kf = (4c^2 - c - 1)/(4c(c - 1))",
   near(rw["s1"], s1_) and near(rw["s8"], s8_) and near(rw["Kf"], Kf_))
ck("the free angle between the arms alpha0 = -360 n = 270 deg (mod 360), "
   "and alpha8 = alpha0 - phi8", near(rw["alpha0"], a0_)
   and near(rw["alpha8"], a0_ - p8_))
ck("the wire keeps its length: D28 = D n/(n + phi8/360) - d",
   near(rw["D28"], Dk8_ - d_) and near(rw["D18"], Dk8_ + d_))
ck("a close-wound coil grows d phi8/360: L8", near(rw["L8"], L8_))
ck("l = 3.2 D n + l_R1 + l_R2 with l_R = Lr + 2 d: 409 mm, its mass",
   near(rw["l"], l_) and near(l_, 409.0) and near(rw["m"], m_))
ck("W8 = pi phi8 M8/360 and phi_max = phi8 sigma_A/sigma8",
   near(rw["W8"], W8_) and near(rw["phimax"], pmax_))
ck("the verdict says it passes",
   ui.res_verdict.text() == "The spring passes the calculation.")
ui.tabs.setCurrentIndex(0)
tr = tree_rows(ui)
ck("on the Design tab the Results pane lists alpha0, c, D, D1, D2",
   list(tr) == ["Spring"] and [x[0] for x in tr["Spring"]] ==
   ["Angle between Arms for the Free State (%s0)" % ALF,
    "Spring Index (c)", "Mean Spring Diameter (D)",
    "Outside Spring Diameter (D1)", "Inside Spring Diameter (D2)"], tr)
ck("with the values: 270, 10, 20, 22, 18",
   [x[1] for x in tr["Spring"]] == ["270", "10", "20", "22", "18"], tr)
ui.tabs.setCurrentIndex(1)
tr = tree_rows(ui)
ck("on the Calculation tab it lists the results and the arms",
   list(tr) == ["Results", "Arm bends and angles between arms"], list(tr))
labs = [x[0] for x in tr["Results"]]
ck("the results named and ordered as the Calculation tab page lists "
   "them", labs == [
       "Min. Load Bending Stress of the Spring Material (%s1)" % SIG,
       "Max. Load Bending Stress of the Spring Material (%s8)" % SIG,
       "Length of Max. Load Coiled Part (L8)",
       "Spring Max. Load Inside Diameter (D28)",
       "Stress Concentration Factor (kf)", "Spring Rate (k%s)" % PHI,
       "Limit Test Angle Deflection of Working Arm (%smax)" % PHI,
       "Deformation Energy (W8)", "Wire Length (l)", "Spring Mass (m)"],
   labs)
vals = dict((x[0], x[1]) for x in tr["Results"])
ck("each value is the engine's, to five figures",
   vals["Max. Load Bending Stress of the Spring Material (%s8)" % SIG]
   == "%.5g" % s8_ and vals["Wire Length (l)"] == "409", vals)
ex = [x[0] for x in tr["Arm bends and angles between arms"]]
ck("straight arms have no bend and a close coil no gap: those rows are "
   "left out, not shown as zero", ex == [
       "Spring Max. Load Outside Diameter (D18)",
       "Angle between Arms, Min. Load (%s1)" % ALF,
       "Angle between Arms, Max. Load (%s8)" % ALF,
       "Angle between Arms, Limit Test (%s9)" % ALF], ex)
ck("the Summary says it passes and why",
   "- The spring passes the calculation." in messages(ui)
   and "1134 MPa" in messages(ui) and "R1 = 30 mm lies within 0 ... 35 mm"
   in messages(ui), messages(ui))
print("defaults             : the check passes with the page's k_phi, "
      "phi1, phi8, sigma, kf, L8, D28, l and m; alpha0, c, D, D1, D2 on "
      "the Design tab, the page's results and the arms' on the other")


# 3 ------------------------------------------- which fields are inputs
ck("Spring Check, Calculate the Moments: F1 and F8 are typed",
   style(ui, "F1") == "white" and style(ui, "F8") == "white"
   and locked(ui, "F1") is False)
ck("and the moments computed - grey and locked",
   all(style(ui, k) == "grey" and locked(ui, k) for k in ("M1", "M8")))
ck("the assembly dimensions are computed, their combo off",
   all(style(ui, k) == "grey" and locked(ui, k) for k in ("p1", "p8",
                                                           "ph"))
   and not ui.cb_ai.isEnabled() and not ui.cb_dt.isEnabled())
ck("the material fields are the database's - grey and locked",
   all(style(ui, k) == "grey" and locked(ui, k)
       for k in ("sA", "E", "rho")))
ck("t, n -> L0: n typed, L0 computed; the Loose Spring Length off",
   style(ui, "n") == "white" and style(ui, "L0") == "grey"
   and locked(ui, "L0") and not ui.sp_L0d.isEnabled())
ck("Close Pitch: the pitch shows 1.05 d = 2.1 mm, grey and off, with its "
   "dialog", ui.ck_close.isChecked() and near(ui.sp_t.value(), 2.1)
   and style(ui, "t") == "grey" and not ui.sp_t.isEnabled()
   and not ui.btn_t.isEnabled())
ck("and the open pitch typed is kept for when it is cleared",
   near(ui.model["t"], 6.0))
ck("the arms and the force arms are typed",
   all(style(ui, k) == "white" and locked(ui, k) is False
       for k in ("Lr1", "Lr2", "R1", "R2")))
ck("straight arms have no bend: Bending Radius is off",
   not ui.sp_r1.isEnabled() and not ui.sp_r2.isEnabled())
u = fresh()
pick(u.cb_arm1, S.ARM_RADIAL_EXT)
ck("a radial external start arm opens its bending radius",
   u.sp_r1.isEnabled() and not u.sp_r2.isEnabled()
   and style(u, "r1") == "white")
type_in(u, "Lr1", 40.0)
lR1 = math.hypot(40.0, 0.5 * d_ + 2.0 + 0.5 * d_) - 0.5 * (D_ + d_) + \
    2 * d_
ck("and the wire length takes the hook arm's l_R = R - D1/2 + 2 d",
   near(u.res["rows"]["l"], 3.2 * D_ * n_ + lR1 + 34.0),
   (u.res["rows"]["l"], lR1))
r0 = u.res["rows"]["s8r"]
type_in(u, "r1", 3.0)
ck("the bend's radius moves its stress: i = 2 r/d + 1",
   near(u.res["rows"]["Kr"], (4 * 16 - 4 - 1) / (4.0 * 4 * 3))
   and u.res["rows"]["s8r"] < r0)
pick(u.cb_ldin, S.LD_FORCES)
ck("Calculate the Forces: the moments typed, the forces computed",
   style(u, "M1") == "white" and style(u, "M8") == "white"
   and style(u, "F1") == "grey" and locked(u, "F8"))
type_in(u, "M8", 0.9)
ck("typing M8 = 0.9 Nm gives F8 = M8/R1 = 30 N",
   near(spin(u, "F8").value(), 30.0) and near(u.res["rows"]["M8"], 0.9))
u = fresh()
pick(u.cb_lenin, S.TLI_L0_T)
ck("L0, t -> n: the coils computed, the Loose Spring Length typed",
   style(u, "n") == "grey" and style(u, "L0") == "white"
   and u.sp_L0d.isEnabled())
type_in(u, "L0", 20.0)
ck("L0 = 20 gives n = (L0 - d)/(1.05 d)",
   near(spin(u, "n").value(), 18.0 / 2.1), spin(u, "n").value())
u = fresh()
u.ck_close.setChecked(False)
ck("Close Pitch cleared: the pitch is typed, its dialog on",
   not u.model["close"] and u.sp_t.isEnabled() and u.btn_t.isEnabled()
   and style(u, "t") == "white" and near(u.sp_t.value(), 6.0))
ck("and the coil is open: L0 = t n + d, the space a = t - d",
   near(spin(u, "L0").value(), 6.0 * n_ + 2.0)
   and near(u.res["rows"]["a"], 4.0))
u.ck_close.setChecked(True)
ck("checked again, 1.05 d is back", near(u.sp_t.value(), 2.1)
   and near(spin(u, "L0").value(), L0_))
ck("the mounting fields are off until Spring Mounting is checked",
   not ui.box_mount.isChecked() and not any(
       enabled(ui, k) for k in ("rod", "hous", "hous_L")))
u = fresh()
u.box_mount.setChecked(True)
ck("checked, they open and the rod and housing are checked",
   all(enabled(u, k) for k in ("rod", "hous", "hous_L"))
   and "Spring mounting: the inside diameter stays over the rod" in
   messages(u) and u.res["ok"], messages(u))
print("inputs               : typed fields white, computed grey and "
      "locked; the close pitch shown as 1.05 d and the open one kept; the "
      "bending radius only for a bent arm; the loads either way")


# 4 ------------------------------------------------------ diameter
u = fresh()
pick(u.cb_diain, S.DIA_OUTER)
ck("Outer: both diameter fields say Outside Diameter and show D + d",
   u.lbl_D.text() == "Outside Diameter (mm)"
   and u.lbl_D2.text() == "Outside Diameter (mm)"
   and near(spin(u, "Dval").value(), 22.0))
ck("and the spring is the same one", near(u.res["rows"]["D"], 20.0))
type_in(u, "Dval", 24.0)
ck("typing the outside diameter 24 gives D = 22",
   near(u.res["rows"]["D"], 22.0))
print("diameter             : the choice relabels both fields and keeps "
      "the spring; the value typed is the one named")


# 5 ---------------------------------------------------------- red fields
u = fresh()
type_in(u, "R1", 40.0)
ck("a force arm beyond the arm fails the start arm: R1, Lr1, r1 red",
   not u.res["ok"] and all(style(u, k) == "red"
                           for k in ("R1", "Lr1", "r1"))
   and "R1 = 40 mm is outside the 0 ... 35 mm" in messages(u),
   messages(u))
ck("and only those", style(u, "R2") == "white" and
   style(u, "F8") == "white")
u = fresh()
type_in(u, "F8", 200.0)
ck("an overload fails the strength: F8, M8 and u_s red",
   not u.res["ok"] and all(style(u, k) == "red"
                           for k in ("F8", "M8", "us"))
   and "The spring does NOT pass: strength." in messages(u))
ck("the verdict says it does not pass", "does NOT pass" in
   u.res_verdict.text())
u = fresh()
u.box_mount.setChecked(True)
type_in(u, "rod", 17.5)
ck("a rod the loaded coil closes on fails the mounting: its fields red",
   not u.res["ok"] and all(style(u, k) == "red"
                           for k in ("rod", "hous", "hous_L"))
   and "falls to %.4g mm on a rod of 17.5 mm" % (Dk8_ - d_) in
   messages(u), messages(u))
u = fresh()
type_in(u, "F1", 25.0)
ck("F1 above F8 cannot be calculated: the loads red, nothing shown",
   u.res["fatal"] and style(u, "F1") == "red" and style(u, "F8") == "red"
   and not tree_rows(u))
print("red fields           : a force off its arm paints the arm red, an "
      "overload F8 and u_s, a tight rod the mounting; F1 over F8 stops")


# 6 -------------------------------------------------------- work forces
u = fresh()
pick(u.cb_calc, S.CALC_FORCES)
ck("Work Forces: the forces and moments computed, the loads combo off - "
   "the force arms stay typed",
   all(style(u, k) == "grey" for k in ("F1", "F8", "M1", "M8"))
   and not u.cb_ldin.isEnabled() and not enabled(u, "F8")
   and enabled(u, "R1") and enabled(u, "R2")
   and style(u, "R1") == "white")
ck("the assembly dimensions are typed: phi1, phi8 -> phih",
   u.cb_ai.isEnabled() and style(u, "p1") == "white"
   and style(u, "p8") == "white" and style(u, "ph") == "grey")
type_in(u, "p1", 30.0)
type_in(u, "p8", 75.0)
ck("phi1 = 30, phi8 = 75 deg give M = k_phi phi and F = M/R1",
   near(spin(u, "M1").value(), kphi_ * 30.0)
   and near(spin(u, "M8").value(), kphi_ * 75.0)
   and near(spin(u, "F8").value(), kphi_ * 75.0 * 1000.0 / 30.0)
   and near(spin(u, "ph").value(), 45.0))
pick(u.cb_ai, S.TAI_P8_PH)
type_in(u, "ph", 50.0)
ck("phi8, phih -> phi1: phi1 = 25", style(u, "p1") == "grey"
   and near(spin(u, "p1").value(), 25.0)
   and near(spin(u, "M1").value(), kphi_ * 25.0))
print("work forces          : the angles typed give M = k_phi phi and "
      "F = M/R1; the loads are locked, the force arms are not")


# 7 ------------------------------------------------------------ designs
for dt in S.TOR_DESIGN_TYPES:
    u = fresh()
    pick(u.cb_calc, S.TOR_DESIGN)
    pick(u.cb_dt, dt)
    r = u.res
    ck("%s: designs a spring that passes" % dt,
       r and not r["fatal"] and r["ok"], (r or {}).get("msgs"))
    if not r or r["fatal"]:
        continue
    rw = r["rows"]
    ck("%s: the design is taken back into the fields" % dt,
       near(spin(u, "d").value(), rw["d"])
       and near(spin(u, "n").value(), rw["n"])
       and near(spin(u, "L0").value(), rw["L0"])
       and near(spin(u, "Dval").value(), rw["D"])
       and near(spin(u, "p8").value(), rw["phi8"])
       and near(spin(u, "F1").value(), rw["F1"]))
    ck("%s: the wire, coils and length are grey" % dt,
       all(style(u, k) == "grey" for k in ("d", "n", "L0", "t")))
    want_grey = {S.DT_T_ASSY: ("Dval", "F1", "M1", "ph"),
                 S.DT_T_STROKE: ("Dval", "p1", "p8"),
                 S.DT_T_D: ("p1", "p8", "ph"),
                 S.DT_T_F8: ("F1", "M1", "p1", "p8")}[dt]
    want_white = {S.DT_T_ASSY: ("F8", "p1", "p8"),
                  S.DT_T_STROKE: ("F1", "F8", "ph"),
                  S.DT_T_D: ("Dval", "F1", "F8"),
                  S.DT_T_F8: ("Dval", "F8", "ph")}[dt]
    ck("%s: what it designs is grey, what it is given white" % dt,
       all(style(u, k) == "grey" for k in want_grey)
       and all(style(u, k) == "white" for k in want_white),
       dict((k, style(u, k)) for k in want_grey + want_white))
    ck("%s: the Summary says what was designed" % dt,
       "Designed: wire d = %.4g mm" % rw["d"] in messages(u))
    ck("%s: the coils are a multiple of the rounding, 0.25" % dt,
       near(rw["n"] / 0.25, round(rw["n"] / 0.25)))
    before = dict((k, u.model[k]) for k in ("d", "n", "L0", "Dval", "p1",
                                            "p8", "ph", "F1", "M1"))
    u.calculate()
    ck("%s: calculating again designs the same spring - nothing drifts"
       % dt, all(near(u.model[k], v) for k, v in before.items()),
       [(k, v, u.model[k]) for k, v in before.items()
        if not near(u.model[k], v)])
    ck("%s: the More options it offers" % dt,
       u.cb_dw.isEnabled() == (dt == S.DT_T_D)
       and u.cb_dd.isEnabled() == (dt in (S.DT_T_ASSY, S.DT_T_STROKE)))
    ck("%s: the assembly inputs only for the design from them" % dt,
       u.cb_ai.isEnabled() == (dt == S.DT_T_ASSY))
u = fresh()
pick(u.cb_calc, S.TOR_DESIGN)
pick(u.cb_dt, S.DT_T_D)
ck("the design keeps the open pitch typed when close-wound",
   near(u.model["t"], 6.0) and near(u.sp_t.value(),
                                    1.05 * u.res["rows"]["d"]))
pick(u.cb_dw, S.SW_MAX)
ck("Design of Working Stroke Angle: Maximum Angle names its field",
   u.lbl_Hval.text() == "Maximum Working Stroke Angle %sh_max (deg)" % PHI
   and u.sp_Hval.isEnabled() and near(u.sp_Hval.value(), 60.0))
u.sp_Hval.setValue(20.0)
ck("and a stroke of at most 20 deg is designed",
   u.res["ok"] and u.res["rows"]["phih"] <= 20.0 + 1e-9
   and near(u.model["phmax"], 20.0), u.res["rows"].get("phih"))
pick(u.cb_dw, S.SW_RANGE)
ck("Angular Range names the demanded stroke",
   u.lbl_Hval.text() == "Demanded Working Stroke Angle %sh' (deg)" % PHI)
u = fresh()
pick(u.cb_calc, S.TOR_DESIGN)
pick(u.cb_arm1, S.ARM_RADIAL_EXT)
type_in(u, "Lr1", 40.0)
ck("a design gives the bent arm its least bending radius r >= d: grey",
   u.res["ok"] and style(u, "r1") == "grey"
   and u.res["rows"]["rb"] >= u.res["rows"]["d"] - 1e-9
   and near(spin(u, "r1").value(), u.res["rows"]["rb"]))
pick(u.cb_round, "1")
ck("the rounding of the coil number is the design's: whole coils",
   near(u.res["rows"]["n"], round(u.res["rows"]["n"])), u.res["rows"]["n"])
u = fresh()
pick(u.cb_calc, S.TOR_DESIGN)
pick(u.cb_dt, S.DT_T_D)
type_in(u, "F8", 3000.0)
ck("a load no wire of the series carries on D = 20: the Summary says so",
   u.res["fatal"] and "No spring of the wire series" in messages(u)
   and style(u, "F8") == "red", messages(u))
print("designs              : the four design types, each taken back into "
      "the fields, grey where designed, stable when run again; the More "
      "options per type; the bent arms' radius designed; none named")


# 8 ---------------------------------------------------------- correction
u = fresh()
u.tabs.setCurrentIndex(1)
pick(u.cb_corr, S.CORR_DIN)
q_ = (c_ + 0.07) / (c_ - 0.75)
tr = tree_rows(u)
labs = dict((x[0], x[1]) for x in tr["Results"])
ck("DIN EN 13906-3: the factor named after it, q = (c + 0.07)/(c - "
   "0.75)", labs.get("Stress Concentration Factor (DIN EN 13906-3) "
                     "(kf)") == "%.5g" % q_, labs)
ck("and the stress follows it", near(u.res["rows"]["s8"],
                                     s8_ / Kf_ * q_))
pick(u.cb_corr, S.CORR_NONE)
ck("None: no correction, kf = 1", near(u.res["rows"]["Kf"], 1.0)
   and near(u.res["rows"]["s8"], s8_ / Kf_))
pick(u.cb_arm2, S.ARM_AXIAL)
type_in(u, "Lr2", 20.0)
type_in(u, "R2", 11.0)
pick(u.cb_corr, S.CORR_DIN)
ex = dict((x[0], x[1]) for x in tree_rows(u)[
    "Arm bends and angles between arms"])
i_ = 2 * 2.0 / d_ + 1.0
ck("the arm bend's factor is named after the method too",
   ex.get("Stress Concentration Factor at the Arm Bend (DIN EN 13906-3) "
          "(kf r)") == "%.5g" % ((i_ + 0.07) / (i_ - 0.75)), ex)
print("correction           : the method names the factor and moves the "
      "stresses; None is no correction")


# 9 ----------------------------------------------------------- material
u = fresh()
pick(u.cb_mat, S.material_names()[5])
ck("a database material fills E and sigma_A = 0.7 su, locked",
   near(spin(u, "E").value(), 85000.0)
   and near(spin(u, "sA").value(), 420.0) and locked(u, "sA"))
u.ck_matdb.setChecked(False)
ck("the Database box cleared unlocks them",
   all(style(u, k) == "white" for k in ("sA", "E", "rho")))
type_in(u, "sA", 500.0)
ck("and the value typed is the one checked against: u_s sigma_A = 450",
   "u_s %sA = 450 MPa" % SIG in messages(u), messages(u))
pick(u.cb_mat, S.MAT_USER)
ck("a user material has no database to lock",
   not u.ck_matdb.isChecked() and style(u, "E") == "white")
print("material             : the database fills and locks E, sigma_A and "
      "the density; cleared, the values typed are used")


# 10 ------------------------------------------------------------ dialogs
u = fresh()
d_us = u._us_dlg()
ck("the utilization dialog is named as the field, with the band 0.85 "
   "... 0.95", d_us.windowTitle() == "Utilization of Material"
   and (d_us.rlo, d_us.rhi) == (0.85, 0.95)
   and any("%s8/%sA" % (SIG, SIG) in t for t in _texts(_walk(d_us))))
rec = _Rec()
d_us.band._paint(rec)
ck("the band is drawn with its limits", "0.85" in rec.texts
   and "0.95" in rec.texts, rec.texts)
d_us.sp.setValue(0.8)
d_us._accept()
ck("its OK writes u_s = 0.8 back and recalculates",
   near(u.model["us"], 0.8) and "u_s %sA = 1008 MPa" % SIG in messages(u))
u.ck_close.setChecked(False)
d_p = u._pitch_dlg()
ck("the pitch is picked in Pitch between Spring Coils, 0.3 ... 0.5 D",
   d_p.windowTitle() == "Pitch between Spring Coils"
   and near(d_p.rlo, 6.0) and near(d_p.rhi, 10.0)
   and any("1.2 d = 2.4 mm" in t for t in _texts(_walk(d_p))))
d_p.sp.setValue(8.0)
d_p._accept()
ck("its OK writes t = 8 back: L0 = t n + d = 44",
   near(spin(u, "t").value(), 8.0)
   and near(u.res["rows"]["L0"], 8.0 * n_ + 2.0))
type_in(u, "Dval", 1.0)
ck("with no coil the dialog does not open, and says why",
   u._pitch_dlg() is None and "there is no coil" in messages(u))
print("dialogs              : u_s and the open pitch are picked in a dialog "
      "showing the page's band; OK writes the value back and "
      "recalculates")


# 11 --------------------------------------------------------- the Model
def build(u_):
    doc_ = FakeDoc()
    FreeCAD.ActiveDocument = doc_
    del PART_LOG[:]
    u_._ok()
    return doc_


def sweeps():
    return [x for x in PART_LOG if isinstance(x, Shape)
            and x.kind == "PipeShell"]


def spine_edges(pipe=None):
    if pipe is None:
        sw = sweeps()
        if not sw:
            return []
        pipe = sw[-1]
    return list(pipe.kids[0].Edges)


def edge_points(e):
    return list(e.points) if e.kind == "BSplineCurve" else \
        [e.cargs[0], e.cargs[1]]


def spine_ends():
    """Every edge's end points, in order: the points the spine runs
    through - a straight run keeps only its ends."""
    out = []
    for e in spine_edges():
        ps = edge_points(e)
        for q in (ps[0], ps[-1]):
            if not out or not (near(out[-1].x, q.x, 1e-12) and
                               near(out[-1].y, q.y, 1e-12) and
                               near(out[-1].z, q.z, 1e-12)):
                out.append(q)
    return out


def path(phi, arms=ARMS_, coils=True, n=n_, L0=L0_, close=True, D=D_):
    return S.tor_path(d_, D, n, L0, close, arms, phi, coils)


def straight_runs(arms):
    """The straight runs arm_local draws, three points each: a
    tangential arm is one, a bent one its lead and its leg."""
    k = 0
    for kind, Lr, r in arms:
        if kind == S.ARM_TANGENTIAL:
            k += 1
        else:
            k += 1 + (S.arm_leg(kind, Lr, r, D_, d_) > 0.01 * d_)
    return k


def is_on(pts_, want, mirror=1.0):
    """The spine's points are the centreline's, in order: every point of
    the engine's path either on the spine or inside a straight run of
    it."""
    got = [(p.x, p.y, p.z) for p in spine_ends()]
    j = 0
    for q in want:
        q = (q[0], mirror * q[1], q[2])
        if j < len(got) and all(near(got[j][k], q[k], 1e-9)
                                for k in range(3)):
            j += 1
    return j == len(got) and j > 0


ck("Working Load: the angle between the arms is alpha8 = alpha0 - phi8, "
   "shown in a field that is off and locked",
   near(ui.sp_alpha.value(), a0_ - p8_) and not ui.sp_alpha.isEnabled()
   and ui.sp_alpha.isReadOnly() and ui.sp_alpha.styleSheet() ==
   "background:#4a4e57;")
u = fresh()
for inst, phi in ((S.INST_MIN, p1_), (S.TINST_WORK, p8_),
                  (S.INST_MAX, pmax_)):
    pick(u.cb_inst, inst)
    ck("%s shows alpha0 - phi" % inst,
       near(u.sp_alpha.value(), (a0_ - phi) % 360.0),
       (u.sp_alpha.value(), phi))
    build(u)
    want = path(phi)[0]
    ck("%s builds the coil turned by its phi = %.4g deg" % (inst, phi),
       is_on(None, want) and near(u.geo["phi"], phi))
    u = fresh()
    pick(u.cb_inst, inst)
w8_pts = path(p8_)[0]
u = fresh()
pick(u.cb_inst, S.INST_CUSTOM)
ck("Custom opens the angle field at the angle the spring had: the model "
   "does not jump", u.sp_alpha.isEnabled() and not u.sp_alpha.isReadOnly()
   and near(u.model["acustom"], a0_ - p8_) and u.sp_alpha.minimum() == 0.0
   and u.sp_alpha.styleSheet() == "background:#2b2f36;")
build(u)
ck("and builds the Working Load spring there", is_on(None, w8_pts))
u = fresh()
pick(u.cb_inst, S.INST_CUSTOM)
type_in(u, "acustom", 200.0)
build(u)
ck("an angle typed builds phi = alpha0 - alpha = 70 deg",
   is_on(None, path(70.0)[0]) and near(u.geo["phi"], 70.0))
type_in(u, "acustom", 100.0)
ck("one the spring cannot reach in strength is named before OK",
   "past the limit test angle %smax = %.4g deg" % (PHI, pmax_) in
   messages(u), messages(u))
pick(u.cb_inst, S.TINST_WORK)
ck("leaving Custom shows the state's angle again, below the range "
   "allowed for none", near(u.sp_alpha.value(), a0_ - p8_)
   and u.sp_alpha.minimum() == -1.0)
type_in(u, "F1", 25.0)
ck("a spring that cannot be calculated has no angle to show",
   near(u.sp_alpha.value(), -1.0))
u = fresh()
pick(u.cb_ld, S.LOAD_UNCOILS)
rw = u.res["rows"]
Dk_u = D_ * n_ / (n_ - rw["phi8"] / 360.0)
ck("a load that uncoils it: alpha0 = 360 n = 90 deg (mod 360), the coil "
   "opens - D n/(n - phi/360) - and shortens d phi/360",
   near(rw["alpha0"], 90.0) and near(rw["D18"], Dk_u + d_)
   and near(rw["L8"], L0_ - d_ * rw["phi8"] / 360.0))
build(u)
ck("and is built opened", is_on(None, path(rw["phi8"], coils=False)[0]))
print("Model                : each state shows its angle alpha0 - phi and "
      "builds the coil turned by that phi; Custom starts where the spring "
      "was and builds the angle typed; uncoiling opens the coil")


# 12 --------------------------------------------------- calculation off
u = fresh()
u.btn_calc_on.setChecked(False)
ck("off: the Calculation tab goes", not u.tabs.isTabEnabled(1))
ck("nothing is red or computed by a calculation",
   style(u, "p1") == "white" and style(u, "M8") == "white")
ck("the Summary says so", "The calculation is switched off" in
   messages(u))
ck("the angle field shows the free spring's, alpha0 = 270",
   near(u.sp_alpha.value(), 270.0))
type_in(u, "n", 8.0)
ck("the Spring Length still works its third value out: L0 = 1.05 d n + d "
   "= 18.8 mm for 8 coils, and alpha0 = -360 n = 0",
   near(spin(u, "L0").value(), 18.8) and near(u.sp_alpha.value(), 0.0))
type_in(u, "n", n_)
doc = build(u)
ck("OK builds from the Design tab, free",
   len(doc.objs) >= 1 and is_on(None, path(0.0)[0])
   and any("built free, 270 deg between its arms" in x for x in u.msgs),
   u.msgs[:3])
u = fresh()
u.btn_calc_on.setChecked(False)
pick(u.cb_inst, S.INST_CUSTOM)
type_in(u, "acustom", 250.0)
build(u)
ck("or at the Custom angle typed: phi = 20 deg",
   is_on(None, path(20.0)[0]))
print("calculation off      : the Calculation tab goes, nothing is locked "
      "or red, OK builds the free spring or the angle typed")


# 13 -------------------------------------------------------------- build
u = fresh()
doc = build(u)
objs = [o for o in doc.objs if getattr(o, "Name", "") == "TorsionSpring"
        or getattr(o, "Label", "").startswith("Torsion Spring d")]
ck("OK adds the spring to the document",
   len(objs) == 1 and objs[0].Label == "Torsion Spring d2 x D20 x n5.25",
   [getattr(o, "Label", "") for o in doc.objs])
ck("the wire is the engine's centreline at Working Load: arms and coil",
   is_on(None, w8_pts))
eds = spine_edges()
lines = [e for e in eds if e.kind == "LineSegment"]
ck("each straight arm is swept along one line, root to tip",
   len(lines) == straight_runs(ARMS_) == 2 and all(
       any(near(e.cargs[0].x, q[0]) and near(e.cargs[0].y, q[1])
           for q in w8_pts) for e in lines))
ck("and the coil is one edge a span", all(
    len(e.points) == 2 for e in eds if e.kind == "BSplineCurve")
   and len(eds) == len(w8_pts) - 1 - 2)
sw = sweeps()
ck("one sweep, solid, with the corrected Frenet frame",
   len(sw) == 1 and sw[0].cargs == (True, False), [s.cargs for s in sw])
circ = [x for x in PART_LOG if isinstance(x, Shape) and x.kind == "Circle"]
c0 = circ[-1].cargs if circ else ()
ck("the wire's circle starts at the start arm's tip, of radius d/2",
   len(c0) == 3 and near(c0[0].x, w8_pts[0][0])
   and near(c0[0].y, w8_pts[0][1]) and near(c0[2], 1.0), c0)
sheets = getattr(doc, "sheets", {})
ck("the calculation goes to a sheet", "TorsionSpring" in sheets,
   list(sheets))
try:
    title = sheets["TorsionSpring"].cells.get("A1", "")
except Exception:
    title = str(sheets.get("TorsionSpring"))
ck("titled with the spring, its arms, the load and the verdict",
   "TORSION SPRING d = 2 mm, D = 20 mm, n = 5.25, L0 = 13.03 mm, "
   "close-wound, arms Tangential Straight / Tangential Straight, A Load "
   "Coils the Spring, Spring Check Calculation, passes" in str(title),
   title)
ck("the Summary says the state it was built in",
   any("Built the spring at Working Load: the working arm turned %.4g "
       "deg" % p8_ in x for x in u.msgs), u.msgs[:2])
ck("the panel closes", closed["n"] >= 1)
for arm2, Lr2, R2 in ((S.ARM_RADIAL_EXT, 30.0, 25.0),
                      (S.ARM_AXIAL, 20.0, 11.0),
                      (S.ARM_RADIAL_INT, 4.0, 6.0)):
    u = fresh()
    pick(u.cb_arm2, arm2)
    type_in(u, "Lr2", Lr2)
    type_in(u, "R2", R2)
    rw = u.res["rows"]
    arms = (ARMS_[0], (arm2, Lr2, u.model["r2"]))
    want = path(rw["phi8"], arms)[0]
    build(u)
    eds = spine_edges()
    ck("%s end arm: built on the engine's centreline" % arm2,
       u.res["ok"] and is_on(None, want), u.res["msgs"][:2])
    ck("%s end arm: its lead and its leg are lines, its bend a spline"
       % arm2, len([e for e in eds if e.kind == "LineSegment"]) ==
       straight_runs(arms) == 3)
u = fresh()
pick(u.cb_coil, S.COIL_LEFT)
build(u)
ck("a left-hand coil is the right-hand one mirrored: y turned over",
   is_on(None, w8_pts, -1.0))
place = {"axis": ((0.0, 5.0, 5.0), (1.0, 0.0, 0.0)),
         "plane": ((3.0, 0.0, 0.0), (1.0, 0.0, 0.0))}
u = fresh()
u.place = dict(place)
build(u)
fr, why = C._spr_frame(place)
o, (uu, vv, ww) = fr
placed = [(o[0] + uu[0] * q[0] + vv[0] * q[1] + ww[0] * q[2],
           o[1] + uu[1] * q[0] + vv[1] * q[1] + ww[1] * q[2],
           o[2] + uu[2] * q[0] + vv[2] * q[1] + ww[2] * q[2])
          for q in w8_pts]
ck("on a picked axis and start plane the spring stands where the axis "
   "pierces the plane, along the axis", why is None and is_on(None, placed))
ck("the coil's start face on the plane x = 3",
   near(min(p.x for p in spine_ends()), 3.0 + 0.5 * d_))
u = fresh()
u.place = dict(place)
u._flip()
build(u)
ck("Flip turns it to the other side of the plane",
   near(max(p.x for p in spine_ends()), 3.0 - 0.5 * d_))
u = fresh()
type_in(u, "F8", 30.0)
_warns[:] = []
doc = build(u)
ck("a spring that does not pass is built only with a warning",
   any("does NOT pass" in x for x in u.msgs[:1]) and
   any("torsion spring was built although it does NOT pass" in w
       for w in _warns), (u.msgs[:2], _warns))
u = fresh()
type_in(u, "F1", 25.0)
doc = build(u)
ck("one that cannot be calculated is not built", not sweeps()
   and any("Nothing was built" in x for x in u.msgs), u.msgs[:2])
u = fresh()
u.btn_calc_on.setChecked(False)
type_in(u, "n", 0.6)
ck("arms that run into each other - two straight arms on 0.6 of a turn - "
   "are named before OK", "cannot be modelled free: on 0.6 turns the arms "
   "would run into each other" in messages(u), messages(u))
doc = build(u)
ck("and OK builds nothing", not sweeps() and
   any("Nothing was built at the free state" in x for x in u.msgs),
   u.msgs[:2])
print("build                : OK sweeps the engine's centreline - arms and "
      "coil - in the Model's state, lines for the straight runs, mirrors "
      "a left hand, stands on the picked plane and axis, Flip turns it, "
      "writes the sheet; it refuses arms that collide")


# 14 ------------------------------------------------------------ preview
near_pen = ((225, 170, 90), False)
far_pen = ((120, 130, 145), False)


def side_slopes(rec_, k):
    """How many of the side view's near (bright) strands rise to the
    right and how many to the left: the last k wire strokes."""
    wire = [(ln, pen) for ln, pen in zip(rec_.lines, rec_.pens)
            if pen in (near_pen, far_pen)][-k:]
    right = left = 0
    for (x0, y0, x1, y1), pen in wire:
        if pen != near_pen:
            continue
        if y1 > y0:
            x0, y0, x1, y1 = x1, y1, x0, y0
        if y1 == y0:
            continue
        if x1 > x0:
            right += 1
        elif x1 < x0:
            left += 1
    return right, left


u = fresh()
cv = u.canvases[0]
rec = paint(cv)
ck("the preview names the state it shows",
   "Working Load: %s = %.4g%s, %s = %.4g%s" % (PHI, p8_, DEG, ALF,
                                               a0_ - p8_, DEG)
   in rec.texts, rec.texts)
ck("and the spring", "d 2, D 20 (%.4g loaded), n 5.25, right-hand"
   % Dk8_ in rec.texts and "1 Tangential Straight / 2 Tangential "
   "Straight" in rec.texts and "1" in rec.texts and "2" in rec.texts,
   rec.texts)
ck("the wire is drawn twice through the centreline it is swept along: "
   "from the end and from the side",
   len([1 for p_ in rec.pens if p_ in (near_pen, far_pen)]) ==
   2 * (len(u.geo["pts"]) - 1), len(rec.lines))
rr, rl = side_slopes(rec, len(u.geo["pts"]) - 1)
ck("a right-hand coil's near strands rise to the right", rr > 4 * rl,
   (rr, rl))
pick(u.cb_coil, S.COIL_LEFT)
rec = paint(cv)
ll, lr = side_slopes(rec, len(u.geo["pts"]) - 1)
ck("a left-hand coil's to the left - the preview tells them apart",
   lr > 4 * ll and any("left-hand" in t for t in rec.texts),
   (ll, lr, rec.texts))
type_in(u, "Dval", 1.5)
rec = paint(cv)
ck("a spring that cannot be made is not drawn",
   rec.texts == ["no spring - see the Summary of Messages"], rec.texts)
u = fresh()
u.btn_calc_on.setChecked(False)
rec = paint(u.canvases[0])
ck("with the calculation off it is drawn free",
   "free spring: %s0 = 270%s" % (ALF, DEG) in rec.texts, rec.texts)
for cv in u.canvases:
    cv.paintEvent(None)
ck("every preview painted without an error", not _painterrs, _painterrs)
print("preview              : the wire drawn from the end and the side in "
      "the state it is built in, near strands bright, so a left hand "
      "shows as one; refused when it cannot be made")


# 15 --------------------------------------------- spring reference image
WARN = ((230, 110, 90), False)


def force_turn(rec_, w_=640, h_=480):
    """Which way the image's working force F turns about the axis it
    draws: +1 anticlockwise, -1 clockwise (y up). The force arrow is the
    first stroke in the warning colour; the axis is the end view's
    centre."""
    cx, cy = 0.5 * 0.58 * w_, 16 + 0.5 * (h_ - 128)
    for (x0, y0, x1, y1), pen in zip(rec_.lines, rec_.pens):
        if pen == WARN:
            px, py = x0 - cx, -(y0 - cy)
            fx, fy = x1 - x0, -(y1 - y0)
            m = px * fy - py * fx
            return 1 if m > 0 else -1
    return 0


u = fresh()
dlg = u._ref_dlg()
ck("Spring Reference Image opens beside the panel, not over it",
   dlg.windowTitle() == "Spring Reference Image" and dlg.isVisible())
ck("and is the same window when pressed again", u._ref_dlg() is dlg)
rec = paint(dlg.image)
for lab in ("Lr1", "Lr2", "R1", "R2", "%s0" % ALF, "L0", "d", "D", "F",
            "support"):
    ck("the image names %s" % lab, lab in rec.texts, rec.texts)
ck("and says which diameter is typed",
   "D: Mean Diameter, the diameter typed" in rec.texts)
ck("and how the arms and the angle are measured",
   any("from the foot of the perpendicular from the axis" in t
       for t in rec.texts)
   and any("1 Start Arm, the working arm" in t for t in rec.texts))
ck("a load that coils a right-hand spring turns the working arm "
   "clockwise", force_turn(rec) == -1, force_turn(rec))
lines0 = list(rec.lines)
pick(u.cb_ld, S.LOAD_UNCOILS)
rec = paint(dlg.image)
ck("as the page says, it updates with the direction of the load: "
   "anticlockwise", force_turn(rec) == 1 and rec.lines != lines0)
pick(u.cb_coil, S.COIL_LEFT)
rec = paint(dlg.image)
ck("and with the coil direction: a left hand mirrors it",
   force_turn(rec) == -1)
pick(u.cb_ld, S.LOAD_COILS)
pick(u.cb_coil, S.COIL_RIGHT)
pick(u.cb_arm2, S.ARM_AXIAL)
rec = paint(dlg.image)
ck("and with the arm type: an axial arm's length is drawn from the side",
   rec.lines != lines0 and rec.texts.count("Lr2") == 1
   and "R2" in rec.texts)
pick(u.cb_arm2, S.ARM_TANGENTIAL)
pick(u.cb_diain, S.DIA_OUTER)
rec = paint(dlg.image)
ck("Outer: it dimensions the outside diameter D1",
   "D1" in rec.texts and "D" not in rec.texts and
   "D1: Outside Diameter, the diameter typed" in rec.texts, rec.texts)
pick(u.cb_diain, S.DIA_MEAN)
type_in(u, "d", 3.0)
type_in(u, "Lr1", 50.0)
type_in(u, "F8", 30.0)
pick(u.cb_inst, S.INST_MAX)
rec = paint(dlg.image)
ck("as Inventor's, it does not follow the wire, the lengths, the loads "
   "or the Model: it is a key to the names", rec.lines == lines0)
print("reference image      : the arms' lengths and force arms, F, alpha0, "
      "L0, d and the typed diameter named; it follows the arm types, the "
      "load and coil directions and the diameter choice only")


# 16 -------------------------------------------------------------- hosts
t = task_cls()
ck("the Task panel host builds", t.form is not None
   and t.getStandardButtons() == 0)
dl = dlg_cls()
ck("the floating dialog is named",
   dl.windowTitle() == "Torsion Spring Component Generator")
cmd = C.SpringTorsion()
res = cmd.GetResources()
ck("the command is Torsion Spring, on S, T",
   res["MenuText"] == "Torsion Spring" and res["Accel"] == "S, T")
ck("its icon file exists", os.path.exists(os.path.join(
    os.path.dirname(C.__file__), "icons", "springtors.svg")))
src = open(C.__file__, encoding="utf-8").read()
ck("the command is registered",
   '_add("DynFrame_SpringTorsion", SpringTorsion)' in src)
ck("the old modal is gone", src.count("class SpringTorsion") == 1
   and "Torsion Spring (EN 13906-3)" not in src)
got = []
asked = []
old, old_fd = C._cfd_dock, C.form_dialog
C._cfd_dock = lambda f: got.append(f()) or True
C.form_dialog = lambda *a, **k: asked.append(a) or None
try:
    cmd.Activated()
finally:
    C._cfd_dock, C.form_dialog = old, old_fd
ck("Activated docks the generator in the Task panel, asking nothing in "
   "a form", len(got) == 1 and hasattr(got[0], "ui")
   and got[0].ui.res["ok"] and got[0].ui.KIND == "torsion" and not asked)
u = fresh()
u._cancel()
ck("Cancel closes the panel and builds nothing", closed["n"] >= 1)
print("hosts                : Task panel and floating dialog build; the "
      "command opens the generator, not the old form")


# ---------------------------------------------------------------- verdict
ck("no error was reported", not _errs, _errs)
ck("nothing threw inside a paintEvent", not _painterrs, _painterrs)

if FAIL:
    print("\nFAILURES")
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("\nall torsion spring panel checks passed")
