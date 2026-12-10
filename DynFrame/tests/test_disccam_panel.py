"""Disc Cam Component Generator panel test: build the real panel against
the Qt stand-in and check it is the generator Inventor's is, control for
control - the two tabs, the Cam and Follower groups, the segment list with
Add Before / Delete / Add After, all thirteen motion entries and a user
motion read from a file, both follower types, both follower shapes, all
three path types, the graph buttons and the nineteen-column export, the
cycle triple, both material groups, and an OK that builds the right solids.

Run from the repository root:
    python3 DynFrame/tests/test_disccam_panel.py

The maths is validated in validate.py; what can only be caught here is a
panel that parses but cannot be opened, a motion function that changes
nothing when it is picked, a segment list that stops covering the
revolution, a field that is live for a mounting that never reads it, a
preview drawn from different points than the solid is built from, or a
builder that asks for no solids at all and reports success.
"""
import sys, os, math, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qtstub import (W, Vis, Tabs, Tree, Radio, FreeCAD, FreeCADGui,  # noqa
                    FakeDoc, FakeObj, Shape)                         # noqa
import Part
PART_LOG = Part.PART_LOG

import dynframe_commands as C
import dynframe_cam as M

_errs = []
C.err = lambda *a: _errs.append(" ".join(str(x) for x in a))
C.info = lambda *a: None
_painterrs = []
FreeCAD.Console.PrintError = lambda *a: _painterrs.append(
    " ".join(str(x) for x in a))

ui_cls, task_cls, dlg_cls = C._disccam_classes()
closed = {"n": 0}
ui = ui_cls(lambda: closed.__setitem__("n", closed["n"] + 1))
print("panel built")

FAIL = []


def ck(label, cond, extra=""):
    if not cond:
        FAIL.append("%s %s" % (label, extra))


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
    """Every piece of text the panel puts on screen. A QFormLayout row's
    label is passed as a plain string, so it lands in the walk as a str
    and not as a widget."""
    out = []
    for w in _ALL:
        if isinstance(w, str):
            out.append(w)
            continue
        for a in ("_text", "_tip"):
            v = getattr(w, a, "")
            if v:
                out.append(str(v))
        for row in getattr(w, "form_rows", []) or []:
            for x in row:
                if isinstance(x, str):
                    out.append(x)
    return out


ALL = _texts()

# 1 ----------------------------------------------------------------- tabs
tabs = [ui.tabs.tabText(i) for i in range(ui.tabs.count())]
ck("the panel has Inventor's two tabs", tabs == ["Design", "Calculation"],
   tabs)
print("tabs                 : %s" % ", ".join(tabs))

# 2 ------------------------------------------------------- motion list
names = list(ui.lst_motion.items)
for want in ("Cycloidal (extended sinusoidal)", "Harmonic (sinusoidal)",
             "Linear", "Parabolic (Polynomial of 2nd degree)",
             "Parabolic with linear part",
             "Polynomial of 3rd degree (cubic parabola)",
             "Polynomial of 4th degree", "Polynomial of 5th degree",
             "Polynomial of 7th degree",
             "Nonsymmetric Polynomial of 5th degree - part 1",
             "Nonsymmetric Polynomial of 5th degree - part 2",
             "Double Harmonic - part 1", "Double Harmonic - part 2"):
    ck("the motion list offers %r" % want, want in names, names)
ck("and nothing else", len(names) == 13, len(names))
print("motion list          : %d entries, %s ... %s"
      % (len(names), names[0].split(" (")[0], names[-1]))

# 3 ------------------------------------------- the segments cover 360
segs = ui.model["segs"]
ck("a default cam has segments", len(segs) == 4, len(segs))
ck("they start at 0", abs(segs[0]["l0"]) < 1e-9, segs[0]["l0"])
ck("they end at 360", abs(segs[-1]["l"] - 360.0) < 1e-9, segs[-1]["l"])
for i in range(1, len(segs)):
    ck("segment %d starts where %d ended" % (i + 1, i),
       abs(segs[i]["l0"] - segs[i - 1]["l"]) < 1e-9)
    ck("and at the lift it ended at",
       abs(segs[i]["h0"] - segs[i - 1]["hmax"]) < 1e-9)
ck("the segment combo lists them all", ui.cb_seg.count() == len(segs))
print("segments             : %d covering %.1f deg, chained in position "
      "and lift" % (len(segs), M.span(segs)))

# 4 ----------------------------------- selecting one fills the fields
ui.cb_seg.setCurrentIndex(2)
ui._seg_changed()
ck("the fields follow the selection",
   abs(ui.sp_l.value() - segs[2]["l"]) < 1e-9
   and abs(ui.sp_h.value() - segs[2]["hmax"]) < 1e-9,
   (ui.sp_l.value(), ui.sp_h.value()))
ui.cb_seg.setCurrentIndex(3)
ui._seg_changed()
ck("the last segment's end position is read-only",
   ui.sp_l.isReadOnly() and not ui.sp_l.isEnabled())
ck("and says why", "closes on itself" in ui.lab_seg.text(),
   ui.lab_seg.text())
ui.cb_seg.setCurrentIndex(0)
ui._seg_changed()
ck("the first segment's end position is editable",
   ui.sp_l.isEnabled() and not ui.sp_l.isReadOnly())
print("segment fields       : follow the selection; the last end position "
      "is fixed at 360 and the panel says why")

# 5 ------------------------------------ picking a motion changes things
ui.cb_seg.setCurrentIndex(0)
ui._seg_changed()


def accel_now():
    return ui.res["segments"][0].get("a_max")


ui.lst_motion.setCurrentRow(names.index("Cycloidal (extended sinusoidal)"))
ui._law_changed()
a_cyc = accel_now()
ui.lst_motion.setCurrentRow(names.index("Polynomial of 7th degree"))
ui._law_changed()
a_p7 = accel_now()
ui.lst_motion.setCurrentRow(names.index("Harmonic (sinusoidal)"))
ui._law_changed()
a_har = accel_now()
ck("picking a motion changes the acceleration",
   len({round(a_cyc, 6), round(a_p7, 6), round(a_har, 6)}) == 3,
   (a_cyc, a_p7, a_har))
ck("and in the published proportion",
   abs(a_p7 / a_cyc - 7.51 / 6.28) < 0.01
   and abs(a_har / a_cyc - 4.93 / 6.28) < 0.01,
   (a_p7 / a_cyc, a_har / a_cyc))
ui.lst_motion.setCurrentRow(names.index("Cycloidal (extended sinusoidal)"))
ui._law_changed()
print("motion function      : cycloidal %.3f, 7th-degree %.3f, harmonic "
      "%.3f m/s2 - the published 6.28 : 7.51 : 4.93" % (a_cyc, a_p7, a_har))

# 6 --------------------------------------------- kr and kl are specific
ui.lst_motion.setCurrentRow(names.index("Linear"))
ui._law_changed()
ui._seg_changed()
ck("kr is dead on a motion that does not read it", not ui.sp_kr.isEnabled())
ck("and so is kl", not ui.sp_kl.isEnabled())
ui.lst_motion.setCurrentRow(
    names.index("Parabolic (Polynomial of 2nd degree)"))
ui._law_changed()
ui._seg_changed()
ck("kr is live on the parabolic", ui.sp_kr.isEnabled())
ck("kl is still dead there", not ui.sp_kl.isEnabled())
ui.sp_kr.setValue(0.5)
ui._seg_edited()
a_sym = accel_now()
ui.sp_kr.setValue(0.25)
ui._seg_edited()
a_asym = accel_now()
ck("and changing it changes the acceleration",
   abs(a_asym / a_sym - 2.0) < 0.02, (a_sym, a_asym))
ui.lst_motion.setCurrentRow(names.index("Parabolic with linear part"))
ui._law_changed()
ui._seg_changed()
ck("kl is live on parabolic with linear part", ui.sp_kl.isEnabled())
ui.sp_kr.setValue(0.5)
ui.sp_kl.setValue(0.4)
ui._seg_edited()
a_lin = accel_now()
ck("and changing it changes the acceleration",
   abs(a_lin / a_sym - 4.761904762 / 4.0) < 0.02, (a_sym, a_lin))
ui.lst_motion.setCurrentRow(names.index("Cycloidal (extended sinusoidal)"))
ui._law_changed()
print("kr and kl            : live only on the two parabolic motions; "
      "kr 0.5 -> 0.25 doubles the acceleration, kl 0.4 raises it by "
      "19 percent")

# 7 ------------------------------------- add before / after / delete
n0 = len(ui.model["segs"])
lift0 = ui.res["h_max"]
ui.cb_seg.setCurrentIndex(0)
ui._seg_changed()
ui._add_after()
ck("Add After adds one", len(ui.model["segs"]) == n0 + 1)
ck("and the revolution still closes",
   abs(M.span(ui.model["segs"]) - 360.0) < 1e-9, M.span(ui.model["segs"]))
ck("and the cam still reaches the same lift",
   abs(ui.res["h_max"] - lift0) < 1e-9, (ui.res["h_max"], lift0))
ck("and the split is said, not left to be noticed",
   any("split at its middle" in x for x in ui.msgs), ui.msgs)
ui._add_before()
ck("Add Before adds one too", len(ui.model["segs"]) == n0 + 2)
ck("and the revolution still closes",
   abs(M.span(ui.model["segs"]) - 360.0) < 1e-9)
while len(ui.model["segs"]) > n0:
    ui.cb_seg.setCurrentIndex(1)
    ui._seg_changed()
    ui._del_seg()
ck("Delete takes them away again", len(ui.model["segs"]) == n0)
ck("and the revolution still closes",
   abs(M.span(ui.model["segs"]) - 360.0) < 1e-9, M.span(ui.model["segs"]))
while len(ui.model["segs"]) > 1:
    ui.cb_seg.setCurrentIndex(0)
    ui._seg_changed()
    ui._del_seg()
ui._del_seg()
ck("and the last one cannot be deleted", len(ui.model["segs"]) == 1)
ck("which is said", any("at least one segment" in x for x in ui.msgs),
   ui.msgs)
print("segment buttons      : add before, add after and delete all take "
      "effect, the revolution stays at 360.000 deg throughout, and the "
      "floor of one holds")

# rebuild a working cam for the rest
ui.model = M.defaults()
ui.model.update({"axis": "Z", "origin": (0.0, 0.0, 0.0), "offset": 0.0})
ui.fill_segments(select=0)
ui.calculate()

# 8 ---------------------------------------------- Add Motion dialog
d = ui._motion_dlg()
tmp = tempfile.mkdtemp(prefix="dyncam")
good = os.path.join(tmp, "motion.txt")
open(good, "w").write("0\t0\n0.25\t0.06\n0.5\t0.5\n0.75\t0.94\n1\t1\n")
bad = os.path.join(tmp, "bad.txt")
open(bad, "w").write("0;0\n0.7;0.5\n0.3;1\n")
ck("a bad motion file is refused", not d.load(bad))
ck("and says why", "ascend" in d.note.text(), d.note.text())
ck("a good one is read", d.load(good))
ck("and says how many points", "5 points read" in d.note.text(),
   d.note.text())
d.ed_name.setText("Table motion")
d.ed_file.setText(good)
d._accept()
ck("the motion joins the list", "Table motion" in ui.lst_motion.items,
   ui.lst_motion.items)
ck("and the list is now 14 long", ui.lst_motion.count() == 14)
names = list(ui.lst_motion.items)
ui.cb_seg.setCurrentIndex(0)
ui._seg_changed()
ui.lst_motion.setCurrentRow(names.index("Table motion"))
ui._law_changed()
ck("a segment can use it", ui.model["segs"][0]["law"] == "Table motion")
ck("and it carries its table",
   ui.model["segs"][0]["table"] is not None)
ck("and it still lifts the cam",
   abs(ui.res["h_max"] - 12.0) < 1e-9, ui.res["h_max"])
ui.lst_motion.setCurrentRow(names.index("Linear"))
ui._law_changed()
ui._del_motion()
ck("a handbook motion cannot be deleted",
   "Linear" in ui.lst_motion.items, ui.lst_motion.items)
ck("and says why", any("handbook's own motions" in x for x in ui.msgs),
   ui.msgs)
ui.lst_motion.setCurrentRow(names.index("Table motion"))
ui._law_changed()
ui._del_motion()
ck("a user motion goes", "Table motion" not in ui.lst_motion.items,
   ui.lst_motion.items)
ck("and the segment that held it is moved, not orphaned",
   ui.model["segs"][0]["law"] == M.LAW_CYCLOIDAL
   and ui.model["segs"][0]["table"] is None,
   ui.model["segs"][0]["law"])
ck("and that is said", any("now has" in x for x in ui.msgs), ui.msgs)
ui.lst_motion.setCurrentRow(
    list(ui.lst_motion.items).index("Cycloidal (extended sinusoidal)"))
ui._law_changed()
names = list(ui.lst_motion.items)
print("add motion           : a two-column file is read and refused on "
      "its own rules, lands in the list and drives a segment; the "
      "handbook's own motions cannot be deleted, and deleting a user "
      "motion moves the segment that held it rather than orphaning it")

# 9 ------------------------------------------------- More Options
md = ui._more_dlg()
ck("More carries the two split-point counts",
   md.sp_calc.value() == ui.model["npts_calc"]
   and md.sp_model.value() == ui.model["npts_model"])
ck("and both directions", md.cb_dir.items
   and len(md.cb_dir.items) == 2, md.cb_dir.items)
ck("and the three path types", len(md.cb_path.items) == 3)
ck("and both follower types", len(md.cb_fol.items) == 2)
ck("and both follower shapes", len(md.cb_shape.items) == 2)
md.sp_calc.setValue(180)
md.cb_path.setCurrentIndex(2)          # Both
md._accept()
ck("the split-point count takes effect", len(ui.res["rows"]) == 180,
   len(ui.res["rows"]))
ck("a grooved path builds two flanks",
   set(ui.res["sides"]) == set((1, -1)), ui.res["sides"])
ck("and the blank is stated", any("blank" in x for x in ui.msgs), ui.msgs)
md = ui._more_dlg()
md.cb_path.setCurrentIndex(1)          # Outer
md.sp_calc.setValue(360)
md._accept()
ck("and back to an outer path", ui.res["sides"] == (1,), ui.res["sides"])
print("more options         : %d calculated points, %s -> %s path, and "
      "the groove names the blank it is cut from"
      % (len(ui.res["rows"]), "Both", "Outer"))

# 10 ------------------------------------------- the follower mounting
g_tr = ui.res["gam_worst"]
ck("eccentricity is live for a translating follower", ui.sp_e.isEnabled())
ck("and the arm fields are not",
   not ui.sp_y.isEnabled() and not ui.sp_la.isEnabled()
   and not ui.sp_lr.isEnabled())
ck("and they say why", "swinging arm" in (ui.sp_y._tip or ""), ui.sp_y._tip)
md = ui._more_dlg()
md.cb_fol.setCurrentIndex(1)           # Swinging Arm
md._accept()
ck("a swinging arm frees the arm fields",
   ui.sp_y.isEnabled() and ui.sp_la.isEnabled() and ui.sp_lr.isEnabled())
ck("and greys the eccentricity", not ui.sp_e.isEnabled())
ck("and it solves", ui.res and ui.res.get("rows"), ui.msgs)
ck("and says where the lift is measured",
   any("measured along the arm" in x for x in ui.msgs), ui.msgs)
g_sw = ui.res["gam_worst"]
ck("and the pressure angle is its own", abs(g_sw - g_tr) > 0.5,
   (g_tr, g_sw))
md = ui._more_dlg()
md.cb_fol.setCurrentIndex(0)
md._accept()
ck("and back again", ui.sp_e.isEnabled() and not ui.sp_y.isEnabled())
print("follower mounting    : translating %.3f deg, swinging arm %.3f "
      "deg, and each mounting leaves live only the fields it reads"
      % (g_tr, g_sw))

# 11 ------------------------------------------------- follower shape
p_cyl = ui.res["p_max"]
ck("roller width is live for a cylinder", ui.sp_br.isEnabled())
md = ui._more_dlg()
md.cb_shape.setCurrentIndex(1)         # Sphere
md._accept()
ck("a ball greys the roller width", not ui.sp_br.isEnabled())
p_sph = ui.res["p_max"]
ck("and reads a far higher pressure", p_sph > 2.0 * p_cyl,
   (p_cyl, p_sph))
ck("and says which formula it used", any("ball" in x for x in ui.msgs),
   ui.msgs)
md = ui._more_dlg()
md.cb_shape.setCurrentIndex(0)
md._accept()
print("follower shape       : cylinder %.1f MPa by the handbook's line "
      "contact, ball %.1f MPa by Hertz's point contact, and the panel "
      "says which" % (p_cyl, p_sph))

# 12 ----------------------------------------------------- cycle data
ck("three cycle entries are offered", len(ui.cb_cycle.items) == 3,
   ui.cb_cycle.items)
ui.cb_cycle.setCurrentIndex(1)         # Speed
ui._cycle_changed()
ck("speed is mine to give", ui.sp_n.isEnabled())
ck("cycle time is not", not ui.sp_t.isEnabled() and ui.sp_t.isReadOnly())
ck("velocity never is", not ui.sp_vel.isEnabled())
ui.sp_n.setValue(300.0)
ui._cycle_edited()
ck("and the cycle time follows", abs(ui.sp_t.value() - 0.2) < 1e-6,
   ui.sp_t.value())
v300 = ui.res["v_max"]
ui.cb_cycle.setCurrentIndex(0)         # Cycle Time
ui._cycle_changed()
ck("cycle time is now mine", ui.sp_t.isEnabled())
ck("and speed is not", not ui.sp_n.isEnabled())
ui.sp_t.setValue(0.4)
ui._cycle_edited()
ck("and the speed follows", abs(ui.sp_n.value() - 150.0) < 1e-6,
   ui.sp_n.value())
ck("and the speed halves the top speed",
   abs(ui.res["v_max"] / v300 - 0.5) < 1e-9,
   (v300, ui.res["v_max"]))
ui.cb_cycle.setCurrentIndex(2)         # Velocity
ui._cycle_changed()
ck("velocity is refused in words", any("linear cam" in x for x in ui.msgs),
   ui.msgs)
ui.cb_cycle.setCurrentIndex(1)
ui.sp_n.setValue(120.0)
ui._cycle_changed()
print("cycle data           : one of the three is yours and the other two "
       "follow (300 rpm = 0.2 s, 0.4 s = 150 rpm); velocity is a linear "
       "cam's and is refused in words")

# 13 ----------------------------------------------------- materials
cbm, ckb, sp_pa, sp_E, sp_mu = ui.mat_w["cam"]
ck("the material database is offered",
   len(cbm.items) == len(M.MATERIALS), len(cbm.items))
ck("and the fields carry its figures and are read-only",
   sp_pa.isReadOnly() and sp_E.isReadOnly() and sp_mu.isReadOnly())
rec = M.material(cbm.currentText())
ck("and they are that material's",
   abs(sp_pa.value() - rec[0]) < 1e-9 and abs(sp_E.value() - rec[1]) < 1e-9
   and abs(sp_mu.value() - rec[2]) < 1e-9,
   (sp_pa.value(), sp_E.value(), sp_mu.value()))
p_steel = ui.res["p_max"]
names_m = [x[0] for x in M.MATERIALS]
cbm.setCurrentIndex(names_m.index("Polyamide PA6"))
ui._mat_changed("cam")
ck("picking another material refills the fields",
   abs(sp_E.value() - 3000.0) < 1e-9, sp_E.value())
p_pa = ui.res["p_max"]
ck("and changes the pressure", p_pa < 0.3 * p_steel, (p_steel, p_pa))
ck("and the strength check now fails", ui.res["ok"] is False, ui.res)
ckb.setChecked(False)
ui._mat_db("cam")
ck("clearing the box frees the fields",
   not sp_pa.isReadOnly() and not sp_E.isReadOnly())
sp_pa.setValue(2000.0)
ui._mat_edited()
ck("and a typed allowable is used",
   abs(ui.res["pA"] - 900.0) < 1e-9 or abs(ui.res["pA"] - 2000.0) < 1e-9,
   ui.res["pA"])
ck("and the material warning is on the panel",
   any("material sheet" in t for t in ALL), None)
ckb.setChecked(True)
cbm.setCurrentIndex(names_m.index("Steel, case hardened (16MnCr5, 58 HRC)"))
ui._mat_db("cam")
print("materials            : %d in the database, steel %.1f MPa and "
      "PA6 %.1f MPa on the same cam, the fields lock to the database and "
      "a cleared box frees them" % (len(M.MATERIALS), p_steel, p_pa))

# 14 ------------------------------------------- graphs and the export
ck("every exported quantity has a button", len(ui.graph_btns) == 10,
   len(ui.graph_btns))
ui.graph_btns["j"].setChecked(True)
ui._graph_toggled("j")
ck("a button turns a curve on", ui.graph_on["j"] is True)
ui.graph_btns["j"].setChecked(False)
ui._graph_toggled("j")
ck("and off again", ui.graph_on["j"] is False)
ui.b_zoom.setChecked(False)
ui._zoom_toggled()
ck("zoom toggles", ui.zoom is False)
ui.b_zoom.setChecked(True)
ui._zoom_toggled()
out = os.path.join(tmp, "cam_data.txt")
ok, msg = ui.save_graph_data(out)
ck("save graph data writes the file", ok, msg)
lines = open(out).read().strip().split("\n")
ck("with one row per calculated point",
   len(lines) - 1 == len(ui.res["rows"]), (len(lines), len(ui.res["rows"])))
ck("and nineteen tab-delimited columns",
   lines[0].count("\t") == 18 and lines[1].count("\t") == 18,
   lines[0].count("\t"))
head = lines[0].split("\t")
for want in ("Cam position [deg]", "Lift [mm]", "Speed [mps]",
             "Acceleration [m/s2]", "Pulse [m/s3]", "Pressure Angle [deg]",
             "Follower Force [N]", "Normal Force [N]", "Torque [N m]",
             "Radius of Curvature [mm]", "Specific Pressure [MPa]",
             "Profile angle [deg]", "Profile radius [mm]",
             "Profile X coordinate [mm]", "Profile Y coordinate [mm]",
             "Follower path angle [deg]", "Follower path radius [mm]",
             "Follower path X coordinate [mm]",
             "Follower path Y coordinate [mm]"):
    ck("the export has a %r column" % want, want in head, head)
first = [float(x) for x in lines[1].split("\t")]
ck("and the first row is the base circle",
   abs(first[12] - ui.model["r0"]) < 1e-6, first[12])
ck("with the follower path a roller radius further out",
   abs(first[16] - (ui.model["r0"] + ui.model["rr"])) < 1e-6, first[16])
print("graph export         : %d rows of %d columns, first row at profile "
      "radius %.3f mm and follower path %.3f mm - the base circle and the "
      "roller centre" % (len(lines) - 1, len(head), first[12], first[16]))

# 15 -------------------------------------- the Results pane per tab
ui.tabs.setCurrentIndex(0)
ui._tab_changed()
tops = [ui.res_tree.topLevelItem(i) for i in
        range(ui.res_tree.topLevelItemCount())]
labs = [t.text(0) for t in tops]
ck("the Design tab shows Results and a group per segment",
   labs[0] == "Results" and len(labs) == 1 + len(ui.model["segs"]), labs)
_byk = dict((k, lab) for k, lab, _u, _d in M.RESULT_ROWS)


def _shown(node):
    return [node.child(i).text(0) for i in range(node.childCount())]


def _expected(keys, src):
    return [_byk[k] for k in keys if src.get(k) is not None]


ck("the Design tab shows exactly the Results rows that have a value",
   _shown(tops[0]) == _expected(M.DESIGN_ROWS, ui.res),
   (_shown(tops[0]), _expected(M.DESIGN_ROWS, ui.res)))
_seg0 = ui.res["segments"][0]
ck("and under each segment exactly the segment rows that have one",
   _shown(tops[1]) == [lab for k, lab, _u, _d in M.SEGMENT_ROWS
                       if _seg0.get(k) is not None],
   _shown(tops[1]))
ck("a row with no value is left out, not shown as zero",
   ui.res.get("Rc_min2") is None
   and "Min. Curvature Radius (-)" not in _shown(tops[1]),
   (ui.res.get("Rc_min2"), _shown(tops[1])))
ui.tabs.setCurrentIndex(1)
ui._tab_changed()
tops2 = [ui.res_tree.topLevelItem(i) for i in
         range(ui.res_tree.topLevelItemCount())]
ck("the Calculation tab shows one group", len(tops2) == 1,
   [t.text(0) for t in tops2])
ck("of exactly the seventeen that have a value",
   _shown(tops2[0]) == _expected(M.CALC_ROWS, ui.res), _shown(tops2[0]))
ck("and the verdict is the strength check",
   "Strength check" in ui.res_verdict.text(), ui.res_verdict.text())
print("results pane         : Design %d of %d rows plus %d segment groups "
      "of %d of %d, Calculation %d of %d - a row with no value is left "
      "out rather than shown as zero, and here that is the concave "
      "curvature radius on a cam that has no concave stretch"
      % (tops[0].childCount(), len(M.DESIGN_ROWS), len(ui.model["segs"]),
         tops[1].childCount(), len(M.SEGMENT_ROWS), tops2[0].childCount(),
         len(M.CALC_ROWS)))
ui.tabs.setCurrentIndex(0)
ui._tab_changed()

# 16 ----------------------------------------------------- the canvases
_painterrs[:] = []
for c in ui.canvases:
    c.paintEvent(None)
ck("both canvases draw without an error", not _painterrs, _painterrs)
ck("there are two of them", len(ui.canvases) == 2, len(ui.canvases))
prof = ui.res["profile_pts"][1]
ck("and the preview draws the very points the solid is built from",
   len(prof) == ui.model["npts_model"], len(prof))
print("canvases             : %d draw clean; the preview reads the same "
      "%d profile points the builder extrudes" % (len(ui.canvases),
                                                  len(prof)))

# 17 ------------------------------------------------------- the build
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
ui.model.update({"r0": 45.0, "rr": 11.0, "bc": 18.0, "e": 5.0})
ui._loading = True
ui.sp_r0.setValue(45.0); ui.sp_rr.setValue(11.0); ui.sp_bc.setValue(18.0)
ui.sp_e.setValue(5.0)
ui._loading = False
ui.calculate()
PART_LOG[:] = []
ui._ok()
names_b = [o.Name for o in doc.objs]
ck("OK builds the cam",
   any(nm.startswith("DiscCam_r") for nm in names_b), names_b)
ck("and writes the results sheet",
   any("DiscCam" in nm and not nm.startswith("DiscCam_r")
       for nm in names_b), names_b)
cam = [o for o in doc.objs if o.Name.startswith("DiscCam_r")][0]
tree = cam.Shape.walk()
kinds = [x.kind for x in tree if isinstance(x, Shape)]
ck("an outer cam is one extruded profile",
   kinds.count("extrude") == 1 and kinds.count("makeCylinder") == 0,
   (kinds.count("extrude"), kinds.count("makeCylinder")))
wires = [x for x in tree if isinstance(x, Shape) and x.kind == "Wire"]
ck("built from one closed wire", len(wires) == 1, len(wires))
segs_in_wire = [x for x in wires[0].walk()
                if isinstance(x, Shape) and x.kind == "LineSegment"]
ck("of as many edges as there are model points",
   len(segs_in_wire) == ui.model["npts_model"], len(segs_in_wire))
ck("and the cam says what it did not invent",
   any("no shaft bore" in x for x in ui.msgs), ui.msgs)
print("build, outer         : %s, one %d-edge wire extruded %.1f mm, no "
      "cylinder and no invented bore"
      % (cam.Name, len(segs_in_wire), ui.model["bc"]))

doc2 = FakeDoc()
FreeCAD.ActiveDocument = doc2
md = ui._more_dlg()
md.cb_path.setCurrentIndex(0)          # Inner
md._accept()
PART_LOG[:] = []
ui._ok()
cam2 = [o for o in doc2.objs if o.Name.startswith("DiscCam_r")]
ck("an inner track builds too", len(cam2) == 1, [o.Name for o in doc2.objs])
k2 = [x.kind for x in cam2[0].Shape.walk() if isinstance(x, Shape)]
ck("out of a blank", k2.count("makeCylinder") == 1, k2.count("makeCylinder"))
ck("with the track cut from it", k2.count("cut") == 1, k2.count("cut"))

doc3 = FakeDoc()
FreeCAD.ActiveDocument = doc3
md = ui._more_dlg()
md.cb_path.setCurrentIndex(2)          # Both
md._accept()
PART_LOG[:] = []
ui._ok()
cam3 = [o for o in doc3.objs if o.Name.startswith("DiscCam_r")]
ck("a groove builds too", len(cam3) == 1, [o.Name for o in doc3.objs])
k3 = [x.kind for x in cam3[0].Shape.walk() if isinstance(x, Shape)]
ck("out of a blank", k3.count("makeCylinder") == 1)
ck("with two flanks extruded", k3.count("extrude") == 2, k3.count("extrude"))
ck("and two cuts: the slot, then the slot out of the blank",
   k3.count("cut") == 2, k3.count("cut"))
ck("and the depth it could not be given is named",
   any("right through the cam's width" in x for x in ui.msgs), ui.msgs)
print("build, inner/groove  : inner = blank with one cut, groove = blank "
      "with two flanks and two cuts, and the groove says its depth was "
      "the only one it could be given")

doc4 = FakeDoc()
FreeCAD.ActiveDocument = doc4
md = ui._more_dlg()
md.cb_path.setCurrentIndex(1)          # back to Outer
md._accept()
ui.cb_kind.setCurrentIndex(1)          # No Model
ui._kind_changed()
PART_LOG[:] = []
ui._ok()
ck("No Model builds no solid",
   not any(o.Name.startswith("DiscCam_r") for o in doc4.objs),
   [o.Name for o in doc4.objs])
ck("and says so", any("no solid" in x for x in ui.msgs), ui.msgs)
ck("but still writes the calculation",
   any("DiscCam" in o.Name for o in doc4.objs), [o.Name for o in doc4.objs])
ui.cb_kind.setCurrentIndex(0)
ui._kind_changed()
print("insert as            : No Model keeps the calculation and builds "
      "no solid, and says which it did")

doc5 = FakeDoc()
FreeCAD.ActiveDocument = doc5
ui.model.update({"r0": 12.0, "rr": 12.0})
ui.model["segs"] = M.chain([M.new_segment(M.LAW_CYCLOIDAL, 45.0, 30.0),
                            M.new_segment(M.LAW_LINEAR, 75.0, 30.0),
                            M.new_segment(M.LAW_CYCLOIDAL, 120.0, 0.0),
                            M.new_segment(M.LAW_LINEAR, 360.0, 0.0)])
ui.fill_segments(select=0)
ui.calculate()
ck("an undercut cam is named",
   any("cannot be cut" in x for x in ui.msgs), ui.msgs)
PART_LOG[:] = []
ui._ok()
ck("and nothing is built from it",
   not any(o.Name.startswith("DiscCam_r") for o in doc5.objs),
   [o.Name for o in doc5.objs])
print("unbuildable cam      : a 12 mm roller on a 12 mm base circle is "
      "refused in words and 0 solids are created")

# 18 ---------------------------------------- Inventor's own wording
want_words = ("Insert as", "Cylindrical Face", "Start Plane", "Flip",
              "Basic Radius", "Cam Width", "Roller Radius", "Roller Width",
              "Eccentricity", "Pivot Distance", "Arm Length",
              "Reaction Arm", "Actual Segment", "Add Before", "Add After",
              "Motion End Position", "Lift at End", "Reverse Ratio",
              "Linear Part", "Save graph data to file", "Zoom",
              "Cycle Time", "Speed", "Velocity", "Force on Roller",
              "Accelerated Weight", "Spring Rating", "Cam Material",
              "Follower Material", "Allowable Pressure",
              "Modulus of Elasticity", "Poisson's Ratio", "Results",
              "Summary of Messages", "Preview", "Component", "No Model",
              "Material Database")
ALL2 = _texts()
missing = [w for w in want_words if not any(w in t for t in ALL2)]
ck("the panel uses Inventor's own wording", not missing, missing)
tips = [getattr(w, "_tip", "") for w in _walk(ui.root)]
ntips = len([t for t in tips if t])
ck("and the controls carry tooltips", ntips >= 25, ntips)
print("labels               : %d tooltips, and all %d of Inventor's own "
      "field names are on the panel" % (ntips, len(want_words)))

# 19 ------------------------------------------------------ the hosts
t = task_cls()
ck("the Task panel host builds", t.form is not None)
ck("and carries its own buttons", t.getStandardButtons() == 0)
d2 = dlg_cls()
ck("and so does the floating dialog", d2.ui is not None)
ck("which is named as Inventor names it",
   d2.windowTitle() == "Disc Cam Component Generator", d2.windowTitle())
ck("no error was raised anywhere", not _errs, _errs)
ck("and nothing failed to paint", not _painterrs, _painterrs)
print("hosts                : Task panel and floating dialog both build")

if FAIL:
    print("\n%d CHECK(S) FAILED:" % len(FAIL))
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("\nall disc cam panel checks passed")
