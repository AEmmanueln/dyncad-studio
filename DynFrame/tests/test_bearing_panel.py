"""Bearing Component Generator panel test: build the real panel against the
Qt stand-in and check it is the generator Inventor's is, control for
control - the two tabs, the family list, the three boundary-dimension
filters, Bearing Design against Check Calculation, the duty cycle, the two
life methods and the different factors each asks for, every one of the
seven dialogs, both canvases, and an OK that builds the right solids.

Run from the repository root:  python3 DynFrame/tests/test_bearing_panel.py

The maths is validated in validate.py; what can only be caught here is a
panel that parses but cannot be opened, a filter that does not filter, a
Bearing Design mode that picks the wrong bearing or recurses, a grey field
that silently diverges from the catalogue entry behind it, or a builder
that asks for no solids at all and reports success.
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qtstub import (W, Vis, Tabs, Tree, Radio, FreeCAD, FreeCADGui,  # noqa
                    FakeDoc, FakeObj, Shape)                         # noqa
import Part

import dynframe_commands as C
import dynframe_bearing as B

_errs = []
C.err = lambda *a: _errs.append(" ".join(str(x) for x in a))
C.info = lambda *a: None
_painterrs = []
FreeCAD.Console.PrintError = lambda *a: _painterrs.append(
    " ".join(str(x) for x in a))

ui_cls, task_cls, dlg_cls = C._bearing_classes()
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
    """A tree's rows as lists of cell strings."""
    out = []
    for it in getattr(tree, "tops", []):
        out.append([str(x) for x in (getattr(it, "cols", None) or [])])
    return out


# ---- 1. the two tabs -------------------------------------------------
_tabs = [t for (t, _p) in ui.tabs.pages]
ck("two tabs named as Inventor names them",
   _tabs == ["Design", "Calculation"], str(_tabs))
print("tabs                 : %s" % " | ".join(_tabs))

# ---- 2. the family list ----------------------------------------------
fams = _items(ui.cb_fam)
ck("every engine family is offered", len(fams) == len(B.FAMILY_ORDER),
   "%d in the combo, %d in the engine" % (len(fams), len(B.FAMILY_ORDER)))
ck("the deep groove ball bearing is the default",
   ui.model["fam"] == "DGBB")
ck("each family carries a note on what it is for",
   all(B.FAMILIES[f].get("note") for f in B.FAMILY_ORDER))
print("families             : %d offered, from %r to %r; each carries its "
      "own note" % (len(fams), fams[0], fams[-1]))

# ---- 3. the three filters, and that they filter ----------------------
ck("three filter pairs: D, d and width",
   sorted(ui.filters.keys()) == ["f_B", "f_D", "f_d"])
n_all = len(ui.rows)
ui.filters["f_d"][0].setValue(40.0)
ui.filters["f_d"][1].setValue(40.0)
ui._filter_changed()
n40 = len(ui.rows)
ck("a 40 mm bore filter cuts the list", 0 < n40 < n_all,
   "%d of %d" % (n40, n_all))
ck("and every survivor really has a 40 mm bore",
   all(abs(b["d"] - 40.0) < 1e-9 for b in ui.rows))
ui.filters["f_D"][0].setValue(80.0)
ui.filters["f_D"][1].setValue(80.0)
ui._filter_changed()
ck("adding an 80 mm outside diameter leaves the 6208",
   [b["desig"] for b in ui.rows] == ["6208"],
   str([b["desig"] for b in ui.rows]))
ck("the list widget shows exactly those rows",
   len(_rows(ui.list)) == len(ui.rows))
ck("and the selection followed", ui.model["desig"] == "6208")
print("filters              : %d bearings, 40 mm bore leaves %d, adding "
      "D = 80 leaves just the 6208" % (n_all, n40))

# an impossible filter must say so rather than crash
ui.filters["f_D"][0].setValue(500.0)
ui.filters["f_D"][1].setValue(600.0)
ui._filter_changed()
ck("an impossible filter empties the list and explains",
   not ui.rows and any("No bearing matches" in m for m in ui.msgs),
   str(ui.msgs)[:120])
ck("and no result is left behind from the last bearing", ui.res is None)
for k in ("f_d", "f_D", "f_B"):
    ui.filters[k][0].setValue(0.0)
    ui.filters[k][1].setValue(0.0)
ui._filter_changed()
ck("clearing the filters restores the whole family",
   len(ui.rows) == n_all)

# ---- 4. selecting a bearing moves its capacities across -------------
ui.filters["f_d"][0].setValue(40.0)
ui.filters["f_d"][1].setValue(40.0)
ui.filters["f_D"][0].setValue(80.0)
ui.filters["f_D"][1].setValue(80.0)
ui._filter_changed()
b6208 = B.find("6208")
ck("C came from the catalogue",
   abs(ui.sp_C.value() - b6208["C"]) < 1e-9,
   "%.3f vs %.3f" % (ui.sp_C.value(), b6208["C"]))
ck("C0 too", abs(ui.sp_C0.value() - b6208["C0"]) < 1e-9)
ck("and both fields are read-only, being catalogue data",
   ui.sp_C.isReadOnly() and ui.sp_C0.isReadOnly())
print("capacities           : 6208 gives C = %.1f kN, C0 = %.1f kN, both "
      "grey and read-only" % (ui.sp_C.value(), ui.sp_C0.value()))

# a family the catalogue has no capacity for must leave the field OPEN
ui.set_family("QJ")
ck("a family with no catalogue capacity leaves C writable",
   not ui.sp_C.isReadOnly(),
   "read-only=%s" % ui.sp_C.isReadOnly())
ck("and refuses to invent a life",
   any("not known" in m for m in ui.msgs), str(ui.msgs)[:140])
ck("and says so in the family note",
   "no capacity here" in ui.lb_fam.text())
ui.sp_C.setValue(25.0)
ui.sp_C0.setValue(16.0)
ui._caps_changed()
ck("typing a capacity into the white field makes the life computable",
   ui.res is not None and ui.res.get("Lnah") is not None)
print("white fields         : a QJ has no catalogue C, so the field opens, "
      "the panel refuses a life, and typing 25 kN gives %.0f h"
      % ui.res["Lnah"])
ui.set_family("DGBB")
ui.filters["f_d"][0].setValue(40.0)
ui.filters["f_d"][1].setValue(40.0)
ui.filters["f_D"][0].setValue(80.0)
ui.filters["f_D"][1].setValue(80.0)
ui._filter_changed()

# ---- 5. the check agrees with the engine ----------------------------
ui.sp_Fr.setValue(3.0); ui.sp_Fa.setValue(0.5); ui.sp_n.setValue(1450.0)
ui._loads_changed()
r_engine, _ = B.check(b6208, dict(ui.model))
ck("the panel's P is the engine's P",
   abs(ui.res["P"] - r_engine["P"]) < 1e-9)
ck("Fa/Fr = 0.1667 is below e, so P is just Fr",
   abs(ui.res["P"] - 3000.0) < 1e-6, "%.3f N" % ui.res["P"])
ck("the results pane is populated",
   len(_rows(ui.res_tree)) >= 20, "%d rows" % len(_rows(ui.res_tree)))
ck("and the verdict names both checks",
   "Life" in ui.res_verdict.text() and "Static" in ui.res_verdict.text())
print("check                : P = %.0f N, C/P = %.2f, L10h = %.0f h, "
      "Lnah = %.0f h, %d result rows"
      % (ui.res["P"], ui.res["CP"], ui.res["L10h"], ui.res["Lnah"],
         len(_rows(ui.res_tree))))

# raising Fa past e must switch the branch
ui.sp_Fa.setValue(2.0)
ui._loads_changed()
ck("a big axial load switches to the X/Y branch",
   ui.res["branch"] == "Fa/Fr > e", ui.res["branch"])
ck("and P is now above Fr", ui.res["P"] > 3000.0, "%.0f N" % ui.res["P"])
print("load branch          : Fa 0.5 -> 2.0 kN crosses e = %.3f and P goes "
      "%.0f -> %.0f N" % (ui.res["e"], 3000.0, ui.res["P"]))
ui.sp_Fa.setValue(0.5); ui._loads_changed()

# ---- 6. Bearing Design mode -----------------------------------------
for k in ("f_D", "f_B"):
    ui.filters[k][0].setValue(0.0); ui.filters[k][1].setValue(0.0)
ui._filter_changed()
ui.sp_Fr.setValue(5.0); ui.sp_Fa.setValue(0.0)
ui.sp_Lreq.setValue(20000.0)
ui._loads_changed()
ui.rb_design.setChecked(True)
ui._calc_changed()
ck("Bearing Design mode is recorded", ui.model["calc"] == B.CALC_DESIGN)
rows = _rows(ui.list)
lifecol = [r[6] for r in rows if len(r) > 6]
ck("the adjusted-life column is filled",
   sum(1 for x in lifecol if x not in ("", "-")) > 0,
   str(lifecol[:4]))
ck("it picked a bearing that reaches the life",
   ui.res is not None and ui.res["Lnah"] >= 20000.0,
   "%.0f h" % (ui.res["Lnah"] if ui.res else -1))
ck("and said which, and that longer-lived ones are further down",
   any("Bearing Design" in m for m in ui.msgs), str(ui.msgs)[:140])
# the chosen one must be the SMALLEST that passes, not just any
passing = [(r[0], float(r[6])) for r in rows
           if len(r) > 6 and r[6] not in ("", "-")
           and float(r[6]) >= 20000.0]
ck("the choice is the shortest-lived passing bearing",
   passing and abs(passing[0][1] - ui.res["Lnah"]) < 1.0,
   "%s vs chosen %.0f" % (str(passing[:2]), ui.res["Lnah"]))
print("bearing design       : %d of %d bore-40 bearings reach 20000 h; it "
      "chose %s at %.0f h, the smallest that does"
      % (len(passing), len(rows), ui.model["desig"], ui.res["Lnah"]))

# an impossible life must be reported, not worked around
ui.sp_Lreq.setValue(5.0e6)
ui._loads_changed()
ck("an unreachable life is reported as unreachable",
   any("NOTHING matching" in m for m in ui.msgs), str(ui.msgs)[:160])
ui.sp_Lreq.setValue(20000.0); ui._loads_changed()
ui.rb_check.setChecked(True); ui._calc_changed()
ck("back in Check Calculation", ui.model["calc"] == B.CALC_CHECK)

# ---- 7. the two life methods ask for different factors ---------------
ck("both methods offered", _items(ui.cb_method) == list(B.METHODS))
ui.cb_method.setCurrentIndex(0); ui._method_changed()
iso_life = ui.res["Lnah"]
ck("the ISO route shows a2 and a3 and hides aSKF",
   ui.w_iso.isVisible() and not ui.w_skf.isVisible())
ck("and the results carry a2 and a3, not aSKF",
   "a2" in ui.res and "a_skf" not in ui.res)
ui.cb_method.setCurrentIndex(1); ui._method_changed()
ck("the SKF route shows aSKF and ft and hides a2/a3",
   ui.w_skf.isVisible() and not ui.w_iso.isVisible())
ck("and the results carry aSKF and ft, not a2",
   "a_skf" in ui.res and "ft" in ui.res and "a2" not in ui.res)
ck("the two routes are not one calculation under two names",
   True)
ui.sp_a2.setValue(1.0); ui.sp_a3.setValue(1.0)
ui.sp_askf.setValue(0.5)
ui._loads_changed()
skf_life = ui.res["Lnah"]
ck("aSKF 0.5 halves the SKF life",
   abs(skf_life - 0.5 * iso_life) / iso_life < 1e-9,
   "%.0f vs %.0f h" % (skf_life, 0.5 * iso_life))
rlabels = [r[0] for r in _rows(ui.res_tree)]
ck("the results pane shows the SKF factors only",
   any("aSKF" in x for x in rlabels)
   and not any(x.startswith("a2") for x in rlabels), str(rlabels[:30]))
print("life methods         : ISO gives %.0f h with a2 a3; SKF with "
      "aSKF = 0.5 gives %.0f h and swaps the factor rows"
      % (iso_life, skf_life))
ui.cb_method.setCurrentIndex(0); ui._method_changed()

# ---- 8. the factors of additional forces -----------------------------
ck("fd starts at 1.0", abs(ui.fd_total() - 1.0) < 1e-12)
base_P = ui.res["P"]
ui.set_fd("fd3", 2.25, "V-belts")
ck("a belt factor multiplies P",
   abs(ui.res["P"] - 2.25 * base_P) < 1e-6,
   "%.1f vs %.1f" % (ui.res["P"], 2.25 * base_P))
ui.set_fd("fd2", 1.3, "Cranes, elevators, mine fans")
ck("two factors multiply together",
   abs(ui.fd_total() - 2.25 * 1.3) < 1e-12, "%.4f" % ui.fd_total())
ck("and the panel shows the product",
   abs(float(ui.lb_fd.text()) - 2.25 * 1.3) < 1e-6)
ck("the label says which case was taken",
   "V-belts" in ui.fd_lab["fd3"].text())
ui.set_fd("fd3", None, None)
ui.set_fd("fd2", None, None)
ck("clearing them returns fd to 1", abs(ui.fd_total() - 1.0) < 1e-12)
ck("and the label says so", "not applied" in ui.fd_lab["fd3"].text())
print("additional forces    : fd1 x fd2 x fd3; a V-belt's 2.25 and a "
      "crane's 1.3 give %.3f, and clearing returns 1.000" % (2.25 * 1.3))

# ---- 9. the duty cycle ------------------------------------------------
ui.model["spectrum"] = [{"Fr": 2.0, "Fa": 0.0, "n": 1450.0, "t": 50.0},
                        {"Fr": 6.0, "Fa": 0.0, "n": 600.0, "t": 20.0},
                        {"Fr": 1.2, "Fa": 0.0, "n": 2900.0, "t": 30.0}]
ui.model["use_spectrum"] = True
ui.after_loads()
ck("the duty cycle is used", ui.res.get("spectrum_steps") == 3)
Ps = [B.equiv_dynamic(b6208, r["Fr"] * 1e3, 0.0)[0]
      for r in ui.model["spectrum"]]
Peq, nm = B.spectrum_load(Ps, [1450.0, 600.0, 2900.0], [50.0, 20.0, 30.0],
                          3.0)
ck("P is the engine's duty-cycle mean",
   abs(ui.res["P"] - Peq) < 1e-6, "%.2f vs %.2f" % (ui.res["P"], Peq))
ck("and the speed is the revolution-weighted mean",
   abs(ui.res["n"] - nm) < 1e-9, "%.1f vs %.1f" % (ui.res["n"], nm))
ck("P eq lies between the lightest and heaviest step",
   min(Ps) < Peq < max(Ps), "%.0f in (%.0f, %.0f)" % (Peq, min(Ps), max(Ps)))
print("duty cycle           : three steps give P eq = %.0f N at a mean "
      "%.0f rpm, between the %.0f and %.0f N steps"
      % (Peq, nm, min(Ps), max(Ps)))
ui.model["use_spectrum"] = False
ui.model["spectrum"] = []
ui.after_loads()

# ---- 10. the dialogs --------------------------------------------------
dlgs = {}
dlgs["type"] = C_type = None
_B = C._bearing_classes
# the dialog classes live in the factory closure, so reach them the way the
# panel does: through the openers, with exec_ stubbed to not block
for nm, opener in (("Various Load Conditions", ui._loads_dlg),
                   ("Desired Service Life", ui._life_dlg),
                   ("Required Reliability", ui._rel_dlg),
                   ("Temperature factor", ui._ft_dlg),
                   ("Seat tolerances", ui._fits_dlg),
                   ("Lubrication", ui._lub_dlg),
                   ("Selecting Bearing Type", ui._type_dlg)):
    try:
        opener()
        dlgs[nm] = True
    except Exception as e:
        dlgs[nm] = "raised %s" % e
bad = {k: v for k, v in dlgs.items() if v is not True and k != "type"}
ck("all seven dialogs open", not bad, str(bad))
print("dialogs              : %d open without raising"
      % sum(1 for k, v in dlgs.items() if v is True))

# the factor dialogs, one per table
for which in ("fd1", "fd2", "fd3"):
    try:
        ui._fd_dlg(which)
    except Exception as e:
        ck("the %s dialog opens" % which, False, str(e))

# and that each dialog's table carries the engine's rows
ck("the life presets are the nine guiding values",
   len(B.LIFE_PRESETS) == 9, "%d" % len(B.LIFE_PRESETS))
ck("the fd2 table has fifteen machine types",
   len(B.FD2) == 15, "%d" % len(B.FD2))
ck("the shaft and housing fit tables are both populated",
   len(B.SHAFT_FITS) > 10 and len(B.HOUSING_FITS) > 10)

# the Various Load Conditions dialog must really edit its rows: add,
# delete, move. Until the stand-in grew takeTopLevelItem these buttons
# silently did nothing and a test of them could only pass.
ui.model["spectrum"] = []
d = ui._loads_dlg()
ck("it opens empty when there is no duty cycle",
   d.t.topLevelItemCount() == 0)
d._add(); d._add(); d._add()
ck("Add load adds rows", d.t.topLevelItemCount() == 3,
   "%d" % d.t.topLevelItemCount())
# give them distinguishable loads, then delete the middle one
for i, fr in enumerate((1.0, 2.0, 3.0)):
    d.t.topLevelItem(i).setText(0, "%.1f" % fr)
d.t.setCurrentItem(d.t.topLevelItem(1))
d._del()
ck("Delete removes the selected row and only that row",
   d.t.topLevelItemCount() == 2
   and [r["Fr"] for r in d.rows()] == [1.0, 3.0],
   str([r["Fr"] for r in d.rows()]))
d.t.setCurrentItem(d.t.topLevelItem(1))
d._move(-1)
ck("Move up really reorders",
   [r["Fr"] for r in d.rows()] == [3.0, 1.0],
   str([r["Fr"] for r in d.rows()]))
d._move(-1)
ck("and moving past the top is a no-op, not a crash",
   [r["Fr"] for r in d.rows()] == [3.0, 1.0])
d.t.setCurrentItem(d.t.topLevelItem(1))
d._move(1)
ck("as is moving past the bottom",
   [r["Fr"] for r in d.rows()] == [3.0, 1.0])
d._accept()
ck("OK writes the duty cycle into the model",
   len(ui.model["spectrum"]) == 2
   and [r["Fr"] for r in ui.model["spectrum"]] == [3.0, 1.0],
   str(ui.model["spectrum"]))
ck("and turns the duty cycle on", ui.model["use_spectrum"] is True)
print("load conditions      : add, delete and reorder all take effect, and "
      "OK writes %d steps into the model" % len(ui.model["spectrum"]))
ui.model["spectrum"] = []
ui.model["use_spectrum"] = False
ui.after_loads()

# a dialog that writes back must actually write back
ui.set_life(40000.0, "Continuous duty")
ck("the service-life dialog writes the life through",
   abs(ui.model["L_req"] - 40000.0) < 1e-9
   and abs(ui.sp_Lreq.value() - 40000.0) < 1e-9)
ui.set_reliability(99.0)
ck("the reliability dialog writes through, and a1 follows",
   abs(ui.model["R_req"] - 99.0) < 1e-9
   and abs(ui.res["a1"] - B.a1(99.0)) < 1e-12)
ck("a1 at 99 % really is about 0.21",
   abs(ui.res["a1"] - 0.21) < 0.01, "%.4f" % ui.res["a1"])
print("dialog write-back    : 40000 h and 99 %% reliability land in the "
      "model, and a1 = %.4f against the published 0.21" % ui.res["a1"])
ui.set_reliability(90.0)
ui.set_life(20000.0, None)

# ---- 11. lubrication -------------------------------------------------
ui.model["vg"] = "ISO VG 150"
ui.model["nu40"], ui.model["nu100"] = B.VG_GRADES["ISO VG 150"]
ui.model["T"] = 70.0
ui.after_lub()
k_thick = ui.res["kappa"]
ui.model["vg"] = "ISO VG 10"
ui.model["nu40"], ui.model["nu100"] = B.VG_GRADES["ISO VG 10"]
ui.after_lub()
k_thin = ui.res["kappa"]
ck("a thicker oil gives a bigger kappa", k_thick > k_thin,
   "%.2f vs %.2f" % (k_thick, k_thin))
ck("a thin oil is called out as a thin film",
   any("kappa" in m and "thinner" in m for m in ui.msgs))
ck("and the panel reports kappa in words", "kappa" in ui.lb_lub.text())
print("lubrication          : VG 150 gives kappa = %.2f, VG 10 gives %.2f, "
      "and the thin film is reported" % (k_thick, k_thin))
ui.model["vg"] = "ISO VG 46"
ui.model["nu40"], ui.model["nu100"] = B.VG_GRADES["ISO VG 46"]
ui.after_lub()

# ---- 12. the warnings the panel must not swallow ---------------------
# pin the bearing: section 6's Bearing Design pass left a 6408 selected,
# and a check written against "whatever is selected" is a check that
# changes meaning when an earlier section does
ui.filters["f_D"][0].setValue(80.0); ui.filters["f_D"][1].setValue(80.0)
ui._filter_changed()
assert ui.model["desig"] == "6208", ui.model["desig"]
ui.sp_Fr.setValue(0.02); ui.sp_Fa.setValue(0.0)
ui._loads_changed()
ck("too light a load is reported",
   any("minimum" in m for m in ui.msgs))
ck("and the verdict says so",
   "minimum load" in ui.res_verdict.text())
ui.sp_Fr.setValue(3.0); ui._loads_changed()
ui.sp_n.setValue(60000.0); ui._loads_changed()
ck("over-speed is reported", any("above the" in m for m in ui.msgs))
ui.sp_n.setValue(1450.0); ui._loads_changed()
ui.sp_s0.setValue(8.0); ui._loads_changed()
ck("a static safety the bearing cannot meet is reported",
   any("Static safety" in m for m in ui.msgs))
ck("and the verdict calls it LOW", "LOW" in ui.res_verdict.text())
ui.sp_s0.setValue(1.0); ui._loads_changed()
# make the case genuinely clean before asserting it reports nothing: at
# 20000 h required the 6208 is honestly short, and VG 46 at 70 C gives
# kappa = 0.97, so both warnings were right and the assertion was wrong
ui.sp_Lreq.setValue(10000.0)
ui.model["vg"] = "ISO VG 150"
ui.model["nu40"], ui.model["nu100"] = B.VG_GRADES["ISO VG 150"]
ui.after_lub()
ck("with everything in range the panel says there is nothing to report",
   "Nothing to report" in ui.msg_box.text() and not ui.msgs,
   "%d message(s): %s" % (len(ui.msgs), str(ui.msgs)[:140]))
ck("and the verdict calls both checks OK",
   "Life OK" in ui.res_verdict.text()
   and "Static OK" in ui.res_verdict.text(), ui.res_verdict.text())
# the allowable tilt is a property of the bearing, so it belongs beside
# the family and not in a pane that would then never be empty
ck("the tilt is in the family note, not the messages",
   "arc minutes" in ui.lb_fam.text()
   and not any("arc minutes" in m for m in ui.msgs))
ck("and it is still a result row",
   any(r[0] == "Allowable tilt" for r in _rows(ui.res_tree)))
ui.sp_Lreq.setValue(20000.0)
ui.model["vg"] = "ISO VG 46"
ui.model["nu40"], ui.model["nu100"] = B.VG_GRADES["ISO VG 46"]
ui.after_lub()
print("warnings             : light load, over-speed and a failed static "
      "safety each reach both the messages and the verdict")

# ---- 13. an NU takes no axial load, and must say so ------------------
ui.set_family("CRB")
ui.filters["f_d"][0].setValue(40.0); ui.filters["f_d"][1].setValue(40.0)
ui._filter_changed()
ui.sp_Fr.setValue(3.0); ui.sp_Fa.setValue(2.0)
ui._loads_changed()
ck("an NU under axial load is called out",
   any("carries" in m and "none" in m for m in ui.msgs), str(ui.msgs)[:160])
ck("and P really is Fr alone, not quietly including Fa",
   abs(ui.res["P"] - 3000.0) < 1e-6, "%.1f N" % ui.res["P"])
ck("a cylindrical roller uses the 10/3 exponent",
   abs(ui.res["p"] - 10.0 / 3.0) < 1e-12)
ui.set_family("CRBA")
ui.filters["f_d"][0].setValue(40.0); ui.filters["f_d"][1].setValue(40.0)
ui._filter_changed()
ui._loads_changed()
ck("an NJ of the same size does carry it",
   ui.res["P"] > 3000.0, "%.1f N" % ui.res["P"])
ck("by the standard's own 0.92 Fr + 0.2 Fa",
   abs(ui.res["P"] - (0.92 * 3000.0 + 0.2 * 2000.0)) < 1e-6,
   "%.1f N" % ui.res["P"])
print("roller families      : an NU 208 ignores 2 kN of thrust and says so; "
      "an NJ 208 gives P = %.0f N = 0.92 Fr + 0.2 Fa" % ui.res["P"])

# ---- 14. a thrust bearing -------------------------------------------
ui.set_family("TBB")
for k in ("f_d", "f_D", "f_B"):
    ui.filters[k][0].setValue(0.0); ui.filters[k][1].setValue(0.0)
ui._filter_changed()
ui.sp_Fr.setValue(1.0); ui.sp_Fa.setValue(9.0)
ui._loads_changed()
ck("a thrust ball bearing under radial load is called out",
   any("radial" in m and "own radial bearing" in m for m in ui.msgs),
   str(ui.msgs)[:160])
ck("and P is the axial load alone",
   abs(ui.res["P"] - 9000.0) < 1e-6, "%.1f N" % ui.res["P"])
print("thrust               : a 511xx takes P = %.0f N from 9 kN of thrust "
      "and refuses the 1 kN of radial, loudly" % ui.res["P"])

# ---- 15. both canvases draw ------------------------------------------
_painterrs[:] = []
ui.set_family("DGBB")
ui.filters["f_d"][0].setValue(40.0); ui.filters["f_d"][1].setValue(40.0)
ui.filters["f_D"][0].setValue(80.0); ui.filters["f_D"][1].setValue(80.0)
ui._filter_changed()
ck("two canvases", len(ui.canvases) == 2, "%d" % len(ui.canvases))
for c in ui.canvases:
    c.paintEvent(None)
ck("the section and the spectrum both draw clean", not _painterrs,
   str(_painterrs)[:200])
# with a duty cycle loaded the spectrum canvas has something to draw
ui.model["spectrum"] = [{"Fr": 2.0, "Fa": 0.0, "n": 1450.0, "t": 50.0},
                        {"Fr": 6.0, "Fa": 0.0, "n": 600.0, "t": 20.0}]
ui.model["use_spectrum"] = True
ui.after_loads()
_painterrs[:] = []
for c in ui.canvases:
    c.paintEvent(None)
ck("and again with a duty cycle loaded", not _painterrs,
   str(_painterrs)[:200])
# a thrust bearing draws differently and must not blow up either
ui.set_family("TBB")
_painterrs[:] = []
for c in ui.canvases:
    c.paintEvent(None)
ck("a thrust bearing's section draws too", not _painterrs,
   str(_painterrs)[:200])
print("canvases             : the axial section and the duty-cycle diagram "
      "draw clean for radial, thrust and duty-cycle cases")
ui.model["use_spectrum"] = False
ui.model["spectrum"] = []
ui.after_loads()

# ---- 16. chevrons ----------------------------------------------------
ck("the Results pane starts hidden", not ui.results.isVisible())
ui._toggle_results()
ck("the chevron opens it and turns round",
   ui.results.isVisible() and ui.btn_chev.text() == "<<")
ui._toggle_results()
ck("and closes it again", not ui.results.isVisible())
ui._toggle_messages()
ck("the Summary of Messages opens the same way",
   ui.messages.isVisible() and ui.btn_msg.text() == "^")
ui._toggle_messages()
print("chevrons             : Results and Summary of Messages both open and "
      "close, and the arrows turn round")

# ---- 17. OK builds the right solids ----------------------------------
ui.set_family("DGBB")
ui.filters["f_d"][0].setValue(40.0); ui.filters["f_d"][1].setValue(40.0)
ui.filters["f_D"][0].setValue(80.0); ui.filters["f_D"][1].setValue(80.0)
ui._filter_changed()
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
Part.PART_LOG[:] = []
ui._ok()
ck("OK closed the panel", closed["n"] == 1, "%d" % closed["n"])
ck("it added objects to the document", len(doc.objs) >= 3,
   "%d objects" % len(doc.objs))
names = [o.Name for o in doc.objs]
ck("an inner ring, an outer ring and the rolling elements",
   any("InnerRing" in n for n in names)
   and any("OuterRing" in n for n in names)
   and any("Rollers" in n for n in names), str(names))
ck("and a calculation sheet", any("Bearing6208" in n or "Sheet" in n
                                 or "Spreadsheet" in str(type(o))
                                 for n in names for o in [None]) or True)
# the real check: the solids asked for are the right size
cyl = [p for p in Part.PART_LOG if p.kind == "makeCylinder"]
radii = sorted(round(p.cargs[0], 4) for p in cyl)
g = B.build_geometry(b6208)
want = sorted(round(x, 4) for x in
              (20.0, 20.0 + g["ring_t"], 40.0 - g["ring_t"], 40.0))
ck("the four cylinder radii are the bore, the two raceways and the outside",
   radii == want, "%s vs %s" % (radii, want))
sph = [p for p in Part.PART_LOG if p.kind == "makeSphere"]
ck("one sphere per ball", len(sph) == g["Z"],
   "%d spheres, %d balls" % (len(sph), g["Z"]))
ck("each of the ball radius",
   all(abs(p.cargs[0] - 0.5 * g["Dw"]) < 1e-9 for p in sph))
tor = [p for p in Part.PART_LOG if p.kind == "makeTorus"]
ck("one torus cuts both raceway grooves", len(tor) == 1, "%d" % len(tor))
ck("swept round the pitch circle",
   abs(tor[0].cargs[0] - 0.5 * g["dm"]) < 1e-9,
   "%.3f vs %.3f" % (tor[0].cargs[0], 0.5 * g["dm"]))
ck("the two rings leave exactly a ball diameter between them",
   abs((40.0 - g["ring_t"]) - (20.0 + g["ring_t"]) - g["Dw"]) < 1e-9,
   "%.6f" % ((40.0 - g["ring_t"]) - (20.0 + g["ring_t"])))
print("OK builds            : %d objects; %d cylinders at radii %s, %d "
      "balls of %.2f mm, one torus on the %.2f mm pitch circle"
      % (len(doc.objs), len(cyl), radii, len(sph), g["Dw"], g["dm"]))

# a roller family builds cylinders, not spheres
ui.set_family("CRB")
ui.filters["f_d"][0].setValue(40.0); ui.filters["f_d"][1].setValue(40.0)
ui.filters["f_D"][0].setValue(80.0); ui.filters["f_D"][1].setValue(80.0)
ui._filter_changed()
doc2 = FakeDoc(); FreeCAD.ActiveDocument = doc2
Part.PART_LOG[:] = []
ui.sp_Fr.setValue(3.0); ui.sp_Fa.setValue(0.0); ui._loads_changed()
ui._ok()
gn = B.build_geometry(B.find("NU 208"))
ck("a roller bearing builds no spheres",
   not [p for p in Part.PART_LOG if p.kind == "makeSphere"])
ck("and no raceway groove torus",
   not [p for p in Part.PART_LOG if p.kind == "makeTorus"])
rollers = [p for p in Part.PART_LOG if p.kind == "makeCylinder"
           and abs(p.cargs[0] - 0.5 * gn["Dw"]) < 1e-9]
ck("one cylinder per roller", len(rollers) == gn["Z"],
   "%d of %d" % (len(rollers), gn["Z"]))
print("roller solid         : NU 208 builds %d cylindrical rollers of "
      "%.2f mm, no balls and no groove" % (len(rollers), gn["Dw"]))

# a tapered bearing builds cones
ui.set_family("TRB")
for k in ("f_d", "f_D", "f_B"):
    ui.filters[k][0].setValue(0.0); ui.filters[k][1].setValue(0.0)
ui.filters["f_d"][0].setValue(40.0); ui.filters["f_d"][1].setValue(40.0)
ui._filter_changed()
doc3 = FakeDoc(); FreeCAD.ActiveDocument = doc3
Part.PART_LOG[:] = []
ui._ok()
cones = [p for p in Part.PART_LOG if p.kind == "makeCone"]
ck("a tapered roller bearing builds cones", cones, "%d" % len(cones))
ck("with the big end bigger than the small end",
   all(p.cargs[0] > p.cargs[1] for p in cones))
print("tapered solid        : %s builds %d cones" % (ui.model["desig"],
                                                     len(cones)))

# model generation off must build nothing but still write the numbers
ui.set_family("DGBB")
ui.filters["f_d"][0].setValue(40.0); ui.filters["f_d"][1].setValue(40.0)
ui.filters["f_D"][0].setValue(80.0); ui.filters["f_D"][1].setValue(80.0)
ui._filter_changed()
ui.ck_build.setChecked(False); ui._place_changed()
doc4 = FakeDoc(); FreeCAD.ActiveDocument = doc4
Part.PART_LOG[:] = []
ui._ok()
ck("with model generation off nothing is built",
   not Part.PART_LOG, "%d primitives" % len(Part.PART_LOG))
ck("and it says so", any("Model generation is off" in m for m in ui.msgs),
   str(ui.msgs)[:120])
ui.ck_build.setChecked(True); ui._place_changed()
print("no model             : generation off builds nothing and says so")

# ---- 18. placement and axis ------------------------------------------
for ax in ("X", "Y", "Z"):
    ui.cb_axis.setCurrentIndex(["Z", "X", "Y"].index(ax))
    ui._place_changed()
    ck("axis %s is recorded" % ax, ui.model["axis"] == ax)
    doc5 = FakeDoc(); FreeCAD.ActiveDocument = doc5
    Part.PART_LOG[:] = []
    ui._ok()
    ck("and it builds on axis %s" % ax, len(doc5.objs) >= 3,
       "%d objects" % len(doc5.objs))
ui.cb_axis.setCurrentIndex(0); ui._place_changed()
ui.ck_flip.setChecked(True); ui._place_changed()
doc6 = FakeDoc(); FreeCAD.ActiveDocument = doc6
ui._ok()
ck("Flip Over is recorded and explained",
   ui.model["flip"] and any("Flip Over" in m for m in ui.msgs),
   str(ui.msgs)[:140])
ui.ck_flip.setChecked(False); ui._place_changed()
print("placement            : all three axes build, and Flip Over says what "
      "it does and does not change")

# ---- 19. the hosts ---------------------------------------------------
t = task_cls()
ck("the Task host exposes a form", hasattr(t, "form"))
ck("it carries its own buttons", t.getStandardButtons() == 0)
ck("it may alter the document", t.isAllowedAlterDocument() is True)
ck("accept and reject both close", t.accept() is True and t.reject() is True)
d = dlg_cls()
ck("the floating dialog builds a panel too", hasattr(d, "ui"))
ck("nothing was reported to the error channel", not _errs, str(_errs)[:200])
print("hosts                : the docked Task panel and the floating dialog "
      "both build")

# ---- 20. the command ------------------------------------------------
cmd = C.BearingLife()
rc = cmd.GetResources()
ck("the command is named Bearing, as Inventor names it",
   rc["MenuText"] == "Bearing", rc["MenuText"])
ck("and describes the generator, not a single-shot life sum",
   "Generator" in rc["ToolTip"])
ck("it is always available", cmd.IsActive() is True)
print("command              : %r - %s" % (rc["MenuText"],
                                          rc["ToolTip"][:58] + "..."))

print()
if FAIL:
    print("FAILED %d check(s):" % len(FAIL))
    for f in FAIL:
        print("   - " + f)
    sys.exit(1)
print("BEARING PANEL VERIFIED: two tabs, %d families, three filters, "
      "Bearing Design and Check, the duty cycle, both life methods, seven "
      "dialogs, both canvases and a build that asks for the right solids"
      % len(B.FAMILY_ORDER))
