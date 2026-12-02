"""Install DynFrame on a machine with NO network, from the portable zip.

Put DynFrame_portable.zip anywhere the target PC can read, then in that
PC's FreeCAD Python console:

    ZIP = r"D:\\DynFrame_portable.zip"
    exec(open(r"D:\\install_portable.py").read())

or edit ZIP below and run this file. It unpacks into the correct Mod folder
for whichever FreeCAD version is running, so the path is never guessed.
"""
import os
import zipfile

ZIP = None          # set to the full path of DynFrame_portable.zip


def install(zip_path=None):
    import FreeCAD
    zip_path = zip_path or ZIP
    if not zip_path:
        raise ValueError("set ZIP to the full path of DynFrame_portable.zip")
    if not os.path.isfile(zip_path):
        raise IOError("not found: %s" % zip_path)
    mod = os.path.join(FreeCAD.getUserAppDataDir(), "Mod")
    os.makedirs(mod, exist_ok=True)
    n = 0
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            if name.endswith("/") or ".." in name or name.startswith("/"):
                continue                      # ignore anything path-escaping
            dest = os.path.join(mod, *name.split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as f:
                f.write(z.read(name))
            n += 1
    print("installed %d files -> %s" % (n, os.path.join(mod, "DynFrame")))
    print("Restart FreeCAD, then pick DynFrame in the workbench dropdown.")
    return os.path.join(mod, "DynFrame")


if ZIP:
    install()
