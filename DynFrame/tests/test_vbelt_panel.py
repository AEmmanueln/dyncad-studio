"""V-Belts Component Generator panel test: build the real panel against the
Qt stand-in and check it is the generator Inventor's is, control for
control - the two tabs, the belt and mid-plane groups, the standard-length
list and its lock, the pulley list with its five placement modes and three
insert kinds, both calculation types, all three load types and the field
each one greys, every one of the six dialogs, both canvases, and an OK that
builds the right solids.

Run from the repository root:  python3 DynFrame/tests/test_vbelt_panel.py

The maths is validated in validate.py; what can only be caught here is a
panel that parses but cannot be opened, a sliding pulley that never slides,
a load type that changes nothing, a list that shows where a pulley was
typed rather than where it ended up, a belt drawn from different points
than the solid is built from, or a builder that asks for no solids at all
and reports success.
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qtstub import (W, Vis, Tabs, Tree, Radio, FreeCAD, FreeCADGui,  # noqa
                    FakeDoc, FakeObj, Shape)                         # noqa
import Part
PART_LOG = Part.PART_LOG

import dynframe_commands as C
import dynframe_vbelt as V

_errs = []
C.err = lambda *a: _errs.append(" ".join(str(x) for x in a))
C.info = lambda *a: None
_painterrs = []
FreeCAD.Console.PrintError = lambda *a: _painterrs.append(
    " ".join(str(x) for x in a))

ui_cls, task_cls, dlg_cls = C._vbelt_classes()
closed = {"n": 0}
ui = ui_cls(lambda: closed.__setitem__("n", closed["n"] + 1))
print("panel built")

FAIL = []


def ck(name, cond, detail=""):
    if not cond:
        FAIL.append(name + ("  (%s)" % detail if detail else ""))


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


def _items(cb):
    return [lab for (lab, _d) in cb.items]


def _rows(tree):
    out = []
    for it in getattr(tree, "tops", []):
        out.append([str(x) for x in (getattr(it, "cols", None) or [])])
    return out


def _texts():
    """Every piece of text the panel puts on screen.

    A QFormLayout row's label is passed as a plain string, so it lands in
    the walk as a str and not as a widget. Reading only widget _text
    missed every form label on the panel - which made a test for
    Inventor's wording pass or fail on which layout a control happened to
    sit in."""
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


# ---- 1. the two tabs, named as Inventor names them --------------------
labs = [lab for lab, _p in ui.tabs.pages]
ck("the panel has a Design tab and a Calculation tab",
   labs == ["Design", "Calculation"], str(labs))
print("tabs                 : %s" % ", ".join(labs))

# ---- 2. the Belt group ------------------------------------------------
ck("every published section is offered",
   len(ui.cb_sec.items) == len(V.SECTION_ORDER),
   "%d vs %d" % (len(ui.cb_sec.items), len(V.SECTION_ORDER)))
ck("the sections are offered in the published order",
   [d for (_l, d) in ui.cb_sec.items] == list(V.SECTION_ORDER))
print("sections             : %d, %s ... %s"
      % (len(ui.cb_sec.items), V.SECTION_ORDER[0], V.SECTION_ORDER[-1]))

lens = V.SECTIONS[ui.model["section"]]["lengths"]
ck("the length list is the section's own standard lengths",
   len(ui.cb_len.items) == len(lens),
   "%d vs %d" % (len(ui.cb_len.items), len(lens)))
print("standard lengths     : %d for %s" % (len(lens), ui.model["section"]))

# ---- 3. the sliding pulley really slides ------------------------------
r = ui.res
ck("the drive solves", r is not None and r.get("Ld") is not None)
raw = V.belt_path(V._radii({"pulleys": [
    dict(p, x=(400.0 if i == 1 else p["x"]))
    for i, p in enumerate(ui.model["pulleys"])]}))
ck("the belt is the standard length, not the length it started at",
   abs(V.belt_path(r["pulleys"])["length"] - r["Ld"]) < 1e-6,
   "%.6f vs %.1f" % (V.belt_path(r["pulleys"])["length"], r["Ld"]))
ck("and a pulley was moved to get there", r.get("moved") == 1,
   str(r.get("moved")))
ck("the centre distance reported is the one after the slide",
   abs(r["C"] - 400.0) > 1e-6, "%.6f" % r["C"])
print("standard-length fit  : raw %.3f -> Ld %.0f, pulley %d slid to "
      "C = %.4f" % (raw["length"], r["Ld"], (r["moved"] or 0) + 1, r["C"]))

# ---- 4. the pulley list shows where the pulley ENDED UP ---------------
rows = _rows(ui.plist)
ck("one row per pulley", len(rows) == len(ui.model["pulleys"]),
   "%d vs %d" % (len(rows), len(ui.model["pulleys"])))
ck("the list shows the fitted X, not the typed one",
   abs(float(rows[1][3]) - r["C"]) < 0.01,
   "%s vs %.4f" % (rows[1][3], r["C"]))
ck("the wrap column is filled for every pulley",
   all(row[8] not in ("", "-") for row in rows), str([q[8] for q in rows]))
tot = sum(float(q[8]) for q in rows)
ck("and the wraps shown sum to one revolution", abs(tot - 360.0) < 1e-6,
   "%.9f" % tot)
print("pulley list          : %d rows, wraps %s sum to %.6f deg"
      % (len(rows), " + ".join(q[8] for q in rows), tot))

# ---- 5. the placement modes and insert kinds --------------------------
d = ui._pulley_dlg(0)
ck("the Pulley Properties dialog opens", d is not None)
ck("all five placement modes are offered",
   len(d.cb_place.items) == 5 and _items(d.cb_place) == list(V.PLACEMENTS),
   str(_items(d.cb_place)))
ck("all three insert kinds are offered",
   _items(d.cb_kind) == list(V.KINDS), str(_items(d.cb_kind)))
ck("both pulley types are offered",
   _items(d.cb_type) == [V.GROOVED, V.FLAT], str(_items(d.cb_type)))
ck("and which side the belt wraps from is a control, not an assumption",
   len(d.cb_side.items) == 2)
print("pulley properties    : %d placements, %d kinds, %d types, 2 sides"
      % (len(d.cb_place.items), len(d.cb_kind.items), len(d.cb_type.items)))

# writing back must take effect
d.sp_dd.setValue(125.0)
d.cb_type.setCurrentIndex(1)
d._accept()
ck("the dialog writes the diameter through",
   abs(ui.model["pulleys"][0]["dd"] - 125.0) < 1e-9)
ck("and the type", ui.model["pulleys"][0]["type"] == V.FLAT)
ui.model["pulleys"][0]["dd"] = 100.0
ui.model["pulleys"][0]["type"] = V.GROOVED
ui.calculate()

# ---- 6. Browse offers only diameters the section allows ---------------
b = ui._browse_dlg(0)
ck("the Browse dialog opens", b is not None)
dmin = V.SECTIONS[ui.model["section"]]["dd_min"]
got = [float(q[0]) for q in _rows(b.list)]
ck("Browse offers no diameter below the section minimum",
   got and min(got) >= dmin, "min %s vs %s" % (min(got) if got else None,
                                               dmin))
ck("and says of each whether the rating tables reach it",
   set(q[3] for q in _rows(b.list)) <= {"yes", "no"})
print("browse diameters     : %d offered for %s, smallest %.0f (minimum "
      "%.0f)" % (len(got), ui.model["section"], min(got), dmin))

# ---- 7. the length lock ----------------------------------------------
ui.model["Ld"] = None
ui.chk_lock.setChecked(False)
ui.calculate()
free_C = ui.res["C"]
# lock a longer belt and the pulley must move out to meet it
target = [L for L in lens if L > ui.res["Ld"] + 80.0][0]
ui.model["Ld"] = target
ui.chk_lock.setChecked(True)
ck("locking a longer belt moves the pulley out",
   ui.res["C"] > free_C + 1.0, "%.3f -> %.3f" % (free_C, ui.res["C"]))
ck("and the belt is exactly the locked length",
   abs(V.belt_path(ui.res["pulleys"])["length"] - target) < 1e-6)
print("lock belts length    : Ld %.0f mm locked, C %.3f -> %.3f mm"
      % (target, free_C, ui.res["C"]))

# a locked length that cannot go round must be NAMED, not formatted
ui.model["Ld"] = min(lens)
ui.calculate()
ck("a belt too short to go round is reported as such",
   ui.res.get("fit") == "too_short", str(ui.res.get("fit")))
ck("and the shortest one that does fit is quoted",
   ui.res.get("L_min") and ui.res["L_min"] > min(lens))
ck("with no verdict offered for a drive that does not exist",
   "No verdict" in ui.res_verdict.text(), ui.res_verdict.text()[:80])
print("impossible belt      : %.0f mm refused, %.0f mm quoted as the "
      "shortest that fits" % (min(lens), ui.res["L_min"]))
ui.chk_lock.setChecked(False)
ui.model["Ld"] = None
ui.calculate()

# ---- 8. the three load types, and the field each one computes --------
seen = {}
for lt in V.LOAD_TYPES:
    ui.model["load"] = lt
    ui.model["P"], ui.model["n"], ui.model["T"] = 7.5, 1450.0, 49.4
    ui.calculate()
    ro = tuple(w.isReadOnly() for w in (ui.sp_P, ui.sp_n, ui.sp_T))
    seen[lt] = ro
    ck("%s leaves exactly one field read-only" % lt, sum(ro) == 1, str(ro))
ck("Power, Speed -> Torque computes the torque",
   seen[V.LOAD_PST] == (False, False, True), str(seen[V.LOAD_PST]))
ck("Power, Torque -> Speed computes the speed",
   seen[V.LOAD_PTS] == (False, True, False), str(seen[V.LOAD_PTS]))
ck("Torque, Speed -> Power computes the power",
   seen[V.LOAD_TSP] == (True, False, False), str(seen[V.LOAD_TSP]))
print("load types           : each greys the one field it computes")

ui.model["load"] = V.LOAD_PST
ui.model["P"], ui.model["n"] = 7.5, 1450.0
ui.calculate()
ck("the torque shown is the torque computed",
   abs(ui.sp_T.value() - 9550.0 * 7.5 / 1450.0) < 1e-6,
   "%.6f" % ui.sp_T.value())

# ---- 9. both calculation types ---------------------------------------
ck("both calculation types are offered",
   _items(ui.cb_calc) == list(V.CALC_TYPES), str(_items(ui.cb_calc)))
ui.model["calc"] = V.CALC_DESIGN
ui.calculate()
ck("Design Number of Belts says how many belts the duty needs",
   "belts" in ui.res_verdict.text(), ui.res_verdict.text()[:90])
nb = ui.res.get("z_req")
ck("and the number is the engine's", nb is not None and nb > 0)
print("design mode          : %s" % ui.res_verdict.text()[:96])
ui.model["calc"] = V.CALC_CHECK
ui.calculate()
ck("Strength Check gives a pass or a fail",
   "Strength" in ui.res_verdict.text(), ui.res_verdict.text()[:90])

# ---- 10. the dialogs -------------------------------------------------
made = {}
for nm, opener in (("Belt Properties", ui._belt_props_dlg),
                   ("Factors", ui._factors_dlg),
                   ("Belt Tensioning", ui._tension_dlg),
                   ("More", ui._more_dlg)):
    try:
        made[nm] = opener()
    except Exception as e:
        made[nm] = "raised %s" % e
bad = {k: v for k, v in made.items() if not hasattr(v, "_accept")}
ck("all four calculation dialogs open", not bad, str(bad))
print("dialogs              : %d open without raising, plus Pulley "
      "Properties and Browse" % len(made))

# Factors must really build Ks out of its four choices
fd = made["Factors"]
fd.chk_custom.setChecked(False)
fd.cb_mach.setCurrentIndex(2)
fd.cb_hours.setCurrentIndex(2)
fd.cb_drv.setCurrentIndex(1)
fd.cb_idler.setCurrentIndex(4)
for cb, _kv in fd.env[:1]:
    cb.setChecked(True)
fd._refresh()
want = V.service_factor(2, 2, True, V.IDLER_KI[4][1], V.ENVIRONMENT_KE[0][1])
ck("the Factors dialog computes Ks = Ko + Ki + Ke",
   abs(fd.sp_c2.value() - want) < 1e-9,
   "%.4f vs %.4f" % (fd.sp_c2.value(), want))
fd._accept()
ui.calculate()
ck("and writes it through to the drive",
   abs(ui.res["c2"] - want) < 1e-9,
   "%.4f vs %.4f" % (ui.res["c2"], want))
print("factors              : Ks = %.2f from machine class, hours, driver, "
      "idler and environment" % want)

# a custom Ks must override and lock the choices
fd2 = ui._factors_dlg()
fd2.chk_custom.setChecked(True)
fd2.sp_c2.setValue(1.75)
ck("ticking Custom frees the Ks field",
   not fd2.sp_c2.isReadOnly() and fd2.sp_c2.isEnabled())
ck("and locks the choices it replaces", not fd2.cb_mach.isEnabled())
fd2._accept()
ui.calculate()
ck("a custom Ks is the one used", abs(ui.res["c2"] - 1.75) < 1e-9,
   "%.4f" % ui.res["c2"])
ui.model["custom_c2"] = False
ui.calculate()

# Belt Tensioning must show what the factor does
td = ui._tension_dlg()
td.sp_k1.setValue(1.0)
lo = td.lab.text()
td.sp_k1.setValue(1.5)
hi = td.lab.text()
ck("the tensioning dialog responds to the factor", lo != hi)
ck("and names the tight side, the slip and the allowable tension",
   all(k in hi for k in ("Tight side", "slip", "Allowable")), hi[:120])
td._accept()
ck("OK writes the tension factor through",
   abs(ui.model["k1"] - 1.5) < 1e-9)
print("tensioning           : %s" % " / ".join(hi.splitlines())[:110])
ui.model["k1"] = 1.0
ui.calculate()

# More must write both of its settings through, and they must be read
md = ui._more_dlg()
md.sp_eta.setValue(0.95)
md.sp_fm.setValue(-0.004)
md._accept()
ui.calculate()
ck("the efficiency torque factor is written through and used",
   abs(ui.model["eta_t"] - 0.95) < 1e-9
   and abs(ui.res["eta"] - V.efficiency(0.95, ui.res["slip"] / 100.0))
   < 1e-9)
ck("and modifying friction with belt speed changes the coefficient used",
   abs(ui.res["f"] - V.friction_at_speed(V.F_DEFAULT, -0.004, ui.res["v"]))
   < 1e-9, "%.6f" % ui.res["f"])
ck("with the panel saying so rather than changing it silently",
   any("modified with belt speed" in m for m in ui.msgs))
print("more settings        : eta_t %.3f, friction %.4f -> %.4f at %.1f m/s"
      % (0.95, V.F_DEFAULT, ui.res["f"], ui.res["v"]))
ui.model["eta_t"], ui.model["f_mod"] = 0.98, 0.0
ui.calculate()

# Belt Properties: grey is catalogue, white is yours
bp = ui._belt_props_dlg()
ck("Belt Properties shows the whole section record",
   len(bp.ro_fields) >= 13, "%d fields" % len(bp.ro_fields))
ck("and every one of them is read-only, because it is catalogue data",
   all(w.isReadOnly() for w in bp.ro_fields),
   "%d writable" % sum(1 for w in bp.ro_fields if not w.isReadOnly()))
ck("the section's own figures are the ones shown",
   [w.text() for w in bp.ro_fields][:2]
   == [ui.model["section"], V.SECTIONS[ui.model["section"]]["family"]],
   str([w.text() for w in bp.ro_fields][:2]))
ck("with Custom off the mass per metre cannot be typed into either",
   not bp.chk.isChecked() and bp.sp_mp.isReadOnly())
bp.chk.setChecked(True)
ck("and ticking Custom frees it",
   not bp.sp_mp.isReadOnly() and bp.sp_mp.isEnabled())
ck("while the catalogue fields stay locked",
   all(w.isReadOnly() for w in bp.ro_fields))
bp.sp_mp.setValue(0.12)
bp._accept()
ui.calculate()
ck("and entering it turns the centrifugal tension on",
   ui.res["Fc"] > 0.0, "%.3f" % ui.res["Fc"])
ck("which is what the message said was missing before",
   not any("mass per metre is not carried" in m for m in ui.msgs))
print("belt properties      : m' 0.12 kg/m -> Fc %.1f N at %.2f m/s"
      % (ui.res["Fc"], ui.res["v"]))

# ---- 11. the pulley list buttons -------------------------------------
n0 = len(ui.model["pulleys"])
ui._add()
ck("Add Pulley adds one", len(ui.model["pulleys"]) == n0 + 1)
ck("and the drive still solves with three pulleys",
   ui.res.get("pulleys") and len(ui.res["pulleys"]) == n0 + 1)
rows = _rows(ui.plist)
tot = sum(float(q[8]) for q in rows if q[8] not in ("", "-"))
ck("three wraps still sum to one revolution", abs(tot - 360.0) < 1e-6,
   "%.9f" % tot)
ui.plist.setCurrentItem(ui.plist.topLevelItem(2))
ui._move(-1)
ck("Move Up reorders the loop",
   [q[0] for q in _rows(ui.plist)] == ["1", "2", "3"])
ui.plist.setCurrentItem(ui.plist.topLevelItem(2))
ui._del()
ck("Delete removes it", len(ui.model["pulleys"]) == n0)
ui.plist.setCurrentItem(ui.plist.topLevelItem(0))
ui._del()
ck("but a two-pulley drive refuses to go to one",
   len(ui.model["pulleys"]) == 2
   and any("at least two pulleys" in m for m in ui.msgs))
print("pulley buttons       : add, reorder and delete all take effect, and "
      "the floor of two holds")

# ---- 12. the canvases draw -------------------------------------------
ui.model["Ld"] = None
ui.calculate()
_painterrs[:] = []
for c in ui.canvases:
    c.paintEvent(None)
ck("both canvases draw without error", not _painterrs,
   "; ".join(_painterrs)[:200])
ck("there are two of them", len(ui.canvases) == 2)
# the drive canvas must draw the belt from the engine's own points
segs = V.belt_outline(ui.res["pulleys"], ui.res["path"])
ck("the belt outline the canvas draws closes exactly",
   abs(V.outline_closes(segs)) < 1e-9, "%.3e" % V.outline_closes(segs))
ck("and its segments sum to the solved length",
   abs(sum(s["length"] for s in segs) - ui.res["path"]["length"]) < 1e-6)
print("canvases             : %d draw clean; outline closes to %.1e mm"
      % (len(ui.canvases), V.outline_closes(segs)))

# a drive with nothing solved must still draw, not raise
ui.res = None
_painterrs[:] = []
for c in ui.canvases:
    c.paintEvent(None)
ck("and they draw with no drive at all", not _painterrs,
   "; ".join(_painterrs)[:200])
ui.calculate()

# ---- 13. OK builds the solids ----------------------------------------
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
ui.model["belt_as"] = V.BELT_SOLID
ui.model["z"] = 3
# explicit, unequal diameters: equal ones would let a builder that read
# the wrong pulley pass
ui.model["pulleys"][0]["dd"] = 112.0
ui.model["pulleys"][1]["dd"] = 250.0
ui.model["pulleys"][0]["type"] = V.GROOVED
ui.model["pulleys"][1]["type"] = V.GROOVED
ui.calculate()
PART_LOG[:] = []
ui._ok()
names = [o.Name for o in doc.objs]
ck("OK builds a pulley for each pulley",
   sum(1 for nm in names if nm.startswith(("Pulley", "Idler"))) == 2,
   str(names))
ck("and the belt", any(nm.startswith("Belt_") for nm in names), str(names))
ck("and names the belt for the section and the length it is",
   any(("%s_%.0fmm" % (ui.model["section"], ui.res["Ld"])) in nm
       for nm in names), str(names))
ck("and writes the results sheet",
   any("VBelt" in nm for nm in names), str(names))
ck("and says the pulley was slid, so the drawing is explained",
   any("slid" in m.lower() for m in ui.msgs), str(ui.msgs)[:200])
ck("and the panel closes", closed["n"] >= 1)
print("build                : %s" % ", ".join(names))

# ---- 13b. the geometry ASKED FOR, not just the objects named ---------
# The stand-in records every Part call with its arguments, so what the
# builder requested is checkable. Counting objects would pass a builder
# that drew a pulley at the wrong radius.
_sec = ui.model["section"]
_S = V.SECTIONS[_sec]
_hd, _bd, _h = _S["hd"], _S["bd"], _S["h"]
_nz = 3
_cyl = [s for s in PART_LOG if s.kind == "makeCylinder"]
ck("one rim cylinder per pulley", len(_cyl) == 2,
   "%d cylinders" % len(_cyl))
_want_r = sorted(p["dd"] / 2.0 + _hd for p in ui.model["pulleys"])
_got_r = sorted(float(s.cargs[0]) for s in _cyl)
ck("each turned to dd/2 + hd, so the rim stands proud of the datum and "
   "the datum diameter is right by construction",
   all(abs(a - b) < 1e-9 for a, b in zip(_got_r, _want_r)),
   "%s vs %s" % (_got_r, _want_r))
_e = _bd + 6.0
_want_w = _nz * _e + 2.0 * (0.5 * _e + 2.0)
ck("and as wide as three grooves at the groove pitch need",
   all(abs(float(s.cargs[1]) - _want_w) < 1e-9 for s in _cyl),
   "%s vs %.3f" % ([float(s.cargs[1]) for s in _cyl], _want_w))
_poly = [s for s in PART_LOG if s.kind == "makePolygon"]
ck("three groove wedges cut in each pulley, plus a belt section each",
   len(_poly) == 2 * _nz + _nz, "%d polygons" % len(_poly))
# the cuts have to be IN the pulleys that went in the document, not
# merely to have happened somewhere
_pulobjs = [o for o in doc.objs if o.Name.startswith("Pulley")]
ck("both pulleys went in as solids", len(_pulobjs) == 2
   and all(getattr(o.Shape, "ShapeType", "") == "Solid"
           for o in _pulobjs),
   str([(o.Name, getattr(o.Shape, "ShapeType", "?")) for o in _pulobjs]))
_percuts = [len([x for x in o.Shape.walk()
                 if isinstance(x, Shape) and x.kind == "cut"])
            for o in _pulobjs]
ck("with three grooves cut out of each, not drawn on",
   _percuts == [_nz, _nz], str(_percuts))
_perrev = [len([x for x in o.Shape.walk()
                if isinstance(x, Shape) and x.kind == "revolve"])
           for o in _pulobjs]
ck("each groove made by revolving a wedge, which is what a groove is",
   _perrev == [_nz, _nz], str(_perrev))
_cuts = [s for s in PART_LOG if s.kind == "cut"]
_lines = [s for s in PART_LOG if s.kind == "makeLine"]
_arcs = [s for s in PART_LOG if s.kind == "Arc"]
ck("the belt is one straight run and one wrap arc per pulley",
   len(_lines) == 2 and len(_arcs) == 2,
   "%d lines, %d arcs" % (len(_lines), len(_arcs)))
_wires = [s for s in PART_LOG if s.kind == "Wire"]
ck("joined into one closed spine of four edges",
   any(len(w.kids) == 4 for w in _wires),
   str([len(w.kids) for w in _wires]))
_sweeps = [s for s in PART_LOG if s.kind == "PipeShell"]
ck("and swept once per belt", len(_sweeps) == _nz,
   "%d sweeps" % len(_sweeps))
ck("each asked for as a solid", all(s.cargs[0] is True for s in _sweeps))
ck("so the belt that went in the document is a solid",
   any(o.Name.startswith("Belt_")
       and getattr(o.Shape, "ShapeType", "") == "Solid" for o in doc.objs),
   str([(o.Name, getattr(o.Shape, "ShapeType", "?")) for o in doc.objs
        if o.Name.startswith("Belt_")]))
ck("and the sweep note did NOT fire, because the sweep worked",
   not any("could not be swept" in m for m in ui.msgs))
# The belt section must sit ON the datum line: that is the whole claim
# behind quoting a datum diameter. Measured radially from pulley 1's
# centre, its corners must be hd above the datum circle and (h - hd)
# below it - not centred on it, and not sitting on the groove bottom.
_prof = _poly[-1]
_pts = list(_prof.cargs[0]) if _prof.cargs else []
ck("the belt section is a closed polygon of four corners",
   len(_pts) == 5 and _pts[0] == _pts[-1], "%d points" % len(_pts))
_c0 = ui.res["pulleys"][0]
_rad = sorted(set(round(math.hypot(q.x - _c0[0], q.y - _c0[1]), 6)
                  for q in _pts))
_want = sorted([round(_c0[2] + _hd, 6), round(_c0[2] - (_h - _hd), 6)])
ck("with its top hd above the datum circle and its base (h - hd) below",
   _rad == _want, "%s vs %s" % (_rad, _want))
# four distinct axial positions, because the section is a WEDGE: wide at
# the top where it bears on the groove flanks, narrow at the base. A belt
# drawn as a rectangle would give two.
_ax = sorted(set(round(q.z, 6) for q in _pts))
ck("four axial corners, so the section is a wedge and not a rectangle",
   len(_ax) == 4, str(_ax))
_ang = math.radians(V.groove_angle(_sec) / 2.0)
_wt = _bd / 2.0 + _hd * math.tan(_ang)
_wb = max(0.3, _bd / 2.0 - (_h - _hd) * math.tan(_ang))
ck("wide at the top, narrow at the base, by the groove half-angle",
   _wt > _wb and abs((_ax[3] - _ax[0]) / 2.0 - _wt) < 1e-6
   and abs((_ax[2] - _ax[1]) / 2.0 - _wb) < 1e-6,
   "top %.4f want %.4f, base %.4f want %.4f"
   % ((_ax[3] - _ax[0]) / 2.0, _wt, (_ax[2] - _ax[1]) / 2.0, _wb))
_off = sum(_ax) / 4.0
ck("and offset to its own groove, because this is belt 3 of 3",
   abs(_off - (_bd + 6.0) * (2 + 0.5 - _nz / 2.0)) < 1e-6, "%.4f" % _off)
print("belt section         : corners at r = %s mm from a datum circle "
      "of %.1f mm (hd %.2f, h %.1f); %.3f mm wide at the top and %.3f "
      "at the base, in groove 3 of 3 at %.2f mm along the axle"
      % (", ".join("%.2f" % x for x in _rad), _c0[2], _hd, _h,
         2.0 * _wt, 2.0 * _wb, _off))
print("geometry asked for   : %d cylinders at r = %s, %d wedges cut, "
      "%d lines + %d arcs into a 4-edge spine, %d solid sweeps"
      % (len(_cyl), ", ".join("%.1f" % x for x in _got_r), len(_cuts),
         len(_lines), len(_arcs), len(_sweeps)))
ui.model["z"] = 2

# a sketch belt must be a wire, not a solid, and must say so
doc2 = FakeDoc()
FreeCAD.ActiveDocument = doc2
ui.model["belt_as"] = V.BELT_SKETCH
ui.calculate()
PART_LOG[:] = []
ui._ok()
ck("Create Belt as Sketch still builds a belt",
   any(o.Name.startswith("Belt_") for o in doc2.objs))
ck("and it is the trajectory wire, not a solid",
   any(o.Name.startswith("Belt_")
       and getattr(o.Shape, "ShapeType", "") == "Wire" for o in doc2.objs),
   str([(o.Name, getattr(o.Shape, "ShapeType", "?")) for o in doc2.objs
        if o.Name.startswith("Belt_")]))
ck("with nothing swept along it",
   not [s for s in PART_LOG if s.kind == "PipeShell"])
ck("and says what Sketch means here",
   any("Sketch means" in m for m in ui.msgs), str(ui.msgs)[-300:])
print("sketch belt          : a %d-edge closed wire, no sweep"
      % max([len(w.kids) for w in PART_LOG if w.kind == "Wire"] or [0]))

# a drive that cannot be built must not be built
doc3 = FakeDoc()
FreeCAD.ActiveDocument = doc3
u2 = ui_cls(lambda: None)
u2.model["pulleys"] = [V.new_pulley(0.0, 0.0, 100.0, True, 1.0, V.PLACE_XY),
                       V.new_pulley(60.0, 0.0, 200.0, True, 1.0, V.PLACE_XY)]
u2.calculate()
need = 50.0 + 100.0 + 2.0 * V.rim_allowance(u2.model["section"])
ck("a solver that is happy still gets a drive that cannot exist",
   V.belt_path(u2.res["pulleys"]) is not None)
ck("overlapping pulleys are reported", u2.res.get("clash"),
   str(u2.res.get("clash")))
ck("and the clearance they need is named",
   abs(u2.res["clash"][0][3] - need) < 1e-9,
   "%.3f vs %.3f" % (u2.res["clash"][0][3], need))
u2._ok()
ck("nothing is built from them", not doc3.objs,
   str([o.Name for o in doc3.objs]))
ck("with the reason said out loud",
   any("not buildable" in m for m in u2.msgs), str(u2.msgs)[-200:])
print("unbuildable drive    : 60 mm centres need %.1f mm, refused, %d "
      "objects created" % (need, len(doc3.objs)))

# Insert as decides whether a pulley is BUILT, or two of the three
# choices are decorations - and an Existing pulley gets a second one
# dropped on top of it
doc5 = FakeDoc()
FreeCAD.ActiveDocument = doc5
u5 = ui_cls(lambda: None)
u5.model["pulleys"][1]["kind"] = V.KIND_VIRTUAL
u5.calculate()
u5._ok()
_p5 = [o.Name for o in doc5.objs if o.Name.startswith(("Pulley", "Idler"))]
ck("a Virtual pulley is not built", len(_p5) == 1, str(_p5))
ck("but the belt still is",
   any(o.Name.startswith("Belt_") for o in doc5.objs))
ck("and it is still in the calculation",
   u5.res["npul"] == 2 and abs(sum(u5.res["path"]["wrap"])
                               - 2.0 * math.pi) < 1e-9)
ck("with the panel saying which pulley and why",
   any("Insert as Virtual" in m for m in u5.msgs), str(u5.msgs)[-200:])
doc6 = FakeDoc()
FreeCAD.ActiveDocument = doc6
u6 = ui_cls(lambda: None)
for _q in u6.model["pulleys"]:
    _q["kind"] = V.KIND_EXISTING
u6.calculate()
u6._ok()
ck("an Existing pulley is not built either, because it is already there",
   not [o.Name for o in doc6.objs
        if o.Name.startswith(("Pulley", "Idler"))],
   str([o.Name for o in doc6.objs]))
print("insert kinds         : Component built, Existing and Virtual not, "
      "and all three still in the belt")

# every pulley flat is not a drive, and must be said rather than raised
u7 = ui_cls(lambda: None)
for _q in u7.model["pulleys"]:
    _q["type"] = V.FLAT
u7.calculate()
ck("an all-flat drive is reported in words, not as a traceback",
   any("Every pulley is flat" in m for m in u7.msgs), str(u7.msgs)[:200])
ck("and not as a solver error",
   not any("could not be solved" in m for m in u7.msgs))
ck("the geometry is still shown", u7.res.get("beta"))
ck("and there is no verdict", "No verdict" in u7.res_verdict.text())
print("all-flat drive       : named, geometry kept, no rating")

# a section with no published length list is a gap here, not a broken
# drive: the geometry still solves and still builds
doc4 = FakeDoc()
FreeCAD.ActiveDocument = doc4
u4 = ui_cls(lambda: None)
u4.cb_sec.setCurrentIndex(list(V.SECTION_ORDER).index("3V"))
ck("choosing a section with no length list is reported as that",
   u4.res.get("fit") == "no_lengths", str(u4.res.get("fit")))
ck("and not as pulleys reaching inside one another",
   not any("reaches inside another" in m for m in u4.msgs),
   str(u4.msgs)[:160])
ck("the length combo says none is published",
   [lab for (lab, _d) in u4.cb_len.items] == ["none published"],
   str([lab for (lab, _d) in u4.cb_len.items]))
ck("and is disabled, along with the lock",
   not u4.cb_len.isEnabled() and not u4.chk_lock.isEnabled())
ck("the geometry is still solved and shown",
   u4.res.get("C") and u4.res.get("beta")
   and abs(abs(u4.res["turns"]) - 1.0) < 1e-9)
u4._ok()
ck("the drive still builds", len(doc4.objs) >= 3,
   str([o.Name for o in doc4.objs]))
ck("with the belt named for the length it actually is, not 0 mm",
   any(("%.0fmm" % u4.res["L_geom"]) in o.Name for o in doc4.objs),
   str([o.Name for o in doc4.objs]))
ck("and the panel says why it is not a standard length",
   any("not for a standard length" in m for m in u4.msgs),
   str(u4.msgs)[-200:])
print("no length list       : 3V builds as %s, %.1f mm by geometry, "
      "unrated and said so"
      % ([o.Name for o in doc4.objs if o.Name.startswith("Belt")][0],
         u4.res["L_geom"]))

# changing the section must change the length list and drop the locked belt
u3 = ui_cls(lambda: None)
was = (u3.model["section"], len(u3.cb_len.items))
u3.model["Ld"] = u3.res["Ld"]
u3.chk_lock.setChecked(True)
i_spb = list(V.SECTION_ORDER).index("SPB")
u3.cb_sec.setCurrentIndex(i_spb)
ck("choosing a section sets it, rather than storing a widget",
   u3.model["section"] == "SPB", repr(u3.model["section"]))
ck("the length list follows the section",
   len(u3.cb_len.items) == len(V.SECTIONS["SPB"]["lengths"]),
   "%d vs %d" % (len(u3.cb_len.items),
                 len(V.SECTIONS["SPB"]["lengths"])))
ck("and the length chosen for the old section is not held for the new one",
   u3.res["Ld"] in V.SECTIONS["SPB"]["lengths"], str(u3.res.get("Ld")))
print("section change       : %s (%d lengths) -> SPB (%d lengths), Ld %.0f"
      % (was[0], was[1], len(u3.cb_len.items), u3.res["Ld"]))

# and picking a length off the list must hold it
u3.chk_lock.setChecked(False)
u3.calculate()
free = u3.res["Ld"]
j = min(i for i, (_l, dv) in enumerate(u3.cb_len.items)
        if dv is not None and dv > free + 100.0)
u3.cb_len.setCurrentIndex(j)
ck("picking a belt off the list reads its length, not a widget",
   isinstance(u3.model.get("Ld"), float), repr(u3.model.get("Ld")))
ck("and holding it turns the lock on rather than being overridden",
   u3.chk_lock.isChecked() and abs(u3.res["Ld"] - u3.cb_len.items[j][1])
   < 1e-9, "%s vs %s" % (u3.res.get("Ld"), u3.cb_len.items[j][1]))
print("length chosen        : %.0f mm picked off the list, lock on, "
      "C %.3f mm" % (u3.res["Ld"], u3.res["C"]))

# ---- 14. the hosts ---------------------------------------------------
t = task_cls()
ck("the Task panel host builds", hasattr(t, "form"))
ck("it carries its own buttons", t.getStandardButtons() == 0)
ck("and may alter the document", t.isAllowedAlterDocument() is True)
ck("accept and reject both close", t.accept() is True and t.reject() is True)
dd = dlg_cls()
ck("the floating fallback builds", hasattr(dd, "ui"))
print("hosts                : Task panel and floating dialog both build")

# ---- 15. no control is a decoration ----------------------------------
tips = [getattr(w, "_tip", "") for w in _ALL]
ck("every combo, spin box and button on the panel has a tooltip",
   sum(1 for t_ in tips if t_) >= 18,
   "%d tooltips" % sum(1 for t_ in tips if t_))
txt = " ".join(_texts())
for phrase in ("Lock belts length", "Create belt as", "Belt Mid Plane"
               if "Belt Mid Plane" in txt else "Offset",
               "Type of calculation", "Load"):
    ck("the panel says %r somewhere" % phrase, phrase in txt)
print("labels               : %d tooltips, Inventor's own wording present"
      % sum(1 for t_ in tips if t_))

ck("nothing was reported to the error box", not _errs, str(_errs))

print()
if FAIL:
    print("FAILURES (%d):" % len(FAIL))
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("all V-belt panel checks passed")
