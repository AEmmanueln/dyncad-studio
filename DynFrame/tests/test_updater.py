"""Updater test: force a stall mid-download and prove the resume is exact.

Needs network access to raw.githubusercontent.com. Run from the repository
root:  python3 DynFrame/tests/test_updater.py

The updater exists because a scanning proxy can hold a .zip until the read
times out; it fetches plain files and resumes each one with HTTP Range. This
injects two stalls into the largest module and checks the recovered bytes are
identical to the file in the repository, so a resume can never silently
assemble a corrupt module.

NOTE: raw.githubusercontent.com caches for 5 minutes (max-age=300). Run this
straight after a push and it compares the PREVIOUS commit's bytes against
your working copy and reports a mismatch that is not one. The byte counts it
prints tell the two apart: a cache miss is short by exactly the size of your
last commit's changes, while a genuine resume bug gives the right length
with the wrong contents. Wait out the five minutes and run it again.
"""
import sys, types, os, hashlib
fake = types.ModuleType("FreeCAD")
fake.getUserAppDataDir = lambda: os.environ.get(
    "FAKE_APPDATA", os.path.join(os.path.dirname(__file__), "_tmp"))
sys.modules["FreeCAD"] = fake
ns = {"__name__": "upd"}
src = open("DynFrame/update_dynframe.py", encoding="utf-8").read()
src = src.replace("\nupdate()\n", "\n")          # import without running
exec(compile(src, "upd", "exec"), ns)

real_open = ns["_open"]
state = {"kills": 0}

class Truncating:
    """Wraps a real response and dies part-way through, once per attempt."""
    def __init__(self, r, cut):
        self.r = r; self.left = cut
        self.headers = r.headers
    def getcode(self): return self.r.getcode()
    def read(self, n=-1):
        if self.left <= 0:
            raise OSError("simulated stall (read timed out)")
        n = self.left if (n < 0 or n > self.left) else n
        d = self.r.read(n); self.left -= len(d); return d

def flaky(rel, start=0):
    r = real_open(rel, start)
    # kill the first two attempts on the big module after ~120 KB each
    if rel == "dynframe_commands.py" and state["kills"] < 2:
        state["kills"] += 1
        return Truncating(r, 120000)
    return r

ns["_open"] = flaky
got = ns["_fetch"]("dynframe_commands.py", True)
want = open("DynFrame/dynframe_commands.py", "rb").read()
print("\nstalls injected      : %d" % state["kills"])
print("bytes recovered      : %d" % len(got))
print("bytes in the repo    : %d" % len(want))
print("sha256 match         : %s" % (hashlib.sha256(got).hexdigest()
                                     == hashlib.sha256(want).hexdigest()))
assert got == want, "resume produced a corrupt file"
print("\nRESUME VERIFIED: two mid-transfer stalls, file recovered byte-exact")
