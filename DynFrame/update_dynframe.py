# DynFrame updater - one HTTPS connection to codeload.github.com, which is a
# different host from api.github.com (the one that timed out).
import os, io, zipfile, urllib.request, FreeCAD
URL = ("https://codeload.github.com/AEmmanueln/dyncad-studio/zip/"
       "refs/heads/claude/sleepy-ramanujan-96b3y6")
dst = os.path.join(FreeCAD.getUserAppDataDir(), "Mod", "DynFrame")
print("downloading ...")
raw = urllib.request.urlopen(URL, timeout=60).read()
print("got %.1f MB, extracting ..." % (len(raw) / 1048576.0))
z = zipfile.ZipFile(io.BytesIO(raw))
root = z.namelist()[0].split("/")[0] + "/DynFrame/"
n = 0
for name in z.namelist():
    if not name.startswith(root) or name.endswith("/"):
        continue
    rel = name[len(root):]
    lp = os.path.join(dst, rel.replace("/", os.sep))
    os.makedirs(os.path.dirname(lp), exist_ok=True)
    with open(lp, "wb") as f:
        f.write(z.read(name))
    n += 1
print("DynFrame updated: %d files -> %s" % (n, dst))
