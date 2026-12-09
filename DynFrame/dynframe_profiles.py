# -*- coding: utf-8 -*-
"""DynFrame structural-profile library.

Profiles are grouped into FAMILIES (I-beams, channels, angles, hollow
sections, etc.), each with many nominal sizes — closer to the catalogue
you get in Inventor's Frame Generator.

Each builder returns a planar Part cross-section (a Face, possibly with a
hole) in the local XY plane, centred on its bounding-box centre, normal
+Z. The Frame Generator extrudes that face along each selected edge.

Dimensions are millimetres. Sizes are representative nominal values for
common European/metric sections — good for modelling and cut lists, but
not a certified standards table. Edit the tables below to add your own.
"""

import math
import os

import Part
from FreeCAD import Vector


# ── low-level face builders ──────────────────────────────────────
def _rect_wire(b, h):
    hb, hh = b / 2.0, h / 2.0
    return Part.makePolygon([Vector(-hb, -hh, 0), Vector(hb, -hh, 0),
                             Vector(hb, hh, 0), Vector(-hb, hh, 0),
                             Vector(-hb, -hh, 0)])


def _poly_face(points):
    """Face from [(x, y), ...], recentred on its bounding-box centre."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    cx = (min(xs) + max(xs)) / 2.0
    cy = (min(ys) + max(ys)) / 2.0
    v = [Vector(x - cx, y - cy, 0) for (x, y) in points]
    v.append(v[0])
    return Part.Face(Part.makePolygon(v))


def solid_rect(b, h):
    return Part.Face(_rect_wire(b, h))


def hollow_rect(b, h, t):
    return Part.Face(_rect_wire(b, h)).cut(Part.Face(_rect_wire(b - 2.0 * t, h - 2.0 * t)))


def round_bar(d):
    return Part.Face(Part.Wire(Part.makeCircle(d / 2.0)))


def tube(od, t):
    o = Part.Face(Part.Wire(Part.makeCircle(od / 2.0)))
    i = Part.Face(Part.Wire(Part.makeCircle(od / 2.0 - t)))
    return o.cut(i)


def round_polygon(pts, radii, nseg=16):
    """A polygon with its corners rounded: `radii[i]` is the radius wanted at
    vertex `pts[i]`, and 0 leaves that corner sharp.

    One construction serves every rolled shape, concave root fillets and
    convex toes alike, because the two differ only in which way the outline
    turns. At a corner where the outline turns through phi, a circle of
    radius R tangent to both edges touches them a distance R tan(|phi|/2)
    back from the corner - R at a right angle - and its centre lies on the
    inside of the turn. A concave corner then ADDS material, (1 - pi/4)R^2
    at a right angle, and a convex one takes the same away.

    Keeping this separate from the shapes means a section is described once,
    as its sharp outline plus a radius per corner, and the radii are data
    the user can supply from their own catalogue rather than numbers this
    module has to claim to know.

    A radius too large for its corner - more tangent length than the shorter
    edge can give - is reduced to what fits rather than crossing the
    neighbouring edge and turning the outline inside out."""
    n = len(pts)
    if n < 3:
        return list(pts)
    radii = list(radii) + [0.0] * (n - len(radii))
    if not any(r > 0 for r in radii):
        return list(pts)                      # sharp: byte-for-byte the input

    def sub(a, b):
        return (a[0] - b[0], a[1] - b[1])

    def unit(v):
        L = math.hypot(v[0], v[1])
        return (v[0] / L, v[1] / L) if L > 1e-12 else (0.0, 0.0)

    # the tangent length a corner can afford is limited by BOTH its edges,
    # shared with the neighbouring corner that eats into the same edge
    tl = [0.0] * n
    for i in range(n):
        d1 = unit(sub(pts[i], pts[i - 1]))
        d2 = unit(sub(pts[(i + 1) % n], pts[i]))
        cr = d1[0] * d2[1] - d1[1] * d2[0]
        dt = d1[0] * d2[0] + d1[1] * d2[1]
        phi = math.atan2(cr, dt)
        tl[i] = (radii[i] * math.tan(abs(phi) / 2.0)
                 if radii[i] > 0 and abs(phi) > 1e-9 else 0.0)
    for i in range(n):
        L = math.hypot(*sub(pts[(i + 1) % n], pts[i]))
        over = tl[i] + tl[(i + 1) % n] - L
        if over > 0:                          # two corners want one edge
            for j in (i, (i + 1) % n):
                if tl[j] > 0:
                    tl[j] = max(0.0, tl[j] - over * tl[j]
                                / (tl[i] + tl[(i + 1) % n]))
    out = []
    for i in range(n):
        R, L = radii[i], tl[i]
        if R <= 0 or L <= 1e-12:
            out.append(pts[i]); continue
        d1 = unit(sub(pts[i], pts[i - 1]))
        d2 = unit(sub(pts[(i + 1) % n], pts[i]))
        cr = d1[0] * d2[1] - d1[1] * d2[0]
        dt = d1[0] * d2[0] + d1[1] * d2[1]
        phi = math.atan2(cr, dt)
        Reff = L / math.tan(abs(phi) / 2.0)   # the radius that actually fits
        t1 = (pts[i][0] - d1[0] * L, pts[i][1] - d1[1] * L)
        sg = 1.0 if cr > 0 else -1.0
        nx, ny = -d1[1] * sg, d1[0] * sg      # into the turn
        cx, cy = t1[0] + Reff * nx, t1[1] + Reff * ny
        a0 = math.atan2(t1[1] - cy, t1[0] - cx)
        for k in range(nseg + 1):
            a = a0 + phi * k / float(nseg)
            out.append((cx + Reff * math.cos(a), cy + Reff * math.sin(a)))
    return out


def channel_points(h, b, tw, tf, r=0.0, r2=0.0, tf2=0.0, nseg=16):
    """A U/C channel: web height h (y), flange width b (x), opening +x, with
    the root fillets, the toe radii and the flange taper a rolled channel
    actually has.

    The taper is given as the two thicknesses it is: `tf` at the WEB FACE
    and `tf2` at the TOE. `tf2 = 0` means a parallel flange, and then this
    is exactly the sharp outline it always was plus the radii.

    It is deliberately NOT a slope, and the reason is worth stating. A
    tapered-flange channel's catalogue thickness is quoted at a defined
    reference point partway along the flange - neither the web face nor the
    toe - so pairing that one number with a slope silently builds the wrong
    section: taking UPN 200's 11.5 mm as the root thickness and 8 % as the
    slope loses 10 % of the area. Two thicknesses off the drawing cannot go
    wrong that way.

    Nothing here is guessed: r, r2 and tf2 all default to zero, and the
    numbers belong to whoever has the catalogue."""
    tt = tf if tf2 <= 0.0 else max(0.05 * tf, tf2)
    pts = [(0.0, 0.0), (b, 0.0), (b, tt), (tw, tf),
           (tw, h - tf), (b, h - tt), (b, h), (0.0, h)]
    rad = [0.0, 0.0, r2, r, r, r2, 0.0, 0.0]
    return round_polygon(pts, rad, nseg)


def angle_points(a, b, t, r=0.0, r2=0.0, nseg=16):
    """An L section, leg a along x and leg b along y, with the root fillet at
    the heel and a radius on each toe."""
    pts = [(0.0, 0.0), (a, 0.0), (a, t), (t, t), (t, b), (0.0, b)]
    return round_polygon(pts, [0.0, 0.0, r2, r, r2, 0.0], nseg)


def tee_points(h, b, t, r=0.0, r2=0.0, nseg=16):
    """A T section, flange on top, with the two root fillets where the web
    meets the flange and a radius on each flange toe."""
    cx = b / 2.0
    pts = [(cx - t / 2.0, 0.0), (cx + t / 2.0, 0.0), (cx + t / 2.0, h - t),
           (b, h - t), (b, h), (0.0, h), (0.0, h - t), (cx - t / 2.0, h - t)]
    return round_polygon(pts, [0.0, 0.0, r, r2, 0.0, 0.0, r2, r], nseg)


def angle(a, b, t, r=0.0, r2=0.0):
    """L section: leg a along x, leg b along y, thickness t, root fillet r
    at the heel and radius r2 on each toe (0 for a sharp idealisation)."""
    return _poly_face(angle_points(a, b, t, r, r2))


def channel(h, b, tw, tf, r=0.0, r2=0.0, tf2=0.0):
    """U/C channel: web height h (y), flange width b (x), opening +x, with
    root fillets r, toe radii r2 and the flange thickness tf2 at the toe
    (0 for a parallel flange)."""
    return _poly_face(channel_points(h, b, tw, tf, r, r2, tf2))


def ibeam_points(h, b, tw, tf, r=0.0, nseg=16):
    """The outline of a rolled I or H section, with the four ROOT FILLETS.

    The fillets are not decoration. A sharp-cornered IPE 300 has an area of
    5188 mm2 where the catalogue says 5381 - the four fillets are the missing
    193 - so leaving them out makes every self weight 3.5 % light and every
    second moment of area low to match. The radius is recoverable from that
    gap: 4 (1 - pi/4) r^2 = 193 gives r = 14.99, and the catalogue says 15.

    Each fillet is a concave quarter arc tangent to the web face and the
    flange underside, drawn as `nseg` chords. Inscribing the arc adds a
    sliver of material: at 16 segments that is about 0.005 r^2 in total,
    which on an IPE 300 is 1 mm2 in 5381, or 0.02 %.

    One list of points, used by the geometry builder and by the analytic
    property maths alike, so the drawn member and the numbers the checks run
    on cannot describe different sections."""
    x1, xw = b / 2.0, tw / 2.0
    y1, yf = h / 2.0, h / 2.0 - tf
    r = max(0.0, float(r))
    # a fillet cannot be wider than the flange overhang or deeper than the web
    r = min(r, max(0.0, x1 - xw) * 0.999, max(0.0, yf) * 0.999)
    if r <= 1e-9:
        return [(-x1, -y1), (x1, -y1), (x1, -yf), (xw, -yf), (xw, yf),
                (x1, yf), (x1, y1), (-x1, y1), (-x1, yf), (-xw, yf),
                (-xw, -yf), (-x1, -yf)]

    def arc(cx, cy, a0, a1):
        """Concave quarter arc about (cx, cy), from angle a0 to a1 (radians),
        excluding the first point (the caller has already placed it)."""
        out = []
        for i in range(1, nseg + 1):
            a = a0 + (a1 - a0) * i / float(nseg)
            out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        return out

    hp = math.pi / 2.0
    pts = [(-x1, -y1), (x1, -y1), (x1, -yf), (xw + r, -yf)]
    pts += arc(xw + r, -yf + r, -hp, -math.pi)          # bottom right
    pts += [(xw, yf - r)]
    pts += arc(xw + r, yf - r, math.pi, hp)             # top right
    pts += [(x1, yf), (x1, y1), (-x1, y1), (-x1, yf), (-(xw + r), yf)]
    pts += arc(-(xw + r), yf - r, hp, 0.0)              # top left
    pts += [(-xw, -yf + r)]
    pts += arc(-(xw + r), -yf + r, 0.0, -hp)            # bottom left
    pts += [(-(xw + r), -yf), (-x1, -yf)]
    return pts


def ibeam(h, b, tw, tf, r=0.0):
    """I/H section: height h, flange width b, web tw, flange tf, root
    radius r (0 for a sharp-cornered idealisation)."""
    return _poly_face(ibeam_points(h, b, tw, tf, r))


def tee(h, b, t, r=0.0, r2=0.0):
    """T section: height h, flange width b, thickness t (flange on top),
    root fillets r where the web meets the flange, toe radii r2."""
    return _poly_face(tee_points(h, b, t, r, r2))


# ── registry ─────────────────────────────────────────────────────
FAMILIES = {}        # family name -> [(size name, builder), ...]
_NAME2BUILDER = {}   # size name  -> builder
SECTION_DIMS = {}    # size name  -> (kind, {dim: value})  [no Part needed]


def _reg(family, name, builder, kind=None, dims=None):
    FAMILIES.setdefault(family, []).append((name, builder))
    _NAME2BUILDER[name] = builder
    if kind is not None:
        SECTION_DIMS[name] = (kind, dims)


# dimension tables  -------------------------------------------------
# IPE I-beams: (nominal, h, b, tw, tf)
# Rolled I, H and UB sections now carry the ROOT RADIUS r as well, because
# the four fillets are 3-4 % of the area and the whole of the difference
# between this library and a catalogue. The radii are not taken on trust:
# each one is cross-checked in the suite against the published area (or, for
# UB, against the mass in the section's own name), and the two agree to
# better than 0.1 %. Two independent figures landing on the same answer is
# evidence; one remembered figure is not.
# IPE: (nominal, h, b, tw, tf, r)
_IPE = [(80, 80, 46, 3.8, 5.2, 5), (100, 100, 55, 4.1, 5.7, 7),
        (120, 120, 64, 4.4, 6.3, 7), (140, 140, 73, 4.7, 6.9, 7),
        (160, 160, 82, 5.0, 7.4, 9), (180, 180, 91, 5.3, 8.0, 9),
        (200, 200, 100, 5.6, 8.5, 12), (220, 220, 110, 5.9, 9.2, 12),
        (240, 240, 120, 6.2, 9.8, 15), (270, 270, 135, 6.6, 10.2, 15),
        (300, 300, 150, 7.1, 10.7, 15), (330, 330, 160, 7.5, 11.5, 18),
        (360, 360, 170, 8.0, 12.7, 18), (400, 400, 180, 8.6, 13.5, 21),
        (450, 450, 190, 9.4, 14.6, 21), (500, 500, 200, 10.2, 16.0, 21),
        (550, 550, 210, 11.1, 17.2, 24), (600, 600, 220, 12.0, 19.0, 24)]
# HEA: (nominal, h, b, tw, tf, r)
_HEA = [(100, 96, 100, 5.0, 8.0, 12), (120, 114, 120, 5.0, 8.0, 12),
        (140, 133, 140, 5.5, 8.5, 12), (160, 152, 160, 6.0, 9.0, 15),
        (180, 171, 180, 6.0, 9.5, 15), (200, 190, 200, 6.5, 10.0, 18),
        (220, 210, 220, 7.0, 11.0, 18), (240, 230, 240, 7.5, 12.0, 21),
        (260, 250, 260, 7.5, 12.5, 24), (280, 270, 280, 8.0, 13.0, 24),
        (300, 290, 300, 8.5, 14.0, 27), (340, 330, 300, 9.5, 16.5, 27),
        (400, 390, 300, 11.0, 19.0, 27)]
# HEB: (nominal, h, b, tw, tf, r)
_HEB = [(100, 100, 100, 6.0, 10.0, 12), (120, 120, 120, 6.5, 11.0, 12),
        (140, 140, 140, 7.0, 12.0, 12), (160, 160, 160, 8.0, 13.0, 15),
        (180, 180, 180, 8.5, 14.0, 15), (200, 200, 200, 9.0, 15.0, 18),
        (220, 220, 220, 9.5, 16.0, 18), (240, 240, 240, 10.0, 17.0, 21),
        (260, 260, 260, 10.0, 17.5, 24), (280, 280, 280, 10.5, 18.0, 24),
        (300, 300, 300, 11.0, 19.0, 27), (340, 340, 300, 12.0, 21.5, 27),
        (400, 400, 300, 13.5, 24.0, 27)]
# UB universal beams (UK): (name, h, b, tw, tf, r). The mass in the name is
# the cross-check: computed area x 7850 kg/m3 must come back to it.
_UB = [("203x133x25", 203, 133, 5.7, 7.8, 7.6),
       ("203x133x30", 207, 134, 6.4, 9.6, 7.6),
       ("254x146x31", 251, 146, 6.0, 8.6, 7.6),
       ("254x146x37", 256, 146, 6.3, 10.9, 7.6),
       ("305x165x40", 303, 165, 6.0, 10.2, 8.9),
       ("305x165x54", 310, 167, 7.9, 13.7, 8.9),
       ("356x171x45", 351, 171, 7.0, 9.7, 10.2),
       ("356x171x57", 358, 172, 8.0, 13.0, 10.2),
       ("406x178x60", 406, 178, 7.9, 12.8, 10.2),
       ("457x191x74", 457, 190, 9.0, 14.5, 10.2),
       ("533x210x92", 534, 210, 10.1, 15.6, 12.7),
       ("610x229x101", 603, 228, 10.5, 14.8, 12.7),
       ("610x229x125", 612, 229, 11.9, 19.6, 12.7)]
# UPN channels: (nominal, h, b, tw, tf)
_UPN = [(50, 50, 38, 5.0, 7.0), (65, 65, 42, 5.5, 7.5), (80, 80, 45, 6.0, 8.0),
        (100, 100, 50, 6.0, 8.5), (120, 120, 55, 7.0, 9.0), (140, 140, 60, 7.0, 10.0),
        (160, 160, 65, 7.5, 10.5), (180, 180, 70, 8.0, 11.0), (200, 200, 75, 8.5, 11.5),
        (220, 220, 80, 9.0, 12.5), (240, 240, 85, 9.5, 13.0), (260, 260, 90, 10.0, 14.0),
        (300, 300, 100, 10.0, 16.0)]
# Equal angles: (leg, thickness)
_LEQ = [(20, 3), (25, 3), (30, 3), (30, 4), (40, 4), (40, 5), (45, 5), (50, 5), (50, 6),
        (60, 6), (60, 8), (70, 7), (80, 8), (90, 9), (100, 10), (120, 12), (150, 15)]
# Unequal angles: (a, b, t)
_LUN = [(40, 25, 4), (50, 30, 5), (60, 40, 5), (65, 50, 6), (75, 50, 6), (80, 60, 7),
        (100, 65, 8), (100, 75, 8), (125, 75, 10), (150, 90, 10)]
# Square hollow: (a, t)
_SHS = [(20, 2), (25, 2), (25, 3), (30, 2), (30, 3), (40, 2), (40, 3), (40, 4), (50, 3),
        (50, 4), (50, 5), (60, 3), (60, 4), (60, 5), (70, 4), (70, 5), (80, 4), (80, 5),
        (80, 6), (90, 5), (90, 6), (100, 4), (100, 5), (100, 6), (100, 8), (120, 5),
        (120, 6), (120, 8), (140, 6), (140, 8), (150, 6), (150, 8), (150, 10), (160, 8),
        (180, 8), (180, 10), (200, 8), (200, 10), (200, 12)]
# Rectangular hollow: (b, h, t)
_RHS = [(40, 20, 2), (50, 25, 3), (50, 30, 3), (60, 40, 3), (60, 40, 4), (80, 40, 3),
        (80, 40, 4), (80, 40, 5), (90, 50, 4), (100, 50, 4), (100, 50, 5), (100, 60, 5),
        (120, 60, 5), (120, 60, 6), (120, 80, 5), (140, 80, 5), (150, 100, 6), (160, 80, 6),
        (160, 80, 8), (200, 100, 6), (200, 100, 8), (200, 120, 8), (250, 150, 8),
        (250, 150, 10), (300, 200, 10)]
# Circular hollow: (od, t)
_CHS = [(21.3, 2.3), (26.9, 2.6), (33.7, 2.6), (33.7, 3.2), (42.4, 2.6), (42.4, 3.2),
        (48.3, 3.2), (48.3, 4.0), (60.3, 3.2), (60.3, 4.0), (76.1, 3.2), (76.1, 4.0),
        (88.9, 4.0), (88.9, 5.0), (114.3, 4.0), (114.3, 5.0), (139.7, 5.0), (139.7, 6.0),
        (168.3, 6.0), (219.1, 6.0), (219.1, 8.0)]
# T sections: (h, b, t)
_TEE = [(40, 40, 5), (50, 50, 6), (60, 60, 6), (80, 80, 8), (100, 100, 10), (120, 120, 12)]
# Flat bar: (width, thickness)
_FLAT = [(20, 3), (25, 3), (30, 3), (40, 5), (50, 5), (50, 6), (60, 6), (60, 8),
         (80, 8), (100, 10), (120, 10)]
# Round bar: diameter
_ROUND = [6, 8, 10, 12, 16, 20, 25, 30, 40, 50]


def _build_all():
    if FAMILIES:
        return
    for n, h, b, tw, tf, r in _IPE:
        _reg("I-beam (IPE)", "IPE %d" % n,
             (lambda h=h, b=b, tw=tw, tf=tf, r=r: ibeam(h, b, tw, tf, r)),
             "I", {"h": h, "b": b, "tw": tw, "tf": tf, "r": r})
    for n, h, b, tw, tf, r in _HEA:
        _reg("H-beam (HEA)", "HEA %d" % n,
             (lambda h=h, b=b, tw=tw, tf=tf, r=r: ibeam(h, b, tw, tf, r)),
             "I", {"h": h, "b": b, "tw": tw, "tf": tf, "r": r})
    for n, h, b, tw, tf, r in _HEB:
        _reg("H-beam (HEB)", "HEB %d" % n,
             (lambda h=h, b=b, tw=tw, tf=tf, r=r: ibeam(h, b, tw, tf, r)),
             "I", {"h": h, "b": b, "tw": tw, "tf": tf, "r": r})
    for nm, h, b, tw, tf, r in _UB:
        _reg("I-beam (UB)", "UB %s" % nm,
             (lambda h=h, b=b, tw=tw, tf=tf, r=r: ibeam(h, b, tw, tf, r)),
             "I", {"h": h, "b": b, "tw": tw, "tf": tf, "r": r})
    for n, h, b, tw, tf in _UPN:
        _reg("Channel (UPN)", "UPN %d" % n, (lambda h=h, b=b, tw=tw, tf=tf: channel(h, b, tw, tf)),
             "U", {"h": h, "b": b, "tw": tw, "tf": tf})
    for a, t in _LEQ:
        _reg("Angle (equal)", "L %dx%dx%d" % (a, a, t), (lambda a=a, t=t: angle(a, a, t)),
             "L", {"a": a, "b": a, "t": t})
    for a, b, t in _LUN:
        _reg("Angle (unequal)", "L %dx%dx%d" % (a, b, t), (lambda a=a, b=b, t=t: angle(a, b, t)),
             "L", {"a": a, "b": b, "t": t})
    for a, t in _SHS:
        _reg("Square tube (SHS)", "SHS %dx%dx%d" % (a, a, t), (lambda a=a, t=t: hollow_rect(a, a, t)),
             "box", {"b": a, "h": a, "t": t})
    for b, h, t in _RHS:
        _reg("Rectangular tube (RHS)", "RHS %dx%dx%d" % (b, h, t), (lambda b=b, h=h, t=t: hollow_rect(b, h, t)),
             "box", {"b": b, "h": h, "t": t})
    for od, t in _CHS:
        _reg("Round tube (CHS)", "CHS %.1fx%.1f" % (od, t), (lambda od=od, t=t: tube(od, t)),
             "CHS", {"d": od, "t": t})
    for h, b, t in _TEE:
        _reg("T section", "T %dx%dx%d" % (h, b, t), (lambda h=h, b=b, t=t: tee(h, b, t)),
             "T", {"h": h, "b": b, "t": t})
    for b, t in _FLAT:
        _reg("Flat bar", "Flat %dx%d" % (b, t), (lambda b=b, t=t: solid_rect(b, t)),
             "flat", {"b": b, "t": t})
    for d in _ROUND:
        _reg("Round bar", "Round D%d" % d, (lambda d=d: round_bar(d)),
             "round", {"d": d})
    # user tables last, so a built-in name always wins a clash
    try:
        load_user_sections()
    except Exception as e:                                # pragma: no cover
        try:
            import FreeCAD
            FreeCAD.Console.PrintError(
                "DynFrame: user section file could not be read (%s)\n" % e)
        except Exception:
            pass


def families():
    _build_all()
    return FAMILIES


def builder_for(name):
    _build_all()
    return _NAME2BUILDER.get(name)


def dims_for(name):
    """(kind, {dim: value}) for a profile size name, or None if unknown.
    Pure data — no OpenCASCADE geometry is built, so this is safe to call
    for section-property maths without a running FreeCAD kernel."""
    _build_all()
    return SECTION_DIMS.get(name)


# ── catalogue tree (category -> standard -> family -> size) ──────────
# The Insert Frame panel walks four levels, the way a frame generator does:
# you narrow by shape, then by the standard the section is rolled to, then by
# family, and only then pick a size. FAMILIES above is one flat level, so the
# tree is expressed as a VIEW of it - each row carries the FAMILIES key itself
# rather than its own copy of the sizes, so the two cannot drift apart, and
# catalogue() refuses to return a tree that does not account for every family
# exactly once.
#
# The standard named is the one each dimension table follows. It is a
# reference for the section geometry, not a claim that this workbench is
# certified against the document.
# A family may appear under MORE THAN ONE standard, because many of these
# sections are published in several. IPE is DIN 1025-5 and EN 10365 alike -
# the same steel, two documents - so listing it only under EN would make the
# DIN branch look empty when it is not. What catalogue() forbids is a family
# that appears NOWHERE (its sizes would be unreachable) or twice under the
# same standard (a duplicate entry in one list).
_CATALOGUE = [
    # (category, standard, family label, FAMILIES key)
    ("I / H section", "EN", "EN 10365 - IPE", "I-beam (IPE)"),
    ("I / H section", "EN", "EN 10365 - HE A", "H-beam (HEA)"),
    ("I / H section", "EN", "EN 10365 - HE B", "H-beam (HEB)"),
    ("I / H section", "DIN", "DIN 1025-5 - IPE", "I-beam (IPE)"),
    ("I / H section", "DIN", "DIN 1025-3 - IPBl (HE A)", "H-beam (HEA)"),
    ("I / H section", "DIN", "DIN 1025-2 - IPB (HE B)", "H-beam (HEB)"),
    ("I / H section", "BS", "BS 4-1 - UB universal beam", "I-beam (UB)"),
    ("Channel", "DIN", "DIN 1026-1 - UPN", "Channel (UPN)"),
    ("Channel", "EN", "EN 10365 - UPN", "Channel (UPN)"),
    ("Angle", "EN", "EN 10056-1 - L equal leg", "Angle (equal)"),
    ("Angle", "EN", "EN 10056-1 - L unequal leg", "Angle (unequal)"),
    ("Angle", "DIN", "DIN 1028 - L equal leg", "Angle (equal)"),
    ("Angle", "DIN", "DIN 1029 - L unequal leg", "Angle (unequal)"),
    ("Square / Rectangular tube", "EN", "EN 10219 - SHS square",
     "Square tube (SHS)"),
    ("Square / Rectangular tube", "EN", "EN 10219 - RHS rectangular",
     "Rectangular tube (RHS)"),
    ("Round tube", "EN", "EN 10219 - CHS circular", "Round tube (CHS)"),
    ("T section", "EN", "EN 10055 - equal flange tee", "T section"),
    ("T section", "DIN", "DIN 1024 - equal flange tee", "T section"),
    ("Bar", "EN", "EN 10058 - flat bar", "Flat bar"),
    ("Bar", "EN", "EN 10060 - round bar", "Round bar"),
    ("Bar", "DIN", "DIN 1017 - flat bar", "Flat bar"),
    ("Bar", "DIN", "DIN 1013 - round bar", "Round bar"),
]


def catalogue():
    """{category: {standard: [(family label, FAMILIES key), ...]}}, in the
    order the panel should show them.

    Raises if the tree names a family that does not exist, if a family is
    listed twice under the same standard, or if a family in FAMILIES is
    reachable from nowhere: a size library the picker cannot reach is
    invisible to the user, and that is a bug worth failing on rather than
    quietly shipping. A family under several standards is fine and expected -
    see the note on _CATALOGUE."""
    _build_all()
    seen = set()
    tree = {}
    for cat, std, label, key in _CATALOGUE + _user_catalogue():
        if key not in FAMILIES:
            raise KeyError("catalogue names unknown family %r" % key)
        here = tree.setdefault(cat, {}).setdefault(std, [])
        if any(k == key for (_l, k) in here):
            raise KeyError("family %r is listed twice under %s / %s"
                           % (key, cat, std))
        seen.add(key)
        here.append((label, key))
    missing = [k for k in FAMILIES if k not in seen]
    if missing:
        raise KeyError("families missing from the catalogue: %s"
                       % sorted(missing))
    return tree


def family_key(label):
    """The FAMILIES key behind a catalogue family label, or None."""
    for _c, _s, lab, key in _CATALOGUE + _user_catalogue():
        if lab == label:
            return key
    return None


def catalogue_path(size_name):
    """(category, standard, family label) for a size name, so the panel can
    open on the section a member already carries instead of resetting to the
    top of the tree. None if the size is not in the library."""
    _build_all()
    for cat, std, label, key in _CATALOGUE + _user_catalogue():
        if any(nm == size_name for (nm, _b) in FAMILIES.get(key, [])):
            return cat, std, label
    return None


# ── user section tables ──────────────────────────────────────────────
# A plain CSV beside this module, so a size table can be added as DATA and
# not as code. Every row it carries becomes a real section: it appears in the
# Insert Frame picker, the analysis uses it, and the EN 1993 check reads its
# properties, because it is registered through exactly the same _reg() as the
# built-in tables.
#
# Why this exists rather than more hard-coded tables: a section dimension
# that is guessed at is worse than one that is absent. Someone sizes steel
# from these numbers. DIN 59410 hollow sections, DIN 2448 tubes, DIN 1025-1
# INP and DIN 1025-4 HEM are not shipped for exactly that reason - the
# families that ARE shipped under DIN (1025-2/-3/-5, 1026-1, 1028, 1029,
# 1024, 1017, 1013) are the same physical sections as their EN tables, which
# is a fact, not a recollection. Put a table in this file and it is first
# class; make one up and it is still made up.
#
# Columns: category, standard, family, name, kind, dims
#   kind   one of: I, U, L, box, CHS, T, flat, round
#   dims   semicolon-separated dim=value pairs, in mm:
#            I     h, b, tw, tf      (I and H sections)
#            U     h, b, tw, tf      (channels)
#            L     a, b, t           (angles; a = b for equal leg)
#            box   b, h, t           (square and rectangular hollow)
#            CHS   d, t              (circular hollow)
#            T     h, b, t
#            flat  b, t
#            round d
# Lines starting with # are ignored, as is a header row beginning "category".
USER_SECTION_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "sections_user.csv")

# (required dimensions, OPTIONAL dimensions, builder). The optional ones are
# the rolled radii and the channel's flange taper: a sharp-cornered section
# is a 2-4 % idealisation, and for a tapered channel the taper and the
# fillets pull in OPPOSITE directions, so it is not even reliably the safe
# way to be wrong. This module does not claim to know those numbers for the
# standard channels and angles - whoever has the catalogue can put them in a
# row here and get the real section.
_KIND_BUILDERS = {
    "I":     (("h", "b", "tw", "tf"), ("r",),
              lambda d: ibeam(d["h"], d["b"], d["tw"], d["tf"],
                              d.get("r", 0.0))),
    "U":     (("h", "b", "tw", "tf"), ("r", "r2", "tf2"),
              lambda d: channel(d["h"], d["b"], d["tw"], d["tf"],
                                d.get("r", 0.0), d.get("r2", 0.0),
                                d.get("tf2", 0.0))),
    "L":     (("a", "b", "t"), ("r", "r2"),
              lambda d: angle(d["a"], d["b"], d["t"], d.get("r", 0.0),
                              d.get("r2", 0.0))),
    "box":   (("b", "h", "t"), (),
              lambda d: hollow_rect(d["b"], d["h"], d["t"])),
    "CHS":   (("d", "t"), (), lambda d: tube(d["d"], d["t"])),
    "T":     (("h", "b", "t"), ("r", "r2"),
              lambda d: tee(d["h"], d["b"], d["t"], d.get("r", 0.0),
                            d.get("r2", 0.0))),
    "flat":  (("b", "t"), (), lambda d: solid_rect(d["b"], d["t"])),
    "round": (("d",), (), lambda d: round_bar(d["d"])),
}

_USER_ROWS = []          # (category, standard, family, name, kind, dims)
_USER_LOADED = False


def parse_user_row(line):
    """One CSV line -> (category, standard, family, name, kind, dims), or
    None for a blank, a comment or the header.

    Raises ValueError with a readable reason for a row that is meant to be a
    section but is not usable - an unknown kind, a missing dimension, a
    dimension that is not a positive number. A silent skip would leave
    someone hunting for a size that never arrived."""
    s = (line or "").strip()
    if not s or s.startswith("#"):
        return None
    parts = [p.strip() for p in s.split(",")]
    if parts and parts[0].lower() == "category":
        return None
    if len(parts) < 6:
        raise ValueError("needs 6 columns (category, standard, family, name, "
                         "kind, dims), got %d" % len(parts))
    cat, std, fam, name, kind = parts[:5]
    dimtext = ",".join(parts[5:])          # tolerate a comma inside dims
    if kind not in _KIND_BUILDERS:
        raise ValueError("unknown kind %r - use one of %s"
                         % (kind, ", ".join(sorted(_KIND_BUILDERS))))
    if not name:
        raise ValueError("the size needs a name")
    dims = {}
    for piece in dimtext.replace(";", " ").split():
        if "=" not in piece:
            raise ValueError("dimension %r is not name=value" % piece)
        k, v = piece.split("=", 1)
        try:
            dims[k.strip()] = float(v)
        except ValueError:
            raise ValueError("dimension %s=%s is not a number" % (k, v))
    need, opt, _b = _KIND_BUILDERS[kind]
    miss = [k for k in need if k not in dims]
    if miss:
        raise ValueError("kind %s needs %s; missing %s"
                         % (kind, ", ".join(need), ", ".join(miss)))
    bad = [k for k in need if dims[k] <= 0.0]
    if bad:
        raise ValueError("dimension(s) %s must be greater than zero"
                         % ", ".join(bad))
    # a radius may be zero - that is a sharp corner - but not negative
    neg = [k for k in opt if k in dims and dims[k] < 0.0]
    if neg:
        raise ValueError("dimension(s) %s cannot be negative"
                         % ", ".join(neg))
    stray = [k for k in dims if k not in need and k not in opt]
    if stray:
        raise ValueError("kind %s does not take %s; it takes %s and "
                         "optionally %s"
                         % (kind, ", ".join(sorted(stray)), ", ".join(need),
                            ", ".join(opt) if opt else "nothing"))
    keep = list(need) + [k for k in opt if k in dims]
    return (cat or "Custom", std or "Custom", fam or "Custom sections",
            name, kind, {k: dims[k] for k in keep})


def load_user_sections(path=None, text=None):
    """Read the user section file and register every row.

    Returns (added, problems) - problems being (line number, reason) pairs,
    so the workbench can SAY which rows it could not use instead of leaving
    a size quietly missing."""
    global _USER_LOADED
    if text is None:
        p = path or USER_SECTION_FILE
        if not os.path.isfile(p):
            _USER_LOADED = True
            return 0, []
        try:
            with open(p, encoding="utf-8") as fh:
                text = fh.read()
        except Exception as e:
            _USER_LOADED = True
            return 0, [(0, "could not read %s (%s)" % (p, e))]
    added = 0; problems = []
    known = set(nm for (_c, _s, _f, nm, _k, _d) in _USER_ROWS)
    for ln, line in enumerate(text.split("\n"), start=1):
        try:
            row = parse_user_row(line)
        except ValueError as e:
            problems.append((ln, str(e)))
            continue
        if row is None:
            continue
        cat, std, fam, name, kind, dims = row
        if name in _NAME2BUILDER or name in known:
            problems.append((ln, "the name %r is already in the library" % name))
            continue
        need, opt, build = _KIND_BUILDERS[kind]
        _reg(fam, name, (lambda d=dict(dims), b=build: b(d)), kind, dict(dims))
        _USER_ROWS.append((cat, std, fam, name, kind, dict(dims)))
        known.add(name)
        added += 1
    _USER_LOADED = True
    return added, problems


def add_user_section(cat, std, fam, name, kind, dims, path=None):
    """Register one section and append it to the user file so it is still
    there next time. Returns the line written."""
    row = "%s,%s,%s,%s,%s,%s" % (
        cat, std, fam, name, kind,
        ";".join("%s=%g" % (k, dims[k])
                 for k in (list(_KIND_BUILDERS[kind][0])
                           + [o for o in _KIND_BUILDERS[kind][1]
                              if o in dims])))
    parsed = parse_user_row(row)          # validate before touching the file
    if parsed is None:
        raise ValueError("that row would be ignored")
    if name in _NAME2BUILDER:
        raise ValueError("the name %r is already in the library" % name)
    p = path or USER_SECTION_FILE
    new = not os.path.isfile(p)
    with open(p, "a", encoding="utf-8") as fh:
        if new:
            fh.write("# DynFrame user sections - see dynframe_profiles.py for "
                     "the column meanings\n")
            fh.write("category,standard,family,name,kind,dims\n")
        fh.write(row + "\n")
    need, opt, build = _KIND_BUILDERS[kind]
    _reg(fam, name, (lambda d=dict(dims), b=build: b(d)), kind, dict(dims))
    _USER_ROWS.append((cat, std, fam, name, kind, dict(dims)))
    return row


def _user_catalogue():
    """The catalogue rows contributed by the user file, de-duplicated."""
    if not _USER_LOADED:
        load_user_sections()
    out = []
    for (cat, std, fam, _nm, _k, _d) in _USER_ROWS:
        key = (cat, std, fam, fam)
        if key not in out:
            out.append(key)
    return out


def user_section_rows():
    """What the user file contributed, for reporting."""
    if not _USER_LOADED:
        load_user_sections()
    return list(_USER_ROWS)
