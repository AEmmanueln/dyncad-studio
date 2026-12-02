"""Insert Frame panel test: build the real widget tree against a recording
Qt stand-in and check it carries exactly the controls it is meant to.

Run from the repository root:  python3 DynFrame/tests/test_panel.py

This exists because the panel is the one part of the workbench that cannot
be reached from the maths suite: a typo in _build() raises only when a user
opens it inside FreeCAD. The stand-in below is permissive about drawing but
REAL about state - combos keep their items, checkable buttons keep their
checked flag, spin boxes keep their value - so the cascade, the config it
collects and the enabling rules are genuinely exercised, not just parsed.

It runs in its own process on purpose: a Qt stand-in this permissive would
change which branch other code takes in validate.py.
"""
import sys, os, types
DF = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, DF)


class Sig(object):
    def __init__(s): s.slots = []
    def connect(s, f): s.slots.append(f)
    def emit(s, *a):
        for f in list(s.slots):
            f(*a)


class W(object):
    """Generic widget: records what it was given, invents the rest."""
    def __init__(s, *a, **k):
        object.__setattr__(s, "_d", {})
        s.args = a
        s.children = []
        s.rows = []
        s._checked = False
        s._enabled = True
        s._text = str(a[0]) if a and isinstance(a[0], str) else ""
        s._tip = ""
        for nm in ("clicked", "toggled", "currentIndexChanged", "valueChanged",
                   "stateChanged", "timeout"):
            setattr(s, nm, Sig())
        # a layout built with a parent attaches itself to it, as in Qt - that
        # is what makes the tree walkable from the root
        if a and isinstance(a[0], W):
            a[0].children.append(s)

    def __getattr__(s, k):
        if k.startswith("__"):
            raise AttributeError(k)
        return W()

    def __call__(s, *a, **k): return W()
    # layout
    def addWidget(s, w, *a): s.children.append(w)
    def addLayout(s, w, *a): s.children.append(w)
    def addRow(s, *a):
        s.rows.append(a)
        for x in a:
            s.children.append(x)
    def setLayout(s, l): s.children.append(l)
    # text / state
    def setText(s, t): s._text = str(t)
    def text(s): return s._text
    def setToolTip(s, t): s._tip = str(t)
    def toolTip(s): return s._tip
    def setCheckable(s, b): s._checkable = bool(b)
    def setChecked(s, b):
        s._checked = bool(b); s.toggled.emit(bool(b))
    def isChecked(s): return s._checked
    def setEnabled(s, b): s._enabled = bool(b)
    def isEnabled(s): return s._enabled
    def isVisible(s): return True


class Combo(W):
    def __init__(s, *a, **k):
        W.__init__(s, *a, **k)
        s.items = []          # [(label, data)]
        s.idx = -1
        s._blocked = False
    def addItem(s, *a):
        if len(a) >= 2 and not isinstance(a[0], str):
            s.items.append((str(a[1]), a[1]))          # (icon, text)
        elif len(a) >= 2:
            s.items.append((str(a[0]), a[1]))          # (text, data)
        else:
            s.items.append((str(a[0]), None))
        if s.idx < 0:
            s.idx = 0
    def addItems(s, lst):
        for x in lst:
            s.addItem(str(x))
    def clear(s): s.items = []; s.idx = -1
    def count(s): return len(s.items)
    def currentText(s):
        return s.items[s.idx][0] if 0 <= s.idx < len(s.items) else ""
    def currentData(s):
        return s.items[s.idx][1] if 0 <= s.idx < len(s.items) else None
    def itemText(s, i): return s.items[i][0]
    def setCurrentIndex(s, i):
        s.idx = i
        if not s._blocked:
            s.currentIndexChanged.emit(i)
    def setCurrentText(s, t):
        for i, (lab, _d) in enumerate(s.items):
            if lab == t:
                s.setCurrentIndex(i); return
    def findText(s, t):
        for i, (lab, _d) in enumerate(s.items):
            if lab == t:
                return i
        return -1
    def findData(s, d):
        for i, (_l, dd) in enumerate(s.items):
            if dd == d:
                return i
        return -1
    def blockSignals(s, b): s._blocked = bool(b)


class Spin(W):
    def __init__(s, *a, **k):
        W.__init__(s, *a, **k); s._v = 0.0
    def setValue(s, v):
        s._v = float(v); s.valueChanged.emit(float(v))
    def value(s): return s._v
    def setRange(s, lo, hi): pass
    def setDecimals(s, d): pass
    def setSuffix(s, t): pass


class Group(W):
    """QButtonGroup: exclusive, like the real one."""
    def __init__(s, *a, **k):
        W.__init__(s, *a, **k); s.buttons = []
    def addButton(s, b, *a):
        s.buttons.append(b)
        def off(on, me=b, grp=s):
            if on:
                for o in grp.buttons:
                    if o is not me:
                        o._checked = False
        b.toggled.connect(off)


_WIDGETS = {"QComboBox": Combo, "QDoubleSpinBox": Spin, "QButtonGroup": Group}


def _qt_module(name):
    m = types.ModuleType(name)
    def getattr_(k, _m=m):
        return _WIDGETS.get(k, W)
    m.__getattr__ = getattr_
    return m


PySide = types.ModuleType("PySide")
QtGui = _qt_module("PySide.QtGui")
QtW = _qt_module("PySide.QtWidgets")
QtCore = _qt_module("PySide.QtCore")
PySide.QtGui = QtGui; PySide.QtWidgets = QtW; PySide.QtCore = QtCore
sys.modules["PySide"] = PySide
sys.modules["PySide.QtGui"] = QtGui
sys.modules["PySide.QtWidgets"] = QtW
sys.modules["PySide.QtCore"] = QtCore

Part = types.ModuleType("Part")
Part.__getattr__ = lambda k: W
sys.modules["Part"] = Part


class Param(object):
    def __init__(s): s.d = {}
    def GetStrings(s): return list(s.d.keys())
    def GetString(s, k, d=""): return s.d.get(k, d)
    def SetString(s, k, v): s.d[k] = v
    def RemString(s, k): s.d.pop(k, None)


_PARAM = Param()


class Vec(object):
    def __init__(s, x=0.0, y=0.0, z=0.0):
        if hasattr(x, "x"):
            x, y, z = x.x, x.y, x.z
        s.x, s.y, s.z = float(x), float(y), float(z)
    def distanceToPoint(s, o):
        return ((s.x - o.x) ** 2 + (s.y - o.y) ** 2 + (s.z - o.z) ** 2) ** 0.5


FreeCAD = types.ModuleType("FreeCAD")
FreeCAD.Vector = Vec
FreeCAD.ActiveDocument = None
FreeCAD.ParamGet = lambda path: _PARAM
FreeCAD.getUserAppDataDir = lambda: DF + os.sep
class _Con:
    def PrintMessage(s, *a): pass
    def PrintError(s, *a): print("PrintError:", a)
    def PrintWarning(s, *a): pass
FreeCAD.Console = _Con()
FreeCAD.Rotation = W; FreeCAD.Placement = W; FreeCAD.Matrix = W
sys.modules["FreeCAD"] = FreeCAD

FreeCADGui = types.ModuleType("FreeCADGui")
FreeCADGui.__getattr__ = lambda k: W
class _Sel:
    def getSelectionEx(s): return []
    def getSelection(s): return []
    def clearSelection(s): pass
FreeCADGui.Selection = _Sel()
FreeCADGui.getMainWindow = lambda: None
sys.modules["FreeCADGui"] = FreeCADGui

import dynframe_commands as C
import dynframe_profiles as P

ui_cls, task_cls, dlg_cls = C._insert_frame_classes()
closed = {"n": 0}
ui = ui_cls(lambda: closed.__setitem__("n", closed["n"] + 1))
print("panel built")

# ---- the fields the frame generator shows, in its own order ----
def _labels(w, out):
    for row in getattr(w, "rows", []):
        if row and isinstance(row[0], str) and row[0]:
            out.append(row[0])
    for c in getattr(w, "children", []):
        _labels(c, out)
    return out


labels = _labels(ui.root, [])
# the frame generator's own rows, in its order, plus the alignment point -
# which that panel sets by clicking the profile in the graphics window and
# this one sets on a drawing of the section
want = ["Placement", "Category", "Standard", "Family", "Size", "Material",
        "Appearance", "Rotate", "Offset A", "Offset B", "Align",
        "Alignment point"]
assert labels == want, (labels, want)
print("field rows, in order :", " | ".join(labels))

# ---- the rest of the controls ----
for nm in ("preset", "b_save", "b_pick", "b_man",
           "b_zfit", "b_zin", "b_zout", "sel_place", "b_edge",
           "b_pts", "cat", "std", "fam", "size", "mat", "app", "merge",
           "rot", "rotpt", "offa", "offb", "sel_align", "b_ok", "b_cancel",
           "b_apply", "status", "counter", "pad", "padlabel"):
    assert getattr(ui, nm, None) is not None, nm
# the alignment point is shown ON the section now, not as nine blank dots
assert ui.pad.sel == "Center"
assert [n for row in ui.pad.NAMES for n in row] == \
    [n for row in C.ANCHOR_GRID for n in row]
# the zoom row drives the 3D view, so it must not silently do nothing
_zoomed = []
C.FreeCADGui.SendMsgToActiveView = lambda m: _zoomed.append(m)
C.FreeCADGui.runCommand = lambda n, i=0: _zoomed.append(n)
ui.b_zfit.clicked.emit(); ui.b_zin.clicked.emit(); ui.b_zout.clicked.emit()
assert _zoomed == ["ViewFit", "Std_ViewZoomIn", "Std_ViewZoomOut"], _zoomed
print("zoom row             : fit / in / out reach the 3D view (%s)"
      % ", ".join(_zoomed))
print("controls present     : preset row (+ pick, manage), zoom, placement "
      "+ 2 modes, 6 combos, merge, rotate, rotate-about-point, offsets A/B, "
      "align, 9-point alignment, OK/Cancel/+, counter")

# ---- the catalogue cascade really cascades ----
ui.cat.setCurrentText("I / H section")
assert ui.std.currentText() == "EN", ui.std.items
assert ui.fam.currentText().startswith("EN 10365"), ui.fam.items
sizes = [l for (l, _d) in ui.size.items]
assert "300" in sizes and "SHS 80x80x5" not in sizes, sizes[:5]
assert ui._size_name().startswith("IPE "), ui._size_name()
ui.std.setCurrentText("BS")
assert ui.fam.currentText().startswith("BS 4-1"), ui.fam.items
assert ui._size_name().startswith("UB "), ui._size_name()
print("cascade              : category -> standard -> family -> size, and "
      "the size list shows %r while the stored name is %r"
      % (ui.size.items[0][0], ui.size.items[0][1]))

# opening on a member's own section walks all four combos back
assert ui._select_size("CHS 88.9x4.0")
assert ui.cat.currentText() == "Round tube" and ui.std.currentText() == "EN"
assert ui._size_name() == "CHS 88.9x4.0", ui._size_name()
assert not ui._select_size("no such section")
print("open on a section    : CHS 88.9x4.0 -> %s / %s / %s"
      % (ui.cat.currentText(), ui.std.currentText(), ui.fam.currentText()))

# ---- enabling rules, exactly as the panel shows them ----
assert not ui.b_ok.isEnabled() and not ui.b_apply.isEnabled()
assert not ui.rotpt.isEnabled()          # greyed while Rotate is 0
ui.rot.setValue(45.0); ui._sync()
assert ui.rotpt.isEnabled()
ui.rot.setValue(0.0); ui._sync()
assert not ui.rotpt.isEnabled()
ui._picked = [(Vec(0, 0, 0), Vec(1000, 0, 0), "Sketch", 1)]
ui._placed = {C._placement_key(*ui._picked[0]): W()}
ui._sync()
assert ui.b_ok.isEnabled() and ui.b_apply.isEnabled()
assert ui.counter.text().startswith("1 | "), ui.counter.text()
assert "1 line" in ui.sel_place.text(), ui.sel_place.text()
print("enabling rules       : OK/+ dead until something is picked; "
      "'Rotate Around Selected Point' greyed until Rotate is non-zero; "
      "selector reads %r" % ui.sel_place.text())

# the prompt says how the picks turned into members, which is how a merge
# shows up at a glance
ui._picked = [(Vec(0, 0, 0), Vec(1000, 0, 0), "S", 1),
              (Vec(1000, 0, 0), Vec(2000, 0, 0), "S", 2)]
ui._placed = {C._placement_key(*ui._picked[0]): W(),
              C._placement_key(*ui._picked[1]): None}
ui._sync()
assert "2 lines placed as 1 member" in ui.sel_place.text(), ui.sel_place.text()
print("placement prompt     : %r" % ui.sel_place.text())
ui._picked = []; ui._placed = {}; ui._sync()

# ---- the two placement modes ----
ui._set_mode("points")
assert ui.b_pts.isChecked() and not ui.b_edge.isChecked() and ui._picked == []
ui._set_mode("edges")
assert ui.b_edge.isChecked() and not ui.b_pts.isChecked()
# the two selectors are mutually exclusive, like one active pick field
ui._set_selector("align")
assert ui.sel_align.isChecked() and not ui.sel_place.isChecked()
ui._set_selector("place")
assert ui.sel_place.isChecked() and not ui.sel_align.isChecked()
print("selectors            : edges/points exclusive, and only one of "
      "Placement / Align takes picks at a time")

# ---- config out, config back in ----
ui._select_size("IPE 300")
ui.mat.setCurrentText("Steel S355")
ui.app.setCurrentText("Steel - Galvanised")
ui.rot.setValue(30.0); ui.offa.setValue(12.5); ui.offb.setValue(-4.0)
ui.pad.set_sel("Top-Left")
ui.merge.setChecked(True); ui.rotpt.setChecked(False)
cfg = ui._cfg()
assert cfg["size"] == "IPE 300" and cfg["material"] == "Steel S355"
assert cfg["appearance"] == "Steel - Galvanised" and cfg["align"] == "Top-Left"
assert cfg["twist"] == 30.0 and cfg["offa"] == 12.5 and cfg["offb"] == -4.0
assert cfg["merge"] is True and cfg["rotanchor"] is False
ui._save_preset_name = "t"
C.get_text = lambda t, l, d="": ("Portal column", True)
ui._save_preset()
assert "Portal column" in _PARAM.GetStrings()
ui._load_cfg({"size": "HEB 200", "material": "Steel S235",
              "appearance": "As Material", "merge": False, "twist": 0.0,
              "align": "Center", "offa": 0.0, "offb": 0.0})
assert ui._cfg()["size"] == "HEB 200" and ui._cfg()["align"] == "Center"
ui.preset.setCurrentText("Portal column")
assert ui._cfg()["size"] == "IPE 300", ui._cfg()
print("presets              : saved, listed and reloaded - IPE 300, S355, "
      "Steel - Galvanised, Top-Left, 30 deg, offsets 12.5 / -4.0, merge on")

# ---- the other two hosts ----
t = task_cls()
assert t.form is not None and t.getStandardButtons() == 0
assert t.accept() is True and t.reject() is True
ui.shutdown()
print("hosts                : docked Task panel carries its own OK/Cancel/+ "
      "(no standard button row), and the floating window is there as a "
      "fallback")
# =====================================================================
# Live placement: a line clicked is a member placed, and can be removed
# =====================================================================
class FakeDoc(object):
    def __init__(s): s.objs = []
    def addObject(s, typ, nm): o = W(); o.Name = nm; s.objs.append(o); return o
    def removeObject(s, nm): s.objs = [o for o in s.objs if o.Name != nm]
    def getObject(s, nm):
        for o in s.objs:
            if o.Name == nm:
                return o
        return None
    def recompute(s): pass
    def openTransaction(s, *a): pass
    def commitTransaction(s, *a): pass
    def abortTransaction(s, *a): pass


_made = []


def _fake_make_member(doc, size, p1, p2, twist, align, offa=0.0, offb=0.0,
                      rotanchor=True):
    o = W()
    o.Name = "Member%03d" % len(_made)
    o.Label = o.Name
    o.MemberProfile = size
    o.span = (round(p1.x), round(p1.y), round(p1.z),
              round(p2.x), round(p2.y), round(p2.z))
    o.twist = twist
    _made.append(o)
    doc.objs.append(o)
    return o


C.make_member = _fake_make_member
C.group = lambda doc: W()
C._set = lambda o, typ, nm, v: setattr(o, nm, v)
C.is_member = lambda o: getattr(o, "MemberProfile", None) is not None
_doc = FakeDoc()
FreeCAD.ActiveDocument = _doc

_LINES = [(Vec(0, 0, 0), Vec(1000, 0, 0), "Sketch", 1),
          (Vec(1000, 0, 0), Vec(2000, 0, 0), "Sketch", 2),
          (Vec(2000, 0, 0), Vec(2000, 1500, 0), "Sketch", 3)]
_shown = {"edges": [], "curved": []}
C.collect_edges_ex = lambda: (list(_shown["edges"]), list(_shown["curved"]))
C.collect_edges = lambda: list(_shown["edges"])

ui2 = ui_cls(lambda: closed.__setitem__("n", closed["n"] + 1))
ui2._select_size("SHS 50x50x3")


def _members():
    return [o for o in _doc.objs if getattr(o, "MemberProfile", None)]


# one click, one member
_shown["edges"] = [_LINES[0]]
ui2._poll()
assert len(_members()) == 1, _members()
assert ui2.counter.text().startswith("1 | "), ui2.counter.text()

# THE BUG THIS FIXES: clicking a second line must not throw the first away.
# FreeCAD replaces the selection unless Ctrl is held, so a panel that reads
# the live selection each tick ends up with one line however many you click.
_shown["edges"] = [_LINES[1]]
ui2._poll()
assert len(_members()) == 2, _members()
# and clicking the first one again is not a third member on top of it
_shown["edges"] = [_LINES[0]]
ui2._poll()
assert len(_members()) == 2, _members()
# clicking nothing at all does not lose them either
_shown["edges"] = []
ui2._poll()
assert len(_members()) == 2, _members()
print("accumulate           : 3 clicks (one repeated) and a click on empty "
      "space leave exactly 2 members, where reading the live selection "
      "would have left 1")

# remove: nothing selected -> the last one placed
ui2._remove_selected()
assert len(_members()) == 1, _members()
assert ui2.counter.text().startswith("1 | ")
# remove a particular one, by the line it sits on
_shown["edges"] = [_LINES[2]]
ui2._poll()
assert len(_members()) == 2


class _SO(object):
    def __init__(s, name, subs): s.Object = W(); s.Object.Name = name
    SubElementNames = ["Edge1"]


FreeCADGui.Selection.getSelectionEx = lambda: [_SO("Sketch", ["Edge1"])]
ui2._remove_selected()
assert len(_members()) == 1, [m.span for m in _members()]
assert _members()[0].span == (2000, 0, 0, 2000, 1500, 0), _members()[0].span
FreeCADGui.Selection.getSelectionEx = lambda: []
print("remove               : with nothing selected it takes back the last "
      "placement; selecting a line takes back that one and leaves the rest")

# clear all
ui2._clear_all()
assert _members() == [] and ui2._order == []
print("clear                : takes back every placement this panel made")

# merge: two collinear lines must leave ONE member spanning both
ui2.merge.setChecked(True)
_shown["edges"] = [_LINES[0]]
ui2._poll()
_shown["edges"] = [_LINES[1]]
ui2._poll()
assert len(_members()) == 1, [m.span for m in _members()]
assert _members()[0].span == (0, 0, 0, 2000, 0, 0), _members()[0].span
print("merge, live          : two collinear lines picked one after the other "
      "leave ONE member spanning %s" % (_members()[0].span,))

# changing the section re-makes what is already standing
ui2._select_size("SHS 60x60x4")
ui2._poll()
assert len(_members()) == 1, _members()
assert _members()[0].MemberProfile == "SHS 60x60x4", _members()[0].MemberProfile
ui2.rot.setValue(30.0)
ui2._poll()
assert _members()[0].twist == 30.0, _members()[0].twist
print("settings follow      : changing size or rotation re-makes the members "
      "already placed, so the preview cannot lie")

# curved edges are reported, never chorded into a straight member
_shown["edges"] = []
_shown["curved"] = [("Sketch", 9), ("Sketch", 10)]
ui2._poll()
assert "curved edge" in ui2.status.text(), ui2.status.text()
assert len(_members()) == 1
_shown["curved"] = []
print("curved edges         : %r" % ui2.status.text()[:72])

# Cancel takes back what the panel put in; OK keeps it
ui2._cancel()
assert _members() == [], _members()
_shown["edges"] = [_LINES[0], _LINES[2]]
ui3 = ui_cls(lambda: closed.__setitem__("n", closed["n"] + 1))
ui3._select_size("IPE 200")
ui3._poll()
assert len(_members()) == 2, _members()
ui3._commit(True)
assert len(_members()) == 2, "OK must keep the members"
assert ui3._order == [] and ui3._placed == {}
print("OK vs Cancel         : Cancel takes back everything the panel placed, "
      "OK keeps it and lets go")
ui2.shutdown(); ui3.shutdown()

# the placement key: an edge is its object and number, a point pair its ends
assert C._placement_key(Vec(0, 0, 0), Vec(1, 0, 0), "Sketch", 3) == \
    ("e", "Sketch", 3)
assert C._placement_key(Vec(5, 0, 0), Vec(9, 0, 0), "Sketch", 3) == \
    ("e", "Sketch", 3)          # the same edge, wherever it has moved to
_k1 = C._placement_key(Vec(0, 0, 0), Vec(1000, 0, 0), "", 0)
_k2 = C._placement_key(Vec(0, 0, 0.0004), Vec(1000, 0, 0), "", 0)
_k3 = C._placement_key(Vec(0, 0, 1), Vec(1000, 0, 0), "", 0)
assert _k1 == _k2 and _k1 != _k3
print("placement key        : an edge is identified by its object and number, "
      "a picked point pair by its ends to the micron")

print("\nPANEL VERIFIED: every control in the frame-generator layout is "
      "present, the four-level cascade works both ways, and the enabling "
      "rules hold")
