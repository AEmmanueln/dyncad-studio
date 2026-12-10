"""Involute Splines Component Generator panel test: build the real panel
against the Qt stand-in and check it is the generator Inventor's is,
control for control - the two tabs, the Dimensions, Shaft Groove, Hub
Groove and Select Objects to Generate boxes, the Splines Type dialog with
its six standards and their types, the module or pitch list each type
offers, the Tolerances dialog that is a different dialog for each
standard, the three strength methods and the two calculation types, the
three load modes, the two material groups whose live fields follow the
method, the two Loading Conditions dialogs, the cutter radius and its
run-out, the Results rows, and an OK that builds the right solids.

Run from the repository root:
    python3 DynFrame/tests/test_involute_panel.py

The maths is validated in validate.py; what can only be caught here is a
panel that parses but cannot be opened, a type that changes nothing when
it is picked, a field that is live for a method that never reads it, a
database row that does not lock its fields, a derived load that is not
written back, a Results pane that prints a number nobody computed, or a
builder that asks for no solids at all and reports success.
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qtstub import (W, Vis, Tabs, Tree, Radio, FreeCAD, FreeCADGui,  # noqa
                    FakeDoc, FakeObj, Shape)                         # noqa
import Part
PART_LOG = Part.PART_LOG

import dynframe_commands as C
import dynframe_involute as I

_errs = []
C.err = lambda *a: _errs.append(" ".join(str(x) for x in a))
C.info = lambda *a: None
_painterrs = []
FreeCAD.Console.PrintError = lambda *a: _painterrs.append(
    " ".join(str(x) for x in a))

ui_cls, task_cls, dlg_cls = C._inv_classes()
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


ALL = _texts(_ALL)


def rows():
    return ui.res["rows"]


def geom():
    return ui.res["geom"]


def items(cb):
    return [cb.itemText(i) for i in range(cb.count())]


def reset(**kw):
    """Back to the generator's own defaults (plus any overrides), so one
    section cannot leave the next one standing on its edits."""
    m = I.defaults()
    m.update(kw)
    if "torque" in kw:
        m["load"] = I.LOAD_TS_P
    ui.model.clear()
    ui.model.update(m)
    I.resolve_load(ui.model)
    for w in ui.mat_w.values():
        ui._loading = True
        try:
            w["ck"].setChecked(True)
        finally:
            ui._loading = False
    ui._suggest = None
    ui.btn_upd.setEnabled(False)
    ui.tabs.setCurrentIndex(0)
    ui._sync_widgets()
    ui.calculate()


def set_method(name):
    for rb in ui.rb_meth:
        if rb.text() == name:
            rb.setChecked(True)
    ck("method %s took" % name, ui.model["method"] == name,
       ui.model["method"])


def pick_type(name):
    d = ui._type_dlg_make()
    t = I.type_info(name)
    d.lst_std.setCurrentRow(list(I.STANDARDS).index(t["std"]))
    d.lst_type.setCurrentRow(list(I.types_for(t["std"])).index(name))
    d._accept()
    return d


# 1 --------------------------------------------------------- the frame
tabs = [ui.tabs.tabText(i) for i in range(ui.tabs.count())]
ck("two tabs, Design and Calculation", tabs == ["Design", "Calculation"],
   tabs)
ck("the Results pane starts hidden behind its chevron",
   not ui.results.isVisible())
ck("and so does the Summary of Messages", not ui.messages.isVisible())
ui._toggle_results()
ck("the chevron shows the Results", ui.results.isVisible())
ui._toggle_results()
blob = " ".join(ALL)
for name in ("Dimensions", "Splines Type", "Number of Teeth",
             "Nominal Diameter", "Spline", "Length", "Run-out",
             "Shaft Groove", "Hub Groove", "Select Objects to Generate",
             "Reference 1", "Reference 2", "Flip", "Orientation", "Radius",
             "Measure", "Strength Calculation", "Method", "Type",
             "ANSI Method", "Common Method", "Metric Method",
             "Check Calculation", "Length Design", "Design", "Loads",
             "Power", "Speed", "Torque", "Hollow Shaft Inner Diameter",
             "Hub Outside Diameter", "Spline Length", "Joint Properties",
             "Desired Safety", "Loading Conditions", "Shaft Material",
             "Hub Material", "Material Database", "Allowable Pressure",
             "Allowable Shear Stress", "Allowable Compressive Stress",
             "Allowable Tensile Stress", "Results", "Summary of Messages",
             "Calculate", "OK", "Cancel"):
    ck("the generator's own label %r is on the panel" % name,
       name in blob, name)
tips = [w for w in _ALL if getattr(w, "_tip", "")]
ck("the panel is tooltipped", len(tips) >= 30, len(tips))
print("frame                : two tabs, the chevron panes, %d tooltips and "
      "every one of the generator's own field names" % len(tips))


# 2 ------------------------------------------------------- the default
reset()
ck("it opens on a spline that passes", ui.res["ok"], ui.msgs)
ck("on ISO 4156 30 deg flat root",
   ui.model["itype"] == "ISO 4156 - 30 deg flat root", ui.model["itype"])
ck("the designation is under the size",
   ui.lbl_spl.text() == "ISO 4156 INT/EXT 22z x 2m x 30P x 5H/5h",
   ui.lbl_spl.text())
ck("and on the Calculation tab too",
   ui.lbl_spl2.text() == ui.lbl_spl.text())
ck("the derived dimensions are written under it",
   "pitch D 44 mm" in ui.lbl_dims.text(), ui.lbl_dims.text())
ck("module combo offers the ISO series",
   items(ui.cb_mod) == [I._num(x) for x in I.MODULES_ISO],
   items(ui.cb_mod))
ck("with 2 selected", ui.cb_mod.currentText() == "2")
ck("the teeth stop where the generator stops",
   ui.sp_z.minimum() == I.Z_MIN and ui.sp_z.maximum() == I.Z_MAX)
ck("nominal diameter is dark for a module-sized standard",
   not ui.sp_dnom.isEnabled())
ck("and says why", "module" in ui.sp_dnom.toolTip(), ui.sp_dnom.toolTip())
ck("the factor line reads the joint",
   "fixed joint" in ui.lbl_fac.text(), ui.lbl_fac.text())
print("default              : %s passes, safeties %.3g / %.3g"
      % (ui.lbl_spl.text(), rows()["s_shaft"], rows()["s_hub"]))


# 3 ----------------------------------------------------- size controls
reset()
ui.sp_z.setValue(30)
ck("teeth reach the model", ui.model["z"] == 30)
ck("and the pitch diameter follows", abs(geom()["D"] - 60.0) < 1e-12,
   geom()["D"])
ck("and the designation", "30z" in ui.lbl_spl.text(), ui.lbl_spl.text())
ui.cb_mod.setCurrentIndex(items(ui.cb_mod).index("2.5"))
ck("module reaches the model", ui.model["m"] == 2.5)
ck("and the geometry", abs(geom()["D"] - 75.0) < 1e-12, geom()["D"])
reset()
ui.sp_z.setValue(16)
ck("a spline whose root is under the torsion minimum fails",
   not ui.res["ok"] and any("torsion" in x for x in ui.msgs), ui.msgs)
reset()
print("size                 : teeth and module drive D = m z and the "
      "designation; a spline too small for the torque fails and says "
      "torsion")


# 4 ------------------------------------------------------ Splines Type
d = ui._type_dlg_make()
ck("the Splines Type dialog is named so", d.windowTitle() == "Splines Type")
ck("its standards are the six",
   d.lst_std.items == list(I.STANDARDS), d.lst_std.items)
ck("it opens on the type in force",
   d.lst_type.currentItem().text() == ui.model["itype"])
seen = {}
for std in I.STANDARDS:
    d.lst_std.setCurrentRow(list(I.STANDARDS).index(std))
    seen[std] = list(d.lst_type.items)
    ck("%s lists its own types" % std,
       seen[std] == list(I.types_for(std)), seen[std])
ck("every type is under exactly one standard",
   sum(len(v) for v in seen.values()) == len(I.TYPES),
   sum(len(v) for v in seen.values()))
ck("ANSI B92.1 carries its fits",
   any("major diameter fit" in x for x in seen[I.STD_ANSI]))
d.reject()
ck("cancel changes nothing",
   ui.model["itype"] == "ISO 4156 - 30 deg flat root")

made = []
for t in I.TYPES:
    reset()
    pick_type(t["name"])
    ok_geo = not ui.res["fatal"]
    made.append(ok_geo)
    ck("%s can be picked and made" % t["name"], ok_geo, ui.msgs)
    ck("%s: the label shows it" % t["name"],
       ui.lbl_type.text() == t["name"])
    want = [str(x) if t["family"] == I.FAMILY_PITCH else I._num(x)
            for x in I.modules_for(t["name"])]
    ck("%s: the size list is the type's own" % t["name"],
       items(ui.cb_mod) == want, items(ui.cb_mod))
    ck("%s: the size label names it" % t["name"],
       ui.lbl_mod.text() == ("Diametral Pitch P/Ps"
                             if t["family"] == I.FAMILY_PITCH
                             else "Module [mm]"), ui.lbl_mod.text())
    ck("%s: nominal diameter live only where it sizes the spline"
       % t["name"], ui.sp_dnom.isEnabled()
       == (t["family"] == I.FAMILY_SHIFT))
    offered = I.methods_for(t["name"])
    for rb in ui.rb_meth:
        ck("%s: %s offered exactly when the type offers it"
           % (t["name"], rb.text()), rb.isEnabled() == (rb.text() in
                                                        offered))
    for c in ui.canvases:
        c.paintEvent(None)
print("splines type         : six standards, %d types, every one picks, "
      "makes a spline and paints; the size list, the size label, the "
      "nominal diameter and the methods follow the type" % len(I.TYPES))

reset()
set_method(I.METHOD_COMMON)
pick_type("ANSI B92.2M - 30 deg fillet root")
set_method(I.METHOD_ANSI)
pick_type("ISO 4156 - 30 deg flat root")
ck("a method the new type does not offer falls back to Common",
   ui.model["method"] == I.METHOD_COMMON
   and any("not offered" in x for x in ui.msgs), ui.msgs)
ck("and the radios say so", [rb.isChecked() for rb in ui.rb_meth]
   == [False, True, False])
reset()
pick_type("ANSI B92.1 - 30 deg flat root side fit")
ui.model["joint"] = I.JOINT_CROWNED
ui.joint_changed()
pick_type("DIN 5480 - 30 deg flat root")
ck("leaving ANSI B92.1 takes the crowning off - it is ANSI only",
   ui.model["joint"] == I.JOINT_FLEXIBLE
   and any("ANSI B92.1 only" in x for x in ui.msgs), ui.msgs)
reset()
print("type changes         : an unoffered method falls back to Common "
      "and says so; leaving ANSI B92.1 uncrowns the joint")


# 5 ------------------------------------------------------- Tolerances
reset()
td = ui._tol_dlg_make()
ck("the Tolerances dialog is named so", td.windowTitle() == "Tolerances")
ck("ISO: tolerance classes 4 to 7", items(td.cb_cls) == ["4", "5", "6", "7"])
ck("ISO: the four fit classes", items(td.cb_fit) == list(I.FITS_ISO))
ck("ISO: no centring, no spline type, no pins",
   not td.rb_cen and not td.rb_spl and td.ck_user is None)
g0 = I.geometry(ui.model)
td.cb_fit.setCurrentIndex(items(td.cb_fit).index("H/d"))
td.cb_cls.setCurrentIndex(items(td.cb_cls).index("6"))
ck("the dialog shows es live", "-0.08 mm" in td.lbl_live.text(),
   td.lbl_live.text())
td._accept()
g1 = I.geometry(ui.model)
ck("H/d thins the tooth by 80 um", abs((g0["S"] - g1["S"]) - 0.080)
   < 1e-12, g1["S"])
ck("and takes es / tan a off the major",
   abs((g0["D_ee"] - g1["D_ee"]) - 0.080 / math.tan(math.radians(30.0)))
   < 1e-12)
ck("the class goes into the designation",
   ui.lbl_spl.text().endswith("6H/6d"), ui.lbl_spl.text())

reset()
pick_type("ANSI B92.1 - 30 deg flat root side fit")
td = ui._tol_dlg_make()
ck("ANSI: the two spline types",
   [r.text() for r in td.rb_spl] == list(I.ANSI_SPLINE_TYPES))
ck("ANSI: straight to begin with", td.rb_spl[0].isChecked())
ck("ANSI: no fit class (side or major is the type)", td.cb_fit is None)
td.rb_spl[1].setChecked(True)
td._accept()
ck("crowned spline makes the joint crowned",
   ui.model["joint"] == I.JOINT_CROWNED)
ck("and the compressive allowable comes from the crowned column",
   abs(ui.model["ansi_sc_shaft"] - 12000.0 * I.PSI) < 1e-9,
   ui.model["ansi_sc_shaft"])
ck("and the designation says crowned", "crowned" in ui.lbl_spl.text())
td = ui._tol_dlg_make()
ck("the dialog reopens on crowned", td.rb_spl[1].isChecked())
td.rb_spl[0].setChecked(True)
td._accept()
ck("straightening it leaves a flexible joint",
   ui.model["joint"] == I.JOINT_FLEXIBLE)
ck("and the straight column back",
   abs(ui.model["ansi_sc_shaft"] - 3000.0 * I.PSI) < 1e-9)
pick_type("ANSI B92.1 - 30 deg flat root major diameter fit")
td = ui._tol_dlg_make()
ck("major diameter fit: class fixed at 5",
   td.cb_cls.currentText() == "5" and not td.cb_cls.isEnabled())

reset()
pick_type("CSN 01 4952 - 30 deg flat root")
td = ui._tol_dlg_make()
ck("CSN: centring to sides or to outside",
   [r.text() for r in td.rb_cen] == [I.CENTER_SIDES, I.CENTER_OUTSIDE])
ck("CSN: grades and deviation",
   items(td.cb_dev) == list(I.DEVIATIONS_SHIFT)
   and items(td.cb_gs) == [str(x) for x in I.GRADES])
ck("CSN: no test dimensions", td.ck_user is None)
gs = I.geometry(ui.model)
td.rb_cen[1].setChecked(True)
td._accept()
go = I.geometry(ui.model)
ck("centring outside moves the shaft major onto the nominal diameter",
   abs((go["D_ee"] - gs["D_ee"]) - 0.2 * gs["m"]) < 1e-12,
   (gs["D_ee"], go["D_ee"]))
ck("and the designation says outside", "outside" in ui.lbl_spl.text())

reset()
pick_type("DIN 5480 - 30 deg flat root")
td = ui._tol_dlg_make()
ck("DIN: no centring choice - DIN centres on the flanks",
   not td.rb_cen)
ck("DIN: test dimensions with a User box", td.ck_user is not None)
gd = I.geometry(ui.model)
ck("unticked, the pin is the one that touches on the pitch circle",
   abs(td.sp_pin.value() - I.ideal_pin(gd)) < 1e-12 and
   td.sp_pin.isReadOnly())
ck("and M over it is shown",
   td.lbl_m.text() == "%.4f mm" % I.over_pins(gd, I.ideal_pin(gd))[0],
   td.lbl_m.text())
td.ck_user.setChecked(True)
ck("ticked, the pin is yours", not td.sp_pin.isReadOnly())
td.sp_pin.setValue(4.0)
td._accept()
ck("a user pin reaches the Results",
   abs(geom()["pin"] - 4.0) < 1e-12 and
   abs(geom()["M"] - I.over_pins(gd, 4.0)[0]) < 1e-12, geom())
reset()
print("tolerances           : ISO class and fit (H/d takes 80 um and "
      "es/tan a off), ANSI straight/crowned kept in step with the joint, "
      "major fit fixed at class 5, CSN centring moves the major, DIN pins "
      "and M")


# 6 --------------------------------------------- method-dependent fields
def live(tag, f):
    return ui.mat_w[tag][f].isEnabled()


reset()
set_method(I.METHOD_COMMON)
ck("Common: allowable pressures live",
   live("shaft", "p") and live("hub", "p"))
ck("Common: no compressive, tensile or bending",
   not live("shaft", "sc") and not live("hub", "sc")
   and not live("hub", "x") and not live("shaft", "x"))
ck("Common: hub outside diameter and L_e dark",
   not ui.sp_doi.isEnabled() and not ui.ck_le.isEnabled())
ck("the hub's shear stress is dark whatever the method",
   not live("hub", "tau"))
ck("Common: the database is the shared steels",
   items(ui.mat_w["shaft"]["cb"])[1:] == [r[0] for r in I.MATERIALS])
ck("database figures are locked and grey",
   ui.mat_w["shaft"]["p"].isReadOnly())
reset(itype="ANSI B92.2M - 30 deg fillet root")
set_method(I.METHOD_ANSI)
ck("ANSI: pressures dark, compressive and tensile live",
   not live("shaft", "p") and live("shaft", "sc") and live("hub", "sc")
   and live("hub", "x"))
ck("ANSI: hub outside diameter and the L_e box live",
   ui.sp_doi.isEnabled() and ui.ck_le.isEnabled())
ck("ANSI: L_e itself only once ticked", not ui.sp_le.isEnabled())
ui.ck_le.setChecked(True)
ck("ticked, L_e is live", ui.sp_le.isEnabled())
ck("ANSI: the database is the hardness classes",
   items(ui.mat_w["shaft"]["cb"])[1:] == [r[0] for r in I.ANSI_MATERIALS],
   items(ui.mat_w["shaft"]["cb"]))
ck("ANSI: the shaft shear field shows the ANSI allowable",
   abs(ui.mat_w["shaft"]["tau"].value() - 40000.0 * I.PSI) < 1e-9)
ck("ANSI: no bending", not live("shaft", "x"))
reset()
set_method(I.METHOD_METRIC)
ck("Metric: bending live and always yours",
   live("shaft", "x") and not ui.mat_w["shaft"]["x"].isReadOnly())
ck("Metric: pressures dark - its p_D is in Loading Conditions - Metric",
   not live("shaft", "p") and "Metric" in ui.mat_w["shaft"]["p"].toolTip())
ck("Metric: no bending check until sigma_D is given",
   "k_bend" not in rows() and any("bending check is not made" in x
                                   for x in ui.msgs), ui.msgs)
ui.mat_w["shaft"]["x"].setValue(150.0)
ck("an allowable bending stress makes the bending check",
   "k_bend" in rows() and ui.model["sigmaD"] == 150.0)
reset()
print("method fields        : each method lights exactly the allowables "
      "it reads - pressure for Common, compressive and tensile for ANSI, "
      "bending for Metric - and the hub's shear is never live")


# 7 ------------------------------------------------- material database
reset()
w = ui.mat_w["hub"]
w["cb"].setCurrentIndex(items(w["cb"]).index(I.MATERIALS[0][0]))
ck("picking a material seeds its allowable",
   ui.model["pD_hub"] == I.material(I.MATERIALS[0][0])["pD"])
w["ck"].setChecked(False)
ck("clearing the box hands the field back", not w["p"].isReadOnly())
w["p"].setValue(40.0)
ck("a typed allowable reaches the model", ui.model["pD_hub"] == 40.0)
ck("and the safety", abs(rows()["s_hub"] - 40.0 / rows()["p"]) < 1e-12)
w["ck"].setChecked(True)
ck("ticking again restores the database figure",
   ui.model["pD_hub"] == I.material(I.MATERIALS[0][0])["pD"]
   and w["p"].isReadOnly())
reset()
print("database             : a row seeds and locks its fields, clearing "
      "the box hands them back, a typed figure drives the safety, "
      "ticking again restores the row")


# 8 --------------------------------------------------------------- loads
reset()
ck("power and speed give the torque, grey and written back",
   ui.sp_torque.isReadOnly() and
   abs(ui.sp_torque.value() - 30.0 * 9549.296585513720 / 1150.0) < 1e-3,
   ui.sp_torque.value())
ui.cb_load.setCurrentIndex(list(I.LOADS).index(I.LOAD_TS_P))
ck("torque and speed: power is the derived one",
   ui.sp_power.isReadOnly() and not ui.sp_torque.isReadOnly())
ui.sp_torque.setValue(500.0)
ck("a torque reaches the calculation",
   abs(ui.model["torque"] - 500.0) < 1e-12 and
   abs(ui.sp_power.value() - 500.0 * 1150.0 / 9549.296585513720) < 1e-3)
reset()
print("loads                : the derived one of power, speed and torque "
      "goes grey and is written back")


# 9 ------------------------------------------------- Loading Conditions
reset()
ld = ui._load_dlg_make()
ck("Loading Conditions is named so",
   ld.windowTitle() == "Loading Conditions")
ck("a metric type offers fixed and flexible, not crowned",
   items(ld.cb_joint) == [I.JOINT_FIXED, I.JOINT_FLEXIBLE])
ck("Ks is dark for the Common Method", not ld.cb_ks.isEnabled())
ck("Kw dark for a fixed joint", not ld.wb.isEnabled())
ck("crown relief dark unless crowned", not ld.sp_A.isEnabled())
p0 = rows()["p"]
ld.sp_km.setValue(0.6)
ld._accept()
ck("a lower Km raises the pressure in proportion",
   abs(rows()["p"] / p0 - 0.75 / 0.6) < 1e-12, rows()["p"] / p0)
reset(itype="ANSI B92.1 - 30 deg flat root side fit")
set_method(I.METHOD_ANSI)
ld = ui._load_dlg_make()
ck("ANSI B92.1 offers Crowned", items(ld.cb_joint) == list(I.JOINTS))
ck("and Ks is live for the ANSI method", ld.cb_ks.isEnabled())
ld.cb_joint.setCurrentIndex(2)
ck("Crowned lights the crown relief and Kw",
   ld.sp_A.isEnabled() and ld.wb.isEnabled())
ld.sp_A.setValue(0.1)
ld._accept()
ck("crowned with A reaches the ANSI contact stress",
   ui.model["joint"] == I.JOINT_CROWNED and ui.model["crown_A"] == 0.1
   and "r2" in rows(), rows())
ck("and the crowned compressive column",
   abs(ui.model["ansi_sc_shaft"] - 12000.0 * I.PSI) < 1e-9)
ck("the factor line says crowned and gives A",
   "crowned joint" in ui.lbl_fac.text() and "0.1 mm" in ui.lbl_fac.text(),
   ui.lbl_fac.text())
ld = ui._load_dlg_make()
ld.cb_ks.setCurrentIndex(1)
s0 = rows()["ss_pitch"]
ld._accept()
ck("Ks 0.3 raises the pitch-line shear by 0.5/0.3",
   abs(rows()["ss_pitch"] / s0 - 0.5 / 0.3) < 1e-12)
reset()
set_method(I.METHOD_METRIC)
md = ui._load_dlg_make()
ck("the Metric Method opens Loading Conditions - Metric",
   md.windowTitle() == "Loading Conditions - Metric")
ck("with its joint types, conditions and tooth sides",
   items(md.cb_mj) == list(I.MJOINTS) and items(md.cb_mc) == list(I.MCOND)
   and items(md.cb_mf) == list(I.MFLANK))
ck("opening on the model's row and value",
   md.sp_pd.value() == ui.model["pD_metric"]
   and "60 to 100 MPa" in md.lbl_rng.text(), md.lbl_rng.text())
md.cb_mf.setCurrentIndex(1)
ck("hardened flanks: the row's range and its low end",
   "100 to 140 MPa" in md.lbl_rng.text() and md.sp_pd.value() == 100.0)
md._accept()
ck("the allowable pressure reaches the check",
   abs(rows()["k_press"] - 100.0 / rows()["p"]) < 1e-12)
md = ui._load_dlg_make()
md.cb_mj.setCurrentIndex(0)
md.cb_mf.setCurrentIndex(0)
ck("soft flanks sliding under load: no allowable, the field dark",
   not md.sp_pd.isEnabled() and "must not slide" in md.lbl_rng.text())
md._accept()
ck("and the panel says the pressure is not checked",
   "k_press" not in rows() and not ui.res["ok"]
   and any("must not slide" in x for x in ui.msgs), ui.msgs)
reset()
print("loading conditions   : Km divides the pressure, crowned (ANSI B92.1 "
      "only) lights A and Kw and switches the compressive column, Ks "
      "scales the pitch-line shear, the Metric dialog picks p_D from its "
      "table and refuses soft flanks sliding under load")


# 10 ------------------------------------------------------ Length Design
reset(torque=300.0)
ck("Design is dark on Check Calculation", not ui.btn_design.isEnabled())
ui.rb_calc[1].setChecked(True)
ck("and live on Length Design", ui.btn_design.isEnabled())
for meth in (I.METHOD_COMMON, I.METHOD_METRIC):
    set_method(meth)
    if meth == I.METHOD_METRIC:
        ui.mat_w["shaft"]["x"].setValue(150.0)
    want, _msg = I.design_length(dict(ui.model))
    ui._do_design()
    ck("%s: Design sets the length it designs" % meth,
       ui.model["l"] == want and ui.sp_len.value() == want
       and ui.sp_len2.value() == want, (ui.model["l"], want))
    ck("%s: and that length passes" % meth, ui.res["ok"], ui.msgs)
reset(torque=300.0, itype="ANSI B92.2M - 30 deg fillet root", calc=I.CALC_LENGTH)
set_method(I.METHOD_ANSI)
ui._do_design()
ck("ANSI: Design sets a length that passes", ui.res["ok"]
   and ui.model["l"] == I.design_length(dict(ui.model))[0], ui.msgs)
reset()
print("length design        : dark on Check, live on Length Design, and "
      "for each method the length it sets is the one designed and passes")


# 11 --------------------------------------------- cutter radius, run-out
reset()
ui.sp_run.setValue(3.0)
ck("a typed run-out comes off the bearing length",
   abs(rows()["lf"] - 29.0) < 1e-12)
ui.sp_rad.setValue(20.0)
lr = I.cutter_runout(I.geometry(ui.model), 20.0)
ck("a cutter radius makes the run-out its own, worked out and grey",
   abs(ui.sp_run.value() - lr) < 1e-12 and ui.sp_run.isReadOnly(),
   ui.sp_run.value())
ck("and the bearing length l - L_r", abs(rows()["lf"] - (32.0 - lr))
   < 1e-12)
ck("the Results carry the run-out", abs(geom()["runout"] - lr) < 1e-12)
ui.sp_rad.setValue(0.0)
ck("clearing the radius gives the typed run-out back",
   ui.sp_run.value() == 3.0 and not ui.sp_run.isReadOnly()
   and abs(rows()["lf"] - 29.0) < 1e-12, ui.sp_run.value())
ui.sp_rad.setValue(1.0)
ck("a cutter smaller than the space depth stops the joint",
   ui.res["fatal"] and any("cannot cut" in x for x in ui.msgs), ui.msgs)
reset()
print("cutter radius        : a typed run-out comes off the length; a "
      "radius replaces it with the cutter's (grey) and gives it back when "
      "cleared; a cutter too small for the space is refused")


# 12 -------------------------------------------------------- Results pane
reset()
ui.tabs.setCurrentIndex(0)
top = ui.res_tree.topLevelItem(0)
labels = [top.child(i).text(0) for i in range(top.childCount())]
ck("the Design tab shows the spline's dimensions",
   top.text(0) == "Spline" and any("Pitch diameter" in x for x in labels),
   labels)
ck("and no strength rows there",
   not any("safety" in x.lower() for x in labels))
ck("no pin row for an ISO spline - a row with no value is left out",
   not any("Pin diameter" in x for x in labels))
ui.tabs.setCurrentIndex(1)
top = ui.res_tree.topLevelItem(0)
labels = [top.child(i).text(0) for i in range(top.childCount())]
ck("the Calculation tab shows the method's rows",
   top.text(0) == "Results - Common Method"
   and any("Hub safety" in x for x in labels), labels)
ck("every value shown is one the engine computed",
   all(top.child(i).text(1) == "%.5g" % rows()[k]
       for i, k in enumerate(k for k, _l, _s, _u in I.COMMON_ROWS
                             if k in rows())))
reset(itype="ANSI B92.2M - 30 deg fillet root", Doi=0.0)
set_method(I.METHOD_ANSI)
ui.tabs.setCurrentIndex(1)
top = ui.res_tree.topLevelItem(0)
labels = [top.child(i).text(0) for i in range(top.childCount())]
ck("with no hub outside diameter there is no bursting row",
   not any("bursting" in x.lower() for x in labels)
   and any("bursting stresses are not worked out" in x for x in ui.msgs),
   labels)
ui.tabs.setCurrentIndex(0)
reset()
print("results              : the Design tab shows dimensions, the "
      "Calculation tab the method's own rows, every number the engine's, "
      "and an uncomputed row is left out")


# 13 ----------------------------------------------------------- the build
def _seg_radii(shape):
    out = []
    for x in shape.walk():
        if isinstance(x, Shape) and x.kind == "LineSegment":
            for v in x.cargs:
                if hasattr(v, "x"):
                    out.append(math.hypot(v.x, v.y))
    return out


reset()
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
del PART_LOG[:]
closed["n"] = 0
ui._ok()
built = sorted(o.Label for o in doc.objs if o.Label.endswith("GrooveTool"))
ck("OK builds a shaft groove tool and a hub groove tool",
   built == ["HubGrooveTool", "ShaftGrooveTool"], built)
g = I.geometry(ui.model)
shaft = [o for o in doc.objs if o.Label == "ShaftGrooveTool"][0].Shape
hub = [o for o in doc.objs if o.Label == "HubGrooveTool"][0].Shape
cyl = shaft.primitives("makeCylinder")
ck("the shaft tool is a blank a millimetre past the major diameter",
   len(cyl) == 1 and abs(cyl[0].cargs[0] - (0.5 * g["D_ee"] + 1.0)) < 1e-12
   and cyl[0].cargs[1] == 32.0, [c.cargs[:2] for c in cyl])
ck("with the spline cut out of it", shaft.kind == "cut")
rs = _seg_radii(shaft)
n_out = len(I.outline(g, "shaft"))
ck("the shaft prism is the engine's outline, edge for edge",
   len([x for x in shaft.walk() if isinstance(x, Shape)
        and x.kind == "LineSegment"]) == n_out, n_out)
ck("every shaft vertex between the minor and the major diameter",
   rs and min(rs) > 0.5 * g["D_ie"] - 1e-9
   and max(rs) < 0.5 * g["D_ee"] + 1e-9, (min(rs), max(rs)))
rh = _seg_radii(hub)
ck("every hub vertex between the hub's minor and major diameter",
   rh and min(rh) > 0.5 * g["D_ii"] - 1e-9
   and max(rh) < 0.5 * g["D_ei"] + 1e-9, (min(rh), max(rh)))
ck("no run-out without a radius",
   not [x for x in shaft.walk() if isinstance(x, Shape)
        and x.kind == "revolve"])
ck("the results sheet is written",
   any(o.Label == "InvoluteSplineConnection" for o in doc.objs),
   [o.Label for o in doc.objs])
ck("the panel says they are tools, not cuts",
   any("TOOL solids" in x for x in ui.msgs), ui.msgs)
ck("and that the involute is a polyline through the true curve",
   any("close approximation" in x for x in ui.msgs), ui.msgs)
ck("the panel closed itself", closed["n"] >= 1)

reset(cutter_r=20.0)
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
ui._ok()
shaft = [o for o in doc.objs if o.Label == "ShaftGrooveTool"][0].Shape
rev = [x for x in shaft.walk() if isinstance(x, Shape)
       and x.kind == "revolve"]
ck("with a radius the cutter's run-out is taken back out of the tool",
   len(rev) == 1 and shaft.kind == "cut",
   [x.kind for x in shaft.walk() if isinstance(x, Shape)][:6])
ck("and the panel says how long it runs out",
   any("cutter's own arc" in x for x in ui.msgs), ui.msgs)

reset()
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
for b in ui.ck_gen.values():
    b.setChecked(False)
ui._ok()
ck("nothing selected builds no solid",
   not [o for o in doc.objs if o.Label.endswith("GrooveTool")])
ck("and says the calculation stands on its own",
   any("stands on its own" in x for x in ui.msgs), ui.msgs)

reset(cutter_r=1.0)
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
ui._ok()
ck("a spline that cannot be made builds nothing",
   not [o for o in doc.objs if o.Label.endswith("GrooveTool")])
ck("and the reason is kept beside the sentence that points at it",
   any("cannot cut" in x for x in ui.msgs)
   and any("Nothing was built" in x for x in ui.msgs), ui.msgs)

reset(torque=2000.0, load=I.LOAD_TS_P)
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
ui._ok()
ck("a spline that fails its check is still built, and says so",
   [o for o in doc.objs if o.Label.endswith("GrooveTool")]
   and any("does NOT pass" in x for x in ui.msgs), ui.msgs)
reset()
print("build                : a blank cut by the engine's outline for the "
      "shaft, the hub outline as a prism, vertices on the right "
      "diameters, the run-out revolved out with a radius, nothing for "
      "nothing selected or an unmakeable spline, red but built for a "
      "failing one")


# 14 ------------------------------------- Select Existing and Reference 1
reset()
ui.cb_src.setCurrentIndex(1)
ck("Select Existing takes the cutter, references and generate box",
   not ui.sp_rad.isEnabled() and not ui.btn_sref2.isEnabled()
   and not ui.ck_gen["gen_shaft"].isEnabled()
   and not ui.ck_gen["gen_shaft"].isChecked()
   and ui.model["gen_shaft"] is False)
ui.cb_src.setCurrentIndex(0)
ck("Create New gives them back", ui.sp_rad.isEnabled())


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


reset()
FreeCADGui.Selection.getSelectionEx = lambda: [_Sel(30.0)]
ui._pick_shaft_face()
ck("a 60 mm face suggests a spline rather than taking one",
   ui.model["z"] == 22 and ui.btn_upd.isEnabled())
ck("and names it", any("press Update" in x for x in ui.msgs), ui.msgs)
ui._take_suggestion()
ck("Update takes it: the most module-2 teeth inside 60 mm",
   ui.model["z"] == 29 and I.geometry(ui.model)["D_ee"] <= 60.0,
   ui.model["z"])
ck("and goes dark again", not ui.btn_upd.isEnabled())
FreeCADGui.Selection.getSelectionEx = lambda: [_Sel(1.0)]
ui._pick_shaft_face()
ck("a face too small for any spline of this module suggests none",
   not ui.btn_upd.isEnabled()
   and any("fits it" in x for x in ui.msgs), ui.msgs)
FreeCADGui.Selection.getSelectionEx = lambda: []
ui._pick_shaft_face()
ck("with nothing selected the panel asks for a face",
   any("cylindrical face" in x for x in ui.msgs), ui.msgs)
reset()
print("references           : Select Existing takes the cutter and the "
      "generate box; a 60 mm face suggests 29 teeth of module 2 behind "
      "Update, which then goes dark")


# 15 -------------------------------------------------------------- hosts
t = task_cls()
ck("the Task panel host builds", t.form is not None)
ck("and carries its own buttons", t.getStandardButtons() == 0)
dd = dlg_cls()
ck("the floating dialog is named what the generator is named",
   dd.windowTitle() == "Involute Splines Component Generator",
   dd.windowTitle())
cmd = C.InvoluteSpline()
res = cmd.GetResources()
ck("the command is Involute Splines", res["MenuText"] == "Involute Splines")
ck("its icon file exists", os.path.exists(res["Pixmap"]) or
   os.path.exists(os.path.join(os.path.dirname(C.__file__), "icons",
                               "involute.svg")), res["Pixmap"])
print("hosts                : Task panel and floating dialog build; the "
      "dialog is %r" % dd.windowTitle())


# ---------------------------------------------------------------- verdict
ck("no error was reported", not _errs, _errs)
ck("nothing threw inside a paintEvent", not _painterrs, _painterrs)

if FAIL:
    print("\nFAILURES")
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("\nall involute spline panel checks passed")
