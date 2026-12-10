"""Bolted Connection Component Generator panel test: build the real panel
against the Qt stand-in and check it is the generator Inventor's is,
control for control - the Design, Calculation and Fatigue Calculation
tabs and the two switches that turn them off, the connection type, the
four placements and the references each asks for, the thread, the
fastener stack with "Click to add a fastener", the Table and the Modify
Length/Hole dialogs, the Templates Library, the four strength
calculations, the material groups that lock their fields, the factor
tables, the More Options diameters, the fatigue tab with its dialogs and
Haigh diagram, the Results pane, the Summary of Messages, and an OK and an
Apply that build the right solids in the right places.

Run from the repository root:
    python3 DynFrame/tests/test_bolt_panel.py

The mechanics are validated in validate.py; what can only be caught here
is a panel that parses but cannot be opened, a placement that picks
nothing, a fastener list that offers the wrong parts, a database row that
does not lock its fields, a design that is not taken back into the
fields, a dialog whose OK changes nothing, or a builder that puts the
bolt somewhere other than where the hole is.
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qtstub import (W, Vis, Tabs, Tree, TreeItem, Radio, FreeCAD,  # noqa
                    FreeCADGui, FakeDoc, FakeObj, Shape)            # noqa
import Part
PART_LOG = Part.PART_LOG

import dynframe_commands as C
import dynframe_bolt as B

_errs = []
C.err = lambda *a: _errs.append(" ".join(str(x) for x in a))
C.info = lambda *a: None
_painterrs = []
FreeCAD.Console.PrintError = lambda *a: _painterrs.append(
    " ".join(str(x) for x in a))

ui_cls, task_cls, dlg_cls = C._bc_classes()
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


ALL = _texts(_walk(ui.root))


def items(cb):
    return [cb.itemText(i) for i in range(cb.count())]


def rows():
    return ui.res["rows"]


def stack_rows():
    t = ui.stack_tree
    return [t.topLevelItem(i).text(0) for i in range(t.topLevelItemCount())]


def row_item(text_start):
    t = ui.stack_tree
    for i in range(t.topLevelItemCount()):
        it = t.topLevelItem(i)
        if it.text(0).startswith(text_start):
            return it
    return None


V = FreeCAD.Vector


# ---- a fake 3D selection: the classes are NAMED as FreeCAD's are,
# because the panel tells a plane from a cylinder by the class name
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

    def normalAt(s, u, v):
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


class _Shp(object):
    def __init__(s, faces=(), edges=(), vertexes=()):
        s.Faces = list(faces)
        s.Edges = list(edges)
        s.Vertexes = list(vertexes)


class _Obj(object):
    def __init__(s, label, shape=None, typ="Part::Feature"):
        s.Label = s.Name = label
        s.TypeId = typ
        s.Shape = shape if shape is not None else _Shp()


class _SelEx(object):
    def __init__(s, obj, subs, names=None):
        s.Object = obj
        s.SubObjects = list(subs)
        s.SubElementNames = names or ["Sub%d" % (i + 1)
                                      for i in range(len(subs))]


def select(*sels):
    FreeCADGui.Selection.getSelectionEx = lambda: list(sels)


# Two steel plates, 18 mm and 12 mm, on top of each other: the top face at
# z = 30 faces up, the bottom face at z = 0 faces down. Four holes of
# 11 mm on a 40 x 30 rectangle, the first at (20, 15).
TOP = _Obj("PlateTop")
BOT = _Obj("PlateBottom")
HOLES = [(20.0, 15.0), (60.0, 15.0), (20.0, 45.0), (60.0, 45.0)]
for (x, y) in HOLES:
    TOP.Shape.Edges.append(_CEdge((x, y, 30.0), (0, 0, 1), 5.5))
    TOP.Shape.Edges.append(_CEdge((x, y, 12.0), (0, 0, 1), 5.5))
    TOP.Shape.Faces.append(_CFace((x, y, 20.0), (0, 0, 1), 5.5))
TOP.Shape.Edges.append(_CEdge((40.0, 30.0, 30.0), (0, 0, 1), 9.0))
FACE_TOP = _Face((40.0, 30.0, 30.0), (0, 0, 1))
FACE_BOT = _Face((40.0, 30.0, 0.0), (0, 0, -1))
FACE_MID = _Face((40.0, 30.0, 12.0), (0, 0, 1))


def place_concentric(hole=0):
    ui.cb_place.setCurrentIndex(B.PLACEMENTS.index(B.PLACE_CONCENTRIC))
    select(_SelEx(TOP, [FACE_TOP], ["Face6"]))
    ui._pick_start()
    x, y = HOLES[hole]
    select(_SelEx(TOP, [_CEdge((x, y, 30.0), (0, 0, 1), 5.5)], ["Edge3"]))
    ui._pick_ref(0)
    select(_SelEx(BOT, [FACE_BOT], ["Face5"]))
    ui._pick_end()
    select()


def reset(**kw):
    """Back to the generator's defaults (plus overrides) with no
    references picked, so one section cannot stand on another's edits."""
    m = B.defaults()
    m.update({"stack": [], "length": None, "len_custom": False,
              "hole_fit": "Normal", "td_user": None, "hd_user": None,
              "follow": False, "o1": None, "o2": None})
    m.update(kw)
    ui.model.clear()
    ui.model.update(m)
    ui.place.clear()
    ui._L_user_off = False
    ui.tabs.setCurrentIndex(0)
    ui._sync_widgets()
    ui.calculate()


def add(fid, slot):
    """Add a fastener the way a person does: the list behind "Click to
    add a fastener", filtered, the row picked, OK."""
    d = ui.add_dlg_make(slot)
    ids = [f["id"] for f in d.items]
    ck("%s is offered at the %s" % (fid, slot), fid in ids, ids)
    if fid in ids:
        d.lst.setCurrentRow(ids.index(fid))
        d._accept()


def full_stack():
    add("ISO 4017", "top")
    add("ISO 7089", "top")
    add("ISO 7089", "bottom")
    add("ISO 4032", "bottom")


# 1 --------------------------------------------------------------- frame
ck("three tabs, named as the generator names them",
   [ui.tabs.tabText(i) for i in range(ui.tabs.count())]
   == ["Design", "Calculation", "Fatigue Calculation"])
ck("the floating dialog is the Bolted Connection Component Generator",
   dlg_cls().windowTitle() == "Bolted Connection Component Generator")
ck("Enables/disables calculation is a switch, on",
   ui.btn_calc_on._tip == "Enables/disables calculation"
   and ui.btn_calc_on.isChecked())
ck("Enables/disables fatigue calculation is on the Calculation tab, off",
   ui.btn_fat_on._tip == "Enables/disables fatigue calculation"
   and not ui.btn_fat_on.isChecked()
   and not ui.tabs.isTabEnabled(2) and ui.tabs.isTabEnabled(1))
for name in ("Calculate", "OK", "Cancel", "Apply", "Type", "Placement",
             "Thread", "Diameter", "Loads", "Plates Material",
             "Joint Properties", "Bolt", "Bolt Material",
             "Strength Ratios", "Templates Library", "Results",
             "Summary of Messages", "Calculation Parameters",
             "Endurance Limit Calculation Parameters"):
    ck("the panel carries %r" % name, any(name == t for t in ALL))
ck("the Results and the Summary start hidden behind their chevrons",
   not ui.results.isVisible() and not ui.messages.isVisible())
ck("it opens passing a check of M10 class 8.8",
   ui.res["ok"] and ui.model["thread"] == "M10"
   and ui.model["calc"] == B.CALC_CHECK)
print("frame                : three tabs, the two switches, the chevrons "
      "and the Calculate / OK / Cancel / Apply row")


# 2 ---------------------------------------------------------- Design tab
ck("Type: Through All and Blind Connection, one of them on",
   sorted(ui.btn_conn) == sorted(B.CONN_TYPES)
   and ui.btn_conn[B.CONN_THROUGH].isChecked()
   and not ui.btn_conn[B.CONN_BLIND].isChecked())
ck("Placement: Linear, Concentric, On Point and By Hole",
   items(ui.cb_place) == ["Linear", "Concentric", "On Point", "By Hole"])
for pl, want, dist in ((B.PLACE_LINEAR, ["Linear Edge 1", "Linear Edge 2"],
                        True),
                       (B.PLACE_CONCENTRIC, ["Circular Reference"], False),
                       (B.PLACE_POINT, ["Point"], False),
                       (B.PLACE_HOLE, ["Existing Hole"], False)):
    ui.cb_place.setCurrentIndex(B.PLACEMENTS.index(pl))
    shown = [w["btn"].text() for w in ui.ref_w if w["btn"].isVisible()]
    ck("%s asks for %s" % (pl, want), shown == want, shown)
    ck("%s %s the 3D-grip distances" % (pl, "shows" if dist else "hides"),
       all(w["sp"].isVisible() == dist for w in ui.ref_w
           if w["btn"].isVisible()))
    ck("Follow Pattern is %s for %s" % ("hidden" if pl == B.PLACE_LINEAR
                                        else "there", pl),
       ui.ck_follow.isVisible() == (pl != B.PLACE_LINEAR))
ck("the start plane comes first and the termination last",
   ui.btn_start.text() == "Start Plane" and ui.btn_end.text() == "Termination")
ui.btn_conn[B.CONN_BLIND].setChecked(True)
ck("Blind Connection turns Termination into Blind Start Plane",
   ui.model["conn"] == B.CONN_BLIND
   and ui.btn_end.text() == "Blind Start Plane"
   and not ui.btn_conn[B.CONN_THROUGH].isChecked())
ui.btn_conn[B.CONN_BLIND].setChecked(False)
ck("clicking the one that is on leaves it on",
   ui.model["conn"] == B.CONN_BLIND and ui.btn_conn[B.CONN_BLIND].isChecked())
ui.btn_conn[B.CONN_THROUGH].setChecked(True)
ck("Thread: ISO Metric profile and ANSI Unified Screw Threads",
   items(ui.cb_ttype) == [B.THREAD_ISO, B.THREAD_UN])
ck("the diameters are nominal sizes, M3 to M64",
   items(ui.cb_dia)[0] == "3 mm" and items(ui.cb_dia)[-1] == "64 mm"
   and ui.cb_dia.currentText() == "10 mm", items(ui.cb_dia)[:3])
ck("the Calculation tab shows the same thread", items(ui.cb_dia2)
   == items(ui.cb_dia) and ui.cb_dia2.currentText() == "10 mm"
   and ui.ed_p.text() == "1.5")
ui.cb_dia2.setCurrentIndex(items(ui.cb_dia2).index("16 mm"))
ck("one thread shown twice: choosing it on either tab moves both",
   ui.model["thread"] == "M16" and ui.cb_dia.currentText() == "16 mm"
   and ui.ed_p.text() == "2")
ui.cb_ttype.setCurrentIndex(1)
ck("ANSI keeps the nearest size and shows it in inches",
   ui.model["thread"] == "5/8-11 UNC" and ui.cb_dia.currentText()
   == "5/8 in" and "#10" in items(ui.cb_dia), ui.model["thread"])
ui.cb_ttype.setCurrentIndex(0)
ck("and back to ISO the nearest again", ui.model["thread"] == "M16")
reset()
print("design tab           : the two types, the four placements and the "
      "references each asks for, the thread shown on both tabs")


# 3 ------------------------------------------------------------- placement
ck("with no placement the list says what is missing, and offers nothing",
   stack_rows() and stack_rows()[0].startswith("Specify the placement")
   and "Start Plane" in stack_rows()[0]
   and not any("Click to add" in x for x in stack_rows()), stack_rows())
ck("and the Summary says so", any("Placement: pick Start Plane" in x
                                  for x in ui.msgs), ui.msgs)
ui.cb_place.setCurrentIndex(B.PLACEMENTS.index(B.PLACE_CONCENTRIC))
select()
ui._pick_start()
ck("a pick with nothing selected asks for a face",
   any("planar face" in x for x in ui.msgs), ui.msgs)
select(_SelEx(TOP, [_CFace((0, 0, 0), (0, 0, 1), 3.0)]))
ui._pick_start()
ck("a cylindrical face is not a start plane", "start" not in ui.place)
place_concentric(0)
st = ui.place_state()
ck("start, circle and termination place it: 30 mm of grip, downwards",
   st["ok"] and abs(st["grip"] - 30.0) < 1e-12
   and abs(st["axis"][2] + 1.0) < 1e-12, st)
ck("at the circle's centre", abs(st["centers"][0][0] - 20.0) < 1e-12
   and abs(st["centers"][0][1] - 15.0) < 1e-12
   and abs(st["centers"][0][2] - 30.0) < 1e-12, st["centers"])
ck("the functional width follows the grip, grey, From placement ticked",
   ui.model["L"] == 30.0 and ui.ck_L.isChecked() and ui.sp_L.isReadOnly()
   and ui.sp_L.value() == 30.0)
ck("the list now offers fasteners",
   any(x == "Click to add a fastener" for x in stack_rows()), stack_rows())
ck("and shows the clearance hole through the grip",
   any(x.startswith("Clearance hole ISO 273 normal, 11 mm - through 30 mm")
       for x in stack_rows()), stack_rows())
ck("Follow Pattern defaults on when the circle has a pattern",
   ui.model["follow"] and ui.ck_follow.isEnabled()
   and len(st["centers"]) == 4, len(st["centers"]))
ck("the far face's edges are the same holes, counted once",
   ui.pattern_count() == 4, ui.pattern_count())
ck("with z = 4 the placement and the calculation agree",
   not any("puts 4 bolts in" in x for x in ui.msgs), ui.msgs)
ui.ck_follow.setChecked(False)
ck("Follow Pattern off: the one picked", len(ui.place_state()["centers"]) == 1)
ui.sp_z.setValue(2)
ui.ck_follow.setChecked(True)
ck("a pattern of 4 against z = 2 is said",
   any("puts 4 bolts in" in x and "z = 2" in x for x in ui.msgs), ui.msgs)
select(_SelEx(BOT, [_Face((0, 0, 0), (1, 0, 0))]))
ui._pick_end()
ck("a termination not parallel to the start is refused with the angle",
   not ui.place_state()["ok"]
   and "not parallel" in ui.place_state().get("why", ""))
select(_SelEx(BOT, [FACE_BOT]))
ui._pick_end()
ui.ck_L.setChecked(False)
ui.sp_L.setValue(25.0)
ck("clearing From placement hands the width back to be typed",
   ui.model["L"] == 25.0 and not ui.sp_L.isReadOnly()
   and any("typed" in x and "30 mm thick" in x for x in ui.msgs), ui.msgs)
reset()
print("placement            : start plane, circular edge and termination "
      "give the grip and the centre; the pattern of four is found and "
      "the far face's edges are not counted twice")


# 4 ------------------------------------------------------------- the stack
place_concentric(0)
d = ui.add_dlg_make("top")
ck("Click to add a fastener at the top offers the bolts first",
   sorted(f["cat"] for f in d.items) == sorted(
       [B.CAT_HEX, B.CAT_HEX, B.CAT_SOCKET]), [f["id"] for f in d.items])
ck("filtered by Standard and Category",
   items(d.cb_std) == ["All", "ISO"] and "Socket Head Bolts" in items(
       d.cb_cat))
d.cb_cat.setCurrentIndex(items(d.cb_cat).index("Socket Head Bolts"))
ck("a category narrows the list", [f["id"] for f in d.items]
   == ["ISO 4762"], [f["id"] for f in d.items])
d = ui.add_dlg_make("bottom")
ck("at the bottom: washers and nuts", sorted(set(f["cat"] for f in d.items))
   == sorted([B.CAT_WASHER, B.CAT_NUT]))
full_stack()
ck("bolt, washer | holes | washer, nut",
   [(x["id"], x["slot"]) for x in ui.model["stack"]] == [
       ("ISO 4017", "top"), ("ISO 7089", "top"), ("ISO 7089", "bottom"),
       ("ISO 4032", "bottom")], ui.model["stack"])
ck("the bolt is fitted: the shortest ISO length through the stack",
   ui.bolt_length() == 50.0, ui.bolt_length())
sr = stack_rows()
ck("the list reads top to bottom with the hole between",
   sr[0].startswith("ISO 4017 M10 x 50") and sr[1].startswith("ISO 7089")
   and sr[2] == "Click to add a fastener"
   and sr[3].startswith("Clearance hole") and sr[4].startswith("ISO 7089")
   and sr[5].startswith("ISO 4032 M10") and len(sr) == 6, sr)
ck("nothing is offered under the nut", not B.offered(
    "bottom", ui.model["stack"], ui.model))
ui.stack_tree.setCurrentItem(row_item("ISO 4017"))
ck("a fastener row lights the three buttons",
   ui.btn_more.isEnabled() and ui.btn_change.isEnabled()
   and ui.btn_delete.isEnabled())
t = ui.table_dlg_make(0)
ls = [t.tree.topLevelItem(i).text(2) for i in range(t.tree.topLevelItemCount())]
ck("the Table dialog lists the lengths an M10 comes in, 2d to 10d",
   ls[0] == "20" and ls[-1] == "100" and "50" in ls, ls)
ck("and has the current one selected", t.tree.currentItem() is not None
   and t.tree.currentItem().text(2) == "50")
t.tree.setCurrentItem(t.tree.topLevelItem(ls.index("60")))
t._accept()
ck("picking 60 in the Table sets the length", ui.bolt_length() == 60.0
   and ui.model["length"] == 60.0 and not ui.model["len_custom"])
ui.stack_tree.setCurrentItem(row_item("ISO 4017"))
opened = []
ui.len_dlg_make, _keep = (lambda: opened.append("len") or _keep()), \
    ui.len_dlg_make
ui.table_dlg_make, _keep_t = (lambda i: opened.append("table") or
                              _keep_t(i)), ui.table_dlg_make
ui._row_more(alt=True)
ui._row_more(alt=False)
ui._row_double(row_item("ISO 4017"))
ck("Alt + ... on a bolt is Modify Length/Hole; ... alone the Table; a "
   "double-click the length", opened == ["len", "table", "len"], opened)
ui.len_dlg_make, ui.table_dlg_make = _keep, _keep_t
L = ui.len_dlg_make()
ck("Modify Length/Hole lists the bolt's lengths",
   items(L.cb_len)[0] == "20" and L.cb_len.currentText() == "60")
L.ck_custom.setChecked(True)
L.sp_len.setValue(47.5)
L._accept()
ck("a Custom Length is taken and shown green",
   ui.bolt_length() == 47.5 and ui.model["len_custom"]
   and "green" in row_item("ISO 4017").toolTip(0))
ui.set_length(40.0, custom=False)
ck("a length the stack does not fit is said",
   any("40 mm bolt is short" in x and "45.4" in x for x in ui.msgs),
   ui.msgs)
ui.stack_tree.setCurrentItem(row_item("Clearance hole"))
ck("a hole row lights only ...", ui.btn_more.isEnabled()
   and not ui.btn_change.isEnabled() and not ui.btn_delete.isEnabled())
H = ui.hole_dlg_make("clear")
ck("Modify Hole: Close, Normal, Loose, the designation and the driven "
   "diameter", items(H.cb_type) == ["Close", "Normal", "Loose"]
   and H.ed_d.text() == "11" and H.ed_d.isReadOnly()
   and "ISO 273" in H.lbl_des.text())
H.cb_type.setCurrentIndex(0)
ck("Close shows 10.5 before OK", H.ed_d.text() == "10.5")
H._accept()
ck("and OK takes it into the hole row", ui.model["hole_fit"] == "Close"
   and row_item("Clearance hole ISO 273 close, 10.5 mm") is not None,
   stack_rows())
i_w = [i for i, x in enumerate(ui.model["stack"]) if x["slot"] == "top"
       and x["kind"] == "washer"][0]
dch = ui.add_dlg_make(None, replace=i_w)
ck("the change button offers washers for a washer",
   [f["id"] for f in dch.items] == ["ISO 7089", "ISO 7092"])
dch.lst.setCurrentRow(1)
dch._accept()
ck("and swaps it in place", ui.model["stack"][i_w]["id"] == "ISO 7092")
ui.delete_fastener([i for i, x in enumerate(ui.model["stack"])
                    if x["kind"] == "nut"][0])
ck("deleting the nut leaves the rest and says the nut is missing",
   len(ui.model["stack"]) == 3 and any("no nut" in x for x in ui.msgs))
ui.delete_fastener(0)
ck("deleting the bolt deletes every fastener with it",
   ui.model["stack"] == [] and any("every fastener with it" in x
                                   for x in ui.msgs), ui.msgs)
ui.btn_conn[B.CONN_BLIND].setChecked(True)
place_concentric(0)
select(_SelEx(BOT, [FACE_MID]))
ui._pick_end()
add("ISO 4762", "top")
add("ISO 7089", "top")
ck("a blind connection offers nothing below the holes",
   not any(x == "Click to add a fastener" for x in stack_rows()[3:])
   and B.offered("bottom", ui.model["stack"], ui.model) == [])
ck("and a threaded hole after the clearance hole",
   any(x.startswith("Threaded hole M10 x 1.5") for x in stack_rows()),
   stack_rows())
st = ui.place_state()
ck("its grip is the 18 mm top plate, down to the blind start plane",
   abs(st["grip"] - 18.0) < 1e-12, st)
# by hand: 18 mm of plate and a 2 mm washer under the head, then 1 d of
# engagement in steel - 30 mm, which is an ISO 888 length
ck("the socket screw reaches 1 d into the steel: M10 x 30",
   ui.bolt_length() == 30.0
   and ui.bolt_length() == B.fit_length(ui.model, ui.model["stack"],
                                        18.0)[0], ui.bolt_length())
Hh = ui.hole_dlg_make("thread")
# 10 mm of screw inside the blind plate; the thread runs 2 p past its end
# and the drill 3 p past the thread
ck("Modify Hole for the threaded hole: depths, tap drill d - p",
   items(Hh.cb_type) == ["Threaded"] and not Hh.cb_type.isEnabled()
   and Hh.ed_d.text().startswith("8.5")
   and abs(Hh.sp_td.value() - 13.0) < 1e-9
   and abs(Hh.sp_hd.value() - 17.5) < 1e-9,
   (Hh.sp_td.value(), Hh.sp_hd.value()))
Hh.sp_td.setValue(20.0)
Hh.sp_hd.setValue(15.0)
Hh._accept()
ck("a hole shallower than its thread is raised to it, and said",
   ui.model["td_user"] == 20.0 and ui.model["hd_user"] == 20.0
   and any("cannot be tapped" in x for x in ui.msgs))
reset()
place_concentric(0)
ui.cb_ttype.setCurrentIndex(1)
ck("an ANSI thread has no library fasteners: the list says so",
   any("ISO metric M3 to M36" in x for x in stack_rows())
   and not any(x == "Click to add a fastener" for x in stack_rows()),
   stack_rows())
reset()
print("fastener stack       : the bolt first, washers under it, washers "
      "and the nut below; the Table, Modify Length/Hole, change and "
      "delete; a custom length shown green; a blind hole's depths")


# 5 -------------------------------------------------------------- Linear
ui.cb_place.setCurrentIndex(B.PLACEMENTS.index(B.PLACE_LINEAR))
select(_SelEx(TOP, [FACE_TOP]))
ui._pick_start()
select(_SelEx(TOP, [_LEdge((0, 0, 30), (80, 0, 30))], ["Edge1"]))
ui._pick_ref(0)
select(_SelEx(TOP, [_LEdge((0, 0, 30), (0, 60, 30))], ["Edge4"]))
ui._pick_ref(1)
select(_SelEx(BOT, [FACE_BOT]))
ui._pick_end()
st = ui.place_state()
ck("two edges and their distances place it: 1.5 holes from each by "
   "default (17 mm for an 11 mm hole)",
   st["ok"] and abs(st["centers"][0][0] - 17.0) < 1e-9
   and abs(st["centers"][0][1] - 17.0) < 1e-9
   and ui.ref_w[0]["sp"].value() == 17.0, st)
ui.ref_w[0]["sp"].setValue(12.0)
ui.ref_w[1]["sp"].setValue(25.0)
c = ui.place_state()["centers"][0]
ck("the distances move the centre, each from its own edge",
   abs(c[1] - 12.0) < 1e-9 and abs(c[0] - 25.0) < 1e-9, c)
select(_SelEx(TOP, [_LEdge((0, 60, 30), (80, 60, 30))]))
ui._pick_ref(1)
ck("two parallel edges are refused and say why",
   not ui.place_state()["ok"]
   and "parallel" in ui.place_state().get("why", ""))
select(_SelEx(TOP, [_CEdge((0, 0, 30), (0, 0, 1), 3.0)]))
ui._pick_ref(0)
ck("a circular edge is not a linear one",
   any("straight edge" in x for x in ui.msgs), ui.msgs)
reset()
print("linear               : two edges place the hole at the typed "
      "distances, 1.5 holes by default; parallel edges are refused")


# 6 ------------------------------------------------- On Point and By Hole
ui.cb_place.setCurrentIndex(B.PLACEMENTS.index(B.PLACE_POINT))
select(_SelEx(TOP, [FACE_TOP]))
ui._pick_start()
select(_SelEx(TOP, [_Vx((10, 10, 30)), _Vx((50, 10, 30)),
                    _Vx((90, 10, 30))]))
ui._pick_ref(0)
select(_SelEx(BOT, [FACE_BOT]))
ui._pick_end()
ck("three points: a connection at each by default",
   len(ui.place_state()["centers"]) == 3 and ui.model["follow"])
ui.ck_follow.setChecked(False)
ck("Follow Pattern off: the first", len(ui.place_state()["centers"]) == 1)
reset()
ui.cb_place.setCurrentIndex(B.PLACEMENTS.index(B.PLACE_HOLE))
select(_SelEx(TOP, [FACE_TOP]))
ui._pick_start()
ui.model["thread"] = "M16"
select(_SelEx(TOP, [_CFace((60, 45, 20), (0, 0, 1), 5.5)]))
ui._pick_ref(0)
ck("By Hole locks the largest diameter: an 11 mm hole takes M10",
   ui.model["thread"] == "M10" and items(ui.cb_dia)[-1] == "10 mm"
   and any("M16 was too big" in x for x in ui.msgs), ui.msgs)
select(_SelEx(BOT, [FACE_BOT]))
ui._pick_end()
st = ui.place_state()
ck("at the hole's axis, Follow Pattern off by default",
   st["ok"] and len(st["centers"]) == 1
   and abs(st["centers"][0][0] - 60.0) < 1e-12 and not ui.model["follow"])
ui.ck_follow.setChecked(True)
ck("Follow Pattern on: every hole of the pattern, the picked one first",
   len(ui.place_state()["centers"]) == 4
   and abs(ui.place_state()["centers"][0][0] - 60.0) < 1e-12)
ck("the hole row is the existing hole", any(
    x.startswith("Existing hole, 11 mm") for x in stack_rows()),
   stack_rows())
reset()
print("points and holes     : three points give three connections; By "
      "Hole takes the axis, caps the thread at M10 and follows the "
      "pattern of four")


# 7 ------------------------------------------------------ Templates Library
ck("More shows the Templates Library", not ui.tpl_box.isVisible())
ui._toggle_design_more()
ck("with Set, Add and Delete", ui.tpl_box.isVisible()
   and ui.btn_tset.text() == "Set" and ui.btn_tadd.text() == "Add"
   and ui.btn_tdel.text() == "Delete")
ck("Add waits for a complete placement", not ui.btn_tadd.isEnabled())
place_concentric(0)
full_stack()
ui._fill_templates()
ck("and is live once it is", ui.btn_tadd.isEnabled())
dt = ui.tpl_dlg_make()
ck("Template Description proposes a name", "M10" in dt.ed.text()
   and "ISO 4017" in dt.ed.text(), dt.ed.text())
dt.ed.setText("M10 through, washers both sides")
dt._accept()
ck("Add keeps it in the library", ui.templates() == [
    "M10 through, washers both sides"], ui.templates())
reset()
place_concentric(0)
ui.tpl_list.setCurrentRow(0)
ui.template_set()
ck("Set brings the stack back on a fresh connection",
   [x["id"] for x in ui.model["stack"]] == ["ISO 4017", "ISO 7089",
                                             "ISO 7089", "ISO 4032"]
   and ui.bolt_length() == 50.0)
ui._fill_templates()
ck("the library remembers the template last used",
   ui.tpl_list.currentRow() == 0)
dr = ui.tpl_dlg_make("M10 through, washers both sides")
dr.ed.setText("M10 standard")
dr._accept()
ck("a double-click renames it", ui.templates() == ["M10 standard"])
ui.tpl_list.setCurrentRow(0)
ui.template_delete()
ck("Delete removes it", ui.templates() == [])
reset()
print("templates            : Add once placed, Set on a new connection, "
      "the last one remembered, rename and Delete")


# 8 ------------------------------------------------------------ Calculation
ck("the four types of strength calculation",
   items(ui.cb_calc) == list(B.CALC_TYPES))
ui.tabs.setCurrentIndex(1)
top = ui.res_tree.topLevelItem(0)
labs = [top.child(i).text(0) for i in range(top.childCount())]
ck("the Results pane carries the generator's fourteen rows",
   len(labs) == 14 and labs[0] == "Thread Parameter (d)"
   and labs[5] == "Prestress Force (F_v)"
   and labs[-1] == "Thread Pressure (p_c)", labs)
vals = {top.child(i).text(0): top.child(i).text(1)
        for i in range(top.childCount())}
ck("every value is the engine's", vals["Prestress Force (F_v)"]
   == "%.5g" % B.check(ui.model)["rows"]["Fo"])
ui.sp_Fa.setValue(40000.0)
ck("a live edit checks what is there", ui.model["Fa"] == 40000.0
   and not ui.res["ok"] and "sig_red" in ui.res["fails"])
RED = "6a2b2b"
ck("the failing rows are red, and so are the fields that fail: the yield "
   "strength and the thread pressure, not the tightness factor",
   any(top.child(i).toolTip(0) == "fails"
       for top in [ui.res_tree.topLevelItem(0)]
       for i in range(top.childCount()))
   and RED in ui.sp_Sy.styleSheet() and RED in ui.sp_pA.styleSheet()
   and RED not in ui.sp_k.styleSheet(),
   (ui.sp_Sy.styleSheet(), ui.sp_pA.styleSheet(), ui.sp_k.styleSheet()))
ui.sp_Fa.setValue(20000.0)
ck("and lose the red when the joint passes again, grey from the database",
   ui.res["ok"] and RED not in ui.sp_Sy.styleSheet()
   and "4a4e57" in ui.sp_Sy.styleSheet(), ui.sp_Sy.styleSheet())
ui.sp_Fa.setValue(40000.0)
ui.cb_calc.setCurrentIndex(0)
ck("choosing a design type does not design until Calculate",
   ui.model["thread"] == "M10" and any("runs when you press Calculate"
                                       in x for x in ui.msgs), ui.msgs)


def engine_design(calc):
    mm = dict(ui.model)
    mm["calc"] = calc
    return B.calculate(mm)[1]


want = engine_design(B.CALC_DIAMETER)
ui.calculate_button()
ck("Calculate runs Bolt Diameter Design and takes its thread (M12 here)",
   want["thread"] == "M12" and ui.model["thread"] == "M12" and ui.res["ok"]
   and ui.cb_dia.currentText() == "12 mm" and ui.ed_p.text() == "1.75"
   and "Bolt Diameter Design" in " ".join(ui.msgs),
   (ui.model["thread"], ui.msgs[:2]))
ui.cb_dia.setCurrentIndex(items(ui.cb_dia).index("10 mm"))
ui.cb_calc.setCurrentIndex(1)
want = engine_design(B.CALC_NUMBER)
ui.calculate_button()
ck("Bolt Number Design takes the bolt count (6 here)", ui.res["ok"]
   and want["z"] == 6 and ui.model["z"] == 6 and ui.sp_z.value() == 6,
   ui.model["z"])
ui.sp_z.setValue(4)
ui.cb_calc.setCurrentIndex(2)
want = engine_design(B.CALC_MATERIAL)
ui.calculate_button()
ck("Bolt Material Design takes the class (10.9 here), its strengths "
   "locked from the database",
   ui.res["ok"] and want["bolt"] == "Steel, class 10.9"
   and ui.model["bolt"] == "Steel, class 10.9"
   and ui.cb_bolt.currentText() == "Steel, class 10.9"
   and ui.model["Sy"] == 900.0 and ui.sp_Sy.value() == 900.0
   and ui.sp_Sy.isReadOnly(), ui.model["bolt"])
ui.sp_Fa.setValue(60000.0)
ui.cb_calc.setCurrentIndex(2)
ui.calculate_button()
ck("when no class passes it is said, and the class is left as it was",
   not ui.res["ok"] and ui.model["bolt"] == "Steel, class 10.9"
   and any("No class of the database passes" in x for x in ui.msgs),
   ui.msgs[:2])
reset()
ck("the bolt database locks the strengths, modulus and thread pressure",
   all(w.isReadOnly() for w in (ui.sp_Sy, ui.sp_E1, ui.sp_pA, ui.sp_Su)))
ui.ck_bolt.setChecked(False)
ck("clearing it hands them back", not any(
    w.isReadOnly() for w in (ui.sp_Sy, ui.sp_E1, ui.sp_pA, ui.sp_Su))
   and not ui.cb_bolt.isEnabled())
ui.sp_pA.setValue(100.0)
ck("a typed allowable pressure is used", ui.model["pA"] == 100.0
   and not ui.res["ok"] and "pc" in ui.res["fails"])
reset()
ui.cb_bolt.setCurrentIndex([r_["name"] for r_ in B.BOLT_MATERIALS].index(
    "Steel, class 10.9"))
ck("another class brings its strengths and its thread pressure",
   ui.model["Sy"] == 900.0 and ui.model["Su"] == 1000.0
   and ui.model["pA"] == 200.0 and ui.sp_pA.value() == 200.0)
ui.btn_conn[B.CONN_BLIND].setChecked(True)
ui.cb_plate.setCurrentIndex(2)
ck("blind in aluminium: the plate's modulus and the light-alloy pressure",
   ui.model["E2"] == 70000.0 and ui.sp_E2.isReadOnly()
   and ui.model["pA"] == 80.0, (ui.model["E2"], ui.model["pA"]))
reset()
print("calculation          : the four types, design only on Calculate "
      "and taken back into the fields; the material groups lock and hand "
      "back their fields; a blind joint bears on the plate's thread")


# 9 --------------------------------------------------------- factor tables
dj = ui.joint_fric_dlg_make()
ck("the joint friction table is the generator's, both columns",
   dj.tree.topLevelItemCount() == len(B.JOINT_FRICTION)
   and dj.tree.heads == ["Materials", "Non-lubricated", "Lubricated"])
dj.tree.setCurrentItem(dj.tree.topLevelItem(9))
dj.rb_lub.setChecked(True)
ck("a range is read at its low end for the joint", dj.value() == 0.4)
dj._accept()
ck("and goes into the field", ui.model["f"] == 0.4 and ui.sp_f.value()
   == 0.4)
dt1 = ui.thread_fric_dlg_make("f1")
dt1.tree.setCurrentItem(dt1.tree.topLevelItem(0))
ck("the thread friction is read at the middle of its range",
   abs(dt1.value() - 0.175) < 1e-12, dt1.value())
dt2 = ui.thread_fric_dlg_make("f2")
dt2.tree.setCurrentItem(dt2.tree.topLevelItem(2))
dt2.rb_lub.setChecked(True)
dt2._accept()
ck("the head friction table sets f2", abs(ui.model["f2"] - 0.095) < 1e-12,
   ui.model["f2"])
df = ui.force_dlg_make()
ck("Force Input Factor offers 1, 0.75, 0.5 and 0.25, each with its "
   "picture", [n for n, _rb in df.rbs] == [1.0, 0.75, 0.5, 0.25])
df.rbs[2][1].setChecked(True)
df._accept()
ck("and sets n", ui.model["n"] == 0.5 and ui.sp_n.value() == 0.5)
ck("which lowers the share the bolt sees", rows()["Phi"] < B.check(
    B.defaults())["rows"]["Phi"])
fr_dlg = ui.factors_dlg_make()
ck("Factors Reference explains k = 1 + Psi",
   fr_dlg.windowTitle() == "Factors Reference")
reset()
ui.sp_Ft.setValue(0.0)
ui.sp_k.setValue(0.9)
ck("k below 1 on an axial load opens the joint: k red, and said",
   not ui.res["ok"] and "open" in ui.res["fails"]
   and RED in ui.sp_k.styleSheet()
   and any("OPENS" in x for x in ui.msgs), ui.msgs)
ui.sp_Ft.setValue(4000.0)
ck("with the tangent force back it slips instead, k still red",
   "slip" in ui.res["fails"] and "open" not in ui.res["fails"]
   and RED in ui.sp_k.styleSheet()
   and any("SLIPS" in x for x in ui.msgs), ui.res["fails"])
reset()
print("factor tables        : joint friction at the low end, thread and "
      "head friction at the middle, the four force input factors, and "
      "an opening joint flagged")


# 10 ---------------------------------------------------------- More Options
ck("More Options starts hidden", not ui.more_box.isVisible())
ui._toggle_calc_more()
ck("and shows the mean and minimum bolt diameters, Auto ticked",
   ui.more_box.isVisible() and ui.ck_ds.isChecked() and ui.ck_dmin.isChecked()
   and ui.sp_ds.isReadOnly())
g = B.thread_of(ui.model)
ck("at the thread's own figures", abs(ui.sp_ds.value() - g["ds"]) < 1e-12
   and abs(ui.sp_dmin.value() - g["d3"]) < 1e-12)
ui.ck_dmin.setChecked(False)
ck("clearing Auto hands the field back at the thread's figure",
   not ui.sp_dmin.isReadOnly() and ui.model["dmin"] == g["d3"])
ui.sp_dmin.setValue(7.0)
ck("a reduced shank is calculated, and said", rows()["dmin"] == 7.0
   and any("reduced-shank" in x for x in ui.msgs))
ui.sp_dmin.setValue(12.0)
ck("a minimum diameter wider than the thread is refused",
   ui.res["fatal"] and any("cannot be wider" in x for x in ui.msgs))
reset()
print("more options         : d_s and d_min from the thread with Auto, "
      "typed when cleared, a wider-than-thread minimum refused")


# 11 --------------------------------------------------------------- Fatigue
ui.btn_fat_on.setChecked(True)
ck("the fatigue switch turns the tab on", ui.tabs.isTabEnabled(2)
   and ui.model["fat_on"] and ui.fres is not None)
ui.tabs.setCurrentIndex(2)
top = ui.res_tree.topLevelItem(0)
flabs = [top.child(i).text(0) for i in range(top.childCount())]
ck("the fatigue rows are the generator's",
   flabs[0] == "Corrected Endurance Limit (sigma_e)"
   and flabs[-1] == "Calculated Safety Degree (n_c)"
   and not any("Virtual Mean Stress" in x for x in flabs), flabs)
ck("the Calculation Parameters are filled, grey",
   ui.cp["sa"].text() == "%.5g" % ui.fres["rows"]["sa"]
   and ui.cp["sa"].isReadOnly())
ck("the defaults pass in fatigue", ui.fres["ok"], ui.fres["msgs"])
ck("only the Virtual Mean Stress method reads psi",
   not ui.sp_psi.isEnabled())
ui.cb_fmeth.setCurrentIndex(2)
ck("which brings its row and the field", ui.sp_psi.isEnabled()
   and "sF" in ui.fres["rows"])
ck("the Fluctuated load opens the lower load", not ui.sp_Fn.isEnabled())
ui.cb_load.setCurrentIndex(1)
ui.sp_Fn.setValue(10000.0)
ck("a fluctuating load halves the amplitude",
   ui.sp_Fn.isEnabled() and abs(ui.fres["rows"]["Fa"] - 5000.0) < 1e-9)
ds_ = ui.stroke_dlg_make()
ck("the stroke factor dialog lists the four ISO 6336-1 factors",
   ds_.tree.topLevelItemCount() == 4)
ds_.tree.setCurrentItem(ds_.tree.topLevelItem(2))
ds_._accept()
ck("and sets eta", ui.model["eta"] == 1.5 and ui.sp_eta.value() == 1.5)
dk = ui.ke_dlg_make()
dk.tree.setCurrentItem(dk.tree.topLevelItem(3))
dk._accept()
ck("k_e = 1/K from the thread table", abs(ui.model["ke"] - 1.0 / 3.0)
   < 1e-12)
dsf = ui.safety_dlg_make()
lo, hi = B.recommended_nf(ui.fres["rows"]["r"])
ck("Required Safety Degree offers the band for this joint's r",
   abs(dsf.sp.value() - 0.5 * (lo + hi)) < 1e-12, (lo, hi))
dsf.sp.setValue(9.0)
dsf._accept()
ck("a safety the joint cannot reach fails it, the field red",
   ui.model["nf"] == 9.0 and not ui.fres["ok"]
   and RED in ui.sp_nf.styleSheet()
   and any("below the 9 required" in x for x in ui.msgs), ui.msgs)
ui.cb_life.setCurrentIndex(0)
ck("a short life raises the strength the joint is allowed",
   ui.fres["rows"]["sf"] > ui.fres["rows"]["se"])
ui.ck_se.setChecked(False)
ck("clearing the endurance Auto hands the field back at 0.4 S_u",
   not ui.sp_se.isReadOnly() and ui.model["se_basic"] == 320.0)
reset()
print("fatigue              : the switch opens the tab; the three Haigh "
      "methods, the two load types, the stroke, K and safety dialogs, the "
      "life, and the endurance limit field")


# 12 ------------------------------------------------- calculation switched
ui.btn_calc_on.setChecked(False)
ck("calculation off: both calculation tabs off, nothing checked",
   not ui.tabs.isTabEnabled(1) and not ui.tabs.isTabEnabled(2)
   and ui.res is None and any("switched off" in x for x in ui.msgs))
reset()


# 13 ------------------------------------------------------------- the build
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
closed["n"] = 0
ui._ok()
ck("OK without a placement inserts nothing and stays open",
   doc.objs == [] and closed["n"] == 0
   and any("placement is not complete" in x for x in ui.msgs))
place_concentric(0)
ui.ck_follow.setChecked(False)
full_stack()
del PART_LOG[:]
ui._ok()
labels = [o.Label for o in doc.objs if o.TypeId == "Part::Feature"]
ck("OK builds the bolt, the washers, the nut and the hole tool",
   labels == ["ISO 4017 M10 x 50", "ISO 7089 - 10", "ISO 7089 - 10",
              "ISO 4032 M10", "ClearanceHoleTool"], labels)
grp = [o for o in doc.objs if o.TypeId == "App::DocumentObjectGroup"
       and o.Label.startswith("Bolted Connection")]
ck("in a group of its own, named for the thread",
   len(grp) == 1 and grp[0].Label == "Bolted Connection M10"
   and [x.Label for x in grp[0].members] == labels,
   [(o.Label, len(o.members)) for o in grp])
bolt = [o for o in doc.objs if o.Label.startswith("ISO 4017")][0].Shape
shank = [x for x in bolt.primitives("makeCylinder")]
ck("the shank: an M10 cylinder 50 long from under the head, downwards",
   len(shank) == 1 and shank[0].cargs[0] == 5.0
   and shank[0].cargs[1] == 50.0 and abs(shank[0].cargs[2].z - 32.0) < 1e-9
   and abs(shank[0].cargs[2].x - 20.0) < 1e-12
   and shank[0].cargs[3].z == -1.0,
   [(x.cargs[0], x.cargs[1], x.cargs[2]) for x in shank])
segs = [x for x in bolt.walk() if isinstance(x, Shape)
        and x.kind == "LineSegment"]
ck("the hexagon head: six sides 16 mm across the flats",
   len(segs) == 6 and abs(max(math.hypot(v.x - 20.0, v.y - 15.0)
                              for sg in segs for v in sg.cargs
                              if hasattr(v, "x")) - 16.0 / math.sqrt(3.0))
   < 1e-9)
hole = [o for o in doc.objs if o.Label == "ClearanceHoleTool"][0].Shape
ck("the hole tool: 11 mm through the 30 mm grip and 1 mm past each face",
   hole.kind == "makeCylinder" and hole.cargs[0] == 5.5
   and hole.cargs[1] == 32.0 and abs(hole.cargs[2].z - 31.0) < 1e-9)
nut = [o for o in doc.objs if o.Label == "ISO 4032 M10"][0].Shape
nb = nut.primitives("makeCylinder")
ck("the nut sits under the bottom washer with an M10 bore",
   nut.kind == "cut" and nb and nb[0].cargs[0] == 5.0
   and abs(nb[0].cargs[2].z - (-2.0)) < 1e-9 and abs(nb[0].cargs[1] - 8.4)
   < 1e-12, [(x.cargs[1], x.cargs[2]) for x in nb])
ck("the results sheet is written", "BoltedConnection" in doc.sheets)
ck("the panel says the holes are tools", any("TOOL solids" in x
                                            for x in ui.msgs), ui.msgs)
ck("and that the threads are cosmetic", any("Threads are not modelled"
                                            in x for x in ui.msgs))
ck("OK closed the panel", closed["n"] == 1)
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
ui.ck_follow.setChecked(True)
ui._apply()
ck("Apply with Follow Pattern builds a connection in each of the 4 holes",
   len([o for o in doc.objs if o.Label == "ISO 4017 M10 x 50"]) == 4
   and len([o for o in doc.objs if o.Label == "ClearanceHoleTool"]) == 4)
ck("and stays open, the circle to be picked again, the planes kept",
   closed["n"] == 1 and "circle" not in ui.place and "start" in ui.place
   and "end" in ui.place)
ck("the build's own notes survive the recalculation Apply makes",
   any(x.startswith("Built 4 connections") for x in ui.msgs)
   and any(x.startswith("Applied.") for x in ui.msgs), ui.msgs)

# a connection that cannot be built is named, not counted as built
reset()
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
place_concentric(0)
full_stack()
_real_holes = C._bc_holes


def _holes_fail_at_60(m, stack, grip, length, c, w, existing=False):
    if abs(c[0] - 60.0) < 1e-9 and abs(c[1] - 15.0) < 1e-9:
        raise RuntimeError("no room for the tool")
    return _real_holes(m, stack, grip, length, c, w, existing)


C._bc_holes = _holes_fail_at_60
closed["n"] = 0
ui._ok()
C._bc_holes = _real_holes
ck("one of four failing: three built, the fourth named with its reason",
   len([o for o in doc.objs if o.Label == "ISO 4017 M10 x 50"]) == 3
   and any("Connection 2 could not be built: no room for the tool" in x
           for x in ui.msgs)
   and any(x.startswith("Built 3 connections") and "1 of the 4 placed"
           in x for x in ui.msgs), ui.msgs)

# nothing to build: By Hole through, with an empty list - no group is
# left behind and OK keeps the panel open to say why
reset()
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
ui.cb_place.setCurrentIndex(B.PLACEMENTS.index(B.PLACE_HOLE))
select(_SelEx(TOP, [FACE_TOP]))
ui._pick_start()
select(_SelEx(TOP, [_CFace((20, 15, 20), (0, 0, 1), 5.5)]))
ui._pick_ref(0)
select(_SelEx(BOT, [FACE_BOT]))
ui._pick_end()
closed["n"] = 0
ui._ok()
ck("an empty list in existing holes builds nothing, says so and stays open",
   doc.objs == [] and closed["n"] == 0
   and any(x.startswith("Nothing was built: there are no fasteners")
           for x in ui.msgs), (ui.msgs, [o.Label for o in doc.objs]))
add("ISO 4017", "top")
select(_SelEx(BOT, [_Face((40.0, 30.0, -370.0), (0, 0, -1))]))
ui._pick_end()
ui._ok()
ck("400 mm of plate, which no M10 length reaches, in existing holes: "
   "nothing built, and no hole tool claimed",
   doc.objs == [] and closed["n"] == 0
   and any(x.endswith("The fasteners were not built.") for x in ui.msgs)
   and not any("hole tools were" in x for x in ui.msgs)
   and any(x == "Nothing was built: the reasons are above."
           for x in ui.msgs), ui.msgs)
reset()
doc = FakeDoc()
FreeCAD.ActiveDocument = doc
ui.btn_conn[B.CONN_BLIND].setChecked(True)
place_concentric(0)
select(_SelEx(BOT, [FACE_MID]))
ui._pick_end()
ui.ck_follow.setChecked(False)
add("ISO 4762", "top")
ui._ok()
labels = [o.Label for o in doc.objs if o.TypeId == "Part::Feature"]
ck("a blind connection: the screw, the clearance and the threaded hole",
   labels == ["ISO 4762 M10 x 30", "ClearanceHoleTool", "ThreadedHoleTool"],
   labels)
th = [o for o in doc.objs if o.Label == "ThreadedHoleTool"][0].Shape
cone = th.primitives("makeCone")
drill = th.primitives("makeCylinder")
ck("the tap drill d - p from the blind start plane, with its 118 deg point",
   drill and drill[0].cargs[0] == 4.25 and abs(drill[0].cargs[2].z - 12.0)
   < 1e-9 and cone and abs(cone[0].cargs[2] - 4.25 / math.tan(
       math.radians(59.0))) < 1e-12, [(x.kind, x.cargs[:3]) for x in
                                      th.walk() if isinstance(x, Shape)])
clr = [o for o in doc.objs if o.Label == "ClearanceHoleTool"][0].Shape
ck("the clearance stops at the blind start plane, 18 mm down",
   abs(clr.cargs[2].z - 31.0) < 1e-9 and abs(clr.cargs[1] - 19.0) < 1e-9,
   (clr.cargs[1], clr.cargs[2]))
socket = [o for o in doc.objs if o.Label.startswith("ISO 4762")][0].Shape
caps = [x for x in socket.primitives("makeCylinder") if x.cargs[0] == 8.0]
ck("the socket head: a 16 mm cap with its hexagon socket cut",
   len(caps) == 1 and any(x.kind == "cut" for x in socket.walk()
                          if isinstance(x, Shape)))
reset()
print("build                : OK puts the bolt, washers and nut on the hole "
      "axis in a group with the hole tool and the sheet; Apply repeats it "
      "in every hole of the pattern; a blind joint gets its tap drill")


# 14 ------------------------------------------------------------- previews
place_concentric(0)
full_stack()
ui.btn_fat_on.setChecked(True)
for cv in ui.canvases:
    cv.paintEvent(None)
dsf = ui.safety_dlg_make()
for cv in dsf.canvases:
    cv.paintEvent(None)
df = ui.force_dlg_make()
ck("every preview painted without an error", not _painterrs, _painterrs)
ck("there are the four canvases of the panel",
   sorted(c.mode for c in ui.canvases) == ["diagram", "haigh", "joint",
                                           "stack"],
   [c.mode for c in ui.canvases])
reset()


# 15 -------------------------------------------------------------- hosts
t = task_cls()
ck("the Task panel host builds", t.form is not None)
ck("and carries its own buttons", t.getStandardButtons() == 0)
cmd = C.BoltedConnection()
res = cmd.GetResources()
ck("the command is Bolted Connection", res["MenuText"] == "Bolted Connection")
ck("its icon file exists", os.path.exists(os.path.join(
    os.path.dirname(C.__file__), "icons", "boltconn.svg")))
src = open(C.__file__, encoding="utf-8").read()
ck("the Fasten command opens the generator",
   '_add("DynFrame_BoltPreload", BoltedConnection)' in src)
print("hosts                : Task panel and floating dialog build; the "
      "Fasten command opens the generator")


# ---------------------------------------------------------------- verdict
ck("no error was reported", not _errs, _errs)
ck("nothing threw inside a paintEvent", not _painterrs, _painterrs)

if FAIL:
    print("\nFAILURES")
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("\nall bolted connection panel checks passed")
