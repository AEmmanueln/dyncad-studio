"""Extension Spring Component Generator panel test: build the real panel
against the Qt stand-in and check it is the generator Inventor's is,
control for control - the Design tab with the Spring Reference Image,
the placement (axis, start plane, Flip, installed length, coil
direction), the wire, the start and end hooks with their lengths, the
length inputs with the total hook length and the coil pitch, and the
diameter; the Calculation tab with its three strength calculations, the
five design types, the curvature correction, the loads, the dimensions,
the spring pre-stress with the free-state stress, the material with its
database lock and utilization factor, the assembly dimensions, the coil
rounding and the More options; the switch that turns the calculation
off; the Results pane, the Summary of Messages, the preview, and an OK
that sweeps the right wire - coils and hooks - in the right place.

Run from the repository root:
    python3 DynFrame/tests/test_extension_panel.py

The mechanics are validated in validate.py; what can only be caught here
is a panel that parses but cannot be opened, a field that is an input
when the calculation fills it (or the other way round), a hook length
that does not follow its twin, a design that is not taken back into the
fields, a dialog whose OK changes nothing, a pre-stress that does not
open the field it governs, or a builder that sweeps a wire somewhere
other than where the axis is or at another length than the one asked.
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

ui_cls, task_cls, dlg_cls = C._spr_classes("extension")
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


def engine(model):
    """The engine's answer to the inputs the panel holds now."""
    return S.ext_calculate(copy.deepcopy(model))


def wahl(c):
    return (4.0 * c - 1.0) / (4.0 * c - 4.0) + 0.615 / c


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


G = float(ui.model["G"])

# 1 -------------------------------------------------------------- frame
ALL = _texts(_walk(ui.root))
ck("the panel is named as Inventor names it",
   ui.root.windowTitle() == "Extension Spring Component Generator",
   ui.root.windowTitle())
ck("two tabs, Design and Calculation",
   [ui.tabs.tabText(i) for i in range(ui.tabs.count())]
   == ["Design", "Calculation"])
ck("the calculation switch says what Inventor's tooltip says",
   ui.btn_calc_on.toolTip() == "Enables/disables calculation"
   and ui.btn_calc_on.isChecked())
for lab in ("Spring Reference Image", "Placement", "Axis", "Start Plane",
            "Flip", "Installed Length", "Coil Direction", "Spring Wire",
            "Wire Diameter d (mm)", "Start", "End", "Hook Type",
            "Hook Length o1 (mm)", "Hook Length o2 (mm)", "Spring Length",
            "Length Inputs", "Loose Spring Length L0 (mm)",
            "Total Hook Length o1 + o2 (mm)", "Active Coils Number n",
            "Coil Pitch t (mm)", "Spring Diameter",
            "Type of Strength Calculation", "Calculation Options",
            "Design Type", "Method of Stress Curvature Correction", "Loads",
            "Min. Load F1 (N)", "Max. Load F8 (N)", "Dimensions",
            "Spring Prestress", "Free State Stress tau0 (MPa)",
            "Spring Material", "Material", "Ultimate Tensile Stress (MPa)",
            "Allowable Torsional Stress (MPa)",
            "Modulus of Elasticity in Shear (MPa)", "Density (kg/m3)",
            "Utilization Factor of Material", "Assembly Dimensions",
            "Min. Load Length L1 (mm)", "Max. Load Length L8 (mm)",
            "Working Stroke H (mm)", "Spring Coils",
            "Rounding of Coil Number", "More >>", "More Options",
            "Design of Working Deflection", "Design of Spring Diameter",
            "Calculate", "OK", "Cancel", "Results",
            "Summary of Messages"):
    ck("the panel shows %r" % lab, lab in ALL)
for lab in ("Closed End Coils", "Ground Coils", "Check of Buckling",
            "Fatigue Loading", "Design of Assembly Dimensions",
            "Safety Factor k_f"):
    ck("a compression spring's control %r is not on it" % lab,
       lab not in ALL)
for cb, want in ((ui.cb_inst, S.INSTALLED),
                 (ui.cb_coil, (S.COIL_RIGHT, S.COIL_LEFT)),
                 (ui.cb_h1, S.HOOKS), (ui.cb_h2, S.HOOKS),
                 (ui.cb_lenin, S.EXT_LENGTH_INPUTS),
                 (ui.cb_diain, S.DIAMETER_INPUTS),
                 (ui.cb_calc, S.EXT_CALCS),
                 (ui.cb_dt, S.EXT_DESIGN_TYPES),
                 (ui.cb_corr, S.CORRECTIONS),
                 (ui.cb_ps, S.PRESTRESS),
                 (ui.cb_ai, S.ASSEMBLY_INPUTS),
                 (ui.cb_dw, S.DEFLECTION_DESIGNS),
                 (ui.cb_dd, S.DIAMETER_DESIGNS)):
    ck("a combo offers exactly the engine's list %r" % (want[:1],),
       items(cb) == list(want), items(cb))
ck("the three strength calculations, named as Inventor names them",
   items(ui.cb_calc) == ["Extension Spring Design",
                         "Spring Check Calculation",
                         "Work Forces Calculation"])
ck("the five design types, as the Calculation tab page lists them",
   items(ui.cb_dt) == ["F, Assembly Dimensions -> d, L0, n, D, Hook",
                       "F, Assembly Dimensions, Hook -> d, L0, n, D",
                       "F, D -> d, L0, n, Assembly Dimensions, Hook",
                       "F, D, Hook -> d, L0, n, Assembly Dimensions",
                       "F8, D, Assembly Dimensions, Hook -> d, L0, n, F1"])
ck("the hooks of the hook page, and an end with no hook",
   items(ui.cb_h1) == ["Half hook", "Full loop", "Full loop on side",
                       "Full loop inside", "Raised hook",
                       "Double twisted full loop",
                       "Double twisted full loop on side",
                       "Non-specified"])
ck("the three length inputs", items(ui.cb_lenin) ==
   ["n, o -> L0", "L0, o -> n", "L0, n -> o"])
ck("the pre-stress choices, with the two the pages name",
   "Without Pre-stress" in items(ui.cb_ps)
   and "Free Pre-stress" in items(ui.cb_ps))
ck("the installed length offers Min. Load, Work Load, Max. Load, Custom",
   items(ui.cb_inst) == ["Min. Load", "Work Load", "Max. Load", "Custom"])
ck("the material list is the database and a user material",
   items(ui.cb_mat) == S.material_names() + [S.MAT_USER])
ck("the Results pane and the Summary start hidden",
   not ui.results.isVisible() and not ui.messages.isVisible())
ui.btn_chev.clicked.emit()
ck("the chevron shows the Results", ui.results.isVisible()
   and ui.btn_chev.text() == "<<")
ui.btn_chev.clicked.emit()
ck("More options start folded", not ui.box_more.isVisible())
ui.btn_more.clicked.emit()
ck("More >> unfolds them", ui.box_more.isVisible()
   and ui.btn_more.text() == "<< Less")
ui.btn_more.clicked.emit()
print("frame                : two tabs, the calculation switch, the "
      "chevrons, More options; every combo offers the engine's list, and "
      "no compression spring control is left on it")


# 2 ----------------------------------------------------------- defaults
r = ui.res
ck("the default spring is calculated and passes",
   r is not None and not r["fatal"] and r["ok"])
ref = engine(ui.model)
ck("the panel's rows are the engine's rows",
   set(r["rows"]) == set(ref["rows"]) and
   all(near(r["rows"][k], ref["rows"][k]) for k in ref["rows"]))
# the default from the formulas, not from the engine
d_, D_, n_, o_ = 2.0, 16.0, 15.0, 13.0
c_ = D_ / d_
K_ = wahl(c_)
k_ = G * d_ ** 4 / (8.0 * D_ ** 3 * n_)
tau0_ = 300.0 / c_ + 30.0
F0_ = math.pi * d_ ** 3 * tau0_ / (8.0 * D_ * K_)
L0_ = 1.03 * (n_ + 1.0) * d_ + 2.0 * o_
ck("k = G d^4 / (8 D^3 n)", near(r["rows"]["k"], k_), r["rows"]["k"])
ck("the free length is L_z + o1 + o2 = 1.03 (n + 1) d + 26 = 58.96 mm",
   near(r["rows"]["L0"], L0_) and near(L0_, 58.96))
ck("the recommended pre-stress is tau0 = 300/c + 30 = 67.5 MPa",
   near(r["rows"]["tau0"], tau0_) and near(spin(ui, "tau0").value(),
                                           67.5))
ck("and gives the initial extension F0 = pi d^3 tau0 / (8 D K)",
   near(r["rows"]["F0"], F0_), r["rows"]["F0"])
L1_ = L0_ + (30.0 - F0_) / k_
L8_ = L0_ + (100.0 - F0_) / k_
ck("Spring Check fills L1 = L0 + (F1 - F0)/k",
   near(spin(ui, "L1").value(), L1_), spin(ui, "L1").value())
ck("and L8 = L0 + (F8 - F0)/k", near(spin(ui, "L8").value(), L8_))
ck("and the stroke H = L8 - L1", near(spin(ui, "H").value(), L8_ - L1_))
ck("the verdict says it passes",
   ui.res_verdict.text() == "The spring passes the calculation.")
ui.tabs.setCurrentIndex(0)
tr = tree_rows(ui)
ck("on the Design tab the Results pane lists the spring: c, D, D1, D2",
   list(tr) == ["Spring"] and [x[0] for x in tr["Spring"]] ==
   ["Spring Index (c)", "Mean Spring Diameter (D)",
    "Outside Spring Diameter (D1)", "Inside Spring Diameter (D2)"], tr)
ck("with the values: c 8, D 16, D1 18, D2 14",
   [x[1] for x in tr["Spring"]] == ["8", "16", "18", "14"], tr)
ui.tabs.setCurrentIndex(1)
tr = tree_rows(ui)
ck("on the Calculation tab it lists the results and the pre-stress",
   list(tr) == ["Results", "Pre-stress and hooks"], list(tr))
labs = [x[0] for x in tr["Results"]]
ck("the results named and ordered as the Calculation tab page lists "
   "them", labs == [
       "Wahl Correction Factor (Kw)", "Spring Constant (k)",
       "Length of Coiled Spring Part (Lz)",
       "Theoretic Limit Length of Spring (L9)",
       "Min. Load Spring Deflection (s1)", "Total Spring Deflection (s8)",
       "Limit Spring Deflection (s9)", "Initial Extension (F0)",
       "Spring Limit Force (F9)", "Min. Load Stress (tau1)",
       "Max. Load Stress (tau8)", "Natural Frequency of Spring Surge (f)",
       "Deformation Energy (W8)", "Developed Wire Length (l)",
       "Spring Mass (m)"], labs)
ck("the limit test length, which this generator does not compute, is "
   "left out rather than shown as zero",
   not any("L_minf" in x or "Limit Test" in x for x in labs))
vals = dict((x[0], x[1]) for x in tr["Results"])
ck("each value is the engine's, to five figures",
   vals["Max. Load Stress (tau8)"] == "%.5g" % r["rows"]["tau8"]
   and vals["Initial Extension (F0)"] == "%.5g" % F0_, vals)
ck("the pre-stress group: tau0 and the two hook height factors o/D2",
   [x[0] for x in tr["Pre-stress and hooks"]] ==
   ["Free State Stress (tau0)", "Start Hook Height Factor (ko1)",
    "End Hook Height Factor (ko2)"]
   and tr["Pre-stress and hooks"][1][1] == "%.5g" % (13.0 / 14.0))
ck("the Summary says it passes and why",
   "- The spring passes the calculation." in messages(ui)
   and "810 MPa" in messages(ui), messages(ui))
print("defaults             : the check passes with the formulas' k, F0, "
      "L0, L1 and L8; c, D, D1, D2 on the Design tab, the page's results "
      "and the pre-stress on the Calculation tab")


# 3 ------------------------------------------- which fields are inputs
ck("Spring Check: F1 and F8 are typed",
   style(ui, "F1") == "white" and style(ui, "F8") == "white"
   and locked(ui, "F1") is False)
ck("and L1, L8, H are computed - grey and locked",
   all(style(ui, k) == "grey" and locked(ui, k)
       for k in ("L1", "L8", "H")))
ck("the material fields are the database's - grey and locked",
   all(style(ui, k) == "grey" and locked(ui, k)
       for k in ("su", "tauA", "G", "rho")))
ck("n, o -> L0: n and the start hook typed, L0 computed",
   style(ui, "n") == "white" and style(ui, "o1") == "white"
   and style(ui, "L0") == "grey" and locked(ui, "L0"))
ck("one hook type at both ends: the end hook's length follows the "
   "start's (o1 = o2), grey", style(ui, "o2") == "grey"
   and near(spin(ui, "o2").value(), 13.0))
ck("the Total Hook Length shows o1 + o2, locked",
   near(ui.sp_otot.value(), 26.0) and ui.sp_otot.isReadOnly())
ck("pre-stressed, the coils are close: the pitch is the coiled part's, "
   "(L_z - d)/n, grey",
   style(ui, "t") == "grey"
   and near(spin(ui, "t").value(), (1.03 * 16.0 * 2.0 - 2.0) / 15.0))
ck("and the Coil Pitch and its dialog are off, as the page has them "
   "without Without Pre-stress",
   not ui.sp_t.isEnabled() and not ui.btn_t.isEnabled())
ck("the recommended pre-stress is computed: tau0 grey, its field and "
   "dialog off", style(ui, "tau0") == "grey"
   and not ui.sp_tau0.isEnabled() and not ui.btn_tau0.isEnabled())
type_in(ui, "o1", 15.0)
ck("typing the start hook moves the end hook with it",
   near(spin(ui, "o2").value(), 15.0) and
   near(ui.sp_otot.value(), 30.0) and
   near(spin(ui, "L0").value(), 32.96 + 30.0))
type_in(ui, "o1", 13.0)
pick(ui.cb_h2, S.HK_HALF)
ck("two hook types: the end hook's length is its own input",
   style(ui, "o2") == "white" and locked(ui, "o2") is False)
type_in(ui, "o2", 9.0)
ck("and L0 = L_z + o1 + o2 follows it", near(spin(ui, "L0").value(),
                                             32.96 + 22.0)
   and near(ui.sp_otot.value(), 22.0))
pick(ui.cb_h2, S.HK_FULL)
ck("back to one type: o2 takes o1 again", near(spin(ui, "o2").value(),
                                               13.0))
pick(ui.cb_lenin, S.LIE_L0_O)
ck("L0, o -> n: the coils are computed",
   style(ui, "n") == "grey" and style(ui, "L0") == "white"
   and style(ui, "o1") == "white")
type_in(ui, "L0", 70.0)
ck("typing L0 = 70 gives n = (L0 - o1 - o2)/(1.03 d) - 1",
   near(spin(ui, "n").value(), (70.0 - 26.0) / 2.06 - 1.0),
   spin(ui, "n").value())
pick(ui.cb_lenin, S.LIE_L0_N)
type_in(ui, "n", 15.0)
ck("L0, n -> o: the hooks are computed, both grey",
   style(ui, "o1") == "grey" and style(ui, "o2") == "grey"
   and style(ui, "n") == "white" and style(ui, "L0") == "white")
ck("and share L0 - L_z between them: (70 - 32.96)/2 each",
   near(spin(ui, "o1").value(), 18.52) and
   near(spin(ui, "o2").value(), 18.52) and
   near(ui.sp_otot.value(), 37.04), (spin(ui, "o1").value(),
                                      spin(ui, "o2").value()))
pick(ui.cb_h2, S.HK_HALF)
o1h, o2h = spin(ui, "o1").value(), spin(ui, "o2").value()
a1, b1 = S.hook_band(S.HK_FULL, 2.0, 16.0)
a2, b2 = S.hook_band(S.HK_HALF, 2.0, 16.0)
ck("two types share it at the same place in each type's band",
   near(o1h + o2h, 37.04) and
   near((o1h - a1) / (b1 - a1), (o2h - a2) / (b2 - a2)), (o1h, o2h))
ck("both computed, grey, though their types differ",
   style(ui, "o1") == "grey" and style(ui, "o2") == "grey"
   and locked(ui, "o2"))
pick(ui.cb_h2, S.HK_FULL)
pick(ui.cb_lenin, S.LIE_N_O)
type_in(ui, "o1", 13.0)
pick(ui.cb_ps, S.PS_NONE)
ck("Without Pre-stress opens the Coil Pitch and its dialog",
   ui.sp_t.isEnabled() and ui.btn_t.isEnabled()
   and style(ui, "t") == "white")
ck("keeping the coiled length: the spring is the same, unstressed",
   near(spin(ui, "L0").value(), 58.96), spin(ui, "L0").value())
ck("and the free-state stress is none: the locked field shows 0",
   near(ui.sp_tau0.value(), 0.0) and not ui.sp_tau0.isEnabled())
ck("there is no initial extension and no free-state stress row",
   near(ui.res["rows"]["F0"], 0.0) and "tau0" not in ui.res["rows"])
type_in(ui, "t", 5.6)
ck("typing t = 5.6 gives L0 = t n + d + o1 + o2 = 112 mm",
   near(spin(ui, "L0").value(), 5.6 * 15 + 2 + 26),
   spin(ui, "L0").value())
pick(ui.cb_ps, S.PS_FREE)
ck("Free Pre-stress opens the Free State Stress and its dialog",
   ui.sp_tau0.isEnabled() and ui.btn_tau0.isEnabled()
   and style(ui, "tau0") == "white")
ck("and keeps the stress it had: 67.5 MPa, not the 0 shown without",
   near(spin(ui, "tau0").value(), 67.5))
ck("the pitch is the close-coiled one again",
   near(spin(ui, "t").value(), (32.96 - 2.0) / 15.0)
   and style(ui, "t") == "grey")
type_in(ui, "tau0", 80.0)
ck("a typed free-state stress gives F0 = pi d^3 tau0 / (8 D K)",
   near(ui.res["rows"]["F0"], math.pi * 8.0 * 80.0 / (8 * 16.0 * K_)))
pick(ui.cb_ps, S.PS_REC)
ck("Recommended takes the formula's stress back",
   near(spin(ui, "tau0").value(), 67.5))
ck("the assembly-input choice is off in a check (L1, L8 come from F)",
   not ui.cb_ai.isEnabled())
ck("the Design Type is off unless designing", not ui.cb_dt.isEnabled())
print("inputs               : typed fields white, computed grey and "
      "locked; o2 follows o1 for one hook type; the length inputs move "
      "which of L0, n, o is computed; the pre-stress opens the pitch or "
      "the free-state stress")


# 4 ------------------------------------------------------ diameter
u = fresh()
pick(u.cb_diain, S.DIA_OUTER)
ck("Outer relabels the box and shows D + d = 18",
   u.lbl_D.text() == "Outside Diameter (mm)"
   and near(spin(u, "Dval").value(), 18.0))
ck("the spring stays the same", near(u.res["rows"]["D"], 16.0)
   and near(u.res["rows"]["k"], k_))
pick(u.cb_diain, S.DIA_INNER)
ck("Inner shows D - d = 14", u.lbl_D.text() == "Inside Diameter (mm)"
   and near(spin(u, "Dval").value(), 14.0))
print("diameter             : Outer, Median, Inner relabel the box and "
      "convert the value; the spring stays the same")


# 5 ---------------------------------------------------------- red fields
u = fresh()
type_in(u, "F8", 200.0)
ck("an over-loaded spring does not pass", not u.res["ok"]
   and "strength" in u.res["checks"]
   and not u.res["checks"]["strength"][0])
ck("its load and utilization factor go red",
   style(u, "F8") == "red" and style(u, "us") == "red")
ck("the verdict says so", "does NOT pass" in u.res_verdict.text())
type_in(u, "F8", 100.0)
ck("and back to white when it passes again", style(u, "F8") == "white")
pick(u.cb_ps, S.PS_FREE)
type_in(u, "tau0", 950.0)
ck("a free-state stress over the allowable fails the limit check",
   u.res["checks"].get("limit", (True,))[0] is False)
ck("with tau0 and tau_A red", style(u, "tau0") == "red"
   and style(u, "tauA") == "red")
ck("the spring does not open under its loads at all, and says so",
   "does not open under its working loads at all" in messages(u))
type_in(u, "Dval", 1.5)
ck("a coil smaller than its wire is refused", u.res["fatal"]
   and style(u, "d") == "red" and style(u, "Dval") == "red")
ck("the verdict says it cannot be calculated",
   "cannot be calculated" in u.res_verdict.text())
print("red fields           : a failing load paints F8 and u_s red, an "
      "over-stressed pre-stress tau0 and tau_A; a coil smaller than its "
      "wire is refused with d and D red")


# 6 -------------------------------------------------------- work forces
u = fresh()
pick(u.cb_calc, S.CALC_FORCES)
ck("Work Forces: the forces are computed, grey",
   style(u, "F1") == "grey" and style(u, "F8") == "grey"
   and not u.box_load.isEnabled())
ck("the assembly inputs are typed", u.cb_ai.isEnabled()
   and style(u, "L1") == "white" and style(u, "L8") == "white"
   and style(u, "H") == "grey")
type_in(u, "L1", 70.0)
type_in(u, "L8", 90.0)
ck("L1 = 70 gives F1 = F0 + (L1 - L0) k",
   near(spin(u, "F1").value(), F0_ + (70.0 - L0_) * k_),
   spin(u, "F1").value())
ck("L8 = 90 gives F8 = F0 + (L8 - L0) k",
   near(spin(u, "F8").value(), F0_ + (90.0 - L0_) * k_))
ck("and the stroke H = 20", near(spin(u, "H").value(), 20.0))
pick(u.cb_ai, S.AI_H_L1)
type_in(u, "H", 25.0)
ck("H, L1 -> L8: L8 = L1 + H = 95 is computed",
   style(u, "L8") == "grey" and near(spin(u, "L8").value(), 95.0))
pick(u.cb_ai, S.AI_L1_L8)
type_in(u, "L1", 50.0)
ck("an L1 under the free length is refused: the spring would be "
   "pushed", u.res["fatal"] and style(u, "L1") == "red"
   and "not pulled but pushed" in messages(u), messages(u))
print("work forces          : L1, L8 typed give F = F0 + (L - L0) k; the "
      "assembly inputs move which length is computed; an L1 shorter "
      "than L0 is refused")


# 7 ------------------------------------------------------------ designs
for dt in S.EXT_DESIGN_TYPES:
    u = fresh()
    pick(u.cb_calc, S.EXT_DESIGN)
    before = copy.deepcopy(u.model)
    before["design_type"] = dt
    want = engine(before)
    pick(u.cb_dt, dt)
    r = u.res
    ck("%s: designed" % dt, not r["fatal"] and r["ok"], r["msgs"][:2])
    ck("%s: every value the design computed is taken into the fields"
       % dt, all((u.model[k] == v) if isinstance(v, str) else
                 near(u.model[k], v) for k, v in want["apply"].items()),
       want["apply"])
    for key in ("d", "n", "L0", "o1", "o2"):
        ck("%s: %s is computed, grey" % (dt, key), style(u, key) == "grey"
           and near(spin(u, key).value(), want["apply"][key]))
    chosen = dt in (S.DT_E_ASSY, S.DT_E_D)
    ck("%s: the hook type is %s" % (dt, "designed, its combos locked"
                                    if chosen else "given, open"),
       u.cb_h1.isEnabled() is (not chosen)
       and u.cb_h2.isEnabled() is (not chosen))
    ck("%s: D %s" % (dt, "designed" if dt in (S.DT_E_ASSY,
                                              S.DT_E_ASSY_HOOK)
                     else "given"),
       (style(u, "Dval") == "grey") is (dt in (S.DT_E_ASSY,
                                               S.DT_E_ASSY_HOOK)))
    ck("%s: the assembly dimensions %s" % (dt, "designed" if dt in (
        S.DT_E_D, S.DT_E_D_HOOK) else "given"),
       (style(u, "L1") == "grey" and style(u, "L8") == "grey")
       is (dt in (S.DT_E_D, S.DT_E_D_HOOK)))
    ck("%s: F1 %s" % (dt, "designed" if dt == S.DT_E_F8 else "given"),
       (style(u, "F1") == "grey") is (dt == S.DT_E_F8))
    ck("%s: the Design of Working Deflection is offered only for the "
       "types designing the assembly" % dt,
       u.cb_dw.isEnabled() is (dt in (S.DT_E_D, S.DT_E_D_HOOK)))
    ck("%s: the Design of Spring Diameter only for those designing D"
       % dt, u.cb_dd.isEnabled() is (dt in (S.DT_E_ASSY,
                                            S.DT_E_ASSY_HOOK)))
    ck("%s: the Spring Length group is closed while designing" % dt,
       not u.box_len.isEnabled())
    ck("%s: the Summary says what was designed" % dt,
       "Designed: wire d = " in messages(u))
    # the designed spring checks out: the same fields checked give the
    # same spring and loads
    pick(u.cb_calc, S.CALC_CHECK)
    rr = u.res
    ck("%s: checking the designed spring passes, at the designed lengths"
       % dt, rr["ok"] and near(rr["rows"]["L8"], want["apply"]["L8"],
                               1e-7), (rr["msgs"][:2]))
u = fresh()
pick(u.cb_calc, S.EXT_DESIGN)
pick(u.cb_dt, S.DT_E_D)
type_in(u, "F1", 6.0)
ck("no wire fits the formula's free-state stress: the stress is corrected "
   "within the recommended range",
   u.model["prestress"] == S.PS_FREE and "now Free Pre-stress" in
   messages(u), messages(u))
lo, mid, hi = S.ext_tau0(u.res["rows"]["c"])
ck("to a stress in 300/c ... 300/c + 60, shown in the opened field",
   lo - 1e-9 <= spin(u, "tau0").value() <= hi + 1e-9
   and not near(spin(u, "tau0").value(), mid)
   and style(u, "tau0") == "white" and u.sp_tau0.isEnabled(),
   spin(u, "tau0").value())
ck("and the combo says Free Pre-stress",
   items(u.cb_ps)[u.cb_ps.currentIndex()] == S.PS_FREE)
u = fresh()
pick(u.cb_ps, S.PS_NONE)
pick(u.cb_calc, S.EXT_DESIGN)
pick(u.cb_dt, S.DT_E_D_HOOK)
ck("Without Pre-stress a design gives the pitch, 0.3 ... 0.4 D",
   not u.res["fatal"] and style(u, "t") == "grey" and
   0.3 * 16.0 - 1e-9 <= spin(u, "t").value() <= 0.4 * 16.0 + 1e-9,
   (u.res["msgs"][:2], spin(u, "t").value()))
u = fresh()
pick(u.cb_calc, S.EXT_DESIGN)
pick(u.cb_dt, S.DT_E_ASSY)
ui_d = u.res["rows"]["D"]
u.btn_more.clicked.emit()
pick(u.cb_dd, S.DD_RANGE)
u.sp_Dmore.setValue(20.0)
ck("More: the Diameter Range designs the diameter nearest D' = 20",
   abs(u.res["rows"]["D"] - 20.0) < abs(ui_d - 20.0)
   and u.sp_Dmore.isEnabled(), (u.res["rows"]["D"], ui_d))
pick(u.cb_dt, S.DT_E_D)
ck("and is closed for a design type that takes D",
   not u.cb_dd.isEnabled() and not u.sp_Dmore.isEnabled())
print("designs              : the five design types, each taken back into "
      "the fields as the engine designs it and checking out; the hook "
      "type locked where it is designed; the corrected pre-stress; the "
      "pitch without pre-stress; the More options")


# 8 ---------------------------------------------------------- correction
u = fresh()
pick(u.cb_corr, S.CORR_BERG)
Kb = (8.0 + 0.5) / (8.0 - 0.75)
u.tabs.setCurrentIndex(1)
tr = tree_rows(u)
labs = [x[0] for x in tr["Results"]]
ck("Bergstrasser names the factor after its method",
   labs[0] == "Correction Factor (Bergstrasser) (K)", labs[0])
ck("K = (c + 0.5)/(c - 0.75)", near(u.res["rows"]["K"], Kb))
ck("and the initial extension follows it: F0 = pi d^3 tau0/(8 D K)",
   near(u.res["rows"]["F0"], math.pi * 8.0 * 67.5 / (8 * 16.0 * Kb)))
print("correction           : the method names the factor and moves K and "
      "the initial extension")


# 9 ----------------------------------------------------------- material
u = fresh()
u.ck_matdb.setChecked(False)
ck("Database cleared: the material fields are typed",
   style(u, "G") == "white" and locked(u, "G") is False)
type_in(u, "G", 70000.0)
ck("and a typed G is used: k = G d^4/(8 D^3 n)",
   near(u.res["rows"]["k"], 70000.0 * 16 / (8 * 4096 * 15.0)))
print("material             : the database fills and locks the fields; "
      "cleared, typed values are used")


# 10 ------------------------------------------------------------ dialogs
u = fresh()
d_us = u._us_dlg()
ck("the utilization factor dialog is named, with the extension page's "
   "band 0.85 ... 0.95",
   d_us.windowTitle() == "Utilization Factor of Material"
   and (d_us.rlo, d_us.rhi) == (0.85, 0.95)
   and any("0.85 ... 0.95" in t for t in _texts(_walk(d_us))))
rec = _Rec()
d_us.band._paint(rec)
ck("the band is drawn with its limits", "0.85" in rec.texts
   and "0.95" in rec.texts, rec.texts)
d_us.sp.setValue(0.92)
d_us._accept()
ck("its OK writes u_s = 0.92 back and recalculates",
   near(u.model["us"], 0.92) and near(u.res["rows"]["us_tauA"], 828.0))
pick(u.cb_ps, S.PS_FREE)
d_t0 = u._tau0_dlg()
ck("the free-state stress is picked in Initial Extension for Specified "
   "Diameters", d_t0.windowTitle() ==
   "Initial Extension for Specified Diameters")
ck("showing 300/c ... 300/c + 60 = 37.5 ... 97.5 MPa",
   near(d_t0.rlo, 37.5) and near(d_t0.rhi, 97.5))
txt = " ".join(_texts(_walk(d_t0)))
F0lo = math.pi * 8.0 * 37.5 / (8 * 16.0 * K_)
F0hi = math.pi * 8.0 * 97.5 / (8 * 16.0 * K_)
ck("and the initial extension that range gives, F0 = %.4g ... %.4g N"
   % (F0lo, F0hi), ("%.4g ... %.4g N" % (F0lo, F0hi)) in txt, txt)
d_t0.sp.setValue(70.0)
d_t0._accept()
ck("its OK writes tau0 = 70 back: F0 follows",
   near(spin(u, "tau0").value(), 70.0) and
   near(u.res["rows"]["F0"], math.pi * 8.0 * 70.0 / (8 * 16.0 * K_)))
pick(u.cb_ps, S.PS_NONE)
d_p = u._pitch_dlg()
ck("the pitch is picked in Pitch between Spring Coils, 0.3 ... 0.4 D",
   d_p.windowTitle() == "Pitch between Spring Coils"
   and near(d_p.rlo, 4.8) and near(d_p.rhi, 6.4))
d_p.sp.setValue(6.0)
d_p._accept()
ck("its OK writes t = 6 back: L_z = t n + d",
   near(spin(u, "t").value(), 6.0)
   and near(u.res["rows"]["Lz"], 6.0 * 15 + 2.0))
type_in(u, "Dval", 1.0)
ck("with no coil the dialogs do not open, and say why",
   u._pitch_dlg() is None and "there is no coil" in messages(u))
print("dialogs              : u_s, the free-state stress and the pitch are "
      "picked in a dialog showing the page's band; OK writes the value "
      "back and recalculates")


# 11 --------------------------------------------------- calculation off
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
    """The edges of the spine the last (or the given) sweep was made
    along, in order."""
    if pipe is None:
        sw = sweeps()
        if not sw:
            return []
        pipe = sw[-1]
    return list(pipe.kids[0].Edges)


def edge_points(e):
    return list(e.points) if e.kind == "BSplineCurve" else \
        [e.cargs[0], e.cargs[1]]


def spline_points(pipe=None):
    """The centreline a sweep was made along, read back off its spine:
    the points its edges run through, in order, each once."""
    out = []
    for e in spine_edges(pipe):
        ps = edge_points(e)
        if out and ps and out[-1] == ps[0]:
            ps = ps[1:]
        out.extend(ps)
    return out


def plumb_runs(P):
    """The runs of the centreline that stand plumb, up the axis - points
    one after another with the same x and y - as (first, last) indices:
    a raised hook's leg and a plain end bent up are drawn that way, and
    those are the runs the sweep has to make lines of. Found here from
    the coordinates alone, not by the builder's own test of three points
    in a line."""
    out = []
    i = 0
    while i < len(P) - 1:
        j = i
        while j < len(P) - 1 and near(P[j + 1][0], P[i][0], 1e-12) and \
                near(P[j + 1][1], P[i][1], 1e-12):
            j += 1
        if j - i >= 2:
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def unit(a, b):
    v = [b[k] - a[k] for k in range(3)]
    ln = math.sqrt(sum(x * x for x in v))
    return [x / ln for x in v]


def same_dir(v, w, tol=1e-9):
    return all(abs(v[k] - w[k]) <= tol for k in range(3))


u = fresh()
u.btn_calc_on.setChecked(False)
ck("off: the Calculation tab goes", not u.tabs.isTabEnabled(1))
ck("nothing is red or computed by a calculation",
   style(u, "L1") == "white" and style(u, "F1") == "white")
ck("the Summary says so", "The calculation is switched off" in
   messages(u))
doc = build(u)
pts = spline_points()
ck("OK builds from the Design tab at the free length",
   len(doc.objs) >= 1 and pts and near(max(p.z for p in pts), L0_ + 1.0)
   and any("free length L0 = 58.96 mm" in x for x in u.msgs),
   u.msgs[:3])
u = fresh()
u.btn_calc_on.setChecked(False)
pick(u.cb_inst, S.INST_CUSTOM)
type_in(u, "Lcustom", 75.0)
build(u)
ck("or at the Custom length typed",
   near(max(p.z for p in spline_points()), 76.0))
print("calculation off      : the Calculation tab goes, nothing is locked "
      "or red, OK builds from the Design tab at L0 or the typed length")


# 12 -------------------------------------------------------------- build
u = fresh()
doc = build(u)
objs = [o for o in doc.objs if getattr(o, "Name", "") == "ExtensionSpring"
        or getattr(o, "Label", "").startswith("Extension Spring d")]
ck("OK adds the spring to the document",
   len(objs) == 1 and objs[0].Label == "Extension Spring d2 x D16 x L0 "
   "58.96", [getattr(o, "Label", "") for o in doc.objs])
want_pts = S.ext_path(2.0, 16.0, 15.0, S.HK_FULL, 13.0, S.HK_FULL, 13.0,
                      L8_)[0]
pts = spline_points()
ck("the wire is the engine's centreline at the Work Load length L8: "
   "coils and hooks", len(pts) == len(want_pts) and all(
       near(p.x, q[0]) and near(p.y, q[1]) and near(p.z, q[2])
       for p, q in zip(pts, want_pts)), (len(pts), len(want_pts)))
ck("its hooks' insides are at 0 and L8: the wire's centre half a wire "
   "beyond", near(min(p.z for p in pts), -1.0)
   and near(max(p.z for p in pts), L8_ + 1.0))
eds = spine_edges()
ck("the spine is one edge a span - swept along one spline of hundreds of "
   "spans OpenCascade cannot hold the tube true - each cut from the "
   "spline at its knots", len(eds) == len(want_pts) - 1 and all(
       e.kind == "BSplineCurve" and len(e.points) == 2 for e in eds),
   (len(eds), len(want_pts), sorted(set(e.kind for e in eds))))
ck("full loops have no straight run: one spline through every point, "
   "no end held to a direction", not plumb_runs(want_pts) and [
       x.kw for x in PART_LOG if isinstance(x, Shape)
       and x.kind == "BSplineCurve"] == [{}])
sw = sweeps()
ck("one sweep, solid, with the corrected Frenet frame (a hook's legs "
   "have no curvature for the Frenet one)",
   len(sw) == 1 and sw[0].cargs == (True, False), [s.cargs for s in sw])
circ = [x for x in PART_LOG if isinstance(x, Shape) and x.kind == "Circle"]
c0 = circ[-1].cargs if circ else ()
sp_ = [x for x in PART_LOG if isinstance(x, Shape)
       and x.kind == "BSplineCurve"][-1]
t0 = sp_.tangentAt(sp_.FirstParameter)
ck("the wire's circle starts at the first point, square to the spine, "
   "of radius d/2", len(c0) == 3 and c0[0] == pts[0]
   and near(c0[1].x, t0.x) and near(c0[1].y, t0.y)
   and near(c0[1].z, t0.z) and near(c0[2], 1.0), c0)
sheets = getattr(doc, "sheets", {})
ck("the calculation goes to a sheet, titled with the spring and the "
   "verdict", "ExtensionSpring" in sheets, list(sheets))
try:
    title = sheets["ExtensionSpring"].cells.get("A1", "")
except Exception:
    title = str(sheets.get("ExtensionSpring"))
ck("the sheet's title names the hooks, the pre-stress and the verdict",
   "EXTENSION SPRING d = 2 mm, D = 16 mm, n = 15, L0 = 58.96 mm, full "
   "loops o1 = 13 / o2 = 13 mm, Recommended Pre-stress, Spring Check "
   "Calculation, passes" in str(title), title)
ck("the panel closes", closed["n"] >= 1)
for inst, L in ((S.INST_MIN, L1_), (S.INST_MAX, None)):
    u = fresh()
    pick(u.cb_inst, inst)
    want_L = L if L is not None else u.res["rows"]["L9"]
    ck("%s shows its length in the locked field" % inst,
       near(u.sp_Linst.value(), want_L) and u.sp_Linst.isReadOnly())
    build(u)
    ck("%s builds at its length" % inst,
       near(max(p.z for p in spline_points()), want_L + 1.0),
       max(p.z for p in spline_points()))
for hk, o_ in ((S.HK_RAISED, 13.0), (S.HK_NONE, 5.0)):
    u = fresh()
    pick(u.cb_h1, hk)
    pick(u.cb_h2, hk)
    type_in(u, "o1", o_)
    type_in(u, "o2", o_)
    r_ = u.res["rows"]
    Lh = S.ext_installed_length(u.model, u.res)
    P_ = S.ext_path(r_["d"], r_["D"], r_["n"], hk, r_["o1"], hk, r_["o2"],
                    Lh)[0]
    runs_ = plumb_runs(P_)
    build(u)
    eds = spine_edges()
    lines = [e for e in eds if e.kind == "LineSegment"]
    ck("%s: a straight leg at each end" % hk, len(runs_) == 2, runs_)
    ck("%s: each plumb run of the wire is swept along one line, from its "
       "first point to its last" % hk, len(lines) == len(runs_) and all(
           same_dir([e.cargs[0].x, e.cargs[0].y, e.cargs[0].z], P_[i])
           and same_dir([e.cargs[1].x, e.cargs[1].y, e.cargs[1].z], P_[j])
           for e, (i, j) in zip(lines, runs_)),
       [(e.cargs[0], e.cargs[1]) for e in lines])
    # a line keeps only its ends: the points inside it are not on the
    # spine, and need not be
    kept = [q for k, q in enumerate(P_)
            if not any(i < k < j for i, j in runs_)]
    sp_ = spline_points()
    ck("%s: every other span its own spline edge, the whole the engine's "
       "centreline" % hk, len(eds) == len(P_) - 1 - sum(
           j - i - 1 for i, j in runs_) and all(
           len(e.points) == 2 for e in eds if e.kind == "BSplineCurve")
       and len(sp_) == len(kept) and all(
           same_dir([p.x, p.y, p.z], q) for p, q in zip(sp_, kept)),
       (len(eds), len(P_), len(sp_), len(kept)))
    fits = [x for x in PART_LOG if isinstance(x, Shape)
            and x.kind == "BSplineCurve"]
    held = []
    for f in fits:
        kw = f.kw
        fl = list(kw.get("TangentFlags", []))
        held.append((kw.get("Scale"), [k for k, x in enumerate(fl) if x],
                     len(f.points)))
    # where a curved run meets a line it leaves (or arrives) along it:
    # the tangent there is the line's own direction, as given - with
    # FreeCAD's default Scale=True it would be stretched by the chord
    # and the curve overshoot
    want_held = []
    for k, f in enumerate(fits):
        fp = [[p.x, p.y, p.z] for p in f.points]
        ends = []
        for at, q in ((0, fp[0]), (len(fp) - 1, fp[-1])):
            for i, j in runs_:
                if (at == 0 and same_dir(q, P_[j])) or \
                        (at > 0 and same_dir(q, P_[i])):
                    ends.append((at, unit(P_[i], P_[j])))
        want_held.append(ends)
    ok_t = all(
        f.kw.get("Scale") is False and
        [k for k, x in enumerate(f.kw.get("TangentFlags", [])) if x] ==
        [at for at, _t in ends] and all(
            same_dir([f.kw["Tangents"][at].x, f.kw["Tangents"][at].y,
                      f.kw["Tangents"][at].z], t) for at, t in ends)
        if ends else f.kw == {}
        for f, ends in zip(fits, want_held))
    ck("%s: the splines that meet a line leave and arrive along it - "
       "tangent given as is, Scale off - the others free" % hk,
       ok_t and sum(len(e) for e in want_held) == sum(
           (i > 0) + (j < len(P_) - 1) for i, j in runs_), held)
    if hk == S.HK_NONE:
        c0 = [x for x in PART_LOG if isinstance(x, Shape)
              and x.kind == "Circle"][-1].cargs
        ck("a plain end bent up starts the sweep on its line: the circle "
           "at the wire's end, square to the line", eds[0].kind ==
           "LineSegment" and same_dir([c0[0].x, c0[0].y, c0[0].z], P_[0])
           and same_dir([c0[1].x, c0[1].y, c0[1].z],
                        unit(P_[runs_[0][0]], P_[runs_[0][1]])), c0)
u = fresh()
pick(u.cb_coil, S.COIL_LEFT)
build(u)
lp = spline_points()
ck("a left-hand coil is the right-hand one mirrored: y turned over",
   len(lp) == len(want_pts) and all(
       near(p.x, q[0]) and near(p.y, -q[1]) and near(p.z, q[2])
       for p, q in zip(lp, want_pts)))
place = {"axis": ((0.0, 5.0, 5.0), (1.0, 0.0, 0.0)),
         "plane": ((3.0, 0.0, 0.0), (1.0, 0.0, 0.0))}
u = fresh()
u.place = dict(place)
build(u)
fr, why = C._spr_frame(place)
o, (uu, vv, ww) = fr
pp = spline_points()
ck("on a picked axis and start plane the spring stands where the axis "
   "pierces the plane, along the axis",
   why is None and len(pp) == len(want_pts) and all(
       near(p.x, o[0] + uu[0] * q[0] + vv[0] * q[1] + ww[0] * q[2]) and
       near(p.y, o[1] + uu[1] * q[0] + vv[1] * q[1] + ww[1] * q[2]) and
       near(p.z, o[2] + uu[2] * q[0] + vv[2] * q[1] + ww[2] * q[2])
       for p, q in zip(pp, want_pts)))
ck("the start hook's inside on the plane x = 3, the end's at x = 3 + L8",
   near(min(p.x for p in pp), 3.0 - 1.0)
   and near(max(p.x for p in pp), 3.0 + L8_ + 1.0))
place2 = {"axis": ((0.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
          "plane": ((0.0, 2.0, 0.0), (0.0, 1.0, 0.0))}
fr2, why2 = C._spr_frame(place2)
o, (uu, vv, ww) = fr2
ck("(an axis along Y puts the coil's y across the world's x)",
   why2 is None and abs(vv[0]) > 0.99, fr2)
u = fresh()
u.place = dict(place2)
pick(u.cb_coil, S.COIL_LEFT)
build(u)
pp = spline_points()
ck("a left hand on a placed axis is the same spring mirrored in its own "
   "frame", len(pp) == len(want_pts) and all(
       near(p.x, o[0] + uu[0] * q[0] - vv[0] * q[1] + ww[0] * q[2]) and
       near(p.y, o[1] + uu[1] * q[0] - vv[1] * q[1] + ww[1] * q[2]) and
       near(p.z, o[2] + uu[2] * q[0] - vv[2] * q[1] + ww[2] * q[2])
       for p, q in zip(pp, want_pts)))
u = fresh()
type_in(u, "F8", 200.0)
_warns[:] = []
doc = build(u)
ck("a spring that does not pass is built only with a warning",
   any("does NOT pass" in x for x in u.msgs[:1]) and
   any("extension spring was built although it does NOT pass" in w
       for w in _warns), (u.msgs[:2], _warns))
u = fresh()
pick(u.cb_ps, S.PS_FREE)
type_in(u, "tau0", 950.0)
pick(u.cb_inst, S.INST_MAX)
ck("with no limit length, Max. Load has no length: the field shows the "
   "minimum, the Summary says why", near(u.sp_Linst.value(),
                                          u.sp_Linst.minimum())
   and "cannot be modelled at Max. Load" in messages(u), messages(u))
doc = build(u)
ck("and OK builds nothing there", not sweeps() and
   any("no limit length L9" in x for x in u.msgs), u.msgs[:2])
u = fresh()
type_in(u, "o1", 60.0)
ck("stretched to its Work Load length a full loop of 30 d clears the "
   "coils", "would run into the wire" not in messages(u))
pick(u.cb_inst, S.INST_CUSTOM)
type_in(u, "Lcustom", 32.96 + 120.0)
ck("but at its free length, the coils closed, it reaches back into them: "
   "the Summary says so before OK", "would run into the wire" in
   messages(u) and "cannot be modelled at the Custom length" in
   messages(u), messages(u))
doc = build(u)
ck("and OK builds nothing", not sweeps() and
   any("Nothing was built at the Custom length" in x for x in u.msgs),
   u.msgs[:2])
print("build                : OK sweeps the engine's centreline - coils "
      "and hooks - at the installed length, mirrors a left hand, stands "
      "on the picked plane and axis, writes the sheet; it refuses a "
      "length that does not exist and a hook that runs into the wire")


# 13 ------------------------------------------------------------ preview
u = fresh()
cv = u.canvases[0]
rec = paint(cv)
ck("the preview names the length it shows",
   "Work Load at 92.85 mm (L0 58.96 mm)" in rec.texts, rec.texts)
ck("and the spring", "d 2, D 16, n 15, right-hand" in rec.texts
   and "Full loop / Full loop" in rec.texts, rec.texts)
near_pen = ((225, 170, 90), False)
far_pen = ((120, 130, 145), False)


def slopes(rec_):
    """How many of the near (bright) strands rise to the right and how
    many to the left, on the screen."""
    right = left = 0
    for ln, pen in zip(rec_.lines, rec_.pens):
        if pen != near_pen:
            continue
        x0, y0, x1, y1 = ln
        if y1 > y0:
            x0, y0, x1, y1 = x1, y1, x0, y0
        if y1 == y0:
            continue
        if x1 > x0:
            right += 1
        elif x1 < x0:
            left += 1
    return right, left


rr, rl = slopes(rec)
ck("the wire is drawn through the centreline it is swept along",
   len([1 for p_ in rec.pens if p_ in (near_pen, far_pen)]) ==
   len(u.geo["pts"]) - 1, len(rec.lines))
ck("a right-hand coil's near strands rise to the right", rr > 4 * rl,
   (rr, rl))
pick(u.cb_coil, S.COIL_LEFT)
rec = paint(cv)
ll, lr = slopes(rec)
ck("a left-hand coil's to the left - the preview tells them apart",
   lr > 4 * ll and "d 2, D 16, n 15, left-hand" in rec.texts,
   (ll, lr, rec.texts))
type_in(u, "Dval", 1.5)
rec = paint(cv)
ck("a spring that cannot be made is not drawn",
   rec.texts == ["no spring - see the Summary of Messages"], rec.texts)
type_in(u, "Dval", 16.0)
type_in(u, "o1", 60.0)
pick(u.cb_inst, S.INST_CUSTOM)
type_in(u, "Lcustom", 32.96 + 120.0)
rec = paint(cv)
ck("nor one that cannot stand at its length",
   rec.texts == ["the spring cannot stand at 153 mm"], rec.texts)
type_in(u, "o1", 13.0)
pick(u.cb_inst, S.INST_WORK)
u.btn_calc_on.setChecked(False)
rec = paint(cv)
ck("with the calculation off it is drawn at its free length",
   "Work Load at 58.96 mm (L0 58.96 mm)" in rec.texts, rec.texts)
for cv in u.canvases:
    cv.paintEvent(None)
ck("every preview painted without an error", not _painterrs, _painterrs)
print("preview              : the wire drawn at the length it is built at, "
      "near strands bright, so a left hand shows as one; refused when it "
      "cannot be made")


# 14 --------------------------------------------- spring reference image
u = fresh()
dlg = u._ref_dlg()
ck("Spring Reference Image opens beside the panel, not over it",
   dlg.windowTitle() == "Spring Reference Image" and dlg.isVisible())
ck("and is the same window when pressed again", u._ref_dlg() is dlg)
rec = paint(dlg.image)
for lab in ("L0", "o1", "o2", "Lz", "d", "D"):
    ck("the image names %s" % lab, lab in rec.texts, rec.texts)
ck("and says which diameter is typed",
   "D: Mean Diameter, the diameter typed" in rec.texts)
lines0 = list(rec.lines)
pick(u.cb_diain, S.DIA_OUTER)
rec = paint(dlg.image)
ck("Outer: it dimensions the outside diameter D1",
   "D1" in rec.texts and "D" not in rec.texts and
   "D1: Outside Diameter, the diameter typed" in rec.texts, rec.texts)
pick(u.cb_diain, S.DIA_INNER)
rec = paint(dlg.image)
ck("Inner: the inside diameter D2", "D2" in rec.texts
   and "D2: Inside Diameter, the diameter typed" in rec.texts)
pick(u.cb_diain, S.DIA_MEAN)
type_in(u, "d", 3.0)
type_in(u, "o1", 20.0)
pick(u.cb_h1, S.HK_HALF)
rec = paint(dlg.image)
ck("as Inventor's, it does not follow the wire, the lengths or the "
   "hooks: it is a key to the names", rec.lines == lines0)
print("reference image      : the basic dimensions named, the typed "
      "diameter dimensioned; it follows the Spring Diameter choice only")


# 15 -------------------------------------------------------------- hosts
t = task_cls()
ck("the Task panel host builds", t.form is not None
   and t.getStandardButtons() == 0)
dl = dlg_cls()
ck("the floating dialog is named",
   dl.windowTitle() == "Extension Spring Component Generator")
cmd = C.SpringExtension()
res = cmd.GetResources()
ck("the command is Extension Spring, on S, E",
   res["MenuText"] == "Extension Spring" and res["Accel"] == "S, E")
ck("its icon file exists", os.path.exists(os.path.join(
    os.path.dirname(C.__file__), "icons", "springext.svg")))
src = open(C.__file__, encoding="utf-8").read()
ck("the command is registered",
   '_add("DynFrame_SpringExtension", SpringExtension)' in src)
ck("the old modal is gone", src.count("class SpringExtension") == 1
   and "Extension Spring (EN 13906-2)" not in src)
got = []
old = C._cfd_dock
C._cfd_dock = lambda f: got.append(f()) or True
try:
    cmd.Activated()
finally:
    C._cfd_dock = old
ck("Activated docks the generator in the Task panel",
   len(got) == 1 and hasattr(got[0], "ui") and got[0].ui.res["ok"]
   and got[0].ui.KIND == "extension")
print("hosts                : Task panel and floating dialog build; the "
      "command opens the generator")


# ---------------------------------------------------------------- verdict
ck("no error was reported", not _errs, _errs)
ck("nothing threw inside a paintEvent", not _painterrs, _painterrs)

if FAIL:
    print("\nFAILURES")
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("\nall extension spring panel checks passed")
