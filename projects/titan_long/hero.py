"""Titan long video - every 3D set in one hero module (runs inside Blender via engine/blender/shots.py).

build(set=..., **args) builds one set and returns the hero dict.  Units are metres, long axis = X, bow at +X.

Sets
  vessel    the pressure vessel alone in a dark documentary void: 127 mm carbon-fibre cylinder (ply groups with resin
            lines), two titanium interface rings (carbon bonded into a groove with epoxy), two titanium hemispherical
            domes, acrylic viewport in the forward dome; optional quarter / half cut, sensors inside, pressure arrows,
            delamination, collapse.
  sub       the whole submersible: vessel inside a white composite fairing, black tail with 4 ducted thrusters, landing
            skids, light bars.  env = deep (dark water, marine snow, its own lights) | lot (winter parking lot, trailer)
            | lab.  "cut": true opens the fairing to show the hull sitting in its cradle.
  surface   the open North Atlantic: moving swell, overcast sky, a generic support ship (no name, no logos).
  seafloor  sediment at depth, scattered debris (tail cone, a titanium ring, landing frame, carbon fragments).
  compare   a titanium sphere hull beside Titan's cylinder.
  car       a small car resting on a post the size of a thumbnail.
Physics rules kept: titanium never bends; carbon fails by delamination (white fracture lines between plies) and local
buckling; sizes are true scale except where a shot says otherwise in its card.
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE_BL = os.path.abspath(os.path.join(HERE, "..", "..", "engine", "blender"))
for p in (ENGINE_BL, os.path.join(ENGINE_BL, "props")):
    if p not in sys.path:
        sys.path.insert(0, p)
import kit as K
import studio as S

# ------------------------------------------------------------------ dimensions (metres)
R_IN, R_OUT = 0.710, 0.837          # 1.42 m bore, 127 mm carbon wall
CX = 1.246                           # carbon cylinder ends (inside the ring grooves)
RING_X0, RING_X1 = 1.08, 1.40        # titanium interface ring (forward; the aft one is mirrored)
DOME_RO, DOME_RI = 0.90, 0.80        # titanium dome outer / inner radius (centre at x = +-RING_X1)
VIEW_DEG = 14.0                      # acrylic viewport cone half-angle
N_GROUPS = 12                        # ply groups modelled as separate shells (each shows ~8 plies in its section)
GAUGES = [(x, a) for x in (0.55, -0.55) for a in (40, 130, 220, 310)]          # 8 strain gauges (x, angle deg)
ACOUSTIC = [(0.95, 85), (0.95, 265), (-0.95, 175), (-0.95, 355), (0.0, 20), (0.0, 200)]


def _argv():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    d = {}
    for i, k in enumerate(a):
        if k in ("--t0", "--seconds") and i + 1 < len(a):
            d[k[2:]] = float(a[i + 1])
    return d.get("t0", 0.0), d.get("seconds", 4.0)


T0, SECONDS = _argv()


# ------------------------------------------------------------------ material helpers
def _nt(m):
    return m.node_tree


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


def principled(name, hexcol, metal=0.0, rough=0.5, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    _set(p, "Base Color", S.hexlin(hexcol))
    _set(p, "Metallic", metal)
    _set(p, "Roughness", rough)
    for k, v in kw.items():
        _set(p, k.replace("_", " "), v)
    return m, p


def mat_titanium(name="titanium"):
    """Brushed titanium: warm grey metal, circumferential brushing (anisotropy about X) and fine streaks in roughness."""
    m, p = principled(name, "#8f8a83", 1.0, 0.26)
    nt = _nt(m)
    _set(p, "Anisotropic", 0.55)
    tg = _node(nt, "ShaderNodeTangent", -600, -300, direction_type="RADIAL", axis="X")
    nt.links.new(tg.outputs[0], p.inputs["Tangent"])
    tc = _node(nt, "ShaderNodeTexCoord", -900, 0)
    mp = _node(nt, "ShaderNodeMapping", -750, 0)
    mp.inputs["Scale"].default_value = (2.0, 260.0, 260.0)
    nt.links.new(tc.outputs["Object"], mp.inputs[0])
    nz = _node(nt, "ShaderNodeTexNoise", -550, 0)
    nz.inputs["Scale"].default_value = 6.0
    nz.inputs["Detail"].default_value = 6.0
    nt.links.new(mp.outputs[0], nz.inputs[0])
    mr = _node(nt, "ShaderNodeMapRange", -300, 0)
    mr.inputs["To Min"].default_value = 0.2
    mr.inputs["To Max"].default_value = 0.34
    nt.links.new(nz.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], p.inputs["Roughness"])
    return m


def mat_carbon_skin(name="carbon_skin"):
    """Outer / inner surface of the filament-wound laminate: near-black, glossy resin coat, visible fibre tows (a twill
    of two stripe directions in cylindrical coordinates) that change the sheen tow by tow."""
    m, p = principled(name, "#121416", 0.0, 0.32)
    _set(p, "Coat Weight", 0.8)
    _set(p, "Coat Roughness", 0.06)
    nt = _nt(m)
    tc = _node(nt, "ShaderNodeTexCoord", -1300, 0)
    sep = _node(nt, "ShaderNodeSeparateXYZ", -1120, 0)
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    at = _node(nt, "ShaderNodeMath", -940, -120, operation="ARCTAN2")
    nt.links.new(sep.outputs["Z"], at.inputs[0])
    nt.links.new(sep.outputs["Y"], at.inputs[1])
    u = _node(nt, "ShaderNodeMath", -760, 120, operation="MULTIPLY")
    u.inputs[1].default_value = 55.0
    nt.links.new(sep.outputs["X"], u.inputs[0])
    v = _node(nt, "ShaderNodeMath", -760, -120, operation="MULTIPLY")
    v.inputs[1].default_value = 46.0
    nt.links.new(at.outputs[0], v.inputs[0])
    cmb = _node(nt, "ShaderNodeCombineXYZ", -600, 0)
    nt.links.new(u.outputs[0], cmb.inputs[0])
    nt.links.new(v.outputs[0], cmb.inputs[1])
    ck = _node(nt, "ShaderNodeTexChecker", -420, 0)
    ck.inputs["Scale"].default_value = 1.0
    ck.inputs["Color1"].default_value = (1, 1, 1, 1)
    ck.inputs["Color2"].default_value = (0, 0, 0, 1)
    nt.links.new(cmb.outputs[0], ck.inputs["Vector"])
    w1 = _node(nt, "ShaderNodeTexWave", -420, -250, wave_type="BANDS", bands_direction="X")
    w1.inputs["Scale"].default_value = 6.0
    nt.links.new(cmb.outputs[0], w1.inputs["Vector"])
    rr = _node(nt, "ShaderNodeMapRange", -200, 0)
    rr.inputs["To Min"].default_value = 0.22
    rr.inputs["To Max"].default_value = 0.42
    nt.links.new(ck.outputs["Fac"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], p.inputs["Roughness"])
    col = _node(nt, "ShaderNodeMix", -200, 250, data_type="RGBA")
    col.inputs["A"].default_value = S.hexlin("#0f1113")
    col.inputs["B"].default_value = S.hexlin("#1e2124")
    nt.links.new(ck.outputs["Fac"], col.inputs["Factor"])
    nt.links.new(col.outputs["Result"], p.inputs["Base Color"])
    bp = _node(nt, "ShaderNodeBump", -150, -300)
    bp.inputs["Strength"].default_value = 0.18
    bp.inputs["Distance"].default_value = 0.002
    nt.links.new(w1.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


def mat_carbon_section(name, r0, r1, delam=None):
    """Cut face of one ply group (r0..r1): fine ply lines (alternate hoop / axial plies give two greys), thin amber
    resin lines between plies, satin sheen.  delam = {"r": boundary radius, "x": (x0, x1), "amount": 0..1}: stress-
    whitened resin (white fracture lines) along that boundary inside the x range - how real CFRP delamination looks."""
    m, p = principled(name, "#26292c", 0.0, 0.45)
    nt = _nt(m)
    tc = _node(nt, "ShaderNodeTexCoord", -1500, 0)
    sep = _node(nt, "ShaderNodeSeparateXYZ", -1320, 0)
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    yy = _node(nt, "ShaderNodeMath", -1140, 100, operation="MULTIPLY")
    zz = _node(nt, "ShaderNodeMath", -1140, -100, operation="MULTIPLY")
    nt.links.new(sep.outputs["Y"], yy.inputs[0]); nt.links.new(sep.outputs["Y"], yy.inputs[1])
    nt.links.new(sep.outputs["Z"], zz.inputs[0]); nt.links.new(sep.outputs["Z"], zz.inputs[1])
    ad = _node(nt, "ShaderNodeMath", -980, 0, operation="ADD")
    nt.links.new(yy.outputs[0], ad.inputs[0]); nt.links.new(zz.outputs[0], ad.inputs[1])
    rr = _node(nt, "ShaderNodeMath", -820, 0, operation="SQRT")
    nt.links.new(ad.outputs[0], rr.inputs[0])
    ply = _node(nt, "ShaderNodeMath", -660, 0, operation="MULTIPLY")
    ply.inputs[1].default_value = 1.0 / 0.0026                    # 2.6 mm per drawn ply (two real ~1.3 mm plies)
    nt.links.new(rr.outputs[0], ply.inputs[0])
    fr = _node(nt, "ShaderNodeMath", -500, 0, operation="FRACT")
    nt.links.new(ply.outputs[0], fr.inputs[0])
    alt = _node(nt, "ShaderNodeMath", -500, 200, operation="PINGPONG")
    alt.inputs[1].default_value = 1.0
    hp = _node(nt, "ShaderNodeMath", -660, 200, operation="MULTIPLY")
    hp.inputs[1].default_value = 0.5
    nt.links.new(ply.outputs[0], hp.inputs[0])
    nt.links.new(hp.outputs[0], alt.inputs[0])
    st = _node(nt, "ShaderNodeMath", -340, 200, operation="ROUND")
    nt.links.new(alt.outputs[0], st.inputs[0])
    res_line = _node(nt, "ShaderNodeMapRange", -340, 0, interpolation_type="SMOOTHSTEP")      # resin line near fract 0/1
    res_line.inputs["From Min"].default_value = 0.0
    res_line.inputs["From Max"].default_value = 0.16
    res_line.inputs["To Min"].default_value = 1.0
    res_line.inputs["To Max"].default_value = 0.0
    nt.links.new(fr.outputs[0], res_line.inputs["Value"])
    c_ply = _node(nt, "ShaderNodeMix", -160, 200, data_type="RGBA")
    c_ply.inputs["A"].default_value = S.hexlin("#202326")
    c_ply.inputs["B"].default_value = S.hexlin("#34383c")
    nt.links.new(st.outputs[0], c_ply.inputs["Factor"])
    c_res = _node(nt, "ShaderNodeMix", 20, 100, data_type="RGBA")
    c_res.inputs["B"].default_value = S.hexlin("#5a4726")
    nt.links.new(c_ply.outputs["Result"], c_res.inputs["A"])
    rl = _node(nt, "ShaderNodeMath", -160, 0, operation="MULTIPLY")
    rl.inputs[1].default_value = 0.8
    nt.links.new(res_line.outputs["Result"], rl.inputs[0])
    nt.links.new(rl.outputs[0], c_res.inputs["Factor"])
    out_col = c_res.outputs["Result"]
    if delam:
        rd, (dx0, dx1) = delam["r"], delam["x"]
        dist = _node(nt, "ShaderNodeMath", -820, -260, operation="SUBTRACT")
        dist.inputs[1].default_value = rd
        nt.links.new(rr.outputs[0], dist.inputs[0])
        adist = _node(nt, "ShaderNodeMath", -660, -260, operation="ABSOLUTE")
        nt.links.new(dist.outputs[0], adist.inputs[0])
        band = _node(nt, "ShaderNodeMapRange", -500, -260, interpolation_type="SMOOTHSTEP")
        band.name = "delam_band"
        band.inputs["From Min"].default_value = 0.0
        band.inputs["From Max"].default_value = 0.0045 * max(0.05, delam.get("amount", 1.0))
        band.inputs["To Min"].default_value = 1.0
        band.inputs["To Max"].default_value = 0.0
        nt.links.new(adist.outputs[0], band.inputs["Value"])
        # x window that grows with the amount (the crack runs along the ply boundary)
        xm = _node(nt, "ShaderNodeMath", -820, -460, operation="SUBTRACT")
        xm.inputs[1].default_value = (dx0 + dx1) / 2
        nt.links.new(sep.outputs["X"], xm.inputs[0])
        xa = _node(nt, "ShaderNodeMath", -660, -460, operation="ABSOLUTE")
        nt.links.new(xm.outputs[0], xa.inputs[0])
        xw = _node(nt, "ShaderNodeMapRange", -500, -460, interpolation_type="SMOOTHSTEP")
        xw.name = "delam_len"
        half = (dx1 - dx0) / 2 * max(0.0, delam.get("amount", 1.0))
        xw.inputs["From Min"].default_value = max(0.0, half - 0.03)
        xw.inputs["From Max"].default_value = half + 1e-4
        xw.inputs["To Min"].default_value = 1.0
        xw.inputs["To Max"].default_value = 0.0
        nt.links.new(xa.outputs[0], xw.inputs["Value"])
        # broken, feathery edge: noise breaks the line into fibrous white streaks
        nz = _node(nt, "ShaderNodeTexNoise", -660, -650)
        nz.inputs["Scale"].default_value = 90.0
        nz.inputs["Detail"].default_value = 8.0
        nt.links.new(tc.outputs["Object"], nz.inputs[0])
        nzr = _node(nt, "ShaderNodeMapRange", -500, -650)
        nzr.inputs["From Min"].default_value = 0.3
        nzr.inputs["From Max"].default_value = 0.5
        nt.links.new(nz.outputs["Fac"], nzr.inputs["Value"])
        m1 = _node(nt, "ShaderNodeMath", -320, -300, operation="MULTIPLY")
        nt.links.new(band.outputs["Result"], m1.inputs[0]); nt.links.new(xw.outputs["Result"], m1.inputs[1])
        m2 = _node(nt, "ShaderNodeMath", -160, -300, operation="MULTIPLY")
        nt.links.new(m1.outputs[0], m2.inputs[0]); nt.links.new(nzr.outputs["Result"], m2.inputs[1])
        wh = _node(nt, "ShaderNodeMix", 200, -100, data_type="RGBA")
        wh.inputs["B"].default_value = S.hexlin("#f1f1ec")
        nt.links.new(out_col, wh.inputs["A"])
        nt.links.new(m2.outputs[0], wh.inputs["Factor"])
        core = _node(nt, "ShaderNodeMapRange", -320, -800, interpolation_type="SMOOTHSTEP")     # the open gap itself
        core.name = "delam_core"
        core.inputs["From Min"].default_value = 0.0005
        core.inputs["From Max"].default_value = 0.0011
        core.inputs["To Min"].default_value = 1.0
        core.inputs["To Max"].default_value = 0.0
        nt.links.new(adist.outputs[0], core.inputs["Value"])
        cm = _node(nt, "ShaderNodeMath", -160, -800, operation="MULTIPLY")
        nt.links.new(core.outputs["Result"], cm.inputs[0]); nt.links.new(xw.outputs["Result"], cm.inputs[1])
        gap = _node(nt, "ShaderNodeMix", 380, -100, data_type="RGBA")
        gap.inputs["B"].default_value = S.hexlin("#050505")
        nt.links.new(wh.outputs["Result"], gap.inputs["A"])
        nt.links.new(cm.outputs[0], gap.inputs["Factor"])
        out_col = gap.outputs["Result"]
        em = _node(nt, "ShaderNodeMath", 200, -300, operation="MULTIPLY")
        em.name = "delam_glow"
        em.inputs[1].default_value = float(delam.get("glow", 0.0))
        nt.links.new(m2.outputs[0], em.inputs[0])
        _set(p, "Emission Color", S.hexlin("#ffffff"))
        nt.links.new(em.outputs[0], p.inputs["Emission Strength"])
    nt.links.new(out_col, p.inputs["Base Color"])
    return m


def mat_simple(name, hexcol, metal=0.0, rough=0.5, **kw):
    return principled(name, hexcol, metal, rough, **kw)[0]


def mat_emit(name, hexcol, strength=4.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = _node(nt, "ShaderNodeOutputMaterial", 300, 0)
    e = _node(nt, "ShaderNodeEmission", 0, 0)
    e.inputs["Color"].default_value = S.hexlin(hexcol)
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


def mat_acrylic():
    m, p = principled("acrylic", "#eef6f6", 0.0, 0.02)
    _set(p, "Transmission Weight", 1.0)
    _set(p, "IOR", 1.49)
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        pass
    return m


def mat_white_composite(name="fairing", grime=0.25):
    """Painted white composite fairing: off-white, satin with orange-peel, panel seams every ~0.9 m along the body,
    faint grime gathered low (dirt collects where water drains)."""
    m, p = principled(name, "#d9d9d3", 0.0, 0.5)
    _set(p, "Coat Weight", 0.25)
    _set(p, "Coat Roughness", 0.3)
    nt = _nt(m)
    tc = _node(nt, "ShaderNodeTexCoord", -900, 0)
    sp = _node(nt, "ShaderNodeSeparateXYZ", -900, -500)
    nt.links.new(tc.outputs["Object"], sp.inputs[0])
    seam = _node(nt, "ShaderNodeMath", -700, -500, operation="PINGPONG")
    seam.inputs[1].default_value = 0.45
    nt.links.new(sp.outputs["X"], seam.inputs[0])
    seam2 = _node(nt, "ShaderNodeMapRange", -520, -500)
    seam2.inputs["From Min"].default_value = 0.0
    seam2.inputs["From Max"].default_value = 0.006
    nt.links.new(seam.outputs[0], seam2.inputs["Value"])
    op = _node(nt, "ShaderNodeTexNoise", -700, -750)
    op.inputs["Scale"].default_value = 160.0
    nt.links.new(tc.outputs["Object"], op.inputs[0])
    hm = _node(nt, "ShaderNodeMath", -340, -600, operation="ADD")
    nt.links.new(seam2.outputs["Result"], hm.inputs[0])
    sc_ = _node(nt, "ShaderNodeMath", -500, -750, operation="MULTIPLY")
    sc_.inputs[1].default_value = 0.08
    nt.links.new(op.outputs["Fac"], sc_.inputs[0])
    nt.links.new(sc_.outputs[0], hm.inputs[1])
    bpn = _node(nt, "ShaderNodeBump", -180, -600)
    bpn.inputs["Strength"].default_value = 0.35
    bpn.inputs["Distance"].default_value = 0.004
    nt.links.new(hm.outputs[0], bpn.inputs["Height"])
    nt.links.new(bpn.outputs["Normal"], p.inputs["Normal"])
    nz = _node(nt, "ShaderNodeTexNoise", -700, 0)
    nz.inputs["Scale"].default_value = 3.0
    nz.inputs["Detail"].default_value = 9.0
    nt.links.new(tc.outputs["Object"], nz.inputs[0])
    sep = _node(nt, "ShaderNodeSeparateXYZ", -700, -250)
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    low = _node(nt, "ShaderNodeMapRange", -500, -250)
    low.inputs["From Min"].default_value = 0.2
    low.inputs["From Max"].default_value = -1.1
    nt.links.new(sep.outputs["Z"], low.inputs["Value"])
    mul = _node(nt, "ShaderNodeMath", -320, -100, operation="MULTIPLY")
    nt.links.new(nz.outputs["Fac"], mul.inputs[0]); nt.links.new(low.outputs["Result"], mul.inputs[1])
    g = _node(nt, "ShaderNodeMath", -180, -100, operation="MULTIPLY")
    g.inputs[1].default_value = grime
    nt.links.new(mul.outputs[0], g.inputs[0])
    mx = _node(nt, "ShaderNodeMix", -50, 100, data_type="RGBA")
    mx.inputs["A"].default_value = S.hexlin("#d6d6cf")
    mx.inputs["B"].default_value = S.hexlin("#8d8778")
    nt.links.new(g.outputs[0], mx.inputs["Factor"])
    nt.links.new(mx.outputs["Result"], p.inputs["Base Color"])
    return m


# ------------------------------------------------------------------ geometry helpers
def _obj(name, bm, mats, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for mt in mats:
        me.materials.append(mt)
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def wall_shell(name, x0, x1, r0, r1, mats, a0=None, a1=None, nx=48, na=144):
    """A thick-walled cylinder segment about X between radii r0..r1 and x0..x1.  If a0/a1 (degrees) are given only the
    arc a0 -> a1 (counter-clockwise from +Y toward +Z) is built and the two cut faces are capped (material slot 1).
    mats = [surface, section]; slot 0 for the round surfaces and the x end faces."""
    full = a0 is None
    if full:
        a0, a1 = 0.0, 360.0
    na_ = max(8, int(na * (a1 - a0) / 360.0))
    bm = bmesh.new()
    ang = [math.radians(a0 + (a1 - a0) * j / na_) for j in range(na_ + (0 if full else 1))]
    xs = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
    V = {}
    for side, r in (("o", r1), ("i", r0)):
        for i, x in enumerate(xs):
            for j, t in enumerate(ang):
                V[side, i, j] = bm.verts.new((x, r * math.cos(t), r * math.sin(t)))
    nj = len(ang)
    jr = range(nj) if full else range(nj - 1)
    for i in range(nx):
        for j in jr:
            j2 = (j + 1) % nj
            bm.faces.new((V["o", i, j], V["o", i + 1, j], V["o", i + 1, j2], V["o", i, j2]))
            bm.faces.new((V["i", i, j2], V["i", i + 1, j2], V["i", i + 1, j], V["i", i, j]))
    for i, sgn in ((0, -1), (nx, 1)):
        for j in jr:
            j2 = (j + 1) % nj
            f = bm.faces.new((V["o", i, j], V["o", i, j2], V["i", i, j2], V["i", i, j]))
            if sgn < 0:
                f.normal_flip()
    if not full:
        for j in (0, nj - 1):
            for i in range(nx):
                f = bm.faces.new((V["o", i, j], V["i", i, j], V["i", i + 1, j], V["o", i + 1, j]))
                f.material_index = 1
                if j == 0:
                    f.normal_flip()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, bm, mats)


def lathe_arc(name, profile, mats, a0=None, a1=None, na=144, cap_mat=1):
    """Revolve a closed (x, r) profile about X; with a0/a1 (deg) only that arc, the two cut faces capped (slot cap_mat)."""
    full = a0 is None
    if full:
        a0, a1 = 0.0, 360.0
    na_ = max(8, int(na * (a1 - a0) / 360.0))
    bm = bmesh.new()
    ang = [math.radians(a0 + (a1 - a0) * j / na_) for j in range(na_ + (0 if full else 1))]
    n = len(profile)
    V = [[bm.verts.new((x, r * math.cos(t), r * math.sin(t))) for t in ang] for (x, r) in profile]
    nj = len(ang)
    jr = range(nj) if full else range(nj - 1)
    for k in range(n):
        k2 = (k + 1) % n
        for j in jr:
            j2 = (j + 1) % nj
            q = (V[k][j], V[k2][j], V[k2][j2], V[k][j2])
            if len({v.index for v in q}) == 4 or True:
                try:
                    bm.faces.new(q)
                except ValueError:
                    pass
    if not full:
        for j in (0, nj - 1):
            try:
                f = bm.faces.new([V[k][j] for k in range(n)])
                f.material_index = cap_mat
            except ValueError:
                pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, bm, mats)


def mirror_x(ob, name):
    me = ob.data.copy()
    me.transform(Matrix.Scale(-1, 4, (1, 0, 0)))
    me.flip_normals()
    o2 = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o2)
    return o2


def ring_profile():
    """Forward titanium interface ring (x, r), with the groove that the carbon end is bonded into."""
    return [(RING_X0, 0.690), (1.252, 0.690), (1.252, 0.640), (RING_X1, 0.640), (RING_X1, 0.900), (1.252, 0.900),
            (1.252, 0.880), (1.10, 0.880), (1.10, 0.8395), (1.2495, 0.8395), (1.2495, 0.7075), (RING_X0, 0.7075)]


def dome_profile(viewport):
    c = RING_X1
    th_end = VIEW_DEG if viewport else 0.0
    pts = []
    for k in range(25):
        th = math.radians(90 - (90 - th_end) * k / 24)
        pts.append((c + DOME_RO * math.cos(th), DOME_RO * math.sin(th)))
    for k in range(25):
        th = math.radians(th_end + (90 - th_end) * k / 24)
        pts.append((c + DOME_RI * math.cos(th), DOME_RI * math.sin(th)))
    pts = [(c - 0.0, 0.80)] + pts
    return [(c, 0.80), (c, 0.90)] + pts[2:-1]


def arrow_mesh(name, length=0.35, r=0.02, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=r, radius2=r, depth=length * 0.7,
                          matrix=Matrix.Translation((0, 0, length * 0.35 + length * 0.3)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=r * 2.6, radius2=0.0, depth=length * 0.3,
                          matrix=Matrix.Translation((0, 0, length * 0.15)) @ Matrix.Rotation(math.pi, 4, "X"))
    return bm


def pressure_arrows(name, points_normals, length=0.32, mat=None):
    """Inward-pointing arrows at points (p, n): tip touching the surface, shaft outward along n.  The object gets a
    "tips" array (one tip per vertex) so arrows can be scaled about their tips."""
    bm_all = bmesh.new()
    tips = []
    for p, n in points_normals:
        bm = arrow_mesh(name, length)
        n = Vector(n).normalized()
        rot = n.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bm.transform(Matrix.Translation(Vector(p) + n * 0.02) @ rot)
        tmp = bpy.data.meshes.new("tmp")
        bm.to_mesh(tmp)
        bm.free()
        bm_all.from_mesh(tmp)
        tips += [tuple(Vector(p) + n * 0.02)] * len(tmp.vertices)
        bpy.data.meshes.remove(tmp)
    ob = _obj(name, bm_all, [mat], smooth=False)
    ARROW_TIPS[ob.name] = np.array(tips, dtype=np.float32)
    return ob


ARROW_TIPS = {}


def arrow_anim(arr, g_from, g_to, pulse=0.0, curve="ramp"):
    """Animate arrows: scale g_from -> g_to over the shot about their tips (0 = hidden); pulse = breathing amount;
    curve "updown" goes g_from -> g_to -> g_from (a dive: deeper, more squeeze, back to normal)."""
    base = np.empty(len(arr.data.vertices) * 3, np.float32)
    arr.data.vertices.foreach_get("co", base)
    base = base.reshape(-1, 3)
    tips = ARROW_TIPS[arr.name]

    def f(s, t):
        e = math.sin(math.pi * s) if curve == "updown" else s * s * (3 - 2 * s)
        g = g_from + (g_to - g_from) * e
        if pulse:
            g *= 1.0 + pulse * math.sin(2 * math.pi * (t - T0) / 1.6)
        P = tips + (base - tips) * max(0.001, g)
        arr.data.vertices.foreach_set("co", P.ravel())
        arr.data.update()
        arr.hide_render = g <= 0.02
    return f


# ------------------------------------------------------------------ the pressure vessel
def build_vessel(cut=None, delam=0.0, delam_glow=0.0, sensors=True, interior=True, gauge_hot=(), ply_groups=N_GROUPS,
                 glue=True):
    """cut: None | "quarter" (a 90 deg wedge open toward -Y/+Z for a camera on the -Y side) | "half" (y < 0 removed).
    Returns {part: [objects]}, anchors."""
    parts, anchors = {}, {}
    # angles from +Y toward +Z; the gap faces a camera on the -Y side, a little raised (gap centre 160 deg)
    a0, a1 = {None: (None, None), "quarter": (205.0, 475.0), "half": (-90.0, 90.0), "slice": (220.0, 460.0),
              "top": (200.0, 520.0)}[cut]
    skin = mat_carbon_skin()
    ti = mat_titanium()
    ti_cut = mat_simple("titanium_cut", "#b3aea6", 1.0, 0.38)
    rd = R_IN + (R_OUT - R_IN) * (7 / 12)                   # the delaminating ply boundaries (between groups 6|7 and 3|4)
    rd2 = R_IN + (R_OUT - R_IN) * (4 / 12)
    dz = {"r": rd, "x": (-0.15, 0.75), "amount": max(0.0, delam), "glow": delam_glow} if delam > 0 else None
    shells = []
    for g in range(ply_groups):
        r0 = R_IN + (R_OUT - R_IN) * g / ply_groups
        r1 = R_IN + (R_OUT - R_IN) * (g + 1) / ply_groups
        dzg = None
        if dz and (abs(r1 - rd) < 0.006 or abs(r0 - rd) < 0.006):
            dzg = dz
        elif dz and (abs(r1 - rd2) < 0.006 or abs(r0 - rd2) < 0.006):
            dzg = dict(dz, r=rd2, x=(0.05, 0.55), amount=dz["amount"] * 0.8)
        sec = mat_carbon_section(f"carbon_sec{g}", r0, r1, dzg)
        shells.append(wall_shell(f"carbon{g}", -CX, CX, r0 + 0.00005, r1 - 0.00005, [skin, sec], a0, a1, nx=40, na=160))
    parts["carbon"] = shells
    anchors["carbon"] = (0.0, 0.0, R_OUT)
    ringf = lathe_arc("ring_fwd", ring_profile(), [ti, ti_cut], a0, a1)
    ringa = mirror_x(ringf, "ring_aft")
    parts["ring_fwd"], parts["ring_aft"] = [ringf], [ringa]
    anchors["joint_fwd"] = (1.17, 0.0, 0.86)
    anchors["joint_aft"] = (-1.17, 0.0, 0.86)
    if glue:
        epoxy = mat_simple("epoxy", "#7a6a45", 0.0, 0.55)
        g1 = lathe_arc("glue_fwd", [(1.10, 0.7075), (1.2495, 0.7075), (1.2495, 0.8395), (1.10, 0.8395), (1.10, 0.837),
                                     (1.2465, 0.837), (1.2465, 0.710), (1.10, 0.710)], [epoxy, epoxy], a0, a1)
        parts["glue"] = [g1, mirror_x(g1, "glue_aft")]
        anchors["glue"] = (1.18, 0.0, 0.838)
    domef = lathe_arc("dome_fwd", dome_profile(True), [ti, ti_cut], a0, a1)
    domea = mirror_x(lathe_arc("dome_aft_src", dome_profile(False), [ti, ti_cut], a0, a1), "dome_aft")
    bpy.data.objects.remove(bpy.data.objects["dome_aft_src"])
    parts["dome_fwd"], parts["dome_aft"] = [domef], [domea]
    th = math.radians(VIEW_DEG)
    c = RING_X1
    po = (c + DOME_RO * math.cos(th), DOME_RO * math.sin(th))
    pi_ = (c + DOME_RI * math.cos(th), DOME_RI * math.sin(th))
    win = lathe_arc("viewport", [(po[0] + 0.012, 0.0), (po[0] + 0.012, po[1] - 0.004), (pi_[0], pi_[1] - 0.004), (pi_[0], 0.0)],
                    [mat_acrylic(), mat_acrylic()], a0, a1)
    parts["viewport"] = [win]
    anchors["viewport"] = (po[0] + 0.012, 0.0, 0.0)
    anchors["dome_fwd"] = (c + 0.62, 0.0, 0.62)
    anchors["ring_fwd"] = (1.32, 0.0, 0.90)
    if sensors:
        gauge_backing = mat_simple("polyimide", "#c98a2c", 0.0, 0.35, Coat_Weight=0.6)
        foil = mat_simple("gauge_foil", "#c47b46", 1.0, 0.3)
        hot = mat_simple("gauge_hot", "#e8573f", 0.0, 0.35, Emission_Color=S.hexlin("#ff5a3c"), Emission_Strength=2.5)
        wire = mat_simple("wire", "#d9d6cf", 0.0, 0.45)
        steel = mat_simple("sensor_steel", "#b8bcbe", 1.0, 0.22)
        gl = []
        for k, (gx, ga) in enumerate(GAUGES):
            if a0 is not None and _in_gap(ga, a0, a1):          # this gauge's wall is cut away: so is the gauge
                continue
            t = math.radians(ga)
            n = Vector((0, math.cos(t), math.sin(t)))
            p = Vector((gx, 0, 0)) + n * (R_IN - 0.0015)
            b = K.box((0, 0, 0), (0.07, 0.04, 0.002), f"gauge{k}", hot if k in gauge_hot else gauge_backing)
            f = K.box((0, 0, 0.0016), (0.045, 0.024, 0.0008), f"gauge{k}_foil", foil)
            for o in (b, f):
                o.data.transform(Matrix.Translation(p) @ (-n).to_track_quat("Z", "X").to_matrix().to_4x4())
            gl += [b, f]
            anchors[f"gauge{k + 1}"] = tuple(p - n * 0.01)
            for dy in (-0.006, 0.006):
                q = Vector((0, -math.sin(t), math.cos(t))) * dy
                w = K.cylinder(p - n * 0.004 + q + Vector((-0.035, 0, 0)), p - n * 0.004 + q + Vector((-0.30, 0, 0)), 0.0025, f"gauge{k}_lead{dy}", wire)
                gl.append(w)
        parts["gauges"] = gl
        al = []
        for k, (sx, sa) in enumerate(ACOUSTIC):
            if a0 is not None and _in_gap(sa, a0, a1):
                continue
            t = math.radians(sa)
            n = Vector((0, math.cos(t), math.sin(t)))
            p = Vector((sx, 0, 0)) + n * R_IN
            body = K.cylinder(p, p - n * 0.05, 0.022, f"acoustic{k}", steel)
            cap = K.cylinder(p - n * 0.05, p - n * 0.07, 0.009, f"acoustic{k}_plug", steel)
            cab = K.cylinder(p - n * 0.06, p - n * 0.012 + Vector((-0.28, 0, 0)), 0.004, f"acoustic{k}_cable", mat_simple(f"cable{k}", "#1d1f21", 0, 0.6))
            al += [body, cap, cab]
            anchors[f"acoustic{k + 1}"] = tuple(p - n * 0.04)
        parts["acoustic"] = al
    if interior:
        deck = mat_simple("deck", "#3c4245", 0.3, 0.6)
        parts["deck"] = [K.box((0.0, 0.0, -0.50), (2.3, 1.0, 0.03), "deck", deck)]
    return parts, anchors


def _in_gap(ang, a0, a1, margin=4.0):
    """True when angle `ang` (deg) is not inside the remaining wall a0 -> a1 (with a few degrees to spare)."""
    return not (margin <= (ang - a0) % 360.0 <= (a1 - a0) - margin)


# ------------------------------------------------------------------ fairing, thrusters, skids (exterior)
def _superellipse_ring(bm, x, a, b, zc, n=64, p=3.2):
    vs = []
    for j in range(n):
        t = 2 * math.pi * j / n
        c, s = math.cos(t), math.sin(t)
        y = a * math.copysign(abs(c) ** (2 / p), c)
        z = zc + b * math.copysign(abs(s) ** (2 / p), s)
        vs.append(bm.verts.new((x, y, z)))
    return vs


FAIR = [(-3.30, 0.42, 0.42, 0.06), (-3.05, 0.70, 0.72, 0.04), (-2.65, 0.96, 0.98, 0.02), (-2.25, 1.05, 1.10, 0.02),
        (1.05, 1.05, 1.10, 0.02), (1.32, 1.02, 1.07, 0.02), (1.46, 0.97, 1.02, 0.02)]
NOSE_X = 1.46


def fair_abz(x):
    """Fairing cross-section (a, b, zc) at x - the same interpolation build_fairing lofts."""
    if x <= FAIR[0][0]:
        return FAIR[0][1:]
    for k in range(len(FAIR) - 1):
        xa, aa, ba, za = FAIR[k]
        xb, ab, bb, zb = FAIR[k + 1]
        if xa <= x <= xb:
            u = (x - xa) / (xb - xa)
            e = u if k == 3 else u * u * (3 - 2 * u)
            return aa + (ab - aa) * e, ba + (bb - ba) * e, za + (zb - za) * e
    return FAIR[-1][1:]


def fair_level(x, y, z, p=3.2):
    """Superellipse value: < 1 inside the fairing's outer skin, 1 on it."""
    a, b, zc = fair_abz(x)
    return (abs(y) / a) ** p + (abs(z - zc) / b) ** p


def skin_point(c, x_range, depth=0.005, nx=40, nt=720, p=3.2):
    """Nearest point of the fairing's outer skin to point c (searched over x_range), pushed `depth` into the skin along
    the line from c - a pylon from c to here meets the skin square-on (the line to the nearest point is the normal)."""
    c = Vector(c)
    best = None
    for i in range(nx + 1):
        x = x_range[0] + (x_range[1] - x_range[0]) * i / nx
        a, b, zc = fair_abz(x)
        for j in range(nt):
            t = 2 * math.pi * j / nt
            co, si = math.cos(t), math.sin(t)
            q = Vector((x, a * math.copysign(abs(co) ** (2 / p), co), zc + b * math.copysign(abs(si) ** (2 / p), si)))
            d = (q - c).length
            if best is None or d < best[0]:
                best = (d, q)
    q = best[1]
    return q + (q - c).normalized() * depth


def into_skin(p_out, p_in, depth=0.015, n=400):
    """Point on the segment p_out -> p_in that sits `depth` inside the fairing's outer skin (the skin is 3 cm thick:
    a strut or pylon ending here is anchored in it without poking through into the hull space)."""
    P0, P1 = Vector(p_out), Vector(p_in)
    for i in range(n + 1):
        q = P0.lerp(P1, i / n)
        if fair_level(q.x, q.y, q.z) <= 1.0:
            return q + (P1 - P0).normalized() * depth
    return P1


def build_fairing(mat_body, mat_tail, cut=False):
    bm = bmesh.new()
    rings = []
    xs = []
    for k in range(len(FAIR) - 1):                  # subdivide the stations
        xa, aa, ba, za = FAIR[k]
        xb, ab, bb, zb = FAIR[k + 1]
        m = max(2, int((xb - xa) / 0.12))
        for i in range(m):
            u = i / m
            e = u * u * (3 - 2 * u) if k < 3 or k > 3 else u
            xs.append((xa + (xb - xa) * u, aa + (ab - aa) * e, ba + (bb - ba) * e, za + (zb - za) * e))
    xs.append(FAIR[-1])
    for x, a, b, zc in xs:
        rings.append(_superellipse_ring(bm, x, a, b, zc))
    n = len(rings[0])
    for i in range(len(rings) - 1):
        for j in range(n):
            f = bm.faces.new((rings[i][j], rings[i][(j + 1) % n], rings[i + 1][(j + 1) % n], rings[i + 1][j]))
            f.material_index = 1 if xs[i][0] < -2.3 else 0
    f = bm.faces.new(rings[0][::-1])                 # tail end cap
    f.material_index = 1
    # front bulkhead: annulus from the last fairing ring to the titanium interface ring (the dome stands proud of it)
    hole = [bm.verts.new((NOSE_X, 0.915 * math.cos(2 * math.pi * j / n), 0.915 * math.sin(2 * math.pi * j / n))) for j in range(n)]
    for j in range(n):
        bm.faces.new((rings[-1][j], rings[-1][(j + 1) % n], hole[(j + 1) % n], hole[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _obj("fairing", bm, [mat_body, mat_tail])
    sol = ob.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.03
    sol.offset = -1
    if cut:
        S.cutaway([ob], open_side="-Y", tilt_deg=0, span_deg=180, fill_caps=False)
    return ob


def build_exterior(cut=False):
    parts, anchors = {}, {}
    body = mat_white_composite()
    tail = mat_simple("tail_black", "#1b1d1f", 0.0, 0.5)
    parts["fairing"] = [build_fairing(body, tail, cut)]
    anchors["fairing"] = (0.5, 0.0, 1.08)
    duct_m = mat_simple("duct", "#202325", 0.0, 0.45)
    prop_m = mat_simple("prop", "#3a3e40", 0.6, 0.35)
    th = []
    for k, (y, z) in enumerate(((0.88, 0.62), (-0.88, 0.62), (0.88, -0.58), (-0.88, -0.58))):
        d = K.tube(-3.35, -3.0, 0.23, 0.205, f"duct{k}", duct_m)
        hub = K.cylinder((-3.27, 0, 0), (-3.05, 0, 0), 0.045, f"hub{k}", prop_m)
        bl = K.blade_ring(4, -3.17, 0.04, 0.2, 0.07, 0.01, 35, f"blades{k}", prop_m)
        mt = K.cylinder((-3.05, 0, 0), (-2.85, 0, 0), 0.075, f"motor{k}", duct_m)
        for o in (d, hub, bl, mt):
            o.data.transform(Matrix.Translation((0, y, z)))
        end = skin_point((-2.95, y, z), (-3.0, -2.5))              # pylon square-on into the tail skin
        py = K.cylinder((-2.95, y, z), tuple(end), 0.05, f"pylon{k}", duct_m)
        th.append(K.join([d, hub, bl, mt, py], f"thruster{k}"))
    parts["thrusters"] = th
    anchors["thrusters"] = (-3.2, 0.88, 0.62)
    steel = mat_simple("skid_steel", "#5b6266", 0.85, 0.42)
    sk = []
    for y in (0.56, -0.56):                                # under the flatter part of the belly
        frame = [K.box((-0.2, y, -1.32), (4.9, 0.09, 0.12), f"skid{y}", steel)]
        for x in (-2.0, -0.6, 0.8, 1.3):                  # struts: from the skid's top up into the fairing's skin
            top = into_skin((x, y * 0.97, -1.26), (x, y * 0.97, 0.0), depth=0.006).z
            frame.append(K.box((x, y * 0.97, (top - 1.26) / 2), (0.08, 0.07, top + 1.26), f"strut{x}{y}", steel))
        sk.append(K.join(frame, f"skid_frame{y}"))
    parts["skids"] = sk
    lightm = mat_emit("lamp", "#fff4dc", 30.0)
    housing = mat_simple("lamp_housing", "#2a2d2f", 0.6, 0.4)
    lp = []
    for y in (0.86, -0.86):                                 # on the front bulkhead, clear of the titanium dome
        h = K.box((NOSE_X + 0.06, y, 0.62), (0.14, 0.22, 0.12), f"lampbox{y}", housing)
        e = K.box((NOSE_X + 0.135, y, 0.62), (0.01, 0.18, 0.08), f"lamp{y}", lightm)
        lp += [h, e]
    for y in (0.5, -0.5):                                   # grab rails along the top: rail + posts welded, posts in the skin
        rs = mat_simple("rail_steel", "#9aa1a4", 0.9, 0.35)
        grp = [K.cylinder((-1.8, y, 1.16), (0.9, y, 1.16), 0.02, f"rail{y}", rs)]
        for x in (-1.6, -0.4, 0.7):
            bot = into_skin((x, y, 1.16), (x, y, 0.0)).z
            grp.append(K.cylinder((x, y, bot), (x, y, 1.16), 0.015, f"railpost{x}{y}", rs))
        lp.append(K.join(grp, f"grab_rail{y}"))
    parts["lamps"] = lp
    anchors["lamps"] = (NOSE_X + 0.13, 0.86, 0.62)
    if cut:                                                 # the cut removes the -Y half: its outside parts go with it
        for k_ in ("thrusters", "skids", "lamps"):
            keep = []
            for o in parts[k_]:
                if max(v.co.y for v in o.data.vertices) < 0.0:
                    bpy.data.objects.remove(o)
                else:
                    keep.append(o)
            parts[k_] = keep
    return parts, anchors


def lab_stand(xs=(-0.75, 0.75), r=0.837, name="stand", floor=-1.09):
    """A shop stand: a steel saddle hugging the hull bottom at each x, two posts, a foot beam on the floor."""
    steel = mat_simple("stand_steel", "#4d5559", 0.85, 0.45)
    out = []
    for x in xs:                                            # saddle, posts and foot are welded: one object per stand
        grp = [lathe_arc(f"{name}_saddle{x}", [(x - 0.06, r + 0.002), (x + 0.06, r + 0.002), (x + 0.06, r + 0.08),
                                                 (x - 0.06, r + 0.08)], [steel, steel], 215.0, 325.0)]
        for y in (0.42, -0.42):
            zt = -math.sqrt(max(0.0, (r + 0.06) ** 2 - y * y))
            grp.append(K.box((x, y, (zt + floor + 0.06) / 2 + 0.01), (0.10, 0.10, zt - floor - 0.06 + 0.04), f"{name}_post{x}{y}", steel))
        grp.append(K.box((x, 0, floor + 0.03), (0.16, 1.25, 0.06), f"{name}_foot{x}", steel))
        out.append(K.join(grp, f"{name}{x}"))
    return out


def cradle():
    """The hull's cradle inside the fairing: at x = -0.75 and +0.75 a steel saddle hugs the hull bottom and stands on a
    cross beam whose underside rests on the fairing's inner floor (skin 3 cm).  One welded frame."""
    steel = mat_simple("cradle_steel", "#606a70", 0.85, 0.45)
    obs = []
    floor = fair_abz(0.0)[2] - fair_abz(0.0)[1] + 0.03          # fairing inner floor under the keel line
    for x in (-0.75, 0.75):
        sad = lathe_arc(f"saddle{x}", [(x - 0.06, R_OUT + 0.003), (x + 0.06, R_OUT + 0.003), (x + 0.06, 0.92), (x - 0.06, 0.92)],
                        [steel, steel], 215.0, 325.0)
        beam_top = -0.915
        beam = K.box((x, 0, (beam_top + floor) / 2), (0.12, 0.5, beam_top - floor), f"cradle_beam{x}", steel)
        obs.append(K.join([sad, beam], f"cradle{x}"))
    return obs


# ------------------------------------------------------------------ environments
def _hide_studio(keep_lights=False):
    coll = bpy.data.collections.get("Studio")
    if not coll:
        return
    for o in coll.objects:
        if o.type == "CAMERA":
            continue
        if o.type == "LIGHT" and keep_lights:
            continue
        o.hide_render = True


def _world_gradient(top, bottom, horizon=None, strength=1.0, env_strength=1.0):
    """World: a vertical gradient by view direction (what the camera sees and what lights the scene)."""
    w = bpy.data.worlds.new("titan_world")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = _node(nt, "ShaderNodeOutputWorld", 800, 0)
    tc = _node(nt, "ShaderNodeTexCoord", -800, 0)
    sep = _node(nt, "ShaderNodeSeparateXYZ", -600, 0)
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nrm = _node(nt, "ShaderNodeVectorMath", -600, -200, operation="NORMALIZE")
    nt.links.new(tc.outputs["Generated"], nrm.inputs[0])
    sz = _node(nt, "ShaderNodeSeparateXYZ", -420, -200)
    nt.links.new(nrm.outputs[0], sz.inputs[0])
    mr = _node(nt, "ShaderNodeMapRange", -250, -200)
    mr.inputs["From Min"].default_value = -1.0
    mr.inputs["From Max"].default_value = 1.0
    nt.links.new(sz.outputs["Z"], mr.inputs["Value"])
    ramp = _node(nt, "ShaderNodeValToRGB", -60, -200)
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = S.hexlin(bottom)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = S.hexlin(top)
    if horizon:                                           # a narrow band at the horizon: the sky above stays its own
        ramp.color_ramp.elements[0].position = 0.40       # colour and the sea reflects that, not the band
        ramp.color_ramp.elements[1].position = 0.60
        el = ramp.color_ramp.elements.new(0.5)
        el.color = S.hexlin(horizon)
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    bg = _node(nt, "ShaderNodeBackground", 300, 0)
    bg.inputs["Strength"].default_value = strength
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], out.inputs[0])
    bpy.context.scene.world = w
    return w


def _light(name, kind, loc, target, energy, color="#ffffff", size=1.0, spot_deg=50, blend=0.4):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = S.hexlin(color)[:3]
    if kind == "AREA":
        ld.size = size
    if kind == "SPOT":
        ld.spot_size = math.radians(spot_deg)
        ld.spot_blend = blend
        ld.shadow_soft_size = size
    if kind == "SUN":
        ld.angle = math.radians(size)
    lo = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(lo)
    lo.location = loc
    d = Vector(target) - Vector(loc)
    lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return lo


DEEP_MIST = {"color": "#062a38", "start": 3.0, "depth": 30.0, "max": 0.85}   # far fade into blue water (on top of the volume)


def _soft_particle_mat(name, hexcol, emit_hex, emit=0.0, alpha=0.9, edge=1.6):
    """Off-white flake: soft edges (alpha falls off toward the silhouette), rough, faintly translucent."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    _set(bsdf, "Base Color", S.hexlin(hexcol))
    _set(bsdf, "Roughness", 0.95)
    _set(bsdf, "Specular IOR Level", 0.2)
    _set(bsdf, "Emission Color", S.hexlin(emit_hex))
    _set(bsdf, "Emission Strength", emit)
    lw = _node(nt, "ShaderNodeLayerWeight", -500, -300)
    lw.inputs["Blend"].default_value = 0.5
    inv = _node(nt, "ShaderNodeMath", -300, -300, operation="SUBTRACT")
    inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    pw = _node(nt, "ShaderNodeMath", -150, -300, operation="POWER")
    pw.inputs[1].default_value = edge
    nt.links.new(inv.outputs[0], pw.inputs[0])
    mul = _node(nt, "ShaderNodeMath", 0, -300, operation="MULTIPLY")
    mul.inputs[1].default_value = alpha
    nt.links.new(pw.outputs[0], mul.inputs[0])
    nt.links.new(mul.outputs[0], bsdf.inputs["Alpha"])
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        m.blend_method = "BLEND"
    return m


def _hull_mask(kind):
    """kind -> f(P (n,3)) -> bool mask of points inside the hull's outer skin (particles there are hidden: the skin
    would cover them anyway, and a cutaway must not show snow inside the hull)."""
    xs = np.array([f[0] for f in FAIR])
    def domes(P, r):
        return (np.linalg.norm(P - np.array([RING_X1, 0, 0]), axis=1) < r) | (np.linalg.norm(P - np.array([-RING_X1, 0, 0]), axis=1) < r)
    if kind == "sub":
        def f(P):
            x = np.clip(P[:, 0], xs[0], xs[-1])
            a = np.interp(x, xs, [q[1] for q in FAIR]) * 0.97
            b = np.interp(x, xs, [q[2] for q in FAIR]) * 0.97
            zc = np.interp(x, xs, [q[3] for q in FAIR])
            lvl = (np.abs(P[:, 1]) / a) ** 3.2 + (np.abs(P[:, 2] - zc) / b) ** 3.2
            inside = (P[:, 0] > xs[0]) & (P[:, 0] < xs[-1]) & (lvl < 1.0)
            return inside | domes(P, DOME_RO * 0.98)
        return f
    if kind == "vessel":
        def f(P):
            cyl = (np.abs(P[:, 0]) < RING_X1) & (np.hypot(P[:, 1], P[:, 2]) < 0.88)
            return cyl | domes(P, DOME_RO * 0.98)
        return f
    return lambda P: np.zeros(len(P), bool)


def deep_snow(rise=0.0, hull=None, current=(-0.07, 0.02), sink=0.012, n_far=11000, half_far=(6.5, 6.5, 5.0), ahead_far=5.0):
    """Two layers: the water column the camera looks into, and small flakes close to the lens (soft, out of focus)."""
    streak = min(3.0, abs(rise) * 2.5)
    far, f1 = marine_snow(n=n_far, half=half_far, ahead=ahead_far, rise=rise, streak=streak, hull=hull, current=current, sink=sink)
    near, f2 = marine_snow(n=900, half=(1.6, 1.0, 1.4), ahead=1.6, size=0.0018, seed=7, rise=rise, streak=streak, hull=hull,
                           current=current, sink=sink, name="marine_snow_near")

    def place(s, t):
        f1(s, t)
        f2(s, t)
    return [far, near], place


def _cam_box(half, ahead):
    """Wrap box (lo, span) around the point `ahead` metres in front of the camera: all the particles live where the camera
    looks (they keep world positions and only wrap round inside the box, so a moving camera still sees them drift)."""
    cam = bpy.context.scene.camera
    if cam is None:
        c = np.zeros(3)
    else:
        mb = cam.matrix_basis                                            # current loc/rot (matrix_world lags a frame)
        fwd = mb.to_3x3() @ Vector((0, 0, -1))
        c = np.array(mb.translation + fwd * ahead)
    h = np.array(half, float)
    return c - h, 2 * h


def marine_snow(n=11000, half=(6.5, 6.5, 5.0), ahead=5.0, seed=3, size=0.0028, rise=0.0, current=(-0.07, 0.02),
                sink=0.012, streak=0.0, hull=None, name="marine_snow", box=None):
    """Marine snow: irregular off-white flakes and stringy aggregates (log-normal sizes, mostly 1-6 mm, a few ~2 cm),
    soft-edged, lit by the scene's lights (not glowing).  Each flake drifts on its own: a slow current with per-flake
    variation, a slow sink and a gentle wobble.  rise (m/s): the sub climbs, so the water streams down past it;
    streak stretches the flakes along that motion (what a camera shutter records).  The flakes fill a box in front of
    the camera (or a fixed world box).  Returns (object, animate(s, t))."""
    rng = np.random.default_rng(seed)
    ico = bmesh.new()
    bmesh.ops.create_icosphere(ico, subdivisions=1, radius=1.0)
    tv = np.array([v.co[:] for v in ico.verts])
    tf = [[v.index for v in f.verts] for f in ico.faces]
    ico.free()
    nv = len(tv)
    U = rng.random((n, 3))                                               # positions as fractions of the wrap box
    r = np.clip(size * rng.lognormal(0.0, 0.5, n), size * 0.35, size * 3.5)
    big = rng.random(n) < 0.015                                          # a few large fluffy aggregates (~1-2 cm)
    r[big] *= rng.uniform(1.8, 2.6, big.sum())
    shape = np.stack([np.ones(n), rng.uniform(0.45, 1.0, n), rng.uniform(0.25, 0.7, n)], 1)
    stringy = rng.random(n) < 0.12
    shape[stringy, 0] = rng.uniform(2.0, 4.0, stringy.sum())
    O = np.empty((n, nv, 3))
    for k in range(n):
        Q = np.array(Euler(rng.uniform(0, 6.283, 3)).to_matrix())
        jit = rng.uniform(0.8, 1.2, (nv, 1))
        O[k] = ((tv * jit * shape[k]) @ Q.T) * r[k]
    if streak > 0:                                                       # motion streaks along z
        O[:, :, 2] *= 1.0 + streak
    V = np.zeros((n, 3))
    V[:, 0] = current[0] * rng.uniform(0.6, 1.4, n)
    V[:, 1] = current[1] * rng.uniform(-0.5, 1.5, n)
    V[:, 2] = -sink * rng.uniform(0.3, 1.7, n) - rise
    W_a = rng.uniform(0.004, 0.02, (n, 3))
    W_f = rng.uniform(0.08, 0.35, (n, 3))
    W_p = rng.uniform(0, 6.283, (n, 3))
    me = bpy.data.meshes.new(name)
    faces = (np.array(tf)[None, :, :] + (np.arange(n) * nv)[:, None, None]).reshape(-1, 3)
    me.vertices.add(n * nv)
    me.loops.add(len(faces) * 3)
    me.polygons.add(len(faces))
    me.loops.foreach_set("vertex_index", faces.ravel().astype(np.int32))
    me.polygons.foreach_set("loop_start", (np.arange(len(faces)) * 3).astype(np.int32))
    me.polygons.foreach_set("loop_total", np.full(len(faces), 3, np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))  # round soft blobs, no facets
    m = _soft_particle_mat(name + "_mat", "#e2e6dc", "#b9d0d3", emit=0.7, alpha=1.0, edge=0.7)
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.visible_shadow = False
    hide = _hull_mask(hull)
    if box is not None:
        b_lo = np.array([box[0], box[2], box[4]], float)
        b_sp = np.array([box[1] - box[0], box[3] - box[2], box[5] - box[4]], float)
    else:
        b_lo, b_sp = _cam_box(half, ahead)
    P0 = b_lo + U * b_sp                                                 # world positions at t = 0

    def place(s, t):
        lo, sp = (b_lo, b_sp) if box is not None else _cam_box(half, ahead)
        P = P0 + V * t + W_a * np.sin(W_f * t * 6.283 + W_p)
        P = lo + np.mod(P - lo, sp)
        sc = np.where(hide(P), 0.0, 1.0)[:, None, None]
        co = (P[:, None, :] + O * sc).reshape(-1)
        me.vertices.foreach_set("co", co.astype(np.float32))
        me.update()
    place(0.0, 0.0)
    me.validate()
    return ob, place


def bubbles(n=22, half=(2.2, 1.6, 2.2), ahead=3.2, rel=-0.75, seed=11, hull=None):
    """A few small gas bubbles (3-9 mm, slightly flattened) streaming down past a climbing sub: the sub rises faster
    than they do, so relative to it they move down, zig-zagging as real bubbles do.  Thin bright rim, clear centre."""
    rng = np.random.default_rng(seed)
    m = bpy.data.materials.new("bubble")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = _node(nt, "ShaderNodeOutputMaterial", 600, 0)
    tr = _node(nt, "ShaderNodeBsdfTransparent", 0, 100)
    em = _node(nt, "ShaderNodeEmission", 0, -100)              # the rim catches the lamps (total internal reflection)
    em.inputs["Color"].default_value = S.hexlin("#dff4ff")
    em.inputs["Strength"].default_value = 2.2
    lw = _node(nt, "ShaderNodeLayerWeight", -300, 250)
    lw.inputs["Blend"].default_value = 0.25
    pw = _node(nt, "ShaderNodeMath", -100, 250, operation="POWER")
    pw.inputs[1].default_value = 1.6
    nt.links.new(lw.outputs["Facing"], pw.inputs[0])
    mx = _node(nt, "ShaderNodeMixShader", 300, 0)
    nt.links.new(pw.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs[0])
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        m.blend_method = "BLEND"
    lo0, span0 = _cam_box(half, ahead)
    C = lo0 + rng.random((n, 3)) * span0
    sp = rel * rng.uniform(0.85, 1.15, n)
    obs = []
    for k in range(n):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=float(rng.uniform(0.004, 0.009)))
        o = _obj(f"bubble{k}", bm, [m], smooth=True)
        o.scale = (1.0, 1.0, 0.75)
        o.visible_shadow = False
        obs.append(o)
    ph = rng.uniform(0, 6.283, n)
    hide = _hull_mask(hull)

    def place(s, t):
        P = C.copy()
        P[:, 2] += sp * t
        P[:, 0] += 0.012 * np.sin(t * 9.0 + ph)                         # zig-zag
        P[:, 1] += 0.012 * np.cos(t * 7.0 + ph)
        lo, span = _cam_box(half, ahead)
        P = lo + np.mod(P - lo, span)
        hid = hide(P)
        for k, o in enumerate(obs):
            o.location = P[k]
            o.hide_render = bool(hid[k])
    place(0.0, 0.0)
    return obs, place


def _water_volume(world, density=0.035, color="#2f7f9a", absorb="#0b3346", aniso=0.55):
    """Sea water as a world volume: blue scattering haze that the lights shine through, absorbing with distance."""
    nt = world.node_tree
    out = [n for n in nt.nodes if n.type == "OUTPUT_WORLD"][0]
    pv = _node(nt, "ShaderNodeVolumePrincipled", 300, -300)
    pv.inputs["Color"].default_value = S.hexlin(color)
    pv.inputs["Density"].default_value = density
    pv.inputs["Anisotropy"].default_value = aniso
    pv.inputs["Absorption Color"].default_value = S.hexlin(absorb)
    nt.links.new(pv.outputs[0], out.inputs["Volume"])
    e = bpy.context.scene.eevee
    for k, v in (("volumetric_start", 0.1), ("volumetric_end", 60.0), ("volumetric_tile_size", "8"),
                 ("volumetric_samples", 48), ("volumetric_sample_distribution", 0.85), ("use_volumetric_shadows", True),
                 ("volumetric_shadow_samples", 8), ("volumetric_light_clamp", 0.0)):
        try:
            setattr(e, k, v)
        except Exception:
            pass


def _deep_dof(focus=(0.0, 0.0, 0.2), fstop=2.0):
    """Underwater camera: shallow depth of field on the sub, so flakes near the lens are soft discs."""
    cam = bpy.context.scene.camera
    fo = bpy.data.objects.new("deep_focus", None)
    bpy.context.scene.collection.objects.link(fo)
    fo.location = focus
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = fo
    cam.data.dof.aperture_fstop = fstop
    print(f"deep dof: camera {cam.name}, focus on {tuple(focus)}, f/{fstop}", flush=True)
    try:
        bpy.context.scene.eevee.bokeh_max_size = 60.0
    except Exception:
        pass


def env_deep(sub_lights=True, fill=1.0, haze=1.0, fstop=2.0, focus=(0.0, 0.0, 0.2)):
    """Deep water at ~3,800 m: no sunlight; a blue volume lit by the fill lights (the ocean read) and the sub's own
    lamps cutting cones through it; the background fades from dark blue above to black below."""
    _hide_studio()
    w = _world_gradient("#0d3a4c", "#010507", strength=0.55)
    _water_volume(w, density=0.035 * haze)
    lights = []
    _light("deep_fill", "AREA", (1, -2, 9), (0, 0, 0), 650 * fill, "#6fa6b8", size=12)
    _light("deep_key", "AREA", (6, -7, 3), (0, 0, 0), 420 * fill, "#8fbccb", size=6)
    _light("deep_rim", "AREA", (-7, 6, 3), (0, 0, 0), 700 * fill, "#4f93a8", size=6)
    if sub_lights:
        for y in (0.45, -0.45):
            lights.append(_light(f"sub_spot{y}", "SPOT", (NOSE_X + 0.2, y * 1.9, 0.62), (9.0, y * 5, -1.5), 1800, "#fff1d6", 0.1, 60, 0.6))
    if fstop:
        _deep_dof(focus, fstop)
    return lights


def env_lab():
    """Documentary void: the studio's soft boxes for reflections, but a dark slate background and no grid."""
    pass


# ------------------------------------------------------------------ surface: ocean + support ship
def ocean_mesh(size=700.0, n=180):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=size / 2)
    m, p = principled("seawater", "#06202a", 0.0, 0.06)
    _set(p, "Specular IOR Level", 0.6)
    nt = _nt(m)
    tc = _node(nt, "ShaderNodeTexCoord", -900, -200)
    mp = _node(nt, "ShaderNodeMapping", -700, -200)
    mp.name = "wave_map"
    nt.links.new(tc.outputs["Object"], mp.inputs[0])
    nz = _node(nt, "ShaderNodeTexNoise", -500, -200)
    nz.inputs["Scale"].default_value = 0.9
    nz.inputs["Detail"].default_value = 10.0
    nz.inputs["Roughness"].default_value = 0.62
    nt.links.new(mp.outputs[0], nz.inputs[0])
    bp = _node(nt, "ShaderNodeBump", -250, -200)
    bp.inputs["Strength"].default_value = 0.35
    bp.inputs["Distance"].default_value = 0.25
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    ob = _obj("ocean", bm, [m])
    return ob


WAVES = [(48.0, 0.55, 0.0, 0.0), (23.0, 0.22, 0.9, 1.3), (11.0, 0.09, -0.7, 2.6), (6.3, 0.04, 2.1, 0.4)]   # length, amp, dir, phase


def wave_height(x, y, t):
    h = np.zeros_like(x)
    for L, A, d, ph in WAVES:
        k = 2 * math.pi / L
        w = math.sqrt(9.81 * k)
        h += A * np.sin(k * (x * math.cos(d) + y * math.sin(d)) - w * t + ph)
    return h


def _hull_paint():
    """Ship's hull: dark red topsides, black boot-top band at and below the waterline, slight weathering streaks."""
    m, p = principled("ship_hullpaint", "#6a1a15", 0.05, 0.5)
    nt = _nt(m)
    tc = _node(nt, "ShaderNodeTexCoord", -900, 0)
    sp = _node(nt, "ShaderNodeSeparateXYZ", -700, 0)
    nt.links.new(tc.outputs["Object"], sp.inputs[0])
    band = _node(nt, "ShaderNodeMapRange", -500, 0)
    band.inputs["From Min"].default_value = 0.55
    band.inputs["From Max"].default_value = 0.6
    nt.links.new(sp.outputs["Z"], band.inputs["Value"])
    nz = _node(nt, "ShaderNodeTexNoise", -700, -250)
    nz.inputs["Scale"].default_value = 1.0
    nz.inputs["Detail"].default_value = 6.0
    mp = _node(nt, "ShaderNodeMapping", -850, -250)
    mp.inputs["Scale"].default_value = (2.0, 2.0, 0.15)
    nt.links.new(tc.outputs["Object"], mp.inputs[0])
    nt.links.new(mp.outputs[0], nz.inputs[0])
    st = _node(nt, "ShaderNodeMix", -300, 150, data_type="RGBA")
    st.inputs["A"].default_value = S.hexlin("#6a1a15")
    st.inputs["B"].default_value = S.hexlin("#4a1612")
    nt.links.new(nz.outputs["Fac"], st.inputs["Factor"])
    mx = _node(nt, "ShaderNodeMix", -100, 100, data_type="RGBA")
    mx.inputs["A"].default_value = S.hexlin("#141515")
    nt.links.new(st.outputs["Result"], mx.inputs["B"])
    nt.links.new(band.outputs["Result"], mx.inputs["Factor"])
    nt.links.new(mx.outputs["Result"], p.inputs["Base Color"])
    return m


def _bevel(o, w=0.25, seg=3):
    b = o.modifiers.new("bevel", "BEVEL")
    b.width = w
    b.segments = seg
    return o


def ship(x0=0.0):
    """A generic ~66 m polar support vessel: dark red hull with a black boot-top and raked bow, white superstructure
    forward with window rows, a bridge with wrap-around windows and bridge wings, a funnel with a black top, a mast with
    radar, an orange lifeboat, a deck crane and an A-frame over the open work deck aft.  No name, no markings."""
    parts = []
    hullm = _hull_paint()
    white = mat_simple("ship_white", "#d3d2cb", 0.0, 0.55)
    deckm = mat_simple("ship_deck", "#465049", 0.0, 0.85)
    glass = mat_simple("ship_glass", "#0b1216", 0.3, 0.06)
    yellow = mat_simple("ship_yellow", "#b8901f", 0.2, 0.5)
    black = mat_simple("ship_black", "#151617", 0.1, 0.5)
    orange = mat_simple("ship_orange", "#d0571d", 0.0, 0.5)
    grey = mat_simple("ship_grey", "#8d9396", 0.6, 0.45)
    bm = bmesh.new()
    st = []
    L0, L1 = -33.0, 33.0
    for i in range(29):
        u = i / 28
        x = L0 + (L1 - L0) * u
        bow = max(0.0, (u - 0.68) / 0.32)
        stern = max(0.0, (0.07 - u) / 0.07)
        beam = 7.2 * (1 - bow ** 1.7 * 0.97) * (1 - stern * 0.12)
        keel = -4.2 + 3.0 * bow ** 1.6 + 1.0 * stern
        deck = 3.0 + 1.9 * bow ** 2
        xx = x + 3.0 * bow ** 2.2 * (1 if u < 0.999 else 1)
        sec = [(-beam * 0.1, keel), (-beam * 0.8, keel + 0.5), (-beam * 0.98, keel + 2.0), (-beam * (1.0 + 0.05 * bow), deck + 1.1),
               (beam * (1.0 + 0.05 * bow), deck + 1.1), (beam * 0.98, keel + 2.0), (beam * 0.8, keel + 0.5), (beam * 0.1, keel)]
        st.append([bm.verts.new((xx + bow ** 1.1 * (z - keel) * 0.6 - stern * (z - keel) * 0.25, y, z)) for y, z in sec])
    for i in range(len(st) - 1):
        for j in range(len(st[0])):
            j2 = (j + 1) % len(st[0])
            f = bm.faces.new((st[i][j], st[i + 1][j], st[i + 1][j2], st[i][j2]))
            f.material_index = 1 if j == 3 else 0              # the hull's flat top is the weather deck
    bm.faces.new(st[0])
    bm.faces.new(st[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    hull = _obj("ship_hull", bm, [hullm, deckm], smooth=True)
    for pl in hull.data.polygons:                             # the deck stays flat-shaded
        if pl.material_index == 1:
            pl.use_smooth = False
    parts.append(hull)
    # Everything stands on the weather deck: DECK = 4.1 m, flat and full beam (+-7.2 m) from x -28.4 (stern taper)
    # to x 11.9 (where the bow starts to narrow).  Nothing is placed outside that outline.
    DECK = 4.1
    # superstructure: four levels, each fully on the one below (centre x, length, width, height), bridge on top
    levels = [(2.0, 19.0, 12.4, 2.7), (2.5, 17.0, 11.6, 2.6), (3.0, 15.0, 10.8, 2.6), (3.5, 13.0, 10.0, 2.5)]
    z = DECK
    for k, (x, l, w, hgt) in enumerate(levels):
        parts.append(_bevel(K.box((x, 0, z + hgt / 2), (l, w, hgt), f"ship_deckhouse{k}", white), 0.12))
        for side in (1, -1):
            for wx in np.arange(x - l / 2 + 1.2, x + l / 2 - 0.8, 1.6):
                parts.append(K.box((wx, side * (w / 2 + 0.01), z + hgt / 2 + 0.25), (0.9, 0.04, 0.75), f"win{k}{side}{wx:.1f}", glass))
        parts.append(K.box((x + l / 2 + 0.01, 0, z + hgt / 2 + 0.25), (0.04, w * 0.8, 0.75), f"winfront{k}", glass))
        z += hgt
    top = z                                                   # 14.5: roof of the top deckhouse
    # bridge on the top deckhouse; its wings overhang the sides (as real bridge wings do), never past the hull beam
    bx, bl, bw, bh = 6.0, 7.2, 14.0, 2.3
    parts.append(_bevel(K.box((bx, 0, top + bh / 2), (bl, bw, bh), "ship_bridge", white), 0.1))
    parts.append(K.box((bx + bl / 2 + 0.01, 0, top + bh / 2 + 0.2), (0.04, bw - 0.6, 1.05), "ship_bridge_win", glass))
    for side in (1, -1):
        parts.append(K.box((bx, side * (bw / 2 + 0.01), top + bh / 2 + 0.2), (bl - 0.6, 0.04, 1.05), f"ship_bridge_side{side}", glass))
    roof = top + bh + 0.12                                    # roof slab on the bridge (top 16.92)
    parts.append(K.box((bx, 0, roof - 0.06), (bl + 0.4, bw + 0.2, 0.12), "ship_bridge_roof", white))
    # funnel: base flush on the bridge roof, centred, at the aft end of the roof, black top on the funnel
    parts.append(_bevel(K.box((bx - 2.3, 0, roof + 1.9), (2.6, 2.4, 3.8), "ship_funnel", white), 0.25))
    parts.append(K.box((bx - 2.3, 0, roof + 3.8 + 0.25), (2.6, 2.4, 0.5), "ship_funnel_top", black))
    # mast on the roof, forward of the funnel
    mx = bx + 2.2
    parts.append(K.cylinder((mx, 0, roof), (mx, 0, roof + 8.0), 0.22, "ship_mast", white))
    parts.append(K.box((mx, 0, roof + 6.0), (0.18, 4.2, 0.18), "ship_yard", white))
    parts.append(K.box((mx, 0, roof + 7.07), (0.4, 3.6, 0.14), "ship_radar", grey))
    parts.append(K.cylinder((mx, 1.4, roof + 6.09), (mx, 1.4, roof + 7.6), 0.06, "ship_radome_post", white))
    parts.append(K.sphere((mx, 1.4, roof + 7.9), 0.4, "ship_radome", white))
    # lifeboat in two davits: posts stand on the level-0 roof outside the level-1 wall, arms reach out over the boat
    l0x, l0l, l0w, l0h = levels[0]
    l1w = levels[1][2]
    r0 = DECK + l0h                                           # 6.8
    by, bz = l1w / 2 + 0.1 + 0.95, r0 + 1.6 + 0.85            # boat clear of the wall and of the roof
    parts.append(_bevel(K.box((4.0, by, bz), (5.2, 1.9, 1.7), "ship_lifeboat", orange), 0.6, 4))
    py_ = l1w / 2 + 0.2
    for px, ex in ((0.9, 2.2), (7.1, 5.8)):
        parts.append(K.cylinder((px, py_, r0), (px, py_, bz + 1.6), 0.12, f"davit_post{px}", grey))
        parts.append(K.cylinder((px, py_ - 0.1, bz + 1.5), (px, by, bz + 1.5), 0.1, f"davit_arm{px}", grey))
        parts.append(K.cylinder((px, by, bz + 1.5), (ex, by, bz + 0.865), 0.03, f"davit_fall{px}", black))
    # A-frame at the stern: feet on the deck, leaning aft over the transom
    for y in (5.4, -5.4):                                   # each leg stands on a foot plate bolted to the deck
        parts.append(K.box((-27.5, y, DECK + 0.1), (0.9, 0.9, 0.2), f"aframe_foot{y}", yellow))
        parts.append(K.cylinder((-27.5, y, DECK + 0.2), (-32.8, y * 0.62, 12.0), 0.3, f"aframe{y}", yellow))
    parts.append(K.cylinder((-32.8, 3.65, 12.0), (-32.8, -3.65, 12.0), 0.32, "aframe_top", yellow))
    # deck crane aft of the superstructure, jib over the work deck
    parts.append(K.cylinder((-12.0, -4.0, DECK), (-12.0, -4.0, DECK + 3.7), 0.45, "crane_post", yellow))
    parts.append(K.cylinder((-12.0, -4.0, DECK + 3.5), (-20.5, -2.0, DECK + 7.1), 0.22, "crane_jib", yellow))
    # guard rails along both sides of the work deck (stern taper -> superstructure), posts on the deck
    for y in (6.6, -6.6):
        parts.append(K.box((-17.9, y, DECK + 1.02), (20.2, 0.06, 0.06), f"rail{y}", white))
        for x in np.arange(-27.5, -7.6, 2.5):
            parts.append(K.box((x, y, DECK + 0.5), (0.05, 0.05, 1.0), f"stanchion{y}{x:.1f}", white))
    # welded assemblies are one object each (a jib welded into its post is not one part passing through another)
    def weld(prefixes, name):
        grp = [o for o in parts if o.name.startswith(prefixes)]
        for o in grp:
            parts.remove(o)
        parts.append(K.join(grp, name))
    weld(("crane_",), "ship_crane")
    weld(("aframe",), "ship_aframe")
    weld(("ship_mast", "ship_yard", "ship_radar", "ship_radome"), "ship_mast_assembly")
    weld(("ship_funnel",), "ship_funnel_stack")
    for px in (0.9, 7.1):
        weld((f"davit_post{px}", f"davit_arm{px}", f"davit_fall{px}"), f"ship_davit{px}")
    for y in (6.6, -6.6):
        weld((f"rail{y}", f"stanchion{y}"), f"ship_railing{y}")
    for k, x in enumerate((-22.2, -15.8)):                     # deck containers, 40 cm apart
        parts.append(K.box((x, 2.8, DECK + 1.3), (6.0, 2.4, 2.6), f"container{k}", mat_simple(f"cont{k}", "#35596a" if k else "#7d827f", 0.2, 0.6)))
    for o in parts:
        o.data.transform(Matrix.Translation((x0, 0, 0)))
    return parts


# ------------------------------------------------------------------ seafloor + debris
def seafloor(size=60.0, n=160, seed=5):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=size / 2)
    rng = np.random.default_rng(seed)
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        v.co.z = 0.06 * math.sin(x * 0.7 + 1.3) * math.cos(y * 0.5) + 0.03 * math.sin(x * 2.1 + y * 1.7) + rng.normal(0, 0.004)
    m, p = principled("sediment", "#857c6c", 0.0, 0.95)
    nt = _nt(m)
    tc = _node(nt, "ShaderNodeTexCoord", -900, -200)
    nz = _node(nt, "ShaderNodeTexNoise", -650, -200)
    nz.inputs["Scale"].default_value = 3.0
    nz.inputs["Detail"].default_value = 12.0
    nt.links.new(tc.outputs["Object"], nz.inputs[0])
    bp = _node(nt, "ShaderNodeBump", -300, -200)
    bp.inputs["Strength"].default_value = 0.6
    bp.inputs["Distance"].default_value = 0.02
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    col = _node(nt, "ShaderNodeMix", -300, 150, data_type="RGBA")
    col.inputs["A"].default_value = S.hexlin("#6f6758")
    col.inputs["B"].default_value = S.hexlin("#9a917f")
    nt.links.new(nz.outputs["Fac"], col.inputs["Factor"])
    nt.links.new(col.outputs["Result"], p.inputs["Base Color"])
    return _obj("seafloor", bm, [m])


def debris():
    """Recognisable wreckage, scattered: the black tail cone with its thrusters, a titanium interface ring half buried,
    a bent landing skid, white fairing panels and small carbon fragments.  Nothing else."""
    parts = {}
    rng = np.random.default_rng(11)
    body = mat_white_composite("fairing_dirty", grime=0.7)
    tail = mat_simple("tail_black", "#1b1d1f", 0.0, 0.55)
    ti = mat_titanium("titanium_dirty")
    steel = mat_simple("skid_steel", "#5b6266", 0.85, 0.5)
    tc = lathe_arc("tail_cone", [(-3.3, 0.42), (-2.2, 1.04), (-2.2, 1.0), (-3.25, 0.39)], [tail, tail])
    for k, (y, z) in enumerate(((0.72, 0.50), (-0.72, 0.50), (0.72, -0.48), (-0.72, -0.48))):
        d = K.tube(-3.35, -3.0, 0.23, 0.205, f"wduct{k}", tail)
        d.data.transform(Matrix.Translation((0, y, z)))
        tc = K.join([tc, d], "tail_cone")
    tc.data.transform(Matrix.Translation((0, 0, 0)) @ Matrix.Rotation(math.radians(-14), 4, "Y"))
    tc.data.transform(Matrix.Translation((3.0, 0.5, 0.75)))
    parts["debris_tail"] = [tc]
    ring = lathe_arc("debris_ring", ring_profile(), [ti, ti])
    ring.data.transform(Matrix.Translation((-1.25, 0, 0)))
    ring.data.transform(Matrix.Rotation(math.radians(70), 4, "Y") @ Matrix.Rotation(math.radians(20), 4, "X"))
    ring.data.transform(Matrix.Translation((-2.5, -2.8, 0.35)))
    parts["debris_ring"] = [ring]
    sk = K.box((0, 0, 0), (3.2, 0.09, 0.12), "debris_skid", steel)
    bmw = bmesh.new()
    bmw.from_mesh(sk.data)
    bmesh.ops.subdivide_edges(bmw, edges=bmw.edges[:], cuts=12, use_grid_fill=True)
    for v in bmw.verts:
        v.co.y += 0.25 * math.sin(v.co.x * 1.2) ** 2
        v.co.z += 0.12 * v.co.x ** 2 * 0.1
    bmw.to_mesh(sk.data)
    bmw.free()
    sk.data.transform(Matrix.Translation((-0.5, 2.6, 0.06)) @ Matrix.Rotation(math.radians(35), 4, "Z"))
    parts["debris_skid"] = [sk]
    panels = []
    for k in range(7):
        w, l = rng.uniform(0.4, 1.1), rng.uniform(0.5, 1.4)
        pnl = K.box((0, 0, 0), (l, w, 0.03), f"panel{k}", body)
        pnl.data.transform(Matrix.Translation((rng.uniform(-6, 6), rng.uniform(-5, 5), 0.03))
                           @ Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z") @ Matrix.Rotation(rng.uniform(-0.05, 0.05), 4, "X"))
        panels.append(pnl)
    parts["debris_panels"] = panels
    cf = []
    cmat = mat_carbon_skin("carbon_frag")
    for k in range(16):
        f = K.box((0, 0, 0), (rng.uniform(0.15, 0.5), rng.uniform(0.08, 0.25), rng.uniform(0.03, 0.12)), f"cfrag{k}", cmat)
        f.data.transform(Matrix.Translation((rng.uniform(-5, 5), rng.uniform(-4, 4), 0.02)) @ Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z"))
        cf.append(f)
    parts["debris_carbon"] = cf
    return parts


def settle(objs, ground, embed=0.02):
    """Lower each object (its mesh) until its lowest point relative to the ground under it is `embed` below the
    ground surface: wreckage rests on - and sinks a little into - the sediment, never hovers."""
    from mathutils.bvhtree import BVHTree
    gv = [ground.matrix_world @ v.co for v in ground.data.vertices]
    bvh = BVHTree.FromPolygons(gv, [tuple(p.vertices) for p in ground.data.polygons])
    for o in objs:
        e = embed.get(o.name, 0.02) if isinstance(embed, dict) else embed
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        vs = vs[:: max(1, len(vs) // 3000)]
        best = None
        for v in vs:
            hit = bvh.ray_cast(Vector((v.x, v.y, 50.0)), Vector((0, 0, -1)))
            if hit[0] is not None:
                d = v.z - hit[0].z
                best = d if best is None else min(best, d)
        if best is not None:
            o.data.transform(Matrix.Translation((0, 0, -best - e)))


# ------------------------------------------------------------------ deformation (local buckling -> collapse)
def collapse_fn(objs, center_x=0.25, center_ang=95.0, axis_c=(0.0, 0.0)):
    """Returns f(k) that deforms the carbon shells: k 0..0.35 a local inward dent grows at one spot (local buckling);
    k 0.35..1 the whole cylinder crushes inward (lobes, n = 3) and shortens slightly.  Titanium parts stay rigid but are
    carried with the collapse.  Vertex counts never change (pure function of k)."""
    base = {}
    for o in objs:
        a = np.empty(len(o.data.vertices) * 3, np.float32)
        o.data.vertices.foreach_get("co", a)
        base[o.name] = a.reshape(-1, 3)
    ca = math.radians(center_ang)

    def f(k):
        k = max(0.0, min(1.0, k))
        dent = min(1.0, k / 0.35)
        crush = max(0.0, (k - 0.35) / 0.65)
        crush = crush * crush * (3 - 2 * crush)
        for o in objs:
            P = base[o.name].copy()
            y, z = P[:, 1], P[:, 2]
            r = np.sqrt(y * y + z * z) + 1e-9
            th = np.arctan2(z, y)
            dth = np.angle(np.exp(1j * (th - ca)))
            g = np.exp(-((P[:, 0] - center_x) / 0.45) ** 2 - (dth / 0.6) ** 2)
            dr = 0.28 * dent * g
            lobes = 0.5 + 0.5 * np.cos(3 * (th - ca))
            ends = np.clip((RING_X0 - np.abs(P[:, 0])) / 0.45, 0, 1)      # 0 inside the titanium rings' grooves
            ends = ends * ends * (3 - 2 * ends)
            dr = dr * ends + crush * (0.55 * lobes + 0.15) * ends
            rn = np.maximum(0.06, r - dr * (r / R_OUT))
            P[:, 1] = rn * np.cos(th)
            P[:, 2] = rn * np.sin(th)
            P[:, 0] = P[:, 0] * (1 - 0.18 * crush)
            o.data.vertices.foreach_set("co", P.ravel())
            o.data.update()
    return f


# ------------------------------------------------------------------ macro: a section of the carbon wall, delaminating
PLY_T = 0.0013                                   # one ply, 1.3 mm (127 mm wall = ~98 plies)
WALL_T = R_OUT - R_IN
LAM_X = (-0.12, 0.12)                            # section length along the hull axis (runs out of frame both ways)
LAM_D = 0.05                                     # depth behind the cut face
LAM_P = 0.0288                                   # micrograph texture repeat along x: 12 tows of 2.4 mm
LAM_C1, LAM_C2 = 9 * PLY_T, 23 * PLY_T           # delaminating ply interfaces, 11.7 mm and 29.9 mm from the inner surface
LAM_PPM = 40000                                  # texture pixels per metre (40 px/mm)


def _ply_types(n, seed=4):
    """Stacking: filament-wound hoop and axial plies with woven prepreg plies between them."""
    pattern = ["hoop", "hoop", "axial", "woven", "hoop", "axial", "hoop", "woven"]
    rng = np.random.default_rng(seed)
    return [pattern[(k + int(rng.random() < 0.15)) % len(pattern)] for k in range(n)]


def _smooth_x(a, k):
    """Periodic box blur along x (axis 1), k passes of 3."""
    for _ in range(k):
        a = (np.roll(a, 1, 1) + a + np.roll(a, -1, 1)) / 3.0
    return a


def _upsample_wrap(lo, H, W):
    """Bilinear upsample of a low-res noise grid to (H, W), periodic along x."""
    h, w = lo.shape
    zi = np.linspace(0, h - 1, H, dtype=np.float32)
    xi = np.arange(W, dtype=np.float32) / W * w
    z0 = np.floor(zi).astype(int); z1 = np.minimum(z0 + 1, h - 1); fz = (zi - z0)[:, None]
    x0 = np.floor(xi).astype(int) % w; x1 = (x0 + 1) % w; fx = (xi - np.floor(xi))[None, :]
    a = lo[z0][:, x0] * (1 - fx) + lo[z0][:, x1] * fx
    b = lo[z1][:, x0] * (1 - fx) + lo[z1][:, x1] * fx
    return a * (1 - fz) + b * fz


def _lam_textures(seed=9):
    """Cut-face texture of the laminate (what a sawn CFRP wall looks like under a macro lens), RGB + a resin mask:
    hoop plies show fibre ends (fine grain), axial plies show fibres lying in the cut (streaks), woven plies show the
    weave in section - weft tows as ellipses, the warp tow snaking over and under them, amber resin in the pockets -
    and a thin amber resin film between every ply.  Tiles along x."""
    rng = np.random.default_rng(seed)
    W, H = int(round(LAM_P * LAM_PPM)), int(round(WALL_T * LAM_PPM))
    X = ((np.arange(W, dtype=np.float32) + 0.5) / LAM_PPM * 1000.0)[None, :]          # mm
    Z = ((np.arange(H, dtype=np.float32) + 0.5) / LAM_PPM * 1000.0)[:, None]
    t = PLY_T * 1000.0
    k = np.floor(Z / t).astype(int)
    v = (Z - k * t) / t
    types = np.array(_ply_types(int(k.max()) + 1))
    ty = np.broadcast_to(types[k[:, 0]][:, None], (H, W))
    G = rng.random((H, W), dtype=np.float32)
    Gb = (G + np.roll(G, 1, 0) + np.roll(G, 1, 1) + np.roll(np.roll(G, 1, 0), 1, 1)) / 4.0
    m = W // 16                                                      # streaks: smooth along x, random across z
    lowr = rng.random((H, m), dtype=np.float32)
    xi = np.arange(W, dtype=np.float32) / W * m
    i0 = np.floor(xi).astype(int) % m
    fr = xi - np.floor(xi)
    Sx = lowr[:, i0] * (1 - fr) + lowr[:, (i0 + 1) % m] * fr
    Sx = _smooth_x(Sx, 2)
    tone = np.zeros((H, W), np.float32)
    resin = np.zeros((H, W), np.float32)
    hoop = ty == "hoop"
    axial = ty == "axial"
    woven = ty == "woven"
    tone[hoop] = (0.05 + 0.08 * Gb)[hoop]
    tone[axial] = (0.05 + 0.13 * Sx + 0.03 * G)[axial]
    w = 2.4
    j = np.floor(X / w)
    xc = (j + 0.5) * w
    vc = np.where(j % 2 == 0, 0.32, 0.68)
    ell = ((X - xc) / (0.46 * w)) ** 2 + ((v - vc) / 0.19) ** 2 < 1.0
    vw = 0.5 + 0.2 * np.sin(np.pi * X / w)
    warp = (np.abs(v - vw) < 0.15) & ~ell
    wv_e, wv_w = woven & ell, woven & warp
    tone[wv_e] = (0.045 + 0.07 * Gb)[wv_e]
    tone[wv_w] = (0.06 + 0.14 * Sx + 0.03 * G)[wv_w]
    pocket = woven & ~ell & ~warp
    resin[pocket] = 1.0
    blob = _upsample_wrap(rng.random((H // 10, W // 30), dtype=np.float32), H, W)   # resin-rich streaks in UD plies
    blob2 = _upsample_wrap(rng.random((H // 6, W // 6), dtype=np.float32), H, W)
    resin[(axial & (blob > 0.86)) | (hoop & (blob2 > 0.9))] = 1.0
    film = np.broadcast_to((v < 0.04) | (v > 0.96), (H, W))         # resin film between plies (~0.1 mm)
    resin[film] = 1.0
    rgb = np.empty((H, W, 3), np.float32)
    rgb[..., 0], rgb[..., 1], rgb[..., 2] = tone * 0.95, tone * 1.0, tone * 1.08
    rc = np.array([0.22, 0.165, 0.10], np.float32) * (0.75 + 0.4 * Gb[..., None])
    rgb = rgb * (1 - resin[..., None]) + rc * resin[..., None]
    nv = 60                                                          # a few voids: tiny dark pores
    for _ in range(nv):
        cx, cz = rng.integers(0, W), rng.integers(0, H)
        rx, rz = rng.integers(2, 6), rng.integers(1, 3)
        yy, xx = np.ogrid[-rz:rz + 1, -rx:rx + 1]
        msk = (xx / rx) ** 2 + (yy / rz) ** 2 <= 1
        ys, xs = (cz + yy) % H, (cx + xx) % W
        sub = rgb[ys, xs]
        sub[np.broadcast_to(msk, sub.shape[:2])] = 0.02
        rgb[ys, xs] = sub
    img = bpy.data.images.new("lam_section", W, H, alpha=True)
    px = np.concatenate([np.clip(rgb, 0, 1), np.ones((H, W, 1), np.float32)], 2)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    mk = bpy.data.images.new("lam_mask", W, H, alpha=False)
    mpx = np.stack([resin, axial.astype(np.float32) + wv_w, np.zeros_like(resin), np.ones_like(resin)], 2)
    mk.pixels.foreach_set(mpx.ravel())
    mk.pack()
    mk.colorspace_settings.name = "Non-Color"
    return img, mk


def _m(nt, op, a, b=None, x=0, y=0):
    n = _node(nt, "ShaderNodeMath", x, y, operation=op)
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = float(v)
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _band(nt, d, half):
    """1 where |d| < half, smooth fall-off over half (d: a node output)."""
    mr = _node(nt, "ShaderNodeMapRange", 0, 0, interpolation_type="SMOOTHSTEP")
    mr.inputs["From Min"].default_value = half * 0.4
    mr.inputs["From Max"].default_value = half
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.0
    nt.links.new(_m(nt, "ABSOLUTE", d), mr.inputs["Value"])
    return mr.outputs["Result"]


def mat_lam_cut(img, mk):
    """Cut face: the micrograph texture (sticks to the plies through the UVs) + stress-whitened resin along the
    delaminating interfaces.  Value nodes lam_a1 / lam_a2 (crack half-lengths, m) and lam_o1 (opening, m) are driven
    per frame: white fracture lines run with the crack tips, thin white branches split off along the neighbouring ply
    interfaces near each tip."""
    m = bpy.data.materials.new("lam_cut")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    uv = _node(nt, "ShaderNodeUVMap", -1600, 0)
    tx = _node(nt, "ShaderNodeTexImage", -1300, 200)
    tx.image = img
    tx.interpolation = "Cubic"
    nt.links.new(uv.outputs[0], tx.inputs[0])
    tm = _node(nt, "ShaderNodeTexImage", -1300, -100)
    tm.image = mk
    nt.links.new(uv.outputs[0], tm.inputs[0])
    sm = _node(nt, "ShaderNodeSeparateColor", -1050, -100)
    nt.links.new(tm.outputs["Color"], sm.inputs[0])
    rough = _node(nt, "ShaderNodeMapRange", -800, -100)
    rough.inputs["To Min"].default_value = 0.55
    rough.inputs["To Max"].default_value = 0.2
    nt.links.new(sm.outputs[0], rough.inputs["Value"])
    # rest coordinates (m) from the UVs: x = u * LAM_P + LAM_X[0], z = v * WALL_T
    su = _node(nt, "ShaderNodeSeparateXYZ", -1300, -500)
    nt.links.new(uv.outputs[0], su.inputs[0])
    x = _m(nt, "MULTIPLY_ADD", su.outputs["X"], LAM_P)
    x.node.inputs[2].default_value = LAM_X[0]
    z = _m(nt, "MULTIPLY", su.outputs["Y"], WALL_T)
    vals = {}
    for nm, v0 in (("lam_a1", 0.0), ("lam_a2", 0.0), ("lam_o1", 0.0)):
        vn = _node(nt, "ShaderNodeValue", -1300, -800)
        vn.name = nm
        vn.outputs[0].default_value = v0
        vals[nm] = vn.outputs[0]
    nz = _node(nt, "ShaderNodeTexNoise", -900, -900)              # breaks the lines into fibrous streaks
    nz.inputs["Scale"].default_value = 1.0
    nz.inputs["Detail"].default_value = 6.0
    cv = _node(nt, "ShaderNodeCombineXYZ", -1050, -900)
    nt.links.new(_m(nt, "MULTIPLY", x, 260.0), cv.inputs[0])
    nt.links.new(_m(nt, "MULTIPLY", z, 3200.0), cv.inputs[1])
    nt.links.new(cv.outputs[0], nz.inputs["Vector"])
    nzr = _node(nt, "ShaderNodeMapRange", -700, -900)
    nzr.inputs["From Min"].default_value = 0.42
    nzr.inputs["From Max"].default_value = 0.62
    nt.links.new(nz.outputs["Fac"], nzr.inputs["Value"])
    brk = nzr.outputs["Result"]
    ax = _m(nt, "ABSOLUTE", x)

    def crack(zc, a, width, branch):
        ext = _node(nt, "ShaderNodeMapRange", 0, 0, interpolation_type="SMOOTHSTEP")          # inside the crack length
        nt.links.new(_m(nt, "SUBTRACT", ax, a), ext.inputs["Value"])
        ext.inputs["From Min"].default_value = -0.004
        ext.inputs["From Max"].default_value = 0.002
        ext.inputs["To Min"].default_value = 1.0
        ext.inputs["To Max"].default_value = 0.0
        main = _m(nt, "MULTIPLY", _band(nt, _m(nt, "SUBTRACT", z, zc), width), ext.outputs["Result"])
        tip = _band(nt, _m(nt, "SUBTRACT", ax, a), 0.009)                                     # near the crack tips
        on = _m(nt, "GREATER_THAN", a, 0.003)
        br = None
        for dz in branch:
            b = _m(nt, "MULTIPLY", _band(nt, _m(nt, "SUBTRACT", z, zc + dz), 0.00011), tip)
            br = b if br is None else _m(nt, "MAXIMUM", br, b)
        tot = _m(nt, "MAXIMUM", main, _m(nt, "MULTIPLY", br, 0.8))
        return _m(nt, "MULTIPLY", _m(nt, "MULTIPLY", tot, brk), on)

    w1 = _m(nt, "ADD", _m(nt, "MULTIPLY", vals["lam_o1"], 0.35), 0.00045)
    wh1 = crack(LAM_C1, vals["lam_a1"], 0.00042, (PLY_T, -PLY_T, 2 * PLY_T))
    wh2 = crack(LAM_C2, vals["lam_a2"], 0.00022, (PLY_T, -PLY_T))
    white = _m(nt, "MULTIPLY", _m(nt, "MINIMUM", _m(nt, "ADD", wh1, wh2), 1.0), 0.9)
    mix = _node(nt, "ShaderNodeMix", -200, 200, data_type="RGBA")
    mix.inputs["B"].default_value = S.hexlin("#d9dad4")
    nt.links.new(white, mix.inputs["Factor"])
    nt.links.new(tx.outputs["Color"], mix.inputs["A"])
    nt.links.new(mix.outputs["Result"], p.inputs["Base Color"])
    rmix = _m(nt, "ADD", rough.outputs["Result"], _m(nt, "MULTIPLY", white, 0.4))
    nt.links.new(rmix, p.inputs["Roughness"])
    _set(p, "Specular IOR Level", 0.3)
    bp = _node(nt, "ShaderNodeBump", -200, -300)                  # fibre ends and streaks catch the raking light
    bp.inputs["Strength"].default_value = 0.25
    bp.inputs["Distance"].default_value = 0.00008
    nt.links.new(tx.outputs["Color"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


def mat_lam_fracture():
    """The faces of the opened crack: stress-whitened resin with the imprint of the fibres that pulled out of it."""
    m, p = principled("lam_fracture", "#bfc2bd", 0.0, 0.75)
    nt = _nt(m)
    tc = _node(nt, "ShaderNodeTexCoord", -900, 0)
    mp = _node(nt, "ShaderNodeMapping", -700, 0)
    mp.inputs["Scale"].default_value = (300.0, 5000.0, 300.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    wv = _node(nt, "ShaderNodeTexWave", -500, 0, wave_type="BANDS", bands_direction="Y")
    wv.inputs["Scale"].default_value = 0.08
    wv.inputs["Distortion"].default_value = 6.0
    wv.inputs["Detail"].default_value = 4.0
    nt.links.new(mp.outputs[0], wv.inputs["Vector"])
    vo = _node(nt, "ShaderNodeTexVoronoi", -500, -250)
    vo.inputs["Scale"].default_value = 1400.0
    nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
    c = _node(nt, "ShaderNodeMix", -250, 100, data_type="RGBA")
    c.inputs["A"].default_value = S.hexlin("#3a3d3f")
    c.inputs["B"].default_value = S.hexlin("#e4e5e0")
    f = _m(nt, "MULTIPLY", wv.outputs["Fac"], vo.outputs["Distance"])
    nt.links.new(_m(nt, "POWER", f, 0.45), c.inputs["Factor"])
    nt.links.new(c.outputs["Result"], p.inputs["Base Color"])
    bp = _node(nt, "ShaderNodeBump", -200, -250)
    bp.inputs["Strength"].default_value = 0.6
    bp.inputs["Distance"].default_value = 0.0002
    nt.links.new(wv.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


def mat_lam_skin():
    """Inner surface of the wall: the woven prepreg ply under a glossy resin film - tows 2.4 mm wide, over-under."""
    m, p = principled("lam_skin", "#141618", 0.0, 0.3)
    _set(p, "Coat Weight", 0.7)
    _set(p, "Coat Roughness", 0.08)
    nt = _nt(m)
    tc = _node(nt, "ShaderNodeTexCoord", -1000, 0)
    mp = _node(nt, "ShaderNodeMapping", -800, 0)
    mp.inputs["Scale"].default_value = (1 / 0.0048, 1 / 0.0048, 1.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    ck = _node(nt, "ShaderNodeTexChecker", -550, 100)
    ck.inputs["Scale"].default_value = 2.0
    ck.inputs["Color1"].default_value = (1, 1, 1, 1)
    ck.inputs["Color2"].default_value = (0, 0, 0, 1)
    nt.links.new(mp.outputs[0], ck.inputs["Vector"])
    wx = _node(nt, "ShaderNodeTexWave", -550, -150, wave_type="BANDS", bands_direction="X")
    wx.inputs["Scale"].default_value = 60.0
    wy = _node(nt, "ShaderNodeTexWave", -550, -350, wave_type="BANDS", bands_direction="Y")
    wy.inputs["Scale"].default_value = 60.0
    nt.links.new(mp.outputs[0], wx.inputs["Vector"])
    nt.links.new(mp.outputs[0], wy.inputs["Vector"])
    fib = _node(nt, "ShaderNodeMix", -300, -250, data_type="FLOAT")
    nt.links.new(ck.outputs["Fac"], fib.inputs["Factor"])
    nt.links.new(wx.outputs["Fac"], fib.inputs["A"])
    nt.links.new(wy.outputs["Fac"], fib.inputs["B"])
    col = _node(nt, "ShaderNodeMix", -150, 150, data_type="RGBA")
    col.inputs["A"].default_value = S.hexlin("#101214")
    col.inputs["B"].default_value = S.hexlin("#2a2e31")
    nt.links.new(ck.outputs["Fac"], col.inputs["Factor"])
    nt.links.new(col.outputs["Result"], p.inputs["Base Color"])
    rr = _node(nt, "ShaderNodeMapRange", -150, -50)
    rr.inputs["To Min"].default_value = 0.2
    rr.inputs["To Max"].default_value = 0.4
    nt.links.new(fib.outputs["Result"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], p.inputs["Roughness"])
    bp = _node(nt, "ShaderNodeBump", -150, -350)
    bp.inputs["Strength"].default_value = 0.3
    bp.inputs["Distance"].default_value = 0.0003
    nt.links.new(fib.outputs["Result"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


def _lam_block(name, z0, z1, mats, nx=480):
    """A slab of the wall from z0 to z1 (m from the inner surface), subdivided along x so it can bend.  Face materials:
    0 cut face (y = 0), 1 crack faces (interfaces), 2 inner skin (z = 0), 3 hidden sides.  UVs map the cut-face texture."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    xs = np.linspace(LAM_X[0], LAM_X[1], nx + 1)
    corners = [(0.0, z0), (LAM_D, z0), (LAM_D, z1), (0.0, z1)]
    cols = [[bm.verts.new((float(x), y, z)) for (y, z) in corners] for x in xs]
    def face(vs, mi):
        f = bm.faces.new(vs)
        f.material_index = mi
        for lp in f.loops:
            co = lp.vert.co
            lp[uvl].uv = ((co.x - LAM_X[0]) / LAM_P, co.z / WALL_T) if mi == 0 else (co.x / LAM_P, (co.y + co.z) / WALL_T)
        return f
    zface = lambda z: 2 if abs(z) < 1e-9 else (1 if z < WALL_T - 1e-6 else 3)
    for i in range(nx):
        a, b = cols[i], cols[i + 1]
        face([a[0], b[0], b[3], a[3]], 0)                  # cut face (normal -y)
        face([a[3], b[3], b[2], a[2]], zface(z1))          # top
        face([a[2], b[2], b[1], a[1]], 3)                  # back
        face([a[1], b[1], b[0], a[0]], zface(z0))          # bottom
    face(list(reversed(cols[0])), 3)
    face(cols[-1], 3)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _obj(name, bm, mats, smooth=False)
    return ob


def lam_opening(x, a, o):
    """Opening of a buckled delamination of half-length a and peak opening o, centred at x = 0 (cos^2 mode shape)."""
    if a <= 1e-5 or o <= 0:
        return np.zeros_like(x)
    u = np.clip(np.abs(x) / a, 0, 1)
    return o * np.cos(u * np.pi / 2) ** 2


def build_laminate(kw):
    """The inner 4-5 cm of the 127 mm wall, sawn open: three slabs split at the two delaminating interfaces.  Under the
    hoop compression of the dive the thin inner sub-laminate (9 plies) buckles away from the rest into the cabin side;
    a deeper interface only cracks.  a1/o1/a2/o2: [start, end] crack half-length and opening (m) over the shot."""
    img, mk = _lam_textures()
    mats = [mat_lam_cut(img, mk), mat_lam_fracture(), mat_lam_skin(), mat_simple("lam_dark", "#0c0d0e", 0.0, 0.5)]
    top = _lam_block("lam_wall", LAM_C2, WALL_T, mats)
    mid = _lam_block("lam_mid", LAM_C1, LAM_C2, mats)
    inner = _lam_block("lam_inner", 0.0, LAM_C1, mats)
    base = {o.name: np.array([v.co[:] for v in o.data.vertices]) for o in (mid, inner)}
    rng = np.random.default_rng(21)
    nb = 16                                                  # fibre tows bridging the opening crack (they snap one by one)
    bx = rng.uniform(-0.075, 0.075, nb)
    by = rng.uniform(0.0004, 0.004, nb)
    br = rng.uniform(0.00012, 0.00028, nb)
    snap = rng.uniform(0.0004, 0.0016, nb)
    fm = mat_simple("lam_tow", "#cfd2cc", 0.0, 0.55)
    tows = []
    for k in range(nb):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=br[k], radius2=br[k] * 0.8, depth=1.0)
        o = _obj(f"lam_tow{k}", bm, [fm], smooth=True)
        tows.append(o)
    lin = lambda ab, e: float(ab[0]) + (float(ab[1]) - float(ab[0])) * e
    A1, O1 = kw.get("a1", [0.0, 0.0]), kw.get("o1", [0.0, 0.0])
    A2, O2 = kw.get("a2", [0.0, 0.0]), kw.get("o2", [0.0, 0.0])
    cut = mats[0].node_tree.nodes

    def anim(s, t):
        e = s * s * (3 - 2 * s)
        a1, o1, a2, o2 = lin(A1, e), lin(O1, e), lin(A2, e), lin(O2, e)
        for o, deep_ in ((mid, False), (inner, True)):
            P = base[o.name].copy()
            d = lam_opening(P[:, 0], a2, o2) + (lam_opening(P[:, 0], a1, o1) if deep_ else 0.0)
            P[:, 2] -= d * (1.0 - P[:, 1] / LAM_D * 0.85)            # a blister: widest at the cut, closing deeper in
            o.data.vertices.foreach_set("co", P.ravel())
            o.data.update()
        cut["lam_a1"].outputs[0].default_value = a1
        cut["lam_a2"].outputs[0].default_value = a2
        cut["lam_o1"].outputs[0].default_value = o1
        tap = 1.0 - by / LAM_D * 0.85
        g1 = lam_opening(bx, a1, o1) * tap
        g2 = lam_opening(bx, a2, o2) * tap
        for k, o in enumerate(tows):
            gap = g1[k]
            vis = 0.00008 < gap < snap[k]
            o.hide_render = not vis
            ztop = LAM_C1 - g2[k] + 0.00005
            zbot = LAM_C1 - g2[k] - gap - 0.00005
            o.location = (bx[k], by[k], (ztop + zbot) / 2)
            o.scale = (1.0, 1.0, max(1e-5, ztop - zbot))
            o.rotation_euler = (0.0, 0.25 * math.sin(k * 2.3), 0.0)
    return [top, mid, inner] + tows, anim


def env_laminate(focus=(0.0, 0.0, 0.012), fstop=22.0):
    _hide_studio()
    _world_gradient("#0b2733", "#010304", strength=0.3)
    _light("lam_key", "AREA", (-0.10, -0.24, 0.12), (0.0, 0.0, 0.012), 1.0, "#fff7ee", 0.10)
    _light("lam_rake", "AREA", (0.28, -0.05, 0.03), (0.0, 0.0, 0.012), 0.6, "#ffffff", 0.03)
    _light("lam_fill", "AREA", (0.0, -0.30, -0.18), (0.0, 0.0, 0.0), 0.3, "#8fbccb", 0.3)
    _light("lam_under", "AREA", (-0.04, -0.10, -0.12), (0.02, 0.0, 0.0), 0.5, "#9cc4d0", 0.12)
    _deep_dof(focus, fstop)


# ------------------------------------------------------------------ build
def build(set="vessel", **kw):
    for name in list(bpy.data.materials.keys()):
        pass
    h_parts, anchors, flows = {}, {}, {}
    notes = set
    after = []
    animate_fns = []
    cam_fns = []
    mist = None
    if set in ("vessel", "compare", "car"):
        S.BG_TOP, S.BG_BOT, S.FLOOR_BASE, S.GRID_STRENGTH = kw.get("bg_top", "#22323a"), kw.get("bg_bot", "#05080a"), "#0a0f12", 0.0
        S.ENV_LO, S.ENV_HI = "#0b0d0e", "#8a9296"
    if set == "vessel" or set == "compare":
        p, a = build_vessel(cut=kw.get("cut"), delam=float(kw.get("delam", 0.0)), delam_glow=float(kw.get("delam_glow", 0.0)),
                            sensors=kw.get("sensors", True) and not kw.get("collapse"),
                            interior=kw.get("interior", True) and not kw.get("collapse"),
                            gauge_hot=tuple(kw.get("gauge_hot", ())))
        h_parts.update(p)
        anchors.update(a)
        if kw.get("arrows"):
            pts = []
            for i in range(9):
                x = -1.0 + 2.0 * i / 8
                for j in range(14):
                    t = 2 * math.pi * (j + 0.5 * (i % 2)) / 14
                    n = (0, math.cos(t), math.sin(t))
                    pts.append(((x, 0.905 * n[1], 0.905 * n[2]), n))
            for sgn in (1, -1):
                for th_ in (20, 50, 75):
                    for j in range(10 if th_ < 70 else 5):
                        t = 2 * math.pi * j / (10 if th_ < 70 else 5)
                        th = math.radians(th_)
                        n = (sgn * math.sin(math.radians(90 - th_)) * 0 + sgn * math.cos(th), math.sin(th) * math.cos(t), math.sin(th) * math.sin(t))
                        c = (sgn * RING_X1, 0, 0)
                        pts.append(((c[0] + 0.905 * n[0], 0.905 * n[1], 0.905 * n[2]), n))
            am = mat_simple("arrow", "#bfe9f2", 0.0, 0.3, Emission_Color=S.hexlin("#7fd3e8"), Emission_Strength=1.2)
            L = float(kw.get("arrow_len", 0.32))
            if kw.get("arrows_dir") == "out":            # pulled apart: arrows start at the skin and point outward
                pts = [((p[0] + n[0] * (L + 0.04), p[1] + n[1] * (L + 0.04), p[2] + n[2] * (L + 0.04)), (-n[0], -n[1], -n[2]))
                       for p, n in pts]
            arr = pressure_arrows("pressure_arrows", pts, L, am)
            h_parts["arrows"] = [arr]
            animate_fns.append(arrow_anim(arr, float(kw.get("arrows_from", 1.0)), float(kw.get("arrows_to", 1.0)),
                                          float(kw.get("arrows_pulse", 0.0)), kw.get("arrows_curve", "ramp")))
        if set == "compare":
            ti = mat_titanium("titanium_sphere")
            cutm = mat_simple("ti_sphere_cut", "#a7a29a", 1.0, 0.18)
            prof = []
            for k in range(25):
                th = math.radians(180 - 180 * k / 24)
                prof.append((1.05 * math.cos(th), 1.05 * math.sin(th)))
            for k in range(25):
                th = math.radians(180 * k / 24)
                prof.append((0.96 * math.cos(th), 0.96 * math.sin(th)))
            sph = lathe_arc("ti_sphere", prof, [ti, cutm], *((205.0, 475.0) if kw.get("sphere_cut") else (None, None)))
            sph.data.transform(Matrix.Translation((0, float(kw.get("sphere_y", -3.2)), 0)))
            h_parts["sphere"] = [sph]
            sy = float(kw.get("sphere_y", -3.2))
            anchors["sphere"] = (0, sy, 1.05)
            if kw.get("sphere_arrows"):
                pts = []
                for i in range(7):
                    el = math.radians(-75 + 150 * i / 6)
                    nn = max(4, int(16 * math.cos(el)))
                    for j in range(nn):
                        az = 2 * math.pi * (j + 0.5 * (i % 2)) / nn
                        n = (math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))
                        pts.append(((1.06 * n[0], sy + 1.06 * n[1], 1.06 * n[2]), n))
                am2 = mat_simple("arrow2", "#bfe9f2", 0.0, 0.3, Emission_Color=S.hexlin("#7fd3e8"), Emission_Strength=1.2)
                arr2 = pressure_arrows("sphere_arrows", pts, 0.3, am2)
                h_parts["sphere_arrows"] = [arr2]
                animate_fns.append(arrow_anim(arr2, float(kw.get("arrows_from", 1.0)), float(kw.get("arrows_to", 1.0)),
                                              float(kw.get("arrows_pulse", 0.0))))
            sin_ = kw.get("sphere_in")                  # [t0, t1]: the sphere rises into frame from 2.5 m below
            if sin_:
                def _sin(s, t, sph=sph, sin_=sin_, arr=h_parts.get("sphere_arrows", [None])[0]):
                    k = max(0.0, min(1.0, (t - T0 - sin_[0]) / max(1e-3, sin_[1] - sin_[0])))
                    k = k * k * (3 - 2 * k)
                    sph.location.z = -2.5 * (1 - k)
                    if arr is not None:
                        arr.location.z = sph.location.z
                animate_fns.append(_sin)
            if kw.get("hide_vessel"):
                for k_ in list(h_parts):
                    if k_ not in ("sphere", "sphere_arrows"):
                        for o in h_parts[k_]:
                            o.hide_render = True
            slide = kw.get("slide_in")                  # [t0, t1, dy]: the cylinder slides in beside the sphere
            if slide:
                movers = [o for k_, v in h_parts.items() if k_ not in ("sphere", "sphere_arrows") for o in v]
                for o in movers:
                    o.hide_render = False

                def _slide(s, t, movers=movers, slide=slide):
                    k = max(0.0, min(1.0, (t - T0 - slide[0]) / max(1e-3, slide[1] - slide[0])))
                    k = k * k * (3 - 2 * k)
                    for o in movers:
                        o.location.y = slide[2] * (1 - k)
                animate_fns.append(_slide)
    if set == "vessel" and kw.get("env") == "deep":
        mist = DEEP_MIST
        after.append(lambda: env_deep(sub_lights=False, fill=float(kw.get("fill", 1.0))))
        rise = float(kw.get("rise", 0.0))
        h_parts["snow"], _snow0 = deep_snow(rise=rise, hull="vessel")
        cam_fns.append(_snow0)
    if set == "vessel" and kw.get("assemble"):          # [t0, t1]: rings + domes slide onto the cylinder ends
        asm = kw["assemble"]
        fwd = [o for k_ in ("ring_fwd", "dome_fwd", "viewport") for o in h_parts.get(k_, [])] + [h_parts["glue"][0]] if "glue" in h_parts else []
        aft = [o for k_ in ("ring_aft", "dome_aft") for o in h_parts.get(k_, [])] + ([h_parts["glue"][1]] if "glue" in h_parts else [])
        if kw.get("env") != "deep":                     # each end rides in on its own stand (nothing hangs in the air)
            rr = math.sqrt(DOME_RO ** 2 - (1.78 - 0.06 - RING_X1) ** 2) + 0.002
            sf = lab_stand(xs=(1.78,), r=rr, name="dome_stand_f")
            sa = lab_stand(xs=(-1.78,), r=rr, name="dome_stand_a")
            h_parts["dome_stands"] = sf + sa
            fwd, aft = fwd + sf, aft + sa

        def _asm(s, t, fwd=fwd, aft=aft, asm=asm):
            k = max(0.0, min(1.0, (t - T0 - asm[0]) / max(1e-3, asm[1] - asm[0])))
            k = k * k * (3 - 2 * k)
            for o in fwd:
                o.location.x = 1.2 * (1 - k)
            for o in aft:
                o.location.x = -1.2 * (1 - k)
        animate_fns.append(_asm)
    if set == "sub":
        cut = bool(kw.get("cut", False))
        p, a = build_vessel(cut="half" if cut else None, sensors=kw.get("sensors", False), interior=cut,
                            delam=float(kw.get("delam", 0.0)))
        h_parts.update(p)
        anchors.update(a)
        p2, a2 = build_exterior(cut=cut)
        h_parts.update(p2)
        anchors.update(a2)
        if kw.get("cradle", True):
            h_parts["cradle"] = cradle()
            anchors["cradle"] = (0.75, -0.5, -0.92)
        env = kw.get("env", "deep")
        if env == "deep":
            mist = dict(DEEP_MIST, depth=float(kw.get("vis", DEEP_MIST["depth"])))

            def _deep():
                env_deep(sub_lights=kw.get("lights", True), fill=float(kw.get("fill", 1.0)))
            after.append(_deep)
            rise = float(kw.get("rise", 0.0))          # m/s the sub moves up (+) or down (-) -> the water streams the other way
            h_parts["snow"], _snow = deep_snow(rise=rise, hull="sub")
            cam_fns.append(_snow)
            if kw.get("bubbles"):                      # rising: a few bubbles stream down past the sub
                bub, _bub = bubbles(rel=-float(kw["bubbles"]), hull="sub")
                h_parts["bubbles"] = bub
                cam_fns.append(_bub)
        elif env == "lot":
            after.append(lambda: env_lot(kw))
            h_parts.update(lot_props())
            dn = kw.get("daynight")                    # period s: the sun swings bright / dim (warm day, cold night)
            if dn:
                def _dn(s, t, dn=float(dn)):
                    if LOT_SUN:
                        w = 0.5 + 0.5 * math.cos(2 * math.pi * (t - T0) / dn)
                        ld = LOT_SUN[0].data
                        ld.energy = float(kw.get("sun", 1.4)) * (0.12 + 0.88 * w)
                        ld.color = (0.75 + 0.25 * w, 0.82 + 0.12 * w, 1.0 - 0.1 * w)
                animate_fns.append(_dn)
        # the whole sub can bob / shift (cradle pop) through "move": [[t, dx, dz], ...] (shot seconds)
        mv = kw.get("move")
        if mv:
            hull_objs = [o for k_, v in h_parts.items() if k_ in ("carbon", "ring_fwd", "ring_aft", "dome_fwd", "dome_aft", "viewport", "glue", "gauges", "acoustic", "deck") for o in v]
            for o in hull_objs:
                o.location = (0, 0, 0)

            def _mv(s, t, hull_objs=hull_objs, mv=mv):
                tl = t - T0
                x = np.interp(tl, [m[0] for m in mv], [m[1] for m in mv])
                z = np.interp(tl, [m[0] for m in mv], [m[2] for m in mv])
                for o in hull_objs:
                    o.location = (x, 0, z)
            animate_fns.append(_mv)
    if set == "surface":
        oc = ocean_mesh()
        h_parts["ocean"] = [oc]
        sh = ship(float(kw.get("ship_x", 0.0))) if kw.get("ship", True) else []   # ship=False: open sea, no vessel
        h_parts["ship"] = sh
        anchors["ship"] = (5.0, 0.0, 15.0)
        root = bpy.data.objects.new("ship_root", None)
        bpy.context.scene.collection.objects.link(root)
        for o in sh:
            o.parent = root
        base = np.empty(len(oc.data.vertices) * 3, np.float32)
        oc.data.vertices.foreach_get("co", base)
        base = base.reshape(-1, 3)
        mist = {"color": kw.get("haze", "#8c9aa1"), "start": 60.0, "depth": 900.0, "max": float(kw.get("haze_max", 0.85)), "falloff": "LINEAR"}

        def _surf():
            _hide_studio()
            _world_gradient(kw.get("sky_top", "#7d8c95"), kw.get("sky_bot", "#1b2a31"), kw.get("horizon", "#aab4b8"), strength=1.0)
            _light("sun", "SUN", (0, 0, 10), (-0.4, 0.6, 0), float(kw.get("sun", 2.2)), kw.get("sun_col", "#f2ece2"), 8.0)
        after.append(_surf)

        def _waves(s, t, oc=oc, base=base, root=root):
            P = base.copy()
            P[:, 2] = wave_height(P[:, 0], P[:, 1], t) * float(kw.get("swell", 1.0))
            oc.data.vertices.foreach_set("co", P.ravel())
            oc.data.update()
            mp = oc.active_material.node_tree.nodes.get("wave_map")
            if mp:
                mp.inputs["Location"].default_value = (t * 0.35, t * 0.12, t * 0.08)
            sx = float(kw.get("ship_x", 0.0))
            hz = wave_height(np.array([sx, sx + 25.0, sx - 25.0]), np.zeros(3), t) * float(kw.get("swell", 1.0))
            root.location.z = float(hz[0]) * 0.6
            root.rotation_euler.y = math.atan2(float(hz[2] - hz[1]), 50.0) * 0.6
            root.rotation_euler.x = 0.012 * math.sin(t * 0.7)
        animate_fns.append(_waves)
    if set == "seafloor":
        fl = seafloor()
        h_parts["seafloor"] = [fl]
        dp = debris()
        h_parts.update(dp)
        settle([o for v in dp.values() for o in v], fl, {"debris_ring": 0.25, "tail_cone": 0.12, "debris_skid": 0.03})
        anchors["debris_tail"] = (3.0, 0.5, 1.3)
        anchors["debris_ring"] = (-2.5, -2.8, 0.8)
        anchors["debris_skid"] = (-0.5, 2.6, 0.15)
        h_parts["snow"], _snow2 = deep_snow(current=(0.06, 0.02), sink=0.02, n_far=9000, half_far=(7.0, 7.0, 3.2), ahead_far=7.0)
        mist = dict(DEEP_MIST, start=1.0, depth=40.0)

        def _sf():
            _hide_studio()
            w = _world_gradient("#0b3343", "#010406", strength=0.45)
            _water_volume(w, density=0.03)
            _deep_dof((0.0, 0.0, 0.3), 2.8)
            _light("rov_key", "SPOT", (9.0, -7.0, 6.5), (0.0, 0.0, 0.0), 7000, "#fff0d8", 1.5, 95, 1.0)
            _light("rov_fill", "SPOT", (-4.0, -9.0, 5.0), (0.0, 0.0, 0.0), 2500, "#e8f0ff", 1.5, 100, 1.0)
            _light("deep_fill", "AREA", (0, 0, 9), (0, 0, 0), 120, "#5f9fb3", size=12)
        after.append(_sf)

        cam_fns.append(_snow2)
    if set == "laminate":                              # macro of the carbon wall delaminating (L39)
        lam, lam_anim = build_laminate(kw)
        h_parts["carbon"] = lam
        animate_fns.append(lam_anim)
        after.append(lambda: env_laminate(tuple(kw.get("focus", (0.0, 0.0, 0.012))), float(kw.get("fstop", 22.0))))
    if set == "car":
        load = kw.get("load", "car")
        z0 = float(kw.get("post_h", 1.25 if load == "car" else 0.12))
        h_parts.update(car_on_post(load, float(kw.get("post_w", 0.015 if load == "car" else 0.01)), z0))
        anchors["car"] = (0, 0, z0 + 0.9)
        anchors["patch"] = (0, 0, 0.0)
        anchors["post_top"] = (0, 0, z0)
        anchors["kg"] = (0, 0, z0 + 0.04)
        drop = kw.get("drop")                          # [t0, t1]: the car / weight is lowered onto the post from above
        if drop:
            movers = h_parts.get("car", []) + h_parts.get("kg", [])

            def _drop(s, t, movers=movers, drop=drop):
                k = max(0.0, min(1.0, (t - T0 - drop[0]) / max(1e-3, drop[1] - drop[0])))
                k = 1 - (1 - k) ** 3
                for o in movers:
                    o.location.z = float(drop[2] if len(drop) > 2 else 2.5) * (1 - k)
            animate_fns.append(_drop)
        pin = kw.get("plates_in")                      # [t0, t1]: the 50 kg plates land one by one
        if pin and "plates" in h_parts:
            def _pin(s, t, pl=h_parts["plates"], pin=pin):
                tl = t - T0
                for i, o in enumerate(pl):
                    ti_ = pin[0] + (pin[1] - pin[0]) * i / len(pl)
                    k = max(0.0, min(1.0, (tl - ti_) / 0.22))
                    o.hide_render = tl < ti_
                    o.location.z = 0.6 * (1 - k) ** 2
            animate_fns.append(_pin)
    # strain gauges that light up: "gauge_hot_at": [[t, [indexes]], ...] (cumulative), "gauge_seq": [t0, t1] all 8 in turn
    gha, gsq = kw.get("gauge_hot_at"), kw.get("gauge_seq")
    if (gha or gsq) and "gauges" in h_parts:
        m_hot, m_cold = bpy.data.materials["gauge_hot"], bpy.data.materials["polyimide"]
        gobs = {k: bpy.data.objects.get(f"gauge{k}") for k in range(len(GAUGES))}

        def _gh(s, t, gha=gha, gsq=gsq, gobs=gobs):
            tl = t - T0
            on = {*kw.get("gauge_hot", ())}
            for tt, idx in (gha or []):
                if tl >= float(tt):
                    on |= {*idx}
            if gsq:
                n = int(len(gobs) * (tl - gsq[0]) / max(1e-3, gsq[1] - gsq[0])) + (1 if tl >= gsq[0] else 0)
                on |= {*range(max(0, min(len(gobs), n)))}
            for k, o in gobs.items():
                if o is not None:
                    want = m_hot if k in on else m_cold
                    if o.data.materials[0] is not want:
                        o.data.materials[0] = want
        animate_fns.append(_gh)
    aha = kw.get("acoustic_hot_at")                    # t: the acoustic sensors glow (they heard it)
    if aha is not None and "acoustic" in h_parts:
        m_ah = mat_simple("acoustic_hot", "#b8bcbe", 1.0, 0.22, Emission_Color=S.hexlin("#5fd0ff"), Emission_Strength=0.0)
        bodies = [o for o in h_parts["acoustic"] if o.name.startswith("acoustic") and o.name[8:].isdigit()]
        for o in bodies:
            o.data.materials[0] = m_ah
        em = m_ah.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]

        def _ah(s, t, aha=float(aha), em=em):
            dt = t - T0 - aha
            em.default_value = 0.0 if dt < 0 else 3.0 * (0.35 + 0.65 * math.exp(-dt / 0.5))
        animate_fns.append(_ah)
    sin2 = kw.get("sensors_in")                        # [t0, t1]: gauges + acoustic sensors appear one after another
    if sin2:
        groups = {}
        for o in h_parts.get("gauges", []) + h_parts.get("acoustic", []):
            key = o.name.split("_")[0]
            groups.setdefault(key, []).append(o)
        keys = sorted(groups, key=lambda k_: (k_.startswith("acoustic"), k_))
        for o in sum(groups.values(), []):
            o.hide_render = True

        def _sin2(s, t, groups=groups, keys=keys, sin2=sin2):
            tl = t - T0
            for i, k_ in enumerate(keys):
                show = tl >= sin2[0] + (sin2[1] - sin2[0]) * i / max(1, len(keys) - 1)
                for o in groups[k_]:
                    o.hide_render = not show
        animate_fns.append(_sin2)
    br = kw.get("breathe")                             # {"c": carbon radial strain, "ti": titanium, "period": s}: the joint
    if br and "carbon" in h_parts:                     # squeezed and released (amplitudes exaggerated - the card says so)
        carb = h_parts["carbon"] + h_parts.get("gauges", []) + h_parts.get("acoustic", [])
        tit = [o for k_ in ("ring_fwd", "ring_aft", "dome_fwd", "dome_aft", "viewport", "glue") for o in h_parts.get(k_, [])]

        def _br(s, t, carb=carb, tit=tit, br=br):
            w = 0.5 - 0.5 * math.cos(2 * math.pi * (t - T0) / float(br.get("period", 2.4)))
            sc, st = 1.0 - float(br.get("c", 0.012)) * w, 1.0 - float(br.get("ti", 0.003)) * w
            dz = -(1.0 - sc) * R_OUT                   # the squeezed hull settles: its bottom stays on the stand saddles
            for o in carb:
                o.scale = (1.0 - 0.3 * float(br.get("c", 0.012)) * w, sc, sc)
                o.location.z = dz
            for o in tit:
                o.scale = (1.0, st, st)
                o.location.z = dz
        animate_fns.append(_br)
    gg = kw.get("glue_glow")                           # [t0, t1]: the epoxy bond line lights up
    if gg and "glue" in h_parts:
        m_g = mat_simple("epoxy_glow", "#a8884a", 0.0, 0.5, Emission_Color=S.hexlin("#ffb347"), Emission_Strength=0.0)
        for o in h_parts["glue"]:
            o.data.materials[0] = m_g
            if len(o.data.materials) > 1:
                o.data.materials[1] = m_g
        emg = m_g.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]

        def _gg(s, t, gg=gg, emg=emg):
            k = max(0.0, min(1.0, (t - T0 - gg[0]) / max(1e-3, gg[1] - gg[0])))
            emg.default_value = 2.2 * k * k * (3 - 2 * k)
        animate_fns.append(_gg)
    # collapse animation: hero_args "collapse": [t_start, t_end] or [t_start, t_end, k_from, k_to] (k 0..0.35 = the
    # local dent, 0.35..1 = the whole hull crushes); "rewind": [t0, t1] plays it backwards
    col = kw.get("collapse")
    if col and "carbon" in h_parts:
        f = collapse_fn(h_parts["carbon"])
        rigid = [o for k_ in ("ring_fwd", "ring_aft", "dome_fwd", "dome_aft", "viewport", "glue") for o in h_parts.get(k_, [])]
        rew = kw.get("rewind")

        def _col(s, t, f=f, col=col, rigid=rigid, rew=rew):
            tl = t - T0
            k = (tl - col[0]) / max(1e-3, col[1] - col[0])
            if rew:
                k = 1.0 - (tl - rew[0]) / max(1e-3, rew[1] - rew[0]) if tl >= rew[0] else k
            k = max(0.0, min(1.0, k))
            if len(col) == 4:
                k = col[2] + (col[3] - col[2]) * k
            f(k)
            cr = max(0.0, (k - 0.35) / 0.65)
            cr = cr * cr * (3 - 2 * cr)                   # the same easing as the carbon's crush
            for o in rigid:                               # titanium stays rigid and rides on the shortening carbon ends
                sx = 1.0 if o.name.startswith(("ring_fwd", "dome_fwd", "viewport", "glue_fwd")) else -1.0
                o.location = (-sx * 0.18 * cr * CX, 0, 0)
        animate_fns.append(_col)
    # delamination that grows during the shot: "delam_grow": [t0, t1]
    dg = kw.get("delam_grow")
    if dg:
        mats = [m for m in bpy.data.materials if m.name.startswith("carbon_sec") and m.node_tree.nodes.get("delam_band")]
        full = float(kw.get("delam", 1.0))

        def _dg(s, t, mats=mats, dg=dg, full=full):
            tl = t - T0
            k = max(0.02, min(1.0, (tl - dg[0]) / max(1e-3, dg[1] - dg[0]))) * full
            for m in mats:
                nb = m.node_tree.nodes["delam_band"]
                nb.inputs["From Max"].default_value = 0.0045 * max(0.05, k)
                nl = m.node_tree.nodes["delam_len"]
                half = 0.45 * k
                nl.inputs["From Min"].default_value = max(0.0, half - 0.03)
                nl.inputs["From Max"].default_value = half + 1e-4
        animate_fns.append(_dg)
    # a bang: the hull rings - "bang": t (shot seconds): the delam / gauge glow flashes, every hull part shivers 2 mm
    bang = kw.get("bang")
    if bang is not None and "carbon" in h_parts:
        hull_objs = [o for k_ in ("carbon", "ring_fwd", "ring_aft", "dome_fwd", "dome_aft", "viewport", "glue", "gauges", "acoustic") for o in h_parts.get(k_, [])]
        flash = [m for m in bpy.data.materials if m.name in ("gauge_hot",)]

        def _bang(s, t, hull_objs=hull_objs, bang=float(bang)):
            dt = t - T0 - bang
            a = 0.0 if dt < 0 else 0.004 * math.exp(-dt / 0.12) * math.sin(dt * 2 * math.pi * 23)
            for o in hull_objs:
                o.location.z = a
        animate_fns.append(_bang)

    # ---- what holds what (engine/blender/gapcheck.py): ground surfaces, and parts free in water (with the reason)
    free, ground, floor_z, embed_ok = {}, [], None, {}
    deep = kw.get("env") == "deep" or (set == "sub" and kw.get("env", "deep") == "deep")
    if set in ("vessel", "compare") and not deep:        # lab: the hull (and the sphere) stand on shop stands on the floor
        floor_z = -1.30 if set == "compare" else -1.09
        h_parts["stand"] = lab_stand(floor=floor_z)
        if set == "compare":
            sph_st = lab_stand(xs=(0.0,), r=1.05, name="sphere_stand", floor=floor_z)
            for o in sph_st:
                o.data.transform(Matrix.Translation((0, float(kw.get("sphere_y", -3.2)), 0)))
            h_parts["sphere_stand"] = sph_st
            if kw.get("hide_vessel"):                    # the vessel's stands go with the vessel
                for o in h_parts["stand"]:
                    o.hide_render = True
    if deep:
        for k_ in ("carbon", "fairing"):
            if k_ in h_parts:
                free[k_] = "submerged: a neutrally buoyant submersible in open water"
    if "snow" in h_parts:
        free["snow"] = "marine snow: particles drifting in the water"
    if "bubbles" in h_parts:
        free["bubbles"] = "gas bubbles streaming through the water"
    for k_ in ("arrows", "sphere_arrows"):
        if k_ in h_parts:
            free[k_] = "pressure arrows: a diagram graphic, not an object"
    if set == "surface":
        ground.append("ocean")
    if set == "seafloor":
        ground.append("seafloor")
    if set == "sub" and kw.get("env") == "lot":
        ground.append("ground")
        embed_ok["snowpiles"] = "snow mounds: each mound's lower half is below the asphalt, leaving a low heap"
    if set == "car":
        floor_z = -0.2
    clip = {"surface": (0.5, 4000.0), "car": (0.005, 200.0), "laminate": (0.004, 20.0)}.get(set, (0.02, 400.0))

    def _clip(clip=clip):                               # the far ship / the macro post must never be cut by the camera
        cam = bpy.context.scene.camera
        if cam:
            cam.data.clip_start, cam.data.clip_end = clip
    after.append(_clip)
    h = K.hero_dict(h_parts, shell=[], modules=[], spin={}, anchors=anchors, flows=flows, notes=notes)
    if set == "surface":
        embed_ok["ocean"] = "sea surface: the ship's hull floats in the water up to its waterline"
    if set == "seafloor":
        embed_ok["seafloor"] = "sediment: wreckage sinks into the soft seafloor"
    self_group = {}
    if set == "laminate":
        self_group["carbon"] = "the plies of the wall separate on purpose (delamination): checked against other objects only"
        free["carbon"] = "a macro section of the hull wall: the rest of the hull continues outside the frame"
    elif kw.get("collapse") and "carbon" in h_parts:
        self_group["carbon"] = "the carbon hull collapses on purpose: its layers are checked against other objects only"
    elif (kw.get("delam_grow") or kw.get("delam")) and "carbon" in h_parts:
        self_group["carbon"] = "the carbon layers separate on purpose: checked against other objects only"
    elif "carbon" in h_parts:
        self_group["carbon"] = "one bonded 127 mm laminate wall (12 ply shells only for the layered look): checked against other objects only"
    h["free"], h["ground"], h["floor_z"], h["embed_ok"] = free, ground, floor_z, embed_ok
    h["self_group"] = self_group
    if animate_fns:
        def animate(s, t, fns=tuple(animate_fns)):
            for fn in fns:
                fn(s, t)
        h["animate"] = animate
    if cam_fns:                                          # particles that fill the camera's view: placed after the camera moves
        def post_camera(s, t, fns=tuple(cam_fns)):
            for fn in fns:
                fn(s, t)
        h["post_camera"] = post_camera
    if after:
        def _after(fns=tuple(after)):
            for fn in fns:
                fn()
        h["after_studio"] = _after
    h["mist"] = mist
    h["no_contact_shadow"] = set != "vessel" and set != "compare" and set != "car"
    return h


# ------------------------------------------------------------------ winter parking lot
LOT_G = -2.1                                             # parking-lot asphalt height under the trailer


def lot_props():
    asphalt, p = principled("asphalt", "#2b2c2c", 0.0, 0.92)
    nt = _nt(asphalt)
    tc = _node(nt, "ShaderNodeTexCoord", -900, 0)
    nz = _node(nt, "ShaderNodeTexNoise", -700, 0)
    nz.inputs["Scale"].default_value = 40.0
    nz.inputs["Detail"].default_value = 12.0
    nt.links.new(tc.outputs["Object"], nz.inputs[0])
    bp = _node(nt, "ShaderNodeBump", -400, -150)
    bp.inputs["Strength"].default_value = 0.4
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    snowm = mat_simple("snow_pile", "#e9eef0", 0.0, 0.7, Subsurface_Weight=0.3)
    paint = mat_simple("line_paint", "#d8d3b8", 0.0, 0.8)
    G = LOT_G                                                # asphalt surface
    props = {"ground": [K.box((0, 0, G - 0.05), (60, 60, 0.1), "asphalt", asphalt)]}
    lines = [K.box((x, 4.2, G + 0.0025), (0.12, 5.0, 0.005), f"pline{x}", paint) for x in (-7.5, -4.5, 4.5, 7.5)]
    props["lines"] = lines
    rng = np.random.default_rng(4)
    piles = []
    for k in range(9):
        c = Vector((rng.uniform(-14, 14), rng.choice([-7.5, 8.5]) + rng.uniform(-1, 1), G))
        s_ = K.sphere(tuple(c), rng.uniform(0.8, 1.8), f"snowpile{k}", snowm)
        s_.data.transform(Matrix.Translation(c) @ Matrix.Diagonal((1.6, 1.0, 0.45, 1.0)) @ Matrix.Translation(-c))  # a low heap on the asphalt
        piles.append(s_)
    props["snowpiles"] = piles
    steel = mat_simple("trailer_steel", "#3b4246", 0.8, 0.5)
    tire = mat_simple("tire", "#151617", 0.0, 0.8)
    # trailer: two beams right under the sub's skids (skid bottoms at z -1.38), on two axles of wheels on the asphalt
    top, r = -1.38, (-1.38 - 0.10 - G) / 2
    tr = [K.join([K.box((0, y, top - 0.05), (6.4, 0.16, 0.10), f"trailer_beam{y}", steel)]
                 + [K.cylinder((x, y - 0.13, G + r), (x, y + 0.13, G + r), r, f"wheel{x}{y}", tire) for x in (-1.6, -0.6)],
                 f"trailer_side{y}") for y in (0.56, -0.56)]
    props["trailer"] = tr
    return props


LOT_SUN = []


def env_lot(kw):
    _hide_studio()
    _world_gradient(kw.get("sky_top", "#9aa6ad"), kw.get("sky_bot", "#4a5156"), kw.get("horizon", "#b9c0c2"), strength=0.9)
    LOT_SUN.append(_light("sun_lot", "SUN", (0, 0, 10), (-0.5, -0.2, -1.0), float(kw.get("sun", 1.4)), kw.get("sun_col", "#e6ecf2"), 14.0))


# ------------------------------------------------------------------ car on a thumbnail-sized post
def car_on_post(load="car", post_w=0.015, z0=1.25):
    """A small hatchback (3.7 x 1.7 x 1.45 m) resting on a 1.5 cm square steel post: the load of ~400 kg/cm2 over a
    thumbnail-sized patch is about a small car's weight.  load = "kg" (one 1 kg steel weight on a 1 cm post) |
    "plates" (the 1 kg weight plus eight 50 kg steel plates = 401 kg) | "car"."""
    steel = mat_simple("post_steel", "#c8cacb", 1.0, 0.18)
    parts = {}
    if load == "car":
        paint = mat_simple("car_paint", "#7c1d1a", 0.55, 0.28, Coat_Weight=1.0, Coat_Roughness=0.05)
        glass = mat_simple("car_glass", "#0a1013", 0.0, 0.03, Coat_Weight=1.0, Coat_Roughness=0.0)
        tire = mat_simple("car_tire", "#141516", 0.0, 0.82)
        rim = mat_simple("car_rim", "#a9adae", 1.0, 0.22)
        trim = mat_simple("car_trim", "#121314", 0.2, 0.6)
        base = z0 + 0.02                                  # the underbody rests on the post's top plate
        prof = [(-1.85, 0.20), (-1.86, 0.62), (-1.80, 0.80), (-1.62, 0.95), (-1.48, 1.36), (-1.25, 1.44), (0.2, 1.45),
                (0.55, 1.40), (1.12, 0.98), (1.72, 0.86), (1.87, 0.70), (1.88, 0.42), (1.82, 0.20), (1.45, 0.08),
                (-1.45, 0.08)]
        prof = [(x, z - 0.08) for x, z in prof]           # underbody at 0
        bm = bmesh.new()
        f0 = bm.faces.new([bm.verts.new((x, -0.84, base + z)) for x, z in prof])
        ext = bmesh.ops.extrude_face_region(bm, geom=[f0])
        bmesh.ops.translate(bm, vec=(0, 1.68, 0), verts=[e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        body = _obj("car_body", bm, [paint], smooth=False)
        bv = body.modifiers.new("bevel", "BEVEL")
        bv.width, bv.segments, bv.limit_method = 0.09, 4, "ANGLE"
        ws = body.modifiers.new("ws", "WEIGHTED_NORMAL")
        bpy.context.view_layer.objects.active = body
        for m in body.modifiers:
            bpy.ops.object.modifier_apply(modifier=m.name)
        gp = [(-1.55, 0.98), (-1.40, 1.33), (-1.22, 1.40), (0.18, 1.41), (0.50, 1.36), (1.0, 0.99)]
        gp = [(x, z - 0.08) for x, z in gp]
        bm = bmesh.new()
        f0 = bm.faces.new([bm.verts.new((x, -0.846, base + z)) for x, z in gp])
        ext = bmesh.ops.extrude_face_region(bm, geom=[f0])
        bmesh.ops.translate(bm, vec=(0, 1.692, 0), verts=[e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        win = _obj("car_glass", bm, [glass], smooth=False)
        grp = [body, win]
        for x in (1.22, -1.22):
            for y in (0.74, -0.74):
                grp.append(K.cylinder((x, y - 0.11, base + 0.25), (x, y + 0.11, base + 0.25), 0.31, f"tyre{x}{y}", tire, steps=48))
                grp.append(K.cylinder((x, y * 1.15, base + 0.25), (x, y * 1.165, base + 0.25), 0.19, f"rim{x}{y}", rim, steps=48))
        for x in (1.86, -1.84):                           # bumpers
            grp.append(K.box((x, 0, base + 0.30), (0.08, 1.6, 0.16), f"bumper{x}", trim))
        parts["car"] = [K.join(grp, "car")]               # one assembly: body, glass, wheels
        plate = K.box((0, 0, z0 + 0.01), (0.6, 0.4, 0.02), "post_plate", steel)   # welded on the post top
    else:
        iron = mat_simple("weight_iron", "#3d3f41", 0.9, 0.55)
        plate = K.box((0, 0, z0 + 0.004), (0.07, 0.07, 0.008), "post_plate", steel)
        top = z0 + 0.008
        kg = K.cylinder((0, 0, top), (0, 0, top + 0.054), 0.0275, "weight_1kg", iron, steps=48)
        parts["kg"] = [kg]
        if load == "plates":
            pl = []
            zb = top + 0.054
            for i in range(8):                          # 50 kg steel disc: r 16 cm, 8 cm thick (6.4 L)
                pl.append(K.cylinder((0, 0, zb + 0.08 * i + 0.001), (0, 0, zb + 0.08 * (i + 1)), 0.16, f"plate50_{i}", iron, steps=64))
            parts["plates"] = pl
    post = K.box((0, 0, z0 / 2), (post_w, post_w, z0), "post", steel)            # stands on the base plate
    parts["post"] = [post, plate]
    base = K.box((0, 0, -0.1), (1.2, 1.2, 0.2), "steel_base", mat_simple("base_steel", "#2c3236", 0.85, 0.38))
    patch = K.box((0, 0, 0.0005), (post_w + 0.004, post_w + 0.004, 0.001), "patch", mat_emit("patch_glow", "#ff8a5c", 6.0))
    parts["patch"] = [patch]
    parts["block"] = [base]
    return parts
