"""Other vessels of the Kursk story, at true scale (runs inside Blender).  Each builder returns (objects, anchors).

  warship(...)   the target ship of the exercise: a large surface warship (about 250 m), as a dark grey silhouette with a
                 long hull, a stepped superstructure, masts and radar towers - it floats with its waterline at z = 0
  rescue_sub()   a Russian deep-submergence rescue vehicle (Priz class: 13.5 m long, 3.8 m wide): pressure hull in a light
                 casing, a docking skirt under the middle that must seal over a submarine's hatch, a shrouded stern
                 propeller, side thrusters and floodlights.  Built around its own origin (skirt rim at z = -2.0)
  barge()        the salvage barge (about 140 m x 36 m deck barge) with 26 strand-jack lifting towers on deck, cables down
                 through wells in the hull; waterline at z = 0, bottom at z = -6
  ghost_sub()    an outline of an unknown submarine (the "foreign submarine" that was blamed): a faint glowing wireframe
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L


def _loft_y(name, xs, half_w, z_bot, z_top, mats, n=24):
    """A ship hull lofted along x: at each x a U-shaped section of half-width half_w(x) from keel z_bot(x) to the deck
    z_top(x).  Closed with a flat deck (slot 1)."""
    bm = bmesh.new()
    rows = []
    for x in xs:
        w, zb, zt = half_w(x), z_bot(x), z_top(x)
        row = []
        for k in range(n + 1):
            a = math.pi * k / n                     # 0 .. pi from starboard deck edge, under the keel, to port deck edge
            y = -w * math.cos(a)
            z = zt - (zt - zb) * (math.sin(a) ** 0.35)
            row.append(bm.verts.new((x, y, z)))
        rows.append(row)
    for i in range(len(xs) - 1):
        for k in range(n):
            f = bm.faces.new((rows[i][k], rows[i + 1][k], rows[i + 1][k + 1], rows[i][k + 1]))
            f.material_index = 0
        f = bm.faces.new((rows[i][n], rows[i + 1][n], rows[i + 1][0], rows[i][0]))
        f.material_index = 1
    for i in (0, len(xs) - 1):
        f = bm.faces.new(rows[i] if i else rows[i][::-1])
        f.material_index = 0
    bm.normal_update()
    return L.from_bm(name, bm, mats, smooth=False)


def warship(name="warship", length=250.0, beam=28.5, draft=9.1):
    hull_m = L.paint(name + "_paint", "#5d6366", 0.55, 0.12, 4.0)
    deck_m = L.metal(name + "_deck", "#4a4e4f", 0.6, 0.1, 6.0)
    dark = L.paint(name + "_dark", "#2c3133", 0.5, 0.08, 4.0)
    x0, x1 = -length / 2, length / 2

    def hw(x):
        u = (x - x0) / length
        bow = max(0.0, (u - 0.62) / 0.38)
        st = max(0.0, (0.08 - u) / 0.08)
        return beam / 2 * max(0.02, (1 - bow ** 1.8) ** 0.7) * (1 - 0.25 * st)

    def zb(x):
        u = (x - x0) / length
        return -draft * (1 - 0.7 * max(0.0, (u - 0.85) / 0.15) ** 2) * (1 - 0.3 * max(0.0, (0.06 - u) / 0.06))

    def zt(x):
        u = (x - x0) / length
        return 10.0 + 4.0 * max(0.0, (u - 0.7) / 0.3) ** 2         # the deck sweeps up to the bow (sheer)
    xs = np.linspace(x0, x1, 70)
    hull = _loft_y(name + "_hull", xs, hw, zb, zt, [hull_m, deck_m])
    objs = [hull]
    # superstructure: stepped blocks along the middle, two big radar towers, masts, the funnel uptakes
    blocks = [((-20, 0, 15.5), (70, 17, 11)), ((-22, 0, 24), (40, 13, 7)), ((-30, 0, 30.5), (16, 9, 7)),
              ((25, 0, 14.5), (26, 14, 9)), ((26, 0, 21), (12, 9, 5)), ((-62, 0, 13.5), (22, 15, 7))]
    for k, (c, sz) in enumerate(blocks):
        objs.append(L.box(f"{name}_super_{k}", c, sz, hull_m, bevel=0.3))
    objs.append(L.cyl(f"{name}_mast_a", (-30, 0, 33.8), (-30, 0, 52), 0.9, dark, n=12, r1=0.35))
    objs.append(L.cyl(f"{name}_mast_b", (26, 0, 23.4), (26, 0, 40), 0.8, dark, n=12, r1=0.3))
    objs.append(L.box(f"{name}_radar_a", (-30, 0, 46), (1.0, 9.0, 3.2), dark))
    objs.append(L.box(f"{name}_radar_b", (26, 0, 35), (0.8, 7.0, 2.6), dark))
    objs.append(L.box(f"{name}_funnel", (-8, 0, 30), (9, 7, 6), dark, bevel=0.4))
    for k, xx in enumerate((60, 75, 90)):
        zz = zt(xx)
        objs.append(L.box(f"{name}_launcher_{k}", (xx, 0, zz + 0.5), (9, 10, 1.2), deck_m))
    return objs, {"bridge": (25.0, 0.0, 20.0), "hull_bottom": (0.0, 0.0, -draft)}


def rescue_sub(name="rescue"):
    """Origin at the centre of the skirt's rim plane, hull axis 2.2 m above it, bow toward +X."""
    paint = L.paint(name + "_paint", "#cfd2cc", 0.45, 0.1, 3.0)
    red = L.paint(name + "_red", "#a83a24", 0.45, 0.08, 3.0)
    dark = L.paint(name + "_dark", "#2a2e2f", 0.5, 0.06, 3.0)
    steel = L.metal(name + "_steel", "#8d918f", 0.35, 0.06, 6.0)
    lamp = L.emit(name + "_lamp", "#fff4dc", 30.0)
    zc = 2.2
    objs = []
    objs.append(L.cyl(name + "_hull", (-4.6, 0, zc), (4.6, 0, zc), 1.65, paint, n=40))
    for sx in (-1, 1):
        e = L.uv_sphere(f"{name}_end_{sx}", (4.6 * sx, 0, zc), 1.65, paint, seg=40, rings=20)
        e.data.transform(Matrix.Translation((4.6 * sx, 0, zc)) @ Matrix.Diagonal((0.9, 1, 1, 1)) @ Matrix.Translation((-4.6 * sx, 0, -zc)))
        objs.append(e)
    objs.append(L.box(name + "_casing", (0.2, 0, zc + 1.75), (8.5, 2.2, 0.9), red, bevel=0.35))
    objs.append(L.box(name + "_fin", (1.2, 0, zc + 2.45), (2.4, 0.7, 0.9), red, bevel=0.2))
    # the docking skirt: a short open cylinder under the middle (rim at z = 0) that has to seal on the hatch's ring
    bm = bmesh.new()
    rr = []
    for z, r in ((0.0, 1.05), (0.95, 1.05), (1.0, 0.98), (0.05, 0.98)):
        rr.append([bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for a in np.linspace(0, 2 * math.pi, 40, endpoint=False)])
    for i in range(4):
        a_, b_ = rr[i], rr[(i + 1) % 4]
        for j in range(40):
            bm.faces.new((a_[j], a_[(j + 1) % 40], b_[(j + 1) % 40], b_[j]))
    objs.append(L.from_bm(name + "_skirt", bm, [steel]))
    objs.append(L.cyl(name + "_skirt_neck", (0, 0, 0.95), (0, 0, zc - 1.2), 0.9, dark, n=32))
    # stern: a ring-shrouded propeller; side thrusters; skids
    objs.append(L.cyl(name + "_shroud", (-6.6, 0, zc), (-7.6, 0, zc), 1.0, red, n=32))
    objs.append(L.cyl(name + "_prop_hub", (-6.0, 0, zc), (-7.4, 0, zc), 0.25, steel, n=16))
    for sy in (-1, 1):
        objs.append(L.cyl(f"{name}_thruster_{sy}", (2.5, 1.55 * sy, zc - 0.6), (2.5, 1.95 * sy, zc - 0.6), 0.42, dark, n=20))
        objs.append(L.box(f"{name}_skid_{sy}", (0.0, 1.1 * sy, 0.45), (6.0, 0.18, 0.3), dark))
        objs.append(L.box(f"{name}_skid_leg_a{sy}", (-2.0, 1.1 * sy, 0.95), (0.2, 0.2, 0.9), dark))
        objs.append(L.box(f"{name}_skid_leg_b{sy}", (2.0, 1.1 * sy, 0.95), (0.2, 0.2, 0.9), dark))
    lamps = []
    for k, (x, y, z) in enumerate(((5.4, 0.9, zc - 0.7), (5.4, -0.9, zc - 0.7), (1.0, 1.0, 0.6), (-1.0, -1.0, 0.6))):
        lamps.append(L.cyl(f"{name}_lamp_{k}", (x, y, z), (x + 0.15 if k < 2 else x, y, z - (0 if k < 2 else 0.12)), 0.16, lamp, n=12))
    objs += lamps
    # the four hull windows at the bow (dark glass)
    for k, a in enumerate((-0.45, 0.45)):
        objs.append(L.uv_sphere(f"{name}_port_{k}", (5.7, 0.8 * a, zc + 0.5), 0.2, dark, seg=12, rings=6))
    spots = [((5.6, 0.0, zc - 0.7), (14.0, 0.0, -3.0)), ((0.0, 0.0, 0.3), (0.0, 0.0, -5.0))]
    return objs, {"skirt": (0, 0, 0), "spots": spots, "hull_axis": (0, 0, zc)}


def barge(name="barge", length=140.0, width=36.0, depth=6.0, jacks=None):
    """Deck barge with lifting towers; jacks: list of (x, y) in the barge frame where the cables go down."""
    hull_m = L.paint(name + "_paint", "#3e4440", 0.6, 0.15, 3.0)
    deck_m = L.metal(name + "_deck", "#6a6d67", 0.6, 0.12, 6.0)
    yel = L.paint(name + "_yellow", "#c8a22c", 0.5, 0.12, 3.0)
    objs = [L.box(name + "_hull", (0, 0, 1.0 - depth / 2 - 0.5), (length, width, depth + 1.0), hull_m, bevel=0.6)]
    objs.append(L.box(name + "_deck", (0, 0, 1.05), (length - 1.0, width - 1.0, 0.1), deck_m))
    jacks = jacks or []
    for k, (x, y) in enumerate(jacks):
        objs.append(L.box(f"{name}_jack_{k}", (x, y, 3.6), (2.6, 2.6, 5.0), yel))
        objs.append(L.box(f"{name}_jack_top_{k}", (x, y, 6.4), (3.2, 3.2, 0.6), yel))
    for k, x in enumerate((-60.0, 60.0)):
        objs.append(L.box(f"{name}_house_{k}", (x, 0, 4.5), (8, 14, 7), hull_m))
    return objs, {"bottom": (0, 0, -depth)}


def ghost_sub(name="ghost", length=110.0, r=6.0):
    """A faint glowing outline (wireframe) of a generic submarine: the collision theory, never found."""
    m = L.emit(name + "_wire", "#9fd8ff", 1.6)
    bm = bmesh.new()
    xs = np.linspace(-length / 2, length / 2, 34)
    n = 16
    rows = []
    for x in xs:
        u = (x + length / 2) / length
        rr = r * (max(0.0, 1 - ((u - 0.55) / 0.46) ** 6)) ** 0.5 * (0.35 + 0.65 * min(1.0, u * 4))
        rows.append([bm.verts.new((x, max(0.05, rr) * math.cos(a), max(0.05, rr) * math.sin(a))) for a in np.linspace(0, 2 * math.pi, n, endpoint=False)])
    for i in range(len(xs) - 1):
        for j in range(n):
            bm.faces.new((rows[i][j], rows[i][(j + 1) % n], rows[i + 1][(j + 1) % n], rows[i + 1][j]))
    ob = L.from_bm(name, bm, [m])
    wf = ob.modifiers.new("wire", "WIREFRAME")
    wf.thickness = 0.12
    wf.use_replace = True
    sail = L.box(name + "_sail", (12, 0, r + 2.5), (12, 1.6, 5.0), m)
    ws = sail.modifiers.new("wire", "WIREFRAME")
    ws.thickness = 0.12
    return [ob, sail], m
