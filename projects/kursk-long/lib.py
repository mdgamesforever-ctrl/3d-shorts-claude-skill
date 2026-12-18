"""Kursk long video - shared helpers for every set (runs inside Blender).  Started from projects/chernobyl-long/lib.py
(itself from apollo13); the deep-water pieces at the end come from projects/titan_long/hero.py.

Materials read as the real thing: rubber-tiled hull steel, bare and painted steel, bronze and brass, clear and oily sea
water, steam and smoke (soft sprites that always face the camera), fire (emissive flicker), hot metal (black-body glow).
Mesh helpers build in world space (metres, true scale).  Particles are single meshes whose vertices are rewritten every
frame from closed-form physics, so a frame is a pure function of time.
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.realpath(__file__))
ENGINE_BL = os.path.abspath(os.path.join(HERE, "..", "..", "engine", "blender"))
for p in (ENGINE_BL, os.path.join(ENGINE_BL, "props")):
    if p not in sys.path:
        sys.path.insert(0, p)
import studio as S


def _argv():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    d = {}
    for i, k in enumerate(a):
        if k in ("--t0", "--seconds") and i + 1 < len(a):
            d[k[2:]] = float(a[i + 1])
    return d.get("t0", 0.0), d.get("seconds", 4.0)


T0, SECONDS = _argv()          # shot start (s into the video) and length: animations use t - T0


def clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def smooth(x):
    x = clamp01(x)
    return x * x * (3 - 2 * x)


def ramp(tl, a, b):
    """0 before a, 1 after b, smooth in between (tl = seconds into the shot)."""
    return smooth((tl - a) / max(1e-4, b - a))


# ------------------------------------------------------------------ nodes / materials
def _node(nt, typ, x=0, y=0, **kw):
    n = nt.nodes.new(typ)
    n.location = (x, y)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def _set(p, name, v):
    try:
        p.inputs[name].default_value = v
    except (KeyError, TypeError):
        pass


def hexlin(h):
    return S.hexlin(h)


def principled(name, hexcol, metal=0.0, rough=0.5, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    _set(p, "Base Color", hexlin(hexcol))
    _set(p, "Metallic", metal)
    _set(p, "Roughness", rough)
    for k, v in kw.items():
        _set(p, k.replace("_", " "), v)
    return m, p


def simple(name, hexcol, metal=0.0, rough=0.5, **kw):
    return principled(name, hexcol, metal, rough, **kw)[0]


def emit(name, hexcol, strength=4.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = _node(nt, "ShaderNodeOutputMaterial", 300, 0)
    e = _node(nt, "ShaderNodeEmission", 0, 0)
    e.inputs["Color"].default_value = hexlin(hexcol)
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


def _coords(nt, scale=(1, 1, 1), kind="Object", x=-900):
    tc = _node(nt, "ShaderNodeTexCoord", x, 0)
    mp = _node(nt, "ShaderNodeMapping", x + 180, 0)
    mp.inputs["Scale"].default_value = scale
    nt.links.new(tc.outputs[kind], mp.inputs[0])
    return mp.outputs[0]


NOISE_DETAIL_MAX = 2.5       # octaves cost render time on every pixel and sample; beyond ~2.5 nothing shows at 1080p


def _noise(nt, vec, scale, detail=4.0, rough=0.55, x=-500, y=0):
    nz = _node(nt, "ShaderNodeTexNoise", x, y)
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = min(detail, NOISE_DETAIL_MAX)
    nz.inputs["Roughness"].default_value = rough
    nt.links.new(vec, nz.inputs["Vector"])
    return nz


def _maprange(nt, src, a, b, x=-250, y=0, fa=0.0, fb=1.0):
    mr = _node(nt, "ShaderNodeMapRange", x, y)
    mr.inputs["From Min"].default_value = fa
    mr.inputs["From Max"].default_value = fb
    mr.inputs["To Min"].default_value = a
    mr.inputs["To Max"].default_value = b
    nt.links.new(src, mr.inputs["Value"])
    return mr.outputs["Result"]


def _bump(nt, height, strength, distance=0.01, x=-150, y=-350):
    b = _node(nt, "ShaderNodeBump", x, y)
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = distance
    nt.links.new(height, b.inputs["Height"])
    return b.outputs["Normal"]


def metal(name, hexcol, rough=0.3, var=0.06, scale=8.0, brushed=None, bump=0.0, aniso=0.0):
    """Real metal: roughness varies over the surface (handling marks); brushed=(axis scale) streaks the roughness."""
    m, p = principled(name, hexcol, 1.0, rough)
    nt = m.node_tree
    sc = (scale, scale, scale) if not brushed else brushed
    vec = _coords(nt, sc)
    nz = _noise(nt, vec, 4.0, 8.0, 0.6)
    nt.links.new(_maprange(nt, nz.outputs["Fac"], max(0.02, rough - var), rough + var, fa=0.3, fb=0.7), p.inputs["Roughness"])
    if bump:
        nt.links.new(_bump(nt, nz.outputs["Fac"], bump, 0.002), p.inputs["Normal"])
    if aniso:
        _set(p, "Anisotropic", aniso)
    return m


def foil(name, hexcol, rough=0.18, crinkle=0.55, scale=6.0):
    """Crinkled metallised film (Kapton gold, aluminised Mylar): sharp facets from a voronoi-cell height field."""
    m, p = principled(name, hexcol, 1.0, rough)
    nt = m.node_tree
    vec = _coords(nt, (scale, scale, scale))
    vo = _node(nt, "ShaderNodeTexVoronoi", -500, -300)
    vo.feature = "F1"
    vo.inputs["Scale"].default_value = 3.0
    nt.links.new(vec, vo.inputs["Vector"])
    nz = _noise(nt, vec, 9.0, 6.0, 0.7, y=-550)
    add = _node(nt, "ShaderNodeMath", -300, -400, operation="ADD")
    nt.links.new(vo.outputs["Distance"], add.inputs[0])
    mul = _node(nt, "ShaderNodeMath", -300, -600, operation="MULTIPLY")
    mul.inputs[1].default_value = 0.35
    nt.links.new(nz.outputs["Fac"], mul.inputs[0])
    nt.links.new(mul.outputs[0], add.inputs[1])
    nt.links.new(_bump(nt, add.outputs[0], crinkle, 0.02), p.inputs["Normal"])
    nt.links.new(_maprange(nt, nz.outputs["Fac"], rough * 0.6, rough * 1.6, fa=0.35, fb=0.65), p.inputs["Roughness"])
    return m


def paint(name, hexcol, rough=0.55, dirt=0.08, scale=3.0):
    m, p = principled(name, hexcol, 0.0, rough)
    nt = m.node_tree
    vec = _coords(nt, (scale, scale, scale))
    nz = _noise(nt, vec, 3.0, 6.0, 0.6)
    mix = _node(nt, "ShaderNodeMix", -150, 150)
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = hexlin(hexcol)
    c = hexlin(hexcol)
    mix.inputs["B"].default_value = (c[0] * (1 - dirt * 3), c[1] * (1 - dirt * 3), c[2] * (1 - dirt * 3.2), 1)
    nt.links.new(_maprange(nt, nz.outputs["Fac"], 0.0, 1.0, fa=0.45, fb=0.75), mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], p.inputs["Base Color"])
    return m


def glass(name="glass", tint="#e6f2f4", alpha=0.18, rough=0.03):
    """Window glass: see-through (blended), fresnel reflection."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = _node(nt, "ShaderNodeOutputMaterial", 600, 0)
    tr = _node(nt, "ShaderNodeBsdfTransparent", 0, 100)
    tr.name = "transparent"
    tr.inputs["Color"].default_value = hexlin(tint)
    gl = _node(nt, "ShaderNodeBsdfGlossy", 0, -100)
    gl.name = "glossy"
    gl.inputs["Roughness"].default_value = rough
    fr = _node(nt, "ShaderNodeFresnel", 0, 300)
    fr.name = "fresnel"
    fr.inputs["IOR"].default_value = 1.5
    mx = _node(nt, "ShaderNodeMixShader", 300, 0)
    mx.name = "mix"
    add = _node(nt, "ShaderNodeMath", 150, 300, operation="ADD")
    add.inputs[1].default_value = alpha
    nt.links.new(fr.outputs[0], add.inputs[0])
    nt.links.new(add.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(gl.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], o.inputs[0])
    _blend(m)
    return m


def film(name="plastic_film", tint="#f2f5f4", milk=0.22, rough=0.12, crinkle=0.35, scale=18.0):
    """Thin clear plastic sheet (a bag): mostly see-through, a little milky, sharp glints off crinkles."""
    m = glass(name, tint=tint, alpha=milk, rough=rough)
    nt = m.node_tree
    gl, fr = nt.nodes["glossy"], nt.nodes["fresnel"]
    tc = _node(nt, "ShaderNodeTexCoord", -700, -200)
    nz = _node(nt, "ShaderNodeTexVoronoi", -500, -200)
    nz.inputs["Scale"].default_value = scale
    try:
        nz.feature = "DISTANCE_TO_EDGE"
    except Exception:
        pass
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    bp = _node(nt, "ShaderNodeBump", -250, -200)
    bp.inputs["Strength"].default_value = crinkle
    bp.inputs["Distance"].default_value = 0.002
    nt.links.new(nz.outputs["Distance"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], gl.inputs["Normal"])
    nt.links.new(bp.outputs["Normal"], fr.inputs["Normal"])
    # milky diffuse share so the sheet reads as plastic, not glass
    mx, tr = nt.nodes["mix"], nt.nodes["transparent"]
    df = _node(nt, "ShaderNodeBsdfDiffuse", 0, 250)
    df.inputs["Color"].default_value = hexlin("#e9ecea")
    m2 = _node(nt, "ShaderNodeMixShader", 150, 150)
    m2.inputs[0].default_value = 0.12
    nt.links.new(tr.outputs[0], m2.inputs[1])
    nt.links.new(df.outputs[0], m2.inputs[2])
    nt.links.new(m2.outputs[0], mx.inputs[1])
    return m


def _blend(m, dithered=False):
    for attr, val in (("surface_render_method", "DITHERED" if dithered else "BLENDED"), ("blend_method", "HASHED" if dithered else "BLEND")):
        try:
            setattr(m, attr, val)
        except Exception:
            pass
    try:
        m.use_backface_culling = False
    except Exception:
        pass


def lox(name="lox"):
    """Liquid oxygen: a clear, pale-blue cryogenic liquid (IOR 1.22).  Blended so the parts inside stay visible."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = _node(nt, "ShaderNodeOutputMaterial", 600, 0)
    tr = _node(nt, "ShaderNodeBsdfTransparent", 0, 150)
    tr.inputs["Color"].default_value = hexlin("#c9e2ff")
    gl = _node(nt, "ShaderNodeBsdfGlossy", 0, -50)
    gl.inputs["Roughness"].default_value = 0.04
    gl.inputs["Color"].default_value = hexlin("#d8ecff")
    fr = _node(nt, "ShaderNodeFresnel", 0, 350)
    fr.inputs["IOR"].default_value = 1.22
    em = _node(nt, "ShaderNodeEmission", 0, -250)
    em.inputs["Color"].default_value = hexlin("#5c9be0")
    em.inputs["Strength"].default_value = 0.015
    mx = _node(nt, "ShaderNodeMixShader", 250, 50)
    add = _node(nt, "ShaderNodeMath", 120, 350, operation="ADD")
    add.inputs[1].default_value = 0.02
    nt.links.new(fr.outputs[0], add.inputs[0])
    nt.links.new(add.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(gl.outputs[0], mx.inputs[2])
    ad = _node(nt, "ShaderNodeAddShader", 420, 0)
    nt.links.new(mx.outputs[0], ad.inputs[0])
    nt.links.new(em.outputs[0], ad.inputs[1])
    nt.links.new(ad.outputs[0], o.inputs[0])
    _blend(m)                     # blended, not dithered: no speckle at low sample counts
    return m


def teflon(name="teflon", burn=0.0):
    """Teflon (PTFE) wire insulation: milky white, slightly waxy.  A Value node "burn" (0..1) browns it, chars it and opens
    cracks that show the bare copper underneath (cracks follow a stretched voronoi, as heat-aged PTFE splits)."""
    m, p = principled(name, "#f1efe8", 0.0, 0.42, Subsurface_Weight=0.15)
    nt = m.node_tree
    bv = _node(nt, "ShaderNodeValue", -1100, 600)
    bv.name = "burn"
    bv.outputs[0].default_value = burn
    vec = _coords(nt, (150, 150, 150))
    nz = _noise(nt, vec, 1.2, 5.0, 0.6, y=300)
    # colour: white -> amber -> brown -> black by burn, mottled
    ramp = _node(nt, "ShaderNodeValToRGB", -250, 450)
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, hexlin("#f1efe8")
    els[1].position, els[1].color = 1.0, hexlin("#140c07")
    for pos, c in ((0.35, "#d9a35a"), (0.62, "#6b3b17")):
        e = els.new(pos)
        e.color = hexlin(c)
    mot = _node(nt, "ShaderNodeMath", -450, 450, operation="MULTIPLY_ADD")
    nt.links.new(nz.outputs["Fac"], mot.inputs[0])
    mot.inputs[1].default_value = 0.35
    nt.links.new(bv.outputs[0], mot.inputs[2])
    sub = _node(nt, "ShaderNodeMath", -350, 450, operation="SUBTRACT")
    nt.links.new(mot.outputs[0], sub.inputs[0])
    sub.inputs[1].default_value = 0.17
    nt.links.new(sub.outputs[0], ramp.inputs["Fac"])
    # cracks: voronoi edge distance, stretched along the wire, open with burn > 0.55
    mp2 = _coords(nt, (420, 420, 1500), x=-1300)     # fine cracks running round the wire
    vo = _node(nt, "ShaderNodeTexVoronoi", -700, -100)
    vo.feature = "DISTANCE_TO_EDGE"
    vo.inputs["Scale"].default_value = 1.0
    nt.links.new(mp2, vo.inputs["Vector"])
    thr = _node(nt, "ShaderNodeMath", -450, -50, operation="MULTIPLY")
    nt.links.new(bv.outputs[0], thr.inputs[0])
    thr.inputs[1].default_value = 0.16
    off = _node(nt, "ShaderNodeMath", -350, -50, operation="SUBTRACT")
    nt.links.new(thr.outputs[0], off.inputs[0])
    off.inputs[1].default_value = 0.085
    crack = _node(nt, "ShaderNodeMath", -250, -100, operation="LESS_THAN")
    nt.links.new(vo.outputs["Distance"], crack.inputs[0])
    nt.links.new(off.outputs[0], crack.inputs[1])
    cu = hexlin("#c27a46")
    mix = _node(nt, "ShaderNodeMix", 0, 300)
    mix.data_type = "RGBA"
    nt.links.new(crack.outputs[0], mix.inputs["Factor"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
    mix.inputs["B"].default_value = cu
    nt.links.new(mix.outputs["Result"], p.inputs["Base Color"])
    nt.links.new(crack.outputs[0], p.inputs["Metallic"])
    rr = _node(nt, "ShaderNodeMath", 0, 0, operation="MULTIPLY_ADD")
    nt.links.new(crack.outputs[0], rr.inputs[0])
    rr.inputs[1].default_value = -0.12
    rr.inputs[2].default_value = 0.42
    nt.links.new(rr.outputs[0], p.inputs["Roughness"])
    nt.links.new(_bump(nt, crack.outputs[0], 0.6, 0.0006), p.inputs["Normal"])
    return m


def set_value(m, node, v):
    n = m.node_tree.nodes.get(node)
    if n:
        n.outputs[0].default_value = v


def hot_metal(name, hexcol="#7d7a76", rough=0.32):
    """Metal that glows with temperature: Value node "temp" in degrees F drives a black-body emission (Draper point
    ~ 977 F: dull red first visible near 1000 F)."""
    m, p = principled(name, hexcol, 1.0, rough)
    nt = m.node_tree
    tv = _node(nt, "ShaderNodeValue", -900, -400)
    tv.name = "temp"
    tv.outputs[0].default_value = 70.0
    kel = _node(nt, "ShaderNodeMath", -700, -400, operation="MULTIPLY_ADD")     # F -> K
    nt.links.new(tv.outputs[0], kel.inputs[0])
    kel.inputs[1].default_value = 5.0 / 9.0
    kel.inputs[2].default_value = 255.37
    bb = _node(nt, "ShaderNodeBlackbody", -500, -400)
    nt.links.new(kel.outputs[0], bb.inputs[0])
    nt.links.new(bb.outputs[0], p.inputs["Emission Color"])
    st = _node(nt, "ShaderNodeMapRange", -500, -600)                             # emission rises steeply above ~900 F
    st.inputs["From Min"].default_value = 880.0
    st.inputs["From Max"].default_value = 1900.0
    st.inputs["To Min"].default_value = 0.0
    st.inputs["To Max"].default_value = 30.0
    st.interpolation_type = "SMOOTHERSTEP"
    nt.links.new(tv.outputs[0], st.inputs["Value"])
    nt.links.new(st.outputs["Result"], p.inputs["Emission Strength"])
    return m


# ------------------------------------------------------------------ meshes
def link(ob, coll=None):
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


def mesh(name, verts, faces, mats, smooth=False, mat_index=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate()
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]):
        me.materials.append(m)
    if mat_index is not None:
        me.polygons.foreach_set("material_index", list(mat_index))
    if smooth:
        me.shade_smooth() if hasattr(me, "shade_smooth") else None
        for pg in me.polygons:
            pg.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    return link(ob)


def from_bm(name, bm, mats, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]):
        me.materials.append(m)
    for pg in me.polygons:
        pg.use_smooth = smooth
    return link(bpy.data.objects.new(name, me))


def transform(ob, M):
    ob.data.transform(M)
    ob.data.update()
    return ob


def lathe(name, profile, mats, axis="Z", a0=0.0, a1=360.0, n=96, cap=False, cap_mat=1, smooth=True, center=(0, 0, 0)):
    """Revolve a (r, h) profile about the axis between angles a0..a1 (degrees).  A partial sweep is a cut-open part:
    cap=True closes the two cut planes with cap_mat (the profile must then be a closed loop)."""
    full = abs(a1 - a0) >= 359.999
    steps = n if full else max(2, int(n * abs(a1 - a0) / 360.0))
    rings = []
    verts = []
    for i in range(steps + (0 if full else 1)):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for r, h in profile:
            if axis == "Z":
                v = (r * ca, r * sa, h)
            elif axis == "X":
                v = (h, r * ca, r * sa)
            else:
                v = (r * sa, h, r * ca)
            ring.append(len(verts))
            verts.append((v[0] + center[0], v[1] + center[1], v[2] + center[2]))
        rings.append(ring)
    faces, mi = [], []
    m = len(profile)
    nr = len(rings)
    for i in range(nr if full else nr - 1):
        r0, r1 = rings[i], rings[(i + 1) % nr]
        for j in range(m - 1):
            faces.append((r0[j], r1[j], r1[j + 1], r0[j + 1]))
            mi.append(0)
    if cap and not full:
        faces.append(tuple(reversed(rings[0])))
        mi.append(cap_mat)
        faces.append(tuple(rings[-1]))
        mi.append(cap_mat)
    ob = mesh(name, verts, faces, mats, smooth=False, mat_index=mi)
    if smooth:
        for k, pg in enumerate(ob.data.polygons):
            pg.use_smooth = mi[k] == 0
        try:                                             # keep machined corners crisp (a drum is not a lens)
            ob.data.set_sharp_from_angle(angle=math.radians(35))
        except Exception:
            pass
    return ob


def shell_profile(r_out, r_in, z0=-1.0, z1=1.0, n=32):
    """Closed (r, h) loop of a spherical shell between heights z0..z1 (fractions of the radius, -1 = bottom pole)."""
    out, inn = [], []
    for i in range(n + 1):
        th = math.asin(max(-1, min(1, z0 + (z1 - z0) * i / n)))
        out.append((r_out * math.cos(th), r_out * math.sin(th)))
    for i in range(n, -1, -1):
        th = math.asin(max(-1, min(1, z0 + (z1 - z0) * i / n)))
        inn.append((r_in * math.cos(th), r_in * math.sin(th)))
    pr = out + inn + [out[0]]
    return [(max(1e-4, r), h) for r, h in pr]


def cyl(name, p0, p1, r, mat, n=24, cap=True, r1=None, smooth=True):
    """Cylinder (or cone with r1) between two points."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    L = d.length
    q = d.normalized().to_track_quat("Z", "Y")
    M = Matrix.Translation(p0) @ q.to_matrix().to_4x4()
    r1 = r if r1 is None else r1
    verts, faces = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        verts.append(M @ Vector((r * math.cos(a), r * math.sin(a), 0)))
        verts.append(M @ Vector((r1 * math.cos(a), r1 * math.sin(a), L)))
    for i in range(n):
        j = (i + 1) % n
        faces.append((2 * i, 2 * j, 2 * j + 1, 2 * i + 1))
    if cap:
        faces.append(tuple(2 * i for i in range(n - 1, -1, -1)))
        faces.append(tuple(2 * i + 1 for i in range(n)))
    ob = mesh(name, verts, faces, mat)
    if smooth:
        for pg in ob.data.polygons[:n]:
            pg.use_smooth = True
    return ob


def tube_path(name, pts, r, mat, n=12, closed=False):
    """A round tube along a polyline (pipes, wires, hoses).  Parallel-transport frames, so it never twists."""
    P = [Vector(p) for p in pts]
    verts, faces = [], []
    t_prev = (P[1] - P[0]).normalized()
    up = Vector((0, 0, 1)) if abs(t_prev.z) < 0.9 else Vector((1, 0, 0))
    nrm = t_prev.cross(up).normalized()
    for i, p in enumerate(P):
        if i == 0:
            t = (P[1] - P[0]).normalized()
        elif i == len(P) - 1:
            t = (P[-1] - P[-2]).normalized()
        else:
            t = ((P[i + 1] - P[i]).normalized() + (P[i] - P[i - 1]).normalized()).normalized()
        ax = t_prev.cross(t)
        if ax.length > 1e-8:
            ang = math.asin(min(1.0, ax.length))
            nrm = Matrix.Rotation(ang, 3, ax.normalized()) @ nrm
        t_prev = t
        bn = t.cross(nrm).normalized()
        for k in range(n):
            a = 2 * math.pi * k / n
            verts.append(p + (nrm * math.cos(a) + bn * math.sin(a)) * r)
    for i in range(len(P) - 1):
        for k in range(n):
            k2 = (k + 1) % n
            faces.append((i * n + k, i * n + k2, (i + 1) * n + k2, (i + 1) * n + k))
    if not closed:
        faces.append(tuple(range(n - 1, -1, -1)))
        faces.append(tuple((len(P) - 1) * n + k for k in range(n)))
    ob = mesh(name, verts, faces, mat)
    for pg in ob.data.polygons[: (len(P) - 1) * n]:
        pg.use_smooth = True
    return ob


def box(name, c, size, mat, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0] + c[0], v.co.y * size[1] + c[1], v.co.z * size[2] + c[2]))
    ob = from_bm(name, bm, mat)
    if bevel:
        md = ob.modifiers.new("bev", "BEVEL")
        md.width = bevel
        md.segments = 2
        md.limit_method = "ANGLE"
    return ob


def uv_sphere(name, c, r, mat, seg=48, rings=24):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    for v in bm.verts:
        v.co += Vector(c)
    return from_bm(name, bm, mat, smooth=True)


def join(objs, name):
    objs = [o for o in objs if o is not None]
    if not objs:
        return None
    if len(objs) == 1:
        objs[0].name = name
        return objs[0]
    for o in objs:                                         # bake modifiers so nothing is lost on join
        if o.modifiers:
            dg = bpy.context.evaluated_depsgraph_get()
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
            o.modifiers.clear()
            o.data = me
    ctx = {"selected_editable_objects": objs, "active_object": objs[0], "object": objs[0], "selected_objects": objs}
    with bpy.context.temp_override(**ctx):
        bpy.ops.object.join()
    objs[0].name = name
    return objs[0]


def text3d(name, body, loc, rot=(0, 0, 0), size=0.05, mat=None, extrude=0.0005, align="CENTER", font_path=None):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.align_x = align
    cu.align_y = "CENTER"
    fp = font_path or os.path.join(HERE, "..", "..", "assets", "fonts", "Barlow-Bold.ttf")
    if os.path.exists(fp):
        cu.font = bpy.data.fonts.load(os.path.abspath(fp), check_existing=True)
    ob = bpy.data.objects.new(name, cu)
    ob.location = loc
    ob.rotation_euler = rot
    if mat:
        cu.materials.append(mat)
    link(ob)
    dg = bpy.context.evaluated_depsgraph_get()            # as a mesh (gap / clip checks and joins work on meshes)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    mo = bpy.data.objects.new(name, me)
    mo.matrix_world = ob.matrix_world.copy()
    bpy.data.objects.remove(ob)
    return link(mo)


def parent_to(objs, name, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    link(e)
    for o in objs:
        mw = o.matrix_world.copy()
        o.parent = e
        o.matrix_parent_inverse = e.matrix_world.inverted()
        o.matrix_world = mw
    return e


# ------------------------------------------------------------------ particles
def particle_mesh(name, n, mat, size=0.004, kind="quad"):
    if kind == "ico":                                    # round from every angle (glowing dots, atoms)
        t = (1 + 5 ** 0.5) / 2
        b = np.array([[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t], [0, -1, -t], [0, 1, -t],
                      [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]], float)
        b = b / np.linalg.norm(b, axis=1)[:, None] * size
        fb = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
              (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
        nv = 12
        verts = np.zeros((n * nv, 3))
        faces = []
        for i in range(n):
            verts[i * nv:(i + 1) * nv] = b
            faces += [tuple(i * nv + j for j in f) for f in fb]
        ob = mesh(name, verts, faces, mat)
        for pg in ob.data.polygons:
            pg.use_smooth = True
        return ob, b
    """n small camera-independent particles: each is a tetrahedron (kind="tet") or a crossed pair of quads, so it
    reads from any angle.  Returns (obj, base_offsets) - set positions with set_particles()."""
    if kind == "tet":
        b = np.array([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]], float) * size * 0.6
        fb = [(0, 1, 2), (0, 3, 1), (0, 2, 3), (1, 3, 2)]
    else:
        b = np.array([[-1, 0, -1], [1, 0, -1], [1, 0, 1], [-1, 0, 1], [0, -1, -1], [0, 1, -1], [0, 1, 1], [0, -1, 1]], float) * size
        fb = [(0, 1, 2, 3), (4, 5, 6, 7)]
    nv = len(b)
    verts = np.zeros((n * nv, 3))
    faces = []
    for i in range(n):
        verts[i * nv:(i + 1) * nv] = b
        faces += [tuple(i * nv + j for j in f) for f in fb]
    ob = mesh(name, verts, faces, mat)
    return ob, b


def set_particles(ob, base, pos, scale=None):
    """pos: (n, 3) centres; scale: optional (n,) multipliers (0 hides a particle)."""
    n = len(pos)
    nv = len(base)
    sc = np.ones(n) if scale is None else np.asarray(scale)
    v = (base[None, :, :] * sc[:, None, None] + np.asarray(pos)[:, None, :]).reshape(-1, 3)
    ob.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
    ob.data.update()


def streak_mesh(name, n, mat, width=0.0008):
    """n thin ribbons (sparks with motion blur): each ribbon is drawn from its tail to its head point."""
    verts = np.zeros((n * 4, 3))
    faces = [(4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3) for i in range(n)]
    ob = mesh(name, verts, faces, mat)
    return ob


def set_streaks(ob, tail, head, width, view_dir=(0.0, -1.0, 0.0)):
    tail, head = np.asarray(tail), np.asarray(head)
    d = head - tail
    side = np.cross(d, np.asarray(view_dir)[None, :])
    ln = np.linalg.norm(side, axis=1)[:, None] + 1e-9
    side = side / ln * (np.asarray(width)[:, None] if np.ndim(width) else width)
    v = np.stack([tail - side, tail + side, head + side, head - side], axis=1).reshape(-1, 3)
    ob.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
    ob.data.update()


# ------------------------------------------------------------------ environments
def hide_studio(keep_lights=False):
    coll = bpy.data.collections.get("Studio")
    if not coll:
        return
    for o in coll.objects:
        if o.type == "CAMERA":
            continue
        if o.type == "LIGHT" and keep_lights:
            continue
        o.hide_render = True


def light(name, kind, loc, target, energy, color="#ffffff", size=1.0, spot_deg=50, blend=0.4, shadow=True):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = hexlin(color)[:3]
    ld.use_shadow = shadow
    if kind == "AREA":
        ld.size = size
    if kind == "SPOT":
        ld.spot_size = math.radians(spot_deg)
        ld.spot_blend = blend
        ld.shadow_soft_size = size
    if kind == "SUN":
        ld.angle = math.radians(size)
    if kind == "POINT":
        ld.shadow_soft_size = size
    lo = bpy.data.objects.new(name, ld)
    link(lo)
    lo.location = loc
    d = Vector(target) - Vector(loc)
    lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return lo


def world_space(stars=0.5, fill="#000000"):
    """Black space with faint pin-point stars (a properly exposed sunlit spacecraft leaves only the brightest)."""
    w = bpy.data.worlds.new("space")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = _node(nt, "ShaderNodeOutputWorld", 900, 0)
    tc = _node(nt, "ShaderNodeTexCoord", -900, 0)
    nrm = _node(nt, "ShaderNodeVectorMath", -700, 0, operation="NORMALIZE")
    nt.links.new(tc.outputs["Generated"], nrm.inputs[0])
    vo = _node(nt, "ShaderNodeTexVoronoi", -500, 0)
    vo.feature = "F1"
    vo.inputs["Scale"].default_value = 260.0
    vo.inputs["Randomness"].default_value = 1.0
    nt.links.new(nrm.outputs[0], vo.inputs["Vector"])
    dist = _node(nt, "ShaderNodeMath", -300, 0, operation="LESS_THAN")
    nt.links.new(vo.outputs["Distance"], dist.inputs[0])
    dist.inputs[1].default_value = 0.035
    sep = _node(nt, "ShaderNodeSeparateColor", -300, -200)
    nt.links.new(vo.outputs["Color"], sep.inputs[0])
    pw = _node(nt, "ShaderNodeMath", -150, -200, operation="POWER")             # few bright, many faint
    nt.links.new(sep.outputs[0], pw.inputs[0])
    pw.inputs[1].default_value = 6.0
    mul = _node(nt, "ShaderNodeMath", 0, 0, operation="MULTIPLY")
    nt.links.new(dist.outputs[0], mul.inputs[0])
    nt.links.new(pw.outputs[0], mul.inputs[1])
    mul2 = _node(nt, "ShaderNodeMath", 150, 0, operation="MULTIPLY")
    nt.links.new(mul.outputs[0], mul2.inputs[0])
    mul2.inputs[1].default_value = 6.0 * stars
    lp = _node(nt, "ShaderNodeLightPath", 150, 300)                             # stars are seen, they light nothing
    m3 = _node(nt, "ShaderNodeMath", 300, 0, operation="MULTIPLY")
    nt.links.new(mul2.outputs[0], m3.inputs[0])
    nt.links.new(lp.outputs["Is Camera Ray"], m3.inputs[1])
    bg = _node(nt, "ShaderNodeBackground", 500, 0)
    bg.inputs["Color"].default_value = (1, 1, 1, 1)
    add = _node(nt, "ShaderNodeMath", 420, -150, operation="ADD")
    nt.links.new(m3.outputs[0], add.inputs[0])
    add.inputs[1].default_value = 0.0
    nt.links.new(add.outputs[0], bg.inputs["Strength"])
    bg2 = _node(nt, "ShaderNodeBackground", 500, -300)
    bg2.name = "fill"
    bg2.inputs["Color"].default_value = hexlin(fill)
    bg2.inputs["Strength"].default_value = 1.0
    ncam = _node(nt, "ShaderNodeMath", 300, -450, operation="SUBTRACT")        # earthshine lights the craft, is never seen
    ncam.inputs[0].default_value = 1.0
    nt.links.new(lp.outputs["Is Camera Ray"], ncam.inputs[1])
    fs = _node(nt, "ShaderNodeValue", 150, -550)
    fs.name = "fill_strength"
    fs.outputs[0].default_value = 1.0
    fm = _node(nt, "ShaderNodeMath", 420, -450, operation="MULTIPLY")
    nt.links.new(ncam.outputs[0], fm.inputs[0])
    nt.links.new(fs.outputs[0], fm.inputs[1])
    nt.links.new(fm.outputs[0], bg2.inputs["Strength"])
    ad = _node(nt, "ShaderNodeAddShader", 700, 0)
    nt.links.new(bg.outputs[0], ad.inputs[0])
    nt.links.new(bg2.outputs[0], ad.inputs[1])
    nt.links.new(ad.outputs[0], out.inputs[0])
    bpy.context.scene.world = w
    return w


SUN_DIR = Vector((0.62, -0.55, 0.56)).normalized()        # sunlight comes FROM this direction (space sets)


def env_space(sun=7.0, sun_dir=None, fill=0.0, stars=0.5, earthshine="#1a2a44"):
    hide_studio()
    world_space(stars, fill=earthshine if fill else "#000000")
    if fill:
        bpy.context.scene.world.node_tree.nodes["fill_strength"].outputs[0].default_value = fill
    d = Vector(sun_dir).normalized() if sun_dir else SUN_DIR
    light("Sun", "SUN", tuple(d * 50), (0, 0, 0), sun, "#fff8ee", size=0.53)
    sc = bpy.context.scene
    sc.view_settings.exposure = 0.0


def world_grad(top, bottom, horizon=None, strength=1.0):
    w = bpy.data.worlds.new("grad")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = _node(nt, "ShaderNodeOutputWorld", 800, 0)
    tc = _node(nt, "ShaderNodeTexCoord", -800, 0)
    nrm = _node(nt, "ShaderNodeVectorMath", -600, -200, operation="NORMALIZE")
    nt.links.new(tc.outputs["Generated"], nrm.inputs[0])
    sz = _node(nt, "ShaderNodeSeparateXYZ", -420, -200)
    nt.links.new(nrm.outputs[0], sz.inputs[0])
    mr = _node(nt, "ShaderNodeMapRange", -250, -200)
    mr.inputs["From Min"].default_value = -1.0
    mr.inputs["From Max"].default_value = 1.0
    nt.links.new(sz.outputs["Z"], mr.inputs["Value"])
    ramp = _node(nt, "ShaderNodeValToRGB", -60, -200)
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = hexlin(bottom)
    ramp.color_ramp.elements[1].position = 0.8
    ramp.color_ramp.elements[1].color = hexlin(top)
    if horizon:
        ramp.color_ramp.elements[0].position = 0.42
        ramp.color_ramp.elements[1].position = 0.62
        el = ramp.color_ramp.elements.new(0.5)
        el.color = hexlin(horizon)
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    bg = _node(nt, "ShaderNodeBackground", 300, 0)
    bg.inputs["Strength"].default_value = strength
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], out.inputs[0])
    bpy.context.scene.world = w
    return w


def env_lab(key=1.0):
    """Dark documentary studio: charcoal floor, soft key from the upper left, cool rim (the engine's studio, re-toned)."""
    sc = bpy.context.scene
    for o in bpy.data.collections["Studio"].objects:
        if o.type == "LIGHT":
            o.data.color = (1.0, 0.97, 0.93) if "key" in o.name else (0.78, 0.86, 0.92)
            o.data.energy *= key


def env_factory():
    """1968 assembly floor: pale epoxy floor, a white curtain wall, bright cool overhead light."""
    hide_studio()
    world_grad("#c7ccd0", "#5d6266", strength=0.6)
    fl = simple("factory_floor", "#a8aca8", 0.0, 0.45)
    m, p = principled("factory_floor2", "#b4b6b0", 0.0, 0.38)
    nt = m.node_tree
    vec = _coords(nt, (0.6, 0.6, 0.6))
    nz = _noise(nt, vec, 2.0, 8.0, 0.6)
    nt.links.new(_maprange(nt, nz.outputs["Fac"], 0.25, 0.5, fa=0.3, fb=0.7), p.inputs["Roughness"])
    floor = box("factory_floor", (0, 0, -0.05), (40, 40, 0.1), m)
    wall = simple("curtain", "#e4e5e2", 0.0, 0.85)
    w = box("factory_wall", (0, 6.0, 3.0), (40, 0.05, 6.0), wall)
    for i, x in enumerate((-2.5, 0.0, 2.5)):
        light(f"fluor{i}", "AREA", (x, -0.5, 5.5), (x, -0.5, 0), 900, "#eef4ff", size=2.4)
    light("fill_f", "AREA", (-5, -6, 3.0), (0, 0, 0.8), 500, "#fff4e8", size=4)
    return [floor, w]


def env_cabin(dim=0.0):
    hide_studio()
    world_grad("#0c1014", "#050607", strength=0.3)


# ------------------------------------------------------------------ shot timelines and the hero dict
def track(v, default=0.0):
    """A value that may change over the shot.  v = number (constant) or [[s, value], ...] keys on shot progress s (0..1),
    eased between keys.  Returns f(s)."""
    if v is None:
        v = default
    if isinstance(v, (int, float)):
        c = float(v)
        return lambda s: c
    keys = sorted((float(a), float(b)) for a, b in v)

    def f(s):
        if s <= keys[0][0]:
            return keys[0][1]
        for (s0, v0), (s1, v1) in zip(keys, keys[1:]):
            if s <= s1:
                return v0 + (v1 - v0) * smooth((s - s0) / max(1e-6, s1 - s0))
        return keys[-1][1]
    return f


def swap_mesh(ob, new):
    """Give ob the mesh of the temporary object new (same materials), then delete new."""
    old = ob.data
    ob.data = new.data
    bpy.data.objects.remove(new)
    if old.users == 0:
        bpy.data.meshes.remove(old)


def finish(parts, anchors=None, flows=None, animate=(), post_camera=(), after=(), free=None, ground=None, floor_z=None,
           embed_ok=None, self_group=None, mist=None, contact_shadow=False, clip=(0.01, 400.0), notes=""):
    """Assemble the hero dict shots.py and gapcheck.py expect."""
    import kit as K
    parts = {k: [o for o in v if o is not None] for k, v in parts.items() if v}
    h = K.hero_dict(parts, shell=[], modules=[], spin={}, anchors=anchors or {}, flows=flows or {}, notes=notes)
    h["free"], h["ground"], h["floor_z"] = dict(free or {}), list(ground or []), floor_z
    h["embed_ok"], h["self_group"] = dict(embed_ok or {}), dict(self_group or {})
    if animate:
        def _anim(s, t, fns=tuple(animate)):
            for fn in fns:
                fn(s, t)
        h["animate"] = _anim
    if post_camera:
        def _pc(s, t, fns=tuple(post_camera)):
            for fn in fns:
                fn(s, t)
        h["post_camera"] = _pc

    def _after(fns=tuple(after)):
        for fn in fns:
            fn()
        cam = bpy.context.scene.camera
        if cam:
            cam.data.clip_start, cam.data.clip_end = clip
    h["after_studio"] = _after
    h["mist"] = mist
    h["no_contact_shadow"] = not contact_shadow
    return h


def flame(name="flame", color="#ffc46b", strength=18.0):
    """Oxygen-fed flame: a hot emissive sheath broken up by moving noise (Value node "t" scrolls it), so it flickers and
    licks instead of reading as a solid tube."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = _node(nt, "ShaderNodeOutputMaterial", 700, 0)
    tv = _node(nt, "ShaderNodeValue", -900, 300)
    tv.name = "t"
    tc = _node(nt, "ShaderNodeTexCoord", -900, 0)
    nz = _node(nt, "ShaderNodeTexNoise", -650, 0)
    nz.noise_dimensions = "4D"
    nz.inputs["Scale"].default_value = 180.0
    nz.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(tv.outputs[0], nz.inputs["W"])
    mr = _node(nt, "ShaderNodeMapRange", -400, 0)
    mr.inputs["From Min"].default_value = 0.46
    mr.inputs["From Max"].default_value = 0.64
    nt.links.new(nz.outputs["Fac"], mr.inputs["Value"])
    bb = _node(nt, "ShaderNodeValToRGB", -200, 250)
    els = bb.color_ramp.elements
    els[0].color = hexlin("#ff7a1c")
    els[1].color = hexlin("#fff6dc")
    nt.links.new(mr.outputs["Result"], bb.inputs["Fac"])
    em = _node(nt, "ShaderNodeEmission", 100, 150)
    em.name = "em"
    em.inputs["Strength"].default_value = strength
    nt.links.new(bb.outputs["Color"], em.inputs["Color"])
    tr = _node(nt, "ShaderNodeBsdfTransparent", 100, -100)
    mx = _node(nt, "ShaderNodeMixShader", 400, 0)
    nt.links.new(mr.outputs["Result"], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], o.inputs[0])
    _blend(m)
    return m


def glitter(name="ice", strength=0.8):
    """Ice crystals of frozen oxygen catching the sun: bright, slightly blue sparkles."""
    m, p = principled(name, "#eef6ff", 0.0, 0.08, Emission_Color=hexlin("#dcecff"), Emission_Strength=strength)
    return m


def spark_mat(name="spark", strength=60.0):
    return emit(name, "#ffe3a8", strength)


def rot_about(ob, pivot, axis, ang):
    """Rotate an object whose mesh is in world coordinates (origin at 0) about an axis through pivot."""
    R = Matrix.Rotation(ang, 4, axis)
    pv = Vector(pivot)
    ob.matrix_world = Matrix.Translation(pv) @ R @ Matrix.Translation(-pv)


def texture(name, spec):
    """PNG drawn by textures.py with the project's Python; cached by content under the system temp dir."""
    import json, hashlib, subprocess, tempfile
    key = hashlib.sha1((json.dumps(spec, sort_keys=True) + open(os.path.join(HERE, "textures.py")).read()).encode()).hexdigest()[:12]
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name)
    p = os.path.join(tempfile.gettempdir(), f"krs_{safe}_{key}.png")
    if not os.path.exists(p):
        py = os.path.abspath(os.path.join(HERE, "..", "..", ".venv", "bin", "python"))
        subprocess.run([py, os.path.join(HERE, "textures.py"), p, json.dumps(spec)], check=True)
    return p


# ================================================================== Chernobyl additions
def _math(nt, op, a, b=None, x=0, y=0, clamp=False):
    n = _node(nt, "ShaderNodeMath", x, y, operation=op)
    n.use_clamp = clamp
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = float(v)
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _mixc(nt, fac, a, b, x=0, y=0):
    """RGBA mix: fac (socket or float), a / b (sockets or hex strings)."""
    n = _node(nt, "ShaderNodeMix", x, y)
    n.data_type = "RGBA"
    if isinstance(fac, (int, float)):
        n.inputs[0].default_value = float(fac)
    else:
        nt.links.new(fac, n.inputs[0])
    for i, v in ((6, a), (7, b)):
        if isinstance(v, str):
            n.inputs[i].default_value = hexlin(v)
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[2]


def _value(nt, name, v, x=-1100, y=0):
    n = _node(nt, "ShaderNodeValue", x, y)
    n.name = name
    n.outputs[0].default_value = v
    return n.outputs[0]


def _sep(nt, vec, x=-700, y=0):
    s = _node(nt, "ShaderNodeSeparateXYZ", x, y)
    nt.links.new(vec, s.inputs[0])
    return s


def graphite(name="graphite", joint=0.6, hexcol="#2d2d30"):
    """Machined nuclear graphite: dark charcoal grey, satin (not glossy, not chalky), fine tool marks, a faint sheen of
    graphite's own metallic lustre, and the joints between the 0.6 m blocks of each column (thin dark lines)."""
    m, p = principled(name, hexcol, 0.22, 0.46)
    nt = m.node_tree
    vec = _coords(nt, (1, 1, 1))
    nz = _noise(nt, vec, 38.0, 8.0, 0.62)
    nz2 = _noise(nt, vec, 3.0, 3.0, 0.5, y=-250)
    base = _mixc(nt, nz2.outputs["Fac"], "#232326", "#38383c", x=-250, y=250)
    nt.links.new(_maprange(nt, nz.outputs["Fac"], 0.36, 0.6, fa=0.3, fb=0.7), p.inputs["Roughness"])
    if joint:
        z = _sep(nt, vec, -700, -500).outputs["Z"]
        f = _math(nt, "FRACT", _math(nt, "MULTIPLY", z, 1.0 / joint, -550, -500), None, -400, -500)
        line = _math(nt, "GREATER_THAN", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", f, 0.5, -300, -500), None, -200, -500),
                     0.5 - 0.004 / joint, -100, -500)
        nt.links.new(_mixc(nt, line, base, "#0c0c0d", x=0, y=250), p.inputs["Base Color"])
        nt.links.new(_bump(nt, _math(nt, "SUBTRACT", 1.0, line, 0, -650), 0.25, 0.004, x=150, y=-500), p.inputs["Normal"])
    else:
        nt.links.new(base, p.inputs["Base Color"])
        nt.links.new(_bump(nt, nz.outputs["Fac"], 0.06, 0.002), p.inputs["Normal"])
    return m


def concrete(name="concrete", hexcol="#8c8a83", scale=1.0, stain=0.35):
    """Poured concrete: grey with blotchy cure variation, rain/water stains running down, fine aggregate pitting."""
    m, p = principled(name, hexcol, 0.0, 0.9)
    nt = m.node_tree
    vec = _coords(nt, (scale, scale, scale))
    big = _noise(nt, vec, 0.6, 4.0, 0.6, y=300)
    fine = _noise(nt, vec, 45.0, 6.0, 0.7, y=0)
    vo = _node(nt, "ShaderNodeTexVoronoi", -500, -300)
    vo.inputs["Scale"].default_value = 140.0
    nt.links.new(vec, vo.inputs["Vector"])
    c = _mixc(nt, big.outputs["Fac"], "#6f6d67", hexcol, x=-250, y=300)
    st = _mixc(nt, _math(nt, "MULTIPLY", _maprange(nt, big.outputs["Fac"], 0.0, 1.0, fa=0.55, fb=0.75), stain), c, "#4a4843", x=-80, y=300)
    pit = _math(nt, "LESS_THAN", vo.outputs["Distance"], 0.08, -300, -300)
    col = _mixc(nt, _math(nt, "MULTIPLY", pit, 0.5), st, "#3c3a36", x=80, y=300)
    nt.links.new(col, p.inputs["Base Color"])
    h = _math(nt, "SUBTRACT", fine.outputs["Fac"], _math(nt, "MULTIPLY", pit, 0.3), 0, -300)
    nt.links.new(_bump(nt, h, 0.35, 0.003, x=200, y=-300), p.inputs["Normal"])
    return m


def steel_paint(name, hexcol, rough=0.5, wear=0.15):
    """Industrial painted steel (pumps, pipes, the lid's cover): paint with faint chips showing grey metal."""
    return paint(name, hexcol, rough, wear)


def water(name="water", tint="#bfe0f0", deep="#2f6f8f", alpha=0.08, emit=0.0):
    """Clear water (IOR 1.33): mostly see-through, reflects at grazing angles, a faint blue in depth.  Blended."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = _node(nt, "ShaderNodeOutputMaterial", 700, 0)
    tr = _node(nt, "ShaderNodeBsdfTransparent", 0, 150)
    tr.inputs["Color"].default_value = hexlin(tint)
    gl = _node(nt, "ShaderNodeBsdfGlossy", 0, -50)
    gl.inputs["Roughness"].default_value = 0.03
    fr = _node(nt, "ShaderNodeFresnel", 0, 350)
    fr.inputs["IOR"].default_value = 1.33
    mx = _node(nt, "ShaderNodeMixShader", 250, 50)
    nt.links.new(_math(nt, "ADD", fr.outputs[0], alpha, 120, 350), mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(gl.outputs[0], mx.inputs[2])
    em = _node(nt, "ShaderNodeEmission", 250, -250)
    em.name = "glow"
    em.inputs["Color"].default_value = hexlin(deep)
    em.inputs["Strength"].default_value = emit
    ad = _node(nt, "ShaderNodeAddShader", 480, 0)
    nt.links.new(mx.outputs[0], ad.inputs[0])
    nt.links.new(em.outputs[0], ad.inputs[1])
    nt.links.new(ad.outputs[0], o.inputs[0])
    _blend(m)
    return m


def channel_glow(name="channel_glow", z0=0.0, h=7.0, axis="Z", transparent=False):
    """The water inside the cut-open fuel channels, lit by the reaction (the blue Cherenkov light water really gives off
    around a running core).  Value nodes drive it with no mesh change:
      power   overall brightness (1 = normal full power)       bias   0 = even (a sine over the height), 1 = bottom-heavy
      steam   0 = all water, 1 = mostly steam: white bubbles crowd in, more toward the top, the blue thins
      steam_low  the same, concentrated in the lowest part of the channel (the bottom flashes to steam)
      t       seconds (bubbles rise)"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = _node(nt, "ShaderNodeOutputMaterial", 900, 0)
    pw, bias, steam, tt, slow = (_value(nt, k, v, -1300, y) for k, v, y in
                                 (("power", 1.0, 400), ("bias", 0.0, 300), ("steam", 0.0, 200), ("t", 0.0, 100), ("steam_low", 0.0, 0)))
    tc = _node(nt, "ShaderNodeTexCoord", -1300, -200)
    sp = _sep(nt, tc.outputs["Object"], -1100, -200)
    zr = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", sp.outputs[axis], z0, -950, -200), 1.0 / h, -800, -250)
    zn = _math(nt, "MINIMUM", _math(nt, "MAXIMUM", zr, 0.0, -700, -250), 1.0, -650, -250)
    inside = _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", zr, 0.0, -700, -400), _math(nt, "LESS_THAN", zr, 1.0, -700, -450), -600, -420)
    sine = _math(nt, "SINE", _math(nt, "MULTIPLY", _math(nt, "ADD", _math(nt, "MULTIPLY", zn, 0.8, -650, -100), 0.1, -550, -100),
                                    math.pi, -450, -100), None, -350, -100)
    bot = _math(nt, "MULTIPLY", _math(nt, "EXPONENT", _math(nt, "MULTIPLY", zn, -5.0, -650, -300), None, -550, -300), 2.2, -450, -300)
    prof = _mixf = _node(nt, "ShaderNodeMix", -250, -200)
    prof.data_type = "FLOAT"
    nt.links.new(bias, prof.inputs[0])
    nt.links.new(sine, prof.inputs[2])
    nt.links.new(bot, prof.inputs[3])
    # bubbles: a Voronoi field scrolling upward; more and bigger toward the top and with more steam
    mp = _node(nt, "ShaderNodeVectorMath", -950, -550, operation="SUBTRACT")
    nt.links.new(tc.outputs["Object"], mp.inputs[0])
    cz = _node(nt, "ShaderNodeCombineXYZ", -1100, -600)
    nt.links.new(_math(nt, "MULTIPLY", tt, 0.9, -1250, -650), cz.inputs[axis])
    nt.links.new(cz.outputs[0], mp.inputs[1])
    vo = _node(nt, "ShaderNodeTexVoronoi", -750, -550)
    vo.inputs["Scale"].default_value = 26.0
    nt.links.new(mp.outputs[0], vo.inputs["Vector"])
    thr0 = _math(nt, "MULTIPLY", steam, _math(nt, "ADD", _math(nt, "MULTIPLY", zn, 0.55, -750, -800), 0.12, -600, -800), -450, -800)
    lowz = _math(nt, "POWER", _math(nt, "SUBTRACT", 1.0, zn, -750, -1000), 3.0, -650, -1000, clamp=True)
    thr = _math(nt, "ADD", thr0, _math(nt, "MULTIPLY", slow, _math(nt, "MULTIPLY", lowz, 0.75, -550, -1000), -450, -1000), -350, -900)
    bub = _math(nt, "LESS_THAN", vo.outputs["Distance"], thr, -300, -600)
    haze = _math(nt, "ADD", _math(nt, "MULTIPLY", steam, _math(nt, "MULTIPLY", zn, 0.55, -300, -900), -150, -900),
                 _math(nt, "MULTIPLY", slow, _math(nt, "MULTIPLY", lowz, 0.6, -300, -1100), -150, -1100), -100, -1000)
    white = _math(nt, "MINIMUM", _math(nt, "ADD", bub, haze, -50, -700), 1.0, 50, -700)
    col = _mixc(nt, white, "#3d8fe0", "#eaf4ff", x=200, y=-300)
    em = _node(nt, "ShaderNodeEmission", 420, -100)
    nt.links.new(col, em.inputs["Color"])
    # blue light comes from the water: it thins where steam has replaced it (steam glows far less)
    strength = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", pw, prof.outputs[0], 100, 100), _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", white, 0.55, 100, -50), 250, -50), 300, 100)
    nt.links.new(_math(nt, "MULTIPLY", _math(nt, "MULTIPLY", strength, 10.0, 400, 100), inside, 480, 100), em.inputs["Strength"])
    if transparent:                                       # clear water that glows (the rods inside stay visible)
        tr = _node(nt, "ShaderNodeBsdfTransparent", 200, 350)
        tr.inputs["Color"].default_value = hexlin("#d6ecf6")
        gl = _node(nt, "ShaderNodeBsdfGlossy", 200, 250)
        gl.inputs["Roughness"].default_value = 0.03
        fr = _node(nt, "ShaderNodeFresnel", 200, 500)
        fr.inputs["IOR"].default_value = 1.33
        base = _node(nt, "ShaderNodeMixShader", 420, 300)
        nt.links.new(_math(nt, "ADD", fr.outputs[0], 0.03, 300, 500), base.inputs[0])
        nt.links.new(tr.outputs[0], base.inputs[1])
        nt.links.new(gl.outputs[0], base.inputs[2])
        em.inputs["Strength"].default_value = 0.0
    else:
        base = _node(nt, "ShaderNodeBsdfDiffuse", 420, 150)
        base.inputs["Color"].default_value = hexlin("#0d2230")
    ad = _node(nt, "ShaderNodeAddShader", 650, 0)
    nt.links.new(base.outputs[0], ad.inputs[0])
    nt.links.new(em.outputs[0], ad.inputs[1])
    nt.links.new(ad.outputs[0], o.inputs[0])
    if transparent:
        _blend(m)
    return m


def red_hot(name="red_hot", hexcol="#2a2a2c"):
    """Graphite (or debris) that glows by its temperature: Value node "temp" in deg C drives black-body light; "flick"
    (0..1) breaks it into slowly crawling hotter and cooler patches, the way a bed of burning graphite really looks."""
    m, p = principled(name, hexcol, 0.15, 0.6)
    nt = m.node_tree
    tv = _value(nt, "temp", 20.0, -1100, -400)
    fl = _value(nt, "flick", 0.0, -1100, -600)
    tt = _value(nt, "t", 0.0, -1100, -800)
    vec = _coords(nt, (1, 1, 1), x=-1300)
    four = _node(nt, "ShaderNodeCombineXYZ", -900, -900)
    nt.links.new(_math(nt, "MULTIPLY", tt, 0.07, -1000, -950), four.inputs["Z"])
    va = _node(nt, "ShaderNodeVectorMath", -800, -800, operation="ADD")
    nt.links.new(vec, va.inputs[0])
    nt.links.new(four.outputs[0], va.inputs[1])
    nz = _noise(nt, va.outputs[0], 2.2, 5.0, 0.6, x=-650, y=-800)
    var = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", nz.outputs["Fac"], 0.5, -500, -800), _math(nt, "MULTIPLY", fl, 700.0, -500, -650), -350, -750)
    tc = _math(nt, "ADD", tv, var, -250, -500)
    kel = _math(nt, "ADD", tc, 273.15, -100, -500)
    bb = _node(nt, "ShaderNodeBlackbody", 50, -500)
    nt.links.new(kel, bb.inputs[0])
    nt.links.new(bb.outputs[0], p.inputs["Emission Color"])
    st = _node(nt, "ShaderNodeMapRange", 50, -700)
    st.inputs["From Min"].default_value = 480.0              # Draper point ~525 C: a dull red first appears
    st.inputs["From Max"].default_value = 1300.0
    st.inputs["To Min"].default_value = 0.0
    st.inputs["To Max"].default_value = 9.0
    st.interpolation_type = "SMOOTHERSTEP"
    nt.links.new(tc, st.inputs["Value"])
    nt.links.new(st.outputs["Result"], p.inputs["Emission Strength"])
    return m


# ------------------------------------------------------------------ many boxes / cylinders in one mesh (fast)
def boxes(name, centers, sizes, mat, mat_index=None):
    """Axis-aligned boxes in one mesh: centers (n, 3), sizes (n, 3) or (3,)."""
    c = np.asarray(centers, float).reshape(-1, 3)
    s = np.broadcast_to(np.asarray(sizes, float), c.shape)
    if not len(c):
        return None
    corner = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], float) * 0.5
    v = (c[:, None, :] + corner[None, :, :] * s[:, None, :]).reshape(-1, 3)
    fb = np.array([(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    f = (fb[None, :, :] + 8 * np.arange(len(c))[:, None, None]).reshape(-1, 4)
    mi = None if mat_index is None else np.repeat(np.asarray(mat_index), 6)
    return mesh(name, v, f.tolist(), mat, mat_index=mi)


def cyls_z(name, centers, r, z0, z1, mat, n=12, cap=True, a0=0.0, a1=360.0, smooth=True):
    """Vertical cylinders (or partial sweeps a0..a1 deg, open on the cut side) in one mesh."""
    c = np.asarray(centers, float).reshape(-1, 2)
    if not len(c):
        return None
    full = abs(a1 - a0) >= 359.9
    m = n if full else n + 1
    ang = np.radians(a0 + (a1 - a0) * np.arange(m) / n)
    ring = np.stack([np.cos(ang) * r, np.sin(ang) * r], 1)
    verts, faces = [], []
    z0a = np.broadcast_to(np.asarray(z0, float), (len(c),))
    z1a = np.broadcast_to(np.asarray(z1, float), (len(c),))
    for i, (x, y) in enumerate(c):
        b = len(verts)
        for k in range(m):
            verts.append((x + ring[k, 0], y + ring[k, 1], z0a[i]))
            verts.append((x + ring[k, 0], y + ring[k, 1], z1a[i]))
        for k in range(n):
            k2 = (k + 1) % m
            faces.append((b + 2 * k, b + 2 * k2, b + 2 * k2 + 1, b + 2 * k + 1))
        if cap and full:
            faces.append(tuple(b + 2 * k for k in range(m - 1, -1, -1)))
            faces.append(tuple(b + 2 * k + 1 for k in range(m)))
    ob = mesh(name, verts, faces, mat)
    if smooth:
        for pg in ob.data.polygons:
            pg.use_smooth = len(pg.vertices) == 4
    return ob


# ------------------------------------------------------------------ steam / smoke / dust: soft sprites facing the camera
def puff_mat(name="steam", hexcol="#f2f4f5", alpha=0.55, emit_hex="#ff7a2a", emit=0.0, soft=1.6, detail=4.0):
    """A soft, billowing sprite: round alpha falloff broken up by noise (so it reads as a puff of vapour or smoke, not a
    disc), lit like a matte volume; optional glow from below (fire light on smoke).  UV map "fade" (u) fades each sprite
    and (v) gives it its own noise pattern."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    _set(p, "Base Color", hexlin(hexcol))
    _set(p, "Roughness", 1.0)
    _set(p, "Specular IOR Level", 0.0)
    _set(p, "Emission Color", hexlin(emit_hex))
    em = _value(nt, "emit", emit, -1100, -900)
    nt.links.new(em, p.inputs["Emission Strength"])
    uv = _node(nt, "ShaderNodeUVMap", -1300, 0)
    uv.uv_map = "UVMap"
    fd = _node(nt, "ShaderNodeUVMap", -1300, -300)
    fd.uv_map = "fade"
    s_uv = _sep(nt, uv.outputs[0], -1100, 0)
    s_fd = _sep(nt, fd.outputs[0], -1100, -300)
    dx = _math(nt, "SUBTRACT", s_uv.outputs["X"], 0.5, -950, 50)
    dy = _math(nt, "SUBTRACT", s_uv.outputs["Y"], 0.5, -950, -50)
    r = _math(nt, "SQRT", _math(nt, "ADD", _math(nt, "MULTIPLY", dx, dx, -850, 50), _math(nt, "MULTIPLY", dy, dy, -850, -50), -750, 0), None, -650, 0)
    cv = _node(nt, "ShaderNodeCombineXYZ", -800, -450)
    nt.links.new(s_uv.outputs["X"], cv.inputs["X"])
    nt.links.new(s_uv.outputs["Y"], cv.inputs["Y"])
    nt.links.new(_math(nt, "MULTIPLY", s_fd.outputs["Y"], 37.0, -950, -450), cv.inputs["Z"])
    nz = _noise(nt, cv.outputs[0], 3.2, detail, 0.62, x=-600, y=-450)
    edge = _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", r, 2.0, -550, 0), -450, 0)
    body = _math(nt, "SUBTRACT", edge, _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 1.0, nz.outputs["Fac"], -450, -300), 0.75, -350, -300), -300, -100, clamp=True)
    a = _math(nt, "MULTIPLY", _math(nt, "POWER", body, 1.0 / soft, -200, -100), _math(nt, "MULTIPLY", s_fd.outputs["X"], alpha, -200, -300), -50, -150, clamp=True)
    nt.links.new(a, p.inputs["Alpha"])
    shade = _mixc(nt, nz.outputs["Fac"], "#000000", hexcol, x=-150, y=200)
    nt.links.new(_mixc(nt, 0.7, shade, hexcol, x=0, y=200), p.inputs["Base Color"])
    _blend(m)
    try:
        m.use_backface_culling = False
        m.use_transparency_overlap = True
    except Exception:
        pass
    return m


def flame_mat(name="flame", emit=6.0, core="#ff9a24", edge="#d63a00", alpha=0.8, detail=3.0):
    """A flame sprite: light only (no lit surface, so it never reads as a coloured puff of cotton): a hot yellow-white
    core fading to a deep orange edge, broken into licking tongues by stretched noise; the u of UV map "fade" scales
    opacity and glow (a sprite dying out), v seeds its own pattern.  Upward stretch comes from the noise's Y scale."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    _set(p, "Base Color", (0.0, 0.0, 0.0, 1.0))
    _set(p, "Roughness", 1.0)
    _set(p, "Specular IOR Level", 0.0)
    uv = _node(nt, "ShaderNodeUVMap", -1300, 0)
    uv.uv_map = "UVMap"
    fd = _node(nt, "ShaderNodeUVMap", -1300, -300)
    fd.uv_map = "fade"
    s_uv = _sep(nt, uv.outputs[0], -1100, 0)
    s_fd = _sep(nt, fd.outputs[0], -1100, -300)
    dx = _math(nt, "SUBTRACT", s_uv.outputs["X"], 0.5, -950, 50)
    dy = _math(nt, "SUBTRACT", s_uv.outputs["Y"], 0.42, -950, -50)
    dyy = _math(nt, "MULTIPLY", dy, 0.8, -900, -50)
    r = _math(nt, "SQRT", _math(nt, "ADD", _math(nt, "MULTIPLY", dx, dx, -850, 50), _math(nt, "MULTIPLY", dyy, dyy, -850, -50), -750, 0), None, -650, 0)
    cv = _node(nt, "ShaderNodeCombineXYZ", -800, -450)
    nt.links.new(_math(nt, "MULTIPLY", s_uv.outputs["X"], 1.6, -950, -400), cv.inputs["X"])
    nt.links.new(_math(nt, "MULTIPLY", s_uv.outputs["Y"], 0.7, -950, -420), cv.inputs["Y"])
    nt.links.new(_math(nt, "MULTIPLY", s_fd.outputs["Y"], 37.0, -950, -450), cv.inputs["Z"])
    nz = _noise(nt, cv.outputs[0], 3.0, detail, 0.6, x=-600, y=-450)
    rim = _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", r, 2.1, -550, 0), -450, 0)
    body = _math(nt, "SUBTRACT", rim, _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 1.0, nz.outputs["Fac"], -450, -300), 0.9, -350, -300), -300, -100, clamp=True)
    a = _math(nt, "MULTIPLY", _math(nt, "POWER", body, 0.6, -200, -100), _math(nt, "MULTIPLY", s_fd.outputs["X"], alpha, -200, -300), -50, -150, clamp=True)
    nt.links.new(a, p.inputs["Alpha"])
    hot = _math(nt, "POWER", body, 0.7, -200, 300)
    nt.links.new(_mixc(nt, hot, edge, core, x=0, y=200), p.inputs["Emission Color"])
    nt.links.new(_math(nt, "MULTIPLY", _math(nt, "ADD", _math(nt, "MULTIPLY", hot, 1.6, -150, 450), 1.0, -50, 450), emit, 50, 450),
                 p.inputs["Emission Strength"])
    _blend(m)
    try:
        m.use_backface_culling = False
        m.use_transparency_overlap = True
    except Exception:
        pass
    return m


def sprite_mesh(name, n, mat):
    """n unit quads (UV 0..1 each) with a second UV map "fade"; place them with set_sprites()."""
    verts = np.zeros((n * 4, 3))
    faces = [(4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3) for i in range(n)]
    ob = mesh(name, verts, faces, mat)
    me = ob.data
    uv = me.uv_layers.new(name="UVMap")
    q = np.tile(np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float), (n, 1))
    uv.data.foreach_set("uv", q.astype(np.float32).ravel())
    fd = me.uv_layers.new(name="fade")
    rnd = np.repeat(np.random.default_rng(len(name) + n).uniform(0, 1, n), 4)
    fq = np.stack([np.ones(n * 4), rnd], 1)
    fd.data.foreach_set("uv", fq.astype(np.float32).ravel())
    me.uv_layers.active = uv
    ob["_n"] = n
    return ob


def set_sprites(ob, pos, size, fade=None, spin=None, cam=None):
    """pos (n, 3), size (n,) metres across, fade (n,) 0..1 opacity, spin (n,) radians in the view plane.  Each quad faces
    the camera (call from post_camera so the camera of this frame is used)."""
    pos = np.asarray(pos, float)
    n = len(pos)
    if cam is None:
        cam = bpy.context.scene.camera
        if not getattr(set_sprites, "_upd", None) == bpy.context.scene.frame_current:
            bpy.context.view_layer.update()            # the camera was just moved for this frame: refresh its matrix
    cm = cam.matrix_world
    right = np.array(cm.to_3x3() @ Vector((1, 0, 0)))
    up = np.array(cm.to_3x3() @ Vector((0, 1, 0)))
    sz = np.broadcast_to(np.asarray(size, float), (n,)) * 0.5
    sp = np.zeros(n) if spin is None else np.asarray(spin, float)
    cs, sn = np.cos(sp), np.sin(sp)
    R = right[None, :] * cs[:, None] + up[None, :] * sn[:, None]
    U = -right[None, :] * sn[:, None] + up[None, :] * cs[:, None]
    R, U = R * sz[:, None], U * sz[:, None]
    v = np.stack([pos - R - U, pos + R - U, pos + R + U, pos - R + U], 1).reshape(-1, 3)
    ob.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
    if fade is not None:
        fd = ob.data.uv_layers["fade"]
        cur = np.zeros(n * 8, np.float32)
        fd.data.foreach_get("uv", cur)
        cur = cur.reshape(-1, 2)
        cur[:, 0] = np.repeat(np.clip(np.broadcast_to(np.asarray(fade, float), (n,)), 0, 1), 4)
        fd.data.foreach_set("uv", cur.ravel())
    ob.data.update()


def text_tex_plane(name, c, w, h, png, rot=(math.pi / 2, 0, 0), emit_strength=0.0, rough=0.5):
    """A flat plane carrying a PNG (dial faces, labels, screens).  Plane spans w x h centred on c, rotated by rot (default:
    standing up, facing -Y)."""
    m, p = principled(name + "_m", "#ffffff", 0.0, rough)
    nt = m.node_tree
    im = _node(nt, "ShaderNodeTexImage", -400, 0)
    im.image = bpy.data.images.load(png, check_existing=True)
    nt.links.new(im.outputs["Color"], p.inputs["Base Color"])
    if emit_strength:
        nt.links.new(im.outputs["Color"], p.inputs["Emission Color"])
        _set(p, "Emission Strength", emit_strength)
    ob = mesh(name, [(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [(0, 1, 2, 3)], m)
    uv = ob.data.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1])
    ob.rotation_euler = rot
    ob.location = c
    return ob


def gravity_arc(p0, v0, t, g=9.81, drag=0.0):
    """Ballistic position (n, 3) at time t (s) from p0, v0 (n, 3).  drag (1/s): linear air drag."""
    p0, v0 = np.asarray(p0, float), np.asarray(v0, float)
    t = np.maximum(np.asarray(t, float), 0.0)
    if drag > 0:
        k = drag
        e = (1 - np.exp(-k * t)) / k
        out = p0 + v0 * e[..., None] if np.ndim(t) else p0 + v0 * e
        gz = -g / k * (t - e)
    else:
        out = p0 + v0 * (t[..., None] if np.ndim(t) else t)
        gz = -0.5 * g * t * t
    out = np.array(out)
    out[..., 2] += gz
    return out


# ================================================================== Kursk additions: the sea, hull materials
def caustics(nt, strength_sock, scale=0.35, speed=0.6, x=-900, y=600):
    """Moving caustic net (the bright lines sunlight makes through waves): two scrolling voronoi 'smooth F1 - F1'
    patterns multiplied, sharpened.  Returns the output socket (0..1).  A Value node "caus_t" holds the time."""
    tc = _node(nt, "ShaderNodeTexCoord", x, y)
    tv = _value(nt, "caus_t", 0.0, x, y - 220)
    out = None
    for k, (sc, dx) in enumerate(((scale, (1.0, 0.4, 0.0)), (scale * 1.37, (-0.5, 1.0, 0.0)))):
        mv = _node(nt, "ShaderNodeVectorMath", x + 200, y - 120 * k, operation="SCALE")
        nt.links.new(tv, mv.inputs["Scale"])
        mv.inputs[0].default_value = (dx[0] * speed, dx[1] * speed, 0.3 * speed)
        add = _node(nt, "ShaderNodeVectorMath", x + 360, y - 120 * k, operation="ADD")
        nt.links.new(tc.outputs["Object"], add.inputs[0])
        nt.links.new(mv.outputs[0], add.inputs[1])
        v = _node(nt, "ShaderNodeTexVoronoi", x + 520, y - 120 * k, feature="DISTANCE_TO_EDGE")
        v.voronoi_dimensions = "4D"
        v.inputs["Scale"].default_value = sc
        nt.links.new(add.outputs[0], v.inputs["Vector"])
        nt.links.new(tv, v.inputs["W"])
        mr = _node(nt, "ShaderNodeMapRange", x + 700, y - 120 * k)
        mr.inputs["From Min"].default_value = 0.0
        mr.inputs["From Max"].default_value = 0.14
        mr.inputs["To Min"].default_value = 1.0
        mr.inputs["To Max"].default_value = 0.0
        nt.links.new(v.outputs["Distance"], mr.inputs["Value"])
        out = mr.outputs["Result"] if out is None else _math(nt, "MULTIPLY", out, mr.outputs["Result"], x + 860, y)
    return _math(nt, "MULTIPLY", out, strength_sock, x + 1000, y)


def set_time_nodes(mats, t):
    """Write t into every "caus_t" / "t" Value node of these materials (moving caustics, flicker)."""
    for m in mats:
        if not m or not m.node_tree:
            continue
        for n in m.node_tree.nodes:
            if n.type == "VALUE" and n.name in ("caus_t", "t"):
                n.outputs[0].default_value = t


def rubber_hull(name="hull_rubber", hexcol="#18191b", tile=0.6, caus=0.0, surface_z=0.0):
    """The outer hull of a Soviet / Russian SSGN: steel covered by thick black rubber anechoic tiles - matte, a faint
    sheen, a visible grid of tile seams (tile ~0.6 m), some tiles a shade lighter (replaced), salt and wear streaks.
    caus > 0 adds moving caustics that fade with depth below surface_z (sunlight only reaches the upper hull)."""
    m, p = principled(name, hexcol, 0.0, 0.72)
    nt = m.node_tree
    vec = _coords(nt, (1, 1, 1))
    # tile grid: brick texture with mortar = seams
    br = _node(nt, "ShaderNodeTexBrick", -500, 300)
    br.offset = 0.0
    br.inputs["Scale"].default_value = 1.0 / tile
    br.inputs["Mortar Size"].default_value = 0.012
    br.inputs["Color1"].default_value = hexlin(hexcol)
    br.inputs["Color2"].default_value = hexlin("#1f2123")
    br.inputs["Mortar"].default_value = hexlin("#08090a")
    br.inputs["Row Height"].default_value = 1.0
    br.inputs["Brick Width"].default_value = 1.0
    nt.links.new(vec, br.inputs["Vector"])
    nz = _noise(nt, vec, 0.35, 6.0, 0.55, -500, -100)
    streak = _node(nt, "ShaderNodeMix", -250, 200, data_type="RGBA")
    nt.links.new(_maprange(nt, nz.outputs["Fac"], 0.0, 0.35, x=-350, y=-100, fa=0.55, fb=0.75), streak.inputs["Factor"])
    nt.links.new(br.outputs["Color"], streak.inputs["A"])
    streak.inputs["B"].default_value = hexlin("#3a3b37")
    nt.links.new(streak.outputs["Result"], p.inputs["Base Color"])
    nt.links.new(_maprange(nt, nz.outputs["Fac"], 0.62, 0.85, x=-350, y=-300), p.inputs["Roughness"])
    nt.links.new(_bump(nt, br.outputs["Fac"], 0.35, 0.01, x=-150, y=-450), p.inputs["Normal"])
    if caus:
        sep = _node(nt, "ShaderNodeSeparateXYZ", -1100, 900)
        tc = _node(nt, "ShaderNodeNewGeometry", -1300, 900)                 # world position: caustics fade with real depth
        nt.links.new(tc.outputs["Position"], sep.inputs[0])
        fade = _node(nt, "ShaderNodeMapRange", -900, 900)
        fade.inputs["From Min"].default_value = surface_z - 30.0
        fade.inputs["From Max"].default_value = surface_z
        fade.inputs["To Min"].default_value = 0.0
        fade.inputs["To Max"].default_value = caus
        nt.links.new(sep.outputs["Z"], fade.inputs["Value"])
        c = caustics(nt, fade.outputs["Result"], scale=0.22, x=-1300, y=1300)
        _set(p, "Emission Color", hexlin("#9fd6c8"))
        nt.links.new(c, p.inputs["Emission Strength"])
    return m


def sea_water_mat(name="sea_surface", tint="#0b2a2e"):
    """The sea surface seen from above or below: dark grey-green, glossy, waves as a bump (wave mesh does the swell)."""
    m, p = principled(name, tint, 0.0, 0.05)
    _set(p, "Specular IOR Level", 0.6)
    _set(p, "Transmission Weight", 0.0)
    nt = m.node_tree
    vec = _coords(nt, (1, 1, 1))
    nz = _noise(nt, vec, 0.8, 10.0, 0.62)
    nt.links.new(_bump(nt, nz.outputs["Fac"], 0.3, 0.25), p.inputs["Normal"])
    return m


WAVES = [(60.0, 0.9, 0.2, 0.0), (27.0, 0.35, 1.0, 1.3), (12.0, 0.12, -0.6, 2.6), (6.0, 0.05, 2.1, 0.4)]   # Barents swell


def wave_height(x, y, t):
    h = np.zeros_like(np.asarray(x, float))
    for Lw, A, d, ph in WAVES:
        k = 2 * math.pi / Lw
        w = math.sqrt(9.81 * k)
        h = h + A * np.sin(k * (np.asarray(x) * math.cos(d) + np.asarray(y) * math.sin(d)) - w * t + ph)
    return h


def ocean(name="ocean", size=900.0, n=160, z=0.0, center=(0.0, 0.0), mat=None):
    """Sea surface grid (vertices rewritten each frame by ocean_anim)."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=size / 2)
    for v in bm.verts:
        v.co.x += center[0]
        v.co.y += center[1]
        v.co.z = z
    ob = from_bm(name, bm, [mat or sea_water_mat()], smooth=True)
    co = np.zeros(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", co)
    base = co.reshape(-1, 3).copy()

    def anim(s, t):
        P = base.copy()
        P[:, 2] = z + wave_height(P[:, 0], P[:, 1], t)
        ob.data.vertices.foreach_set("co", P.ravel())
        ob.data.update()
    return ob, anim


def seabed_mat(name="seabed_clay", caus=0.0):
    """Barents Sea floor at ~108 m: soft grey-olive clay and silt, small pebbles and shell grit, rippled."""
    m, p = principled(name, "#5a5a4c", 0.0, 0.95)
    nt = m.node_tree
    vec = _coords(nt, (1, 1, 1))
    nz = _noise(nt, vec, 0.6, 10.0, 0.6, -500, 0)
    nz2 = _noise(nt, vec, 9.0, 4.0, 0.7, -500, -250)
    col = _node(nt, "ShaderNodeMix", -250, 150, data_type="RGBA")
    nt.links.new(nz.outputs["Fac"], col.inputs["Factor"])
    col.inputs["A"].default_value = hexlin("#4b4c41")
    col.inputs["B"].default_value = hexlin("#77756a")
    col2 = _node(nt, "ShaderNodeMix", -100, 150, data_type="RGBA")
    nt.links.new(_maprange(nt, nz2.outputs["Fac"], 0.0, 1.0, x=-250, y=-250, fa=0.62, fb=0.7), col2.inputs["Factor"])
    nt.links.new(col.outputs["Result"], col2.inputs["A"])
    col2.inputs["B"].default_value = hexlin("#a8a294")
    nt.links.new(col2.outputs["Result"], p.inputs["Base Color"])
    h = _math(nt, "ADD", nz.outputs["Fac"], _math(nt, "MULTIPLY", nz2.outputs["Fac"], 0.3, -300, -450), -150, -450)
    nt.links.new(_bump(nt, h, 0.5, 0.05, x=0, y=-450), p.inputs["Normal"])
    if caus:
        c = caustics(nt, caus, scale=0.8)
        _set(p, "Emission Color", hexlin("#7fb8a8"))
        nt.links.new(c, p.inputs["Emission Strength"])
    return m


def seabed(name="seabed", size=600.0, n=140, z=-108.0, center=(0.0, 0.0), mat=None, trench=None, seed=5):
    """Gently uneven sea floor at height z.  trench=(x0, x1, y, depth, width): a furrow ploughed by the bow."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=size / 2)
    rng = np.random.default_rng(seed)
    for v in bm.verts:
        x, y = v.co.x + center[0], v.co.y + center[1]
        v.co.x, v.co.y = x, y
        v.co.z = z + 0.6 * math.sin(x * 0.031 + 1.3) * math.cos(y * 0.027) + 0.25 * math.sin(x * 0.11 + y * 0.07) + rng.normal(0, 0.03)
    ob = from_bm(name, bm, [mat or seabed_mat()], smooth=True)
    return ob


def seabed_z(x, y, z=-108.0):
    return z + 0.6 * math.sin(x * 0.031 + 1.3) * math.cos(y * 0.027) + 0.25 * math.sin(x * 0.11 + y * 0.07)


def exposure(stops):
    bpy.context.scene.view_settings.exposure = float(stops)


def water_volume(world, density=0.02, color="#3a7f7a", absorb="#0b2f33", aniso=0.3, end=220.0):
    """Sea water as a world volume: green-blue scattering haze the sunlight shines through, absorbing with distance."""
    nt = world.node_tree
    out = [n for n in nt.nodes if n.type == "OUTPUT_WORLD"][0]
    pv = _node(nt, "ShaderNodeVolumePrincipled", 300, -300)
    pv.inputs["Color"].default_value = hexlin(color)
    pv.inputs["Density"].default_value = density
    pv.inputs["Anisotropy"].default_value = aniso
    pv.inputs["Absorption Color"].default_value = hexlin(absorb)
    nt.links.new(pv.outputs[0], out.inputs["Volume"])
    e = bpy.context.scene.eevee
    for k, v in (("volumetric_start", 0.2), ("volumetric_end", end), ("volumetric_tile_size", "16"),
                 ("volumetric_samples", 24), ("volumetric_sample_distribution", 0.9), ("use_volumetric_shadows", False),
                 ("volumetric_shadow_samples", 4), ("volumetric_light_clamp", 0.0)):
        try:
            setattr(e, k, v)
        except Exception:
            pass
    return pv


MIST = {
    "under": {"start": 6.0, "depth": 260.0, "color": "#1f4d4a", "max": 0.88, "falloff": "LINEAR"},
    "deep": {"start": 6.0, "depth": 170.0, "color": "#071d1e", "max": 0.92, "falloff": "LINEAR"},
    "void": {"start": 30.0, "depth": 320.0, "color": "#0c2a2b", "max": 0.8, "falloff": "LINEAR"},
    "surface": {"start": 150.0, "depth": 2200.0, "color": "#9aa6a8", "max": 0.85, "falloff": "LINEAR"},
    "room": None,
}


def env_under(depth=20.0, sun=1.0, fill=1.0, top="#4f8f88", bottom="#071a1b"):
    """Under the Barents Sea: grey-green water lit from above.  The water's haze is the compositor mist (MIST["under"]):
    a world volume in EEVEE would swallow the sunlight completely.  Light dims with depth (about 1/e per 30 m here)."""
    hide_studio()
    k = math.exp(-max(0.0, depth) / 30.0)
    w = world_grad(top, bottom, strength=0.4 + 0.8 * k)
    exposure(1.6)
    light("sea_sun", "SUN", (0, 0, 50), (0.25, 0.15, 0), (5.0 * k + 1.5) * sun, "#e2f4ec", size=6.0)
    light("sea_fill", "SUN", (0, 0, -50), (0.3, -0.6, 50), 0.6 * fill, "#4b8a86", size=30.0, shadow=False)
    light("sea_side", "SUN", (0, -50, 0), (0.2, 0, 0), 0.8 * fill, "#9ac8c0", size=30.0, shadow=False)
    return w


def env_seabed(fill=1.0):
    """108 m down: almost dark.  A faint cold glow from above, and floodlights from the camera side (the way an ROV
    sees a wreck); the haze is MIST["deep"]."""
    hide_studio()
    w = world_grad("#173b3c", "#010303", strength=0.2)
    exposure(1.4)
    light("deep_sky", "SUN", (0, 0, 50), (0.1, 0.05, 0), 0.6 * fill, "#9cc9c0", size=20.0)
    light("deep_side", "SUN", (0, -50, 10), (0.1, 0.05, 0), 0.9 * fill, "#cfe2dc", size=12.0, shadow=False)
    return w


def env_surface(sun=1.0):
    """Barents Sea on 12 August 2000: overcast arctic summer, low grey sky, flat cool light; haze is MIST["surface"]."""
    hide_studio()
    w = world_grad("#8e9ba0", "#2a3436", horizon="#b5bfc0", strength=1.0)
    light("sky_sun", "SUN", (0, 0, 50), (0.4, 0.6, 0), 2.6 * sun, "#e9eef0", size=25.0)
    return w


def marine_snow(name="marine_snow", n=2500, half=(14.0, 14.0, 9.0), ahead=12.0, seed=3, size=0.012, drift=(0.05, 0.02, -0.01),
                color="#c9d3c8"):
    """Suspended particles in the water around the camera (the real Barents Sea is full of them); they live in a box in
    front of the camera and wrap around, so any shot has them.  Returns (obj, post_camera fn)."""
    m = simple(name + "_mat", color, 0.0, 0.8, Emission_Color=hexlin("#9fc6c0"), Emission_Strength=0.05)
    _blend(m)
    ob, base = particle_mesh(name, n, m, size=size, kind="tet")
    rng = np.random.default_rng(seed)
    U = rng.random((n, 3))
    sz = np.exp(rng.normal(0, 0.5, n))
    hx = np.array(half) * 2

    def post(s, t):
        cam = bpy.context.scene.camera
        if cam is None:
            return
        M = cam.matrix_world
        c = np.array(M @ Vector((0, 0, -ahead)))
        lo = c - np.array(half)
        P = lo + np.mod(U * hx + np.array(drift) * t - lo, hx)
        set_particles(ob, base, P, sz)
    return ob, post


def bubbles_mat(name="bubble"):
    """Air bubbles in water: bright silver rims (total internal reflection), clear centre."""
    m, p = principled(name, "#ffffff", 0.0, 0.02)
    _set(p, "Transmission Weight", 0.0)
    nt = m.node_tree
    lw = _node(nt, "ShaderNodeLayerWeight", -400, 200)
    lw.inputs["Blend"].default_value = 0.35
    mix = _node(nt, "ShaderNodeMixShader", 200, 100)
    tr = _node(nt, "ShaderNodeBsdfTransparent", 0, 300)
    outn = [n_ for n_ in nt.nodes if n_.type == "OUTPUT_MATERIAL"][0]
    em = _node(nt, "ShaderNodeEmission", 0, -100)
    em.inputs["Color"].default_value = hexlin("#e8f6f4")
    em.inputs["Strength"].default_value = 0.6
    add = _node(nt, "ShaderNodeAddShader", 100, -50)
    nt.links.new(p.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(lw.outputs["Facing"], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(add.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], outn.inputs[0])
    _blend(m)
    return m


def bubble_stream(name, src, n, t_on, rate_r=(0.004, 0.02), rise=0.35, spread=0.15, seed=1, t_off=1e9, life=6.0, mat=None,
                  wobble=0.05):
    """Bubbles leaving the point(s) src from shot time t_on: each rises at its terminal speed (bigger = faster, 0.2-0.35 m/s
    for 2-20 mm bubbles), wobbling.  Returns (obj, fn(tl))."""
    rng = np.random.default_rng(seed)
    ob, base = particle_mesh(name, n, mat or bubbles_mat(name + "_m"), size=1.0, kind="ico")
    src = np.atleast_2d(np.asarray(src, float))
    r = np.exp(rng.uniform(math.log(rate_r[0]), math.log(rate_r[1]), n))
    birth = rng.random(n) * life
    which = rng.integers(0, len(src), n)
    jit = rng.normal(0, spread, (n, 3)) * np.array([1, 1, 0.2])
    vz = rise * (0.6 + 0.4 * np.sqrt(r / rate_r[1]))
    ph = rng.random(n) * 6.28

    def fn(tl):
        age = np.mod(tl - t_on - birth, life)
        alive = (tl - t_on - birth >= 0) & (tl - age < t_off) & (tl >= t_on)
        P = src[which] + jit + np.stack([wobble * np.sin(6 * age + ph), wobble * np.cos(5 * age + ph), vz * age], 1)
        set_particles(ob, base, P, np.where(alive, r, 0.0))
    return ob, fn


def oily_water(name="oily_water", tint="#1d2a26", alpha=0.75):
    """Cold sea water on an engine-room floor with a film of oil: dark, mirror-glossy, rainbow thin-film sheen in
    patches (oil 0.2-1 um thick), slightly murky.  Blended."""
    m, p = principled(name, tint, 0.0, 0.03)
    _set(p, "Specular IOR Level", 0.7)
    _set(p, "Alpha", alpha)
    _set(p, "Coat Weight", 0.6)
    _set(p, "Coat Roughness", 0.02)
    nt = m.node_tree
    vec = _coords(nt, (1, 1, 1))
    nz = _noise(nt, vec, 1.6, 6.0, 0.6, -700, 200)
    # thin film: hue rotates with the film thickness (noise)
    hue = _node(nt, "ShaderNodeHueSaturation", -250, 300)
    hue.inputs["Color"].default_value = hexlin("#8a5a8f")
    hue.inputs["Saturation"].default_value = 0.6
    nt.links.new(nz.outputs["Fac"], hue.inputs["Hue"])
    msk = _maprange(nt, nz.outputs["Fac"], 0.0, 0.16, x=-450, y=100, fa=0.45, fb=0.62)
    _set(p, "Coat Tint", (1, 1, 1, 1))
    mix = _node(nt, "ShaderNodeMix", -100, 300, data_type="RGBA")
    nt.links.new(msk, mix.inputs["Factor"])
    mix.inputs["A"].default_value = hexlin(tint)
    nt.links.new(hue.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], p.inputs["Base Color"])
    nz2 = _noise(nt, vec, 6.0, 3.0, 0.5, -700, -250)
    nt.links.new(_bump(nt, nz2.outputs["Fac"], 0.08, 0.01), p.inputs["Normal"])
    _blend(m)
    return m


def bronze(name="bronze", hexcol="#9a6b3c", rough=0.32):
    return metal(name, hexcol, rough, 0.08, 6.0, bump=0.02)


def brass(name="brass", hexcol="#b8913f", rough=0.26):
    return metal(name, hexcol, rough, 0.06, 8.0)


def copper(name="copper", hexcol="#b8683f", rough=0.28):
    return metal(name, hexcol, rough, 0.08, 7.0, bump=0.03)


def weld_bead(name, center, r, axis="X", mat=None, n=96, h=0.006, w=0.012, ripple=True):
    """A circumferential weld seam round a cylinder (axis X): a raised bead with ripples - the torpedo tank's joint."""
    bm = bmesh.new()
    nr = 6
    rows = []
    for i in range(n):
        a = 2 * math.pi * i / n
        rip = 1.0 + (0.25 * math.sin(a * 60) if ripple else 0.0)
        row = []
        for j in range(nr):
            u = j / (nr - 1) - 0.5
            dr = h * rip * math.cos(u * math.pi) ** 0.7 if abs(u) < 0.5 else 0.0
            x = center[0] + u * w
            rr = r + max(0.0, dr) - 0.0005
            row.append(bm.verts.new((x, center[1] + rr * math.cos(a), center[2] + rr * math.sin(a))))
        rows.append(row)
    for i in range(n):
        for j in range(nr - 1):
            a_, b_ = rows[i], rows[(i + 1) % n]
            bm.faces.new((a_[j], a_[j + 1], b_[j + 1], b_[j]))
    return from_bm(name, bm, [mat], smooth=True)
