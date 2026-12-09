"""Shaft Component Generator panel test: build the real panel against the
Qt stand-in and check it is the generator Inventor's is, control for
control - three tabs, the section toolbar that swaps with the Sections
drop-down, the feature rules per section kind, the loads and supports, the
ten graphs in order, and a Calculate whose numbers match the closed form.

Run from the repository root:  python3 DynFrame/tests/test_shaft_panel.py

The maths is validated in validate.py; what can only be caught here is a
panel that parses but cannot be opened, a toolbar that never swaps, or a
results pane that reads the wrong key out of the solved result.
"""
import sys, os, json as _json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qtstub import W, Vis, Tabs, FreeCAD, FreeCADGui              # noqa: F401

import dynframe_commands as C
import dynframe_shaft as S

# ---- say what went wrong instead of drawing over it ------------------
_errs = []
_infos = []
C.err = lambda *a: _errs.append(" ".join(str(x) for x in a))
C.info = lambda *a: _infos.append(" ".join(str(x) for x in a))
_painterrs = []
FreeCAD.Console.PrintError = lambda *a: _painterrs.append(" ".join(
    str(x) for x in a))

_forms = []                     # what form_dialog was asked for, and the
_answer = [None]                # answer the test gives back


def _form(title, fields, **kw):
    _forms.append((title, [f.get("key") for f in fields],
                   [f.get("label", "") for f in fields]))
    return _answer[0]


C.form_dialog = _form

ui_cls, task_cls, dlg_cls = C._shaft_classes()
closed = {"n": 0}
ui = ui_cls(lambda: closed.__setitem__("n", closed["n"] + 1))
print("panel built")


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


_ALL = _walk(ui.root)


def _texts():
    return [w.text() for w in _ALL
            if hasattr(w, "_text") and isinstance(getattr(w, "_text", None),
                                                  str) and w.text()]


def _labels(w, out=None):
    out = [] if out is None else out
    for row in getattr(w, "rows", []):
        if row and isinstance(row[0], str):
            out.append(row[0])        # keep the blank slots: they say where
            #                           the bare check boxes sit
    for c in getattr(w, "children", []):
        _labels(c, out)
    for (_t, p) in (w.pages if isinstance(w, Tabs) else []):
        _labels(p, out)
    return out


# ---- 1. the three tabs, in the generator's order ---------------------
assert [ui.tabs.tabText(i) for i in range(ui.tabs.count())] == \
    ["Design", "Calculation", "Graphs"], \
    [ui.tabs.tabText(i) for i in range(ui.tabs.count())]
print("tabs                 : %s" % " | ".join(
    ui.tabs.tabText(i) for i in range(ui.tabs.count())))

# ---- 2. every control the generator shows ----------------------------
for nm in ("tabs", "cb_axis", "sp_x0", "chk_flip", "cb_what", "sec_btns",
           "bore_btns", "tree", "cb_left", "cb_mid", "cb_right",
           "prev_design", "cb_mat", "sp_E", "sp_G", "sp_rho", "chk_dens",
           "chk_shear", "sp_shear", "sp_ndiv", "cb_red", "cb_ls",
           "load_btns", "sup_btns", "ls_tree", "prev_calc", "lst_graph",
           "cb_plane", "graph", "res_tree", "results", "btn_chev"):
    assert getattr(ui, nm, None) is not None, nm

rows = _labels(ui.root)
want = ["Axis", "Start", "",
        "Material", "Modulus of Elasticity (N/mm2)",
        "Modulus of Rigidity (N/mm2)", "Density (kg/m3)", "", "",
        "Number of Shaft divisions", "Mode of reduced stress"]
assert rows == want, (rows, want)
print("field rows, in order : %s" % " | ".join(r for r in rows if r))

_t = _texts()
for b in ("Cylinder", "Split", "Cone", "Polygon", "Cylindrical Bore",
          "Conical Bore", "Add", "Edit...", "Delete", "Move Up", "Move Down",
          "Calculate", "OK", "Cancel", "Flip", "Use density",
          "Use shear displacement ratio", "Left edge", "Section",
          "Right edge", "Graph Selection"):
    assert b in _t, (b, sorted(set(_t)))
print("buttons present      : insert (cylinder/split/cone/polygon), bore "
      "(cylindrical/conical), 3x Add, edit/delete/move, Calculate, OK, "
      "Cancel")

# ---- 3. the Sections drop-down swaps the toolbar ---------------------
assert [ui.cb_what.itemText(i) for i in range(ui.cb_what.count())] == \
    ["Sections", "Bore on the left", "Bore on the right"]
assert all(b.isVisible() for b in ui.sec_btns)
ui.cb_what.setCurrentIndex(1)
assert not any(b.isVisible() for b in ui.sec_btns), "section row must hide"
assert all(b.isVisible() for b in ui.bore_btns), "bore row must show"
ui.cb_what.setCurrentIndex(0)
assert all(b.isVisible() for b in ui.sec_btns)
assert not any(b.isVisible() for b in ui.bore_btns)
print("sections drop-down   : Sections / Bore on the left / Bore on the "
      "right, and the toolbar swaps with it")

# ---- 4. the default shaft, and inserting into it ---------------------
assert len(ui.model["sections"]) == 3, ui.model["sections"]
assert ui.tree.topLevelItemCount() == 3
assert [ui.tree.topLevelItem(i).text(0) for i in range(3)] == \
    ["Cylinder 40 x 60", "Cylinder 50 x 120", "Cylinder 40 x 60"], \
    [ui.tree.topLevelItem(i).text(0) for i in range(3)]
assert ui.tree.heads == ["Section", "Left edge", "Right edge", "Dimensions"]
_L0 = S.total_length(ui.model["sections"])
print("default shaft        : %s  (%.0f mm overall)"
      % (" + ".join(S.section_label(s) for s in ui.model["sections"]), _L0))

# a cylinder splits in two and the shaft keeps its length
ui.sel_section = 1
ui._split_section()
assert len(ui.model["sections"]) == 4
assert abs(S.total_length(ui.model["sections"]) - _L0) < 1e-9, \
    "split must keep the overall length"
assert [s["L"] for s in ui.model["sections"]] == [60.0, 60.0, 60.0, 60.0]
print("split                : the 120 mm cylinder becomes 2 x 60 mm and the "
      "shaft is still %.0f mm" % S.total_length(ui.model["sections"]))

# a cone cannot be split - its two ends would no longer meet
del _errs[:]
ui._add_section(S.CONE)
_i_cone = ui.sel_section
assert ui.model["sections"][_i_cone]["kind"] == S.CONE
ui._split_section()
assert _errs and "cone" in _errs[-1], _errs
print("split a cone         : refused - %r" % _errs[-1][:58])

# insert goes AFTER the selected section, which is how the generator does it
ui.sel_section = 0
ui._add_section(S.POLYGON)
assert ui.sel_section == 1
assert ui.model["sections"][1]["kind"] == S.POLYGON
assert ui.tree.topLevelItem(1).text(3).startswith("N 6, Dout")
print("insert position      : a new section lands after the selected one, "
      "and the tree shows %r" % ui.tree.topLevelItem(1).text(3))

# ---- 5. the feature rules, per section kind --------------------------
assert list(S.LEFT_EDGE_FEATURES) == \
    [ui.cb_left.itemText(i) for i in range(ui.cb_left.count())]
assert list(S.MIDDLE_FEATURES) == \
    [ui.cb_mid.itemText(i) for i in range(ui.cb_mid.count())]
assert list(S.RIGHT_EDGE_FEATURES) == \
    [ui.cb_right.itemText(i) for i in range(ui.cb_right.count())]
assert "Thread" in S.LEFT_EDGE_FEATURES and "Thread" not in \
    S.RIGHT_EDGE_FEATURES, "only the left edge takes a thread, as in the " \
    "generator"

ui.sel_section = 0                                   # a cylinder
del _errs[:]
ui.cb_left.setCurrentText("Chamfer")
ui._add_feature("left")
assert [f["type"] for f in ui.model["sections"][0]["left"]] == ["Chamfer"]
assert ui.tree.topLevelItem(0).text(1) == "Chamfer"
# a second feature does not fit on the same edge
ui.cb_left.setCurrentText("Fillet")
ui._add_feature("left")
assert _errs and "already carries" in _errs[-1], _errs
assert len(ui.model["sections"][0]["left"]) == 1
print("one feature per edge : %r" % _errs[-1][:62])

ui.cb_mid.setCurrentText("Keyway Groove")
ui._add_feature("middle")
ui.cb_mid.setCurrentText("Through Hole")
ui._add_feature("middle")
assert [f["type"] for f in ui.model["sections"][0]["middle"]] == \
    ["Keyway Groove", "Through Hole"], ui.model["sections"][0]["middle"]
assert ui.tree.topLevelItem(0).childCount() == 2, "middle features hang " \
    "off the section row as children"
assert ui.tree.topLevelItem(0).child(0).text(0) == "Keyway Groove"
print("middle features      : any number, shown as children of the section "
      "row (%s)" % ", ".join(f["type"] for f in
                             ui.model["sections"][0]["middle"]))

# a cone takes no middle feature
ui.sel_section = _i_cone + 1 if _i_cone >= 1 else _i_cone
ui.sel_section = [i for i, s in enumerate(ui.model["sections"])
                  if s["kind"] == S.CONE][0]
del _errs[:]
ui.cb_mid.setCurrentText("Keyway Groove")
ui._add_feature("middle")
assert _errs and "cone" in _errs[-1].lower(), _errs
assert ui.model["sections"][ui.sel_section]["middle"] == []
print("cone, middle feature : refused")

# a polygon takes no edge feature, and only a through hole in the middle
ui.sel_section = [i for i, s in enumerate(ui.model["sections"])
                  if s["kind"] == S.POLYGON][0]
del _errs[:]
ui.cb_left.setCurrentText("Chamfer")
ui._add_feature("left")
assert _errs and ui.model["sections"][ui.sel_section]["left"] == []
ui.cb_mid.setCurrentText("Retaining Ring")
ui._add_feature("middle")
assert len(_errs) == 2 and ui.model["sections"][ui.sel_section]["middle"] == []
ui.cb_mid.setCurrentText("Through Hole")
ui._add_feature("middle")
assert len(_errs) == 2, _errs
assert [f["type"] for f in ui.model["sections"][ui.sel_section]["middle"]] \
    == ["Through Hole"]
print("polygon              : no edge features, and only a through hole "
      "along it")

# ---- 6. delete and move ----------------------------------------------
_n = len(ui.model["sections"])
ui.sel_section = 0
_second = ui.model["sections"][1]
ui._delete()
assert len(ui.model["sections"]) == _n - 1
assert ui.model["sections"][0] is _second
ui.sel_section = 0
ui._move(1)
assert ui.model["sections"][1] is _second and ui.sel_section == 1
ui._move(1)
print("delete / move        : a section goes, and Move Down walks it along "
      "the shaft")

# the Edit... dialog asks for the right fields for each section kind
for (kind, keys) in ((S.CYLINDER, ["d", "L"]),
                     (S.CONE, ["d", "d2", "L"]),
                     (S.POLYGON, ["n", "d", "L"])):
    ui.model["sections"] = [S.new_section(kind, 50.0, 40.0,
                                          30.0 if kind == S.CONE else None, 6)]
    ui.sel_section = 0
    ui.refresh()
    del _forms[:]
    _answer[0] = None
    ui._edit()
    assert _forms and _forms[-1][0] == kind, _forms
    assert _forms[-1][1] == keys, (kind, _forms[-1])
print("edit dialogs         : cylinder asks D and L, a cone D1, D2 and L, "
      "a polygon N, Dout and L")
# and taking the answer through changes the section
ui.model["sections"] = [S.new_section(S.CYLINDER, 50.0, 40.0)]
ui.sel_section = 0
ui.refresh()
_answer[0] = {"d": 36.0, "L": 72.0}
ui._edit()
assert ui.model["sections"][0]["d"] == 36.0
assert ui.model["sections"][0]["L"] == 72.0
assert ui.model["sections"][0]["d2"] == 36.0, "a cylinder's two ends must " \
    "stay equal"
assert ui.tree.topLevelItem(0).text(3) == "D 36, L 72"
_answer[0] = None
print("edit, applied        : %r" % ui.tree.topLevelItem(0).text(3))

# ---- 7. the Calculation tab's properties -----------------------------
assert ui.chk_dens.isChecked() and ui.chk_shear.isChecked()
assert abs(ui.sp_shear.value() - 1.18) < 1e-12, ui.sp_shear.value()
assert ui.sp_ndiv.value() == 200 and isinstance(ui.sp_ndiv.value(), int)
assert [ui.cb_red.itemText(i) for i in range(ui.cb_red.count())] == \
    ["HMH", "Tresca-Guest"]
assert abs(ui.sp_E.value() - 206000.0) < 1e-9
assert abs(ui.sp_G.value() - 80000.0) < 1e-9
assert abs(ui.sp_rho.value() - 7850.0) < 1e-9
print("calculation props    : use density on, shear ratio 1.18 (cylindrical "
      "profile), 200 divisions, HMH / Tresca-Guest, E 206000, G 80000, "
      "rho 7850")

# ---- 8. loads and supports -------------------------------------------
assert [b.text() for b in ui.load_btns] == list(S.LOAD_KINDS) == \
    ["Radial Force", "Axial Force", "Continuous Load", "Bending Moment",
     "Torque", "Common Load"]
assert [b.text() for b in ui.sup_btns] == list(S.SUPPORT_KINDS) == \
    ["Fixed Support", "Free Support"]
for b in ui.load_btns + ui.sup_btns:
    assert b.toolTip(), b.text()
assert all(b.isVisible() for b in ui.load_btns)
ui.cb_ls.setCurrentIndex(1)
assert not any(b.isVisible() for b in ui.load_btns)
assert all(b.isVisible() for b in ui.sup_btns)
ui.cb_ls.setCurrentIndex(0)
print("loads & supports     : %s | %s, and the toolbar swaps with the "
      "drop-down" % (", ".join(S.LOAD_KINDS), ", ".join(S.SUPPORT_KINDS)))

# a load lands on a position marker, never between them
ui.model["sections"] = [S.new_section(S.CYLINDER, 400.0, 50.0),
                        S.new_section(S.CYLINDER, 600.0, 50.0)]
ui.model["loads"] = []
ui.model["supports"] = []
ui.sel_section = 0
ui.refresh()
_marks = S.position_markers(ui.model["sections"])
assert _marks == [0.0, 200.0, 400.0, 700.0, 1000.0], _marks
ui._add_load("Radial Force")
assert ui.model["loads"][0]["z"] in _marks, ui.model["loads"][0]
assert ui.ls_tree.topLevelItemCount() == 1
assert ui.ls_tree.topLevelItem(0).text(0) == "Radial Force"
assert ui.ls_tree.heads == ["Type", "Position z (mm)", "Value",
                            "Angle / plane"]
print("position markers     : three per section (%s), and a load snaps to "
      "one of them (z = %g)"
      % (", ".join("%g" % z for z in _marks), ui.model["loads"][0]["z"]))

# editing a load offers exactly the fields that load has
del _forms[:]
ui.cb_ls.setCurrentIndex(0)
ui.sel_load = 0
_answer[0] = None
ui._edit_ls()
assert _forms[-1][1] == ["z", "F", "angle"], _forms[-1]
ui.model["loads"] = [{"kind": "Bending Moment", "z": 0.0, "M": 1e5,
                      "plane": "YZ"}]
ui.refresh(); ui.sel_load = 0
del _forms[:]
ui._edit_ls()
assert _forms[-1][1] == ["z", "M", "plane"], _forms[-1]
ui.model["loads"] = [{"kind": "Continuous Load", "z": 0.0, "q": -10.0,
                      "L": 50.0, "angle": 0.0}]
ui.refresh(); ui.sel_load = 0
del _forms[:]
ui._edit_ls()
assert _forms[-1][1] == ["z", "q", "L", "angle"], _forms[-1]
print("load edit dialogs    : a force asks z, F and the angle; a moment z, "
      "M and the plane; a continuous load z, q, the length and the angle")

# an out-of-range position is pulled back to a marker, not accepted
ui.sel_load = 0
_answer[0] = {"z": 980.0, "q": -10.0, "L": 50.0, "angle": 0.0}
ui._edit_ls()
assert ui.model["loads"][0]["z"] == 1000.0, ui.model["loads"][0]
_answer[0] = None
print("position, edited     : 980 mm is pulled to the marker at 1000 mm")

# ---- 9. Calculate, against the closed form ---------------------------
_P, _Lb, _D = 10000.0, 1000.0, 50.0
ui.model["sections"] = [S.new_section(S.CYLINDER, _Lb / 2.0, _D),
                        S.new_section(S.CYLINDER, _Lb / 2.0, _D)]
ui.model["loads"] = [{"kind": "Radial Force", "z": _Lb / 2.0, "F": -_P,
                      "angle": 0.0}]
ui.model["supports"] = [{"kind": "Free Support", "z": 0.0},
                        {"kind": "Free Support", "z": _Lb}]
ui.chk_dens.setChecked(False)                 # weightless, to compare
ui.chk_shear.setChecked(False)                # pure Euler-Bernoulli
ui.sel_section = 0
ui.refresh()
del _infos[:]
r = ui.calculate()
assert r is not None and not _errs[len(_errs):], _errs
_I = 3.14159265358979 * _D ** 4 / 64.0
_f_exact = _P * _Lb ** 3 / (48.0 * ui.model["E"] * _I)
_M_exact = _P * _Lb / 4.0
assert abs(r["max"]["f"] - _f_exact) / _f_exact < 2e-5, \
    (r["max"]["f"], _f_exact)
_M_got = max(r["M"]["sum"])
assert abs(_M_got - _M_exact) / _M_exact < 1e-7, (_M_got, _M_exact)
print("Calculate            : max deflection %.6f mm vs PL^3/48EI = %.6f, "
      "max moment %.1f vs PL/4 = %.1f"
      % (r["max"]["f"], _f_exact, _M_got, _M_exact))

# the Results pane shows what the generator shows, read off the result
assert ui.res_tree.topLevelItemCount() >= 2
_head = ui.res_tree.topLevelItem(0)
_got = [_head.child(i).text(0) for i in range(_head.childCount())]
assert _got == ["Length (L)", "Mass (Mass)",
                "Maximal Bending Stress (sigma max)",
                "Maximal Shear Stress (tau s)",
                "Maximal Torsional Stress (tau)",
                "Maximal Tension Stress (sigma T)",
                "Maximal Reduced Stress (HMH)",
                "Maximal Deflection (f max)",
                "Angle of Twist (phi)"], _got
assert ui.res_tree.heads == ["Quantity", "Value", "Unit"]
_dmax = dict((_head.child(i).text(0), _head.child(i).text(1))
             for i in range(_head.childCount()))
assert abs(float(_dmax["Maximal Deflection (f max)"]) - _f_exact) / \
    _f_exact < 1e-4, _dmax
assert abs(float(_dmax["Length (L)"]) - 1000.0) < 1e-9
print("results pane         : %s" % " | ".join(
    "%s = %s" % (k.split(" (")[0], v) for k, v in
    [(n, _dmax[n]) for n in ("Length (L)", "Mass (Mass)",
                             "Maximal Bending Stress (sigma max)",
                             "Maximal Deflection (f max)")]))

# the support rows carry the reactions, which here are P/2 each
_sup = [ui.res_tree.topLevelItem(i) for i in
        range(ui.res_tree.topLevelItemCount())
        if ui.res_tree.topLevelItem(i).text(0) == "Support"][0]
_ry = [float(_sup.child(i).child(0).text(1)) for i in range(_sup.childCount())]
assert len(_ry) == 2 and all(abs(v - _P / 2.0) / _P < 1e-7 for v in _ry), \
    _ry
print("support reactions    : %s N each, and they sum to the %g N applied"
      % (" / ".join("%.1f" % v for v in _ry), _P))

# the pane opens itself once there is something in it
assert ui.results.isVisible(), "a calculation must open the Results pane"
ui._toggle_results()
assert not ui.results.isVisible() and ui.btn_chev.text() == ">>"
ui._toggle_results()
assert ui.results.isVisible() and ui.btn_chev.text() == "<<"
print("results pane, chevron: closed and opened by the chevron, which "
      "turns >> into <<")

# an unsupported shaft is told to the user, not solved into nonsense
ui.model["supports"] = []
del _infos[:]
r2 = ui.calculate()
assert r2 is not None and _infos and "support" in _infos[-1].lower(), _infos
print("no supports          : %r" % _infos[-1].replace("\n", " ")[:70])

# torques that do not balance are called out
ui.model["supports"] = [{"kind": "Free Support", "z": 0.0},
                        {"kind": "Free Support", "z": _Lb}]
ui.model["loads"] = [{"kind": "Torque", "z": 0.0, "T": 500000.0,
                      "angle": 0.0}]
del _infos[:]
ui.calculate()
assert _infos and "torque" in _infos[-1].lower(), _infos
print("unbalanced torque    : %r" % _infos[-1].replace("\n", " ")[:70])

# ---- 10. the Graphs tab ----------------------------------------------
assert [ui.lst_graph.item(i).text() for i in range(ui.lst_graph.count())] == \
    [g[0] for g in S.GRAPHS]
assert [g[0] for g in S.GRAPHS] == \
    ["Shear Force", "Bending Moment", "Deflection Angle", "Deflection",
     "Bending Stress", "Shear Stress", "Torsion Stress", "Tension Stress",
     "Reduced Stress", "Ideal Diameter"]
assert [ui.cb_plane.itemText(i) for i in range(ui.cb_plane.count())] == \
    ["Sum", "YZ Plane", "XZ Plane"]
ui.lst_graph.setCurrentRow(0)
assert ui.graph_name() == "Shear Force" and ui.cb_plane.isEnabled()
ui.lst_graph.setCurrentRow(6)
assert ui.graph_name() == "Torsion Stress"
assert not ui.cb_plane.isEnabled(), "torsion has no plane to resolve into"
assert ui.graph_plane() == "sum"
ui.lst_graph.setCurrentRow(1)
assert ui.cb_plane.isEnabled()
ui.cb_plane.setCurrentIndex(1)
assert ui.graph_plane() == "YZ"
print("graphs               : %s" % ", ".join(g[0] for g in S.GRAPHS))
print("graph planes         : the six per-plane graphs offer Sum / YZ / XZ; "
      "torsion, tension, reduced and ideal diameter do not")

# ---- 11. the previews and the graph actually draw ---------------------
ui.model["loads"] = [{"kind": "Radial Force", "z": 500.0, "F": -_P,
                      "angle": 0.0},
                     {"kind": "Axial Force", "z": 0.0, "F": 4000.0,
                      "angle": 0.0},
                     {"kind": "Torque", "z": 0.0, "T": 3e5, "angle": 0.0},
                     {"kind": "Torque", "z": 1000.0, "T": -3e5,
                      "angle": 0.0},
                     {"kind": "Continuous Load", "z": 0.0, "q": -5.0,
                      "L": 200.0, "angle": 0.0},
                     {"kind": "Bending Moment", "z": 500.0, "M": 2e5,
                      "plane": "XZ"}]
ui.model["supports"] = [{"kind": "Fixed Support", "z": 0.0},
                        {"kind": "Free Support", "z": 1000.0}]
ui.model["bores_left"] = [{"kind": S.CYLINDER, "L": 100.0, "d": 20.0,
                           "d2": 20.0, "n": 6, "left": [], "right": [],
                           "middle": []}]
ui.model["sections"][0]["middle"] = [{"type": "Keyway Groove", "size": 8.0,
                                      "t": 0.5}]
ui.model["sections"][0]["left"] = [{"type": "Chamfer", "size": 2.0,
                                    "t": 0.0}]
ui.refresh()
ui.calculate()
del _painterrs[:]
for w in (ui.prev_design, ui.prev_calc, ui.graph):
    w.width = lambda: 620
    w.height = lambda: 190
    w.paintEvent(None)
assert not _painterrs, _painterrs
# and every graph draws, for every plane it offers
for i, (nm, per_plane, _u) in enumerate(S.GRAPHS):
    ui.lst_graph.setCurrentRow(i)
    for j in range(3 if per_plane else 1):
        ui.cb_plane.setCurrentIndex(j)
        ui.graph.paintEvent(None)
assert not _painterrs, _painterrs
print("drawing              : both previews and all %d graphs (%d series "
      "with their planes) draw without a single error"
      % (len(S.GRAPHS), sum(3 if g[1] else 1 for g in S.GRAPHS)))

# an empty shaft draws too, rather than dividing by a zero length
ui.model["sections"] = []
ui.result = None
ui.refresh()
for w in (ui.prev_design, ui.prev_calc, ui.graph):
    w.paintEvent(None)
assert not _painterrs, _painterrs
print("drawing, empty       : no sections and no result still draw - the "
      "preview says so instead of dividing by a zero length")

# ---- 12. OK builds the shaft; Cancel does not ------------------------
class FakeDoc(object):
    def __init__(s):
        s.objs = []
        s.sheets = {}
        s.trans = []
        s.recomputed = 0

    def openTransaction(s, n): s.trans.append(("open", n))
    def commitTransaction(s): s.trans.append(("commit",))
    def abortTransaction(s): s.trans.append(("abort",))
    def recompute(s): s.recomputed += 1

    def addObject(s, typ, name):
        o = FakeObj(typ, name + str(len(s.objs)), name)
        s.objs.append(o)
        if typ.startswith("Spreadsheet"):
            s.sheets[name] = o
        return o

    def getObject(s, name): return s.sheets.get(name)
    def getObjectsByLabel(s, lab):
        return [o for o in s.objs if getattr(o, "Label", None) == lab]

    @property
    def Objects(s): return list(s.objs)


class FakeObj(object):
    """A document object with NO catch-all __getattr__, so hasattr() tells
    the truth: that is what makes _set() go through addProperty the way it
    does in FreeCAD, instead of silently setting a plain attribute."""

    def __init__(s, typ, name, label):
        s.TypeId = typ
        s.Name = name
        s.Label = label
        s.props = {}
        s.cells = {}
        s.members = []

    def addProperty(s, typ, name, *a, **k):
        s.props[name] = typ
        setattr(s, name, None)
        return s

    # spreadsheet
    def set(s, k, v): s.cells[k] = v
    def clearAll(s): s.cells.clear()
    # group
    def addObject(s, o): s.members.append(o)


_doc = FakeDoc()
FreeCAD.ActiveDocument = _doc
ui2 = ui_cls(lambda: closed.__setitem__("n", closed["n"] + 1))
ui2.model["supports"] = [{"kind": "Free Support", "z": 0.0},
                         {"kind": "Free Support", "z": 240.0}]
ui2.model["loads"] = [{"kind": "Radial Force", "z": 120.0, "F": -5000.0,
                       "angle": 0.0}]
ui2.refresh()
_n0 = closed["n"]
ui2._cancel()
assert closed["n"] == _n0 + 1
assert _doc.objs == [], "Cancel must put nothing in the document"
print("Cancel               : closes the panel and leaves the document "
      "untouched")

ui3 = ui_cls(lambda: closed.__setitem__("n", closed["n"] + 1))
ui3.model["supports"] = [{"kind": "Free Support", "z": 0.0},
                         {"kind": "Free Support", "z": 240.0}]
ui3.model["loads"] = [{"kind": "Radial Force", "z": 120.0, "F": -5000.0,
                       "angle": 0.0}]
ui3.refresh()
del _errs[:]
ui3._ok()
assert not _errs, _errs
assert closed["n"] == _n0 + 2
_names = [getattr(o, "Label", "") for o in _doc.objs]
assert "Shaft" in _names, _names
assert "ShaftResults" in _doc.sheets and "ShaftGraphs" in _doc.sheets, \
    list(_doc.sheets)
_shaft = [o for o in _doc.objs if o.Label == "Shaft"][0]
for p in ("ShaftLength", "ShaftSections", "ShaftVolumeCalculated",
          "ShaftModel"):
    assert p in _shaft.props, (p, list(_shaft.props))
assert abs(_shaft.ShaftLength - 240.0) < 1e-9
assert _shaft.ShaftSections == 3
assert abs(_shaft.ShaftVolumeCalculated
           - S.volume(ui3.model["sections"], [], [])) < 1e-9
# the model is kept as JSON on the solid, so the shaft can be read back
_back = _json.loads(_shaft.ShaftModel)
assert [s["kind"] for s in _back["sections"]] == \
    [s["kind"] for s in ui3.model["sections"]]
assert _back["supports"] == ui3.model["supports"]
assert _back["loads"] == ui3.model["loads"]
assert _doc.trans[-1] == ("commit",) and _doc.recomputed >= 1
print("OK                   : puts %s in the document, with the length, the "
      "section count and the model kept on the solid"
      % ", ".join(sorted(set(_names))))

# the diagram sheet carries one row per station, not a summary
_g = _doc.sheets["ShaftGraphs"]
_rows = len([k for k in _g.cells if k.startswith("A") and k not in ("A1",)])
assert _rows > 100, _rows
print("diagram sheet        : %d rows of z, shear, moment, deflection, "
      "bending, torsion, reduced stress and ideal diameter" % (_rows - 1))

# ---- 13. the hosts ----------------------------------------------------
t = task_cls()
assert t.form is not None and t.getStandardButtons() == 0, \
    "the panel carries its own buttons"
assert t.isAllowedAlterDocument() is True
assert t.accept() is True and t.reject() is True
assert dlg_cls is not None
print("hosts                : docked Task panel carries its own Calculate / "
      "OK / Cancel, and the floating window is there as a fallback")

print("\nSHAFT GENERATOR VERIFIED: three tabs in the generator's order, the "
      "section and bore toolbars that swap with the drop-down, the feature "
      "rules per section kind, loads and supports on position markers, ten "
      "graphs, and a Calculate whose deflection and moment are the closed "
      "form to %.0e" % (abs(r["max"]["f"] - _f_exact) / _f_exact))
