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
import math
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
        # Named form_rows, not rows: this records QFormLayout rows, real
        # Qt widgets carry no such attribute, and a bare `rows` shadows any
        # panel method or attribute of that name - a collision that exists
        # only under test, which is the worst kind there is.
        s.form_rows = []
        s._checked = False
        s._enabled = True
        s._text = str(a[0]) if a and isinstance(a[0], str) else ""
        s._tip = ""
        # Every Qt widget can be shown and hidden, so every widget here
        # tracks it. Left to __getattr__, isVisible() would come back as an
        # invented object that is always truthy, and a test for "this field
        # is hidden" could never fail - which is how a test ends up written
        # to pass rather than to check.
        s._vis = True
        # setReadOnly/isReadOnly exist on spin boxes, line edits and text
        # edits, and a panel uses them to say "this came from the
        # catalogue, do not type over it". Left to __getattr__,
        # isReadOnly() came back as an invented truthy object, so a test
        # asserting a field IS read-only passed whatever the panel did -
        # and one asserting a field is NOT read-only could never pass.
        s._ro = False
        # setWindowTitle/windowTitle are on every real QWidget, and a
        # floating generator dialog sets one: it is the name the person
        # reads on the window. Left to __getattr__, windowTitle() came
        # back as an invented widget, so a test asking "is this dialog
        # named what Inventor names it" could not be written at all.
        s._wtitle = ""
        # Real geometry, because a paintEvent asks for it: left to
        # __getattr__, width() comes back as an invented widget and the
        # first max(60, self.width()) raises a TypeError the preview
        # swallows, so a drawing test passes having drawn nothing.
        s._w, s._h = 640, 480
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

    def setWindowTitle(s, t):
        s._wtitle = str(t)

    def windowTitle(s):
        return s._wtitle

    def setReadOnly(s, b): s._ro = bool(b)
    def isReadOnly(s): return s._ro

    # setStyleSheet/styleSheet are on every QWidget, and a generator uses
    # the background to say "this input fails" (red) or "this came from
    # the database" (grey). Left to __getattr__ the sheet was thrown away,
    # so a test of "is the failing field red" could only read back a
    # default it supplied itself - and passed whatever the panel did.
    def setStyleSheet(s, t): object.__setattr__(s, "_ss", str(t))
    def styleSheet(s): return s.__dict__.get("_ss", "")

    def __call__(s, *a, **k): return W()
    # layout
    def addWidget(s, w, *a):
        s.children.append(w)
        if isinstance(w, Radio):
            group = [c for c in s.children if isinstance(c, Radio)]
            for r in group:
                r._sibs = group
    def addLayout(s, w, *a): s.children.append(w)
    def addRow(s, *a):
        s.form_rows.append(a)
        for x in a:
            s.children.append(x)
    def setLayout(s, l): s.children.append(l)
    # text / state
    def setText(s, t): s._text = str(t)
    def text(s): return s._text
    # A QTextEdit carries its body through setPlainText/toPlainText, not
    # setText/text. Left to __getattr__, setPlainText threw the text away
    # and toPlainText invented an object, so a test asserting what the
    # Summary of Messages SAYS could neither pass honestly nor fail.
    def setPlainText(s, t): s._text = str(t)
    def toPlainText(s): return s._text
    def setHtml(s, t): s._text = str(t)
    def append(s, t): s._text = (s._text + "\n" + str(t)) if s._text \
        else str(t)
    def setToolTip(s, t): s._tip = str(t)
    def toolTip(s): return s._tip
    # geometry
    def resize(s, w, h=None):
        if h is None:
            s._w, s._h = int(getattr(w, "_w", 640)), int(getattr(w, "_h", 480))
        else:
            s._w, s._h = int(w), int(h)
    def width(s): return s._w
    def height(s): return s._h
    def setMinimumWidth(s, v): s._w = max(s._w, int(v))
    def setMinimumHeight(s, v): s._h = max(s._h, int(v))
    def setFixedWidth(s, v): s._w = int(v)
    def setFixedHeight(s, v): s._h = int(v)
    # visibility
    def setVisible(s, b): s._vis = bool(b)
    def isVisible(s): return s._vis
    def show(s): s._vis = True
    def hide(s): s._vis = False
    def setCheckable(s, b): s._checkable = bool(b)
    def setChecked(s, b):
        s._checked = bool(b); s.toggled.emit(bool(b))
    def isChecked(s): return s._checked
    def setEnabled(s, b): s._enabled = bool(b)
    def isEnabled(s): return s._enabled


class Radio(W):
    """QRadioButton: auto-exclusive among the radios in the same layout,
    as Qt makes it. Without that, checking one leaves its siblings checked
    and a panel reading "which of these is on" gets whichever comes first
    - which looks like the panel ignoring the click."""
    def __init__(s, *a, **k):
        W.__init__(s, *a, **k)
        # set here rather than read with a getattr default: __getattr__
        # invents a widget for any name it does not know, so the default
        # of a getattr on this class is never reached.
        s._sibs = [s]

    def setChecked(s, b):
        b = bool(b)
        if b:
            for sib in s._sibs:
                if sib is not s and sib._checked:
                    sib._checked = False
                    sib.toggled.emit(False)
        s._checked = b
        s.toggled.emit(b)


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
    def currentIndex(s):
        # A core QComboBox method that was simply absent, so every
        # currentIndex() in a panel came back as an invented object and
        # any list[combo.currentIndex()] blew up at the stub's expense
        # rather than the panel's. Panels are entitled to use it.
        return s.idx
    def currentText(s):
        return s.items[s.idx][0] if 0 <= s.idx < len(s.items) else ""
    def currentData(s):
        return s.items[s.idx][1] if 0 <= s.idx < len(s.items) else None
    def itemText(s, i): return s.items[i][0]
    # itemData is as core to QComboBox as currentIndex, and it was
    # absent: every combo.itemData(i) in a panel came back as an
    # invented widget, so a panel reading the value it stored beside
    # each label got an object instead. A panel that then wrapped it in
    # float() and caught the TypeError silently fell back to a default,
    # and the test could not tell the difference.
    def itemData(s, i, role=None):
        return s.items[i][1] if 0 <= i < len(s.items) else None
    def setItemData(s, i, v, role=None):
        if 0 <= i < len(s.items):
            s.items[i] = (s.items[i][0], v)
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
        # setRange/minimum/maximum are on every real QSpinBox and
        # QDoubleSpinBox, and a generator uses the range to say what it
        # will accept - "one to four keys" is a range, not a label. Left
        # as a no-op, the range could not be read back at all: W's
        # __getattr__ handed out an invented widget for _lo, so a test
        # asking "does this box really stop at 4" silently compared two
        # widgets and passed. It is modelled here instead.
        s._lo = 0.0; s._hi = 99.99
    def setValue(s, v):
        s._v = float(v); s.valueChanged.emit(float(v))
    def value(s): return s._v
    def setRange(s, lo, hi): s._lo = lo; s._hi = hi
    def minimum(s): return s._lo
    def maximum(s): return s._hi
    def setMinimum(s, lo): s._lo = lo
    def setMaximum(s, hi): s._hi = hi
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


class PointF(object):
    """QPointF / QPoint: a real pair of numbers. A paint routine works out
    where something goes and then asks the point where that was, so a
    point that invents its own x() turns every int(p.x()) into a TypeError
    the preview catches - and the drawing test passes having drawn
    nothing."""
    def __init__(s, x=0.0, y=0.0):
        s._x = float(x); s._y = float(y)
    def x(s): return s._x
    def y(s): return s._y
    def setX(s, v): s._x = float(v)
    def setY(s, v): s._y = float(v)
    def __repr__(s): return "PointF(%g, %g)" % (s._x, s._y)


class SizeF(object):
    """QSize / QSizeF."""
    def __init__(s, w=0, h=0):
        s._w = w; s._h = h
    def width(s): return s._w
    def height(s): return s._h


class PolygonF(object):
    """QPolygonF: keeps the points it was handed, so a test can count them."""
    def __init__(s, pts=None):
        s.pts = list(pts or [])
    def append(s, p): s.pts.append(p)
    def count(s): return len(s.pts)
    def __len__(s): return len(s.pts)


_WIDGETS = {"QComboBox": Combo, "QDoubleSpinBox": Spin, "QButtonGroup": Group,
            "QPointF": PointF, "QPoint": PointF,
            "QSize": SizeF, "QSizeF": SizeF,
            "QPolygonF": PolygonF, "QPolygon": PolygonF}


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

# ---------------------------------------------------------------- Part
# The old stand-in answered every Part call with a generic widget, which
# let a build run but made it unfalsifiable: a test could assert the
# builder "worked" having asked for no solids at all. These primitives
# record what they were asked for and carry a nominal volume, so a test
# can check the builder requested the RIGHT solids at the right radii.
class Shape(W):
    """A recorded Part primitive or boolean."""

    def __init__(s, kind, args=(), kids=()):
        W.__init__(s)
        s.kind = kind
        s.cargs = tuple(args)
        s.kids = tuple(kids)
        s.moves = []

    # --- nominal volume, so a test can sanity-check a built assembly.
    # Exact for a primitive; for a boolean it is only a BOUND, because
    # nothing here intersects solids: a tube cut with a deliberately
    # over-long bore (which is how you actually write it, so the cut is
    # clean) has the overshoot counted as removed even though it was
    # never there. So assert on primitives and their radii, which are
    # exact, and treat a boolean's volume as indicative only.
    # A test stands in for what the stub cannot compute - a boolean's
    # result - by naming the volume FreeCAD would give, per kind:
    # Shape.VOLUME_OF["common"] = lambda sh: ... . Empty, every kind
    # answers as below.
    VOLUME_OF = {}

    @property
    def Volume(s):
        a = [x for x in s.cargs if isinstance(x, (int, float))]
        k = s.kind
        if k in Shape.VOLUME_OF:
            return float(Shape.VOLUME_OF[k](s))
        if k == "PipeShell":
            # a circle swept square to its spine: the circle's area times
            # the spine's length (Pappus), which is what a real sweep of
            # a wire gives
            return _pipe_volume(s)
        try:
            if k == "makeCylinder":
                return math.pi * a[0] ** 2 * a[1]
            if k == "makeSphere":
                return 4.0 / 3.0 * math.pi * a[0] ** 3
            if k == "makeTorus":
                return 2.0 * math.pi ** 2 * a[0] * a[1] ** 2
            if k == "makeCone":
                return (math.pi * a[2] / 3.0
                        * (a[0] ** 2 + a[0] * a[1] + a[1] ** 2))
            if k == "makeBox":
                return a[0] * a[1] * a[2]
            if k == "cut":
                return max(0.0, _vol(s.kids[0]) - _vol(s.kids[1]))
            if k in ("fuse", "multiFuse", "makeCompound"):
                return sum(_vol(x) for x in s.kids)
            if k == "common":
                return min([_vol(x) for x in s.kids] or [0.0])
        except (IndexError, TypeError):
            pass
        return 0.0

    # ShapeType is a real property of a real TopoShape, and a builder is
    # entitled to read it - "did the sweep actually give me a solid, or
    # do I fall back to the wire?" is exactly the question worth asking.
    # Left to __getattr__ it came back as an invented widget, so a
    # builder's fallback branch ran every time under test and the test
    # could not tell a working sweep from a failed one.
    _SOLIDS = ("makeCylinder", "makeSphere", "makeTorus", "makeCone",
               "makeBox", "makeSolid", "makeRevolution", "cut", "fuse",
               "common", "multiFuse", "removeSplitter", "revolve",
               "extrude")

    @property
    def ShapeType(s):
        k = s.kind
        if k == "PipeShell":
            return "Solid" if (s.cargs and s.cargs[0]) else "Shell"
        if k in ("makeLine", "Arc", "makeCircle", "BSplineCurve",
                 "LineSegment"):
            return "Edge"
        if k == "Wire":
            return "Wire"
        if k in ("Face", "makeFace", "makePlane", "makeRuledSurface"):
            return "Face"
        if k == "makePolygon":
            return "Wire"
        if k == "makeShell":
            return "Shell"
        if k == "makeCompound":
            return "Compound"
        if k in s._SOLIDS:
            return "Solid"
        return "Shape"

    # Solids is a real property too: a boolean comes back from OCC as a
    # compound, and a builder that wants the one solid in it reads
    # Solids. Invented as a widget it had no length, so the builder's
    # "nothing left after the cut" branch could not be told from success.
    # A boolean can also come back as more than one solid - a sliver cut
    # off - which a test stands in for the same way, per kind:
    # Shape.SOLIDS_OF["common"] = lambda sh: [sh, sh].
    SOLIDS_OF = {}

    @property
    def Solids(s):
        if s.kind in Shape.SOLIDS_OF:
            return list(Shape.SOLIDS_OF[s.kind](s))
        return [s] if s.ShapeType == "Solid" else []

    # A wire's Edges, in order - a wire made of wires (an edge split into
    # pieces) gives its pieces - and an edge is its own one edge. Any
    # other shape answers as before (the AttributeError hands the name
    # on to __getattr__).
    @property
    def Edges(s):
        if s.kind == "Wire":
            out = []
            for k in s.kids:
                out.extend(k.Edges if isinstance(k, Shape) else [k])
            return out
        if s.kind in ("BSplineCurve", "LineSegment", "Arc", "makeLine",
                      "Circle", "ArcOfCircle"):
            return [s]
        raise AttributeError("Edges")

    OrderedEdges = Edges

    # makePipeShell is how a closed planar spine is swept, and it is a
    # method on the spine wire, not a module function.
    def makePipeShell(s, profiles, solid=False, frenet=False, trans=0):
        flat = list(profiles) if isinstance(profiles, (list, tuple)) \
            else [profiles]
        sh = Shape("PipeShell", (bool(solid), bool(frenet)),
                   (s,) + tuple(flat))
        PART_LOG.append(sh)
        return sh

    def _bool(s, name):
        def f(*a):
            flat = []
            for x in a:
                flat.extend(x if isinstance(x, (list, tuple)) else [x])
            sh = Shape(name, (), (s,) + tuple(flat))
            # Booleans go in the log too. They were the one Part
            # operation it did not record, so "was that groove cut or
            # drawn on?" was a question the log could not answer, and a
            # test that asked it got zero and looked wrong.
            PART_LOG.append(sh)
            return sh
        return f

    def __getattr__(s, k):
        if k.startswith("__"):
            raise AttributeError(k)
        if k == "toShape":
            # Part.Arc and friends are geometry; toShape() turns one into
            # the edge a wire is built from. Inventing it as a widget
            # meant every arc silently left the wire.
            def to(*_a):
                return s
            return to
        if k in ("cut", "fuse", "common", "multiFuse", "removeSplitter",
                 "copy", "extrude", "revolve"):
            return s._bool(k)
        if s.kind == "LineSegment" and len(s.cargs) >= 2:
            # A line's edge runs over [0, 1] from its first point to its
            # second, along the one direction it has.
            if k == "FirstParameter":
                return 0.0
            if k == "LastParameter":
                return 1.0
            if k == "tangentAt":
                a, b = s.cargs[0], s.cargs[1]

                def tan(_u):
                    v = b - a
                    ln = v.Length
                    return Vec(v.x / ln, v.y / ln, v.z / ln)
                return tan
        if k in ("translate", "rotate"):
            def mv(*a):
                s.moves.append((k, a))
                return s
            return mv
        return W()

    def isValid(s):
        # a recorded primitive or boolean is taken to be the valid shape
        # FreeCAD would have made; a test that needs FreeCAD's answer to
        # be "no" says so with INVALID
        return s.kind not in Shape.INVALID

    INVALID = set()

    def walk(s):
        """This shape and everything it was built from."""
        out = [s]
        for k in s.kids:
            out.extend(k.walk() if isinstance(k, Shape) else [k])
        return out

    def primitives(s, kind=None):
        return [x for x in s.walk()
                if isinstance(x, Shape) and x.kind.startswith("make")
                and (kind is None or x.kind == kind)]


def _vol(x):
    try:
        return float(x.Volume)
    except (TypeError, ValueError, AttributeError):
        return 0.0


def _edge_length(e):
    if e.kind == "LineSegment" and len(e.cargs) >= 2:
        return (e.cargs[1] - e.cargs[0]).Length
    pts = getattr(e, "points", None) or []
    return sum((b - a).Length for a, b in zip(pts, pts[1:]))


def _pipe_volume(sh):
    """A swept circle's volume: pi r^2 times its spine's length, the
    spine's edges measured along the points they run through."""
    if not sh.kids or not isinstance(sh.kids[0], Shape):
        return 0.0
    try:
        spine = sh.kids[0].Edges
    except AttributeError:
        return 0.0
    r = None
    for prof in sh.kids[1:]:
        for x in getattr(prof, "kids", ()):
            if isinstance(x, Shape) and x.kind == "Circle" and x.cargs:
                r = float(x.cargs[-1])
    if r is None:
        return 0.0
    return math.pi * r * r * sum(_edge_length(e) for e in spine)


PART_LOG = []


def _part_maker(name):
    def f(*a, **k):
        sh = Shape(name, a)
        PART_LOG.append(sh)
        return sh
    return f


Part = types.ModuleType("Part")
for _n in ("makeCylinder", "makeSphere", "makeTorus", "makeCone",
           "makeBox", "makePolygon", "makeLine", "makeCircle",
           "makeLoft", "makeShell", "makeSolid", "makeCompound",
           "makeFace", "makeRevolution", "makeHelix", "makeTube",
           "makePlane", "makeRuledSurface", "makeSweepSurface"):
    setattr(Part, _n, _part_maker(_n))
# Wire, Arc, Face and Circle are Part CLASSES, not module functions, and
# a builder uses them exactly as much as the make* helpers. Answering
# them with a generic widget broke the chain: a wire of real edges came
# back as something with no edges, so a test could not count the lines
# and arcs a belt was drawn from, and a Face handed to revolve() lost
# the polygon it was made of.
def _part_class(name):
    def f(*a, **k):
        flat = []
        for x in a:
            flat.extend(x if isinstance(x, (list, tuple)) else [x])
        kids = tuple(x for x in flat if isinstance(x, Shape))
        args = tuple(x for x in flat if not isinstance(x, Shape))
        sh = Shape(name, args, kids)
        PART_LOG.append(sh)
        return sh
    return f


for _n in ("Wire", "Arc", "Face", "Circle", "ArcOfCircle", "LineSegment",
           "Compound", "Solid", "Shell"):
    setattr(Part, _n, _part_class(_n))


class BSplineCurve(object):
    """Part.BSplineCurve: made empty, then interpolate(points) - the
    points are kept, so a test can check the curve goes through the
    points the builder computed - and toShape() makes the edge a wire is
    built from. Left to Part's __getattr__ it was a widget, and a coil
    swept along it could not be told from a coil swept along nothing."""

    def __init__(s, *a, **k):
        s.points = []
        s.kw = {}

    def interpolate(s, *a, **k):
        pts = k.get("Points", a[0] if a else [])
        s.points = list(pts)
        # The keywords are kept too - Tangents, TangentFlags, Scale - so a
        # test can see which ends were held to a direction and whether the
        # tangents went in as given: FreeCAD's default Scale=True
        # stretches them by the whole chord and the curve overshoots.
        s.kw = dict(k)

    def getKnots(s):
        # One knot a point, evenly over [0, 1] like the parameter below:
        # an interpolating spline has a knot at every point it goes
        # through, and a builder that cuts it into one edge a span cuts
        # there.
        k = len(s.points) - 1
        return [i / float(k) for i in range(k + 1)] if k > 0 else [0.0]

    def toShape(s, *a):
        sh = Shape("BSplineCurve", (len(s.points),))
        sh.points = list(s.points)
        sh.kw = dict(s.kw)
        # The edge's parameter range and its tangent, which a sweep reads
        # to start its profile square to the spine. Invented as widgets
        # they gave a profile "square" to nothing. The curve runs over
        # [0, 1] through its points evenly; the tangent is the unit chord
        # at the nearest point, which for densely sampled points is the
        # interpolating spline's direction there.
        sh.FirstParameter = 0.0
        sh.LastParameter = 1.0

        def tangent_at(u, pts=sh.points):
            k = len(pts) - 1
            if k < 1:
                raise ValueError("a curve through one point has no tangent")
            i = min(max(int(round(float(u) * k)), 0), k)
            a, b = (i, i + 1) if i < k else (i - 1, i)
            v = pts[b] - pts[a]
            ln = math.sqrt(v.x * v.x + v.y * v.y + v.z * v.z)
            return Vec(v.x / ln, v.y / ln, v.z / ln)
        sh.tangentAt = tangent_at

        def split(params, pts=sh.points):
            # Edge.split cuts the edge at the parameters and gives back a
            # wire of the pieces, in order; each piece keeps the points
            # it runs through (its ends included where they are points),
            # its own parameter range and the tangent there.
            k = len(pts) - 1
            cuts = [0.0] + sorted(float(x) for x in params) + [1.0]
            out = []
            for ua, ub in zip(cuts, cuts[1:]):
                e = Shape("BSplineCurve", ())
                e.points = [pts[i] for i in range(k + 1)
                            if ua - 1e-12 <= i / float(k) <= ub + 1e-12]
                e.FirstParameter, e.LastParameter = ua, ub
                e.tangentAt = tangent_at
                out.append(e)
            return Shape("Wire", (), tuple(out))
        sh.split = split
        PART_LOG.append(sh)
        return sh


Part.BSplineCurve = BSplineCurve
Part.Shape = Shape
Part.PART_LOG = PART_LOG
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
    """FreeCAD.Vector, with the arithmetic it actually has.

    Geometry code adds and subtracts vectors and asks for a Length; a Vec
    that cannot do that stops the first build routine that touches it, so
    the arithmetic is here rather than in whichever test needed it."""
    def __init__(s, x=0.0, y=0.0, z=0.0):
        if hasattr(x, "x"):
            x, y, z = x.x, x.y, x.z
        s.x, s.y, s.z = float(x), float(y), float(z)

    def __sub__(s, o): return Vec(s.x - o.x, s.y - o.y, s.z - o.z)
    def __add__(s, o): return Vec(s.x + o.x, s.y + o.y, s.z + o.z)
    def __mul__(s, k): return Vec(s.x * k, s.y * k, s.z * k)
    __rmul__ = __mul__

    def __neg__(s): return Vec(-s.x, -s.y, -s.z)
    # FreeCAD.Vector is a sequence of three: tuple(v), v[0] and x, y, z = v
    # all work on the real one, and geometry code that hands a point on as
    # a tuple relies on it.
    def __iter__(s): return iter((s.x, s.y, s.z))
    def __len__(s): return 3
    def __getitem__(s, i): return (s.x, s.y, s.z)[i]
    def __eq__(s, o):
        return (hasattr(o, "x") and s.x == o.x and s.y == o.y
                and s.z == o.z)
    def __hash__(s): return hash((s.x, s.y, s.z))
    def __repr__(s): return "Vec(%g, %g, %g)" % (s.x, s.y, s.z)

    @property
    def Length(s):
        return (s.x * s.x + s.y * s.y + s.z * s.z) ** 0.5

    def multiply(s, k):
        s.x, s.y, s.z = s.x * k, s.y * k, s.z * k
        return s
    def add(s, o): return s + o
    def sub(s, o): return s - o
    def dot(s, o): return s.x * o.x + s.y * o.y + s.z * o.z
    def cross(s, o):
        return Vec(s.y * o.z - s.z * o.y, s.z * o.x - s.x * o.z,
                   s.x * o.y - s.y * o.x)
    def normalize(s):
        L = s.Length
        if L > 0:
            s.x, s.y, s.z = s.x / L, s.y / L, s.z / L
        return s
    def getAngle(s, o):
        import math
        a, b = s.Length, o.Length
        if a <= 0 or b <= 0:
            return 0.0
        return math.acos(max(-1.0, min(1.0, s.dot(o) / (a * b))))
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
    def __init__(s, first=None, cols=None, *a, **k):
        W.__init__(s, *a, **k)
        # Qt takes either QTreeWidgetItem(strings) or
        # QTreeWidgetItem(parent, strings), and a panel is entitled to use
        # the second: a stub that only models the first makes correct code
        # fail a test, which teaches the wrong lesson.
        parent = None
        if isinstance(first, (Tree, TreeItem)):
            parent, cols = first, cols
        elif first is not None:
            cols = first
        s.cols = [str(c) for c in (cols or [])]
        s.data_ = {}
        s.kids = []
        s.tips = {}
        s.expanded = False
        if parent is not None:
            parent.addChild(s) if isinstance(parent, TreeItem) \
                else parent.addTopLevelItem(s)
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
    # A QTreeWidgetItem's tooltip is per column - setToolTip(col, text) -
    # unlike a widget's, which takes the text alone. W's one-argument
    # version inherited here made correct panel code raise a TypeError,
    # so the stub modelled the wrong class and the panel was the thing
    # that looked broken.
    def setToolTip(s, col, t=None):
        if t is None:
            col, t = 0, col
        s.tips[int(col)] = str(t)
    def toolTip(s, col=0):
        return s.tips.get(int(col), "")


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
    # Without these four, a dialog that edits its own rows - add, delete,
    # move up, move down - falls through to __getattr__ and quietly does
    # nothing, so a test of its Delete button passes having deleted no
    # row. They are the whole point of such a dialog, so they are real.
    def takeTopLevelItem(s, i):
        if not (0 <= i < len(s.tops)):
            return None
        it = s.tops.pop(i)
        if s.cur is it:
            s.cur = s.tops[min(i, len(s.tops) - 1)] if s.tops else None
        return it
    def insertTopLevelItem(s, i, it):
        s.tops.insert(max(0, min(int(i), len(s.tops))), it)
    def addTopLevelItems(s, lst):
        for x in lst:
            s.tops.append(x)
    def selectedItems(s):
        return [s.cur] if s.cur is not None else []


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
    # currentItem() is how a real QListWidget is read - a panel asks the
    # widget what is selected, not what row index is selected. Left to
    # W.__getattr__ it came back as an invented widget, so
    # currentItem().text() was a widget too: every string comparison
    # against it was false, and a dialog that switches on the selected
    # standard silently took the same branch whatever was picked. The
    # test could not have caught it; it could only have been written
    # around it.
    def currentItem(s):
        return W(s.items[s.row]) if 0 <= s.row < len(s.items) else None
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
        s._off = set()      # the tabs switched off, by index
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
    # A generator switches whole tabs off - the bolted connection's
    # Calculation tab with "Enables/disables calculation". Left to
    # __getattr__, setTabEnabled did nothing and isTabEnabled came back
    # as an invented, always-truthy widget, so "is the tab off?" could
    # not be asked at all.
    # The set is made in __init__, not read with a getattr default: W's
    # __getattr__ would hand back an invented widget for a missing _off.
    def setTabEnabled(s, i, on):
        if on:
            s._off.discard(int(i))
        else:
            s._off.add(int(i))
    def isTabEnabled(s, i):
        return int(i) not in s._off


class Vis(W):
    """Visibility now lives on W, where Qt puts it. Kept as a name because
    the widget map and the suites refer to it."""


_WIDGETS.update({"QRadioButton": Radio,
                 "QSpinBox": IntSpin, "QTreeWidget": Tree,
                 "QTreeWidgetItem": TreeItem, "QListWidget": ListW,
                 "QTabWidget": Tabs, "QPushButton": Vis,
                 "QGroupBox": Vis, "QWidget": Vis})


class FakeDoc(object):
    def __init__(s):
        s.objs = []
        s.sheets = {}
        s.trans = []
        s.recomputed = 0

    def openTransaction(s, n): s.trans.append(("open", n))
    def commitTransaction(s): s.trans.append(("commit",))
    def abortTransaction(s): s.trans.append(("abort",))
    def recompute(s): s.recomputed += 1

    def addObject(s, typ, name):
        o = FakeObj(typ, name + str(len(s.objs)), name)
        s.objs.append(o)
        if typ.startswith("Spreadsheet"):
            s.sheets[name] = o
        return o

    def getObject(s, name): return s.sheets.get(name)
    def getObjectsByLabel(s, lab):
        return [o for o in s.objs if getattr(o, "Label", None) == lab]

    @property
    def Objects(s): return list(s.objs)


class FakeObj(object):
    """A document object with NO catch-all __getattr__, so hasattr() tells
    the truth: that is what makes _set() go through addProperty the way it
    does in FreeCAD, instead of silently setting a plain attribute."""

    def __init__(s, typ, name, label):
        s.TypeId = typ
        s.Name = name
        s.Label = label
        s.props = {}
        s.cells = {}
        s.members = []

    def addProperty(s, typ, name, *a, **k):
        s.props[name] = typ
        setattr(s, name, None)
        return s

    # spreadsheet
    def set(s, k, v): s.cells[k] = v
    def clearAll(s): s.cells.clear()
    # group
    def addObject(s, o): s.members.append(o)
