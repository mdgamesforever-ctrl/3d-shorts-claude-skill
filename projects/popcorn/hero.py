"""Hero: one popcorn kernel in a hot pan, from sealed seed to popped flake.

The kernel lies along the X axis (tip at -X, rounded crown at +X), centred on the origin, so the engine's cutaway planes
(they contain the X axis) slice it lengthwise.  Everything that belongs to the kernel is parented to one empty
("kernel_root") so it can rock, swell, jump and somersault.

Story progress `p` (0..12, one unit per script line) drives every moving part; a shot passes its range as hero_args
{"p0": a, "p1": b} and the engine calls hero["animate"](s, t) every frame with p = a + (b - a) * s:

  p 0-2   kernel rocks on the hot pan (heat shimmer from the shots' flow lines)
  p 2-3   cutaway: hard starch, water droplets appear in the cut faces
  p 3-4   droplets shrink, glowing steam bubbles take their place
  p 4-5   steam bubbles grow, pressure arrows push on the hull, the hull swells
  p 5-6   starch turns into hot amber goo (colour, gloss, wobble)
  p 6-7   pressure maximum: longer arrows, the hull trembles
  p 7-8   the shell splits: four hull petals snap open at the crown
  p 8-9   a leg of starch pushes on the pan, the kernel launches and somersaults
  p 9-10  mid-air (slow motion), steam streaks escape from the crack
  p 10-11 the goo balloons into foam, cools to off-white, the flake drops back to the pan
  p 11-12 the popped flake rests on the pan

build(cut=True) makes the lengthwise cutaway itself (starch cut faces stay starch-coloured, hull cut faces coral), so the
shots use "reveal": "cutaway" only as a label; the hero's shell list is empty.
"""
import math
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
import kit
from kit import mat, hero_dict
import studio as S

# ------------------------------------------------------------------ dimensions (scene units)
L, R, SY = 1.6, 0.52, 0.86          # kernel length, max radius, flattening across Y
X0 = -L / 2
T_HULL = 0.045                      # hull (pericarp) thickness
GAP = 0.006
ZPAN = -R                           # pan surface: the kernel rests on it
U_SPLIT = 0.62                      # the hull splits into petals from here to the crown
TILT, SPAN = 25.0, 90.0             # engine cutaway wedge (default): faces at -20 and +70 degrees from +Y toward +Z
TH0, TH1 = math.radians(TILT - SPAN / 2), math.radians(TILT + SPAN / 2)
THC = math.radians(TILT)
NU, NPHI = 64, 84

COL = {"hull": "#d4881c", "starch": "#efe2c2", "goo": "#ffe29c", "foam": "#f4ecda", "water": "#4db8ff",
       "steam": "#5ff2c0", "heat": "#ff8a2a"}


def smooth(x):
    if isinstance(x, np.ndarray):
        x = np.clip(x, 0.0, 1.0)
    else:
        x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_col(h1, h2, t):
    a, b = kit.hexlin(h1), kit.hexlin(h2)
    return tuple(lerp(a[i], b[i], t) for i in range(3)) + (1.0,)


# ------------------------------------------------------------------ kernel shape
def f_shape(u):
    """Radius profile 0..1: a pointed tip at u = 0 (where it grew on the cob), a broad rounded crown at u = 1."""
    u = np.clip(u, 0.0, 1.0)
    return (1 - (1 - u) ** 1.9) ** 0.9 * (1 - u ** 6) ** 0.5


_F = np.linspace(0, 1, 2001)
_FMAX = float(f_shape(_F).max())


def r_out(u):
    return R * f_shape(u) / _FMAX


def xu(u):
    return X0 + L * u


def grid_points(rfun, xfun, nu=NU, nphi=NPHI):
    """(nu-1, nphi, 3) ring points + 2 poles of a closed body of revolution (flattened in Y)."""
    us = np.linspace(0, 1, nu + 1)[1:-1]
    ph = np.linspace(0, 2 * math.pi, nphi, endpoint=False)
    U, PH = np.meshgrid(us, ph, indexing="ij")
    rr = rfun(U)
    P = np.stack([xfun(U), rr * np.cos(PH) * SY, rr * np.sin(PH)], -1)
    return P, np.array([xfun(0.0), 0, 0]), np.array([xfun(1.0), 0, 0]), U, PH


def grid_mesh(name, P, pole0, pole1, material):
    """Closed quad mesh from grid_points; vertex order = rings (row-major) then the two poles (morph-friendly)."""
    nr, nphi = P.shape[:2]
    bm = bmesh.new()
    vs = [[bm.verts.new(tuple(P[i, j])) for j in range(nphi)] for i in range(nr)]
    v0, v1 = bm.verts.new(tuple(pole0)), bm.verts.new(tuple(pole1))
    for i in range(nr - 1):
        for j in range(nphi):
            k = (j + 1) % nphi
            bm.faces.new((vs[i][j], vs[i][k], vs[i + 1][k], vs[i + 1][j]))
    for j in range(nphi):
        k = (j + 1) % nphi
        bm.faces.new((v0, vs[0][k], vs[0][j]))
        bm.faces.new((v1, vs[-1][j], vs[-1][k]))
    return kit._finish(bm, name, material, smooth=True)


def set_coords(ob, A):
    ob.data.vertices.foreach_set("co", np.ascontiguousarray(A, dtype=np.float32).ravel())
    ob.data.update()


def get_coords(ob):
    n = len(ob.data.vertices)
    a = np.empty(n * 3, np.float32)
    ob.data.vertices.foreach_get("co", a)
    return a.reshape(n, 3).astype(float)


def flatten_y(ob):
    ob.data.transform(Matrix.Diagonal((1, SY, 1, 1)))


def hull_profile(u0, u1, n=40):
    """Closed (x, r) wall section of the hull between u0 and u1 (points on the axis where the wall closes)."""
    us = np.linspace(u0, u1, n)
    outer = [(xu(u), r_out(u)) for u in us]
    inner = [(xu(u), max(0.0, r_out(u) - T_HULL)) for u in us[::-1]]
    if u1 >= 1.0:
        outer[-1] = (xu(1.0), 0.0)
        inner[0] = (xu(1.0) - T_HULL, 0.0)
    if u0 <= 0.0:
        outer[0] = (xu(0.0), 0.0)
        inner[-1] = (xu(0.0) + T_HULL * 1.6, 0.0)
    return outer + inner


def sector_lathe(profile, phi0, phi1, name, material, steps=14):
    """Revolve a closed (x, r) profile about X from phi0 to phi1 (radians) with flat end caps: one hull petal."""
    bm = bmesh.new()
    rings = []
    for k in range(steps + 1):
        a = phi0 + (phi1 - phi0) * k / steps
        rings.append([bm.verts.new((x, r * math.cos(a) * SY, r * math.sin(a))) for x, r in profile])
    n = len(profile)
    for k in range(steps):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    return kit._finish(bm, name, material, smooth=True)


def emissive(name, hexcol, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = kit.hexlin(hexcol)
    p.inputs["Emission Color"].default_value = kit.hexlin(hexcol)
    p.inputs["Emission Strength"].default_value = strength
    p.inputs["Roughness"].default_value = 0.3
    return m


def principled(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def arrow_mesh(name, material):
    """Unit arrow along +Z from the origin (shaft 0..0.62, head 0.62..1)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.16, radius2=0.16, depth=0.62,
                          matrix=Matrix.Translation((0, 0, 0.31)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.36, radius2=0.0, depth=0.38,
                          matrix=Matrix.Translation((0, 0, 0.81)))
    return kit._finish(bm, name, material, smooth=False)


def hot_glow(radius):
    """Soft orange glow on the pan under the kernel (emission -> bloom)."""
    me = bpy.data.meshes.new("pan_glow")
    me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("pan_glow", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.scale = (radius * 1.25, radius, 1)
    ob.location = (0, 0, ZPAN + 0.004)
    ob.visible_shadow = False
    m = S._new_mat("pc_glow", blended=True)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
    nt.links.new(tc.outputs["Object"], ln.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.0, 1.0
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1.0, 0.0
    nt.links.new(ln.outputs["Value"], mr.inputs["Value"])
    gain = nt.nodes.new("ShaderNodeMath"); gain.operation = "MULTIPLY"; gain.name = "gain"
    gain.inputs[1].default_value = 0.5
    nt.links.new(mr.outputs["Result"], gain.inputs[0])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = kit.hexlin(COL["heat"])
    em.inputs["Strength"].default_value = 1.6
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(gain.outputs[0], mx.inputs["Fac"])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    me.materials.append(m)
    return ob, gain


def _bisect_keep(bm, normal, keep_negative, cap_mat_index):
    """Cut bm by the plane through the X axis with this normal, delete one side, cap the cut flat (holes allowed)."""
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=(0, 0, 0), plane_no=tuple(normal),
                           clear_outer=keep_negative, clear_inner=not keep_negative)
    n = Vector(normal)
    edges = [e for e in bm.edges if len(e.link_faces) == 1 and all(abs(n.dot(v.co)) < 1e-4 for v in e.verts)]
    if not edges:
        return
    before = set(bm.faces)
    bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges)
    for f in bm.faces:
        if f not in before:
            f.material_index = cap_mat_index
            f.smooth = False


def wedge_cut(ob, cap_mat):
    """Remove the engine's cutaway wedge (TH0..TH1 around X) from a closed mesh with clean, planar caps.
    The remainder is not convex, so it is made of two pieces: A = the half behind plane 0, B = the 90 degree slice between
    plane 0 and plane 1 (their shared cap lies inside the body).  Returns [A, B]."""
    n0 = (0.0, -math.sin(TH0), math.cos(TH0))
    n1 = (0.0, -math.sin(TH1), math.cos(TH1))
    me = ob.data
    names = [m.name for m in me.materials if m]
    if cap_mat.name not in names:
        me.materials.append(cap_mat)
    ci = [m.name for m in me.materials if m].index(cap_mat.name)
    obB = ob.copy()
    obB.data = me.copy()
    obB.name = ob.name + "_b"
    bpy.context.scene.collection.objects.link(obB)
    bm = bmesh.new(); bm.from_mesh(me)
    _bisect_keep(bm, n0, True, ci)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    bm = bmesh.new(); bm.from_mesh(obB.data)
    _bisect_keep(bm, n0, False, ci)
    _bisect_keep(bm, tuple(-c for c in n1), True, ci)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obB.data); bm.free()
    for o in (ob, obB):
        o.data.update()
    return [ob, obB]


def plane_point(x, rho, th):
    return np.array([x, rho * math.cos(th), rho * math.sin(th)])


def rho_max(u, th, inset):
    rs = max(0.0, r_out(u) - inset)
    return rs / math.sqrt((math.cos(th) / SY) ** 2 + math.sin(th) ** 2)


# ------------------------------------------------------------------ popcorn morph target
def popcorn_target(P0, U, PH):
    """Where every starch vertex goes in the popped flake: a soft union of foam balls (the lobes of a real flake, with
    creases between them) erupting from the crown (+X end), plus small surface bumps."""
    rng = np.random.default_rng(23)
    c_pop = np.array([0.40, 0.0, 0.05])
    d = P0 - np.array([0.05, 0.0, 0.0])
    d /= np.linalg.norm(d, axis=-1, keepdims=True) + 1e-9
    balls = [(np.zeros(3), 0.52)]
    dirs = [(1, 0.1, 0.3), (0.7, 0.75, 0.1), (0.7, -0.7, 0.25), (0.35, 0.2, 0.95), (0.5, -0.3, -0.7), (0.0, 0.85, -0.4),
            (-0.1, -0.8, 0.6), (0.2, 0.55, 0.75), (0.95, -0.25, -0.35), (-0.2, 0.2, 0.9), (0.4, 0.9, -0.6)]
    for v in dirs:
        v = np.array(v, float) / np.linalg.norm(v)
        balls.append((v * (0.42 + 0.18 * rng.random()), 0.34 + 0.16 * rng.random()))
    hits = []
    for c, r in balls:
        b = d @ c
        disc = b * b - c @ c + r * r
        hits.append(np.where(disc > 0, b + np.sqrt(np.maximum(disc, 0)), 0.05))
    H = np.stack(hits, -1)
    k = 10.0
    rad = (np.sum(H ** k, -1)) ** (1 / k) * 1.22                     # soft max: rounded creases between lobes
    for _ in range(36):                                                # small foam bumps
        l = rng.normal(size=3); l /= np.linalg.norm(l)
        ang = np.arccos(np.clip(d @ l, -1, 1))
        rad = rad + 0.035 * np.exp(-(ang / 0.17) ** 2)
    T = c_pop + d * rad[..., None]
    w = smooth((U - 0.10) / 0.40)[..., None]
    return P0 + (T - P0) * w


# ------------------------------------------------------------------ the state of everything at story progress p
def root_state(p, t):
    """(location xyz, rotation about Y deg, extra rot about X deg, scale xyz, leg amount, petal angle deg, morph, colour)"""
    rock_amp = 1.2 + 2.5 * smooth((p - 3) / 4) if p < 7 else 0.0
    rot_x = rock_amp * math.sin(2 * math.pi * 1.6 * t)
    rot_z = 40 * (smooth(p - 1.0) - 0.5) if 1.0 <= p < 2.0 else 0.0      # the hull shot: the kernel slowly turns
    loc = [0.0, 0.0, 0.0]
    if 6 <= p < 7:                                                   # tremble at the pressure maximum
        a = 0.010 * smooth((p - 6) / 0.6)
        loc = [a * math.sin(2 * math.pi * 21 * t), a * 0.6 * math.sin(2 * math.pi * 17 * t + 1), a * math.sin(2 * math.pi * 26 * t + 2)]
    swell = 1 + 0.04 * smooth((p - 4) / 3) if p < 7.05 else 1.0
    scale = [swell, swell, swell]
    # hull petals
    q = p - 7
    petal = 0.0
    if p >= 7:
        petal = 32 * smooth((q - 0.02) / 0.07) + 12 * smooth((q - 0.1) / 1.0) + 60 * smooth(p - 10)
    leg = 0.0
    rot_y = 0.0
    lift = 0.0
    if p >= 8:
        leg = 0.55 * smooth((p - 8) / 0.32) * (1 - 0.45 * smooth((p - 9) / 1.0)) * (1 - smooth((p - 10) / 0.8))
        rot_y = -24 * smooth((p - 8) / 0.32)
    if p >= 8.32:                                                    # launch: up and over
        f = min(1.0, (p - 8.32) / 0.68)
        lift = 1.45 * (1 - (1 - f) ** 2.2)
        rot_y = -24 - 290 * (1 - (1 - f) ** 1.6)
    if p >= 9:                                                       # slow-motion hang
        f = min(1.0, p - 9)
        lift = 1.45 + 0.12 * math.sin(math.pi * f)
        rot_y = -314 - 80 * f
    if p >= 10:                                                      # bloom while dropping back
        f = min(1.0, p - 10)
        lift = lerp(1.45, 0.0, smooth(f))
        rot_y = -394 - 36 * smooth(f)
    morph = 0.05 * smooth((p - 7.05) / 0.4) if p < 10 else 0.05 + 0.95 * smooth((p - 10) / 0.75)
    if p >= 11:                                                      # landing squash
        g = (p - 11)
        sq = 1 - 0.08 * math.exp(-g * 9) * math.sin(min(math.pi, g * 18))
        scale = [1 / math.sqrt(sq), 1 / math.sqrt(sq), sq]
    goo = smooth((p - 5) / 0.85)
    foam = smooth((p - 10.2) / 0.6)
    return {"loc": loc, "rot_y": rot_y, "rot_x": rot_x, "rot_z": rot_z, "scale": scale, "leg": leg, "petal": petal, "morph": morph,
            "goo": goo, "foam": foam, "lift": lift}


def build(p0=0.0, p1=1.0, cut=False, frame="rest", width_box=1.95):
    hull_m = mat("pc_hull", COL["hull"], 0.0, 0.24)
    starch_m = mat("pc_starch", COL["starch"], 0.0, 0.5)
    pan_m = mat("pc_pan", "#3a484e", 0.65, 0.34)
    rim_m = mat("pc_rim", "#9aa8ae", 0.6, 0.3)
    water_m = mat("pc_water", COL["water"], 0.0, 0.08)
    steam_m = emissive("pc_steam", COL["steam"], 1.4)
    arrow_m = emissive("pc_arrow", "#ffffff", 2.4)
    burst = p1 > 7.0 and not cut                      # petals as separate pieces only once the shell can split

    root = bpy.data.objects.new("kernel_root", None)
    bpy.context.scene.collection.objects.link(root)

    def adopt(ob):
        ob.parent = root
        ob.matrix_parent_inverse = Matrix.Identity(4)
        return ob

    parts, anchors = {}, {}

    # ---- pan (silver rim, dark steel floor) + the hot spot
    prof = [(0.0, 0.0), (0.0, 3.25), (0.34, 3.4), (0.36, 3.31), (0.06, 3.15), (0.06, 0.0)]
    pan = kit.lathe([(z, r) for z, r in prof], "pan", pan_m, steps=96)
    pan.data.transform(Matrix.Translation((0, 0, ZPAN - 0.06)) @ Matrix.Rotation(math.radians(-90), 4, "Y"))
    rim = kit.lathe([(0.28, 3.29), (0.28, 3.43), (0.36, 3.43), (0.36, 3.29)], "pan_rim", rim_m, steps=96)
    rim.data.transform(Matrix.Translation((0, 0, ZPAN - 0.06)) @ Matrix.Rotation(math.radians(-90), 4, "Y"))
    glow, glow_gain = hot_glow(1.0)
    parts["pan"] = [pan, rim]

    # ---- hull
    hull_pieces, petals = [], []
    if burst:
        base = sector_lathe(hull_profile(0.0, U_SPLIT), 0, 2 * math.pi - 1e-4, "hull_base", hull_m, steps=56)
        hull_pieces.append(adopt(base))
        for k in range(5):
            c = math.radians(-90 + 36 + 72 * k)                   # five petals, none straight down
            gap = math.radians(3)
            pe = sector_lathe(hull_profile(U_SPLIT, 1.0), c - math.radians(36) + gap, c + math.radians(36) - gap,
                              f"hull_petal{k}", hull_m, steps=14)
            petals.append((adopt(pe), c))
            hull_pieces.append(pe)
    else:
        hl = kit.lathe(hull_profile(0.0, 1.0, 64), "hull", hull_m, steps=72)
        flatten_y(hl)
        hull_pieces.append(adopt(hl))
    tipc = adopt(kit.sphere((xu(0.0) + 0.035, 0, 0), 0.075, "tip_cap", mat("pc_tip", "#5b3a1c", 0.0, 0.6), seg=20))
    tipc.data.transform(Matrix.Translation((xu(0.0) + 0.035, 0, 0)) @ Matrix.Diagonal((0.7, 1, 1, 1)) @ Matrix.Translation((-(xu(0.0) + 0.035), 0, 0)))
    parts["tip"] = [tipc]
    parts["hull"] = hull_pieces

    # ---- starch (morphing grid body)
    rs = lambda u: np.maximum(0.0, r_out(u) - T_HULL - GAP)
    xs = lambda u: xu(0.0) + T_HULL * 1.7 + (L - T_HULL * 2.7) * u
    P0, pole0, pole1, U, PH = grid_points(rs, xs)
    starch = adopt(grid_mesh("starch", P0, pole0, pole1, starch_m))
    parts["starch"] = [starch]
    PT = popcorn_target(P0, U, PH)
    PT0, PT1 = popcorn_target(pole0[None, None], np.array([[0.0]]), np.array([[0.0]]))[0, 0], \
        popcorn_target(pole1[None, None], np.array([[1.0]]), np.array([[0.0]]))[0, 0]
    base_all = np.concatenate([P0.reshape(-1, 3), [pole0, pole1]])
    targ_all = np.concatenate([PT.reshape(-1, 3), [PT0, PT1]])
    Ufl = np.concatenate([U.ravel(), [0.0, 1.0]])
    PHfl = np.concatenate([PH.ravel(), [0.0, 0.0]])
    dphi = np.angle(np.exp(1j * (PHfl + math.pi / 2)))
    leg_w = np.exp(-((Ufl - 0.84) / 0.10) ** 2 - (dphi / 0.55) ** 2)
    leg_dir = np.array([0.38, 0.0, -1.0]) / np.linalg.norm([0.38, 0.0, -1.0])
    leg_i = int(np.argmax(leg_w))
    radial = base_all * np.array([0, 1, 1])
    radial /= np.linalg.norm(radial, axis=1, keepdims=True) + 1e-9

    extras = {"drops": [], "bubbles": [], "arrows": [], "jets": []}
    cut_coords = None
    starch_objs = [starch]
    if cut:
        starch_objs = [adopt(o) for o in wedge_cut(starch, starch_m)]   # starch cut face = starch colour
        hull_pieces[:] = [adopt(o) for o in wedge_cut(hull_pieces[0], S._cap_material())]
        parts["starch"] = starch_objs
        cut_coords = [get_coords(o) for o in starch_objs]
        # water droplets sit in the two cut faces (half of each bead shows)
        rng = np.random.default_rng(5)
        for th in (TH0, TH1):
            for i in range(9):
                u = 0.14 + 0.74 * (i + rng.random() * 0.8) / 9
                rho = rho_max(u, th, T_HULL + GAP) * (0.18 + 0.62 * rng.random())
                c = plane_point(xu(u), rho, th)
                rad = 0.026 + 0.018 * rng.random()
                d = adopt(kit.sphere(tuple(c), rad, f"drop_{len(extras['drops'])}", water_m, seg=16))
                b = adopt(kit.sphere(tuple(c), rad * 1.25, f"bubble_{len(extras['bubbles'])}", steam_m, seg=16))
                extras["drops"].append((d, c, rng.random()))
                extras["bubbles"].append((b, c, rng.random()))
        anchors["drop"] = tuple(extras["drops"][13][1])
        # pressure arrows in the open wedge, pushing out on the hull
        for x in (-0.42, -0.14, 0.14, 0.42):
            a_ = adopt(arrow_mesh(f"arrow_{len(extras['arrows'])}", arrow_m))
            extras["arrows"].append((a_, np.array([x, 0.03 * math.cos(THC), 0.03 * math.sin(THC)]),
                                     np.array([0.0, math.cos(THC), math.sin(THC)]), 0.40 * (1 - abs(x) * 0.6)))
        for sgn in (1, -1):
            a_ = adopt(arrow_mesh(f"arrow_{len(extras['arrows'])}", arrow_m))
            extras["arrows"].append((a_, np.array([sgn * 0.36, 0.06, 0.1]), np.array([sgn * 1.0, 0, 0.0]), 0.17))
        parts["water"] = [o for o, _, _ in extras["drops"]]
        parts["steam"] = [o for o, _, _ in extras["bubbles"]]
        parts["pressure"] = [o for o, *_ in extras["arrows"]]
    else:
        # steam streaks escaping from the crack (crown end)
        for k in range(7):
            a = math.radians(-60 + k * 52)
            pts = []
            for i in range(9):
                f = i / 8
                x = 0.55 + 0.85 * f
                rr = 0.18 + 0.75 * f
                pts.append((x, rr * math.cos(a + 0.5 * f) * SY, rr * math.sin(a + 0.5 * f) + 0.15 * f))
            jet = S.flow_lines(pts, "air", radius=0.03, name=f"jet{k}", strength=2.2)
            extras["jets"].append(adopt(jet))
        parts["jets"] = extras["jets"]
    parts["kernel"] = hull_pieces + starch_objs

    # ---- steam swirl inside the open wedge (cut shots): a flow path for shots.json
    flows = {}
    hel = []
    for i in range(60):
        f = i / 59
        x = -0.55 + 1.1 * f
        a = 2 * math.pi * 3.2 * f
        rho = 0.2 + 0.07 * math.cos(a)
        th = THC + 0.35 * math.sin(a)
        hel.append((x, rho * math.cos(th), rho * math.sin(th)))
    flows["steam_swirl"] = hel
    for k in range(8):                     # thin heat shimmer around the kernel: heatA0 (+X) .. heatA7, every 45 degrees
        ang = math.radians(45 * k + 12)
        x0, y0 = 1.25 * math.cos(ang), 0.8 * math.sin(ang)
        flows[f"heatA{k}"] = [(x0 + 0.06 * math.sin(4.0 * z + k), y0 + 0.04 * math.cos(3.3 * z + k), ZPAN + 0.03 + z)
                              for z in np.linspace(0, 1.0, 12)]
    anchors.update({"crown": (xu(0.88), 0.0, 0.32), "tip": (xu(0.08), 0.0, 0.0), "goo": (xu(0.55), 0.18, 0.18),
                    "hull_top": (xu(0.45), 0.0, R * 0.98), "leg_tip": (xu(0.86), 0.0, -R), "crack": (xu(0.62), 0.0, 0.42),
                    "kernel": (0.0, 0.0, 0.0), "pan_hot": (0.0, 0.0, ZPAN),
                    "foam": (0.75, 0.0, 0.5), "hull_piece": (xu(0.3), 0.0, -0.3)})

    h = hero_dict(parts=parts, shell=[], modules=[], spin={}, anchors=anchors, flows=flows, notes="popcorn kernel")

    # ---------------------------------------------------------- per-frame animation
    def leg_tip_local(st, B):
        return B[leg_i]

    def body_coords(st):
        B = base_all + (targ_all - base_all) * st["morph"]
        B = B + leg_dir[None] * (st["leg"] * leg_w[:, None])
        bulge = 0.04 * min(1.0, st["morph"] / 0.05) * (1 - smooth((st["morph"] - 0.05) / 0.3))   # crown pushes out of the crack
        if bulge > 0:
            B = B + radial * (bulge * smooth((Ufl - 0.6) / 0.3))[:, None]
        return B

    def root_matrix(st):
        Ry = Matrix.Rotation(math.radians(st["rot_y"]), 4, "Y")
        Rx = Matrix.Rotation(math.radians(st["rot_z"]), 4, "Z") @ Matrix.Rotation(math.radians(st["rot_x"]), 4, "X")
        Sm = Matrix.Diagonal((*st["scale"], 1.0))
        return Ry @ Rx, Sm

    def ground_z(st, B):
        """Lowest point of the kernel (starch + hull samples) after rotation/scale -> lift so it rests on the pan."""
        Rm, Sm = root_matrix(st)
        M = np.array(Rm @ Sm)[:3, :3]
        pts = [B[::7]]
        for ob in hull_pieces:
            pts.append(np.array([ob.matrix_basis @ Vector(c) for c in hull_samples[ob.name]]))
        P = np.concatenate(pts) @ M.T
        return ZPAN - P[:, 2].min()

    hull_samples = {}
    for ob in hull_pieces:
        C = get_coords(ob)
        hull_samples[ob.name] = [tuple(c) for c in C[:: max(1, len(C) // 300)]]

    def wobble(A, amp, t):
        if amp <= 0:
            return A
        x, y, z = A[:, 0], A[:, 1], A[:, 2]
        ph = np.arctan2(z, y)
        d = amp * (np.sin(9 * x + 5.0 * t) * np.sin(4 * ph + 3.3 * t) + 0.6 * np.sin(13 * x - 4.1 * t + ph))
        rad = np.stack([np.zeros_like(y), y, z], 1)
        rad /= np.linalg.norm(rad, axis=1, keepdims=True) + 1e-9
        return A + rad * d[:, None]

    def animate(s, t):
        p = lerp(p0, p1, s)
        st = root_state(p, t)
        # petals
        for ob, c in petals:
            hx = xu(U_SPLIT)
            hp = Vector((hx, r_out(U_SPLIT) * math.cos(c) * SY, r_out(U_SPLIT) * math.sin(c)))
            ax = Vector((0.0, -math.sin(c), math.cos(c)))
            ob.matrix_basis = Matrix.Translation(hp) @ Matrix.Rotation(math.radians(st["petal"]), 4, ax) @ Matrix.Translation(-hp)
        # starch body
        if cut:
            for o, cc in zip(starch_objs, cut_coords):
                set_coords(o, wobble(cc, 0.012 * st["goo"], t))
            B = None
        else:
            B = body_coords(st)
            set_coords(starch, B)
        sm = principled(starch_m)
        col = lerp_col(COL["starch"], COL["goo"], st["goo"])
        fo = kit.hexlin(COL["foam"])
        col = tuple(lerp(col[i], fo[i], st["foam"]) for i in range(3)) + (1.0,)
        sm.inputs["Base Color"].default_value = col
        sm.inputs["Roughness"].default_value = lerp(lerp(0.5, 0.16, st["goo"]), 0.62, st["foam"])
        try:
            sm.inputs["Emission Color"].default_value = kit.hexlin(COL["heat"])
            sm.inputs["Emission Strength"].default_value = 0.10 * st["goo"] * (1 - st["foam"])
        except KeyError:
            pass
        # root transform (lift keeps the lowest point on the pan)
        Rm, Sm = root_matrix(st)
        z_lift = st["lift"]
        if not cut and B is not None:
            z_lift = max(0.0, ground_z(st, B)) + st["lift"]
        root.matrix_world = Matrix.Translation(Vector(st["loc"]) + Vector((0, 0, z_lift))) @ Rm @ Sm
        # cutaway extras
        for ob, c, r_ in extras["drops"]:
            k = smooth((p - 2.05 - 0.45 * r_) / 0.4) * (1 - smooth((p - 3.2 - 0.5 * r_) / 0.35))
            jit = 0.01 * smooth((p - 3) / 0.3) * math.sin(2 * math.pi * 9 * t + r_ * 7)
            ob.matrix_basis = Matrix.Translation(Vector(c) * (1 - max(k, 0.001)) + Vector((jit, 0, jit))) @ Matrix.Scale(max(k, 0.001), 4)
            ob.hide_render = k < 0.01
        for ob, c, r_ in extras["bubbles"]:
            k = smooth((p - 3.35 - 0.5 * r_) / 0.35) * (1 + 0.35 * smooth((p - 4) / 1.0) + 0.2 * smooth((p - 6) / 0.5))
            k *= 1 + 0.07 * math.sin(2 * math.pi * 3 * t + r_ * 9) * smooth((p - 4) / 0.5)
            ob.matrix_basis = Matrix.Translation(Vector(c) * (1 - max(k, 0.001))) @ Matrix.Scale(max(k, 0.001), 4)
            ob.hide_render = k < 0.01
        for ob, base_, dirv, ln in extras["arrows"]:
            g = smooth((p - 4.1) / 0.6) * (1 + 0.5 * smooth((p - 6) / 0.6))
            g *= 1 + 0.1 * math.sin(2 * math.pi * 2.2 * t) * smooth((p - 4.5) / 0.3)
            rot = Vector((0, 0, 1)).rotation_difference(Vector(dirv)).to_matrix().to_4x4()
            sc_ = ln * max(g, 0.001)
            ob.matrix_basis = Matrix.Translation(Vector(base_)) @ rot @ Matrix.Diagonal((sc_ * 0.7, sc_ * 0.7, sc_, 1))
            ob.hide_render = g < 0.01
        # steam streaks: one puff at the burst, looping streaks while the kernel hangs in the air
        for k, jet in enumerate(extras["jets"]):
            if 7.0 <= p < 7.9:
                g = (p - 7.03) / 0.35
                a0, a1 = smooth(g - 0.45), smooth(g)
            elif 9.0 <= p < 10.4:
                g = (t * 0.85 + k * 0.29) % 1.0
                fade = smooth((p - 9.0) / 0.12) * (1 - smooth((p - 10.0) / 0.4))
                a0, a1 = max(0.0, g - 0.45), g * fade
            else:
                a0, a1 = 0.0, 0.0
            jet.data.bevel_factor_start = min(a0, 0.999)
            jet.data.bevel_factor_end = max(a1, 0.001)
            jet.hide_render = a1 - a0 < 0.02
        glow_gain.inputs[1].default_value = 0.22 + 0.25 * smooth((p - 2.5) / 4) if p < 8.3 else 0.22
        # moving label anchors
        W = root.matrix_world
        if B is not None:
            h["anchors"]["leg_tip"] = tuple(W @ Vector(leg_tip_local(st, B)))
            h["anchors"]["crack"] = tuple(W @ Vector((xu(0.78), 0.0, 0.36)))
            h["anchors"]["foam"] = tuple(W @ Vector((0.75, 0.0, 0.5)))
            h["anchors"]["hull_piece"] = tuple(W @ Vector((xu(0.3), 0.0, -0.3)))
        bpy.context.view_layer.update()

    h["animate"] = animate

    # ---- framing box at the shot's start state (keeps every shot at the same scale, follows the kernel when it flies)
    animate(0.0, 0.0)
    kp = S.hero_points(parts["kernel"], 1500)
    c = (kp.min(0) + kp.max(0)) / 2
    hw = width_box / 2
    if frame == "rest":
        lo, hi = (-hw, -0.7, ZPAN - 0.05), (hw, 0.7, ZPAN + 1.2)
    elif frame == "popcorn":                                       # the flake's own size, standing on the pan
        lo_k, hi_k = kp.min(0), kp.max(0)
        hw = max((hi_k[0] - lo_k[0]) / 2 + 0.12, (hi_k[1] - lo_k[1]) / 2 + 0.12)
        lo, hi = (c[0] - hw, -0.6, ZPAN - 0.02), (c[0] + hw, 0.6, hi_k[2] + 0.05)
    else:                                                          # "air": centred on the kernel
        lo, hi = (c[0] - hw, c[1] - 0.75, c[2] - 0.85), (c[0] + hw, c[1] + 0.75, c[2] + 0.85)
    h["frame_points"] = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    return h
