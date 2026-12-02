"""Package the INSTALLED DynFrame into a single zip for another machine.

Run it in the FreeCAD Python console on the PC that already works. It writes
DynFrame_portable.zip next to your Documents folder (or the path you set
below). Carry that on a USB stick - no network is needed at either end,
which matters on a site PC that cannot reach GitHub.

On the target PC, run tools/install_portable.py (also inside the zip).
"""
import os
import zipfile

OUT = None          # set a full path to override, e.g. r"D:\\DynFrame.zip"


def pack(out=None):
    import FreeCAD
    src = os.path.join(FreeCAD.getUserAppDataDir(), "Mod", "DynFrame")
    if not os.path.isdir(src):
        raise IOError("DynFrame is not installed at %s" % src)
    # If this script itself predates part of the release, the copy being
    # packaged is incomplete - better to say so than to hand someone a zip
    # that is quietly missing files.
    man = os.path.join(src, "MANIFEST.txt")
    if os.path.isfile(man):
        want = [l.strip() for l in open(man, encoding="utf-8") if l.strip()]
        missing = [f for f in want
                   if not os.path.isfile(os.path.join(src, *f.split("/")))]
        if missing:
            print("WARNING: this install is missing %d file(s) the manifest "
                  "lists, e.g. %s" % (len(missing), ", ".join(missing[:4])))
            print("         Run the updater again first, then re-run this - "
                  "otherwise the zip carries the same gaps to the other PC.")
            print("")
    if out is None:
        out = OUT or os.path.join(os.path.expanduser("~"),
                                  "DynFrame_portable.zip")
    skip_dirs = {"__pycache__", ".git"}
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(src):
            dirs[:] = [d for d in dirs if d not in skip_dirs]
            for f in files:
                if f.endswith((".pyc", ".pyo")):
                    continue
                full = os.path.join(root, f)
                rel = os.path.relpath(full, src).replace(os.sep, "/")
                z.write(full, "DynFrame/" + rel)
                n += 1
    size = os.path.getsize(out) / 1048576.0
    print("packed %d files -> %s  (%.1f MB)" % (n, out, size))
    print("")
    print("On the OTHER PC:")
    print("  1. Copy that zip across (USB, email, share - no network needed).")
    print("  2. Unzip it somewhere, then in that PC's FreeCAD Python")
    print("     console run these two lines, with your own path:")
    print(r"       ZIP = r'D:\DynFrame_portable.zip'")
    print(r"       exec(open(r'D:\DynFrame\tools\install_portable.py')"
          r".read())")
    print("     Or simply unzip so the inner DynFrame folder lands in that")
    print("     PC's FreeCAD user dir under  Mod\\  - same result.")
    print("  3. Restart FreeCAD and pick DynFrame in the workbench dropdown.")
    return out


pack()
