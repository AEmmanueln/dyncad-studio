"""Parallel Key Connection Generator panel test: build the real panel
against the Qt stand-in and check it is the generator Inventor's is,
control for control - the two tabs, the Key, Shaft Groove, Hub Groove and
Select Objects to Generate boxes, the three standards and the section a
shaft gets from each, the length list, up to four keys and the angle
between them, the three groove types, the three strength calculations,
the three load modes, the three material groups, the Loading Conditions
dialog with its four factors, the nine Results rows, and an OK that builds
the right solids.

Run from the repository root:
    python3 DynFrame/tests/test_key_panel.py

The maths is validated in validate.py; what can only be caught here is a
panel that parses but cannot be opened, a standard that changes nothing
when it is picked, a field that is live for a calculation that never reads
it, a database row that does not lock its fields, a derived load that is
not written back, a Results pane that prints a number nobody computed, or
a builder that asks for no solids at all and reports success.
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qtstub import (W, Vis, Tabs, Tree, Radio, FreeCAD, FreeCADGui,  # noqa
                    FakeDoc, FakeObj, Shape)                         # noqa
import Part
PART_LOG = Part.PART_LOG

import dynframe_commands as C
import dynframe_key as M

_errs = []
C.err = lambda *a: _errs.append(" ".join(str(x) for x in a))
C.info = lambda *a: None
_painterrs = []
FreeCAD.Console.PrintError = lambda *a: _painterrs.append(
    " ".join(str(x) for x in a))

ui_cls, task_cls, dlg_cls = C._key_classes()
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


def rows(r=None):
    return (r or ui.res)["rows"]


def reset():
    """Back to the generator's own defaults, so one section cannot leave
    the next one standing on its edits."""
    ui._loading = True
    try:
        m = M.defaults()
        ui.model.clear()
        ui.model.update(m)
        ui.sp_d.setValue(m["d"]); ui.sp_cd.setValue(m["d"])
        ui.sp_b.setValue(m["b"]); ui.sp_h.setValue(m["h"])
        ui.sp_t1.setValue(m["t1"]); ui.sp_t2.setValue(m["t2"])
        ui.sp_s.setValue(m["s"])
        ui.sp_l.setValue(m["l"]); ui.sp_lg.setValue(m["lg"])
        ui.sp_dh.setValue(m["dh"]); ui.sp_sv.setValue(m["Sv"])
        ui.sp_n.setValue(m["n_key"]); ui.sp_nk.setValue(m["n_key"])
        ui.sp_power.setValue(m["power"]); ui.sp_speed.setValue(m["speed"])
        ui.sp_torque.setValue(m["torque"])
        ui.cb_std.setCurrentIndex(0)
        ui.cb_load.setCurrentIndex(0)
        ui.cb_groove.setCurrentIndex(0)
        ui.cb_src.setCurrentIndex(0)
        ui.ck_key.setChecked(True)
        ui.ck_sgroove.setChecked(True)
        ui.ck_hgroove.setChecked(True)
        for t, w in ui.mat_w.items():
            w["ck"].setChecked(True)
            w["p"].setValue(m["pD_" + t])
            if w["t"] is not None:
                w["t"].setValue(m["tauA_" + t])
        ui.fill_lengths()
        ui.fill_angles()
        ui._src_changed()
        ui._groove_changed()
        ui._gen_changed()
        ui._load_changed()
        ui._sync_section_label()
    finally:
        ui._loading = False
    ui.calculate()


# 1 ----------------------------------------------------------------- tabs
tabs = [ui.tabs.tabText(i) for i in range(ui.tabs.count())]
ck("the panel has Inventor's two tabs", tabs == ["Design", "Calculation"],
   tabs)
ck("and it opens on a connection that passes", ui.res["ok"] is True,
   ui.res_verdict.text())
print("tabs                 : %s - and the panel opens on a joint that "
      "passes, not a red one" % ", ".join(tabs))

# 2 ------------------------------------------------- standards and section
std_names = [t for (t, _d) in ui.cb_std.items]
ck("all three standards are offered", std_names == list(M.STANDARDS),
   std_names)
ck("the section label names the band",
   "over 38 up to 44" in ui.lbl_sec.text(), ui.lbl_sec.text())
before = (ui.model["b"], ui.model["h"])
ui.cb_std.setCurrentIndex(std_names.index(M.STD_ANSI_SQ))
ui._std_changed()
ansi = (ui.model["b"], ui.model["h"])
ck("picking ANSI changes the section", ansi != before, (before, ansi))
ck("and it is a square one", abs(ansi[0] - ansi[1]) < 1e-9, ansi)
ck("and the panel says it is inches converted",
   any("inch sizes converted" in x for x in ui.msgs), ui.msgs)
ck("an inch key is not a metric one",
   abs(ansi[0] - 25.4 * 3.0 / 8.0) < 1e-9, ansi)
reset()
ck("and back on DIN the section is the metric one",
   (ui.model["b"], ui.model["h"]) == (12.0, 8.0),
   (ui.model["b"], ui.model["h"]))
print("standards            : DIN 6885-1 12 x 8 on a 40 mm shaft, "
      "ANSI B17.1 square %.3f x %.3f on the same one - and the panel says "
      "that is half an inch converted, not a metric size" % ansi)

# 3 ------------------------------------------- the diameter drives it all
ck("Update is dark while the section matches", not ui.b_update.isEnabled())
ui.sp_d.setValue(80.0)
ui._d_changed()
ck("the Calculation tab's diameter follows", ui.sp_cd.value() == 80.0,
   ui.sp_cd.value())
ck("the section label moves to the new band",
   "over 75 up to 85" in ui.lbl_sec.text(), ui.lbl_sec.text())
ck("but the section itself is not changed behind your back",
   (ui.model["b"], ui.model["h"]) == (12.0, 8.0),
   (ui.model["b"], ui.model["h"]))
ck("and Update lights up to say so", ui.b_update.isEnabled())
ui._update_section()
ck("Update takes the standard section",
   (ui.model["b"], ui.model["h"]) == (22.0, 14.0),
   (ui.model["b"], ui.model["h"]))
ck("with its groove depths and chamfer",
   (ui.model["t1"], ui.model["t2"], ui.model["s"]) == (9.0, 5.4, 0.5),
   (ui.model["t1"], ui.model["t2"], ui.model["s"]))
ck("and goes dark again", not ui.b_update.isEnabled())
ui.sp_cd.setValue(40.0)
ui._cd_changed()
ck("the Design tab's diameter follows the Calculation tab's too",
   ui.sp_d.value() == 40.0, ui.sp_d.value())
ui.sp_d.setValue(900.0)
ui._d_changed()
ck("a shaft off the end of the standard says so, and suggests nothing",
   "outside DIN 6885-1" in ui.lbl_sec.text(), ui.lbl_sec.text())
ck("and Update stays dark, because there is nothing to update to",
   not ui.b_update.isEnabled())
reset()
print("shaft diameter       : the two tabs' diameter fields are one "
      "shaft; moving it relabels the band but does not retype your "
      "section, Update lights up to offer the standard one (22 x 14 with "
      "9.0 / 5.4 grooves at 80 mm) and goes dark once taken; off the end "
      "of the standard nothing is suggested")

# 4 ------------------------------------------------------- the length list
lens = [float(t) for (t, _d) in ui.cb_len.items]
ck("the length list is the 12 mm section's band",
   lens[0] == 28.0 and lens[-1] == 140.0, (lens[0], lens[-1]))
ck("every entry is in the standard's own series",
   all(x in M.DIN_LENGTHS for x in lens), lens)
ui.cb_len.setCurrentIndex(lens.index(100.0))
ui._len_changed()
ck("picking a length drives the model", ui.model["l"] == 100.0,
   ui.model["l"])
ck("and the Calculation tab's field", ui.sp_l.value() == 100.0,
   ui.sp_l.value())
ck("and the keyway is carried up with it", ui.model["lg"] == 100.0,
   ui.model["lg"])
ui.sp_l.setValue(97.0)
ui._l_edited()
ck("a length that is not made is used all the same",
   ui.model["l"] == 97.0, ui.model["l"])
ck("and the panel names the nearest ones that are",
   any("not a length this section is made in" in x for x in ui.msgs),
   ui.msgs)
reset()
print("key length           : %d standard lengths from %g to %g mm for "
      "the 12 mm section, picking one drives both tabs and carries the "
      "keyway with it, and a length that is not made is used and said"
      % (len(lens), lens[0], lens[-1]))

# 5 --------------------------------------------- keys, angles and sharing
ck("the key count really stops at four",
   (ui.sp_n.minimum(), ui.sp_n.maximum()) == (1, 4),
   (ui.sp_n.minimum(), ui.sp_n.maximum()))
ck("one key has no angle to choose", not ui.cb_angle.isEnabled())
ck("and carries its own load", ui.model["Km"] == 1.0, ui.model["Km"])
p1 = rows()["shaft_p"]
ui.sp_n.setValue(2)
ui._n_changed()
ck("two keys unlock the angle", ui.cb_angle.isEnabled())
angs = [float(t) for (t, _d) in ui.cb_angle.items]
ck("and offer both of Inventor's", angs == [180.0, 120.0], angs)
ck("the Calculation tab's key number follows", ui.sp_nk.value() == 2,
   ui.sp_nk.value())
ck("Km drops to 0.75", ui.model["Km"] == 0.75, ui.model["Km"])
p2 = rows()["shaft_p"]
ck("so two keys carry 1.5 times one, not twice",
   abs(p1 / p2 - 1.5) < 1e-9, p1 / p2)
ck("and the panel says why",
   any("not equally" in x for x in ui.msgs), ui.msgs)
ui.sp_n.setValue(3)
ui._n_changed()
ck("three keys have one sensible angle and it is taken",
   not ui.cb_angle.isEnabled()
   and [float(t) for (t, _d) in ui.cb_angle.items] == [120.0],
   ui.cb_angle.items)
ui.sp_nk.setValue(4)
ui._nk_changed()
ck("four keys too", [float(t) for (t, _d) in ui.cb_angle.items] == [90.0],
   ui.cb_angle.items)
ck("and the Design tab's number follows back", ui.sp_n.value() == 4,
   ui.sp_n.value())
reset()
print("number of keys       : 1 to 4; the angle is yours only for two "
      "(180 or 120) and taken for three and four; two keys give %.3f "
      "times one key's capacity and the panel says why" % (p1 / p2))

# 6 ----------------------------------------------------- the groove types
gtypes = [t for (t, _d) in ui.cb_groove.items]
ck("all three groove types", gtypes == list(M.GROOVES), gtypes)
lf_both = rows()["lf"]
p_both = rows()["shaft_p"]
ui.cb_groove.setCurrentIndex(gtypes.index(M.GROOVE_ROUND_ONE))
ui._groove_changed()
lf_one = rows()["lf"]
ui.cb_groove.setCurrentIndex(gtypes.index(M.GROOVE_PLAIN))
ui._groove_changed()
lf_plain = rows()["lf"]
p_plain = rows()["shaft_p"]
ck("both ends rounded loses a whole width",
   abs(lf_plain - lf_both - ui.model["b"]) < 1e-9, (lf_both, lf_plain))
ck("one end loses half of one",
   abs(lf_plain - lf_one - ui.model["b"] / 2.0) < 1e-9, (lf_one, lf_plain))
ck("and the pressure moves by exactly that ratio",
   abs(p_both / p_plain - lf_plain / lf_both) < 1e-9,
   (p_both / p_plain, lf_plain / lf_both))
ck("Radius is live on a plain groove", ui.sp_rtool.isEnabled())
ui.cb_groove.setCurrentIndex(0)
ui._groove_changed()
ck("and dead on a rounded one", not ui.sp_rtool.isEnabled())
print("groove type          : l_f %g / %g / %g mm for both ends rounded, "
      "one end and plain, the flank pressure moves by exactly that ratio, "
      "and the cutter Radius is live only on a plain groove"
      % (lf_both, lf_one, lf_plain))

# 7 ----------------------------------------------- an existing groove
ui.cb_src.setCurrentIndex(
    [t for (t, _d) in ui.cb_src.items].index(M.EXISTING_GROOVE))
ui._src_changed()
ck("an existing groove is not the panel's to retype",
   not ui.cb_groove.isEnabled() and not ui.sp_rtool.isEnabled()
   and not ui.b_sface.isEnabled())
ck("and no shaft groove is generated", not ui.ck_sgroove.isChecked())
ck("and the panel says so",
   any("left alone and the key is fitted to it" in x for x in ui.msgs),
   ui.msgs)
reset()
ck("Create New hands them all back",
   ui.cb_groove.isEnabled() and ui.b_sface.isEnabled()
   and ui.ck_sgroove.isChecked())
print("shaft groove source  : Select Existing leaves the groove alone and "
      "takes the type, the cutter radius, Reference 1 and the generate "
      "box out of your hands; Create New gives them back")

# 8 ------------------------------------------------------- the three loads
modes = [t for (t, _d) in ui.cb_load.items]
ck("all three load modes", modes == list(M.LOADS), modes)
ck("torque is the derived one and is grey", ui.sp_torque.isReadOnly())
ck("and power and speed are yours",
   not ui.sp_power.isReadOnly() and not ui.sp_speed.isReadOnly())
t0 = ui.sp_torque.value()
ck("and it is written back, not left at zero",
   abs(t0 - 30.0e3 * 15.0 / (math.pi * 1450.0)) < 1e-6, t0)
ui.cb_load.setCurrentIndex(modes.index(M.LOAD_TS_P))
ui._load_changed()
ck("switching makes power the derived one",
   ui.sp_power.isReadOnly() and not ui.sp_torque.isReadOnly())
ui.sp_torque.setValue(200.0)
ui._load_edited()
ck("and it follows the torque",
   abs(ui.sp_power.value() - math.pi * 1450.0 * 200.0 / 30.0e3) < 1e-6,
   ui.sp_power.value())
ui.cb_load.setCurrentIndex(modes.index(M.LOAD_PT_N))
ui._load_changed()
ck("and the third mode derives the speed", ui.sp_speed.isReadOnly())
ui.sp_power.setValue(30.0)
ui.sp_torque.setValue(200.0)
ui._load_edited()
ck("from the power and the torque",
   abs(ui.sp_speed.value() - 30.0e3 * 30.0 / (math.pi * 200.0)) < 1e-6,
   ui.sp_speed.value())
ui.sp_torque.setValue(0.0)
ui._load_edited()
ck("and a speed asked for from no torque is refused in words",
   any("cannot be zero" in x for x in ui.msgs), ui.msgs)
reset()
print("loads                : one of power, speed and torque is derived "
      "on each of the three modes, goes grey, and is written back with "
      "the value - 15 kW at 1450 rpm is %.4g N m" % t0)

# 9 ---------------------------------------------- the strength calculations
got = [rb.text() for rb in ui.rb_calc]
ck("all three strength calculations", got == list(M.CALCS), got)
p_general = rows()["shaft_p"]
ui.rb_calc[list(M.CALCS).index(M.CALC_SIMPLE)].setChecked(True)
ui._calc_changed()
p_simple = rows()["shaft_p"]
ck("the simplified calculation is a different number",
   abs(p_simple - p_general) > 1e-6, (p_simple, p_general))
ck("the shaft and hub pressures stop being told apart",
   abs(rows()["shaft_p"] - rows()["hub_p"]) < 1e-12)
ck("and the panel says what it threw away",
   any("not told apart" in x for x in ui.msgs), ui.msgs)
ui.rb_calc[list(M.CALCS).index(M.CALC_DESIGN)].setChecked(True)
ui._calc_changed()
ck("Design names a standard length",
   any("shortest standard length" in x for x in ui.msgs), ui.msgs)
ui.sp_l.setValue(28.0)
ui._l_edited()
ck("and names a longer one when the key is too short",
   any("shortest standard length that carries this torque is 80" in x
       for x in ui.msgs), ui.msgs)
reset()
ui.rb_calc[list(M.CALCS).index(M.CALC_CHECK)].setChecked(True)
ui._calc_changed()
print("strength calculation : general %.4f MPa against simplified %.4f - "
      "the simplified one stops telling the two flanks apart and says so; "
      "Design names the shortest standard length that carries the torque"
      % (p_general, p_simple))

# 10 ----------------------------------------------- the three materials
ck("three material groups", sorted(ui.mat_w.keys())
   == ["hub", "key", "shaft"], sorted(ui.mat_w.keys()))
ck("each offers the whole database",
   all(len(w["cb"].items) == len(M.MATERIALS) for w in ui.mat_w.values()))
ck("only the shaft has an allowable shear",
   ui.mat_w["shaft"]["t"] is not None
   and ui.mat_w["key"]["t"] is None and ui.mat_w["hub"]["t"] is None)
ck("the database fields are grey and locked",
   all(w["p"].isReadOnly() for w in ui.mat_w.values()))
s_key, s_shaft, s_hub = (rows()["key_S"], rows()["shaft_S"],
                         rows()["hub_S"])
ck("and the three parts get three different safeties",
   len({round(s_key, 6), round(s_shaft, 6), round(s_hub, 6)}) == 3,
   (s_key, s_shaft, s_hub))
names = [t for (t, _d) in ui.mat_w["hub"]["cb"].items]
ui.mat_w["hub"]["cb"].setCurrentIndex(names.index("Grey cast iron EN-GJL-200"))
ui._mat_changed("hub")
ck("changing the hub material changes its allowable",
   ui.mat_w["hub"]["p"].value() == 55.0, ui.mat_w["hub"]["p"].value())
ck("and its safety", rows()["hub_S"] < s_hub, (rows()["hub_S"], s_hub))
ck("but not the shaft's", abs(rows()["shaft_S"] - s_shaft) < 1e-9)
ui.mat_w["hub"]["ck"].setChecked(False)
ui._mat_db("hub")
ck("a cleared box frees the field", not ui.mat_w["hub"]["p"].isReadOnly())
ui.mat_w["hub"]["p"].setValue(300.0)
ui._mat_edited("hub")
ck("and your own number is used", ui.model["pD_hub"] == 300.0,
   ui.model["pD_hub"])
ui.mat_w["hub"]["cb"].setCurrentIndex(names.index("Cast steel GE240"))
ui._mat_changed("hub")
ck("and is kept when the material changes under it",
   ui.mat_w["hub"]["p"].value() == 300.0, ui.mat_w["hub"]["p"].value())
reset()
print("materials            : %d in the database, three groups with only "
      "the shaft carrying an allowable shear, key %.2f / shaft %.2f / hub "
      "%.2f safeties on the same joint, the fields lock to the database "
      "and a cleared box keeps your own number through a material change"
      % (len(M.MATERIALS), s_key, s_shaft, s_hub))

# 11 ------------------------------------------- the Loading Conditions
dlg = ui._load_dlg()
ck("the dialog is named as Inventor names it",
   dlg.windowTitle() == "Loading Conditions", dlg.windowTitle())
dnames = [t for (t, _d) in dlg.cb_drive.items]
lnames = [t for (t, _d) in dlg.cb_driven.items]
ck("the Ka table's two axes are offered whole",
   dnames == list(M.KA_DRIVES) and lnames == list(M.KA_LOADS),
   (dnames, lnames))
dlg.cb_drive.setCurrentIndex(dnames.index("Medium shocks"))
dlg.cb_driven.setCurrentIndex(lnames.index("Heavy shocks"))
dlg._ka_changed()
ck("and Ka comes off it", dlg.sp_ka.value() == 2.8, dlg.sp_ka.value())
ck("and is read-only, because it is a table and not an opinion",
   dlg.sp_ka.isReadOnly())
dlg.sp_cyc.setValue(1.0e7)
dlg._kf_changed()
ck("Kf comes off its own table", dlg.sp_kf.value() == 0.3,
   dlg.sp_kf.value())
dlg.cb_dir.setCurrentIndex(1)
dlg._kf_changed()
ck("and reversing the torque lowers it", dlg.sp_kf.value() == 0.2,
   dlg.sp_kf.value())
ck("Kw is dead on a fixed joint", not dlg.wb.isEnabled())
dlg.cb_joint.setCurrentIndex(1)
dlg._joint_changed()
ck("and live on a flexible one", dlg.wb.isEnabled())
dlg.sp_rev.setValue(1.0)
dlg._kw_changed()
ck("with its own table", dlg.sp_kw.value() == 2.0, dlg.sp_kw.value())
dlg.sp_km.setValue(0.7)
dlg._accept()
ck("accepting writes the factors onto the model",
   ui.model["Ka"] == 2.8 and ui.model["Kf"] == 0.2
   and ui.model["Kw"] == 2.0 and ui.model["Km"] == 0.7
   and ui.model["joint"] == M.JOINT_FLEXIBLE,
   (ui.model["Ka"], ui.model["Kf"], ui.model["Kw"], ui.model["Km"]))
ck("the panel's factor line follows",
   "Kw" in ui.lbl_fac.text() and "flexible" in ui.lbl_fac.text(),
   ui.lbl_fac.text())
ck("and a flexible joint really uses Kw and not Kf",
   any("life factor is Kw" in x for x in ui.msgs), ui.msgs)
reset()
ck("and back on a fixed joint it is Kf again",
   "Kf" in ui.lbl_fac.text(), ui.lbl_fac.text())
print("loading conditions   : Ka off the 3 x 4 application table (2.8 at "
      "the worst corner), Kf off the cycle table (0.3 one way, 0.2 "
      "reversing), Kw live only on a flexible joint, Km yours - and a "
      "flexible joint reads Kw where a fixed one reads Kf")

# 12 ------------------------------------------------- the Results pane
ui.tabs.setCurrentIndex(1)
ui._tab_changed()
tree = ui.res_tree
shown = []
for i in range(tree.topLevelItemCount()):
    top = tree.topLevelItem(i)
    for j in range(top.childCount()):
        shown.append(top.child(j).text(0))
want = [lab for k, lab, s, u in M.RESULT_ROWS if k in rows()]
ck("every Results row with a value is shown",
   all(w in shown for w in want), [w for w in want if w not in shown])
ck("all nine of the generator's own rows are there",
   len(want) == len(M.RESULT_ROWS), want)
extra = [lab for k, lab, s, u in M.EXTRA_ROWS if k in rows()]
ck("and the rows beyond the generator's are shown too",
   all(e in shown for e in extra), [e for e in extra if e not in shown])
ui.mat_w["hub"]["ck"].setChecked(False)
ui._mat_db("hub")
ui.mat_w["hub"]["p"].setValue(0.0)
ui._mat_edited("hub")
shown2 = []
for i in range(tree.topLevelItemCount()):
    top = tree.topLevelItem(i)
    for j in range(top.childCount()):
        shown2.append(top.child(j).text(0))
ck("a row with no value leaves the pane rather than showing zero",
   "Hub Key Groove: Deformation Safety" not in shown2
   and "Hub Key Groove: Calculated Pressure" in shown2, shown2)
reset()
ui.tabs.setCurrentIndex(0)
ui._tab_changed()
dshown = []
for i in range(tree.topLevelItemCount()):
    top = tree.topLevelItem(i)
    for j in range(top.childCount()):
        dshown.append(top.child(j).text(0))
ck("the Design tab shows the dimensions instead",
   "Key Width" in dshown and "Shaft Diameter" in dshown, dshown)
ck("and not the strength rows",
   "Key: Deformation Safety" not in dshown, dshown)
ui.tabs.setCurrentIndex(1)
ui._tab_changed()
print("results pane         : %d of the generator's rows on the "
      "Calculation tab plus %d beyond it, the Design tab shows the "
      "dimensions instead, and clearing the hub's allowable takes its "
      "safety out of the pane while its pressure stays - a row with no "
      "value is left out, not shown as zero"
      % (len(want), len(extra)))

# 13 --------------------------------------------------------- the build
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
PART_LOG[:] = []
ui._ok()
made = [o.Label for o in doc.Objects
        if getattr(o, "Shape", None) is not None]
ck("one key and two groove tools are built",
   sorted(made) == ["HubGrooveTool", "Key", "ShaftGrooveTool"], made)
ck("and the panel says the grooves are tools, not cuts",
   any("TOOL solids" in x for x in ui.msgs), ui.msgs)
ck("the results sheet was written",
   doc.getObject("KeyConnection") is not None,
   [getattr(o, "Label", "") for o in doc.Objects])
ck("and the panel closed", closed["n"] >= 1)
kobj = [o for o in doc.Objects if getattr(o, "Label", "") == "Key"]
ck("the key is one solid", len(kobj) == 1 and kobj[0].Shape is not None,
   len(kobj))
print("build                : %s - the key and a tool solid for each "
      "groove, plus the results sheet" % ", ".join(sorted(made)))

# 14 ------------------------------------------------ four keys, four sets
reset()
ui.sp_n.setValue(4)
ui._n_changed()
doc2 = FakeDoc()
FreeCAD.ActiveDocument = doc2
PART_LOG[:] = []
ui._ok()
made2 = sorted(o.Label for o in doc2.Objects
               if getattr(o, "Shape", None) is not None)
ck("four keys build four of each", len(made2) == 12, made2)
ck("and they are numbered",
   made2.count("Key1") == 1 and made2.count("Key4") == 1, made2)
print("four keys            : %d solids - %d keys and a tool for each "
      "groove of each" % (len(made2), 4))

# 15 ------------------------------------------------- nothing to generate
reset()
ui.ck_key.setChecked(False)
ui.ck_sgroove.setChecked(False)
ui.ck_hgroove.setChecked(False)
ui._gen_changed()
ck("the panel says the calculation still runs",
   "calculation still runs" in ui.lbl_gen.text(), ui.lbl_gen.text())
doc3 = FakeDoc()
FreeCAD.ActiveDocument = doc3
PART_LOG[:] = []
ui._ok()
solids = [o for o in doc3.Objects
          if getattr(o, "Shape", None) is not None]
ck("and builds nothing", len(solids) == 0,
   [o.Label for o in solids])
ck("while saying which it did",
   any("Nothing was selected to generate" in x for x in ui.msgs), ui.msgs)
ck("and the calculation is still there", ui.res["rows"].get("key_S"))
print("generate nothing     : 0 solids, the calculation stands, and the "
      "panel says which it did")

# 16 ------------------------------------------------- an unbuildable key
reset()
ui.sp_b.setValue(60.0)
ui._section_edited()
doc4 = FakeDoc()
FreeCAD.ActiveDocument = doc4
PART_LOG[:] = []
ui._ok()
solids = [o for o in doc4.Objects
          if getattr(o, "Shape", None) is not None]
ck("a key as wide as its shaft builds nothing", len(solids) == 0,
   [o.Label for o in solids])
ck("and is refused in words, with the reason kept",
   any("as wide as the shaft" in x for x in ui.msgs)
   and any("Nothing was built" in x for x in ui.msgs), ui.msgs)
ck("with no safety produced", not (ui.res or {}).get("rows", {}).get("key_S"))
reset()
ui.sp_t1.setValue(25.0)
ui._section_edited()
ck("so is a groove cut through the axis",
   any("reaches the axis" in x for x in ui.msgs), ui.msgs)
reset()
print("unbuildable          : a 60 mm key on a 40 mm shaft and a groove "
      "cut past the axis are each refused in a sentence, 0 solids are "
      "made and no safety is printed")

# 17 ------------------------------------------------ the hollow shaft
reset()
ui.sp_dh.setValue(25.0)
ui._edited()
ck("a bore raises the minimum shaft diameter",
   rows()["dmin"] >= 1.5 * 25.0 - 1e-9, rows()["dmin"])
ck("and the panel compares the published rule with the solved tube",
   any("solving the tube in torsion" in x.lower()
       or "Solving the tube in torsion" in x for x in ui.msgs), ui.msgs)
ui.sp_dh.setValue(45.0)
ui._edited()
ck("a bore wider than the shaft is refused",
   any("no wall" in x for x in ui.msgs), ui.msgs)
reset()
print("hollow shaft         : a 25 mm bore floors the minimum diameter at "
      "1.5 times it, the panel says what the solved tube needs instead, "
      "and a bore wider than the shaft is refused in words")

# 18 ---------------------------------------------------------- labels
ntips = len([w for w in _ALL if getattr(w, "_tip", "")])
ck("the controls carry tooltips", ntips >= 30, ntips)
want_words = [
    "Key", "Shaft Diameter", "Key Length", "No:", "Angle", "Shaft Groove",
    "Create New", "Select Existing", "Hub Groove", "Orientation", "Radius",
    "Select Objects to Generate", "Graphical Preview",
    "Summary of Messages", "Results", "Type of Strength Calculation",
    "Design Key Length", "Check Calculation", "Simplified calculation",
    "Loads", "Dimensions", "Hollow Shaft Inner Diameter", "Key Size",
    "Keyway Length", "Key Material", "Shaft Material", "Hub Material",
    "Allowable Pressure", "Allowable Shear Stress", "Joint Properties",
    "Key Number", "Desired Safety", "Loading Conditions", "Calculate",
    "Update", "Flip", "Reference 1", "Reference 2",
]
blob = " | ".join(ALL)
missing = [w for w in want_words if w not in blob]
ck("every one of Inventor's own field names is on the panel", not missing,
   missing)
print("labels               : %d tooltips, and all %d of the generator's "
      "own field names are on the panel" % (ntips, len(want_words)))

# 19 ------------------------------------------------------- the hosts
t = task_cls()
ck("the Task panel host builds", t.form is not None)
ck("and carries its own buttons", t.getStandardButtons() == 0)
d2 = dlg_cls()
ck("and so does the floating dialog", d2.ui is not None)
ck("which is named as Inventor names it",
   d2.windowTitle() == "Parallel Key Connection Generator",
   d2.windowTitle())
ck("no error was raised anywhere", not _errs, _errs)
ck("and nothing failed to paint", not _painterrs, _painterrs)
print("hosts                : Task panel and floating dialog both build")

if FAIL:
    print("\n%d CHECK(S) FAILED:" % len(FAIL))
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("\nall key panel checks passed")
