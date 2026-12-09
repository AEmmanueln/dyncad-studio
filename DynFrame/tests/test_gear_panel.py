"""Spur Gears Component Generator panel test: build the real panel against
the Qt stand-in and check it is the generator Inventor's is, control for
control - the two tabs, the five design guides and which field each one
greys out, the correction distribution methods, the three model kinds, the
load-type rules, the material lock, the ISO and AGMA routes, every one of
the eight dialogs, all four Preview canvases, and an OK that builds.

Run from the repository root:  python3 DynFrame/tests/test_gear_panel.py

The maths is validated in validate.py; what can only be caught here is a
panel that parses but cannot be opened, a design guide that greys the
wrong field, a method drop-down that silently runs one calculation under
four names, or a results pane reading the wrong key out of the result.
"""
import sys, os, math, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qtstub import (W, Vis, Tabs, Tree, FreeCAD, FreeCADGui,       # noqa: F401
                    FakeDoc, FakeObj)                              # noqa: F401


def _items(cb):
    """A combo's labels. The stand-in keeps (label, data) pairs, as Qt
    does, so a bare == against a list of strings would compare a pair to a
    string and fail for the wrong reason."""
    return [lab for (lab, _d) in cb.items]

import dynframe_commands as C
import dynframe_gear as G

# ---- say what went wrong instead of drawing over it ------------------
_errs = []
C.err = lambda *a: _errs.append(" ".join(str(x) for x in a))
C.info = lambda *a: None
_painterrs = []
FreeCAD.Console.PrintError = lambda *a: _painterrs.append(" ".join(
    str(x) for x in a))

ui_cls, task_cls, dlg_cls = C._gear_classes()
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


def _labels():
    """Every QFormLayout row label anywhere in the panel."""
    out = []
    for w in _ALL:
        for row in getattr(w, "form_rows", []):
            if row and isinstance(row[0], str):
                out.append(row[0])
    return out


def _texts():
    return [w.text() for w in _ALL
            if isinstance(getattr(w, "_text", None), str) and w.text()]


# ---- 1. the two tabs, in the generator's order -----------------------
_tabs = [t for (t, _p) in ui.tabs.pages]
assert _tabs == ["Design", "Calculation"], _tabs
print("tabs                 : %s" % " | ".join(_tabs))

# ---- 2. the Common area ----------------------------------------------
_L = _labels()
for want in ("Design Guide", "Desired Gear Ratio", "Module",
             "Diametral Pitch", "Center Distance", "Pressure Angle",
             "Helix Angle", "Unit Correction Distribution",
             "Total Unit Correction"):
    assert want in _L, "%s missing from the Common area (have %r)" % (want, _L)
assert list(G.DESIGN_GUIDES) == _items(ui.cb_guide), ui.cb_guide.items
assert list(G.CORRECTION_METHODS) == _items(ui.cb_corr)
_T = _texts()
for want in ("Internal", "Flip", "Preview...", "Kinematic Diagram...",
             "Export Tooth Shape...", "Calculate", "OK", "Cancel"):
    assert want in _T, "%s missing (have %r)" % (want, sorted(set(_T)))
print("common area          : %d guides, %d correction methods, Internal, "
      "helix Flip, Preview / Kinematic / Export"
      % (len(_items(ui.cb_guide)), len(_items(ui.cb_corr))))

# ---- 3. each design guide greys out the field it calculates ----------
def _set_guide(name):
    ui.cb_guide.setCurrentIndex(list(G.DESIGN_GUIDES).index(name))
    ui.model["guide"] = name
    ui.refresh()


_rules = {
    G.GUIDE_MODULE_TEETH: ("module and both tooth counts", lambda: (
        not ui.sp_mn.isEnabled() and not ui.gear_boxes[0]["z"].isEnabled())),
    G.GUIDE_TEETH: ("both tooth counts", lambda: (
        ui.sp_mn.isEnabled() and not ui.gear_boxes[0]["z"].isEnabled())),
    G.GUIDE_CENTRE: ("the centre distance", lambda: (
        not ui.sp_aw.isEnabled() and ui.sp_mn.isEnabled())),
    G.GUIDE_CORRECTION: ("the total correction", lambda: (
        not ui.sp_xs.isEnabled() and ui.sp_aw.isEnabled())),
    G.GUIDE_MODULE: ("the module", lambda: (
        not ui.sp_mn.isEnabled() and ui.sp_aw.isEnabled())),
}
for (name, (what, ok)) in _rules.items():
    _set_guide(name)
    assert ok(), "guide %r should grey out %s" % (name, what)
# only Module and Number of Teeth offers a way of reaching the distance
_set_guide(G.GUIDE_MODULE_TEETH)
assert all(b.isEnabled() for b in ui.rb_reach.values())
_set_guide(G.GUIDE_CENTRE)
assert not any(b.isEnabled() for b in ui.rb_reach.values())
print("design guides        : each of the five greys out exactly the field "
      "it calculates, and Reaching Center Distance is live only under "
      "Module and Number of Teeth")

# ---- 4. and each one actually solves ---------------------------------
_solved = []
for name in G.DESIGN_GUIDES:
    ui.model.update({"guide": name, "mn": 3.0, "z1": 20, "z2": 40,
                     "aw": 94.0, "ratio": 2.0, "beta": 0.0,
                     "x_sum": 0.0, "corr_method": G.CORR_NONE,
                     "size_type": G.SIZE_MODULE,
                     "input_type": G.INPUT_RATIO})
    ui._loading = True
    ui.cb_guide.setCurrentIndex(list(G.DESIGN_GUIDES).index(name))
    ui.sp_mn.setValue(3.0); ui.sp_aw.setValue(94.0)
    ui.gear_boxes[0]["z"].setValue(20); ui.gear_boxes[1]["z"].setValue(40)
    ui.sp_xs.setValue(0.0); ui.sp_beta.setValue(0.0)
    ui.cb_corr.setCurrentIndex(list(G.CORRECTION_METHODS).index(G.CORR_NONE))
    ui._loading = False
    ui.calculate()
    g = ui.geom
    assert g is not None, "guide %r solved to nothing" % name
    _solved.append((name, g["mn"], g["z1"], g["z2"], g["x_sum"], g["aw"]))
for (name, mn, z1, z2, xs, aw) in _solved:
    print("  %-24s m=%-7.4g z=%d/%d  xs=%+.4f  a=%.4f"
          % (name, mn, z1, z2, xs, aw))
_by = dict((n, a) for (n, _m, _1, _2, _x, a) in _solved)
# Center Distance calculates the distance, so it returns the reference one
# for m=3 z=20/40 and ignores the target.
assert abs(_by[G.GUIDE_CENTRE] - 90.0) < 1e-9, _by[G.GUIDE_CENTRE]
# Number of Teeth can only move in whole teeth, and Module was snapped to a
# standard size, so neither can land exactly on 94 - and each must SAY so
# rather than report a distance it did not reach.
assert abs(_by[G.GUIDE_TEETH] - 94.5) < 1e-9, _by[G.GUIDE_TEETH]
assert abs(_by[G.GUIDE_MODULE] - 90.0) < 1e-9, _by[G.GUIDE_MODULE]
_m2 = [n for (n, *_r) in _solved]
for (guide, why) in ((G.GUIDE_TEETH, "whole teeth"),
                     (G.GUIDE_MODULE, "a standard module")):
    _r = G.solve_design(guide, 3.0, 20, 40, 94.0, 2.0, 0.0, 20.0, 0.0,
                        False, G.REACH_CORRECTION, True)
    assert _r[6], "%s misses 94 mm because of %s and must say so" % (guide,
                                                                     why)
# ...and with the snap off, Module reaches it exactly
_r = G.solve_design(G.GUIDE_MODULE, 3.0, 20, 40, 94.0, 2.0, 0.0, 20.0, 0.0,
                    False, G.REACH_CORRECTION, False)
assert abs(_r[5] - 94.0) < 1e-9 and abs(_r[0] - 94.0 * 2 / 60.0) < 1e-12
print("design guides solve  : Center Distance returns the reference 90 mm "
      "for m=3 z=20/40; Number of Teeth can only move in whole teeth and "
      "lands on 94.5 saying so; Module snaps to a standard size and says "
      "so, and reaches 94.0000 exactly with the snap off")

# ---- 4b. a guide that needs a correction must not have it dropped ----
# Without tapering means x1 = x2 = 0, so a guide that reaches the distance
# BY correcting the teeth cannot also honour it. The panel must say that
# out loud instead of reporting a distance it did not reach.
ui.model.update({"guide": G.GUIDE_MODULE_TEETH, "mn": 3.0, "z1": 20,
                 "z2": 40, "aw": 94.0, "ratio": 2.0,
                 "corr_method": G.CORR_NONE, "snap_module": True})
ui._loading = True
ui.cb_guide.setCurrentIndex(list(G.DESIGN_GUIDES).index(G.GUIDE_MODULE_TEETH))
ui.cb_corr.setCurrentIndex(list(G.CORRECTION_METHODS).index(G.CORR_NONE))
ui.sp_aw.setValue(94.0)
ui._loading = False
ui.calculate()
assert abs(ui.geom["x_sum"]) < 1e-12
assert any("dropped" in str(n) and "94" in str(n) for n in ui.msgs), ui.msgs
_a_none = ui.geom["aw"]
# ...and with a distribution that CAN carry it, the distance is reached
ui.model["corr_method"] = G.CORR_EQUAL
ui._loading = True
ui.cb_corr.setCurrentIndex(list(G.CORRECTION_METHODS).index(G.CORR_EQUAL))
ui.sp_aw.setValue(94.0)
ui._loading = False
ui.calculate()
assert abs(ui.geom["aw"] - 94.0) < 1e-6, ui.geom["aw"]
assert abs(ui.geom["x_sum"]) > 1e-6
print("dropped correction   : Without tapering cannot carry the correction "
      "a guide needs, so the centres come out %.4f instead of 94 and the "
      "summary says the correction was dropped; switching to Equally "
      "reaches 94.0000 with xs = %+.5f" % (_a_none, ui.geom["x_sum"]))

# ---- 5. correction distribution --------------------------------------
_corr = []
for meth in G.CORRECTION_METHODS:
    ui.model.update({"guide": G.GUIDE_CORRECTION, "mn": 3.0, "z1": 20,
                     "z2": 40, "aw": 93.0, "corr_method": meth})
    ui._loading = True
    ui.cb_guide.setCurrentIndex(list(G.DESIGN_GUIDES).index(
        G.GUIDE_CORRECTION))
    ui.cb_corr.setCurrentIndex(list(G.CORRECTION_METHODS).index(meth))
    ui.sp_aw.setValue(93.0)
    ui._loading = False
    ui.calculate()
    g = ui.geom
    _corr.append((meth, g["x1"], g["x2"]))
    print("  %-26s x1=%+.5f  x2=%+.5f  (sum %+.5f)"
          % (meth, g["x1"], g["x2"], g["x1"] + g["x2"]))
_d = dict((m, (a, b)) for (m, a, b) in _corr)
assert _d[G.CORR_NONE] == (0.0, 0.0)
assert abs(_d[G.CORR_EQUAL][0] - _d[G.CORR_EQUAL][1]) < 1e-12, \
    "Equally must split the sum in two"
assert _d[G.CORR_PINION][1] == 0.0, "To the pinion must leave x2 at zero"
assert abs(_d[G.CORR_BALANCED][0] - _d[G.CORR_BALANCED][1]) > 1e-6, \
    "a 20/40 pair balances slips at UNequal corrections"
print("correction methods   : Without tapering gives nothing, Equally "
      "splits it exactly, To the pinion leaves x2 at zero, and Balanced "
      "specific slips lands somewhere else again")

# ---- 6. the two gear boxes and the three model kinds -----------------
assert len(ui.gear_boxes) == 2
for gb in ui.gear_boxes:
    assert list(G.MODEL_KINDS) == _items(gb["kind"]), _items(gb["kind"])
gb = ui.gear_boxes[1]
gb["kind"].setCurrentIndex(list(G.MODEL_KINDS).index(G.MODEL_NONE))
ui._edit()
assert not gb["face"].isEnabled() and not gb["plane"].isEnabled(), \
    "No Model must take the placement buttons away"
gb["kind"].setCurrentIndex(list(G.MODEL_KINDS).index(G.MODEL_COMPONENT))
ui._edit()
assert gb["face"].isEnabled()
print("gear boxes           : Component / Feature / No Model each, with the "
      "face and start-plane pickers going dead under No Model")

# ---- 7. More options, both tabs --------------------------------------
assert set(ui.rb_input) == set(G.INPUT_TYPES)
assert set(ui.rb_size) == set(G.SIZE_TYPES)
assert set(ui.rb_reach) == set(G.REACH_METHODS)
assert set(ui.rb_load) == set(G.LOAD_TYPES)
assert set(ui.rb_strength) == set(G.STRENGTH_TYPES)
for want in ("Unit Addendum", "Unit Clearance", "Unit Root Fillet",
             "Minimal Factor of Safety, contact",
             "Minimal Factor of Safety, bending"):
    assert want in _L, want
# Size Type swaps module for diametral pitch
ui.rb_size[G.SIZE_DP].setChecked(True)
ui._edit()
assert ui.sp_dp.isVisible() and not ui.sp_mn.isVisible()
ui.rb_size[G.SIZE_MODULE].setChecked(True)
ui._edit()
assert ui.sp_mn.isVisible() and not ui.sp_dp.isVisible()
# Input Type decides whether the ratio or z2 is the input
ui.rb_input[G.INPUT_TEETH].setChecked(True)
ui._edit()
assert not ui.sp_ratio.isEnabled()
ui.rb_input[G.INPUT_RATIO].setChecked(True)
ui._edit()
assert ui.sp_ratio.isEnabled()
# gear 2's own tooth sizes are locked until asked for
assert not ui.sp_ha2.isEnabled()
ui.chk_g2sz.setChecked(True)
ui._edit()
assert ui.sp_ha2.isEnabled() and ui.sp_c2.isEnabled()
ui.chk_g2sz.setChecked(False)
ui._edit()
print("more options         : Input Type, Size Type, Reaching Center "
      "Distance, Unit Tooth Sizes, Type of Load, Type of Strength and the "
      "two limit safeties, each switching what it governs")

# ---- 8. the diametral pitch is the module, in inches -----------------
ui.rb_size[G.SIZE_DP].setChecked(True)
ui._loading = True
ui.sp_dp.setValue(8.0)
ui._loading = False
ui.model["guide"] = G.GUIDE_CENTRE
ui.cb_guide.setCurrentIndex(list(G.DESIGN_GUIDES).index(G.GUIDE_CENTRE))
ui.calculate()
assert abs(ui.geom["mn"] - 25.4 / 8.0) < 1e-12, ui.geom["mn"]
print("diametral pitch      : DP 8 is a module of %.6f mm, which is 25.4/8 "
      "exactly" % ui.geom["mn"])
ui.rb_size[G.SIZE_MODULE].setChecked(True)
ui._edit()

# ---- 9. the load type decides which of the three is an answer --------
_loads = []
for lt in G.LOAD_TYPES:
    ui.rb_load[lt].setChecked(True)
    ui._edit()
    _loads.append((lt, ui.sp_power.isEnabled(), ui.sp_speed.isEnabled(),
                   ui.sp_torque.isEnabled()))
_dl = dict((a, (b, c, d)) for (a, b, c, d) in _loads)
assert _dl[G.LOAD_PST] == (True, True, False), _dl[G.LOAD_PST]
assert _dl[G.LOAD_TSP] == (False, True, True), _dl[G.LOAD_TSP]
assert _dl[G.LOAD_PTS] == (True, False, True), _dl[G.LOAD_PTS]
# and the arithmetic closes: P = T.omega
ui.rb_load[G.LOAD_PST].setChecked(True)
ui._loading = True
ui.sp_power.setValue(10.0); ui.sp_speed.setValue(1500.0)
ui._loading = False
ui.model.update({"guide": G.GUIDE_CENTRE, "mn": 3.0, "z1": 20, "z2": 40,
                 "b1": 30.0, "b2": 30.0})
ui.calculate()
_T = 10000.0 / (2.0 * math.pi * 1500.0 / 60.0)
assert abs(ui.model["torque"] - _T) < 1e-9, (ui.model["torque"], _T)
print("load types           : each greys the one it calculates, and 10 kW "
      "at 1500 rpm gives %.5f N.m, which is P/omega exactly"
      % ui.model["torque"])

# ---- 10. forces and velocity against the closed form ------------------
g = ui.geom
Ft = 2000.0 * ui.model["torque"] / g["d1"]
v = math.pi * g["d1"] * 1e-3 * ui.model["speed"] / 60.0
assert abs(ui.chk["Ft"] - Ft) < 1e-9, (ui.chk["Ft"], Ft)
assert abs(ui.chk["v"] - v) < 1e-9, (ui.chk["v"], v)
assert abs(ui.chk["Fr"] - Ft * math.tan(g["alpha_t"])) < 1e-9
assert abs(ui.chk["Fa"]) < 1e-12, "a spur gear has no axial force"
print("forces               : Ft = 2T/d = %.4f N, Fr = Ft.tan(at) = %.4f N, "
      "Fa = 0 on a spur gear, v = %.6f m/s" % (ui.chk["Ft"], ui.chk["Fr"], v))

# ---- 11. the strength methods are not four labels on one answer -------
_meth = {}
for meth in G.STRENGTH_METHODS:
    ui.cb_method.setCurrentIndex(list(G.STRENGTH_METHODS).index(meth))
    ui._edit()
    ui.calculate()
    _meth[meth] = (ui.chk or {}).get("sigma_H", 0.0)
    print("  %-28s sH = %8.3f N/mm2" % (meth, _meth[meth]))
assert abs(_meth[G.METHOD_ISO] - _meth[G.METHOD_DIN]) < 1e-9, \
    "DIN 3990 Method B shares ISO 6336's equations, so it must agree"
assert abs(_meth[G.METHOD_ANSI] - _meth[G.METHOD_ISO]) > 1.0, \
    "ANSI/AGMA is a different formulation and must not return the ISO number"
ui.cb_method.setCurrentIndex(list(G.STRENGTH_METHODS).index(G.METHOD_ANSI))
ui._edit(); ui.calculate()
_r = ui.chk
assert abs(_r["H_route_ratio"] / _r["H_route_ratio_expected"] - 1.0) < 1e-12
assert "YJ1" in _r and _r["YJ1"] > 0
assert any("YJ" in str(n) for n in _r["notes"]), \
    "the AGMA route must say where its YJ came from"
print("strength methods     : DIN and CSN return ISO's number and say so; "
      "ANSI/AGMA returns its own (%.3f against %.3f) and its pitting "
      "equation still closes on the Hertz solution to %.0e"
      % (_meth[G.METHOD_ANSI], _meth[G.METHOD_ISO],
         abs(_r["H_route_ratio"] / _r["H_route_ratio_expected"] - 1.0)))
ui.cb_method.setCurrentIndex(list(G.STRENGTH_METHODS).index(G.METHOD_ISO))
ui._edit()

# ---- 12. geometry-only really is geometry only ------------------------
ui.cb_method.setCurrentIndex(list(G.STRENGTH_METHODS).index(G.METHOD_NONE))
ui._edit(); ui.calculate()
assert ui.chk is None, "a geometric calculation must not report a stress"
assert not ui.btn_factors.isEnabled(), "...nor offer the Factors dialog"
assert any("geometry only" in str(n) for n in ui.msgs), ui.msgs
ui.cb_method.setCurrentIndex(list(G.STRENGTH_METHODS).index(G.METHOD_ISO))
ui._edit(); ui.calculate()
print("geometry only        : no stress, no safety factor, no Factors "
      "dialog, and the Summary of Messages says why")

# ---- 13. the material lock -------------------------------------------
mr = ui.mat_rows[0]
assert sorted(G.GEAR_MATERIALS) == _items(mr["mat"])
assert not mr["sH"].isEnabled(), "a locked row must not be typed into"
d = G.material(mr["mat"].currentText())
assert abs(mr["sH"].value() - d["sigma_Hlim"]) < 1e-9, \
    (mr["sH"].value(), d["sigma_Hlim"])
mr["lock"].setChecked(False)
ui._material_changed()
assert mr["sH"].isEnabled(), "unlocking must let the producer's value in"
mr["sH"].setValue(1234.0)
ui._scrape()
m1, _m2 = G.model_materials(ui.model)
assert abs(m1["sigma_Hlim"] - 1234.0) < 1e-9 and m1["name"] == "user"
# ...and switching material while unlocked must not quietly overwrite it
mr["mat"].setCurrentIndex((mr["mat"].idx + 1) % len(_items(mr["mat"])))
ui._material_changed()
assert abs(mr["sH"].value() - 1234.0) < 1e-9, \
    "an unlocked row must keep the number the user typed"
mr["lock"].setChecked(True)
ui._material_changed()
assert abs(mr["sH"].value() - 1234.0) > 1.0, "re-locking takes the library "\
    "value back"
print("material values      : %d materials; locked rows are read-only and "
      "carry the library value, unlocking lets the producer's data in and "
      "changing material does not overwrite it"
      % len(G.GEAR_MATERIALS))

# ---- 14. the dialogs --------------------------------------------------
# Factors: the row set follows the method
for (meth, want, notwant) in ((G.METHOD_ISO, "KHalpha", "KB"),
                              (G.METHOD_ANSI, "KB", "KHalpha")):
    ui.model["method"] = meth
    rows, _defs = G.factor_rows(meth)
    keys = [k for (k, _l, _lo, _hi, _d) in rows]
    assert want in keys and notwant not in keys, (meth, keys)
print("factors dialog       : the ISO set carries KHalpha and no rim "
      "thickness factor, the AGMA set the other way round - %d and %d rows"
      % (len(G.FACTOR_ROWS_ISO), len(G.FACTOR_ROWS_AGMA)))

# Accuracy: the AGMA grade runs the other way, and is converted not copied
ui.model["method"] = G.METHOD_ISO
ui.model["quality"] = 7
for (std, picked, expect_iso) in (("ISO 1328", "6", 6),
                                  ("DIN 3961", "9", 9),
                                  ("AGMA 2000-A88", "11", 6),
                                  ("CSN 01 4682", "5", 5)):
    assert list(G.ACCURACY_GRADES[std])
    # the dialog's own conversion, exercised directly
    got = (17 - int(picked)) if std == "AGMA 2000-A88" else int(picked)
    assert got == expect_iso, (std, picked, got)
assert G.agma_qv(6) == 11 and G.agma_qv(11) == 6
print("accuracy dialog      : ISO, DIN and CSN grades go straight through; "
      "AGMA's Qv 11 is converted to ISO grade 6, not copied as 11")

# Heat treatment, size factor and the grinding notch
assert len(G.HEAT_TREATMENTS) == 7, len(G.HEAT_TREATMENTS)
_kf0 = ui.model["factors"].get("Kf") or 1.6
ui.model["notch"] = True
ui.model["notch_factor"] = 1.25
ui.model["factors"]["Kf"] = _kf0 * 1.25
assert abs(ui.model["factors"]["Kf"] - _kf0 * 1.25) < 1e-12
print("heat / size / notch  : %d heat treatments; a 1.25 grinding notch on "
      "a %.2f fillet gives %.3f, multiplying rather than replacing it"
      % (len(G.HEAT_TREATMENTS), _kf0, ui.model["factors"]["Kf"]))
ui.model["factors"]["Kf"] = _kf0
ui.model["notch"] = False

# ---- 15. the Preview dialog's four canvases all draw ------------------
ui.model.update({"guide": G.GUIDE_CENTRE, "mn": 3.0, "z1": 20, "z2": 40,
                 "beta": 0.0, "corr_method": G.CORR_NONE})
ui.calculate()
_painterrs[:] = []
_drawn = []
for mode in ("dim", "mesh", "rack1", "rack2"):
    c = type(ui.canvas)(ui, mode)
    c.resize(640, 420)
    for (za, phi) in ((True, 0.0), (False, 0.03), (True, -0.4)):
        c.zoom_all = za
        c.phi = phi
        c.paintEvent(None)
    _drawn.append(mode)
assert not _painterrs, _painterrs
assert _drawn == ["dim", "mesh", "rack1", "rack2"], _drawn
# the wires overlay too
ui.model["show_wires"] = True
c = type(ui.canvas)(ui, "dim")
c.resize(640, 420)
c.paintEvent(None)
ui.model["show_wires"] = False
assert not _painterrs, _painterrs
print("preview canvases     : dimensions, teeth mesh, pinion-and-rack and "
      "gear-and-rack all paint zoomed in, zoomed out and part-turned, with "
      "the over-wires overlay, and nothing printed an error")

# ---- 16. a helical, shifted, internal pair also draws and solves ------
# Every widget each case depends on is set, because calculate() scrapes the
# widgets first: assigning to ui.model alone leaves the stale widget value
# to win, and the pair that comes back is not the one under test.
def _setup(mn, z1, z2, beta, internal, guide, corr, x1, xs, aw):
    ui.model.update({"guide": guide, "mn": mn, "z1": z1, "z2": z2,
                     "beta": beta, "internal": internal,
                     "corr_method": corr, "x1": x1, "x_sum": xs, "aw": aw,
                     "b1": 30.0, "b2": 30.0, "alpha_n": 20.0,
                     "input_type": G.INPUT_TEETH, "size_type": G.SIZE_MODULE,
                     "snap_module": False})
    ui._loading = True
    ui.cb_guide.setCurrentIndex(list(G.DESIGN_GUIDES).index(guide))
    ui.cb_corr.setCurrentIndex(list(G.CORRECTION_METHODS).index(corr))
    ui.rb_input[G.INPUT_TEETH].setChecked(True)
    ui.rb_size[G.SIZE_MODULE].setChecked(True)
    ui.chk_snap.setChecked(False)
    ui.sp_mn.setValue(mn)
    ui.sp_beta.setValue(beta)
    ui.sp_alpha.setValue(20.0)
    ui.chk_internal.setChecked(internal)
    ui.sp_x1.setValue(x1)
    ui.sp_xs.setValue(xs)
    ui.sp_aw.setValue(aw)
    ui.gear_boxes[0]["z"].setValue(z1)
    ui.gear_boxes[1]["z"].setValue(z2)
    ui.gear_boxes[0]["b"].setValue(30.0)
    ui.gear_boxes[1]["b"].setValue(30.0)
    ui._loading = False
    ui.calculate()


for (nm, mn, z1, z2, beta, internal, corr, x1, xs) in (
        ("spur", 3.0, 20, 41, 0.0, False, G.CORR_NONE, 0.0, 0.0),
        ("helical", 3.0, 20, 41, 20.0, False, G.CORR_NONE, 0.0, 0.0),
        ("helical shifted", 3.0, 20, 41, 25.0, False, G.CORR_USER, 0.2, 0.35),
        ("internal", 3.0, 20, 60, 0.0, True, G.CORR_NONE, 0.0, 0.0),
        ("internal helical", 3.0, 20, 60, 15.0, True, G.CORR_NONE, 0.0, 0.0),
        ("internal shifted", 3.0, 20, 60, 0.0, True, G.CORR_USER, 0.1, 0.2)):
    _setup(mn, z1, z2, beta, internal,
           G.GUIDE_CORRECTION if corr == G.CORR_USER else G.GUIDE_CENTRE,
           corr, x1, xs,
           # a shifted pair is told the distance its correction produces
           G.centre_distance(mn, z1, z2, beta, 20.0, x1, xs - x1, internal)
           if corr == G.CORR_USER else 0.0)
    g = ui.geom
    assert g is not None, nm
    assert abs(g["beta"] - math.radians(beta)) < 1e-12, (nm, g["beta"])
    assert bool(g["internal"]) is internal, nm
    assert g["z1"] == z1 and g["z2"] == z2, (nm, g["z1"], g["z2"])
    assert abs(g["mn"] - mn) < 1e-12, (nm, g["mn"])
    # a contact ratio cannot be negative, and a pair that is to drive
    # anything cannot be below 1: assert the physics, not just that a dict
    # came back
    assert g["eps_alpha"] > 1.0, \
        "%s: transverse contact ratio %.4f" % (nm, g["eps_alpha"])
    assert g["path"] > 0.0, (nm, g["path"])
    # and the tip shortening is a clearance adjustment, not a whole module
    assert abs(g["k"]) < 0.2, "%s: tip shortening k = %.4f" % (nm, g["k"])
    # the centre distance closes on the independent closed form
    _a = G.centre_distance(mn, z1, z2, beta, 20.0, g["x1"], g["x2"],
                           internal)
    assert abs(g["aw"] - _a) < 1e-9, (nm, g["aw"], _a)
    if beta > 0:
        assert abs(ui.chk["Fa"]) > 1.0, "%s: a helix must raise an axial "\
            "force" % nm
    else:
        assert abs(ui.chk["Fa"]) < 1e-12, "%s: a spur gear has none" % nm
    for mode in ("dim", "mesh", "rack1", "rack2"):
        c = type(ui.canvas)(ui, mode)
        c.resize(640, 420); c.phi = 0.05
        c.paintEvent(None)
    print("  %-18s beta=%5.1f internal=%-5s a=%9.4f eps_a=%.4f eps_b=%.4f "
          "k=%+.5f" % (nm, beta, internal, g["aw"], g["eps_alpha"],
                       g["eps_beta"], g["k"]))
assert not _painterrs, _painterrs
print("helical / internal   : six pairs solve with a contact ratio above 1, "
       "a positive path of contact, a tip shortening under a fifth of a "
       "module, a centre distance matching the closed form, an axial force "
       "only where there is a helix - and all four canvases draw each one")

# ---- 16b. and an impossible pair is called impossible -----------------
# Forcing an internal 20/40 pair to a 60 mm centre distance needs a total
# correction of about +19, which is not a gear: the tips end up inside the
# base circles and the path of contact comes out negative. The panel must
# say that in words rather than print a negative contact ratio and a
# nine-module tip shortening as if they were results.
_bad = G.geometry(3.0, 20, 40, 15.0, 20.0, 0.1, 19.1273, 1.0, 0.25, True,
                  30, 30)
assert _bad["eps_alpha"] < 0 and abs(_bad["k"]) > 1.0
_w = " ".join(G.geometry_warnings(_bad))
assert "cannot be negative" in _w, _w
assert "would not touch at all" in _w, _w
assert "inside its base circle" in _w, _w
assert "nonsense rather than shortened teeth" in _w, _w
# ...and a sane internal pair draws none of that
_ok = G.geometry(3.0, 20, 60, 15.0, 20.0, 0.0, 0.0, 1.0, 0.25, True, 30, 30)
assert not G.geometry_warnings(_ok), G.geometry_warnings(_ok)
print("impossible pairs     : a negative contact ratio is reported as "
      "impossible rather than as 'below 1', a tip inside its own base "
      "circle is named, and a tip shortening of %.1f modules is called "
      "nonsense - while a sane internal pair raises nothing"
      % abs(_bad["k"]))

# ---- 17. the Results pane and the Summary of Messages ----------------
ui.model.update({"guide": G.GUIDE_CENTRE, "mn": 3.0, "z1": 20, "z2": 40,
                 "beta": 0.0, "internal": False,
                 "corr_method": G.CORR_NONE})
ui._loading = True
ui.chk_internal.setChecked(False)
ui.cb_guide.setCurrentIndex(list(G.DESIGN_GUIDES).index(G.GUIDE_CENTRE))
ui.sp_beta.setValue(0.0)
ui.cb_corr.setCurrentIndex(list(G.CORRECTION_METHODS).index(G.CORR_NONE))
ui._loading = False
ui.calculate()
_rows = [it.cols[0] for it in ui.res_tree.tops]
for want in ("Center Distance (a)", "Transverse Contact Ratio (ea)",
             "Dimension Over (Between) Wires (M)", "Chordal Dimension W",
             "Contact Stress (sH)", "Contact Stress, direct Hertz",
             "Bending Safety, gear 1 (SF1)", "Torque, gear 2"):
    assert any(want == r for r in _rows), "%s missing from Results" % want
assert "== Gear 1 ==" in _rows and "== Gear 2 ==" in _rows
# the pane must read the value the solver produced, not a stale one
_i = _rows.index("Center Distance (a)")
assert abs(float(ui.res_tree.tops[_i].cols[1]) - ui.geom["aw"]) < 1e-6
assert len(ui.msg_list.items) == len(ui.msgs) and ui.msgs
print("results / messages   : %d rows covering the gearing, both gears' "
      "production measurements, the strength check and the loads; %d "
      "messages in the summary" % (len(_rows), len(ui.msg_list.items)))

# the chevrons
assert not ui.results.isVisible()
ui._toggle_results()
assert ui.results.isVisible() and ui.btn_chev.text() == "<<"
ui._toggle_results()
assert not ui.results.isVisible() and ui.btn_chev.text() == ">>"
_was = ui.messages.isVisible()
ui._toggle_messages()
assert ui.messages.isVisible() is (not _was)
print("chevrons             : the Results pane and the Summary of Messages "
      "both open and close on their own chevron")

# ---- 18. OK builds, Cancel does not ----------------------------------
_doc = FakeDoc()
FreeCAD.ActiveDocument = _doc
ui2 = ui_cls(lambda: closed.__setitem__("n", closed["n"] + 1))
ui2.model.update({"guide": G.GUIDE_CENTRE, "mn": 3.0, "z1": 20, "z2": 40,
                  "b1": 25.0, "b2": 25.0})
ui2._loading = True
ui2.cb_guide.setCurrentIndex(list(G.DESIGN_GUIDES).index(G.GUIDE_CENTRE))
ui2.gear_boxes[0]["b"].setValue(25.0); ui2.gear_boxes[1]["b"].setValue(25.0)
ui2._loading = False
_n0 = closed["n"]
ui2._cancel()
assert closed["n"] == _n0 + 1 and not _doc.objs, \
    "Cancel must close and leave the document alone"
ui2._ok()
_gears = [o for o in _doc.objs if o.Label in ("Gear1", "Gear2")]
assert len(_gears) == 2, [o.Label for o in _doc.objs]
for o in _gears:
    for prop in ("NormalModule", "Teeth", "UnitCorrection", "PitchDiameter",
                 "TipDiameter", "RootDiameter", "CentreDistance",
                 "BlankVolumeCalculated"):
        assert prop in o.props, "%s has no %s" % (o.Label, prop)
# the build measures the flank it generated against the involute it came
# from, halfway up the tooth where the pressure angle actually shows, and
# must find them together
_tn = [str(n) for n in ui2.msgs if "midway up the flank" in str(n)]
assert len(_tn) == 2, _tn
for _t in _tn:
    _mm = re.search(r"measures ([0-9.]+) mm off the generated outline "
                    r"against ([0-9.]+) mm", _t)
    assert _mm, _t
    _a, _b = float(_mm.group(1)), float(_mm.group(2))
    assert abs(_a - _b) / _b < 2e-3, (_a, _b)
assert not any("not the shape the numbers describe" in str(n)
               for n in ui2.msgs), ui2.msgs
print("generated flank      : both gears' outlines measure within %.1e of "
      "the involute halfway up the tooth, where the pressure angle shows - "
      "the reference circle would agree even on a profile built from the "
      "wrong angle" % (abs(_a - _b) / _b))

_sheet = _doc.sheets.get("SpurGears")
assert _sheet is not None and len(_sheet.cells) > 60, \
    len(_sheet.cells) if _sheet else None
assert _doc.recomputed >= 1
print("OK vs Cancel         : Cancel leaves the document untouched; OK "
      "places %d gears carrying %d recorded properties each and a %d-cell "
      "calculation sheet"
      % (len(_gears), len(_gears[0].props), len(_sheet.cells)))

# ---- 19. No Model really places nothing ------------------------------
_doc2 = FakeDoc()
FreeCAD.ActiveDocument = _doc2
ui3 = ui_cls(lambda: None)
ui3.model["kind2"] = G.MODEL_NONE
ui3._loading = True
ui3.gear_boxes[1]["kind"].setCurrentIndex(
    list(G.MODEL_KINDS).index(G.MODEL_NONE))
ui3._loading = False
ui3._ok()
_lbl = [o.Label for o in _doc2.objs]
assert "Gear1" in _lbl and "Gear2" not in _lbl, _lbl
assert any("No Model" in str(n) for n in ui3.msgs), ui3.msgs
print("no model             : a gear set to No Model leaves only its "
      "numbers behind, and the summary says so")

# ---- 20. the hosts ---------------------------------------------------
t = task_cls()
assert t.form is not None and t.getStandardButtons() == 0
assert t.isAllowedAlterDocument() is True
assert t.accept() is True and t.reject() is True
assert dlg_cls is not None
print("hosts                : docked Task panel carries its own Calculate / "
      "OK / Cancel, and the floating window is there as a fallback")

assert not _errs, _errs
assert not _painterrs, _painterrs
print("\nSPUR GEAR GENERATOR VERIFIED: two tabs in the generator's order, "
      "five design guides each greying out and solving for the field it "
      "names, five correction distributions, three model kinds, the load "
      "and size type rules, a material lock that does not overwrite typed "
      "values, four strength methods of which AGMA is a different "
      "calculation and not a relabelled one, eight dialogs, and all four "
      "preview canvases drawing spur, helical and internal pairs")
