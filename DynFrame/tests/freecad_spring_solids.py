"""The spring solids, built in FreeCAD itself.

The test battery runs against a stand-in for FreeCAD and cannot tell
whether OpenCascade can actually sweep the wire or cut it to its seats;
this script can, and needs FreeCAD to run. Every spring is built by the
generator's own builder - a compression spring ground flat to its seats,
an extension spring with its hooks, a torsion spring with its arms - and
judged as a solid: valid, in one piece, its volume against the closed
form (coil_volume, checked in validate.py against the tube's volume
integral; for an extension or torsion spring the wire's area times its
centreline's length) and its extent along the axis against what the
centreline says it must be.

Run it with FreeCAD's command line, from anywhere:
    freecadcmd DynFrame/tests/freecad_spring_solids.py
It ends with "ALL SPRING SOLID CHECKS PASSED", or the count that failed.
"""
import sys, os, math, time, traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(
    __file__))))


def main():
    import FreeCAD
    import Part
    import dynframe_spring as S
    import dynframe_commands as C
    V = FreeCAD.Vector
    fails = []

    def note(ok, msg):
        print(("ok   " if ok else "FAIL ") + msg)
        sys.stdout.flush()
        if not ok:
            fails.append(msg)

    def axial(body, o, w, lo, hi):
        """Least and greatest height of the body along the axis w from o:
        the exact distance from it to a plane square to the axis a little
        below lo and a little above hi."""
        big = 1000.0
        u = w.cross(V(1, 0, 0)) if abs(w.x) < 0.9 else w.cross(V(0, 1, 0))
        u.normalize()
        out = []
        for h, sg in ((lo - 5.0, 1.0), (hi + 5.0, -1.0)):
            c = o + w * h
            pl = Part.makePlane(2 * big, 2 * big,
                                c - u * big - w.cross(u) * big, w, u)
            out.append(h + sg * body.distToShape(pl)[0])
        return out[0], out[1]

    def frame_of(place):
        fr = C._spr_frame(place)[0] if place else C._SPR_ORIGIN
        return V(*fr[0]), V(*fr[1][2])

    # ------------------------------------------------------ compression
    print("--- compression springs, ground to their seats")

    def end_reach(prof, R, r, at):
        # an unground end stands on its seat: the wire's end disc, square
        # to the wire, reaches r sqrt(1 - Tz^2) below (above) its centre
        (t0, z0), (t1, z1) = (prof[0], prof[1]) if at == 0 else \
            (prof[-2], prof[-1])
        c = (z1 - z0) / (t1 - t0)
        tz = c / math.sqrt(R * R + c * c)
        return r * math.sqrt(1.0 - tz * tz)

    def comp(tag, upd, inst=S.INST_WORK, calc=True, place=None):
        m = S.comp_defaults()
        m.update(upd)
        m["installed"] = inst
        r = S.comp_calculate(m) if calc else None
        if r is not None and (r.get("fatal") or not r.get("rows")):
            note(False, "%s: the calculation failed %s" % (tag, r["msgs"]))
            return
        if r is not None:
            rw = r["rows"]
            d, D, n = rw["d"], rw["D"], rw["n"]
            L = S.comp_installed_length(m, r)
        else:
            d, D, n, L0, _t = S.comp_dims(m)
            L = float(m["Lcustom"]) if inst == S.INST_CUSTOM else L0
        zo1, zo2 = float(m["zo1"]), float(m["zo2"])
        prof = S.coil_profile(d, D, n, m["nz1"], m["nz2"], m["nt1"],
                              m["nt2"], zo1, zo2, L)[0]
        t0 = time.time()
        made, notes = C._spr_build(None, m, r, place or {})
        dt = time.time() - t0
        if not made:
            note(False, "%s: nothing was built %s" % (tag, notes))
            return
        b = made[0]
        ground = zo1 > 0 or zo2 > 0
        cut = any("cut flat" in x for x in notes)
        dm = d * (1.0 - C._SPR_THIN) if ground else d
        want = S.coil_volume(prof, D, dm, 0.0 if ground else None,
                             L if ground else None)
        dev = b.Volume / want - 1.0
        o, w = frame_of(place)
        lo, hi = axial(b, o, w, 0.0, L)
        # a ground end is flat on its seat; an unground one stands on it
        R, rr = 0.5 * D, 0.5 * dm
        want_lo = 0.0 if zo1 > 0 else prof[0][1] - end_reach(prof, R, rr, 0)
        want_hi = L if zo2 > 0 else prof[-1][1] + end_reach(prof, R, rr, -1)
        ok = (b.isValid() and len(b.Solids) == 1 and cut == ground
              and abs(dev) < C._SPR_VOL_TOL
              and abs(lo - want_lo) < 1e-4 and abs(hi - want_hi) < 1e-4)
        note(ok, "%-38s L %7.3f valid %s x%d %-8s V %+.4f %% axial "
             "%.5f..%.5f (want %.5f..%.5f) [%.1fs]"
             % (tag, L, b.isValid(), len(b.Solids),
                "cut" if cut else ("UNCUT" if ground else "unground"),
                100 * dev, lo, hi, want_lo, want_hi, dt))
        if ground and not cut:
            print("     " + " | ".join(notes))

    for inst in (S.INST_WORK, S.INST_MIN, S.INST_MAX):
        comp("defaults at %s" % inst, {}, inst)
    comp("calculation off, at the free length", {}, calc=False)
    comp("Custom 40 mm", {"Lcustom": 40.0}, S.INST_CUSTOM)
    for zo in (0.25, 0.5, 1.0):
        comp("ground %.2f d at both ends" % zo, {"zo1": zo, "zo2": zo})
    comp("ground 1 d at both ends, solid", {"zo1": 1.0, "zo2": 1.0},
         S.INST_MAX)
    comp("start ground 1 d, end unground", {"zo1": 1.0, "zo2": 0.0})
    comp("start unground, end ground 0.5 d", {"zo1": 0.0, "zo2": 0.5})
    comp("end unground, at Max. Load", {"zo2": 0.0}, S.INST_MAX)
    comp("2 closed, 1 transition coil, ground 1 d",
         {"nz1": 2.0, "nz2": 2.0, "nt1": 1.0, "nt2": 1.0, "zo1": 1.0,
          "zo2": 1.0})
    comp("open ends ground 0.25 d", {"nz1": 0.0, "nz2": 0.0, "zo1": 0.25,
                                     "zo2": 0.25})
    comp("left hand on an axis along Y", {"coil": S.COIL_LEFT},
         place={"axis": ((5.0, -3.0, 7.0), (0.0, 1.0, 0.0)),
                "plane": ((0.0, 4.0, 0.0), (0.0, 1.0, 0.0))})
    comp("unground at both ends", {"zo1": 0.0, "zo2": 0.0})
    comp("d 0.5, D 4, n 12", {"d": 0.5, "Dval": 4.0, "n": 12.0,
                              "L0": 14.0}, calc=False)
    comp("d 6, D 40, n 6, ground 1 d", {"d": 6.0, "Dval": 40.0, "n": 6.0,
                                        "L0": 110.0, "zo1": 1.0,
                                        "zo2": 1.0}, calc=False)

    # -------------------------------------------------------- extension
    print("--- extension springs, with their hooks")

    def reach(pts, r):
        """The swept wire's extent along the axis from the centreline
        alone: each point's circle, square to the wire, reaches
        r sqrt(1 - Tz^2) above and below it."""
        lo, hi = 1e9, -1e9
        n = len(pts)
        for i in range(n):
            a, b = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
            t = [b[k] - a[k] for k in range(3)]
            tz = t[2] / math.sqrt(sum(x * x for x in t))
            h = r * math.sqrt(max(0.0, 1.0 - tz * tz))
            lo, hi = min(lo, pts[i][2] - h), max(hi, pts[i][2] + h)
        return lo, hi

    def judge(tag, body, d, pts, info, place=None, dt=0.0):
        a = math.pi * d * d / 4.0
        rel = body.Volume / (a * info["length"]) - 1.0
        wl, wh = reach(pts, 0.5 * d)
        o, w = frame_of(place)
        lo, hi = axial(body, o, w, wl, wh)
        ok = (body.isValid() and body.ShapeType == "Solid"
              and len(body.Solids) == 1 and abs(rel) < 1e-4
              and abs(lo - wl) < 2e-3 and abs(hi - wh) < 2e-3)
        note(ok, "%-46s valid %s x%d V %+.5f %% of a x length, axial "
             "%.4f..%.4f (want %.4f..%.4f) [%.1fs]"
             % (tag, body.isValid(), len(body.Solids), 100 * rel, lo, hi,
                wl, wh, dt))

    m0 = S.ext_defaults()
    d, D = m0["d"], m0["Dval"]
    pairs = [(k, k) for k in S.HOOKS] + [
        (S.HK_HALF, S.HK_FULL), (S.HK_RAISED, S.HK_DOUBLE_SIDE),
        (S.HK_INSIDE, S.HK_SIDE), (S.HK_DOUBLE, S.HK_NONE),
        (S.HK_NONE, S.HK_RAISED)]
    for h1, h2 in pairs:
        for inst in (None, S.INST_MIN, S.INST_MAX):
            m = dict(m0)
            m["hook1"], m["hook2"] = h1, h2
            m["o1"], m["o2"] = S.hook_target(h1, d, D), \
                S.hook_target(h2, d, D)
            r = None
            if inst is not None:
                m["installed"] = inst
                r = S.ext_calculate(m)
                if r.get("fatal"):
                    note(False, "%s / %s at %s: the calculation failed"
                         % (h1, h2, inst))
                    continue
            dd, DD, n, L0, o1, o2, L, free = C._spre_state(m, r)
            got = S.ext_path(dd, DD, n, h1, o1, h2, o2, L)
            t0 = time.time()
            made, notes = C._spre_build(None, m, r, {})
            tag = "%s / %s at %s" % (h1[:16], h2[:16], inst or "L0")
            if isinstance(got, str):
                note(not made, tag + " is refused: " + notes[0][:60])
                continue
            if not made:
                note(False, tag + ": " + str(notes))
                continue
            judge(tag, made[0], dd, got[0], got[1], dt=time.time() - t0)
    m = dict(m0)
    m["hook1"] = m["hook2"] = S.HK_NONE
    m["o1"] = m["o2"] = 0.0
    made, notes = C._spre_build(None, m, None, {})
    st = C._spre_state(m, None)
    got = S.ext_path(st[0], st[1], st[2], S.HK_NONE, 0.0, S.HK_NONE, 0.0,
                     st[6])
    if made:
        judge("plain ends of height 0, at L0", made[0], st[0], got[0],
              got[1])
    else:
        note(False, "plain ends of height 0: %s" % notes)
    m = dict(m0)
    m["prestress"] = S.PS_NONE
    m["coil"] = S.COIL_LEFT
    r = S.ext_calculate(m)
    place = {"axis": ((5.0, -3.0, 7.0), (0.0, 1.0, 0.0)),
             "plane": ((0.0, 4.0, 0.0), (0.0, 1.0, 0.0))}
    made, notes = C._spre_build(None, m, r, place)
    rows = r["rows"]
    got = S.ext_path(rows["d"], rows["D"], rows["n"], m["hook1"], rows["o1"],
                     m["hook2"], rows["o2"], S.ext_installed_length(m, r))
    if made:
        judge("no pre-stress, left hand, on an axis along Y", made[0],
              rows["d"], got[0], got[1], place)
    else:
        note(False, "no pre-stress, left hand, on an axis along Y: %s"
             % notes)
    for dd, DD, n, hk in ((0.3, 2.4, 20.0, S.HK_FULL),
                          (6.0, 40.0, 8.0, S.HK_RAISED),
                          (1.0, 12.0, 5.0, S.HK_DOUBLE_SIDE)):
        o = S.hook_target(hk, dd, DD)
        L = S.COIL_GAP * (n + 1) * dd + 2 * o + 0.5 * n * dd
        got = S.ext_path(dd, DD, n, hk, o, hk, o, L)
        tag = "d %g, D %g, n %g, %s" % (dd, DD, n, hk[:16])
        if isinstance(got, str):
            note(False, "%s: %s" % (tag, got))
            continue
        t0 = time.time()
        try:
            body = C._spr_sweep([V(*q) for q in got[0]], dd)
        except Exception as ex:
            note(False, "%s: the sweep failed: %s" % (tag, ex))
            continue
        judge(tag, body, dd, got[0], got[1], dt=time.time() - t0)

    # ---------------------------------------------------------- torsion
    print("--- torsion springs, with their arms")

    def tors(tag, upd, inst=S.TINST_WORK, calc=True, place=None):
        m = S.tor_defaults()
        m.update(upd)
        m["installed"] = inst
        r = S.tor_calculate(m) if calc else None
        if r is not None and (r.get("fatal") or not r.get("rows")):
            note(False, "%s: the calculation failed %s" % (tag, r["msgs"]))
            return
        st = C._sprt_state(m, r)
        if isinstance(st, str):
            note(False, "%s: %s" % (tag, st))
            return
        d, D, n, L0, phi, alpha, free = st
        got = S.tor_path(d, D, n, L0, bool(m.get("close", True)),
                         S.tor_arms(m), phi,
                         m["load_dir"] == S.LOAD_COILS)
        t0 = time.time()
        made, notes = C._sprt_build(None, m, r, place or {})
        tag = "%s, %s" % (tag, "free" if free else
                          "%s %.4g deg" % (inst, phi))
        if isinstance(got, str):
            note(not made, tag + " is refused: " + notes[0][:60])
            return
        if not made:
            note(False, tag + ": " + str(notes))
            return
        judge(tag, made[0], d, got[0], got[1], place, time.time() - t0)

    for inst in (S.TINST_WORK, S.INST_MIN, S.INST_MAX):
        tors("defaults", {}, inst)
    tors("calculation off", {}, calc=False)
    tors("Custom 120 deg between the arms", {"acustom": 120.0},
         S.INST_CUSTOM)
    sets = (("radial ext / tangential", {"arm1": S.ARM_RADIAL_EXT,
                                         "Lr1": 40.0}),
            ("tangential / radial int", {"arm2": S.ARM_RADIAL_INT,
                                         "Lr2": 4.0, "R2": 6.0}),
            ("tangential / axial", {"arm2": S.ARM_AXIAL, "Lr2": 20.0,
                                    "r2": 1.0, "R2": 11.0}),
            ("axial / radial ext", {"arm1": S.ARM_AXIAL, "Lr1": 15.0,
                                    "R1": 11.0, "arm2": S.ARM_RADIAL_EXT,
                                    "Lr2": 30.0}),
            ("radial int / axial", {"arm1": S.ARM_RADIAL_INT, "Lr1": 4.0,
                                    "R1": 6.0, "arm2": S.ARM_AXIAL,
                                    "Lr2": 12.0, "R2": 11.0}))
    for tag, upd in sets:
        tors(tag, upd)
        tors(tag + ", uncoiled", dict(upd, load_dir=S.LOAD_UNCOILS))
        tors(tag + ", loose t 7", dict(upd, close=False, t=7.0))
    tors("left hand, axial / radial ext, on an axis along Y",
         dict(sets[3][1], coil=S.COIL_LEFT),
         place={"axis": ((5.0, -3.0, 7.0), (0.0, 1.0, 0.0)),
                "plane": ((0.0, 4.0, 0.0), (0.0, 1.0, 0.0))})
    tors("d 0.5, D 4, n 12", {"d": 0.5, "Dval": 4.0, "n": 12.0, "Lr1": 8.0,
                              "Lr2": 8.0}, calc=False)
    tors("d 6, D 40, n 6, radial ext / axial",
         {"d": 6.0, "Dval": 40.0, "n": 6.0, "arm1": S.ARM_RADIAL_EXT,
          "Lr1": 60.0, "r1": 6.0, "arm2": S.ARM_AXIAL, "Lr2": 40.0,
          "r2": 6.0}, calc=False)
    tors("two straight arms on 0.6 of a turn", {"n": 0.6}, calc=False)
    print("\n%d FAILED" % len(fails) if fails else
          "\nALL SPRING SOLID CHECKS PASSED")


try:
    _t = time.time()
    main()
    print("[%.0f s]" % (time.time() - _t))
except Exception:
    # FreeCAD's command line swallows a traceback and runs the file
    # again: print it and stop here
    traceback.print_exc()
