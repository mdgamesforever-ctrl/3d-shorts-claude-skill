"""The empty car (no driver, nobody inside) driving into a rigid concrete barrier, and the same car as a ghosted
"X-ray" so its cabin shows: seats, dashboard, steering wheel, the airbag control unit on the floor tunnel and the yellow
airbag harness that carries the firing signal up the steering column to the wheel.

Units 1 = 1 m.  Car axis X (nose at +X), Y to the left, Z up.  The barrier face is at X_WALL; the car's final position
puts its centre near the origin (the studio lights aim at the origin).

Crash (as in a frontal barrier test): the car arrives at ~50 km/h; the nose stops at the wall while the cabin keeps
moving ~0.6 m, folding the crumple zone (bumper and grille flatten, the hood buckles up into a tent, the front wings
wrinkle and bulge out, headlight lenses shatter); the cabin itself keeps its shape and rebounds a few cm.  Shown 3x
slowed (the real crush lasts ~0.1 s), then it stands still.
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import lib as Lb
from story import ramp, sm, keys, lin

SLOW = 3.0
V_REAL = 13.9                     # m/s (50 km/h)
CRUSH = 0.62                      # m of crumple
T_CRUSH = 0.1 * SLOW              # video seconds
X_WALL = 1.55
L_HALF = 2.12

VIEWS = {
    "crash": (-2.7, 3.0, -1.9, 1.9, 0.0, 1.75),        # (x0, x1, y0, y1, z0, z1)
    "front": (0.4, 2.6, -1.1, 1.3, 0.0, 1.5),
    "xray": (-1.6, 1.6, -0.9, 0.9, 0.1, 1.45),
    "cabin": (-0.2, 1.3, -0.55, 0.75, 0.15, 1.3),
}


def car_motion(st, tau):
    """-> (car centre x offset, crush depth 0..CRUSH)."""
    t = tau - st.t_impact
    x_final = X_WALL - L_HALF + CRUSH
    if t <= 0:
        return X_WALL - L_HALF + V_REAL / SLOW * t, 0.0
    u = min(1.0, t / T_CRUSH)
    e = 1 - (1 - u) ** 2                          # constant deceleration: crush grows like 1-(1-u)^2
    d = CRUSH * e
    rb = 0.05 * ramp(t, T_CRUSH * 0.9, T_CRUSH * 2.2)      # elastic rebound of the structure
    return X_WALL - L_HALF + d - rb, d


# ---------------------------------------------------------------- body
def _catmull(P, n):
    P = np.asarray(P, float)
    out = []
    Q = np.vstack([P[0], P, P[-1]])
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1])
    return np.array(out)


def _chaikin(pts, tags, it=3):
    for _ in range(it):
        n = len(pts)
        np_, nt_ = [], []
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            np_ += [0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b]
            nt_ += [tags[i], tags[i]]
        pts, tags = np.array(np_), nt_
    return pts, tags


#           x      W     zb    zt    zr    Wc
STATIONS = [(-2.12, 0.72, 0.34, 0.80, 0.84, 0.66),
            (-2.05, 0.84, 0.26, 0.88, 0.96, 0.72),
            (-1.85, 0.88, 0.22, 0.92, 1.12, 0.70),
            (-1.50, 0.90, 0.20, 0.93, 1.38, 0.68),
            (-1.00, 0.90, 0.20, 0.94, 1.45, 0.69),
            (-0.40, 0.90, 0.20, 0.95, 1.47, 0.69),
            (0.20, 0.90, 0.20, 0.95, 1.42, 0.69),
            (0.72, 0.89, 0.20, 0.92, 1.02, 0.80),
            (1.10, 0.88, 0.21, 0.87, 0.91, 0.80),
            (1.60, 0.85, 0.22, 0.80, 0.84, 0.77),
            (1.95, 0.80, 0.26, 0.72, 0.75, 0.70),
            (2.12, 0.66, 0.34, 0.60, 0.62, 0.56)]
GLASS_SIDE = [(-1.45, -0.98), (-0.92, -0.44), (-0.34, 0.16)]
GLASS_FRONT = (0.26, 0.68)
GLASS_REAR = (-1.83, -1.52)


def body_mesh():
    S = np.array(STATIONS)
    xs = _catmull(S, 6)                                   # smooth stations along the car
    rings, tags_ring = [], None
    for x, W, zb, zt, zr, Wc in xs:
        if zr < zt + 0.06:
            zr, Wc = zt + 0.04, W * 0.9
        poly = np.array([(W * 0.82, zb), (W, zb + 0.13), (W, zt - 0.1), (W * 0.985, zt), (Wc, zr - 0.04), (Wc * 0.7, zr),
                         (-Wc * 0.7, zr), (-Wc, zr - 0.04), (-W * 0.985, zt), (-W, zt - 0.1), (-W, zb + 0.13), (-W * 0.82, zb)])
        pts, tags = _chaikin(poly, list(range(12)), 3)
        rings.append(np.column_stack([np.full(len(pts), x), pts[:, 0], pts[:, 1]]))
        tags_ring = tags
    bm = bmesh.new()
    V = [[bm.verts.new(tuple(p)) for p in r] for r in rings]
    m = len(rings[0])
    for i in range(len(rings) - 1):
        xc = (rings[i][0, 0] + rings[i + 1][0, 0]) / 2
        for j in range(m):
            k = (j + 1) % m
            f = bm.faces.new([V[i][j], V[i][k], V[i + 1][k], V[i + 1][j]])
            tg = tags_ring[j]
            glass = False
            if tg in (3, 7) and any(a < xc < b for a, b in GLASS_SIDE):
                glass = True
            if tg in (4, 5, 6) and (GLASS_FRONT[0] < xc < GLASS_FRONT[1] or GLASS_REAR[0] < xc < GLASS_REAR[1]):
                glass = True
            f.material_index = 1 if glass else (2 if tg in (0, 10, 11) and False else 0)
    for ring in (V[0], V[-1]):
        c = Vector((0, 0, 0))
        for v in ring:
            c += v.co
        c /= len(ring)
        cv = bm.verts.new(c)
        for j in range(m):
            f = bm.faces.new([ring[j], ring[(j + 1) % m], cv])
            f.material_index = 0
    return bm


def wheel_objs(Mt, xw, yw):
    """Tyre (rubber, tread grooves via the profile) + 5-spoke alloy rim, axis Y."""
    objs = []
    sg = 1 if yw > 0 else -1
    bm = bmesh.new()
    prof = [(0.22, -0.1), (0.29, -0.105), (0.315, -0.09), (0.322, -0.06), (0.324, 0.0), (0.322, 0.06), (0.315, 0.09),
            (0.29, 0.105), (0.22, 0.1), (0.215, 0.0)]
    Lb.revolve_y(bm, [(r, y * sg) for r, y in prof][::sg], 0, 2 * math.pi, 64, cy=yw, cx=xw, cz=0.325)
    objs.append(Lb.bm_to_obj(bm, "tyre", [Mt["tyre"]], True, 50))
    bm = bmesh.new()
    Lb.revolve_y(bm, [(0.0, 0.07 * sg), (0.215, 0.07 * sg), (0.215, -0.08 * sg), (0.2, -0.08 * sg), (0.2, 0.05 * sg), (0.0, 0.05 * sg)][::sg],
                 0, 2 * math.pi, 48, cy=yw, cx=xw, cz=0.325)
    for k in range(5):
        a = 2 * math.pi * k / 5
        d = Vector((math.cos(a), 0, math.sin(a)))
        c = Vector((xw, yw + 0.075 * sg, 0.325))
        Lb.cyl_bm(bm, c + d * 0.05, c + d * 0.2, 0.026, 8)
    Lb.cyl_bm(bm, Vector((xw, yw + 0.06 * sg, 0.325)), Vector((xw, yw + 0.09 * sg, 0.325)), 0.06, 24)
    objs.append(Lb.bm_to_obj(bm, "rim", [Mt["alloy"]], True, 40))
    # dark inner disc (brake + arch shadow behind the spokes)
    bm = bmesh.new()
    Lb.cyl_bm(bm, Vector((xw, yw - 0.02 * sg, 0.325)), Vector((xw, yw + 0.0 * sg, 0.325)), 0.2, 32)
    objs.append(Lb.bm_to_obj(bm, "brake", [Mt["dark"]], True))
    return objs


def ghost_mat():
    """X-ray car shell: clear with a soft teal rim (fresnel) so the cabin inside reads."""
    if "carghost" in Lb._M:
        return Lb._M["carghost"]
    m = bpy.data.materials.new("carghost")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = Lb.N(nt, "ShaderNodeOutputMaterial")
    lw = Lb.N(nt, "ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    e = Lb.N(nt, "ShaderNodeEmission")
    e.inputs["Color"].default_value = Lb.hexl("#9fe8dc")
    e.inputs["Strength"].default_value = 0.9
    tr = Lb.N(nt, "ShaderNodeBsdfTransparent")
    gl = Lb.N(nt, "ShaderNodeBsdfGlossy") if hasattr(bpy.types, "ShaderNodeBsdfGlossy") else Lb.N(nt, "ShaderNodeBsdfAnisotropic")
    Lb.setin(gl, "Roughness", 0.15)
    mx0 = Lb.N(nt, "ShaderNodeAddShader")
    Lb.L(nt, tr.outputs[0], mx0.inputs[0])
    mx = Lb.N(nt, "ShaderNodeMixShader")
    Lb.L(nt, Lb.maprange(nt, lw.outputs["Facing"], 0.0, 1.0, 0.0, 0.55), mx.inputs["Fac"])
    Lb.L(nt, tr.outputs[0], mx.inputs[1])
    Lb.L(nt, e.outputs[0], mx.inputs[2])
    Lb.L(nt, mx.outputs[0], o.inputs["Surface"])
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        pass
    Lb._M["carghost"] = m
    return m


def M():
    return {
        "paint": Lb.mat_carpaint("carpaint", "#8d1111"),
        "glass": Lb.base_mat("carglass", "#20282b", 0.0, 0.02, spec=0.6, transmission=0.85, ior=1.52)[0],
        "tyre": Lb.mat_rubber("tyre", "#151617"),
        "alloy": Lb.mat_brushed("alloy", "#c4c8cb", 0.22),
        "dark": Lb.mat_plastic("darkplastic", "#121314", 0.6),
        "trim": Lb.mat_plastic("trim", "#17181a", 0.45),
        "chrome": Lb.mat_metal("chrome", "#e3e6e8", 0.06, 0.01, 200.0),
        "lens": Lb.base_mat("lens", "#eef3f5", 0.0, 0.03, spec=0.7, transmission=0.95, ior=1.49)[0],
        "tail": Lb.base_mat("taillens", "#a8150e", 0.0, 0.08, spec=0.6, transmission=0.4, ior=1.49)[0],
        "concrete": Lb.mat_concrete("concrete", "#6b6964"),
        "seat": Lb.mat_softtouch("seatfabric", "#2a2b2d", 0.85, 90.0),
        "dash": Lb.mat_softtouch("dash", "#1e1f21", 0.6),
        "wheelleather": Lb.mat_leather("wl", "#1d1c1b"),
        "acu": Lb.mat_metal("acu_al", "#b9bdc0", 0.3, 0.05, 80.0),
        "harness": Lb.mat_plastic("harness", "#e5b71d", 0.4),
        "connector": Lb.mat_plastic("conn", "#e8b81e", 0.42),
        "signal": Lb.mat_emit("signal", "#c36bff", 30.0),
        "shard": Lb.base_mat("shard", "#e8eef0", 0.0, 0.05, spec=0.6, transmission=0.9, ior=1.49)[0],
    }


def interior(Mt):
    objs = []
    # front seats (cushion + backrest + headrest), rear bench
    for yy in (0.37, -0.37):
        bm = bmesh.new()
        Lb.box_bm(bm, (-0.42, yy - 0.25, 0.30), (0.12, yy + 0.25, 0.50))
        objs.append(Lb.bm_to_obj(bm, "seat", [Mt["seat"]], False))
        bm = bmesh.new()
        Lb.box_bm(bm, (-0.55, yy - 0.25, 0.45), (-0.38, yy + 0.25, 1.15))
        objs[-1:] += [Lb.bm_to_obj(bm, "seatback", [Mt["seat"]], False)]
        objs[-1].rotation_euler = (0, math.radians(-14), 0)
        objs[-1].location = (0.12, 0, 0.0)
        bm = bmesh.new()
        Lb.box_bm(bm, (-0.62, yy - 0.13, 1.17), (-0.5, yy + 0.13, 1.35))
        objs.append(Lb.bm_to_obj(bm, "headrest", [Mt["seat"]], False))
    bm = bmesh.new()
    Lb.box_bm(bm, (-1.35, -0.7, 0.3), (-0.85, 0.7, 0.5))
    Lb.box_bm(bm, (-1.45, -0.7, 0.45), (-1.28, 0.7, 1.05))
    objs.append(Lb.bm_to_obj(bm, "bench", [Mt["seat"]], False))
    # dashboard + centre console / floor tunnel
    bm = bmesh.new()
    Lb.box_bm(bm, (0.55, -0.8, 0.55), (0.95, 0.8, 0.95))
    Lb.box_bm(bm, (0.42, -0.8, 0.78), (0.6, 0.8, 0.95))
    objs.append(Lb.bm_to_obj(bm, "dash", [Mt["dash"]], False))
    bm = bmesh.new()
    Lb.box_bm(bm, (-0.45, -0.12, 0.2), (0.6, 0.12, 0.34))
    objs.append(Lb.bm_to_obj(bm, "tunnel", [Mt["dash"]], False))
    # steering column + wheel (driver on the left, +Y)
    c0 = Vector((0.80, 0.37, 0.78))
    c1 = Vector((0.50, 0.37, 0.95))
    bm = bmesh.new()
    Lb.cyl_bm(bm, c0, c1, 0.035, 16)
    objs.append(Lb.bm_to_obj(bm, "column", [Mt["trim"]], True))
    ax = (c1 - c0).normalized()
    bm = bmesh.new()
    q = ax.to_track_quat("Z", "Y")
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.08, radius2=0.07, depth=0.06,
                          matrix=Matrix.Translation(c1) @ q.to_matrix().to_4x4())
    objs.append(Lb.bm_to_obj(bm, "hub", [Mt["dash"]], True))
    bm = bmesh.new()
    me = bpy.data.meshes.new("tmp")
    bmesh.ops.create_circle(bm, cap_ends=False, segments=48, radius=0.19, matrix=Matrix.Translation(c1 + ax * 0.01) @ q.to_matrix().to_4x4())
    ring = [v.co.copy() for v in bm.verts]
    bm.free()
    bm = bmesh.new()
    for i in range(len(ring)):
        Lb.cyl_bm(bm, ring[i], ring[(i + 1) % len(ring)], 0.017, 8)
    for a in (0, math.pi, 1.5 * math.pi):
        pass
    objs.append(Lb.bm_to_obj(bm, "steering", [Mt["wheelleather"]], True))
    # airbag control unit on the floor tunnel, under the dash
    bm = bmesh.new()
    Lb.box_bm(bm, (0.30, -0.08, 0.34), (0.44, 0.08, 0.40))
    acu = Lb.bm_to_obj(bm, "acu", [Mt["acu"]], False)
    bm = bmesh.new()
    Lb.box_bm(bm, (0.44, -0.035, 0.35), (0.47, 0.035, 0.39))
    con = Lb.bm_to_obj(bm, "acu_conn", [Mt["connector"]], False)
    # harness: ACU -> under the dash -> up the column -> wheel hub
    path = [Vector(p) for p in ((0.47, 0.0, 0.37), (0.56, 0.05, 0.40), (0.68, 0.22, 0.52), (0.84, 0.34, 0.70), (0.82, 0.37, 0.77),
                                (0.70, 0.37, 0.84), (0.58, 0.37, 0.91), (0.51, 0.37, 0.95))]
    pts = _catmull(np.array([p[:] for p in path]), 8)
    bm = bmesh.new()
    for p, q_ in zip(pts, pts[1:]):
        Lb.cyl_bm(bm, Vector(p), Vector(q_), 0.012, 8)
    harness = Lb.bm_to_obj(bm, "harness", [Mt["harness"]], True)
    return objs, acu, con, harness, pts


def build(st, view="crash", xray=False, tau_offset=0.0, hide=(), **_):
    Mt = M()
    parts, anchors = {}, {}

    def add(part, ob):
        parts.setdefault(part, []).append(ob)
        return ob

    # ---- body: lofted shell, wheel arches cut out
    bm = body_mesh()
    body = Lb.bm_to_obj(bm, "body", [Mt["paint"], Mt["glass"], Mt["dark"]], True, 48)
    for xw in (-1.33, 1.33):
        cb = bmesh.new()
        Lb.cyl_bm(cb, Vector((xw, -1.2, 0.33)), Vector((xw, 1.2, 0.33)), 0.385, 48)
        me = bpy.data.meshes.new("arch"); cb.to_mesh(me); cb.free()
        ao = bpy.data.objects.new("arch", me); bpy.context.scene.collection.objects.link(ao); ao.hide_render = True
        Lb.apply_bool(body, ao)
        bpy.data.objects.remove(ao)
    add("car", body)
    if xray:
        for i in range(len(body.data.materials)):
            body.data.materials[i] = ghost_mat()
    wheels = []
    for xw in (-1.33, 1.33):
        for yw in (0.78, -0.78):
            for o in wheel_objs(Mt, xw, yw):
                add("wheels", o)
                wheels.append((o, xw))
    # ---- lights, grille, bumper insert, mirrors
    det = []
    for sg in (1, -1):
        bm = bmesh.new()
        Lb.sphere_bm(bm, Vector((1.98, sg * 0.56, 0.66)), 1.0, 24)
        for v in bm.verts:
            c = Vector((1.98, sg * 0.56, 0.66))
            d = v.co - c
            v.co = c + Vector((d.x * 0.10, d.y * 0.2, d.z * 0.075))
        det.append(add("lights", Lb.bm_to_obj(bm, "headlight", [Mt["lens"]], True)))
        bm = bmesh.new()
        Lb.sphere_bm(bm, Vector((1.95, sg * 0.56, 0.66)), 1.0, 16)
        for v in bm.verts:
            c = Vector((1.95, sg * 0.56, 0.66))
            d = v.co - c
            v.co = c + Vector((d.x * 0.08, d.y * 0.17, d.z * 0.06))
        det.append(add("lights", Lb.bm_to_obj(bm, "reflector", [Mt["chrome"]], True)))
        bm = bmesh.new()
        Lb.box_bm(bm, (-2.15, sg * 0.5 - 0.17, 0.78), (-2.06, sg * 0.5 + 0.17, 0.9))
        det.append(add("lights", Lb.bm_to_obj(bm, "taillight", [Mt["tail"]], False)))
        bm = bmesh.new()
        Lb.box_bm(bm, (0.55, sg * 0.88, 0.98), (0.72, sg * 1.02, 1.08))
        det.append(add("car", Lb.bm_to_obj(bm, "mirror", [Mt["paint"]], False)))
    bm = bmesh.new()
    Lb.box_bm(bm, (2.04, -0.36, 0.40), (2.13, 0.36, 0.56))
    det.append(add("car", Lb.bm_to_obj(bm, "grille", [Mt["dark"]], False)))
    bm = bmesh.new()
    Lb.box_bm(bm, (2.06, -0.55, 0.26), (2.15, 0.55, 0.33))
    det.append(add("car", Lb.bm_to_obj(bm, "lowergrille", [Mt["dark"]], False)))
    # ---- interior (seen through the glass, and in the X-ray)
    inner, acu, con, harness, hpath = interior(Mt)
    for o in inner:
        add("cabin", o)
    add("acu", acu); add("acu", con); add("harness", harness)
    # signal: a bright pulse with a short fading trail running along the harness
    sig = []
    for k in range(6):
        bm = bmesh.new()
        Lb.sphere_bm(bm, Vector((0, 0, 0)), 0.022 * (1 - 0.13 * k), 12)
        o = Lb.bm_to_obj(bm, "signal%d" % k, [Mt["signal"]], True)
        o.visible_shadow = False
        sig.append(add("signal", o))
    # ---- barrier
    bm = bmesh.new()
    Lb.box_bm(bm, (X_WALL, -1.7, 0.0), (X_WALL + 0.7, 1.7, 1.3))
    wall = add("wall", Lb.bm_to_obj(bm, "wall", [Mt["concrete"]], False))
    try:
        bv = wall.modifiers.new("bev", "BEVEL"); bv.width = 0.02; bv.segments = 2
    except Exception:
        pass
    # ---- shards (headlight lenses) + dust
    rng = np.random.default_rng(5)
    shards = []
    for k in range(46):
        sg = 1 if k % 2 else -1
        p0 = np.array([2.02, sg * 0.56 + rng.uniform(-0.15, 0.15), 0.66 + rng.uniform(-0.05, 0.05)])
        v = np.array([rng.uniform(-2.5, -0.6), sg * rng.uniform(0.6, 3.2), rng.uniform(0.4, 2.6)])
        s_ = rng.uniform(0.012, 0.03)
        bm = bmesh.new()
        a = [Vector(tuple(rng.normal(size=3) * s_)) for _ in range(3)]
        vs = [bm.verts.new(q) for q in a]
        bm.faces.new(vs)
        o = Lb.bm_to_obj(bm, "shard", [Mt["shard"]], False)
        o.hide_render = True
        shards.append((o, p0, v, rng.normal(size=3) * 20))
        add("shards", o)
    dust = Lb.link(bpy.data.objects.new("crashdust", bpy.data.meshes.new("cd")))
    bmd = bmesh.new(); bmesh.ops.create_icosphere(bmd, subdivisions=3, radius=1.0); bmd.to_mesh(dust.data); bmd.free()
    dust.data.materials.append(Lb.mat_volume("vol_crash", "#c9c5bd", 1.0, 0.3, 2.4))
    dust["dens"] = 0.0
    add("dust", dust)
    # floor marker (the studio floor goes under the tyres)
    mk = Lb.obj_from("floor_marker", [(-0.01, 0, 0.0), (0.01, 0, 0.0), (0, 0.01, 0.0)], [(0, 1, 2)], [Mt["dark"]], False)
    mk.visible_camera = mk.visible_shadow = False
    add("marker", mk)

    car_objs = [body] + [o for o, _ in wheels] + det + inner + [acu, con, harness] + sig
    rest = {o.name: (o, np.array([v.co[:] for v in o.data.vertices], np.float32)) for o in [body] + det}
    for nm in hide:
        for o in parts.get(nm, []):
            o.hide_render = True

    def crumple(P, d):
        """Deform car-local rest coordinates P (n,3) for crush depth d."""
        if d <= 1e-5:
            return P
        P = P.copy()
        x0, xf = 1.05, L_HALF + 0.02
        x = P[:, 0]
        u = np.clip((x - x0) / (xf - x0), 0, 1)
        k = 1 - d / (xf - x0)
        P[:, 0] = np.where(x > x0, x0 + (x - x0) * k, x)
        g = d / CRUSH
        top = np.clip((P[:, 2] - 0.62) / 0.3, 0, 1)
        side = np.clip((np.abs(P[:, 1]) - 0.6) / 0.3, 0, 1)
        tent = np.sin(np.pi * u) * (1 - np.abs(P[:, 1]) / 1.0).clip(0, 1)
        P[:, 2] += g * (0.16 * tent * top + 0.025 * np.sin(5 * np.pi * u) * u)
        P[:, 1] += np.sign(P[:, 1]) * g * side * (0.06 * np.sin(np.pi * u) + 0.03 * np.sin(4 * np.pi * u + 0.7)) * (u > 0)
        n1 = np.sin(P[:, 1] * 23.0 + P[:, 2] * 17.0) * np.sin(x * 31.0)
        P[:, 0] += g * 0.03 * n1 * u
        P[:, 2] += g * 0.015 * n1 * u * top
        return P

    def animate(s, t):
        tau = t + tau_offset
        cx, d = car_motion(st, tau)
        for nm, (o, R) in rest.items():
            Pn = crumple(R, d)
            if o.name.startswith("headlight") and d > 0.05:
                o.hide_render = True             # the lens has shattered (shards below)
            elif o.name.startswith("headlight"):
                o.hide_render = "lights" in hide
            o.data.vertices.foreach_set("co", Pn.ravel())
            o.data.update()
        for o in car_objs:
            o.location.x = cx
        for o, xw in wheels:
            o.location.x = cx - (0.06 * d / CRUSH if xw > 0 else 0.0)
        tt = tau - st.t_impact
        for o, p0, v, w in shards:
            if tt <= 0.01 or "shards" in hide:
                o.hide_render = True
                continue
            ts = tt / SLOW
            g = 9.81
            p = p0 + np.array([X_WALL - L_HALF + 0.08, 0, 0]) + v * ts + np.array([0, 0, -0.5 * g * ts * ts])
            if p[2] < 0.01:
                p[2] = 0.01
            o.location = tuple(p)
            o.rotation_euler = tuple(w * ts)
            o.hide_render = False
        dd = ramp(tt, 0.0, 0.25) * (1 - 0.5 * ramp(tt, 1.0, 3.0))
        dust["dens"] = 0.35 * dd
        dust.location = (X_WALL - 0.15, 0.0, 0.45 + 0.25 * ramp(tt, 0, 2))
        dust.scale = (0.5 + 0.5 * ramp(tt, 0, 1.5), 1.3 + 0.8 * ramp(tt, 0, 2), 0.45 + 0.4 * ramp(tt, 0, 2))
        dust.hide_render = dd < 0.01 or "dust" in hide
        ndn = dust.active_material.node_tree.nodes.get("dust_noise")
        if ndn:
            ndn.inputs["W"].default_value = tau * 0.4
        # signal pulse along the harness (line 3: "...a computer sends a signal")
        u = st.signal_u(tau)
        for k, o in enumerate(sig):
            uk = u - 0.03 * k
            if u <= 0 or uk < 0 or u >= 1.02 or "signal" in hide:
                o.hide_render = True
                continue
            i = min(len(hpath) - 1, int(uk * (len(hpath) - 1)))
            o.location = (hpath[i][0] + cx, hpath[i][1], hpath[i][2])
            o.hide_render = False
        anchors["wall"] = (X_WALL + 0.02, -1.2, 1.5)
        anchors["car"] = (cx, 0.0, 1.2)
        anchors["acu"] = (0.37 + cx, 0.0, 0.42)
        anchors["harness"] = tuple(np.array(hpath[len(hpath) // 2]) + np.array([cx, 0, 0]))
        anchors["steering"] = (0.5 + cx, 0.37, 1.15)
        anchors["crumple"] = (cx + L_HALF - d - 0.3, 0.0, 0.95)

    h = {"parts": parts, "shell": [], "modules": [], "spin": {}, "anchors": anchors, "flows": {}, "notes": ""}
    h["animate"] = animate
    x0, x1, y0, y1, z0, z1 = VIEWS.get(view, VIEWS["crash"])
    h["frame_points"] = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    animate(0.0, 0.0)
    return h
