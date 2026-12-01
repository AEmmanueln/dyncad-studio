"""Update DynFrame from GitHub, one plain text file at a time.

Why not a zip: scanning / DLP proxies routinely hold or drop .zip downloads,
which shows up as "TimeoutError: The read operation timed out" part-way
through a transfer that connected fine. Plain .py and .svg files go straight
through. This also means a stall costs one small file, not the whole archive.

Paste the whole file into FreeCAD's Python console, or
    exec(open(r"C:\\path\\to\\update_dynframe.py").read())
Then restart FreeCAD and pick the DynFrame workbench.
"""
import os
import urllib.request

REPO = "AEmmanueln/dyncad-studio"
REF = "claude/sleepy-ramanujan-96b3y6"
BASE = "https://raw.githubusercontent.com/%s/%s/DynFrame/" % (REPO, REF)
TIMEOUT = 120          # per file, not for the whole update
TRIES = 4              # a stalled file is retried rather than failing the run


def _get(rel, tries=TRIES):
    last = None
    for attempt in range(1, tries + 1):
        try:
            req = urllib.request.Request(
                BASE + rel.replace(os.sep, "/"),
                headers={"User-Agent": "DynFrame-updater",
                         "Cache-Control": "no-cache"})
            return urllib.request.urlopen(req, timeout=TIMEOUT).read()
        except Exception as e:
            last = e
            print("   retry %d/%d (%s): %s" % (attempt, tries, rel, e))
    raise last


def update():
    try:
        import FreeCAD
        dst = os.path.join(FreeCAD.getUserAppDataDir(), "Mod", "DynFrame")
    except Exception:
        dst = os.path.join(os.path.expanduser("~"), "DynFrame")
    print("target: %s" % dst)
    names = [ln.strip() for ln in
             _get("MANIFEST.txt").decode("utf-8").splitlines() if ln.strip()]
    print("%d files to fetch" % len(names))
    done = 0
    failed = []
    for rel in names:
        try:
            data = _get(rel)
        except Exception as e:
            failed.append((rel, e))
            print(" !! FAILED %s: %s" % (rel, e))
            continue
        lp = os.path.join(dst, *rel.split("/"))
        os.makedirs(os.path.dirname(lp), exist_ok=True)
        with open(lp, "wb") as f:
            f.write(data)
        done += 1
        if done % 10 == 0 or done == len(names):
            print("   %d/%d ..." % (done, len(names)))
    if failed:
        print("\n%d file(s) did NOT download:" % len(failed))
        for rel, e in failed:
            print("   %s  (%s)" % (rel, e))
        print("DynFrame is INCOMPLETE - re-run to pick up just these.")
    else:
        print("\nDynFrame updated: %d files -> %s" % (done, dst))
        print("Restart FreeCAD, then select the DynFrame workbench.")
    return not failed


update()
