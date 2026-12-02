# Installing DynFrame on another PC

DynFrame is a **pure-Python FreeCAD workbench**. Nothing is compiled, and the
only library it needs is numpy, which FreeCAD already ships. So moving it to
another machine is just getting the folder there.

The structural side works with **nothing but FreeCAD**. CFD is different —
see the bottom of this page.

## Where it has to go

Into the `Mod` folder of that PC's FreeCAD user directory. Do not guess the
path — ask FreeCAD, in its Python console:

```python
import os, FreeCAD
print(os.path.join(FreeCAD.getUserAppDataDir(), "Mod"))
```

On Windows with FreeCAD 1.1 that is typically
`C:\Users\<you>\AppData\Roaming\FreeCAD\v1-1\Mod`, but the version folder
varies, which is exactly why you should ask rather than assume.

## Route A — the other PC has internet (easiest)

In its FreeCAD Python console, one line:

```python
exec("import urllib.request as u\nexec(u.urlopen('https://raw.githubusercontent.com/AEmmanueln/dyncad-studio/claude/sleepy-ramanujan-96b3y6/DynFrame/update_dynframe.py',timeout=60).read().decode())")
```

## Route B — no internet on the other PC (USB stick)

On the PC that already works, in its FreeCAD Python console:

```python
exec(open(r"C:\Users\<you>\AppData\Roaming\FreeCAD\v1-1\Mod\DynFrame\tools\pack_portable.py").read())
```

That writes `DynFrame_portable.zip` (about 0.5 MB) to your home folder and
prints what to do next. Copy it across, then on the target PC either:

- unzip it so the inner `DynFrame` folder lands in that PC's `Mod` folder, or
- run the installer, which finds the right `Mod` folder itself:

```python
ZIP = r"D:\DynFrame_portable.zip"
exec(open(r"D:\DynFrame\tools\install_portable.py").read())
```

## Route C — plain copy

Copy the whole `Mod\DynFrame` folder from one PC's FreeCAD user directory to
the other's. Skip `__pycache__` — those are compiled caches for one specific
Python build and are rebuilt automatically.

## Afterwards, on the target PC

1. **Close FreeCAD completely and reopen it.** Nothing loads in a session
   that was already running.
2. **Pick DynFrame in the workbench dropdown.** Commands register when the
   workbench is *activated*, not when the files appear.
3. Check:

```python
import FreeCADGui
print(len([c for c in FreeCADGui.listCommands() if c.startswith("DynFrame_")]))
```

96 at the time of writing. **0 almost always means step 2 was skipped**, not
a failed copy. A number between is a partial copy — recopy.

If DynFrame is missing from the dropdown entirely, the folder is in the wrong
place: re-read "Where it has to go" above and compare.

## CFD needs more than FreeCAD

The structural half is self-contained. The CFD half **drives OpenFOAM** — it
writes the case, and OpenFOAM solves it — so the target PC also needs:

- **OpenFOAM**, on Windows through WSL (or blueCFD). DynFrame generates the
  commands to paste into that terminal; see `CFD_with_OpenFOAM.md`.
- **ParaView**, to view results. DynFrame converts results to VTK for it.

Neither is bundled and neither installs from here. Without them the CFD
commands still build and write the case files, but nothing will solve or
display them. The structural commands are entirely unaffected.

## What NOT to copy

- `__pycache__` — tied to one Python build.
- Your `.FCStd` models — those are documents, independent of the workbench,
  and open on any PC that has DynFrame installed.
