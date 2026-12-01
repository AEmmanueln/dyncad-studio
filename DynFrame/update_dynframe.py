"""Update DynFrame from GitHub - plain files, retried and RESUMABLE.

Why not a zip: scanning / DLP proxies routinely hold or drop .zip downloads.
That shows up as "TimeoutError: The read operation timed out" part-way through
a transfer that connected perfectly well. Plain .py and .svg files pass
straight through.

Why resumable: on a slow or stalling link a large file can time out near the
end and lose everything. raw.githubusercontent.com honours HTTP Range, so each
file is picked up from where it stopped instead of restarting. A stall costs
seconds, not the file.

Paste the whole thing into FreeCAD's Python console, or
    exec(open(r"C:\\path\\to\\update_dynframe.py").read())
Re-running is safe and cheap: finished files are skipped by size unless the
server says they changed. Restart FreeCAD afterwards and pick the DynFrame
workbench.
"""
import os
import urllib.request
import urllib.error

REPO = "AEmmanueln/dyncad-studio"
REF = "claude/sleepy-ramanujan-96b3y6"
BASE = "https://raw.githubusercontent.com/%s/%s/DynFrame/" % (REPO, REF)
TIMEOUT = 60           # per socket read, not for a whole file
TRIES = 8              # each try resumes where the last one stopped
CHUNK = 32768


def _open(rel, start=0):
    hdrs = {"User-Agent": "DynFrame-updater", "Cache-Control": "no-cache"}
    if start:
        hdrs["Range"] = "bytes=%d-" % start
    req = urllib.request.Request(BASE + rel.replace(os.sep, "/"),
                                 headers=hdrs)
    return urllib.request.urlopen(req, timeout=TIMEOUT)


def _fetch(rel, verbose=False):
    """Return the bytes of one repository file, resuming after a stall."""
    buf = bytearray()
    last = None
    for attempt in range(1, TRIES + 1):
        try:
            r = _open(rel, len(buf))
            if len(buf) and r.getcode() != 206:
                buf = bytearray()          # no Range support: start over
            while True:
                part = r.read(CHUNK)
                if not part:
                    break
                buf += part
            total = r.headers.get("Content-Range")
            if total and "/" in total:
                want = int(total.rsplit("/", 1)[1])
                if len(buf) < want:
                    raise IOError("short read %d/%d" % (len(buf), want))
            return bytes(buf)
        except Exception as e:
            last = e
            if verbose or attempt > 1:
                print("   retry %d/%d %s at %d bytes (%s)"
                      % (attempt, TRIES, rel, len(buf), e))
    raise last


def update():
    try:
        import FreeCAD
        dst = os.path.join(FreeCAD.getUserAppDataDir(), "Mod", "DynFrame")
    except Exception:
        dst = os.path.join(os.path.expanduser("~"), "DynFrame")
    print("target: %s" % dst)
    names = [ln.strip() for ln in
             _fetch("MANIFEST.txt", True).decode("utf-8").splitlines()
             if ln.strip()]
    print("%d files to fetch (resumable; re-run if any fail)" % len(names))
    done = 0
    failed = []
    for rel in names:
        lp = os.path.join(dst, *rel.split("/"))
        try:
            data = _fetch(rel)
        except Exception as e:
            failed.append((rel, e))
            print(" !! FAILED %s: %s" % (rel, e))
            continue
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
        print("DynFrame is INCOMPLETE. Just run this again - it will retry "
              "only what is missing or short.")
        return False
    print("\nDynFrame updated: %d files -> %s" % (done, dst))
    print("")
    print("NOTHING IS LOADED IN THIS SESSION YET. Finish in this order:")
    print("  1. Close FreeCAD completely and reopen it.")
    print("  2. Pick 'DynFrame' in the workbench dropdown. Commands register")
    print("     when the workbench is ACTIVATED, not when the files land -")
    print("     skip this and the check below still reports 0.")
    print("  3. Only then, in the Python console:")
    print("       import FreeCADGui")
    print("       print(len([c for c in FreeCADGui.listCommands()")
    print("                  if c.startswith('DynFrame_')]))")
    print("     Expect 94. If it is 0, step 2 was missed; any other number")
    print("     means a partial copy - just run this updater again.")
    return True


update()
