"""The steering wheel + driver airbag module (the main set).  Units 1 = 10 cm, wheel axis = Y (driver at +Y), Z up.

Parts (all real, all moving where the narration names them):
  rim (leather, stitched), spokes (soft-touch + brushed trim), hub shroud, column
  cover: three moulded pieces (frame + top/bottom flaps) meeting at the hidden H tear seam (a V groove on the inside
         leaves ~1 mm of wall); before the seam fails the cover bulges, then the flaps swing open about their hinges
  tray: stamped galvanised steel housing
  inflator: steel can with gas ports, wound wire-mesh filter, perforated combustion wall, propellant tablets,
            igniter tube with booster granules, igniter (squib) with bridge wire + pins, yellow connector
  bag: the simulated nylon cushion (out/airbag/cache/bag.npz), replayed frame by frame
  block: padded crash-test block on its guide rod (presses into the bag)
  gas / sparks / flame / dust: hot gas streaks (orange before the filter, cool after), burning bits trapped in the
         mesh, the igniter flame, powder cloud and vent jets (volumes)
cut=True removes the x > 0 half of everything (camera on +X sees the section).
"""
import bpy, bmesh, math, os, json
import numpy as np
from mathutils import Vector, Matrix
import lib as Lb
import geo as G
from story import ramp, sm, keys, lin

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
CACHE = os.path.join(ROOT, "out", "airbag", "cache", "bag.npz")

# frame regions per view: (y0, y1, z0, z1, x0, x1)
VIEWS = {
    "wheel": (-0.9, 0.5, -2.05, 2.05, -2.05, 2.05),
    "wheel_cut": (-0.9, 0.5, -2.05, 2.05, -2.05, 0.0),
    "module": (-0.95, 0.5, -0.95, 0.95, -0.95, 0.0),
    "inflator": (-0.9, -0.12, -0.42, 0.42, -0.42, 0.0),
    "igniter": (-0.92, -0.3, -0.2, 0.2, -0.2, 0.0),
    "pellets": (-0.6, -0.2, 0.05, 0.36, -0.36, 0.0),
    "filter": (-0.62, -0.12, 0.12, 0.5, -0.5, 0.0),
    "pack": (-0.35, 0.5, -0.9, 0.9, -0.9, 0.0),
    "cover": (-0.1, 0.5, -0.75, 0.75, -0.9, 0.0),
    "cover_full": (-0.4, 0.5, -1.0, 1.0, -1.05, 1.05),
    "bagclose": (0.2, 2.8, -1.6, 1.6, -1.6, 1.6),
    "front": (-0.6, 0.6, -1.3, 1.3, -1.3, 1.3),
    "burst": (-0.8, 3.6, -2.6, 2.6, -2.6, 2.6),
    "bag": (-0.8, 3.6, -2.6, 2.6, -2.6, 2.6),
    "back": (-0.9, 3.0, -2.4, 2.6, -2.4, 2.4),
    "vent": (-0.6, 1.6, 0.6, 2.4, -1.8, 1.8),
    "press": (-0.8, 5.6, -2.6, 2.6, -2.6, 2.6),
    "powder": (-1.2, 5.2, -2.8, 3.4, -3.2, 3.2),
    "fabric": (1.6, 2.6, -0.5, 0.5, -0.5, 0.5),
}


def M():
    return {
        "leather": Lb.mat_leather("leather", "#1d1c1b"),
        "stitch": Lb.mat_plastic("stitch", "#3b3936", 0.6, 0.3, 300.0),
        "soft": Lb.mat_softtouch("soft", "#242526", 0.6),
        "cover": Lb.mat_softtouch("cover", "#1f2021", 0.66, 210.0),
        "cover_cut": Lb.mat_plastic("cover_cut", "#2b2c2d", 0.8, 0.3, 300.0),
        "trim": Lb.mat_brushed("trim", "#b7bcc0", 0.24),
        "shroud": Lb.mat_plastic("shroud", "#17181a", 0.55, 0.4, 80.0),
        "steel": Lb.mat_metal("steel", "#a9aeb2", 0.32, 0.06, 70.0),
        "galv": Lb.mat_metal("galv", "#b5bbbe", 0.3, 0.08, 40.0, spangle=True),
        "inflator": Lb.mat_brushed("inflator", "#c2c6c9", 0.3, (220.0, 1.0, 220.0)),
        "steel_cut": Lb.mat_metal("steel_cut", "#d9dcde", 0.16, 0.03, 300.0),
        "mesh": Lb.mat_wiremesh("mesh", "#a3a8ab"),
        "pins": Lb.mat_metal("pins", "#d6b15a", 0.25, 0.04, 200.0),
        "glass": Lb.mat_plastic("glassseal", "#3d5b4f", 0.15, 0.6, 400.0),
        "charge": Lb.mat_plastic("charge", "#2a2622", 0.85, 0.2, 600.0),
        "connector": Lb.mat_plastic("connector", "#e8b81e", 0.42, 0.5, 120.0),
        "rod": Lb.mat_metal("rod", "#c9cdd0", 0.18, 0.03, 200.0),
        "pad": Lb.mat_leather("pad", "#26282a"),
        "plate": Lb.mat_brushed("plate", "#aeb3b6", 0.3),
        "bag": Lb.mat_nylon("nylon", "#d3cfc4"),
    }


# ====================================================================== geometry
def cover_surface_y(x, z):
    sx, sz = np.abs(x) / G.COV_HX, np.abs(z) / G.COV_HZ
    q = (sx ** 4 + sz ** 4) ** 0.25
    q = np.clip(q, 0, 1)
    return G.Y_COV_EDGE + (G.Y_COV_FRONT - G.Y_COV_EDGE) * (1 - q ** 2.2)


def cover_pieces(Mt, cut):
    """-> {name: (object, rest_verts (n,3), region)} - frame, flap_top, flap_bot.  Front and back surfaces are a
    height field; the back is pushed toward the front along the H tear seam (V groove: ~1 mm of wall left) and along
    the two living hinges."""
    def axis(h, marks, n):
        a = np.linspace(-h, h, n)
        a = np.unique(np.concatenate([a, marks]))
        return a
    xs = axis(G.COV_HX, [-G.TEAR_X, G.TEAR_X, 0.0], 61)
    zs = axis(G.COV_HZ, [-G.HINGE_Z, 0.0, G.HINGE_Z], 55)
    if cut:
        xs = xs[xs <= 1e-9]
    X, Z = np.meshgrid(xs, zs, indexing="ij")
    inside = ((np.abs(X) / G.COV_HX) ** 4 + (np.abs(Z) / G.COV_HZ) ** 4) <= 1.0 + 1e-9

    def region(cx, cz):
        if abs(cx) < G.TEAR_X and 0 < cz < G.HINGE_Z:
            return "flap_top"
        if abs(cx) < G.TEAR_X and -G.HINGE_Z < cz < 0:
            return "flap_bot"
        return "frame"

    def groove(x, z):
        """depth fraction of the inside groove at (x, z): tear seam (deep) and hinges (shallow)."""
        dv = np.abs(np.abs(x) - G.TEAR_X) + np.where(np.abs(z) <= G.HINGE_Z, 0.0, 9.0)
        dh = np.abs(z) + np.where(np.abs(x) <= G.TEAR_X, 0.0, 9.0)
        dt = np.minimum(dv, dh)
        dg = np.abs(np.abs(z) - G.HINGE_Z) + np.where(np.abs(x) <= G.TEAR_X, 0.0, 9.0)
        return np.maximum(0.72 * np.clip(1 - dt / 0.045, 0, 1), 0.35 * np.clip(1 - dg / 0.05, 0, 1))

    out = {}
    for name in ("frame", "flap_top", "flap_bot"):
        bm = bmesh.new()
        vf, vb = {}, {}
        cells = []
        for i in range(len(xs) - 1):
            for j in range(len(zs) - 1):
                if not (inside[i, j] and inside[i + 1, j] and inside[i, j + 1] and inside[i + 1, j + 1]):
                    continue
                cx, cz = (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
                if region(cx, cz) == name:
                    cells.append((i, j))
        cellset = set(cells)

        def vfront(i, j):
            if (i, j) not in vf:
                x, z = xs[i], zs[j]
                vf[(i, j)] = bm.verts.new((x, float(cover_surface_y(x, z)), z))
            return vf[(i, j)]

        def vback(i, j):
            if (i, j) not in vb:
                x, z = xs[i], zs[j]
                y = float(cover_surface_y(x, z)) - G.COV_T * (1 - float(groove(x, z)))
                vb[(i, j)] = bm.verts.new((x, y, z))
            return vb[(i, j)]

        for (i, j) in cells:
            f = bm.faces.new([vfront(i, j), vfront(i + 1, j), vfront(i + 1, j + 1), vfront(i, j + 1)]); f.material_index = 0
            f = bm.faces.new([vback(i, j), vback(i, j + 1), vback(i + 1, j + 1), vback(i + 1, j)]); f.material_index = 0
        # boundary walls (tear faces, outline, cut plane)
        for (i, j) in cells:
            for (di, dj, a, b) in ((-1, 0, (i, j + 1), (i, j)), (1, 0, (i + 1, j), (i + 1, j + 1)),
                                   (0, -1, (i, j), (i + 1, j)), (0, 1, (i + 1, j + 1), (i, j + 1))):
                if (i + di, j + dj) in cellset:
                    continue
                try:
                    f = bm.faces.new([vfront(*a), vfront(*b), vback(*b), vback(*a)])
                    on_cut = cut and abs(xs[a[0]]) < 1e-9 and abs(xs[b[0]]) < 1e-9
                    f.material_index = 1
                    f.smooth = False
                except ValueError:
                    pass
        ob = Lb.bm_to_obj(bm, "cover_" + name, [Mt["cover"], Mt["cover_cut"]], smooth=True, angle=50)
        n = len(ob.data.vertices)
        rest = np.empty(n * 3, np.float32)
        ob.data.vertices.foreach_get("co", rest)
        out[name] = (ob, rest.reshape(-1, 3))
    return out


def rim_and_stitch(Mt, cut):
    bm = bmesh.new()
    nu, nv = 192, 28
    a0, a1 = (math.pi / 2, 3 * math.pi / 2) if cut else (0, 2 * math.pi)
    full = not cut
    rings = []
    nn = nu if full else nu // 2 + 1
    for i in range(nn):
        a = a0 + (a1 - a0) * i / (nu if full else nu // 2)
        ring = []
        for j in range(nv):
            b = 2 * math.pi * j / nv
            rr = G.R_RIM + 0.15 * math.cos(b)
            ring.append(bm.verts.new((rr * math.cos(a), G.Y_RIM + 0.17 * math.sin(b), rr * math.sin(a))))
        rings.append(ring)
    for i in range(nn if full else nn - 1):
        A, B = rings[i], rings[(i + 1) % nn]
        for j in range(nv):
            bm.faces.new([A[j], B[j], B[(j + 1) % nv], A[(j + 1) % nv]])
    if not full:
        for ring in (rings[0], rings[-1]):
            f = bm.faces.new(ring)
            f.material_index = 1
            f.smooth = False
    rim = Lb.bm_to_obj(bm, "rim", [Mt["leather"], Mt["cover_cut"]], True, 60)
    # cross stitching along the inner side of the rim (baseball stitch), ~3.5 mm pitch
    bm = bmesh.new()
    n = 330 if full else 165
    for k in range(n):
        a = a0 + (a1 - a0) * (k + 0.5) / n
        for side in (-1, 1):
            b = math.pi + side * 0.32
            rr = G.R_RIM + 0.153 * math.cos(b)
            p = Vector((rr * math.cos(a), G.Y_RIM + 0.173 * math.sin(b), rr * math.sin(a)))
            t = Vector((-math.sin(a), 0, math.cos(a)))
            q = Vector((0, 1, 0)) * (-side)
            d = (t * 0.6 + q * 0.8).normalized()
            Lb.cyl_bm(bm, p - d * 0.016, p + d * 0.016, 0.0045, 6, 0)
    st = Lb.bm_to_obj(bm, "stitch", [Mt["stitch"]], True)
    return rim, st


def spokes(Mt, cut):
    """Three spokes (left, right, bottom): rounded-rectangle sections swept from the hub to the rim, set back from the
    hub face; brushed metal inserts on the side spokes."""
    objs = []
    paths = {
        "left": [(-0.95, -0.22, -0.18), (-1.4, -0.12, -0.26), (-1.74, -0.04, -0.32)],
        "right": [(0.95, -0.22, -0.18), (1.4, -0.12, -0.26), (1.74, -0.04, -0.32)],
        "bottom": [(0.0, -0.25, -0.85), (0.0, -0.14, -1.3), (0.0, -0.05, -1.72)],
    }
    for nm, P in paths.items():
        if cut and nm == "right":
            continue
        bm = bmesh.new()
        P = [Vector(p) for p in P]
        steps = 14
        rings = []
        for k in range(steps + 1):
            t = k / steps
            p = P[0] * (1 - t) ** 2 + P[1] * 2 * (1 - t) * t + P[2] * t * t
            tan = (P[1] - P[0]) * 2 * (1 - t) + (P[2] - P[1]) * 2 * t
            tan.normalize()
            up = Vector((0, 1, 0))
            side = tan.cross(up).normalized()
            up = side.cross(tan).normalized()
            w = (0.34 if nm != "bottom" else 0.30) * (1 - 0.25 * t)
            h = 0.075
            ring = []
            for a in np.linspace(0, 2 * math.pi, 20, endpoint=False):
                ca, sa = math.cos(a), math.sin(a)
                sx = math.copysign(abs(ca) ** 0.4, ca) * w
                sy = math.copysign(abs(sa) ** 0.4, sa) * h
                ring.append(bm.verts.new(p + side * sx + up * sy))
            rings.append(ring)
        for k in range(steps):
            for j in range(20):
                bm.faces.new([rings[k][j], rings[k][(j + 1) % 20], rings[k + 1][(j + 1) % 20], rings[k + 1][j]])
        bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
        ob = Lb.bm_to_obj(bm, "spoke_" + nm, [Mt["soft"]], True, 50)
        if cut and nm == "bottom":
            cb = Lb.cut_box()
            Lb.slice_x(ob, cb)
            bpy.data.objects.remove(cb)
        objs.append(ob)
        if nm != "bottom":
            bm = bmesh.new()
            sg = -1 if nm == "left" else 1
            Lb.box_bm(bm, (min(sg * 1.05, sg * 1.5), -0.05, -0.215), (max(sg * 1.05, sg * 1.5), -0.035, -0.165))
            tr = Lb.bm_to_obj(bm, "trim_" + nm, [Mt["trim"]], False)
            tr.rotation_euler = (0, 0, 0)
            objs.append(tr)
    return objs


def shroud(Mt, cut):
    """Hub shroud behind the cover (black moulded plastic), the steering column and its cover."""
    bm = bmesh.new()
    poly = Lb.rounded_rect(1.0, 0.92, 0.32, 8)
    Lb.extrude_poly_y(bm, poly, -0.78, 0.18)
    inner = Lb.rounded_rect(G.TRAY_HX + 0.03, G.TRAY_HZ + 0.03, 0.2, 8)
    ob = Lb.bm_to_obj(bm, "shroud", [Mt["shroud"], Mt["cover_cut"]], True, 35)
    hole = bmesh.new()
    Lb.extrude_poly_y(hole, inner, -0.70, 0.5)
    bmesh.ops.recalc_face_normals(hole, faces=hole.faces)
    me = bpy.data.meshes.new("hole"); hole.to_mesh(me); hole.free()
    hob = bpy.data.objects.new("hole", me); bpy.context.scene.collection.objects.link(hob); hob.hide_render = True
    Lb.apply_bool(ob, hob)
    bpy.data.objects.remove(hob)
    objs = [ob]
    bm = bmesh.new()
    Lb.cyl_bm(bm, (0, -0.78, 0), (0, -2.2, -0.2), 0.32, 40, 0, 0.36)
    Lb.cyl_bm(bm, (0, -0.7, 0), (0, -1.0, 0), 0.45, 40, 0)
    objs.append(Lb.bm_to_obj(bm, "column", [Mt["shroud"]], True, 35))
    if cut:
        cb = Lb.cut_box()
        for o in objs:
            Lb.slice_x(o, cb, 1)
        bpy.data.objects.remove(cb)
    return objs


def tray(Mt, cut):
    """Stamped galvanised steel housing: rounded-rectangle can, 1 mm wall, flange, floor with the inflator hole."""
    bm = bmesh.new()
    t = 0.012
    outer = Lb.rounded_rect(G.TRAY_HX, G.TRAY_HZ, 0.18, 8)
    innr = Lb.rounded_rect(G.TRAY_HX - t, G.TRAY_HZ - t, 0.18 - t, 8)
    n = len(outer)
    ylo, yhi = G.Y_TRAY0, G.Y_TRAY1
    O0 = [bm.verts.new((x, ylo, z)) for x, z in outer]
    O1 = [bm.verts.new((x, yhi, z)) for x, z in outer]
    I0 = [bm.verts.new((x, ylo + t, z)) for x, z in innr]
    I1 = [bm.verts.new((x, yhi, z)) for x, z in innr]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([O0[i], O0[j], O1[j], O1[i]])
        bm.faces.new([I0[j], I0[i], I1[i], I1[j]])
        bm.faces.new([O1[i], O1[j], I1[j], I1[i]])
    # floor with a round hole for the inflator
    hole = [bm.verts.new((G.R_INF * 1.42 * math.cos(2 * math.pi * k / n), ylo, G.R_INF * 1.42 * math.sin(2 * math.pi * k / n))) for k in range(n)]
    hole2 = [bm.verts.new((G.R_INF * 1.42 * math.cos(2 * math.pi * k / n), ylo + t, G.R_INF * 1.42 * math.sin(2 * math.pi * k / n))) for k in range(n)]
    ang_o = [math.atan2(z, x) for x, z in outer]
    order = np.argsort(ang_o)
    # bridge outer ring -> hole (both ~same angular sampling)
    for i in range(n):
        j = (i + 1) % n
        try:
            bm.faces.new([O0[j], O0[i], hole[i], hole[j]])
            bm.faces.new([I0[i], I0[j], hole2[j], hole2[i]])
            bm.faces.new([hole[i], hole[j], hole2[j], hole2[i]])
        except ValueError:
            pass
    ob = Lb.bm_to_obj(bm, "tray", [Mt["galv"], Mt["steel_cut"]], True, 35)
    if cut:
        cb = Lb.cut_box()
        Lb.slice_x(ob, cb, 1)
        bpy.data.objects.remove(cb)
    return ob


def inflator(Mt, cut, st, pellet_kind="gn"):
    """The disc inflator, built as a half (cut) or whole.  Returns (objs, anim dict)."""
    a0, a1 = (math.pi / 2, 3 * math.pi / 2) if cut else (0.0, 2 * math.pi)
    steps = 48 if cut else 96
    objs = []
    R = G.R_INF
    y0, y1 = G.Y_INF0, G.Y_INF1
    # ---- outer can: wall with a ring of gas ports near the top, domed top, flange
    bm = bmesh.new()
    prof = [(R, y0 + 0.03), (R, y1 - 0.03), (R - 0.03, y1), (0.0, y1), (0.0, y1 - 0.018), (R - 0.04, y1 - 0.018),
            (R - 0.018, y1 - 0.04), (R - 0.018, y0 + 0.03)]
    Lb.revolve_y(bm, prof, a0, a1, steps, cap_mat=1)
    flange = [(R, -0.46), (0.52, -0.46), (0.52, -0.44), (R, -0.44)]
    Lb.revolve_y(bm, flange, a0, a1, steps, cap_mat=1)
    bot = [(0.0, y0), (R, y0), (R, y0 + 0.03), (R - 0.018, y0 + 0.03), (R - 0.018, y0 + 0.018), (0.0, y0 + 0.018)]
    Lb.revolve_y(bm, bot, a0, a1, steps, cap_mat=1)
    can = Lb.bm_to_obj(bm, "can", [Mt["inflator"], Mt["steel_cut"]], True, 30)
    # gas ports: 12 holes through the wall
    pc = bmesh.new()
    nports = 12
    port_y = y1 - 0.075
    ports = []
    for k in range(nports):
        a = 2 * math.pi * (k + 0.5) / nports
        ports.append(a)
        d = Vector((math.cos(a), 0, math.sin(a)))
        Lb.cyl_bm(pc, d * (R - 0.05) + Vector((0, port_y, 0)), d * (R + 0.05) + Vector((0, port_y, 0)), 0.028, 16)
    me = bpy.data.meshes.new("ports"); pc.to_mesh(me); pc.free()
    pob = bpy.data.objects.new("ports", me); bpy.context.scene.collection.objects.link(pob); pob.hide_render = True
    Lb.apply_bool(can, pob)
    bpy.data.objects.remove(pob)
    objs.append(can)
    # ---- filter: wound wire mesh ring (layers visible in section)
    bm = bmesh.new()
    for li, (r0, r1) in enumerate(((0.255, 0.275), (0.278, 0.298), (0.301, 0.321))):
        Lb.revolve_y(bm, [(r0, y0 + 0.03), (r1, y0 + 0.03), (r1, y1 - 0.025), (r0, y1 - 0.025)], a0, a1, steps, cap_mat=0)
    filt = Lb.bm_to_obj(bm, "filter", [Mt["mesh"]], True, 30)
    objs.append(filt)
    # ---- combustion wall (perforated steel ring) + igniter tube + base boss
    bm = bmesh.new()
    Lb.revolve_y(bm, [(0.232, y0 + 0.03), (0.245, y0 + 0.03), (0.245, y1 - 0.02), (0.232, y1 - 0.02)], a0, a1, steps, cap_mat=1)
    Lb.revolve_y(bm, [(0.062, y0 + 0.018), (0.08, y0 + 0.018), (0.08, y1 - 0.06), (0.062, y1 - 0.06)], a0, a1, steps, cap_mat=1)
    Lb.revolve_y(bm, [(0.0, y0 - 0.06), (0.09, y0 - 0.06), (0.09, y0 + 0.018), (0.0, y0 + 0.018)], a0, a1, steps, cap_mat=1)
    walls = Lb.bm_to_obj(bm, "walls", [Mt["steel"], Mt["steel_cut"]], True, 30)
    hc = bmesh.new()
    for k in range(18):
        a = 2 * math.pi * (k + 0.5) / 18
        d = Vector((math.cos(a), 0, math.sin(a)))
        for yy in (-0.50, -0.40, -0.31):
            Lb.cyl_bm(hc, d * 0.22 + Vector((0, yy, 0)), d * 0.26 + Vector((0, yy, 0)), 0.012, 8)
    for k in range(8):
        a = 2 * math.pi * (k + 0.25) / 8
        d = Vector((math.cos(a), 0, math.sin(a)))
        for yy in (-0.42, -0.34):
            Lb.cyl_bm(hc, d * 0.05 + Vector((0, yy, 0)), d * 0.09 + Vector((0, yy, 0)), 0.014, 8)
    me = bpy.data.meshes.new("holes"); hc.to_mesh(me); hc.free()
    hob = bpy.data.objects.new("holes", me); bpy.context.scene.collection.objects.link(hob); hob.hide_render = True
    Lb.apply_bool(walls, hob)
    bpy.data.objects.remove(hob)
    objs.append(walls)
    # ---- igniter (squib): metal cup, glass-to-metal seal, two gold pins, bridge wire, primary charge
    bm = bmesh.new()
    Lb.revolve_y(bm, [(0.0, y0 - 0.02), (0.048, y0 - 0.02), (0.048, y0 + 0.12), (0.04, y0 + 0.14), (0.0, y0 + 0.14),
                      (0.0, y0 + 0.13), (0.036, y0 + 0.13), (0.036, y0 + 0.01), (0.0, y0 + 0.01)], a0, a1, 32, cap_mat=1)
    cup = Lb.bm_to_obj(bm, "squib_cup", [Mt["steel"], Mt["steel_cut"]], True, 30)
    objs.append(cup)
    bm = bmesh.new()
    Lb.revolve_y(bm, [(0.0, y0 + 0.01), (0.036, y0 + 0.01), (0.036, y0 + 0.05), (0.0, y0 + 0.05)], a0, a1, 32, cap_mat=0)
    seal = Lb.bm_to_obj(bm, "seal", [Mt["glass"]], True, 30)
    objs.append(seal)
    bm = bmesh.new()
    for px in (-0.016, 0.016):
        if cut and px > 0:
            px = -0.0
        Lb.cyl_bm(bm, (px if not cut else -0.012, y0 - 0.20, 0.0 if not cut else (0.016 if px == -0.016 else -0.016)),
                  (px if not cut else -0.012, y0 + 0.062, 0.0 if not cut else (0.016 if px == -0.016 else -0.016)), 0.006, 12)
    pins = Lb.bm_to_obj(bm, "pins", [Mt["pins"]], True)
    objs.append(pins)
    # bridge wire: a thin zig-zag between the pin tips
    bm = bmesh.new()
    pts = [Vector((-0.012, y0 + 0.064 + 0.004 * ((-1) ** k), -0.016 + 0.032 * k / 8)) for k in range(9)]
    for p, q in zip(pts, pts[1:]):
        Lb.cyl_bm(bm, p, q, 0.0016, 6)
    wire_mat = Lb.mat_emit("wire_glow", "#ff7a1a", 0.0)
    wire = Lb.bm_to_obj(bm, "bridgewire", [Lb.mat_metal("nichrome", "#8a8580", 0.3)], True)
    wire.data.materials.append(wire_mat)
    objs.append(wire)
    bm = bmesh.new()
    Lb.revolve_y(bm, [(0.0, y0 + 0.068), (0.035, y0 + 0.068), (0.035, y0 + 0.128), (0.0, y0 + 0.128)], a0, a1, 32, cap_mat=0)
    charge = Lb.bm_to_obj(bm, "primary_charge", [Mt["charge"]], True)
    objs.append(charge)
    # connector (yellow SRS plug) under the inflator
    bm = bmesh.new()
    Lb.box_bm(bm, (-0.11, y0 - 0.30, -0.08), (0.11 if not cut else 0.0, y0 - 0.12, 0.08))
    con = Lb.bm_to_obj(bm, "connector", [Mt["connector"]], False)
    objs.append(con)
    # ---- booster granules in the igniter tube, propellant tablets in the chamber
    rng = np.random.default_rng(7)
    gran = []
    while len(gran) < (90 if cut else 180):
        r = 0.055 * math.sqrt(rng.uniform(0, 1))
        a = rng.uniform(*(sorted((a0, a1))))
        yy = rng.uniform(y0 + 0.14, y1 - 0.065)
        p = (r * math.cos(a), yy, r * math.sin(a))
        if cut and p[0] > -0.008:
            continue
        gran.append(p)
    bm = bmesh.new()
    for p in gran:
        Lb.sphere_bm(bm, p, 0.0075, 6)
    booster = Lb.bm_to_obj(bm, "booster", [pellet_mat(pellet_kind, "booster")], True)
    objs.append(booster)
    pel = Pellets(cut, rng, pellet_kind)
    objs.append(pel.ob)
    anim = {"wire": wire, "pellets": pel, "booster": booster, "can": can, "ports": ports, "port_y": port_y}
    return objs, anim


def pellet_mat(kind, name):
    """Gas-generant tablets: guanidine nitrate based (off-white, slightly chalky) or sodium azide based (grey).
    Emission (orange, from the burning surface) is driven by the object property 'glow'; 'char' darkens them."""
    nm = f"pel_{kind}_{name}"
    if nm in Lb._M:
        return Lb._M[nm]
    col = "#e6e2d6" if kind == "gn" else "#8c8f91"
    m, new = Lb.base_mat(nm, col, 0.0, 0.7, spec=0.35, emission="#ff6a1a", estr=0.0)
    nt = m.node_tree
    p = Lb.bsdf(m)
    v = Lb.coords(nt, "Object")
    nz = Lb.noise(nt, v, 260.0, 4.0, 0.7)
    Lb.L(nt, Lb.bump(nt, nz.outputs["Fac"], 0.25, 0.002), p.inputs["Normal"])
    at = Lb.N(nt, "ShaderNodeAttribute"); at.attribute_type = "OBJECT"; at.attribute_name = "glow"
    hot = Lb.noise(nt, v, 40.0, 3.0, 0.6)
    flick = Lb.maprange(nt, hot.outputs["Fac"], 0.35, 0.65, 0.4, 1.0)
    Lb.L(nt, Lb.math_(nt, "MULTIPLY", Lb.math_(nt, "MULTIPLY", at.outputs["Fac"], flick), 1.5), Lb.inp(p, "Emission Strength"))
    ch = Lb.N(nt, "ShaderNodeAttribute"); ch.attribute_type = "OBJECT"; ch.attribute_name = "char"
    Lb.L(nt, Lb.mix_rgb(nt, ch.outputs["Fac"], Lb.hexl(col), Lb.hexl("#3a2a20")), p.inputs["Base Color"])
    return m


class Pellets:
    """~420 tablets packed in the combustion chamber (half of them in a cut view).  Burning shrinks each tablet about
    its own centre (they burn from every surface)."""

    def __init__(self, cut, rng, kind):
        y0, y1 = G.Y_INF0 + 0.035, G.Y_INF1 - 0.03
        cs = []
        tries = 0
        while len(cs) < (210 if cut else 420) and tries < 20000:
            tries += 1
            r = math.sqrt(rng.uniform(0.105 ** 2, 0.205 ** 2))
            a = rng.uniform(0, 2 * math.pi)
            p = np.array([r * math.cos(a), rng.uniform(y0, y1), r * math.sin(a)])
            if cut and p[0] > -0.03:
                continue
            if any(np.linalg.norm(p - q) < 0.052 for q in cs[-200:]):
                continue
            cs.append(p)
        self.centres = np.array(cs)
        bm = bmesh.new()
        owner = []
        for ci, c in enumerate(cs):
            ax = rng.normal(size=3); ax /= np.linalg.norm(ax)
            e = Vector(tuple(ax))
            n0 = len(bm.verts)
            Lb.cyl_bm(bm, Vector(tuple(c)) - e * 0.011, Vector(tuple(c)) + e * 0.011, 0.028, 14)
            owner += [ci] * (len(bm.verts) - n0)
        self.ob = Lb.bm_to_obj(bm, "pellets", [pellet_mat(kind, "tablets")], True, 50)
        n = len(self.ob.data.vertices)
        a = np.empty(n * 3, np.float32)
        self.ob.data.vertices.foreach_get("co", a)
        self.rest = a.reshape(-1, 3)
        # each vertex -> its own tablet's centre (bmesh keeps the creation order)
        self.vc = self.centres[np.array(owner[:n])] if len(owner) == n else self.rest.copy()
        self.ob["glow"] = 0.0
        self.ob["char"] = 0.0

    def set(self, burn, glow):
        k = max(0.02, 1.0 - 0.97 * burn)
        P = self.vc + (self.rest - self.vc) * k
        self.ob.data.vertices.foreach_set("co", P.astype(np.float32).ravel())
        self.ob.data.update()
        self.ob["glow"] = float(glow)
        self.ob["char"] = float(min(1.0, burn * 1.5) * 0.6)
        self.ob.hide_render = burn > 0.985


class Streaks:
    """Hot gas leaving the burning tablets: short glowing streaks that run outward through the perforated wall, up
    through the wire-mesh filter (orange -> cool pale) and out of the ports.  Burning bits (sparks) fly outward and are
    caught in the mesh.  One mesh, rebuilt every frame."""

    def __init__(self, cut, n=70, nspark=46):
        rng = np.random.default_rng(11)
        a0, a1 = (math.pi / 2, 3 * math.pi / 2) if cut else (0.0, 2 * math.pi)
        self.paths = []
        for k in range(n):
            a = rng.uniform(a0 + 0.08, a1 - 0.08) if cut else rng.uniform(0, 2 * math.pi)
            ys = rng.uniform(-0.52, -0.3)
            pa = []
            for r_, yy in ((0.14, ys), (0.24, ys + 0.005), (0.27, ys + 0.03), (0.30, (ys + (-0.285)) / 2), (0.31, -0.29),
                           (0.38, -0.282), (0.46, -0.26), (0.52, -0.20), (0.55, -0.12)):
                pa.append((r_ * math.cos(a), yy, r_ * math.sin(a)))
            self.paths.append(np.array(pa))
        self.phase = rng.uniform(0, 1, n)
        self.speed = rng.uniform(0.8, 1.25, n)
        self.sp = []
        for k in range(nspark):
            a = rng.uniform(a0 + 0.1, a1 - 0.1)
            self.sp.append((a, rng.uniform(-0.52, -0.28), rng.uniform(0.258, 0.31), rng.uniform(0, 1), rng.uniform(0.7, 1.3)))
        me = bpy.data.meshes.new("gas")
        self.ob = Lb.link(bpy.data.objects.new("gas", me))
        self.ob.visible_shadow = False
        me.materials.append(gas_mat())
        self.ob["dens"] = 1.0

    def _pt(self, P, u):
        u = min(max(u, 0.0), 0.9999) * (len(P) - 1)
        i = int(u)
        f = u - i
        return P[i] * (1 - f) + P[i + 1] * f

    def update(self, clock, strength):
        V, F, C = [], [], []
        if strength > 0.01:
            for k, P in enumerate(self.paths):
                u = (self.phase[k] + clock * self.speed[k]) % 1.0
                L_ = 0.09
                pts = [self._pt(P, u - L_ * j / 5) for j in range(6)]
                if u < L_:
                    continue
                r = (u - 0.0)
                cool = sm((u - 0.32) / 0.22)                  # after the filter the gas is cooler
                base = len(V)
                for j, p in enumerate(pts):
                    t = j / 5
                    w = 0.008 * (1 - t) * strength + 0.001
                    nxt = pts[min(j + 1, 5)] - pts[max(j - 1, 0)]
                    nxt = nxt / (np.linalg.norm(nxt) + 1e-9)
                    side = np.cross(nxt, [0, 1, 0.3]); side /= (np.linalg.norm(side) + 1e-9)
                    up = np.cross(side, nxt)
                    for q in range(4):
                        a = q * math.pi / 2
                        V.append(p + (side * math.cos(a) + up * math.sin(a)) * w)
                        C.append((cool, (1 - t) * strength))
                for j in range(5):
                    for q in range(4):
                        a_, b_ = base + j * 4 + q, base + j * 4 + (q + 1) % 4
                        F.append((a_, b_, b_ + 4, a_ + 4))
            # sparks: glowing bits flung outward, stopped and dying inside the mesh
            for (a, yy, rstop, ph, spd) in self.sp:
                life = (ph + clock * 0.55 * spd) % 1.0
                rr = 0.13 + (rstop - 0.13) * sm(min(1.0, life / 0.35))
                heat = (1 - sm((life - 0.35) / 0.5)) * strength
                if heat < 0.02:
                    continue
                p = np.array([rr * math.cos(a), yy, rr * math.sin(a)])
                base = len(V)
                s_ = 0.006
                for d in ((s_, 0, 0), (-s_, 0, 0), (0, s_, 0), (0, -s_, 0), (0, 0, s_), (0, 0, -s_)):
                    V.append(p + np.array(d)); C.append((-1.0, heat))
                for f in ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)):
                    F.append(tuple(base + i for i in f))
        me = self.ob.data
        me.clear_geometry()
        if V:
            me.from_pydata([tuple(v) for v in V], [], F)
            me.update()
            at = me.attributes.new("heat", "FLOAT2", "POINT")
            at.data.foreach_set("vector", np.array(C, np.float32).ravel())
        self.ob.hide_render = not V


def gas_mat():
    """Emission coloured by the per-vertex 'heat' attribute: x = cool (0 hot orange .. 1 cool pale), x < 0 = spark;
    y = brightness."""
    if "gasmat" in Lb._M:
        return Lb._M["gasmat"]
    m = bpy.data.materials.new("gasmat")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = Lb.N(nt, "ShaderNodeOutputMaterial")
    at = Lb.N(nt, "ShaderNodeAttribute"); at.attribute_type = "GEOMETRY"; at.attribute_name = "heat"
    sep = Lb.N(nt, "ShaderNodeSeparateXYZ")
    Lb.L(nt, at.outputs["Vector"], sep.inputs[0])
    cool = Lb.maprange(nt, sep.outputs["X"], 0.0, 1.0, 0.0, 1.0)
    spark = Lb.maprange(nt, sep.outputs["X"], -0.5, -0.9, 0.0, 1.0)
    c = Lb.mix_rgb(nt, cool, Lb.hexl("#ff7b22"), Lb.hexl("#cfeee6"))
    c = Lb.mix_rgb(nt, spark, c, Lb.hexl("#ffb347"))
    e = Lb.N(nt, "ShaderNodeEmission")
    Lb.L(nt, c, e.inputs["Color"])
    st = Lb.math_(nt, "MULTIPLY", sep.outputs["Y"], Lb.maprange(nt, cool, 0.0, 1.0, 9.0, 2.2))
    st = Lb.math_(nt, "ADD", st, Lb.math_(nt, "MULTIPLY", spark, 14.0))
    Lb.L(nt, st, e.inputs["Strength"])
    tr = Lb.N(nt, "ShaderNodeBsdfTransparent")
    mx = Lb.N(nt, "ShaderNodeMixShader")
    Lb.L(nt, Lb.maprange(nt, sep.outputs["Y"], 0.0, 0.5, 0.25, 1.0), mx.inputs["Fac"])
    Lb.L(nt, tr.outputs[0], mx.inputs[1]); Lb.L(nt, e.outputs[0], mx.inputs[2])
    Lb.L(nt, mx.outputs[0], o.inputs["Surface"])
    Lb._M["gasmat"] = m
    return m


def flame_obj(cut):
    """The igniter's flash: a short, flickering jet of hot particles from the squib up the igniter tube and out of its
    holes (emissive, partly transparent cone)."""
    bm = bmesh.new()
    a0, a1 = (math.pi / 2, 3 * math.pi / 2) if cut else (0, 2 * math.pi)
    Lb.revolve_y(bm, [(0.0, G.Y_INF0 + 0.13), (0.03, G.Y_INF0 + 0.15), (0.052, G.Y_INF0 + 0.25), (0.045, G.Y_INF1 - 0.07),
                      (0.0, G.Y_INF1 - 0.065)], a0, a1, 24, cap_mat=0)
    m = bpy.data.materials.new("flame")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = Lb.N(nt, "ShaderNodeOutputMaterial")
    tc = Lb.N(nt, "ShaderNodeTexCoord")
    nz = Lb.N(nt, "ShaderNodeTexNoise"); nz.noise_dimensions = "4D"; nz.name = "flame_noise"
    Lb.setin(nz, "Scale", 60.0); Lb.setin(nz, "Detail", 5.0)
    Lb.L(nt, tc.outputs["Object"], nz.inputs["Vector"])
    at = Lb.N(nt, "ShaderNodeAttribute"); at.attribute_type = "OBJECT"; at.attribute_name = "fire"
    e = Lb.N(nt, "ShaderNodeEmission")
    Lb.L(nt, Lb.mix_rgb(nt, nz.outputs["Fac"], Lb.hexl("#ff5a10"), Lb.hexl("#ffd27a")), e.inputs["Color"])
    Lb.L(nt, Lb.math_(nt, "MULTIPLY", at.outputs["Fac"], 18.0), e.inputs["Strength"])
    tr = Lb.N(nt, "ShaderNodeBsdfTransparent")
    mx = Lb.N(nt, "ShaderNodeMixShader")
    f = Lb.math_(nt, "MULTIPLY", Lb.maprange(nt, nz.outputs["Fac"], 0.42, 0.62, 0.0, 1.0), at.outputs["Fac"])
    Lb.L(nt, f, mx.inputs["Fac"])
    Lb.L(nt, tr.outputs[0], mx.inputs[1]); Lb.L(nt, e.outputs[0], mx.inputs[2])
    Lb.L(nt, mx.outputs[0], o.inputs["Surface"])
    ob = Lb.bm_to_obj(bm, "flame", [m], True)
    ob.visible_shadow = False
    ob["fire"] = 0.0
    return ob


# ====================================================================== the bag (simulated cloth)
class Bag:
    def __init__(self, Mt, cut):
        d = np.load(CACHE)
        self.pos = d["pos"]
        F = d["faces"]
        rest = d["rest"]
        self.nf = len(self.pos)
        me = bpy.data.meshes.new("bag")
        me.from_pydata(self.pos[0].tolist(), [], F.tolist())
        me.update()
        ob = Lb.link(bpy.data.objects.new("bag", me))
        me.materials.append(Mt["bag"])
        me.shade_smooth()
        # UVs: weave (flat panel coords), seam (along the sewn edge / distance from it), vent (distance to a vent)
        rflat = np.hypot(rest[:, 0], rest[:, 2])
        ang = np.arctan2(rest[:, 2], rest[:, 0])
        rear = d["rear"]
        vc = [(G.VENT_RFLAT * math.cos(math.radians(a)), G.VENT_RFLAT * math.sin(math.radians(a))) for a in G.VENT_ANG]
        dv = np.min([np.hypot(rest[:, 0] - cx, rest[:, 2] - cz) for cx, cz in vc], axis=0)
        av = np.arctan2(rest[:, 2] - vc[0][1], rest[:, 0] - vc[0][0])
        dv = np.where(rear, dv, 9.0)
        for nm, uv in (("rest", np.stack([rest[:, 0] * 0.1, rest[:, 2] * 0.1], 1)),
                       ("seam", np.stack([ang * G.R_BAG, G.R_BAG - rflat], 1)),
                       ("vent", np.stack([av * 0.3, dv], 1))):
            lay = me.uv_layers.new(name=nm)
            loops = np.empty(len(me.loops), np.int32)
            me.loops.foreach_get("vertex_index", loops)
            lay.data.foreach_set("uv", uv[loops].astype(np.float32).ravel())
        so = ob.modifiers.new("solid", "SOLIDIFY")
        so.thickness = 0.008
        so.offset = 0.0
        sub = ob.modifiers.new("sub", "SUBSURF")
        sub.levels = 2
        sub.render_levels = 2
        E = set()
        for a_, b_, c_ in F:
            for u_, v_ in ((a_, b_), (b_, c_), (c_, a_)):
                E.add((min(u_, v_), max(u_, v_)))
        self.adj = np.array(sorted(E), np.int64)
        self.deg = np.bincount(self.adj.ravel(), minlength=len(rest)).astype(np.float32)
        self.full = None
        if cut:
            # cut view: every frame the cloth is bisected exactly at x = 0 (fast planar cut that keeps the UVs) and the
            # solidify modifier then shows the fabric's thickness on the section edge
            self.full = me.copy()
            self.full.name = "bag_full"
        self.ob = ob
        self.cut = cut

    def _taubin(self, P, it):
        A, deg = self.adj, self.deg
        for _ in range(it):
            for lam in (0.5, -0.53):
                S = np.zeros_like(P)
                np.add.at(S, A[:, 0], P[A[:, 1]])
                np.add.at(S, A[:, 1], P[A[:, 0]])
                P = P + lam * (S / deg[:, None] - P)
        return P

    def smooth_w(self, f):
        """How much the taut-fabric smoothing applies at sim frame f: none in the pack, full when the bag is tight,
        less as it empties (then the real wrinkles matter)."""
        return ramp(f, 6.0, 20.0) * (1.0 - 0.6 * ramp(f, 95.0, 130.0))

    def frame(self, f):
        f = min(max(f, 1.0), self.nf) - 1.0
        i = int(math.floor(f))
        j = min(i + 1, self.nf - 1)
        w = f - i
        return self.pos[i] * (1 - w) + self.pos[j] * w

    def set(self, f, swell=0.0):
        P = self.frame(f)
        w = self.smooth_w(f)
        if w > 0.01:
            P = P + w * (self._taubin(P.astype(np.float64), 9) - P)
        if swell > 0 and f <= 1.0 + 1e-6:          # gas filling the folded pack before the seam lets go
            P = P.copy()
            P[:, 1] = G.Y_MOUTH + (P[:, 1] - G.Y_MOUTH) * (1.0 + 0.26 * swell)
            P[:, 0] *= 1.0 + 0.03 * swell
            P[:, 2] *= 1.0 + 0.03 * swell
        if not self.cut:
            self.ob.data.vertices.foreach_set("co", P.astype(np.float32).ravel())
            self.ob.data.update()
            return P
        self.full.vertices.foreach_set("co", P.astype(np.float32).ravel())
        bm = bmesh.new()
        bm.from_mesh(self.full)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0.0, 0.0, 0.0),
                               plane_no=(1.0, 0.0, 0.0), clear_outer=True)
        bm.to_mesh(self.ob.data)
        bm.free()
        self.ob.data.update()
        return P


def dust_cloud(name, scale, loc, density=1.2, col="#f1efe8", noise_scale=2.2):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = Lb.link(bpy.data.objects.new(name, me))
    ob.data.materials.append(Lb.mat_volume("vol_" + name, col, density, 0.35, noise_scale))
    ob.scale = scale
    ob.location = loc
    ob["dens"] = 0.0
    ob.visible_shadow = True
    return ob


def block_obj(Mt):
    """Padded crash-test block: brushed aluminium backing plate with bolts, 8 cm foam pad in black vinyl with a welted
    seam, steel guide rod behind it."""
    d = np.load(CACHE)
    info = json.loads(str(d["block"]))
    BW, BH, BD = info["size"]
    objs = []
    bm = bmesh.new()
    pad = Lb.rounded_rect(BW / 2, BH / 2, 0.22, 6)
    lo = [bm.verts.new((x, -BD / 2, z)) for x, z in pad]
    hi = [bm.verts.new((x, BD / 2 - 0.25, z)) for x, z in pad]
    n = len(pad)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([lo[i], lo[j], hi[j], hi[i]])
    bm.faces.new(lo[::-1]); bm.faces.new(hi)
    bmesh.ops.bevel(bm, geom=[e for e in bm.edges if len(e.link_faces) == 2 and abs(e.verts[0].co.y - e.verts[1].co.y) < 1e-6
                              and abs(e.verts[0].co.y + BD / 2) < 1e-6], offset=0.12, segments=5, affect="EDGES")
    padob = Lb.bm_to_obj(bm, "pad", [Mt["pad"]], True, 50)
    objs.append(padob)
    bm = bmesh.new()
    Lb.box_bm(bm, (-BW / 2 - 0.05, BD / 2 - 0.25, -BH / 2 - 0.05), (BW / 2 + 0.05, BD / 2 - 0.1, BH / 2 + 0.05))
    for sx in (-1, 1):
        for sz in (-1, 1):
            Lb.cyl_bm(bm, (sx * (BW / 2 - 0.15), BD / 2 - 0.12, sz * (BH / 2 - 0.15)), (sx * (BW / 2 - 0.15), BD / 2 - 0.05, sz * (BH / 2 - 0.15)), 0.06, 6)
    objs.append(Lb.bm_to_obj(bm, "backplate", [Mt["plate"]], False))
    bm = bmesh.new()
    Lb.cyl_bm(bm, (0, BD / 2 - 0.1, 0), (0, BD / 2 + 6.0, 0), 0.16, 32)
    Lb.cyl_bm(bm, (0, BD / 2 - 0.1, 0), (0, BD / 2 + 0.2, 0), 0.32, 32)
    objs.append(Lb.bm_to_obj(bm, "rod", [Mt["rod"]], True))
    keys_ = info["keys"]
    return objs, keys_


# ====================================================================== build
def build(st, view="wheel", cut=False, tau_offset=0.0, pellets="gn", hide=(), loop=False):
    Mt = M()
    parts, anchors = {}, {}

    def add(part, ob):
        parts.setdefault(part, []).append(ob)
        return ob

    rim, stitch = rim_and_stitch(Mt, cut)
    add("rim", rim); add("rim", stitch)
    for o in spokes(Mt, cut):
        add("spokes", o)
    for o in shroud(Mt, cut):
        add("hub", o)
    add("tray", tray(Mt, cut))
    inf_objs, IA = inflator(Mt, cut, st, pellets)
    for o in inf_objs:
        nm = o.name.split(".")[0]
        add({"can": "inflator", "filter": "filter", "walls": "inflator", "pellets": "propellant", "booster": "propellant",
             "squib_cup": "igniter", "seal": "igniter", "pins": "igniter", "bridgewire": "igniter", "primary_charge": "igniter",
             "connector": "connector"}.get(nm, "inflator"), o)
    flame = add("flame", flame_obj(cut))
    gas = Streaks(cut)
    add("gas", gas.ob)
    cov = cover_pieces(Mt, cut)
    for nm, (ob, rest) in cov.items():
        add("cover", ob)
    bag = Bag(Mt, cut)
    add("bag", bag.ob)
    blk, bkeys = block_obj(Mt)
    for o in blk:
        add("block", o)
    blk_rest = [(o, o.location.copy()) for o in blk]
    # dust: puff around the bag (powder shaken out of the folds), two vent jets, a slow cloud at the end
    puff = add("dust", dust_cloud("puff", (2.6, 2.2, 2.6), (0, 1.5, 0), 0.9))
    jets = [add("dust", dust_cloud("jet%d" % k, (0.5, 0.5, 0.9), (0, 0, 0), 2.0, "#f4f2ec", 4.0)) for k in range(2)]
    cloud = add("dust", dust_cloud("cloud", (3.6, 3.0, 3.6), (0, 2.0, 0.6), 0.55, "#f2f0ea", 1.6))
    # floor marker: keeps the studio floor below the fully inflated bag in every shot
    mk = Lb.obj_from("floor_marker", [(-0.01, 0, -3.25), (0.01, 0, -3.25), (0, 0.01, -3.25)], [(0, 1, 2)], [Mt["shroud"]], False)
    mk.visible_camera = False
    mk.visible_shadow = False
    mk.visible_diffuse = mk.visible_glossy = mk.visible_transmission = False
    add("marker", mk)
    for nm in hide:
        for o in parts.get(nm, []):
            o.hide_render = True

    sch = st.sched
    fk = [tuple(k) for k in json.loads(str(np.load(CACHE)["flap_keys"]))] if os.path.exists(CACHE) else [(1, 0.0), (13, 0.0), (17, 35.0), (27, 105.0), (160, 112.0)]
    vent_c = [(G.VENT_RFLAT * math.cos(math.radians(a)), G.VENT_RFLAT * math.sin(math.radians(a))) for a in G.VENT_ANG]
    d = np.load(CACHE)
    rest_bag = d["rest"]
    rear = d["rear"]
    vent_idx = [int(np.argmin(np.where(rear, np.hypot(rest_bag[:, 0] - cx, rest_bag[:, 2] - cz), 99))) for cx, cz in vent_c]
    front_c = int(np.argmin(np.where(~rear, np.hypot(rest_bag[:, 0], rest_bag[:, 2]), 99)))
    rim_seam = int(np.argmin(np.abs(np.hypot(rest_bag[:, 0], rest_bag[:, 2]) - G.R_BAG) + np.abs(rest_bag[:, 0] + G.R_BAG)))

    def animate(s, t):
        tau = t + tau_offset
        m = st.ms(tau)
        if loop:                       # last shot: a fresh module whose cover starts to bulge -> the flash-forward
            m = 2.0 + (st.ff_ms[0] - 2.0) * ramp(tau, st.T - 2.4, st.T)
        # ---- igniter, flame, tablets, gas
        w = st.wire_glow(m)
        IA["wire"].data.polygons.foreach_set("material_index", np.full(len(IA["wire"].data.polygons), 1 if w > 0.05 else 0, np.int32))
        Lb._M["wire_glow"].node_tree.nodes["Emission"].inputs["Strength"].default_value = 40.0 * w
        flame["fire"] = st.squib_fire(m)
        flame.hide_render = st.squib_fire(m) < 0.01
        nz = flame.active_material.node_tree.nodes.get("flame_noise")
        if nz:
            nz.inputs["W"].default_value = tau * 3.0
        IA["pellets"].set(st.burn(m), st.burning(m))
        IA["booster"]["glow"] = st.squib_fire(m) * 1.2
        IA["booster"]["char"] = min(1.0, max(0.0, m) / 2.0) * 0.7
        IA["booster"].hide_render = m > 6.0
        gas.update(clock=max(0.0, m) * 1.6, strength=st.gas(m) if cut else 0.0)
        # ---- bag
        f = st.sim_frame(m)
        if loop:
            f = 1.0
        # ---- cover: bulge, then the flaps swing open about their hinges
        sw = st.swell(m)
        P = bag.set(f, sw)
        ang = math.radians(lin(f, st.flap_k)) if not loop else 0.0
        for nm, (ob, rest) in cov.items():
            R = rest.copy()
            x, z = R[:, 0], R[:, 2]
            bul = 0.05 * sw * np.clip(1 - (x / (G.TEAR_X + 0.2)) ** 2, 0, 1) * np.clip(1 - (z / (G.HINGE_Z + 0.1)) ** 2, 0, 1)
            R[:, 1] += bul
            if nm != "frame" and ang > 1e-4:
                sg = 1.0 if nm == "flap_top" else -1.0
                hz = sg * G.HINGE_Z
                hy = float(cover_surface_y(0.0, hz)) - G.COV_T / 2
                dz = R[:, 2] - hz
                dy = R[:, 1] - hy
                curl = 1.0 + 0.22 * np.clip(-sg * dz / G.HINGE_Z, 0, 1)
                th = ang * curl
                c, s_ = np.cos(th), np.sin(th)
                # rotate about the hinge line (parallel to X): the free edge swings out toward +Y (same as the bake)
                R[:, 1] = hy + dy * c - sg * dz * s_
                R[:, 2] = hz + sg * dy * s_ + dz * c
            ob.data.vertices.foreach_set("co", R.astype(np.float32).ravel())
            ob.data.update()
        # ---- block
        fb = f if not loop else 1.0
        yb = lin(fb, [tuple(k) for k in bkeys]) if fb >= bkeys[0][0] else 40.0
        if not loop:                   # the test rig pulls the block back once the stroke is over (the bag stays crumpled)
            yb += 5.0 * ramp(m, 125.0, 300.0)
        for o, l0 in blk_rest:
            o.location = (l0.x, l0.y + yb + 0.0, l0.z + 0.1)
            o.hide_render = yb > 20 or "block" in hide
        # ---- dust: puff when the bag bursts out, jets from the vents while it is pressed, slow cloud at the end
        pf = ramp(m, 10.0, 18.0) * (1 - 0.6 * ramp(m, 60.0, 200.0))
        puff["dens"] = pf * 0.5
        puff.scale = (2.0 + 1.6 * ramp(m, 10, 40),) * 3
        puff.hide_render = pf < 0.01 or loop
        for nmn in ("puff", "cloud") + tuple("jet%d" % k for k in range(2)):
            ob = bpy.data.objects.get(nmn)
            if ob and ob.active_material:
                n_ = ob.active_material.node_tree.nodes.get("dust_noise")
                if n_:
                    n_.inputs["W"].default_value = tau * 0.25 + hash(nmn) % 7
        vent_on = ramp(m, 36.0, 48.0) * (1 - ramp(m, 110.0, 200.0))
        for k, jt in enumerate(jets):
            vi = vent_idx[k]
            p = Vector(tuple(P[vi]))
            # local outward direction: away from the bag centre, mostly backward (-Y)
            cen = Vector(tuple(P.mean(0)))
            dirv = (p - cen).normalized()
            dirv = (dirv + Vector((0, -0.6, 0))).normalized()
            L_ = 0.5 + 1.4 * vent_on
            jt.location = p + dirv * L_ * 0.55
            jt.scale = (0.22 + 0.4 * vent_on, 0.22 + 0.4 * vent_on, L_ * 0.55)
            jt.rotation_euler = dirv.to_track_quat("Z", "Y").to_euler()
            jt["dens"] = vent_on * 1.2
            jt.hide_render = vent_on < 0.01 or loop
        cl = ramp(m, 80.0, 220.0)
        cloud["dens"] = cl * 0.45
        cloud.location = (0.0, 2.0, 0.4 + 0.6 * ramp(m, 80, 400))
        cloud.scale = (3.0 + 1.0 * cl,) * 3
        cloud.hide_render = cl < 0.01 or loop
        # ---- anchors
        anchors["igniter"] = (0.0 if not cut else -0.01, G.Y_INF0 + 0.09, 0.0)
        anchors["bridge wire"] = (-0.012, G.Y_INF0 + 0.064, 0.0)
        anchors["propellant"] = (-0.02, -0.40, 0.16)
        anchors["filter"] = (-0.01, -0.40, 0.29)
        anchors["ports"] = (-0.01, -0.285, 0.35)
        anchors["bag_pack"] = (-0.01, 0.06, 0.35)
        anchors["cover"] = (-0.02, float(cover_surface_y(0.0, 0.42)) + 0.02, 0.42)
        anchors["weak line"] = (-0.01, float(cover_surface_y(0.0, 0.0)) - G.COV_T * 0.3, 0.0)
        anchors["weak line front"] = (-0.3, float(cover_surface_y(-0.3, 0.0)) + 0.01, 0.0)
        anchors["bag"] = tuple(P[front_c])
        anchors["vent0"] = tuple(P[vent_idx[0]])
        anchors["vent1"] = tuple(P[vent_idx[1]])
        anchors["seam"] = tuple(P[rim_seam])
        anchors["block"] = (0.0, yb + 0.1, 1.05)
        anchors["dust"] = (1.2, 2.4, 1.6)
        anchors["wheel"] = (-1.31, G.Y_RIM + 0.1, 1.31)
        anchors["hub"] = (0.0, float(cover_surface_y(0.0, 0.3)), 0.3)
        for nm in hide:
            for o in parts.get(nm, []):
                o.hide_render = True

    h = {"parts": parts, "shell": [], "modules": [], "spin": {}, "anchors": anchors, "flows": {}, "notes": ""}
    h["animate"] = animate
    y0, y1, z0, z1, x0, x1 = VIEWS.get(view, VIEWS["wheel"])
    h["frame_points"] = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    animate(0.0, 0.0)
    return h
