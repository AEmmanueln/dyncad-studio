"""A Qt / FreeCAD stand-in for the panel tests.

Importing this module installs fake PySide, Part, FreeCAD and FreeCADGui
modules in sys.modules, so `import dynframe_commands` afterwards gets a
module that builds its widget trees against these instead of real Qt.

The stand-in is permissive about DRAWING and real about STATE: combos keep
their items, checkable buttons keep their checked flag, spin boxes keep
their value, tree widgets keep their rows and the data attached to them.
That is the whole point - it means a panel test exercises the cascades, the
enabling rules and the data a panel collects, rather than just proving the
file parses.

It must be imported BEFORE dynframe_commands, and only from a test that
wants it: a stand-in this permissive changes which branch other code takes,
which is why each panel test runs in its own process.
"""
import sys, os, types

DF = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if DF not in sys.path:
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

# ---- widgets the shaft generator needs on top of the above -----------

class IntSpin(Spin):
    """QSpinBox: whole numbers, so value() must come back as an int."""
    def setValue(s, v):
        s._v = int(v); s.valueChanged.emit(int(v))
    def value(s): return int(s._v)


class TreeItem(W):
    """QTreeWidgetItem: keeps its column texts, its per-column data and its
    children, because the panel identifies what is selected by the tag it
    attached to column 0."""
    def __init__(s, cols=None, *a, **k):
        W.__init__(s, *a, **k)
        s.cols = [str(c) for c in (cols or [])]
        s.data_ = {}
        s.kids = []
        s.expanded = False
    def setData(s, col, role, val): s.data_[(col, role)] = val
    def data(s, col, role): return s.data_.get((col, role))
    def text(s, col):
        return s.cols[col] if 0 <= col < len(s.cols) else ""
    def setText(s, col, t):
        while len(s.cols) <= col:
            s.cols.append("")
        s.cols[col] = str(t)
    def addChild(s, c): s.kids.append(c)
    def child(s, i): return s.kids[i]
    def childCount(s): return len(s.kids)
    def setExpanded(s, b): s.expanded = bool(b)


class Tree(W):
    """QTreeWidget: real rows, a real current item, real header labels."""
    def __init__(s, *a, **k):
        W.__init__(s, *a, **k)
        s.tops = []
        s.heads = []
        s.cur = None
        s.ncol = 1
        for nm in ("currentItemChanged", "itemDoubleClicked",
                   "itemSelectionChanged"):
            setattr(s, nm, Sig())
    def clear(s): s.tops = []; s.cur = None
    def setColumnCount(s, n): s.ncol = int(n)
    def columnCount(s): return s.ncol
    def setHeaderLabels(s, lst): s.heads = [str(x) for x in lst]
    def addTopLevelItem(s, it): s.tops.append(it)
    def topLevelItem(s, i): return s.tops[i]
    def topLevelItemCount(s): return len(s.tops)
    def currentItem(s): return s.cur
    def setCurrentItem(s, it):
        s.cur = it
        s.currentItemChanged.emit(it, None)
    def indexOfTopLevelItem(s, it):
        return s.tops.index(it) if it in s.tops else -1


class ListW(W):
    """QListWidget: keeps its items and its current row."""
    def __init__(s, *a, **k):
        W.__init__(s, *a, **k)
        s.items = []
        s.row = -1
        s.currentRowChanged = Sig()
    def addItem(s, t):
        s.items.append(str(t))
        if s.row < 0:
            s.row = 0
    def addItems(s, lst):
        for x in lst:
            s.addItem(x)
    def clear(s): s.items = []; s.row = -1
    def count(s): return len(s.items)
    def item(s, i): return W(s.items[i])
    def currentRow(s): return s.row
    def setCurrentRow(s, i):
        s.row = int(i); s.currentRowChanged.emit(int(i))


class Tabs(W):
    """QTabWidget: keeps its pages and their titles in order."""
    def __init__(s, *a, **k):
        W.__init__(s, *a, **k)
        s.pages = []
        s.idx = -1
        s.currentChanged = Sig()
    def addTab(s, page, title):
        # pages only, NOT children: a walker that followed both would see
        # every control on every tab twice
        s.pages.append((str(title), page))
        if s.idx < 0:
            s.idx = 0
        return len(s.pages) - 1
    def count(s): return len(s.pages)
    def tabText(s, i): return s.pages[i][0]
    def widget(s, i): return s.pages[i][1]
    def currentIndex(s): return s.idx
    def setCurrentIndex(s, i):
        s.idx = int(i); s.currentChanged.emit(int(i))


class Vis(W):
    """A widget whose visibility is real, so a panel that hides a toolbar
    row can be checked on having hidden it."""
    def __init__(s, *a, **k):
        W.__init__(s, *a, **k); s._vis = True
    def setVisible(s, b): s._vis = bool(b)
    def isVisible(s): return s._vis
    def show(s): s._vis = True
    def hide(s): s._vis = False


_WIDGETS.update({"QSpinBox": IntSpin, "QTreeWidget": Tree,
                 "QTreeWidgetItem": TreeItem, "QListWidget": ListW,
                 "QTabWidget": Tabs, "QPushButton": Vis,
                 "QGroupBox": Vis, "QWidget": Vis})
