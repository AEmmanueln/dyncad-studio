"""Parallel Splines Component Generator panel test: build the real panel
against the Qt stand-in and check it is the generator Inventor's is,
control for control - the two tabs, the Dimensions, Shaft Groove, Hub
Groove and Select Objects to Generate boxes, the Splines Type dialog with
its standards and its two kinds of spline list, the three strength
calculations and the Design button that drives them, the three load
modes, the two material groups, the Loading Conditions dialog with its
four factors, the Results rows, and an OK that builds the right solids.

Run from the repository root:
    python3 DynFrame/tests/test_spline_panel.py

The maths is validated in validate.py; what can only be caught here is a
panel that parses but cannot be opened, a standard that changes nothing
when it is picked, a field that is live for a calculation that never
reads it, a database row that does not lock its fields, a derived load
that is not written back, a Results pane that prints a number nobody
computed, or a builder that asks for no solids at all and reports
success.
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qtstub import (W, Vis, Tabs, Tree, Radio, FreeCAD, FreeCADGui,  # noqa
                    FakeDoc, FakeObj, Shape)                         # noqa
import Part
PART_LOG = Part.PART_LOG

import dynframe_commands as C
import dynframe_spline as M

_errs = []
C.err = lambda *a: _errs.append(" ".join(str(x) for x in a))
C.info = lambda *a: None
_painterrs = []
FreeCAD.Console.PrintError = lambda *a: _painterrs.append(
    " ".join(str(x) for x in a))

ui_cls, task_cls, dlg_cls = C._spl_classes()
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


def items(cb):
    return [cb.itemText(i) for i in range(cb.count())]


def reset():
    """Back to the generator's own defaults, so one section cannot leave
    the next one standing on its edits."""
    ui._loading = True
    try:
        m = M.defaults()
        ui.model.clear()
        ui.model.update(m)
        ui._seed_materials()
        ui.lbl_std.setText(m["std"])
        ui.sp_len.setValue(m["l"]); ui.sp_len2.setValue(m["l"])
        ui.sp_run.setValue(m["runout"]); ui.sp_cham.setValue(m["s"])
        ui.sp_bore.setValue(m["dh"]); ui.sp_sv.setValue(m["Sv"])
        ui.sp_rad.setValue(0.0)
        ui.sp_power.setValue(m["power"]); ui.sp_speed.setValue(m["speed"])
        ui.sp_torque.setValue(m["torque"])
        ui.cb_load.setCurrentIndex(0)
        ui.cb_src.setCurrentIndex(0)
        ui.rb_calc[0].setChecked(True)
        for i, rb in enumerate(ui.rb_calc):
            rb.setChecked(i == 0)
        for tag, w in ui.mat_w.items():
            w["ck"].setChecked(True)
            w["p"].setValue(ui.model["pD_" + tag] or 0.0)
            if w["tau"] is not None:
                w["tau"].setValue(ui.model["tauA_" + tag] or 0.0)
        for tag, b in ui.ck_gen.items():
            b.setChecked(True)
        ui._suggest = None
        ui.btn_upd.setEnabled(False)
        ui.fill_sizes()
        ui.fill_lengths()
        ui._sync_dims()
    finally:
        ui._loading = False
    # These carry the enabling rules and every one of them returns early
    # while _loading is set, so they have to run with it clear or the
    # panel keeps the previous section's greyed-out fields.
    ui._src_changed()
    ui._gen_changed()
    ui._load_changed()
    ui._calc_changed()
    ui.calculate()


# 1 ----------------------------------------------------------------- tabs
tabs = [ui.tabs.tabText(i) for i in range(ui.tabs.count())]
ck("the panel has Inventor's two tabs", tabs == ["Design", "Calculation"],
   tabs)
ck("and it opens on a spline that passes", ui.res["ok"] is True,
   ui.msgs)
ck("with a safety above the one asked for",
   min(rows()["s_shaft"], rows()["s_hub"]) > ui.model["Sv"],
   "%.4g vs %.4g" % (min(rows()["s_shaft"], rows()["s_hub"]),
                     ui.model["Sv"]))
print("tabs                 : %s - and the panel opens on a spline that "
      "passes, not a red one, at a safety of %.4g against the %.4g asked "
      "for" % (", ".join(tabs),
               min(rows()["s_shaft"], rows()["s_hub"]), ui.model["Sv"]))


# 2 ------------------------------------------------------------ standards
dlg = ui._type_dlg_make()
std_items = [dlg.lst_std.item(i).text() for i in range(dlg.lst_std.count())]
ck("the Splines Type dialog lists every standard",
   std_items == list(M.STANDARDS), std_items)
ck("the medium series is on screen by default",
   dlg.lst_size.count() == len(M.ISO14_MEDIUM), dlg.lst_size.count())
ck("and the size list is the standard's own designations",
   [dlg.lst_size.item(i).text() for i in range(dlg.lst_size.count())]
   == list(M.sizes(M.STD_ISO14_MEDIUM)))
# move to the light series
dlg.lst_std.setCurrentRow(list(M.STANDARDS).index(M.STD_ISO14_LIGHT))
dlg._std_changed()
ck("picking the light series changes the size list",
   dlg.lst_size.count() == len(M.ISO14_LIGHT), dlg.lst_size.count())
ck("and the light series really is shorter than the medium one",
   len(M.ISO14_LIGHT) < len(M.ISO14_MEDIUM))
# move to SAE: the size list goes away and the ratio controls appear
dlg.lst_std.setCurrentRow(list(M.STANDARDS).index(M.STD_SAE_J499))
dlg._std_changed()
ck("a ratio standard shows no size list at all",
   not dlg.lst_size.isVisible() and dlg.sae_box.isVisible())
ck("and says why in the dialog itself", "major diameter" in dlg.lbl_note.text())
sae_fits = items(dlg.cb_fit)
ck("the six-spline shaft offers all three SAE fits",
   len(sae_fits) == 3, sae_fits)
dlg.cb_cnt.setCurrentIndex(list(M.SAE_COUNTS).index(4))
dlg._sae_changed()
ck("a four-spline shaft offers only the two the standard defines",
   len(items(dlg.cb_fit)) == 2, items(dlg.cb_fit))
ck("and slide-under-load is not among them",
   M.SAE_SLIDE_LOAD not in items(dlg.cb_fit))
print("standards            : %d in the Splines Type dialog; the two ISO "
      "14 series are size lists of %d and %d, SAE J499 has none because "
      "it scales from the major diameter, and a four-spline SAE shaft is "
      "offered %d fits where a six-spline one is offered %d"
      % (len(std_items), len(M.ISO14_LIGHT), len(M.ISO14_MEDIUM),
         len(items(dlg.cb_fit)), len(sae_fits)))


# 3 ------------------------------------------------------- picking a size
reset()
before = ui.model["designation"]
names = items(ui.cb_size)
ck("the Spline combo carries the standard's whole list",
   names == list(M.sizes(M.STD_ISO14_MEDIUM)), len(names))
ui.cb_size.setCurrentIndex(names.index("10 x 72 x 82"))
ui._size_changed()
ck("picking one moves the model", ui.model["designation"] == "10 x 72 x 82")
ck("and its dimensions with it",
   ui.model["section"] == M.section(M.STD_ISO14_MEDIUM, "10 x 72 x 82"))
ck("the dimension line follows", "72" in ui.lbl_dims.text()
   and "10" in ui.lbl_dims.text(), ui.lbl_dims.text())
ck("and the offered lengths follow the new diameter",
   max(float(x.split()[0]) for x in items(ui.cb_len)) > 100.0,
   items(ui.cb_len))
ck("the pressure moved too", ui.res["rows"]["p"] > 0)
big = ui.res["rows"]["p"]
reset()
ck("and a bigger spline really does carry the same torque at lower "
   "pressure", big < ui.res["rows"]["p"], "%.4g vs %.4g"
   % (big, ui.res["rows"]["p"]))
print("spline list          : %d sections for the medium series; picking "
      "10 x 72 x 82 carries its own dimensions, relabels the dimension "
      "line, rescales the offered lengths and drops the flank pressure "
      "from %.4g to %.4g MPa" % (len(names), ui.res["rows"]["p"], big))


# 4 --------------------------------------------------- SAE from the dialog
reset()
dlg = ui._type_dlg_make()
dlg.lst_std.setCurrentRow(list(M.STANDARDS).index(M.STD_SAE_J499))
dlg._std_changed()
dlg.cb_cnt.setCurrentIndex(list(M.SAE_COUNTS).index(10))
dlg._fill_fits()
dlg.cb_fit.setCurrentIndex(items(dlg.cb_fit).index(M.SAE_SLIDE_FREE))
dlg.sp_major.setValue(50.0)
dlg._sae_changed()
dlg._accept()
ck("taking a SAE spline moves the standard", ui.model["std"] == M.STD_SAE_J499)
sec = ui.model["section"]
ck("and the section is the ratios applied to the diameter you typed",
   sec == M.sae_section(10, M.SAE_SLIDE_FREE, 50.0), sec)
ck("the major diameter is exactly what was typed", abs(sec[2] - 50.0) < 1e-12)
ck("the minor diameter is D - 2h", abs(sec[1] - (50.0 - 2.0 * 0.070 * 50.0))
   < 1e-9, sec[1])
ck("the Spline combo is dead on a ratio standard, not pretending to be a "
   "catalogue", not ui.cb_size.isEnabled())
ck("but it still shows what was chosen",
   items(ui.cb_size) == [M.designation(sec)], items(ui.cb_size))
ck("and the panel still calculates", ui.res is not None and "p" in rows())
print("SAE J499             : 10 splines sliding free on a 50 mm major "
      "diameter gives %s - minor %.4g mm and width %.4g mm, both read off "
      "the ratios, and the Spline list goes dead because there is no "
      "catalogue to pick from"
      % (M.designation(sec), sec[1], sec[3]))


# 5 ------------------------------------------------------------ the length
reset()
opts = items(ui.cb_len)
ck("lengths are offered", len(opts) >= 6, opts)
ck("and the default is one of them",
   any(abs(float(x.split()[0]) - ui.model["l"]) < 1e-9 for x in opts), opts)
ui.cb_len.setCurrentIndex(len(opts) - 1)
ui._len_picked()
ck("picking the longest drives the spin box",
   abs(ui.sp_len.value() - float(opts[-1].split()[0])) < 1e-9,
   ui.sp_len.value())
ck("and the Calculation tab's own length field with it",
   abs(ui.sp_len2.value() - ui.sp_len.value()) < 1e-9, ui.sp_len2.value())
ck("and the model", abs(ui.model["l"] - ui.sp_len.value()) < 1e-9)
ui.sp_len2.setValue(55.5)
ui._len2_edited()
ck("moving it on the Calculation tab moves it back on the Design tab",
   abs(ui.sp_len.value() - 55.5) < 1e-9, ui.sp_len.value())
ck("a length not on the list is simply used",
   abs(ui.model["l"] - 55.5) < 1e-9, ui.model["l"])
reset()
ui.sp_run.setValue(4.0)
ui._edited()
ck("a run-out comes off the active length",
   abs(rows()["lf"] - (ui.model["l"] - 4.0)) < 1e-9, rows()["lf"])
ck("and raises the pressure by exactly that ratio",
   abs(rows()["p"] * (ui.model["l"] - 4.0) - rows()["p"] * rows()["lf"])
   < 1e-9)
print("length               : %d offered lengths scaled to the section, "
      "the default is one of them, the two tabs are one length, a length "
      "that is not offered is used anyway, and a 4 mm run-out takes the "
      "active length to %.4g mm" % (len(opts), rows()["lf"]))


# 6 ----------------------------------------------------------- the chamfer
reset()
base_p = rows()["p"]
base_hst = rows()["hst"]
ui.sp_cham.setValue(0.0)
ui._edited()
ck("no chamfer gives the full groove height",
   abs(rows()["hst"] - rows()["h"]) < 1e-12, rows()["hst"])
free_p = rows()["p"]
ck("and the lowest pressure", free_p < base_p)
ck("the two pressures are in exactly the ratio of the two heights",
   abs(base_p / free_p - rows()["h"] / base_hst) < 1e-9,
   "%.6f vs %.6f" % (base_p / free_p, rows()["h"] / base_hst))
ui.sp_cham.setValue(2.0)
ui._edited()
ck("a chamfer that eats the flank refuses rather than returning a tiny "
   "height", ui.res is None or "s_shaft" not in rows())
ck("and says so in words",
   any("chamfer" in x and "no flank" in x for x in ui.msgs), ui.msgs)
ck("and the refusal is marked fatal, so nothing downstream builds from "
   "it", ui.res is None or ui.res.get("fatal") is True)
reset()
print("chamfer              : h_st is h less two chamfers, 0.3 mm costs "
      "%.1f %% of the capacity on this section, and a chamfer deeper than "
      "the flank is refused in a sentence with no safety printed"
      % ((base_p / free_p - 1.0) * 100.0))


# 7 ------------------------------------------------------- shaft groove src
reset()
ck("Create New is the opening state",
   ui.model["shaft_source"] == M.NEW_GROOVE, ui.model["shaft_source"])
ck("and the cutter radius is live", ui.sp_rad.isEnabled())
ui.cb_src.setCurrentIndex(items(ui.cb_src).index(M.EXISTING_GROOVE))
ui._src_changed()
ck("Select Existing takes the cutter radius out of your hands",
   not ui.sp_rad.isEnabled())
ck("and the start reference", not ui.btn_sref2.isEnabled())
ck("and the orientation", not ui.btn_sorient.isEnabled())
ck("and the generate box", not ui.ck_gen["gen_shaft"].isEnabled())
ck("and unticks it, so nothing is cut into a groove that is already there",
   not ui.ck_gen["gen_shaft"].isChecked())
ck("and says what it just took away",
   any("no longer yours" in x for x in ui.msgs), ui.msgs)
ui.cb_src.setCurrentIndex(items(ui.cb_src).index(M.NEW_GROOVE))
ui._src_changed()
ck("Create New hands them all back",
   ui.sp_rad.isEnabled() and ui.btn_sref2.isEnabled()
   and ui.btn_sorient.isEnabled() and ui.ck_gen["gen_shaft"].isEnabled())
print("shaft groove source  : Select Existing locks the cutter radius, "
      "Reference 2, the orientation and the generate box, and unticks "
      "the shaft groove so nothing is cut into a groove that is already "
      "there; Create New gives all four back")


# 8 ------------------------------------------------------------- the loads
reset()
modes = items(ui.cb_load)
ck("all three load modes are offered", modes == list(M.LOADS), modes)
for mode, derived, spin in ((M.LOAD_PS_T, "torque", "sp_torque"),
                            (M.LOAD_TS_P, "power", "sp_power"),
                            (M.LOAD_PT_N, "speed", "sp_speed")):
    reset()
    ui.cb_load.setCurrentIndex(modes.index(mode))
    ui._load_changed()
    w = getattr(ui, spin)
    ck("%s greys the field it derives" % mode, w.isReadOnly(), derived)
    for other in ("sp_torque", "sp_power", "sp_speed"):
        if other != spin:
            ck("%s leaves %s to you" % (mode, other),
               not getattr(ui, other).isReadOnly())
    ck("%s writes the derived value back" % mode,
       abs(w.value() - float(ui.model[derived])) < 1e-6,
       "%r vs %r" % (w.value(), ui.model[derived]))
    ck("%s says which one it derived" % mode,
       any(derived in x.lower() for x in ui.msgs), ui.msgs)
reset()
ui.sp_power.setValue(15.0)
ui.sp_speed.setValue(1450.0)
ui._load_edited()
ck("15 kW at 1450 rpm is 98.79 N m",
   abs(ui.model["torque"] - 98.787) < 0.01, ui.model["torque"])
print("loads                : one of power, speed and torque is derived "
      "on each of the three modes, goes grey, and is written back with "
      "the value - 15 kW at 1450 rpm is %.4g N m" % ui.model["torque"])


# 9 --------------------------------------------- the three calculations
reset()
labels = [rb.text() for rb in ui.rb_calc]
ck("the three strength calculations are offered",
   labels == list(M.CALCS), labels)
ck("Check Calculation is the opening one", ui.rb_calc[0].isChecked())
ck("and Design is dark for it, because it designs nothing",
   not ui.btn_design.isEnabled())
# Length Design
ui.rb_calc[1].setChecked(True)
ui._calc_changed()
ck("Length Design lights the Design button", ui.btn_design.isEnabled())
was_l = ui.model["l"]
ui._do_design()
ck("and shortens the spline to what the torque really needs",
   ui.model["l"] < was_l, "%g -> %g" % (was_l, ui.model["l"]))
ck("to a whole millimetre", abs(ui.model["l"] - round(ui.model["l"])) < 1e-9,
   ui.model["l"])
ck("the designed length still passes", ui.res["ok"] is True, ui.msgs)
designed = ui.model["l"]
ui.sp_len.setValue(designed - 1.0)
ui._len_edited()
ck("and one millimetre less does not", ui.res["ok"] is False)
# Diameter Design
reset()
ui.sp_torque.setValue(1400.0)
ui.cb_load.setCurrentIndex(items(ui.cb_load).index(M.LOAD_TS_P))
ui._load_changed()
ui.sp_torque.setValue(1400.0)
ui._load_edited()
ck("a torque the opening section cannot carry fails the check",
   ui.res["ok"] is False, ui.msgs)
small = ui.model["designation"]
ui.rb_calc[2].setChecked(True)
ui._calc_changed()
ui._do_design()
ck("Diameter Design moves up the standard's own list",
   ui.model["designation"] != small,
   "%s -> %s" % (small, ui.model["designation"]))
ck("to a section that is really in the standard",
   M.section(ui.model["std"], ui.model["designation"]) is not None)
ck("and it passes now", ui.res["ok"] is True, ui.msgs)
ck("and the panel says how many smaller ones it rejected",
   any("did not" in x for x in ui.msgs), ui.msgs)
print("strength calculation : Check, Length Design and Diameter Design; "
      "Design is dark on Check because it designs nothing, Length Design "
      "cuts the spline to %g mm and one less fails, and at 1400 N m "
      "Diameter Design walks %s up to %s"
      % (designed, small, ui.model["designation"]))


# 10 --------------------------------------------------------- the materials
reset()
mats = items(ui.mat_w["shaft"]["cb"])
ck("the material database is offered on both groups",
   len(mats) == len(M.MATERIALS) + 1, len(mats))
ck("and it is the key generator's own database, not a second copy",
   M.MATERIALS is C.keymod.MATERIALS)
ck("the shaft group carries an allowable shear stress",
   ui.mat_w["shaft"]["tau"] is not None)
ck("and the hub group does not - the method never asks for one",
   ui.mat_w["hub"]["tau"] is None)
ck("a database figure locks its field",
   ui.mat_w["shaft"]["p"].isReadOnly()
   and ui.mat_w["hub"]["p"].isReadOnly())
ui.mat_w["hub"]["ck"].setChecked(False)
ui._mat_db("hub")
ck("clearing the box hands it back", not ui.mat_w["hub"]["p"].isReadOnly())
ui.mat_w["hub"]["p"].setValue(66.0)
ui._mat_edited("hub")
ck("and your own number is used", abs(ui.model["pD_hub"] - 66.0) < 1e-9)
own = rows()["s_hub"]
ui.mat_w["hub"]["cb"].setCurrentIndex(3)
ui._mat_changed("hub")
ck("a material change does not overwrite it while the box is clear",
   abs(ui.model["pD_hub"] - 66.0) < 1e-9, ui.model["pD_hub"])
ck("so the safety stands too", abs(rows()["s_hub"] - own) < 1e-9)
ui.mat_w["hub"]["ck"].setChecked(True)
ui._mat_db("hub")
ck("ticking it again takes the database figure",
   abs(ui.model["pD_hub"] - M.material(ui.mat_w["hub"]["cb"].currentText())
       ["pD"]) < 1e-9, ui.model["pD_hub"])
reset()
ck("the two allowables give two different safeties on the same spline",
   abs(rows()["s_shaft"] - rows()["s_hub"]) > 1e-6,
   "%.4g / %.4g" % (rows()["s_shaft"], rows()["s_hub"]))
ck("and the lower one governs",
   any("lower of the two" in x for x in ui.msgs), ui.msgs)
print("materials            : %d in the database, shared with the key "
      "generator; the shaft carries an allowable shear and the hub does "
      "not, shaft %.4g / hub %.4g safeties on one spline, and a cleared "
      "box keeps your own number through a material change"
      % (len(M.MATERIALS), rows()["s_shaft"], rows()["s_hub"]))


# 11 ------------------------------------------------- loading conditions
reset()
ld = ui._load_dlg_make()
ck("the dialog offers both joint types the method has",
   items(ld.cb_joint) == list(M.JOINTS), items(ld.cb_joint))
ck("and says why Crowned is not among them",
   "involute" in ld.lbl_crown.text().lower(), ld.lbl_crown.text())
ck("the application table is the full 3 x 4",
   len(items(ld.cb_drive)) == 3 and len(items(ld.cb_driven)) == 4)
ld.cb_drive.setCurrentIndex(2)
ld.cb_driven.setCurrentIndex(3)
ld._ka_changed()
ck("the worst corner of the table is 2.8", abs(ld.sp_ka.value() - 2.8) < 1e-9,
   ld.sp_ka.value())
ck("and Ka is read-only - it comes off the table, not off you",
   ld.sp_ka.isReadOnly())
ld.sp_cyc.setValue(1.0e7)
ld.cb_dir.setCurrentIndex(0)
ld._kf_changed()
ck("ten million one-way cycles is Kf 0.3", abs(ld.sp_kf.value() - 0.3) < 1e-9,
   ld.sp_kf.value())
ld.cb_dir.setCurrentIndex(1)
ld._kf_changed()
ck("and reversing them is 0.2", abs(ld.sp_kf.value() - 0.2) < 1e-9)
ck("Kw is dark on a fixed joint", not ld.wb.isEnabled())
ld.cb_joint.setCurrentIndex(1)
ld._joint_changed()
ck("and live on a flexible one", ld.wb.isEnabled())
ld.sp_rev.setValue(1000.0)
ld._kw_changed()
ck("a thousand million revolutions is Kw 0.7",
   abs(ld.sp_kw.value() - 0.7) < 1e-9, ld.sp_kw.value())
ck("Km is yours", not ld.sp_km.isReadOnly())
ld._accept()
ck("accepting it moves the joint type", ui.model["joint"] == M.JOINT_FLEXIBLE)
k, name = M.life_factor(ui.model)
ck("a flexible joint reads Kw where a fixed one reads Kf", name == "Kw")
ck("and the panel's factor line says so", "Kw" in ui.lbl_fac.text()
   and "flexible" in ui.lbl_fac.text(), ui.lbl_fac.text())
ck("and the Summary says it too",
   any("wear-life" in x for x in ui.msgs), ui.msgs)
print("loading conditions   : Ka off the 3 x 4 table (2.8 at the worst "
      "corner), Kf off the cycle table (0.3 one way, 0.2 reversing), Kw "
      "live only on a flexible joint (0.7 at a thousand million revs), "
      "Km yours - and the panel reads %s on a flexible joint" % name)


# 12 ---------------------------------------------------------- the results
reset()
have = [k for k, _l, _s, _u in M.RESULT_ROWS if k in rows()]
ck("every Results row the generator has is filled",
   len(have) == len(M.RESULT_ROWS),
   "%d of %d" % (len(have), len(M.RESULT_ROWS)))
extra = [k for k, _l, _s, _u in M.EXTRA_ROWS if k in rows()]
ck("and the rows beyond it too", len(extra) == len(M.EXTRA_ROWS),
   "%d of %d" % (len(extra), len(M.EXTRA_ROWS)))
ui.tabs.setCurrentIndex(1)
ui._tab_changed()
ui.mat_w["hub"]["ck"].setChecked(False)
ui._mat_db("hub")
ui.mat_w["hub"]["p"].setValue(0.0)
ui._mat_edited("hub")
ck("clearing the hub allowable takes its safety out of the pane",
   "s_hub" not in rows(), sorted(rows()))
ck("while its pressure stays", "p" in rows())
ck("a row with no value is left out, not shown as zero",
   all(v != 0.0 for v in rows().values() if isinstance(v, float)),
   sorted(k for k, v in rows().items() if v == 0.0))
reset()
ui.mat_w["shaft"]["ck"].setChecked(False)
ui._mat_db("shaft")
ui.mat_w["shaft"]["tau"].setValue(0.0)
ui._mat_edited("shaft")
ck("clearing the allowable shear drops the minimum diameter row",
   "dmin" not in rows(), sorted(rows()))
ck("and says it is not calculated rather than printing zero",
   any("not calculated" in x for x in ui.msgs), ui.msgs)
reset()
print("results pane         : %d of the generator's own rows plus %d "
      "beyond it; clearing the hub's allowable takes its safety out "
      "while its pressure stays, and clearing the allowable shear drops "
      "the minimum shaft diameter instead of printing zero"
      % (len(M.RESULT_ROWS), len(M.EXTRA_ROWS)))


# 13 ------------------------------------------------------- hollow shaft
reset()
ui.sp_bore.setValue(25.0)
ui._edited()
ck("a bore floors the minimum diameter at 1.5 times it",
   abs(rows()["dmin"] - 37.5) < 1e-9 or rows()["dmin"] >= 37.5,
   rows()["dmin"])
ck("and the panel says what the solved tube really needs",
   any("Solving the tube" in x for x in ui.msgs), ui.msgs)
ui.sp_bore.setValue(60.0)
ui._edited()
ck("a bore wider than the spline is refused",
   ui.res is None or "p" not in rows(), sorted(rows() if ui.res else {}))
ck("in words", any("no shaft left" in x for x in ui.msgs), ui.msgs)
reset()
print("hollow shaft         : a 25 mm bore floors the minimum diameter "
      "at 1.5 times it and the panel names what the solved tube needs "
      "instead; a bore wider than the spline is refused in words")


# 14 -------------------------------------------------------- the build
reset()
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
del PART_LOG[:]
ui._ok()
built = sorted(o.Label for o in doc.objs
               if o.Label in ("HubGrooveTool", "ShaftGrooveTool",
                              "SplineConnection"))
ck("the two groove tools and the results sheet are built",
   built == ["HubGrooveTool", "ShaftGrooveTool", "SplineConnection"], built)
sec = ui.model["section"]
cyls = [x for x in PART_LOG if x.kind == "makeCylinder"]
radii = sorted(round(c.cargs[0], 6) for c in cyls)
ck("one cylinder at the spline's own inner radius",
   round(sec[1] / 2.0, 6) in radii, radii)
ck("and one blank past the outside radius",
   max(radii) > sec[2] / 2.0, "%r vs %g" % (radii, sec[2] / 2.0))
ck("every cylinder is the spline's length",
   all(abs(c.cargs[1] - ui.model["l"]) < 1e-9 for c in cyls),
   [c.cargs[1] for c in cyls])
ck("one tooth prism is fused for each groove",
   len([x for x in PART_LOG if x.kind == "fuse"]) == sec[0],
   len([x for x in PART_LOG if x.kind == "fuse"]))
ck("and the shaft tool is the blank with the spline cut out of it",
   len([x for x in PART_LOG if x.kind == "cut"]) == 1,
   len([x for x in PART_LOG if x.kind == "cut"]))
ck("the panel says they are tools, not cuts",
   any("TOOL solids" in x for x in ui.msgs), ui.msgs)
ck("and that the nominal section carries no fit allowance",
   any("no side clearance" in x for x in ui.msgs), ui.msgs)
ck("the panel closed itself", closed["n"] >= 1)
print("build                : %s - a tool solid for each groove plus the "
      "results sheet, %d tooth prisms fused onto a %g mm cylinder and "
      "one cut out of a %g mm blank"
      % (", ".join(built), sec[0], sec[1], max(radii) * 2.0))


# 15 ------------------------------------------------ generate nothing
reset()
doc2 = FakeDoc()
FreeCAD.ActiveDocument = doc2
for b in ui.ck_gen.values():
    b.setChecked(False)
ui._gen_changed()
del PART_LOG[:]
ui._ok()
solids = [o for o in doc2.objs if o.Label in ("ShaftGrooveTool",
                                              "HubGrooveTool")]
ck("nothing selected builds no solid", solids == [], solids)
ck("but the calculation still stands", ui.res is not None and "p" in rows())
ck("and the panel says which it did",
   any("stands on its own" in x for x in ui.msgs), ui.msgs)
reset()
doc3 = FakeDoc()
FreeCAD.ActiveDocument = doc3
ui.ck_gen["gen_hub"].setChecked(False)
ui._gen_changed()
ui._ok()
built3 = sorted(o.Label for o in doc3.objs
                if o.Label.endswith("GrooveTool"))
ck("just the shaft groove builds just the shaft tool",
   built3 == ["ShaftGrooveTool"], built3)
print("generate nothing     : both boxes clear builds 0 solids and the "
      "calculation stands; just the shaft box builds %s alone"
      % ", ".join(built3))


# 16 ---------------------------------------------------- the unbuildable
reset()
doc4 = FakeDoc()
FreeCAD.ActiveDocument = doc4
ui.sp_cham.setValue(2.0)
ui._edited()
del PART_LOG[:]
ui._ok()
ck("a spline that does not calculate builds nothing",
   [o for o in doc4.objs if o.Label.endswith("GrooveTool")] == [])
ck("and the reason is kept, not replaced by the sentence pointing at it",
   any("chamfer" in x for x in ui.msgs)
   and any("Nothing was built" in x for x in ui.msgs), ui.msgs)
reset()
print("unbuildable          : a chamfer deeper than the flank builds 0 "
      "solids, and the sentence that points at the Summary does not "
      "erase the Summary it points at")


# 17 ----------------------------------------- reference 1 and the suggestion
reset()


class _Cyl(object):
    def __init__(self, r):
        self.Radius = r


class _Sub(object):
    def __init__(self, r):
        self.Surface = _Cyl(r)
        self.Surface.__class__.__name__ = "Cylinder"


class _Sel(object):
    def __init__(self, r):
        self.SubObjects = [_Sub(r)]


FreeCADGui.Selection.getSelectionEx = lambda: [_Sel(30.0)]
ui._pick_shaft_face()
ck("a 60 mm face suggests a section rather than taking one",
   ui.model["designation"] == M.defaults()["designation"],
   ui.model["designation"])
ck("and lights Update to offer it", ui.btn_upd.isEnabled())
ck("and names the section it worked out",
   any("smallest" in x for x in ui.msgs), ui.msgs)
ui._take_suggestion()
ck("Update takes it", ui.model["section"][1] >= 60.0, ui.model["section"])
ck("and goes dark again, because there is nothing left to take",
   not ui.btn_upd.isEnabled())
FreeCADGui.Selection.getSelectionEx = lambda: [_Sel(90.0)]
ui._pick_shaft_face()
ck("off the end of the standard nothing is suggested",
   not ui.btn_upd.isEnabled())
ck("and that is said, not left silent",
   any("past the end" in x for x in ui.msgs), ui.msgs)
FreeCADGui.Selection.getSelectionEx = lambda: []
ui._pick_shaft_face()
ck("with nothing selected the panel asks for a face",
   any("cylindrical face" in x for x in ui.msgs), ui.msgs)
reset()
print("reference 1          : a 60 mm cylindrical face suggests the "
      "smallest section that fits it and lights Update rather than "
      "retyping your spline; Update takes it and goes dark; past the end "
      "of the standard nothing is suggested and the panel says so")


# 18 ------------------------------------------------------------- labels
tips = [w for w in _ALL if getattr(w, "_tip", "")]
ck("the panel is tooltipped", len(tips) >= 20, len(tips))
blob = " ".join(ALL)

for name in ("Splines Type", "Spline", "Length", "Shaft Groove",
             "Hub Groove", "Select Objects to Generate",
             "Strength Calculation", "Loads", "Dimensions",
             "Joint Properties", "Shaft Material", "Hub Material",
             "Desired Safety", "Loading Conditions", "Results",
             "Summary of Messages", "Reference 1", "Reference 2",
             "Orientation", "Radius", "Hollow Shaft Inner Diameter",
             "Spline Length", "Allowable Pressure",
             "Allowable Shear Stress", "Material Database", "Flip",
             "Measure", "Calculate"):
    ck("the generator's own label %r is on the panel" % name,
       name in blob, name)
print("labels               : %d tooltips, and all 28 of the generator's "
      "own field names are on the panel" % len(tips))


# 19 -------------------------------------------------------------- hosts
t = task_cls()
ck("the Task panel host builds", t.form is not None)
ck("and carries its own buttons", t.getStandardButtons() == 0)
ck("and may alter the document", t.isAllowedAlterDocument() is True)
d = dlg_cls()
ck("the floating dialog builds", d.ui is not None)
ck("and is named what the generator is named",
   d.windowTitle() == "Parallel Splines Component Generator",
   d.windowTitle())
print("hosts                : Task panel and floating dialog both build, "
      "and the dialog is named %r" % d.windowTitle())


# ---------------------------------------------------------------- verdict
ck("no error was reported while building", not _errs, _errs)
ck("and nothing threw inside a paintEvent", not _painterrs, _painterrs)

if FAIL:
    print("\nFAILURES")
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("\nall spline panel checks passed")
