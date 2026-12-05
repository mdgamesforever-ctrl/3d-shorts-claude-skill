"""Shared Blender helpers for the airbag hero: real-looking procedural materials and mesh builders (runs inside Blender)."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix

_M = {}
COLL = None


def hexl(h, gain=1.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (c[0] * gain, c[1] * gain, c[2] * gain, 1.0)


# ====================================================================== node helpers
def N(nt, typ, **kw):
    n = nt.nodes.new(typ)
    for k, v in kw.items():
        if hasattr(n, k) and not k.startswith("in_"):
            setattr(n, k, v)
    for k, v in kw.items():
        if k.startswith("in_"):
            name = k[3:].replace("_", " ")
            if name in n.inputs:
                n.inputs[name].default_value = v
    return n


def L(nt, a, b):
    nt.links.new(a, b)


def inp(node, *names):
    for nm in names:
        if nm in node.inputs:
            return node.inputs[nm]
    raise KeyError(names)


def setin(node, names, v):
    for nm in (names if isinstance(names, (list, tuple)) else [names]):
        if nm in node.inputs:
            try:
                node.inputs[nm].default_value = v
                return
            except Exception:
                pass


def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def mix_rgb(nt, fac, a, b):
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    ins = [i for i in mx.inputs if i.enabled]
    # enabled inputs: Factor, A, B
    f_in = next(i for i in ins if i.name == "Factor")
    a_in = [i for i in ins if i.name == "A"][0]
    b_in = [i for i in ins if i.name == "B"][0]
    if isinstance(fac, (float, int)):
        f_in.default_value = fac
    else:
        L(nt, fac, f_in)
    for sock, v in ((a_in, a), (b_in, b)):
        if isinstance(v, tuple):
            sock.default_value = v
        else:
            L(nt, v, sock)
    return next(o for o in mx.outputs if o.enabled and o.name == "Result")


def coords(nt, kind="Object", scale=(1, 1, 1), uv_map=None):
    if uv_map:
        tc = N(nt, "ShaderNodeUVMap")
        tc.uv_map = uv_map
        out = tc.outputs["UV"]
    else:
        tc = N(nt, "ShaderNodeTexCoord")
        out = tc.outputs[kind]
    if scale != (1, 1, 1):
        mp = N(nt, "ShaderNodeMapping")
        mp.inputs["Scale"].default_value = scale
        L(nt, out, mp.inputs["Vector"])
        out = mp.outputs["Vector"]
    return out


def noise(nt, vec, scale=10.0, detail=4.0, rough=0.5, dims="3D"):
    n = N(nt, "ShaderNodeTexNoise")
    n.noise_dimensions = dims
    setin(n, "Scale", scale)
    setin(n, "Detail", detail)
    setin(n, "Roughness", rough)
    L(nt, vec, n.inputs["Vector"])
    return n


def maprange(nt, val, a, b, c, d, clamp=True):
    m = N(nt, "ShaderNodeMapRange")
    m.clamp = clamp
    m.inputs["From Min"].default_value = a
    m.inputs["From Max"].default_value = b
    m.inputs["To Min"].default_value = c
    m.inputs["To Max"].default_value = d
    L(nt, val, m.inputs["Value"])
    return m.outputs["Result"]


def math_(nt, op, a, b=None):
    m = N(nt, "ShaderNodeMath")
    m.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (float, int)):
            m.inputs[i].default_value = v
        else:
            L(nt, v, m.inputs[i])
    return m.outputs[0]


def bump(nt, height, strength=0.1, distance=0.01, normal=None):
    b = N(nt, "ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = distance
    L(nt, height, b.inputs["Height"])
    if normal is not None:
        L(nt, normal, b.inputs["Normal"])
    return b.outputs["Normal"]


# ====================================================================== materials
def base_mat(name, col="#808080", metal=0.0, rough=0.5, spec=0.5, coat=0.0, coat_rough=0.05, transmission=0.0, ior=1.45,
             alpha=1.0, emission=None, estr=0.0, sheen=0.0, sss=0.0, aniso=0.0):
    if name in _M:
        return _M[name], False
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    try:
        m.surface_render_method = "BLENDED" if alpha < 1 else "DITHERED"
    except Exception:
        pass
    p = bsdf(m)
    setin(p, "Base Color", hexl(col) if isinstance(col, str) else col)
    setin(p, "Metallic", metal)
    setin(p, "Roughness", rough)
    setin(p, ["Specular IOR Level", "Specular"], spec)
    setin(p, ["Coat Weight", "Clearcoat"], coat)
    setin(p, ["Coat Roughness"], coat_rough)
    setin(p, ["Transmission Weight", "Transmission"], transmission)
    setin(p, "IOR", ior)
    setin(p, "Alpha", alpha)
    setin(p, ["Sheen Weight", "Sheen"], sheen)
    setin(p, ["Subsurface Weight", "Subsurface"], sss)
    setin(p, "Anisotropic", aniso)
    if emission:
        setin(p, ["Emission Color", "Emission"], hexl(emission))
        setin(p, "Emission Strength", estr)
    _M[name] = m
    return m, True


def mat_leather(name="leather", col="#1b1a19"):
    """Steering-wheel leather: pebbled grain (voronoi cells + noise), slightly glossy cell tops, matte creases."""
    m, new = base_mat(name, col, 0.0, 0.48, spec=0.45, sheen=0.25)
    if not new:
        return m
    nt = m.node_tree
    p = bsdf(m)
    v = coords(nt, "Object", (1, 1, 1))
    vo = N(nt, "ShaderNodeTexVoronoi")
    vo.feature = "DISTANCE_TO_EDGE"
    setin(vo, "Scale", 95.0)
    L(nt, v, vo.inputs["Vector"])
    nz = noise(nt, v, 220.0, 3.0, 0.6)
    edge = maprange(nt, vo.outputs["Distance"], 0.0, 0.12, 0.0, 1.0)
    h = math_(nt, "ADD", edge, math_(nt, "MULTIPLY", nz.outputs["Fac"], 0.35))
    L(nt, bump(nt, h, 0.35, 0.004), p.inputs["Normal"])
    L(nt, maprange(nt, edge, 0.0, 1.0, 0.62, 0.42), p.inputs["Roughness"])
    L(nt, mix_rgb(nt, maprange(nt, nz.outputs["Fac"], 0.3, 0.7, 0.0, 1.0), hexl(col, 0.85), hexl(col, 1.12)), p.inputs["Base Color"])
    return m


def mat_softtouch(name="softtouch", col="#232425", rough=0.62, grain_scale=160.0):
    """Moulded soft-touch TPO / TPE (airbag cover, spokes): fine stipple texture, satin sheen."""
    m, new = base_mat(name, col, 0.0, rough, spec=0.4, sheen=0.1)
    if not new:
        return m
    nt = m.node_tree
    p = bsdf(m)
    v = coords(nt, "Object")
    nz = noise(nt, v, grain_scale, 6.0, 0.7)
    L(nt, bump(nt, nz.outputs["Fac"], 0.12, 0.002), p.inputs["Normal"])
    L(nt, maprange(nt, nz.outputs["Fac"], 0.3, 0.7, rough - 0.06, rough + 0.06), p.inputs["Roughness"])
    return m


def mat_brushed(name="brushed", col="#b9bec2", rough=0.28, axis_scale=(1.0, 220.0, 220.0), aniso=0.6):
    """Brushed metal: fine streaks along the object's X (stretch the mapping to choose the brushing direction)."""
    m, new = base_mat(name, col, 1.0, rough, aniso=aniso)
    if not new:
        return m
    nt = m.node_tree
    p = bsdf(m)
    v = coords(nt, "Object", axis_scale)
    nz = noise(nt, v, 1.0, 8.0, 0.65)
    L(nt, maprange(nt, nz.outputs["Fac"], 0.3, 0.7, max(0.05, rough - 0.08), rough + 0.08), p.inputs["Roughness"])
    L(nt, bump(nt, nz.outputs["Fac"], 0.05, 0.001), p.inputs["Normal"])
    L(nt, mix_rgb(nt, maprange(nt, nz.outputs["Fac"], 0.35, 0.65, 0.0, 1.0), hexl(col, 0.9), hexl(col, 1.08)), p.inputs["Base Color"])
    return m


def mat_metal(name, col="#a8adb1", rough=0.35, grain=0.05, scale=60.0, spangle=False):
    """Plain / bead-blasted / galvanised steel: mottled roughness (spangle = zinc crystal pattern)."""
    m, new = base_mat(name, col, 1.0, rough)
    if not new:
        return m
    nt = m.node_tree
    p = bsdf(m)
    v = coords(nt, "Object")
    nz = noise(nt, v, scale, 5.0, 0.6)
    fac = nz.outputs["Fac"]
    if spangle:
        vo = N(nt, "ShaderNodeTexVoronoi")
        setin(vo, "Scale", 14.0)
        L(nt, v, vo.inputs["Vector"])
        fac = math_(nt, "ADD", math_(nt, "MULTIPLY", vo.outputs["Distance"], 0.6), math_(nt, "MULTIPLY", fac, 0.4))
        L(nt, mix_rgb(nt, vo.outputs["Distance"], hexl(col, 0.82), hexl(col, 1.1)), p.inputs["Base Color"])
    L(nt, maprange(nt, fac, 0.2, 0.8, max(0.04, rough - grain), rough + grain), p.inputs["Roughness"])
    L(nt, bump(nt, nz.outputs["Fac"], 0.04, 0.001), p.inputs["Normal"])
    return m


def mat_rubber(name="rubber", col="#141516"):
    m, new = base_mat(name, col, 0.0, 0.78, spec=0.3)
    if not new:
        return m
    nt = m.node_tree
    p = bsdf(m)
    nz = noise(nt, coords(nt, "Object"), 120.0, 4.0, 0.6)
    L(nt, bump(nt, nz.outputs["Fac"], 0.1, 0.002), p.inputs["Normal"])
    return m


def mat_plastic(name, col, rough=0.45, spec=0.5, grain=40.0):
    m, new = base_mat(name, col, 0.0, rough, spec=spec)
    if not new:
        return m
    nt = m.node_tree
    p = bsdf(m)
    nz = noise(nt, coords(nt, "Object"), grain, 4.0, 0.6)
    L(nt, maprange(nt, nz.outputs["Fac"], 0.3, 0.7, rough - 0.05, rough + 0.05), p.inputs["Roughness"])
    return m


def mat_nylon(name="nylon", col="#ecebe6", weave=180.0, uv="rest"):
    """Woven nylon 6,6 airbag fabric: plain weave (two crossed wave textures on the flat-panel UVs), silicone-coated
    satin sheen, slight translucency.  The 'seam' UV (u along the seam, v = distance from the sewn edge) draws the
    double-row stitching and the folded seam allowance; 'vent' (v = distance to a vent hole centre) draws the
    reinforcing patch with its stitched ring."""
    m, new = base_mat(name, col, 0.0, 0.5, spec=0.45, sheen=0.55, sss=0.0)
    if not new:
        return m
    nt = m.node_tree
    p = bsdf(m)
    setin(p, ["Transmission Weight", "Transmission"], 0.0)
    setin(p, ["Sheen Roughness"], 0.35)
    setin(p, ["Sheen Tint"], (1.0, 1.0, 1.0, 1.0))
    uvv = coords(nt, uv_map=uv)
    sep = N(nt, "ShaderNodeSeparateXYZ")
    L(nt, uvv, sep.inputs[0])
    # plain weave: warp threads along u, weft along v, alternating over/under (checker of the two)
    def wave(src, sc):
        w = N(nt, "ShaderNodeTexWave")
        w.wave_type = "BANDS"
        w.bands_direction = "X" if src == "u" else "Y"
        setin(w, "Scale", sc)
        setin(w, "Distortion", 0.6)
        setin(w, "Detail", 1.0)
        L(nt, uvv, w.inputs["Vector"])
        return w.outputs["Fac"]
    wu, wv = wave("u", weave), wave("v", weave)
    ck = N(nt, "ShaderNodeTexChecker")
    setin(ck, "Scale", weave * 0.5)
    setin(ck, "Color1", (1, 1, 1, 1))
    setin(ck, "Color2", (0, 0, 0, 1))
    L(nt, uvv, ck.inputs["Vector"])
    weavef = mix_rgb(nt, ck.outputs["Fac"], wu, wv)
    # seam: stitching rows and the slightly thicker seam allowance near the sewn edge
    sv = coords(nt, uv_map="seam")
    ss = N(nt, "ShaderNodeSeparateXYZ")
    L(nt, sv, ss.inputs[0])
    d = ss.outputs["Y"]
    band = maprange(nt, d, 0.0, 0.22, 1.0, 0.0)
    dash = math_(nt, "SINE", math_(nt, "MULTIPLY", ss.outputs["X"], 95.0))
    dash = maprange(nt, dash, -0.2, 0.6, 0.0, 1.0)
    row1 = maprange(nt, math_(nt, "ABSOLUTE", math_(nt, "SUBTRACT", d, 0.10)), 0.0, 0.012, 1.0, 0.0)
    row2 = maprange(nt, math_(nt, "ABSOLUTE", math_(nt, "SUBTRACT", d, 0.165)), 0.0, 0.012, 1.0, 0.0)
    stitch = math_(nt, "MULTIPLY", math_(nt, "MAXIMUM", row1, row2), dash)
    # vent patches (v of the 'vent' UV = distance to the nearest vent centre on the flat rear panel)
    vv = coords(nt, uv_map="vent")
    vs = N(nt, "ShaderNodeSeparateXYZ")
    L(nt, vv, vs.inputs[0])
    vd = vs.outputs["Y"]
    patch = maprange(nt, vd, 0.47, 0.50, 1.0, 0.0)
    vdash = maprange(nt, math_(nt, "SINE", math_(nt, "MULTIPLY", vs.outputs["X"], 140.0)), -0.2, 0.6, 0.0, 1.0)
    vrow = math_(nt, "MULTIPLY", maprange(nt, math_(nt, "ABSOLUTE", math_(nt, "SUBTRACT", vd, 0.41)), 0.0, 0.012, 1.0, 0.0), vdash)
    stitch = math_(nt, "MAXIMUM", stitch, vrow)
    h = math_(nt, "ADD", math_(nt, "MULTIPLY", weavef, 0.6), math_(nt, "MULTIPLY", stitch, 1.6))
    h = math_(nt, "ADD", h, math_(nt, "MULTIPLY", math_(nt, "MAXIMUM", band, patch), 0.5))
    h = math_(nt, "SUBTRACT", h, math_(nt, "MULTIPLY", maprange(nt, vd, 0.24, 0.28, 1.0, 0.0), 1.5))
    L(nt, bump(nt, h, 0.22, 0.003), p.inputs["Normal"])
    c0 = mix_rgb(nt, weavef, hexl(col, 0.93), hexl(col, 1.0))
    c1 = mix_rgb(nt, math_(nt, "MULTIPLY", math_(nt, "MAXIMUM", band, patch), 0.5), c0, hexl("#d8d5cc"))
    c2 = mix_rgb(nt, stitch, c1, hexl("#bdb7a6"))
    hole = maprange(nt, vd, 0.25, 0.265, 1.0, 0.0)             # the vent opening itself: you look into the shaded bag
    c3 = mix_rgb(nt, hole, c2, hexl("#3b3933"))
    L(nt, c3, p.inputs["Base Color"])
    L(nt, maprange(nt, vd, 0.25, 0.265, 0.95, 0.5), p.inputs["Roughness"])
    return m


def mat_wiremesh(name="wiremesh", col="#9da2a5"):
    """Knitted / wound steel wire mesh (inflator filter): crossed wire grooves, dark gaps, bright wire tops."""
    m, new = base_mat(name, col, 1.0, 0.32)
    if not new:
        return m
    nt = m.node_tree
    p = bsdf(m)
    v = coords(nt, "Object")
    w1 = N(nt, "ShaderNodeTexWave"); w1.wave_type = "BANDS"; w1.bands_direction = "DIAGONAL"; setin(w1, "Scale", 45.0)
    w2 = N(nt, "ShaderNodeTexWave"); w2.wave_type = "BANDS"; w2.bands_direction = "Y"; setin(w2, "Scale", 45.0)
    L(nt, v, w1.inputs["Vector"]); L(nt, v, w2.inputs["Vector"])
    h = math_(nt, "MAXIMUM", w1.outputs["Fac"], w2.outputs["Fac"])
    L(nt, bump(nt, h, 0.6, 0.006), p.inputs["Normal"])
    L(nt, mix_rgb(nt, maprange(nt, h, 0.2, 0.75, 0.0, 1.0), hexl("#262829"), hexl(col)), p.inputs["Base Color"])
    L(nt, maprange(nt, h, 0.2, 0.8, 0.7, 0.25), p.inputs["Roughness"])
    return m


def mat_carpaint(name="carpaint", col="#7a1414"):
    """Two-coat car paint: metallic flake base under a glossy clear coat."""
    m, new = base_mat(name, col, 0.55, 0.32, coat=1.0, coat_rough=0.03)
    if not new:
        return m
    nt = m.node_tree
    p = bsdf(m)
    nz = noise(nt, coords(nt, "Object"), 900.0, 1.0, 0.5)
    L(nt, maprange(nt, nz.outputs["Fac"], 0.3, 0.7, 0.22, 0.42), p.inputs["Roughness"])
    L(nt, mix_rgb(nt, maprange(nt, nz.outputs["Fac"], 0.35, 0.65, 0.0, 1.0), hexl(col, 0.85), hexl(col, 1.2)), p.inputs["Base Color"])
    return m


def mat_concrete(name="concrete", col="#8d8b86"):
    """Cast concrete barrier: large blotches, pores (voronoi), fine sand grain."""
    m, new = base_mat(name, col, 0.0, 0.85, spec=0.3)
    if not new:
        return m
    nt = m.node_tree
    p = bsdf(m)
    v = coords(nt, "Object")
    big = noise(nt, v, 2.0, 6.0, 0.6)
    fine = noise(nt, v, 90.0, 4.0, 0.7)
    vo = N(nt, "ShaderNodeTexVoronoi"); setin(vo, "Scale", 28.0); L(nt, v, vo.inputs["Vector"])
    pores = maprange(nt, vo.outputs["Distance"], 0.0, 0.06, 0.0, 1.0)
    L(nt, mix_rgb(nt, big.outputs["Fac"], hexl(col, 0.75), hexl(col, 1.15)), p.inputs["Base Color"])
    h = math_(nt, "ADD", math_(nt, "MULTIPLY", fine.outputs["Fac"], 0.5), math_(nt, "MULTIPLY", pores, 0.6))
    L(nt, bump(nt, h, 0.45, 0.01), p.inputs["Normal"])
    return m


def mat_glass(name="glass", col="#c8d6d8", rough=0.02, tint_dark=False):
    m, new = base_mat(name, col, 0.0, rough, spec=0.5, transmission=1.0, ior=1.52)
    return m


def mat_emit(name, col, strength=5.0):
    """Pure emission (glowing gas, hot filament, signal)."""
    if name in _M:
        return _M[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = N(nt, "ShaderNodeOutputMaterial")
    e = N(nt, "ShaderNodeEmission")
    e.inputs["Color"].default_value = hexl(col)
    e.inputs["Strength"].default_value = strength
    L(nt, e.outputs[0], o.inputs["Surface"])
    _M[name] = m
    return m


def mat_volume(name, col="#f2f0ea", density=1.0, anisotropy=0.3, noise_scale=3.0, w_driver=True, emission=None, estr=0.0):
    """Principled volume whose density is a 4D noise (W animated per frame by the hero: drifting, curling smoke/dust).
    Density is multiplied by the object's 'dens' custom property (fades the cloud in and out)."""
    if name in _M:
        return _M[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = N(nt, "ShaderNodeOutputMaterial")
    pv = N(nt, "ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = hexl(col)
    setin(pv, "Anisotropy", anisotropy)
    if emission:
        setin(pv, ["Emission Color"], hexl(emission))
        setin(pv, ["Emission Strength"], estr)
    tc = N(nt, "ShaderNodeTexCoord")
    nz = N(nt, "ShaderNodeTexNoise")
    nz.noise_dimensions = "4D"
    nz.name = "dust_noise"
    setin(nz, "Scale", noise_scale)
    setin(nz, "Detail", 6.0)
    setin(nz, "Roughness", 0.6)
    L(nt, tc.outputs["Object"], nz.inputs["Vector"])
    # radial falloff in object space (unit sphere) so the cloud has soft edges
    ln = N(nt, "ShaderNodeVectorMath"); ln.operation = "LENGTH"
    L(nt, tc.outputs["Object"], ln.inputs[0])
    fall = maprange(nt, ln.outputs["Value"], 0.35, 1.0, 1.0, 0.0)
    d = maprange(nt, nz.outputs["Fac"], 0.45, 0.75, 0.0, 1.0)
    d = math_(nt, "MULTIPLY", d, fall)
    at = N(nt, "ShaderNodeAttribute"); at.attribute_type = "OBJECT"; at.attribute_name = "dens"
    d = math_(nt, "MULTIPLY", d, at.outputs["Fac"])
    d = math_(nt, "MULTIPLY", d, density)
    L(nt, d, pv.inputs["Density"])
    L(nt, pv.outputs[0], o.inputs["Volume"])
    _M[name] = m
    return m


# ====================================================================== mesh helpers
def link(ob):
    (COLL or bpy.context.scene.collection).objects.link(ob)
    return ob


def bm_to_obj(bm, name, mats, smooth=True, angle=40.0):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        me.shade_smooth()
        try:
            me.set_sharp_from_angle(angle=math.radians(angle))
        except Exception:
            pass
    return link(bpy.data.objects.new(name, me))


def obj_from(name, verts, faces, mats, smooth=True, angle=40.0, recalc=True):
    bm = bmesh.new()
    vs = [bm.verts.new(tuple(v)) for v in verts]
    for f in faces:
        try:
            bm.faces.new([vs[i] for i in f])
        except ValueError:
            pass
    if not recalc:
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me); bm.free()
        for m in mats:
            me.materials.append(m)
        if smooth:
            me.shade_smooth()
        return link(bpy.data.objects.new(name, me))
    return bm_to_obj(bm, name, mats, smooth, angle)


def revolve_y(bm, prof, a0, a1, steps, cy=0.0, mats=None, cap_mat=None, base=0, cx=0.0, cz=0.0):
    """Revolve a closed profile [(r, y)] about the world Y axis (through (cx, *, cz)).  phi: x = r cos phi, z = r sin phi.
    The kept half of a cut (x <= 0) is phi in [pi/2, 3pi/2]; partial revolves get flat caps (section faces, cap_mat)."""
    full = abs((a1 - a0) - 2 * math.pi) < 1e-6
    n = steps if full else steps + 1
    rings = []
    for k in range(n):
        ph = a0 + (a1 - a0) * k / steps
        c, s = math.cos(ph), math.sin(ph)
        rings.append([bm.verts.new((cx + r * c, cy + y, cz + r * s)) for r, y in prof])
    m = len(prof)
    for k in range(steps):
        A, B = rings[k], rings[(k + 1) % n]
        for i in range(m):
            j = (i + 1) % m
            vs = [A[i], A[j], B[j], B[i]]
            if len({v.co.to_tuple(6) for v in vs}) < 3:
                continue
            try:
                f = bm.faces.new(vs)
                f.material_index = mats[i] if mats else base
            except ValueError:
                pass
    if not full:
        for ring in (rings[0], rings[-1]):
            try:
                f = bm.faces.new(ring)
                f.material_index = base if cap_mat is None else cap_mat
                f.smooth = False
            except ValueError:
                pass


def box_bm(bm, lo, hi, mat=0):
    r = bmesh.ops.create_cube(bm, size=1.0)
    for v in r["verts"]:
        v.co = Vector([l + (h - l) * (c + 0.5) for l, h, c in zip(lo, hi, v.co)])
    for f in {f for v in r["verts"] for f in v.link_faces}:
        f.material_index = mat
    return r


def cyl_bm(bm, p0, p1, r, seg=24, mat=0, r2=None):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    q = d.to_track_quat("Z", "Y")
    M = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
    ret = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=d.length, matrix=M)
    for f in {f for v in ret["verts"] for f in v.link_faces}:
        f.material_index = mat
    return ret


def sphere_bm(bm, c, r, seg=16, mat=0):
    ret = bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(6, seg // 2), radius=r, matrix=Matrix.Translation(c))
    for f in {f for v in ret["verts"] for f in v.link_faces}:
        f.material_index = mat
    return ret


def rounded_rect(hx, hz, r, n=6):
    pts = []
    for cx, cz, a0 in ((hx - r, hz - r, 0), (-hx + r, hz - r, 90), (-hx + r, -hz + r, 180), (hx - r, -hz + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def extrude_poly_y(bm, poly, y0, y1, mat_side=0, mat0=0, mat1=0):
    lo = [bm.verts.new((x, y0, z)) for x, z in poly]
    hi = [bm.verts.new((x, y1, z)) for x, z in poly]
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new([lo[i], lo[j], hi[j], hi[i]]); f.material_index = mat_side
    f = bm.faces.new(lo[::-1]); f.material_index = mat0; f.smooth = False
    f = bm.faces.new(hi); f.material_index = mat1; f.smooth = False


def apply_bool(ob, cutter, op="DIFFERENCE", solver="EXACT"):
    md = ob.modifiers.new("b", "BOOLEAN")
    md.operation = op
    md.solver = solver
    md.object = cutter
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    ob.modifiers.remove(md)
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)
    return ob


def cut_box(xmin=0.0, big=60.0, name="cutbox"):
    """A box occupying x >= xmin (the half the cutaway removes)."""
    bm = bmesh.new()
    box_bm(bm, (xmin, -big, -big), (xmin + 2 * big, big, big))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.hide_render = True
    ob.hide_viewport = True
    return ob


def slice_x(ob, cutter, cap_index=None):
    """Remove the x > 0 half of ob (exact boolean); flat-shade the new section faces, optionally give them cap_index."""
    apply_bool(ob, cutter)
    for p in ob.data.polygons:
        if abs(p.center.x) < 2e-4 and abs(p.normal.x) > 0.98:
            p.use_smooth = False
            if cap_index is not None:
                p.material_index = cap_index
    return ob
