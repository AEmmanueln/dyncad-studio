"""Registration test: exec InitGui.py the way FreeCAD does (separate
globals/locals, no __file__) and confirm the workbench registers and every
DynFrame command is added. Run:  python3 DynFrame/tests/test_registration.py"""
import sys, types, os
DF = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, DF)

# minimal mocks so dynframe_commands import works in Initialize()
for name in ["Part"]:
    m=types.ModuleType(name); sys.modules[name]=m
class _Any:
    def __init__(s,*a,**k): pass
    def __getattr__(s,k): return _Any()
    def __call__(s,*a,**k): return _Any()
    def __mul__(s,o): return _Any()
    def __add__(s,o): return _Any()
    def __sub__(s,o): return _Any()
sys.modules["Part"].__dict__.update({k:_Any() for k in ["makePolygon","Face","Wire","makeCircle","makeBox","export"]})

FreeCAD=types.ModuleType("FreeCAD")
FreeCAD.getUserAppDataDir=lambda: os.path.join(os.getcwd(),"DynFrame")+os.sep+".."+os.sep  # dummy
FreeCAD.Vector=_Any; FreeCAD.Rotation=_Any; FreeCAD.Placement=_Any; FreeCAD.Matrix=_Any
class _C:
    def PrintMessage(s,*a): pass
    def PrintError(s,*a): print("PrintError:",a)
FreeCAD.Console=_C(); FreeCAD.ActiveDocument=None; FreeCAD.ParamGet=lambda s:_Any(); FreeCAD.newDocument=lambda *a:None
sys.modules["FreeCAD"]=FreeCAD

_CMDS={}
class Workbench:
    def appendToolbar(self,n,c): pass
    def appendMenu(self,n,c): pass
_registered=[]
FreeCADGui=types.ModuleType("FreeCADGui")
FreeCADGui.Workbench=Workbench
FreeCADGui.addWorkbench=lambda wb:_registered.append(wb)
FreeCADGui.addCommand=lambda n,c:_CMDS.__setitem__(n,c)
FreeCADGui.getMainWindow=lambda:None
FreeCADGui.Selection=_Any(); FreeCADGui.activeDocument=lambda:None; FreeCADGui.SendMsgToActiveView=lambda m:None
FreeCADGui.activateWorkbench=lambda n:None; FreeCADGui.runCommand=lambda n:None
sys.modules["FreeCADGui"]=FreeCADGui

PySide=types.ModuleType("PySide"); QtGui=types.ModuleType("PySide.QtGui"); QtWidgets=types.ModuleType("PySide.QtWidgets")
for mm in (QtGui,QtWidgets):
    mm.QMessageBox=_Any(); mm.QInputDialog=_Any(); mm.QFileDialog=_Any()
PySide.QtGui=QtGui; PySide.QtWidgets=QtWidgets
sys.modules["PySide"]=PySide; sys.modules["PySide.QtGui"]=QtGui; sys.modules["PySide.QtWidgets"]=QtWidgets

# ---- THE REAL TEST: exec InitGui.py the way FreeCAD does: SEPARATE globals/locals, no __file__ ----
path=os.path.join(DF,"InitGui.py")
src=open(path,encoding="utf-8").read()
g={}; l={}   # separate dicts, __file__ absent -> replicates FreeCAD startup
try:
    exec(compile(src, path, "exec"), g, l)
    print("exec with SEPARATE globals/locals: OK (no NameError)")
except Exception as e:
    import traceback; traceback.print_exc(); print("FAILED"); sys.exit(1)

print("addWorkbench called:", len(_registered)==1)
wb=_registered[0]
print("workbench MenuText:", wb.MenuText)
# now exercise Initialize() under the same instance (methods do local imports)
wb.Initialize()
print("Initialize() ran; commands registered:", len(_CMDS))
assert len(_registered)==1 and len(_CMDS)>=12

# ---- integrity: every command has a class, an existing icon, and a home in
# the GUI. A command registered but left out of every toolbar/menu, or one
# pointing at a missing icon file, is invisible or blank to the user. ----
import re
_src=open(os.path.join(DF,"dynframe_commands.py"),encoding="utf-8").read()
_gui=open(path,encoding="utf-8").read()
_icons=sorted(set(re.findall(r'_icon\("([^"]+)"\)', _src)))
_miss=[n for n in _icons if not os.path.exists(os.path.join(DF,"icons","%s.svg"%n))]
assert not _miss, "icon file(s) missing: %s"%_miss
_regs=re.findall(r'_add\("(DynFrame_[A-Za-z0-9_]+)",\s*([A-Za-z0-9_]+)\)', _src)
_noclass=[c for (c,k) in _regs
          if ("class %s:"%k) not in _src and ("class %s("%k) not in _src]
assert not _noclass, "registered with no class: %s"%_noclass
_orphan=[c for (c,_k) in _regs if c not in _gui]
assert not _orphan, "registered but in no toolbar/menu: %s"%_orphan
print("integrity: %d commands, %d icons, all classed / iconed / reachable"
      %(len(_regs), len(_icons)))

# ---- toolbar groups: a dropdown must actually point at live commands ----
# The toolbar is built from command GROUPS now (FreeCAD renders a command
# with GetCommands() as a dropdown), which is what brings it down from
# ninety-nine flat icons to about a dozen buttons. A group that names a
# command that does not exist renders as an empty or broken dropdown, and a
# group whose ICON attribute points nowhere renders blank - neither of which
# the checks above would catch, because they look for _icon("literal") and a
# group writes _icon(self.ICON).
import dynframe_commands as _DC
_names = set(c for (c, _k) in _regs)
_groups = {}
for (_c, _k) in _regs:
    _cls = getattr(_DC, _k, None)
    if _cls is None:
        continue
    _obj = _cls() if isinstance(_cls, type) else _cls
    if hasattr(_obj, "GetCommands"):
        _groups[_c] = list(_obj.GetCommands())
        _ic = getattr(_obj, "ICON", None)
        assert _ic, "%s has no ICON" % _c
        assert os.path.exists(os.path.join(DF, "icons", "%s.svg" % _ic)), \
            "%s points at a missing icon %r" % (_c, _ic)
assert _groups, "no toolbar groups found - the toolbar would be flat again"
_bad = {c: [x for x in v if x not in _names] for c, v in _groups.items()}
_bad = {c: v for c, v in _bad.items() if v}
assert not _bad, "group(s) naming unregistered commands: %s" % _bad
_in_group = set(x for v in _groups.values() for x in v)
_dupe = [x for x in _in_group
         if sum(1 for v in _groups.values() if x in v) > 1]
assert not _dupe, "command(s) in more than one group: %s" % sorted(set(_dupe))
# a dropdown's NAME is all the user sees of it until they open it, so it has
# to say what is behind it: present, short enough to read in a toolbar, not a
# repeat of another group's, and the group has to be worth collapsing at all
_texts = {}
for _c in _groups:
    _k = dict(_regs)[_c]
    _obj = getattr(_DC, _k)()
    _tx = getattr(_obj, "TEXT", "")
    _tp = getattr(_obj, "TIP", "")
    assert _tx and len(_tx) <= 28, "%s: %r is no name for a dropdown" % (_c, _tx)
    assert _tx[0].isupper(), "%s: %r should start with a capital" % (_c, _tx)
    assert len(_tp) >= 20, "%s has no tooltip worth the name" % _c
    assert _tx not in _texts, "%s and %s are both called %r" % (_c, _texts.get(_tx), _tx)
    _texts[_tx] = _c
    assert len(_groups[_c]) >= 2, \
        "%s holds %d command(s) - not worth a dropdown" % (_c, len(_groups[_c]))
print("groups: %d dropdowns covering %d commands, none missing, none "
      "duplicated, every group icon present, every name distinct and "
      "readable (%s)"
      % (len(_groups), len(_in_group),
         ", ".join(sorted(_texts.keys())[:4]) + ", ..."))

# ---- the toolbar really is compact, and nothing fell off the menus ----
import re as _re
_tb = _re.findall(r'appendToolbar\("[^"]+", (\w+)\)', _gui)
_lists = dict(_re.findall(r'^\s+(\w+) = \[([^\]]*)\]', _gui, _re.M))
_btn = 0
for _nm in _tb:
    _body = _lists.get(_nm, "")
    _btn += len(_re.findall(r'"(DynFrame_\w+)"', _body))
assert 0 < _btn <= 30, "the toolbar is back to %d buttons" % _btn
# every plain command must still be reachable from a menu even though the
# toolbar no longer lists it one by one
# the menus are built from list VARIABLES, so resolve them (including the
# ones made by adding lists together) before deciding what is reachable
_alias = dict(_re.findall(r"^\s+(\w+) = ((?:\w+ \+ )+\w+)\s*$", _gui, _re.M))


def _expand(expr, depth=0):
    out = set(_re.findall(r'"(DynFrame_\w+)"', expr))
    if depth > 4:
        return out
    for _v in _re.findall(r"\b([A-Za-z_]\w*)\b", expr):
        if _v in _lists:
            out |= set(_re.findall(r'"(DynFrame_\w+)"', _lists[_v]))
        elif _v in _alias:
            out |= _expand(_alias[_v], depth + 1)
    return out


_menu_names = set()
for _call in _re.findall(r"appendMenu\((.*?)\)\n", _gui, _re.S):
    _menu_names |= _expand(_call)
_plain = [c for c in _names if c not in _groups]
_lost = [c for c in _plain if c not in _menu_names and c not in _in_group]
assert not _lost, "command(s) in no menu and no group: %s" % sorted(_lost)
# and the bars are named for the stage of work they belong to, not "Toolbar 3"
_barnames = _re.findall(r'appendToolbar\("([^"]+)"', _gui)
assert all(b.startswith("DynFrame") for b in _barnames), _barnames
assert len(set(_barnames)) == len(_barnames), _barnames
print("toolbar: %d buttons across %d bars (was %d flat icons): %s"
      % (_btn, len(_tb), len(_plain),
         ", ".join(b.split(" ")[-1] for b in _barnames)))
print("         every one of the %d commands is still reachable from a menu "
      "or a group" % len(_plain))
# ---- the updater ships exactly what the repository tracks ----
# MANIFEST.txt is the list update_dynframe.py downloads. Regenerating it
# before staging new files silently omits them, so a fresh install is
# missing code while every other check still passes. Catch that here.
import subprocess
_man = os.path.join(DF, "MANIFEST.txt")
if os.path.isfile(_man):
    _listed = sorted(l.strip() for l in open(_man, encoding="utf-8")
                     if l.strip())
    _g = subprocess.run(["git", "ls-files", "DynFrame"],
                        cwd=os.path.dirname(DF), capture_output=True,
                        text=True)
    if _g.returncode == 0 and _g.stdout.strip():
        _tracked = sorted(
            l[len("DynFrame/"):] for l in _g.stdout.split("\n")
            if l.startswith("DynFrame/")
            and not l.startswith("DynFrame/tests/")
            and l not in ("DynFrame/MANIFEST.txt", "DynFrame/.gitignore"))
        _missing = [f for f in _tracked if f not in _listed]
        _extra = [f for f in _listed if f not in _tracked]
        assert not _missing, ("MANIFEST.txt is missing tracked file(s) - the "
                              "updater would ship an incomplete install: %s"
                              % _missing)
        assert not _extra, ("MANIFEST.txt lists file(s) that are not tracked "
                            "- the updater would 404 on them: %s" % _extra)
        print("manifest: %d files, matches git exactly" % len(_listed))

print("PASS: InitGui registers and initializes under FreeCAD-style exec")
