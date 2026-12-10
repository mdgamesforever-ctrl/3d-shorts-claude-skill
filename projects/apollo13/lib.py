"""Apollo 13 long video - shared helpers for every set (runs inside Blender).

Materials are built to read as the real thing: brushed Inconel and aluminium, crinkled Kapton and Mylar foil, white
radiator paint, charred ablator, Teflon wire insulation that browns and cracks, copper, pale-blue liquid oxygen, glass,
rubber, cardboard, plastic film, cloth tape.  Mesh helpers build in world space (metres).  Environments replace the
engine's teal studio: deep space (black, hard sunlight, faint stars), a dark lab, a 1968 factory floor, a cabin, and the
Pacific under an overcast sky.  Particles (ice crystals, sparks, spray, debris) are single meshes whose vertices are
rewritten every frame from closed-form physics, so a frame is a pure function of time.
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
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


def _noise(nt, vec, scale, detail=4.0, rough=0.55, x=-500, y=0):
    nz = _node(nt, "ShaderNodeTexNoise", x, y)
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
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
    tr.inputs["Color"].default_value = hexlin(tint)
    gl = _node(nt, "ShaderNodeBsdfGlossy", 0, -100)
    gl.inputs["Roughness"].default_value = rough
    fr = _node(nt, "ShaderNodeFresnel", 0, 300)
    fr.inputs["IOR"].default_value = 1.5
    mx = _node(nt, "ShaderNodeMixShader", 300, 0)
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
    gl = [n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfGlossy"][0]
    fr = [n for n in nt.nodes if n.bl_idname == "ShaderNodeFresnel"][0]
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
    mx = [n for n in nt.nodes if n.bl_idname == "ShaderNodeMixShader"][0]
    tr = [n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfTransparent"][0]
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
    _blend(m, dithered=True)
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
    p = os.path.join(tempfile.gettempdir(), f"a13_{safe}_{key}.png")
    if not os.path.exists(p):
        py = os.path.abspath(os.path.join(HERE, "..", "..", ".venv", "bin", "python"))
        subprocess.run([py, os.path.join(HERE, "textures.py"), p, json.dumps(spec)], check=True)
    return p
