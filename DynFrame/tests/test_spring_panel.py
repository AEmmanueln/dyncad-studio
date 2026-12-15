"""Compression Spring Component Generator panel test: build the real panel
against the Qt stand-in and check it is the generator Inventor's is,
control for control - the Design tab with the Spring Reference Image,
the placement (axis, start plane, Flip, installed length, coil
direction), the wire, the spring start and end coils, the length inputs
and the diameter; the Calculation tab with its three strength
calculations, the three design types and their options, the curvature
correction, the loads, the dimensions, the coil rounding, the material
with its database lock, the utilization and fatigue factor dialogs, the
buckling and fatigue checks, the assembly dimensions and the More
options; the switch that turns the calculation off; the Results pane,
the Summary of Messages, the preview, and an OK that sweeps the right
coil in the right place.

Run from the repository root:
    python3 DynFrame/tests/test_spring_panel.py

The mechanics are validated in validate.py; what can only be caught here
is a panel that parses but cannot be opened, a field that is an input
when the calculation fills it (or the other way round), a design that is
not taken back into the fields, a dialog whose OK changes nothing, a
material that does not lock, a placement that picks nothing, or a
builder that sweeps a coil somewhere other than where the axis is.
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

ui_cls, task_cls, dlg_cls = C._spr_classes("compression")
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
    return S.comp_calculate(copy.deepcopy(model))


V = FreeCAD.Vector


# 1 -------------------------------------------------------------- frame
ALL = _texts(_walk(ui.root))
ck("the panel is named as Inventor names it",
   ui.root.windowTitle() == "Compression Spring Component Generator",
   ui.root.windowTitle())
ck("two tabs, Design and Calculation",
   [ui.tabs.tabText(i) for i in range(ui.tabs.count())]
   == ["Design", "Calculation"])
ck("the calculation switch says what Inventor's tooltip says",
   ui.btn_calc_on.toolTip() == "Enables/disables calculation")
ck("and starts on", ui.btn_calc_on.isChecked())
for lab in ("Placement", "Axis", "Start Plane", "Flip", "Installed Length",
            "Coil Direction", "Spring Wire", "Wire Diameter d (mm)",
            "Spring Start", "Spring End", "Closed End Coils",
            "Transition Coils", "Ground Coils", "Spring Length",
            "Length Inputs", "Loose Spring Length L0 (mm)", "Pitch t (mm)",
            "Active Coils n", "Spring Diameter",
            "Spring Strength Calculation", "Calculation Options",
            "Design Type", "Method of Stress Curvature Correction",
            "Design of Assembly Dimensions", "Load", "Min. Load F1 (N)",
            "Max. Load F8 (N)", "Dimensions", "Spring Coils",
            "Rounding of Coil Number", "Spring Material", "Material",
            "Ultimate Tensile Stress (MPa)",
            "Allowable Torsional Stress (MPa)",
            "Modulus of Elasticity in Shear (MPa)", "Density (kg/m3)",
            "Utilization Factor of Material", "Check of Buckling",
            "Fatigue Loading", "Spring Life N (x1000 deflections)",
            "Safety Factor k_f", "Assembly Dimensions",
            "Min. Load Length L1 (mm)", "Max. Load Length L8 (mm)",
            "Working Stroke H (mm)", "More >>", "More Options",
            "Design of Working Deflection", "Design of Spring Diameter",
            "Calculate", "OK", "Cancel", "Results",
            "Summary of Messages"):
    ck("the panel shows %r" % lab, lab in ALL)
for cb, want in ((ui.cb_inst, S.INSTALLED),
                 (ui.cb_coil, (S.COIL_RIGHT, S.COIL_LEFT)),
                 (ui.cb_lenin, S.LENGTH_INPUTS),
                 (ui.cb_diain, S.DIAMETER_INPUTS),
                 (ui.cb_calc, S.COMP_CALCS),
                 (ui.cb_dt, S.COMP_DESIGN_TYPES),
                 (ui.cb_corr, S.CORRECTIONS),
                 (ui.cb_ad, S.ASSEMBLY_DESIGNS),
                 (ui.cb_buck, S.BUCKLING), (ui.cb_fat, S.FATIGUE),
                 (ui.cb_ai, S.ASSEMBLY_INPUTS),
                 (ui.cb_dw, S.DEFLECTION_DESIGNS),
                 (ui.cb_dd, S.DIAMETER_DESIGNS)):
    ck("a combo offers exactly the engine's list %r" % (want[:1],),
       items(cb) == list(want), items(cb))
ck("the three strength calculations, named as Inventor names them",
   items(ui.cb_calc) == ["Compression Spring Design",
                         "Spring Check Calculation",
                         "Work Forces Calculation"])
ck("the installed length offers Min. Load, Work Load, Max. Load, Custom",
   items(ui.cb_inst) == ["Min. Load", "Work Load", "Max. Load", "Custom"])
ck("the coil rounding offers 0.1, 0.25, 0.5 and 1",
   items(ui.cb_round) == ["0.1", "0.25", "0.5", "1"])
ck("the material list is the database and a user material",
   items(ui.cb_mat) == S.material_names() + [S.MAT_USER])
ck("the Results pane starts hidden", not ui.results.isVisible())
ui.btn_chev.clicked.emit()
ck("the chevron shows it", ui.results.isVisible()
   and ui.btn_chev.text() == "<<")
ui.btn_chev.clicked.emit()
ck("and hides it again", not ui.results.isVisible()
   and ui.btn_chev.text() == ">>")
ck("the Summary of Messages starts hidden", not ui.messages.isVisible())
ui.btn_msg.clicked.emit()
ck("its button shows it", ui.messages.isVisible())
ui.btn_msg.clicked.emit()
ck("More options start folded", not ui.box_more.isVisible())
ui.btn_more.clicked.emit()
ck("More >> unfolds them", ui.box_more.isVisible()
   and ui.btn_more.text() == "<< Less")
ui.btn_more.clicked.emit()
ck("and << Less folds them", not ui.box_more.isVisible()
   and ui.btn_more.text() == "More >>")
print("frame                : two tabs, the calculation switch, the "
      "chevrons, More options; every combo offers the engine's list")


# 2 ----------------------------------------------------------- defaults
r = ui.res
ck("the default spring is calculated", r is not None and not r["fatal"])
ck("and passes", r["ok"])
ref = engine(ui.model)
ck("the panel's rows are the engine's rows",
   set(r["rows"]) == set(ref["rows"]) and
   all(near(r["rows"][k], ref["rows"][k]) for k in ref["rows"]))
ck("the default spring: k 2.5156 N/mm", near(r["rows"]["k"], 2.515625))
ck("Spring Check fills L1 = 48.0745 mm",
   near(spin(ui, "L1").value(), 48.07453416149068))
ck("and L8 = 28.1988 mm", near(spin(ui, "L8").value(), 28.198757763975156))
ck("and the stroke H", near(spin(ui, "H").value(),
                            48.07453416149068 - 28.198757763975156))
ck("the verdict says it passes",
   ui.res_verdict.text() == "The spring passes the calculation.")
ui.tabs.setCurrentIndex(0)
tr = tree_rows(ui)
ck("on the Design tab the Results pane lists the spring: c, D, D1, D2",
   list(tr) == ["Spring"] and [x[0] for x in tr["Spring"]] ==
   ["Spring Index (c)", "Mean Spring Diameter (D)",
    "Outside Spring Diameter (D1)", "Inside Spring Diameter (D2)"], tr)
ck("with the values: c 10, D 20, D1 22, D2 18",
   [x[1] for x in tr["Spring"]] == ["10", "20", "22", "18"], tr)
ui.tabs.setCurrentIndex(1)
tr = tree_rows(ui)
ck("on the Calculation tab it lists the results",
   list(tr) == ["Results"], list(tr))
want = [k for k, _l, _s, _u in S.COMP_ROWS if k in r["rows"]]
ck("every result row the engine gave, in the page's order",
   len(tr["Results"]) == len(want) == len(S.COMP_ROWS),
   (len(tr["Results"]), len(want)))
labs = [x[0] for x in tr["Results"]]
ck("the rows are named as Inventor names them",
   labs[:4] == ["Space between Coils of Free Spring (a)",
                "Pitch of Free Spring (t)",
                "Wahl Correction Factor (Kw)", "Spring Constant (k)"]
   and "Critical Speed of Springs (v)" in labs
   and "Natural Frequency of Spring Surge (f)" in labs, labs)
vals = dict((x[0], x[1]) for x in tr["Results"])
ck("each value is the engine's, to five figures",
   vals["Max. Load Stress (tau8)"] == "%.5g" % r["rows"]["tau8"]
   and vals["Spring Mass (m)"] == "%.5g" % r["rows"]["m"], vals)
ck("no buckling or fatigue rows while those checks are off",
   "Buckling and fatigue" not in tr)
ck("the Summary says it passes and why",
   "- The spring passes the calculation." in messages(ui)
   and "L_minF = 23.2 mm" in messages(ui)
   and "765 MPa" in messages(ui), messages(ui))
print("defaults             : the check passes; the Results pane lists c, "
      "D, D1, D2 on the Design tab and the page's results on the "
      "Calculation tab, each the engine's value")


# 3 ------------------------------------------- which fields are inputs
ck("Spring Check: F1 and F8 are typed",
   style(ui, "F1") == "white" and style(ui, "F8") == "white"
   and locked(ui, "F1") is False)
ck("and L1, L8, H are computed - grey and locked",
   all(style(ui, k) == "grey" and locked(ui, k) for k in ("L1", "L8",
                                                          "H")))
ck("the material fields are the database's - grey and locked",
   all(style(ui, k) == "grey" and locked(ui, k)
       for k in ("su", "tauA", "G", "rho")))
ck("the utilization factor is typed", style(ui, "us") == "white")
ck("L0, n are typed and the pitch t follows from them",
   style(ui, "L0") == "white" and style(ui, "n") == "white"
   and style(ui, "t") == "grey" and locked(ui, "t"))
ck("d and D are typed on both tabs, the two boxes kept in step",
   len(ui.spins["d"]) == 2 and len(ui.spins["Dval"]) == 2
   and style(ui, "d") == "white" and style(ui, "Dval") == "white")
pick(ui.cb_lenin, S.LI_L0_T)
ck("L0, t -> n: the coils are computed",
   style(ui, "n") == "grey" and style(ui, "t") == "white")
pick(ui.cb_lenin, S.LI_T_N)
ck("t, n -> L0: the free length is computed",
   style(ui, "L0") == "grey" and style(ui, "n") == "white"
   and style(ui, "t") == "white")
type_in(ui, "t", 6.0)
dims = S.comp_dims(ui.model)
ck("typing t gives the free length the engine gives",
   near(spin(ui, "L0").value(), dims[3]) and near(dims[2], 8.0)
   and not near(dims[3], 60.0), dims)
ck("both L0 boxes show it",
   all(near(sp.value(), dims[3]) for sp in ui.spins["L0"]))
pick(ui.cb_lenin, S.LI_L0_N)
type_in(ui, "L0", 60.0)
ck("back to L0, n -> t: the pitch is 7.125 again",
   near(spin(ui, "t").value(), 7.125), spin(ui, "t").value())
ck("the assembly-input choice is off in a check (L1, L8 come from F)",
   not ui.cb_ai.isEnabled())
ck("the Design Type is off unless designing", not ui.cb_dt.isEnabled())
ck("the Spring Length group is open in a check", ui.box_len.isEnabled())
print("inputs               : typed fields white, computed grey and "
      "locked; the length inputs move which of L0, t, n is computed")


# 4 ------------------------------------------------- diameter inputs
pick(ui.cb_diain, S.DIA_OUTER)
ck("Outer: the box is relabelled", ui.lbl_D.text() ==
   "Outside Diameter (mm)" and ui.lbl_D2.text() == "Outside Diameter (mm)")
ck("and the value converted, not reinterpreted: 22 mm",
   near(spin(ui, "Dval").value(), 22.0) and near(ui.res["rows"]["D"], 20.0))
pick(ui.cb_diain, S.DIA_INNER)
ck("Inner: 18 mm, the same spring",
   near(spin(ui, "Dval").value(), 18.0) and near(ui.res["rows"]["D"], 20.0)
   and ui.lbl_D.text() == "Inside Diameter (mm)")
type_in(ui, "Dval", 20.0)
ck("an inside diameter of 20 is a mean of 22",
   near(ui.res["rows"]["D"], 22.0) and near(ui.res["rows"]["D2"], 20.0))
pick(ui.cb_diain, S.DIA_MEAN)
ck("Median: back to the mean, 22", near(spin(ui, "Dval").value(), 22.0)
   and ui.lbl_D.text() == "Mean Diameter (mm)")
type_in(ui, "Dval", 20.0)
print("diameter             : Outer, Median, Inner relabel the box and "
      "convert the value; the spring stays the same")


# 5 ----------------------------------------------------------- red fields
type_in(ui, "F8", 200.0)
r = ui.res
ck("F8 = 200 N fails", not r["ok"] and not r["fatal"])
ck("the failing inputs are red: F8, u_s, and L8 below L_minF",
   style(ui, "F8") == "red" and style(ui, "us") == "red"
   and style(ui, "L8") == "red", (style(ui, "F8"), style(ui, "us"),
                                  style(ui, "L8")))
ck("F1 is not", style(ui, "F1") == "white")
ck("the verdict says so", "does NOT pass" in ui.res_verdict.text())
ck("the Summary names both checks",
   "The spring does NOT pass: length, strength." in messages(ui)
   and "EXCEEDS the allowable" in messages(ui), messages(ui))
type_in(ui, "F8", 80.0)
ck("back to 80 N: nothing is red",
   all(style(ui, k) != "red" for k in ui.spins), [
       k for k in ui.spins if style(ui, k) == "red"])
type_in(ui, "Dval", 1.5)
r = ui.res
ck("a coil no bigger than its wire cannot be calculated", r["fatal"])
ck("the wire and the diameter are red",
   style(ui, "Dval") == "red" and style(ui, "d") == "red")
ck("the Results pane says so and lists nothing",
   "cannot be calculated" in ui.res_verdict.text()
   and ui.res_tree.topLevelItemCount() == 0)
ck("the Summary says why",
   "is not larger than the wire" in messages(ui), messages(ui))
type_in(ui, "Dval", 20.0)
ck("back to 20 mm it passes", ui.res["ok"])
print("red fields           : a failing load paints F8, u_s and L8 red; a "
      "coil smaller than its wire is refused with d and D red")


# 6 ---------------------------------------------------------- work forces
pick(ui.cb_calc, S.CALC_FORCES)
ck("Work Forces: L1 and L8 become inputs and F1, F8 are computed",
   style(ui, "L1") == "white" and style(ui, "L8") == "white"
   and style(ui, "F1") == "grey" and style(ui, "F8") == "grey"
   and style(ui, "H") == "grey")
ck("the load group is off", not ui.box_load.isEnabled())
ck("the assembly-input choice is on", ui.cb_ai.isEnabled())
type_in(ui, "L1", 48.0)
type_in(ui, "L8", 28.0)
k = ui.res["rows"]["k"]
ck("F1 = k (L0 - L1) = 30.1875 N", near(spin(ui, "F1").value(),
                                       k * (60.0 - 48.0))
   and near(spin(ui, "F1").value(), 30.1875))
ck("F8 = k (L0 - L8) = 80.5 N", near(spin(ui, "F8").value(), 80.5))
pick(ui.cb_ai, S.AI_H_L1)
ck("H, L1 -> L8: L8 is computed, H typed",
   style(ui, "L8") == "grey" and style(ui, "H") == "white")
type_in(ui, "H", 10.0)
ck("L8 = L1 - H", near(spin(ui, "L8").value(), 38.0))
pick(ui.cb_ai, S.AI_H_L8)
ck("H, L8 -> L1: L1 is computed",
   style(ui, "L1") == "grey" and style(ui, "L8") == "white")
type_in(ui, "L8", 28.0)
ck("L1 = L8 + H", near(spin(ui, "L1").value(), 38.0))
pick(ui.cb_ai, S.AI_L1_L8)
type_in(ui, "L1", 48.0)
pick(ui.cb_calc, S.CALC_CHECK)
ck("back to Spring Check the loads are typed again",
   style(ui, "F1") == "white" and ui.box_load.isEnabled())
type_in(ui, "F1", 30.0)
type_in(ui, "F8", 80.0)
ck("and the default spring is back", near(spin(ui, "L8").value(),
                                         28.198757763975156))
print("work forces          : L1, L8 typed give F1 = 30.19 N and F8 = "
      "80.5 N; the three assembly inputs move which length is computed")


# 7 ------------------------------------------------------------ designs
u = fresh()
pick(u.cb_calc, S.COMP_DESIGN)
ck("design: the Design Type is on, the Spring Length group off",
   u.cb_dt.isEnabled() and not u.box_len.isEnabled())
ck("the lengths the check computed carry into the design as its inputs",
   near(u.model["L1"], 48.07453416149068)
   and near(u.model["L8"], 28.198757763975156))
type_in(u, "L1", 48.0)
type_in(u, "L8", 28.0)
ck("F, Assembly Dimensions -> d, L0, n, D: wire 1.6 mm, 12 coils",
   near(spin(u, "d").value(), 1.6) and near(spin(u, "n").value(), 12.0)
   and near(spin(u, "L0").value(), 60.0), (spin(u, "d").value(),
                                           spin(u, "n").value()))
ck("and D = 13.002 mm", abs(spin(u, "Dval").value() - 13.0023) < 1e-4,
   spin(u, "Dval").value())
ck("both d boxes and both n boxes show the design",
   all(near(sp.value(), 1.6) for sp in u.spins["d"])
   and all(near(sp.value(), 12.0) for sp in u.spins["n"]))
ck("the designed fields are grey and locked: d, n, L0, t, D, H",
   all(style(u, k) == "grey" and locked(u, k)
       for k in ("d", "n", "L0", "t", "Dval", "H")))
ck("the loads and L1, L8 stay typed",
   all(style(u, k) == "white" for k in ("F1", "F8", "L1", "L8")))
ck("the designed spring passes", u.res["ok"])
ck("the Summary names the design",
   "Designed: wire d = 1.6 mm, D = 13 mm, n = 12 active coils" in
   messages(u), messages(u))
ck("Design of Assembly Dimensions is off for this type",
   not u.cb_ad.isEnabled())
ck("the diameter options are on for it", u.cb_dd.isEnabled()
   and not u.cb_dw.isEnabled())

pick(u.cb_dt, S.DT_C_D)
before = copy.deepcopy(u.model)
type_in(u, "Dval", 20.0)
ck("F, D -> d, L0, n, Assembly Dimensions: D is typed now",
   style(u, "Dval") == "white" and style(u, "F1") == "white")
ck("L1, L8 and H are designed", all(style(u, k) == "grey"
                                    for k in ("L1", "L8", "H")))
ck("wire 1.9 mm, 2.5 coils, L0 = 21.75 mm",
   near(u.model["d"], 1.9) and near(u.model["n"], 2.5)
   and abs(u.model["L0"] - 21.7511) < 1e-4, (u.model["d"], u.model["n"],
                                             u.model["L0"]))
before["Dval"] = 20.0
eng = engine(before)
ck("which is exactly the engine's design from the same inputs",
   all(near(u.model[k], v) for k, v in eng["apply"].items()),
   eng["apply"])
ck("Design of Assembly Dimensions is on for this type",
   u.cb_ad.isEnabled() and u.cb_dw.isEnabled() and not u.cb_dd.isEnabled())
pick(u.cb_ad, S.AD_L1)
ck("L1 specified: L1 becomes an input", style(u, "L1") == "white"
   and style(u, "L8") == "grey")
type_in(u, "L1", 48.0)
ck("L1 = 48: 2.5 coils, L0 = 52.575 mm",
   near(u.model["n"], 2.5) and abs(u.model["L0"] - 52.5754) < 1e-4
   and near(spin(u, "L1").value(), 48.0), (u.model["n"], u.model["L0"]))
pick(u.cb_ad, S.AD_L8)
type_in(u, "L8", 28.0)
ck("L8 = 28 specified: 2 coils, L0 = 37.761 mm",
   near(u.model["n"], 2.0) and abs(u.model["L0"] - 37.7609) < 1e-4
   and style(u, "L8") == "white" and style(u, "L1") == "grey",
   (u.model["n"], u.model["L0"]))
pick(u.cb_ad, S.AD_ALL)
ui_more = u
u.btn_more.clicked.emit()
ck("the deflection options' box is off while Not Specified",
   not u.sp_Hval.isEnabled())
pick(u.cb_dw, S.DW_MIN)
ck("Minimum Working Deflection: the box is named and holds H_min",
   u.lbl_Hval.text() == "Minimum Working Deflection H_min (mm)"
   and near(u.sp_Hval.value(), 10.0) and u.sp_Hval.isEnabled())
ck("and the design meets it: 3.5 coils, H = 10.68 mm",
   near(u.model["n"], 3.5) and abs(u.model["H"] - 10.676) < 1e-3
   and u.model["H"] >= 10.0, (u.model["n"], u.model["H"]))
u.sp_Hval.setValue(15.0)
ck("typing 15 mm in the box stores H_min", near(u.model["Hmin"], 15.0))
ck("and the next design has at least 15 mm", u.model["H"] >= 15.0
   and u.res["ok"], u.model["H"])
pick(u.cb_dw, S.DW_MAX)
ck("Maximum Working Deflection: the box holds H_max = 30",
   u.lbl_Hval.text() == "Maximum Working Deflection H_max (mm)"
   and near(u.sp_Hval.value(), 30.0))
u.sp_Hval.setValue(5.0)
ck("H_max = 5 mm gives a stroke of no more than 5 mm",
   u.model["H"] <= 5.0 + 1e-9 and near(u.model["Hmax"], 5.0),
   u.model["H"])
pick(u.cb_dw, S.DW_RANGE)
ck("Deflective Range: the demanded deflection H' = 20",
   u.lbl_Hval.text() == "Demanded Deflection H' (mm)"
   and near(u.sp_Hval.value(), 20.0))
ck("6.5 coils, H = 19.83 mm", near(u.model["n"], 6.5)
   and abs(u.model["H"] - 19.8268) < 1e-3, (u.model["n"], u.model["H"]))
pick(u.cb_dw, S.DW_NONE)
pick(u.cb_dt, S.DT_C_ASSY)
type_in(u, "L1", 48.0)
type_in(u, "L8", 28.0)
ck("back to the first type with L1 48, L8 28: d 1.6, n 12 again",
   near(u.model["d"], 1.6) and near(u.model["n"], 12.0))
ck("the deflection options are off for it, the diameter ones on",
   not u.cb_dw.isEnabled() and u.cb_dd.isEnabled())
pick(u.cb_dd, S.DD_MIN)
ck("Minimum Diameter: the box holds D2_min",
   u.lbl_Dmore.text() == "Minimum Inside Diameter D2_min (mm)"
   and near(u.sp_Dmore.value(), 10.0) and u.sp_Dmore.isEnabled())
u.sp_Dmore.setValue(15.0)
ck("D2_min = 15 gives an inside diameter of at least 15",
   u.res["rows"]["D2"] >= 15.0 - 1e-9 and near(u.model["D2min"], 15.0),
   u.res["rows"]["D2"])
pick(u.cb_dd, S.DD_MAX)
# No spring of the series fits inside 14 mm for these loads: 1.6 mm wire
# needs 14 coils at D 12.4 and is then too long solid for L8 = 28, and
# 1.5 mm wire at D 12.5 is stressed to 887 MPa against 765.
u.sp_Dmore.setValue(14.0)
ck("D1_max = 14 has no spring, and the panel says so",
   u.res["fatal"] and "No spring of the wire series" in messages(u),
   messages(u))
u.sp_Dmore.setValue(15.0)
ck("D1_max = 15 gives an outside diameter of no more than 15",
   not u.res["fatal"] and u.res["rows"]["D1"] <= 15.0 + 1e-9,
   u.res["rows"].get("D1"))
pick(u.cb_dd, S.DD_RANGE)
u.sp_Dmore.setValue(20.0)
ck("Diameter Range D' = 20: wire 1.9, 6.5 coils, D = 20.058",
   near(u.model["d"], 1.9) and near(u.model["n"], 6.5)
   and abs(u.res["rows"]["D"] - 20.0581) < 1e-4,
   (u.model["d"], u.model["n"], u.res["rows"]["D"]))
pick(u.cb_dd, S.DD_NONE)
for rd in ("1", "0.25", "0.1"):
    pick(u.cb_round, rd)
    q = float(rd)
    n_ = u.model["n"]
    ck("rounding %s: the designed coils are a multiple of it" % rd,
       abs(n_ / q - round(n_ / q)) < 1e-9 and near(u.model["round"], q),
       n_)
pick(u.cb_round, "0.5")
pick(u.cb_dt, S.DT_C_F8)
type_in(u, "Dval", 20.0)
ck("F8, D, Assembly Dim. -> d, L0, n, F1: F1 is designed",
   style(u, "F1") == "grey" and style(u, "F8") == "white"
   and style(u, "Dval") == "white")
ck("wire 1.9 mm, 4.5 coils, F1 = 7.147 N",
   near(u.model["d"], 1.9) and near(u.model["n"], 4.5)
   and abs(spin(u, "F1").value() - 7.1469) < 1e-4,
   (u.model["d"], u.model["n"], spin(u, "F1").value()))
print("designs              : the three design types, the assembly, "
      "deflection and diameter options and the coil rounding, each taken "
      "back into the fields as the engine designs it")


# 8 -------------------------------------------------- correction factor
u = fresh()
for meth in S.CORRECTIONS:
    pick(u.cb_corr, meth)
    c_ = 10.0
    K = S.correction(meth, c_)
    rr = u.res["rows"]
    ck("%s: the correction factor shown is the method's" % meth,
       near(rr["K"], K), (rr["K"], K))
    ck("%s: and tau8 = K 8 F8 D/(pi d^3)" % meth,
       near(rr["tau8"], K * 8 * 80.0 * 20.0 / (math.pi * 8.0)))
    u.tabs.setCurrentIndex(1)
    labs = [x[0] for x in tree_rows(u)["Results"]]
    want = ("Wahl Correction Factor (Kw)" if meth == S.CORR_WAHL else
            "Correction Factor (%s) (K)" % meth)
    ck("%s: the row is named after the method" % meth, want in labs, labs)
pick(u.cb_corr, S.CORR_WAHL)
print("correction           : None, Wahl, Bergstrasser, Goehner each give "
      "their own K and the stress follows it")


# 9 ----------------------------------------------------------- material
mats = S.material_names()
pick(u.cb_mat, mats[3])
m3 = S.material(mats[3])
ck("choosing a material fills its G and density",
   near(spin(u, "G").value(), m3["G"]) and near(spin(u, "rho").value(),
                                                m3["rho"]))
ck("and its ultimate stress and allowable stress",
   near(spin(u, "su").value(), m3["su"])
   and near(spin(u, "tauA").value(), m3["tauA_f"] * m3["su"]))
ck("locked under Database", u.ck_matdb.isChecked() and locked(u, "G")
   and style(u, "G") == "grey")
k3 = u.res["rows"]["k"]
u.ck_matdb.setChecked(False)
ck("clearing Database unlocks the four fields",
   all(style(u, k) == "white" and locked(u, k) is False
       for k in ("su", "tauA", "G", "rho")))
type_in(u, "G", m3["G"] * 0.5)
ck("a typed G is used: half the modulus, half the rate",
   near(u.res["rows"]["k"], 0.5 * k3), (u.res["rows"]["k"], k3))
type_in(u, "su", 1000.0)
ck("a typed ultimate stress does not move the typed allowable one",
   near(spin(u, "tauA").value(), m3["tauA_f"] * m3["su"]))
u.ck_matdb.setChecked(True)
ck("ticking Database puts the database's values back and locks them",
   near(spin(u, "G").value(), m3["G"]) and near(spin(u, "su").value(),
                                                m3["su"])
   and locked(u, "su"))
pick(u.cb_mat, S.MAT_USER)
ck("a user material: Database is cleared and the fields are typed",
   not u.ck_matdb.isChecked() and style(u, "G") == "white")
u.ck_matdb.setChecked(True)
ck("a user material cannot be locked: Database stays clear",
   not u.ck_matdb.isChecked() and not u.model["mat_db"])
ck("and the Summary says why",
   "A user material has no database values to lock." in messages(u),
   messages(u))
pick(u.cb_mat, mats[0])
ck("back to patented wire: locked again, its G back",
   u.ck_matdb.isChecked() and near(spin(u, "G").value(),
                                   S.material(mats[0])["G"]))
print("material             : the database fills and locks su, tau_A, G and "
      "density; Database cleared, typed values are used; a user material "
      "cannot be locked")


# 10 -------------------------------------------------------- factor dialogs
d_us = u._us_dlg()
ck("the utilization factor dialog is named",
   d_us.windowTitle() == "Utilization Factor of Material")
ck("it opens on the current value and the recommended band",
   near(d_us.sp.value(), 0.85) and (d_us.rlo, d_us.rhi) == (0.75, 0.95))
ck("its text gives the page's range",
   any("0.75 ... 0.95" in t for t in _texts(_walk(d_us))))


class _Rec(object):
    """A painter that records what it is asked to draw."""

    def __init__(s):
        s.lines, s.texts, s.rects = [], [], []

    def drawLine(s, *a):
        s.lines.append(tuple(a))

    def drawText(s, *a):
        s.texts.append(a[-1])

    def fillRect(s, *a):
        s.rects.append(a[:4])

    def __getattr__(s, k):
        return lambda *a, **kw: None


rec = _Rec()
d_us.band._paint(rec)
ck("the band is drawn with its limits", "0.75" in rec.texts
   and "0.95" in rec.texts and len(rec.rects) == 2, rec.texts)
d_us.sp.setValue(0.9)
d_us._accept()
ck("its OK writes u_s = 0.9 back", near(u.model["us"], 0.9)
   and near(spin(u, "us").value(), 0.9))
ck("and recalculates: u_s tau_A = 0.9 x 900 = 810 MPa",
   near(u.res["rows"]["us_tauA"], 810.0), u.res["rows"]["us_tauA"])
ck("the Summary has the new allowable", "0.9 x 900 = 810 MPa" in
   messages(u), messages(u))
d_kf = u._kf_dlg()
ck("the fatigue factor dialog is named",
   d_kf.windowTitle() == "Safety Factor at the Fatigue Limit"
   and (d_kf.rlo, d_kf.rhi) == (1.1, 1.5))
d_kf.sp.setValue(1.4)
d_kf._accept()
ck("its OK writes k_f = 1.4 back", near(u.model["kf"], 1.4)
   and near(u.sp_kf.value(), 1.4))
print("factor dialogs       : u_s and k_f are picked in a dialog showing the "
      "recommended band; OK writes the value back and recalculates")


# 11 ------------------------------------------------- buckling and fatigue
ck("the buckling curve is off while the check is",
   not u.cb_buck.isEnabled())
u.ck_buck.setChecked(True)
ck("Check of Buckling turns the curve on", u.cb_buck.isEnabled()
   and u.model["buckling"])
u.tabs.setCurrentIndex(1)
tr = tree_rows(u)
ex = dict((x[0], x[1]) for x in tr.get("Buckling and fatigue", []))
ck("the Results pane adds the slenderness and the deflection ratio",
   ex.get("Slenderness Ratio (L0/D)") == "3"
   and ex.get("Allowable by the Buckling Chart (100 s8/L0)") == "66", ex)
ck("the Summary has the buckling verdict",
   "Buckling: 100 s8/L0 = 53 % is within the 66 %" in messages(u),
   messages(u))
pick(u.cb_buck, S.BUCK_FREE)
ck("unguided mounting allows less",
   u.res["rows"]["s8pct_allow"] < 66.0, u.res["rows"]["s8pct_allow"])
for w in (u.cb_fat, u.sp_N, u.sp_kf, u.btn_kf):
    ck("the fatigue controls are off while the check is", not w.isEnabled())
u.ck_fat.setChecked(True)
ck("Fatigue Loading turns them on",
   all(w.isEnabled() for w in (u.cb_fat, u.sp_N, u.sp_kf, u.btn_kf)))
rr = u.res["rows"]
ck("tau_e0 is 38 % of the ultimate stress at 10^6 cycles, shot-peened",
   near(rr["tau_e0"], 0.38 * 1800.0), rr.get("tau_e0"))
ck("tau_e = tau_e0/(1 - r(1 - tau_e0/(0.8 su))), r = tau1/tau8",
   near(rr["tau_e"], S.endurance_limit(rr["tau_e0"],
                                       rr["tau1"] / rr["tau8"], 1800.0)))
ck("and the safety at the limit is tau_e/tau8",
   near(rr["kf_got"], rr["tau_e"] / rr["tau8"]))
tr = tree_rows(u)
ck("the Results pane adds the endurance rows",
   len(tr["Buckling and fatigue"]) == 6, tr["Buckling and fatigue"])
type_in(u, "N", 100.0)
ck("a life of 10^5 deflections gives a higher endurance than 10^6",
   u.res["rows"]["tau_e0"] > 0.38 * 1800.0, u.res["rows"]["tau_e0"])
pick(u.cb_fat, S.FAT_PLAIN)
ck("a spring that is not shot-peened has less",
   u.res["rows"]["tau_e0"] < S.endurance_pct(S.FAT_PEENED, 1e5) / 100.0
   * 1800.0)
u.sp_kf.setValue(3.0)
ck("k_f = 3 fails the fatigue check and paints k_f and N red",
   not u.res["ok"] and style(u, "kf") == "red", (u.res["red"],
                                                 style(u, "kf")))
u.sp_kf.setValue(1.2)
u.ck_buck.setChecked(False)
u.ck_fat.setChecked(False)
ck("both checks off: the extra rows go",
   "Buckling and fatigue" not in tree_rows(u))
print("buckling, fatigue    : each check turns its controls on, adds its "
      "rows and verdict; the curve and the life move the limits")


def clean_cut(u_, how="closed form"):
    """Stand in for FreeCAD's boolean, which the stub cannot do: a clean
    cut of the panel's coil to its seats leaves the closed form's volume
    of the thinned wire between them; "off" gives a cut half that, "once
    off" the bad cut first and the clean one after, a number that times
    the closed form. The coil and length are the builder's: the
    calculation's, or with it off the Design tab's at the free length
    (or the Custom one)."""
    m_ = u_.model
    if u_.res and not u_.res.get("fatal") and u_.res.get("rows"):
        rw = u_.res["rows"]
        d_, D_, n_ = rw["d"], rw["D"], rw["n"]
        L_ = S.comp_installed_length(m_, u_.res)
    else:
        d_, D_, n_, L0_, _t = S.comp_dims(m_)
        L_ = float(m_.get("Lcustom", L0_)) if m_.get("installed") == \
            S.INST_CUSTOM else L0_
    prof_ = S.coil_profile(d_, D_, n_, m_["nz1"], m_["nz2"], m_["nt1"],
                           m_["nt2"], m_["zo1"], m_["zo2"], L_)[0]
    want_ = S.coil_volume(prof_, D_, d_ * (1.0 - C._SPR_THIN), 0.0, L_)
    calls = []

    def vol(_sh):
        calls.append(1)
        if isinstance(how, float):
            return how * want_
        if how == "off" or (how == "once off" and len(calls) == 1):
            return 0.5 * want_
        return want_
    Shape.VOLUME_OF["common"] = vol
    return want_


# 12 ------------------------------------------------- the calculation off
u = fresh()
u.btn_calc_on.setChecked(False)
ck("switching the calculation off turns the Calculation tab off",
   not u.tabs.isTabEnabled(1) and not u.model["calc_on"])
ck("the Results pane is empty and says so",
   u.res_tree.topLevelItemCount() == 0
   and u.res_verdict.text().startswith("Nothing is calculated"))
ck("the Summary says what OK will do", "OK builds the spring from the "
   "Design tab" in messages(u), messages(u))
ck("nothing the calculation fills is locked now",
   style(u, "L1") == "white" and style(u, "F1") == "white")
type_in(u, "F8", 500.0)
ck("and nothing is red, however wrong the load",
   all(style(u, k) != "red" for k in u.spins))
pick(u.cb_lenin, S.LI_T_N)
type_in(u, "t", 6.0)
ck("the Design tab still resolves the length: t, n -> L0",
   near(spin(u, "L0").value(), S.comp_dims(u.model)[3]))
pick(u.cb_lenin, S.LI_L0_N)
type_in(u, "L0", 60.0)
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
del PART_LOG[:]
n_closed = closed["n"]
clean_cut(u)
u._ok()
sp_ = [o for o in doc.objs if o.TypeId == "Part::Feature"]
ck("OK with the calculation off builds the spring", len(sp_) == 1)
ck("at its free length, and says so",
   any("built at its free length L0 = 60 mm" in x for x in u.msgs),
   u.msgs)
cyl = [x for x in PART_LOG if isinstance(x, Shape)
       and x.kind == "makeCylinder"]
ck("the ends are ground to 60 mm", len(cyl) == 1
   and near(cyl[0].cargs[1], 60.0), [x.cargs[:2] for x in cyl])
ck("and writes no results sheet", "CompressionSpring" not in doc.sheets)
ck("and closes the panel", closed["n"] == n_closed + 1)
u = fresh()
u.btn_calc_on.setChecked(False)
pick(u.cb_inst, S.INST_CUSTOM)
ck("Custom: the installed length is typed", not u.sp_Linst.isReadOnly()
   and u.lbl_Linst.text() == "Custom Length")
u.sp_Linst.setValue(40.0)
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
del PART_LOG[:]
clean_cut(u)
u._ok()
cyl = [x for x in PART_LOG if isinstance(x, Shape)
       and x.kind == "makeCylinder"]
ck("Custom 40 mm: built at 40 mm", len(cyl) == 1
   and near(cyl[0].cargs[1], 40.0) and any(
       "Built the spring at length = 40 mm" in x for x in u.msgs), u.msgs)
u.btn_calc_on.setChecked(True)
ck("switching it back on turns the tab back on",
   u.tabs.isTabEnabled(1) and u.res is not None and u.res["ok"])
print("calculation off      : the Calculation tab goes, nothing is locked or "
      "red, OK builds from the Design tab at L0 or the typed length")


# 13 ------------------------------------------------------------ placement
class Plane(object):
    def __init__(s, pos, axis):
        s.Position = V(*pos)
        s.Axis = V(*axis)


class Circle(object):
    def __init__(s, c, axis, r):
        s.Center = V(*c)
        s.Axis = V(*axis)
        s.Radius = float(r)


class Line(object):
    pass


class Cylinder(object):
    def __init__(s, c, axis, r):
        s.Center = V(*c)
        s.Axis = V(*axis)
        s.Radius = float(r)


class _Face(object):
    def __init__(s, pos, n):
        s.Surface = Plane(pos, n)
        s._n = V(*n)
        s.CenterOfMass = V(*pos)
        s.ShapeType = "Face"

    def normalAt(s, u_, v_):
        return s._n


class _CFace(object):
    def __init__(s, c, axis, r):
        s.Surface = Cylinder(c, axis, r)
        s.ShapeType = "Face"


class _Vx(object):
    def __init__(s, p):
        s.Point = V(*p)
        s.ShapeType = "Vertex"


class _CEdge(object):
    def __init__(s, c, axis, r):
        s.Curve = Circle(c, axis, r)
        s.ShapeType = "Edge"


class _LEdge(object):
    def __init__(s, a, b):
        s.Curve = Line()
        s.Vertexes = [_Vx(a), _Vx(b)]
        s.ShapeType = "Edge"


class _Rot(object):
    def __init__(s, z):
        s._z = V(*z)

    def multVec(s, v):
        return s._z


class _Placement(object):
    def __init__(s, base, z):
        s.Base = V(*base)
        s.Rotation = _Rot(z)


class _Obj(object):
    def __init__(s, label, typ="Part::Feature", place=None):
        s.Label = s.Name = label
        s.TypeId = typ
        if place is not None:
            s.Placement = place


class _SelEx(object):
    def __init__(s, obj, subs, names=None):
        s.Object = obj
        s.SubObjects = list(subs)
        s.SubElementNames = names or ["Sub%d" % (i + 1)
                                      for i in range(len(subs))]


def select(*sels):
    FreeCADGui.Selection.getSelectionEx = lambda: list(sels)


u = fresh()
select()
u.btn_axis.clicked.emit()
ck("Axis with nothing selected says what to select",
   "Select a cylindrical face, a circular or straight edge, or a work "
   "axis, then press Axis." in messages(u) and u.messages.isVisible())
select(_SelEx(_Obj("Block"), [_Face((0, 0, 0), (0, 0, 1))], ["Face2"]))
u.btn_axis.clicked.emit()
ck("a flat face is not an axis", "axis" not in u.place)
select(_SelEx(_Obj("Rod"), [_CFace((0, 5, 5), (1, 0, 0), 9.0)],
              ["Face1"]))
u.btn_axis.clicked.emit()
ck("a cylindrical face gives the axis", u.place.get("axis") ==
   ((0.0, 5.0, 5.0), (1.0, 0.0, 0.0)) and u.lbl_axis.text() ==
   "Rod Face1", (u.place.get("axis"), u.lbl_axis.text()))
ck("and the Summary records it", "Axis: Rod Face1." in messages(u))
select(_SelEx(_Obj("Rod"), [_CFace((0, 5, 5), (1, 0, 0), 9.0)]))
u.btn_plane.clicked.emit()
ck("a cylindrical face is not a start plane", "plane" not in u.place
   and "Select a planar face or a work plane, then press Start Plane." in
   messages(u))
select(_SelEx(_Obj("Wall"), [_Face((3, 0, 0), (1, 0, 0))], ["Face6"]))
u.btn_plane.clicked.emit()
ck("a planar face gives the start plane",
   u.place.get("plane") == ((3.0, 0.0, 0.0), (1.0, 0.0, 0.0))
   and u.lbl_plane.text() == "Wall Face6")
fr, why = C._spr_frame(u.place)
ck("the spring stands where the axis pierces the plane: (3, 5, 5)",
   why is None and fr[0] == (3.0, 5.0, 5.0) and fr[1][2] == (1.0, 0.0,
                                                             0.0), fr)
uu, vv, ww = fr[1]
ck("its frame is right-handed and square",
   near(sum(a * b for a, b in zip(uu, vv)), 0.0) and
   all(near(c, w_) for c, w_ in zip(
       (uu[1] * vv[2] - uu[2] * vv[1], uu[2] * vv[0] - uu[0] * vv[2],
        uu[0] * vv[1] - uu[1] * vv[0]), ww)))
for sel, want_ax in (
        (_SelEx(_Obj("Hub"), [_CEdge((1, 2, 3), (0, 0, 1), 4.0)],
                ["Edge3"]), ((1.0, 2.0, 3.0), (0.0, 0.0, 1.0))),
        (_SelEx(_Obj("Rail"), [_LEdge((1, 1, 0), (1, 1, 10))], ["Edge1"]),
         ((1.0, 1.0, 0.0), (0.0, 0.0, 1.0))),
        (_SelEx(_Obj("Axis", "PartDesign::Line",
                     _Placement((0, 5, 5), (1, 0, 0))), []),
         ((0.0, 5.0, 5.0), (1.0, 0.0, 0.0)))):
    w_ = fresh()
    select(sel)
    w_.btn_axis.clicked.emit()
    ck("a %s gives the axis" % sel.Object.Label,
       w_.place.get("axis") == want_ax, w_.place.get("axis"))
w_ = fresh()
select(_SelEx(_Obj("Datum", "PartDesign::Plane",
                   _Placement((3, 0, 0), (1, 0, 0))), []))
w_.btn_plane.clicked.emit()
ck("a work plane gives the start plane",
   w_.place.get("plane") == ((3.0, 0.0, 0.0), (1.0, 0.0, 0.0)),
   w_.place.get("plane"))
u.btn_flip.clicked.emit()
fr2, _w = C._spr_frame(u.place)
ck("Flip turns the spring to the other side of the plane",
   fr2[1][2] == (-1.0, -0.0, -0.0) and fr2[0] == (3.0, 5.0, 5.0), fr2)
ck("and the Summary says so", "The spring is turned to the other side "
   "of the start plane." in messages(u))
u.btn_flip.clicked.emit()
w_ = fresh()
select(_SelEx(_Obj("Rod"), [_CFace((0, 5, 5), (1, 0, 0), 9.0)]))
w_.btn_axis.clicked.emit()
select(_SelEx(_Obj("Slope"), [_Face((3, 0, 0), (1, 0.1, 0))]))
w_.btn_plane.clicked.emit()
ck("an axis 5.7 deg off square to the plane is refused in the Summary",
   "The axis is 5.71 deg off square to the start plane" in messages(w_),
   messages(w_))
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
w_._ok()
ck("and OK builds nothing on it", not doc.objs and any(
    "Nothing was built: The axis is 5.71 deg off square" in x
    for x in w_.msgs), w_.msgs)
print("placement            : a cylindrical face, circular or straight edge "
      "or work axis gives the axis; a planar face or work plane the start "
      "plane; Flip turns it over; an off-square plane is refused")


# 14 --------------------------------------------------------------- build
def build(u_):
    doc_ = FakeDoc()
    FreeCAD.ActiveDocument = doc_
    del PART_LOG[:]
    u_._ok()
    return doc_


def spine_points(pipe=None):
    """The centreline a sweep was made along, read back off its spine:
    the points its edges run through, in order, each once."""
    if pipe is None:
        sw = [x for x in PART_LOG if isinstance(x, Shape)
              and x.kind == "PipeShell"]
        if not sw:
            return []
        pipe = sw[-1]
    out = []
    for e in pipe.kids[0].Edges:
        ps = list(e.points) if e.kind == "BSplineCurve" else \
            [e.cargs[0], e.cargs[1]]
        if out and ps and out[-1] == ps[0]:
            ps = ps[1:]
        out.extend(ps)
    return out


spline_points = spine_points


u = fresh()
n_closed = closed["n"]
clean_cut(u)
doc = build(u)
objs = [o for o in doc.objs if o.TypeId == "Part::Feature"]
ck("OK adds one spring", len(objs) == 1, [o.Label for o in doc.objs])
o = objs[0]
ck("named after the spring", o.Label ==
   "Compression Spring d2 x D20 x L0 60", o.Label)
body = o.Shape
ck("its ground ends are cut: a common of the coil and a cylinder",
   body.kind == "common" and body.kids[0].kind == "PipeShell"
   and body.kids[1].kind == "makeCylinder", body.kind)
pipe, keep = body.kids[0], body.kids[1]
L8 = u.res["rows"]["L8"]
ck("the cylinder keeps the length the spring is installed at, L8",
   near(keep.cargs[1], L8) and near(keep.cargs[0], 12.0), keep.cargs[:2])
ck("from the origin up +Z when nothing is picked",
   tuple(keep.cargs[2]) == (0.0, 0.0, 0.0)
   and tuple(keep.cargs[3]) == (0.0, 0.0, 1.0))
ck("the coil is a solid pipe swept with the corrected Frenet frame",
   pipe.cargs == (True, False), pipe.cargs)
spine, prof_w = pipe.kids[0], pipe.kids[1]
circ = prof_w.kids[0]
ck("the ground coil's section is a circle of d/2 less half a per cent - "
   "its closed coils, which touch, a hair apart for the cut",
   circ.kind == "Circle" and near(circ.cargs[-1], 1.0 * (1 - 0.005)),
   circ.cargs)
pts = spine_points(pipe)
got = S.coil_profile(2.0, 20.0, 8.0, 1.0, 1.0, 0.5, 0.5, 0.75, 0.75, L8)
prof = got[0]
ck("the centreline is the engine's coil profile, point for point",
   len(pts) == len(prof) and all(
       near(p.x, 10.0 * math.cos(th)) and near(p.y, 10.0 * math.sin(th))
       and near(p.z, z) for p, (th, z) in zip(pts, prof)), len(pts))
ck("every point on the mean radius, 10 mm",
   all(near(math.hypot(p.x, p.y), 10.0) for p in pts))
edges = spine.Edges
ck("one spline through them, cut halfway between its points into an edge "
   "for each - so no edge ends where a seat may meet the wire",
   len(edges) == len(prof) and all(
       e.kind == "BSplineCurve" and len(e.points) == 1 for e in edges),
   (len(edges), len(prof)))
t0 = edges[0].tangentAt(edges[0].FirstParameter)
ch = pts[1] - pts[0]
ck("the section is centred on the first point, square to the coil",
   tuple(circ.cargs[0]) == tuple(pts[0])
   and near(circ.cargs[1].x, t0.x) and near(circ.cargs[1].y, t0.y)
   and near(circ.cargs[1].z, t0.z)
   and near(t0.dot(ch), ch.Length), circ.cargs)
ck("the raw coil runs from 0.5 d - zo d below the seat to as far above L8",
   near(pts[0].z, 1.0 - 1.5) and near(pts[-1].z, L8 + 0.5),
   (pts[0].z, pts[-1].z))
turns = (prof[-1][0] - prof[0][0]) / (2.0 * math.pi)
ck("over n + nz1 + nz2 = 10 turns", near(turns, 10.0), turns)
ang = sum((p.x * (q.y - p.y) - p.y * (q.x - p.x))
          for p, q in zip(pts, pts[1:]))
ck("a right-hand coil turns anticlockwise looking down +Z as it rises",
   ang > 0 and pts[-1].z > pts[0].z)
sheet = doc.sheets.get("CompressionSpring")
ck("the calculation is written to a sheet", sheet is not None)
title = sheet.cells.get("A1", "") if sheet else ""
ck("titled with the spring, the calculation and its verdict", title ==
   "COMPRESSION SPRING d = 2 mm, D = 20 mm, n = 8, L0 = 60 mm, Spring "
   "Check Calculation, passes", title)
nrows = len([k for k, _l, _s, _u in S.DESIGN_ROWS + S.COMP_ROWS +
             S.COMP_EXTRA if k in u.res["rows"]])
written = [k for k in (sheet.cells if sheet else {}) if k.startswith("A")
           and k not in ("A1", "A2")]
ck("one row per result", len(written) == nrows, (len(written), nrows))
ck("the document is recomputed and the panel closes",
   doc.recomputed == 1 and closed["n"] == n_closed + 1)
ck("the Summary says where it was built",
   any("Built the spring at installed length = 28.2 mm (Work Load)" in x
       for x in u.msgs), u.msgs)
ck("and that the wire is modelled half a per cent thin, and why",
   "The ground ends are cut flat to the seats; the wire is modelled 0.5 % "
   "under its diameter (1.99 mm) so that the closed coils, which touch, lie "
   "a hair apart - FreeCAD cannot cut a solid that touches itself." in
   u.msgs, u.msgs)

u2 = fresh()
pick(u2.cb_coil, S.COIL_LEFT)
clean_cut(u2)
build(u2)
lpts = spline_points()
ck("a left-hand coil is the right-hand one mirrored",
   len(lpts) == len(pts) and all(
       near(a.x, b.x) and near(a.y, -b.y) and near(a.z, b.z)
       for a, b in zip(lpts, pts)))
ang = sum((p.x * (q.y - p.y) - p.y * (q.x - p.x))
          for p, q in zip(lpts, lpts[1:]))
ck("and turns clockwise", ang < 0)

u3 = fresh()
pick(u3.cb_inst, S.INST_MIN)
clean_cut(u3)
doc = build(u3)
keep = [x for x in PART_LOG if isinstance(x, Shape)
        and x.kind == "makeCylinder"][0]
ck("Installed Length Min. Load: built at L1",
   near(keep.cargs[1], u3.res["rows"]["L1"]))
ck("the installed-length box shows it, read-only",
   near(u3.sp_Linst.value(), u3.res["rows"]["L1"])
   and u3.sp_Linst.isReadOnly() and u3.lbl_Linst.text() ==
   "Min. Load Length")
pick(u3.cb_inst, S.INST_MAX)
clean_cut(u3)
doc = build(u3)
keep = [x for x in PART_LOG if isinstance(x, Shape)
        and x.kind == "makeCylinder"][0]
ck("Max. Load: built at the limit length L9 = 19 mm",
   near(keep.cargs[1], 19.0), keep.cargs[1])

u4 = fresh()
for key in ("zo1", "zo2"):
    type_in(u4, key, 0.0)
doc = build(u4)
o = [x for x in doc.objs if x.TypeId == "Part::Feature"][0]
ck("ends that are not ground are not cut",
   o.Shape.kind == "PipeShell", o.Shape.kind)
ck("and keep the wire's own diameter, nothing to part",
   near(o.Shape.kids[1].kids[0].cargs[-1], 1.0)
   and not any("under its diameter" in x for x in u4.msgs), u4.msgs)
u4 = fresh()
clean_cut(u4, "once off")
doc = build(u4)
o = [x for x in doc.objs if x.TypeId == "Part::Feature"][0]
sw4 = [x for x in PART_LOG if isinstance(x, Shape) and x.kind == "PipeShell"]
ck("a cut that comes back off the closed form is not kept: the coil is "
   "swept again with its edges cut at the points, and that cut is",
   o.Shape.kind == "common" and len(sw4) == 2
   and o.Shape.kids[0] is sw4[1] and all(
       len(e.points) == 2 for e in sw4[1].kids[0].Edges), len(sw4))
u4 = fresh()
clean_cut(u4, "off")
doc = build(u4)
o = [x for x in doc.objs if x.TypeId == "Part::Feature"][0]
ck("when neither cut checks out the coil is built unground, of the full "
   "wire, and the Summary says so and how far its ends run past the seats",
   o.Shape.kind == "PipeShell" and near(o.Shape.kids[1].kids[0].cargs[-1],
                                        1.0)
   and any("The ground ends could not be cut (the cut solid's volume is "
           "-50.00 % off the closed form): the coil was built unground, its "
           "wire running 1.5 mm past the start seat and 1.5 mm past the "
           "end one." in x for x in u4.msgs), u4.msgs)
u4 = fresh()
clean_cut(u4)
Shape.INVALID.add("common")
doc = build(u4)
Shape.INVALID.discard("common")
o = [x for x in doc.objs if x.TypeId == "Part::Feature"][0]
ck("nor is a cut FreeCAD calls invalid kept",
   o.Shape.kind == "PipeShell" and any(
       "could not be cut (the cut solid is not valid)" in x
       for x in u4.msgs), u4.msgs)
u4 = fresh()
clean_cut(u4)
Shape.SOLIDS_OF["common"] = lambda sh: [sh, sh]
doc = build(u4)
Shape.SOLIDS_OF.pop("common", None)
o = [x for x in doc.objs if x.TypeId == "Part::Feature"][0]
ck("nor one that comes back in two pieces",
   o.Shape.kind == "PipeShell" and any(
       "could not be cut (2 solids left)" in x for x in u4.msgs), u4.msgs)
# How far off is off: the recipe's clean cuts, measured in FreeCAD over
# 81 springs, came within 0.33 % of the closed form - so 0.35 % has to
# be kept - and a cut that loses a percent of the wire is a fault.
for f_, keep_ in ((1.0035, True), (0.9965, True), (1.01, False),
                  (0.99, False)):
    u4 = fresh()
    clean_cut(u4, f_)
    doc = build(u4)
    o = [x for x in doc.objs if x.TypeId == "Part::Feature"][0]
    ck("a cut %+.2f %% off the closed form is %s" % (
        100.0 * (f_ - 1.0), "kept" if keep_ else "refused"),
       (o.Shape.kind == "common") is keep_ and (keep_ or any(
           "%+.2f %% off the closed form" % (100.0 * (f_ - 1.0)) in x
           for x in u4.msgs)), (o.Shape.kind, u4.msgs[:2]))
u4 = fresh()
type_in(u4, "zo2", 0.0)
clean_cut(u4)
doc = build(u4)
o = [x for x in doc.objs if x.TypeId == "Part::Feature"][0]
ck("one end ground is enough to cut: the other end's seat cuts nothing "
   "but is cut to all the same", o.Shape.kind == "common", o.Shape.kind)

u5 = fresh()
select(_SelEx(_Obj("Rod"), [_CFace((0, 5, 5), (1, 0, 0), 9.0)]))
u5.btn_axis.clicked.emit()
select(_SelEx(_Obj("Wall"), [_Face((3, 0, 0), (1, 0, 0))]))
u5.btn_plane.clicked.emit()
clean_cut(u5)
doc = build(u5)
ppts = spline_points()
L8 = u5.res["rows"]["L8"]
ck("on the picks the coil winds round the picked axis, 10 mm out",
   all(near(math.hypot(p.y - 5.0, p.z - 5.0), 10.0) for p in ppts))
ck("and rises from the start plane along +X",
   near(ppts[0].x, 3.0 - 0.5) and near(ppts[-1].x, 3.0 + L8 + 0.5),
   (ppts[0].x, ppts[-1].x))
keep = [x for x in PART_LOG if isinstance(x, Shape)
        and x.kind == "makeCylinder"][0]
ck("the grinding cylinder stands on the plane, along the axis",
   tuple(keep.cargs[2]) == (3.0, 5.0, 5.0)
   and tuple(keep.cargs[3]) == (1.0, 0.0, 0.0), keep.cargs)
u5.btn_flip.clicked.emit()
clean_cut(u5)
build(u5)
fpts = spline_points()
ck("flipped, it rises along -X from the same plane",
   near(fpts[0].x, 3.0 + 0.5) and near(fpts[-1].x, 3.0 - L8 - 0.5),
   (fpts[0].x, fpts[-1].x))

u6 = fresh()
type_in(u6, "F8", 95.0)
del _warns[:]
clean_cut(u6)
doc = build(u6)
ck("a spring that fails is built if asked",
   len([x for x in doc.objs if x.TypeId == "Part::Feature"]) == 1
   and not u6.res["ok"])
ck("and the Summary says so first, the reasons below it",
   u6.msgs[0].startswith("This spring was built although it does NOT "
                         "pass") and any(
       "BELOW the limit test length" in x for x in u6.msgs[1:]), u6.msgs)
ck("the sheet's title says it does not pass", doc.sheets[
    "CompressionSpring"].cells["A1"].endswith(", does NOT pass"))
ck("and the Report view is told which check, as the panel closes",
   len(_warns) == 1 and "does NOT pass the calculation (length)" in
   _warns[0], _warns)
u6 = fresh()
type_in(u6, "F8", 110.0)
n_closed = closed["n"]
doc = build(u6)
ck("loaded past its solid length it cannot stand at L8: nothing is built",
   not doc.objs and any(
       x.startswith("Nothing was built at the Work Load length: the spring "
                    "cannot stand at 16.27 mm: its coils would overlap")
       for x in u6.msgs), u6.msgs)
ck("and the panel stays open to say so", closed["n"] == n_closed
   and u6.messages.isVisible())
type_in(u6, "F8", 200.0)
doc = build(u6)
ck("loaded to a negative length the refusal says that, not 'no coil'",
   not doc.objs and any(
       "cannot stand at -19.5 mm: a length has to be positive" in x
       for x in u6.msgs), u6.msgs)
u7 = fresh()
type_in(u7, "Dval", 1.5)
n_closed = closed["n"]
doc = build(u7)
ck("a spring that cannot be calculated is not built",
   not doc.objs and "Nothing was built: the spring cannot be calculated"
   in messages(u7) and closed["n"] == n_closed)
u8 = fresh()
u8.cb_calc.setCurrentIndex(1)
clean_cut(u8)
d_ = C._spr_build(None, u8.model, u8.res, {})
ck("the builder hands back the body when there is no document",
   len(d_[0]) == 1 and d_[0][0].kind == "common")
Shape.VOLUME_OF.pop("common", None)
print("build                : OK sweeps the engine's coil on the mean "
      "radius, grinds its ends at the installed length, mirrors a left "
      "hand, stands on the picked plane and axis, writes the sheet")


# 15 ------------------------------------------------------------ preview
u = fresh()
cv = u.canvases[0]
rec = _Rec()
cv._paint(rec)
ck("the preview names the length it shows",
   "Work Load at 28.2 mm (L0 60 mm)" in rec.texts, rec.texts)
ck("and the spring", "d 2, D 20, n 8, right-hand" in rec.texts, rec.texts)
prof = S.coil_profile(2.0, 20.0, 8.0, 1.0, 1.0, 0.5, 0.5, 0.75, 0.75,
                      u.res["rows"]["L8"], per_turn=24)[0]
ck("the wire is drawn through the coil profile", len(rec.lines) >=
   len(prof) - 1 + 4, len(rec.lines))
pick(u.cb_coil, S.COIL_LEFT)
rec = _Rec()
cv._paint(rec)
ck("a left-hand coil is called so", "d 2, D 20, n 8, left-hand" in
   rec.texts)
type_in(u, "Dval", 1.5)
rec = _Rec()
cv._paint(rec)
ck("a spring that cannot be made is not drawn",
   rec.texts == ["no spring - see the Summary of Messages"], rec.texts)
type_in(u, "Dval", 20.0)
u.btn_calc_on.setChecked(False)
rec = _Rec()
cv._paint(rec)
ck("with the calculation off it is drawn at its free length",
   "Work Load at 60 mm (L0 60 mm)" in rec.texts, rec.texts)
for cv in u.canvases:
    cv.paintEvent(None)
ck("every preview painted without an error", not _painterrs, _painterrs)
print("preview              : the coil drawn at the length it is built at, "
      "labelled; refused when it cannot be made")


# 16 ---------------------------------------------- spring reference image
u = fresh()
ck("the Design tab carries the Spring Reference Image button",
   "Spring Reference Image" in _texts(_walk(u.root)))
dlg = u._ref_dlg()
ck("it opens beside the panel, not over it, and is the same window when "
   "pressed again", dlg.windowTitle() == "Spring Reference Image"
   and dlg.isVisible() and u._ref_dlg() is dlg)
rec = _Rec()
dlg.image._paint(rec)
for lab in ("L0", "t", "d", "D"):
    ck("the image names %s" % lab, lab in rec.texts, rec.texts)
ck("and says which diameter is typed",
   "D: Mean Diameter, the diameter typed" in rec.texts, rec.texts)
lines0 = list(rec.lines)
pick(u.cb_diain, S.DIA_OUTER)
rec = _Rec()
dlg.image._paint(rec)
ck("Outer: it dimensions the outside diameter D1",
   "D1" in rec.texts and "D" not in rec.texts and
   "D1: Outside Diameter, the diameter typed" in rec.texts, rec.texts)
pick(u.cb_diain, S.DIA_INNER)
rec = _Rec()
dlg.image._paint(rec)
ck("Inner: the inside diameter D2", "D2" in rec.texts
   and "D2: Inside Diameter, the diameter typed" in rec.texts)
pick(u.cb_diain, S.DIA_MEAN)
type_in(u, "d", 2.5)
type_in(u, "L0", 70.0)
rec = _Rec()
dlg.image._paint(rec)
ck("as Inventor's, it does not follow the wire or the lengths: it is a "
   "key to the names", rec.lines == lines0)
print("reference image      : the basic dimensions named, the typed "
      "diameter dimensioned; it follows the Spring Diameter choice only")


# 17 -------------------------------------------------------------- hosts
t = task_cls()
ck("the Task panel host builds", t.form is not None)
ck("and carries its own buttons", t.getStandardButtons() == 0)
dl = dlg_cls()
ck("the floating dialog is named",
   dl.windowTitle() == "Compression Spring Component Generator")
cmd = C.SpringCompression()
res = cmd.GetResources()
ck("the command is Compression Spring",
   res["MenuText"] == "Compression Spring")
ck("its icon file exists", os.path.exists(os.path.join(
    os.path.dirname(C.__file__), "icons", "springcomp.svg")))
src = open(C.__file__, encoding="utf-8").read()
ck("the command is registered",
   '_add("DynFrame_SpringCompression", SpringCompression)' in src)
ck("the old modal is gone", src.count("class SpringCompression") == 1)
got = []
old = C._cfd_dock
C._cfd_dock = lambda f: got.append(f()) or True
try:
    cmd.Activated()
finally:
    C._cfd_dock = old
ck("Activated docks the generator in the Task panel",
   len(got) == 1 and hasattr(got[0], "ui") and got[0].ui.res["ok"])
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
print("\nall compression spring panel checks passed")
