"""Set "sea": the Atlantic off Florida.

  mode "float"   a spent booster after an earlier flight, floating upright in the swell (spar mode: the heavy aft end
                 down, the empty forward end standing about 9 m out of the water), its main parachute spread on the
                 water beside it - this is how the boosters were recovered and inspected after every flight
  mode "seabed"  1986: a curved piece of the right booster's case from the failed aft field joint lying on the sandy
                 bottom, the burned-through hole in it at the joint; a recovery sling is fastened to it and it is lifted
                 off the bottom (lift 0..1)

Physics kept: a floating booster rides the swell and rocks slowly (it is a 45 m spar: it heaves little); the parachute,
waterlogged, lies on the surface and follows the waves; on the bottom, sand and fine particles drift in the current and
a cloud of silt rises where the piece leaves the sand.
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L
import stack as ST

WAVES = [(60.0, 0.6, 0.2, 0.0), (27.0, 0.25, 1.0, 1.3), (12.0, 0.08, -0.6, 2.6), (6.0, 0.03, 2.0, 0.4)]


def wave_height(x, y, t):
    h = np.zeros_like(x, dtype=float)
    for Lw, A, d, ph in WAVES:
        k = 2 * math.pi / Lw
        w = math.sqrt(9.81 * k)
        h += A * np.sin(k * (x * math.cos(d) + y * math.sin(d)) - w * t + ph)
    return h


def ocean(size=700.0, n=180):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=size / 2)
    m, p = L.principled("atlantic", "#0b3a4a", 0.0, 0.06)
    L._set(p, "Specular IOR Level", 0.6)
    nt = m.node_tree
    tc = L._node(nt, "ShaderNodeTexCoord", -900, -200)
    mp = L._node(nt, "ShaderNodeMapping", -700, -200)
    mp.name = "wave_map"
    nt.links.new(tc.outputs["Object"], mp.inputs[0])
    nz = L._node(nt, "ShaderNodeTexNoise", -500, -200)
    nz.inputs["Scale"].default_value = 0.9
    nz.inputs["Detail"].default_value = 10.0
    nt.links.new(mp.outputs[0], nz.inputs[0])
    bp = L._node(nt, "ShaderNodeBump", -250, -200)
    bp.inputs["Strength"].default_value = 0.35
    bp.inputs["Distance"].default_value = 0.25
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    return L.from_bm("ocean", bm, m)


def build_float(M, **_):
    parts, free, embed = {}, {}, {}
    oc = ocean()
    parts["ocean"] = [oc]
    # the spent booster: case with the forward skirt, nose cone and frustum gone (they separated for the parachutes)
    prof = [(r, z) for r, z in ST.srb_profile() if z <= 39.7]
    prof = prof + [(ST.R_SRB - 0.03, 39.7), (ST.R_SRB - 0.03, 3.3)]
    srb = L.lathe("spent_srb", prof, [M["srb"]], n=64, smooth=True)
    soot = L.principled("srb_soot", "#2b2a28", 0.0, 0.8)[0]
    srb.data.materials.append(soot)
    for pg in srb.data.polygons:                       # scorched aft end
        if pg.center.z < 4.5:
            pg.material_index = 1
    grp = bpy.data.objects.new("srb_float", None)
    L.link(grp)
    srb.parent = grp
    srb.location = (0, 0, -30.5)                       # about 9 m out of the water
    parts["srb"] = [srb]
    embed["srb"] = "a floating booster sits deep in the water"
    # parachute lying on the water
    can = L.principled("chute", "#e9e4d6", 0.0, 0.85)[0]
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=48, radius=12.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=4, use_grid_fill=True)
    chute = L.from_bm("chute", bm, can, smooth=True)
    chute.location = (24.0, 18.0, 0.0)
    parts["chute"] = [chute]
    embed["chute"] = "waterlogged canopy floating on the surface"
    ocv = np.empty(len(oc.data.vertices) * 3, np.float32)
    oc.data.vertices.foreach_get("co", ocv)
    ocv = ocv.reshape(-1, 3)
    chv = np.empty(len(chute.data.vertices) * 3, np.float32)
    chute.data.vertices.foreach_get("co", chv)
    chv = chv.reshape(-1, 3)

    def anim(s, t):
        P = ocv.copy()
        P[:, 2] = wave_height(P[:, 0], P[:, 1], t)
        oc.data.vertices.foreach_set("co", P.ravel())
        oc.data.update()
        mp = oc.active_material.node_tree.nodes.get("wave_map")
        if mp:
            mp.inputs["Location"].default_value = (t * 0.35, t * 0.12, t * 0.08)
        h0 = float(wave_height(np.array([0.0]), np.array([0.0]), t)[0])
        grp.location = (0, 0, 0.25 * h0)
        grp.rotation_euler = (0.03 * math.sin(t * 0.45), 0.025 * math.sin(t * 0.37 + 1.0), 0.0)
        C = chv.copy()
        C[:, 2] = wave_height(C[:, 0] + 24.0, C[:, 1] + 18.0, t) + 0.03
        chute.data.vertices.foreach_set("co", C.ravel())
        chute.data.update()

    def env():
        L.hide_studio()
        L.world_grad("#5d8fc4", "#8aa3b4", horizon="#dfe9f0", strength=1.0)
        L.light("sun", "SUN", (100, -200, 150), (0, 0, 0), 4.0, "#fff4e2", size=0.6)

    anchors = {"srb": (ST.R_SRB, 0, 4.0), "chute": (24.0, 18.0, 0.5)}
    return parts, anchors, [anim], [], [env], free, ["ocean"], embed, ""


def case_piece(M, name="fragment"):
    """A curved piece of booster case (about 60 degrees of arc, 3.5 m tall) with the aft field joint band across it and
    the burned-through hole at the joint; its edges are torn."""
    R = ST.R_SRB
    n_a, n_z = 140, 160
    a0, a1 = math.radians(-30), math.radians(30)
    rng = np.random.default_rng(5)
    # torn edges: a ragged but continuous line (smoothed random steps, a few small notches)
    raw = rng.uniform(-1, 1, n_z + 1)
    sm = np.convolve(raw, np.ones(9) / 9.0, mode="same")
    jitter_a = 0.05 * sm / max(1e-6, np.abs(sm).max()) + 0.008 * raw
    V, F = [], []
    zs = np.linspace(-1.6, 1.9, n_z + 1)
    for j, z in enumerate(zs):
        for i in range(n_a + 1):
            a = a0 + (a1 - a0) * i / n_a + (jitter_a[j] if i in (0, n_a) else 0.0)
            band = 0.022 if abs(z) < 0.2 else 0.0
            for rr in (R + band, R - 0.0127):
                V.append((rr * math.cos(a), rr * math.sin(a), z))
    row = (n_a + 1) * 2
    hole = lambda a, z: ((a / 0.22) ** 2 + ((z - 0.05) / 0.33) ** 2) < 1.0 + 0.25 * math.sin(7 * a + 3 * z)
    for j in range(n_z):
        for i in range(n_a):
            a = a0 + (a1 - a0) * (i + 0.5) / n_a
            z = (zs[j] + zs[j + 1]) / 2
            if hole(a, z):
                continue
            o0, o1 = j * row + 2 * i, (j + 1) * row + 2 * i
            F.append((o0, o0 + 2, o1 + 2, o1))                       # outside
            F.append((o0 + 1, o1 + 1, o1 + 3, o0 + 3))               # inside
            # edge walls where the neighbour is missing (torn / burned edges)
            for (di, dj, quad) in ((-1, 0, (o0, o1, o1 + 1, o0 + 1)), (1, 0, (o0 + 2, o0 + 3, o1 + 3, o1 + 2)),
                                   (0, -1, (o0, o0 + 1, o0 + 3, o0 + 2)), (0, 1, (o1, o1 + 2, o1 + 3, o1 + 1))):
                ii, jj = i + di, j + dj
                if ii < 0 or ii >= n_a or jj < 0 or jj >= n_z or hole(a0 + (a1 - a0) * (ii + 0.5) / n_a, (zs[jj] + zs[jj + 1]) / 2):
                    F.append(quad)
    ob = L.mesh(name, V, F, [M["srb"], M["burnt"]])
    for pg in ob.data.polygons:
        c = pg.center
        a = math.atan2(c.y, c.x)
        d = ((a / 0.22) ** 2 + ((c.z - 0.05) / 0.33) ** 2)
        pg.material_index = 1 if d < 2.6 else 0
        pg.use_smooth = True
    return ob


def build_seabed(M, lift=0.0, **_):
    parts, free, embed = {}, {}, {}
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=120, y_segments=120, size=30.0)
    rng = np.random.default_rng(9)
    for v in bm.verts:
        v.co.z = 0.05 * math.sin(v.co.x * 0.9) * math.cos(v.co.y * 0.7) + 0.02 * math.sin(v.co.x * 3.1 + v.co.y * 2.3)
    m, p = L.principled("sand", "#8a8270", 0.0, 0.9)
    nt = m.node_tree
    vec = L._coords(nt, (2, 2, 2))
    nz = L._noise(nt, vec, 3.0, 8.0, 0.65)
    nt.links.new(L._bump(nt, nz.outputs["Fac"], 0.4, 0.02), p.inputs["Normal"])
    sand = L.from_bm("seabed", bm, m)
    parts["seabed"] = [sand]
    frag = case_piece(M)
    # lies on its outside face: rotate so the arc rests on the sand
    grp = bpy.data.objects.new("frag_grp", None)
    L.link(grp)
    frag.parent = grp
    frag.location = (-ST.R_SRB, 0, 0)                  # the arc's middle at the origin
    frag.rotation_euler = (0, 0, 0)
    grp.rotation_euler = (0, math.radians(90), 0)      # lay it down: the booster axis horizontal (along X)
    parts["fragment"] = [frag]
    # recovery sling: two straps from the piece's edges up to a cable
    cab_m = L.metal("sling_cable", "#3a3d3f", rough=0.5)
    strap_m = L.principled("strap", "#c96a1e", 0.0, 0.7)[0]
    cable = L.cyl("cable", (0, 0, 1.2), (0, 0, 40.0), 0.02, cab_m, n=8)
    s1 = L.cyl("strap1", (0.0, -0.95, 0.12), (0, 0, 1.2), 0.025, strap_m, n=8)
    s2 = L.cyl("strap2", (0.0, 0.95, 0.12), (0, 0, 1.2), 0.025, strap_m, n=8)
    hook = L.uv_sphere("shackle", (0, 0, 1.2), 0.06, cab_m, seg=12, rings=6)
    rig = bpy.data.objects.new("sling_grp", None)
    L.link(rig)
    for o in (cable, s1, s2, hook):
        o.parent = rig
    parts["sling"] = [cable, s1, s2, hook]
    silt_m = L.puff_mat("silt", "#7e8a80", 0.5, "#000000", 0.0, soft=1.8)
    snow_m = L.puff_mat("marine_snow", "#c9d6d2", 0.7, "#000000", 0.0, soft=0.6, detail=1.0)
    NS, NN = 40, 160
    silt = L.sprite_mesh("silt", NS, silt_m)
    snow = L.sprite_mesh("snow", NN, snow_m)
    parts["particles"] = [silt, snow]
    free["particles"] = "silt and drifting particles in the water"
    free["sling"] = "hangs from the recovery ship's crane"
    free["fragment"] = "lifted on the sling"
    embed["fragment"] = "half buried in the sand"
    embed["sling"] = "straps around the piece"
    sd = rng.uniform(0, 1, (NS, 4))
    nd = rng.uniform(0, 1, (NN, 4))
    lf = L.track(lift)

    def anim(s, t):
        z = 1.8 * L.smooth(lf(s))
        grp.location = (0, 0, z + 0.05)            # resting on the ripples, only slightly sunk in
        rig.location = (0, 0, z + 0.05)

    def post(s, t):
        l_ = lf(s)
        age = np.clip(l_ * 3.0 - sd[:, 0] * 0.5, 0, None)
        pos = np.stack([(sd[:, 1] - 0.5) * (1.0 + 2.5 * age), (sd[:, 2] - 0.5) * (2.0 + 2.5 * age), 0.2 + 0.6 * age * sd[:, 3]], 1)
        L.set_sprites(silt, pos, 0.6 + 1.5 * age, np.where(age > 0, 0.6 * np.exp(-age * 0.3), 0.0))
        p = np.stack([(nd[:, 0] - 0.5) * 12 + t * 0.15, (nd[:, 1] - 0.5) * 8, (nd[:, 2] * 5.0 - t * 0.05) % 5.0], 1)
        L.set_sprites(snow, p, 0.02 + 0.02 * nd[:, 3], 0.6 * np.ones(NN))

    def env():
        L.hide_studio()
        L.world_grad("#0d3c4e", "#03141b", strength=0.6)
        L.light("surface", "AREA", (2.0, -3.0, 25.0), (0, 0, 0), 9000, "#9fe0e6", size=20.0)
        L.light("fill", "AREA", (-8.0, -8.0, 4.0), (0, 0, 0), 600, "#3f8fa0", size=8.0)
        sc = bpy.context.scene
        try:
            w = sc.world
            vol = w.node_tree.nodes.new("ShaderNodeVolumeScatter")
            vol.inputs["Density"].default_value = 0.035
            vol.inputs["Color"].default_value = L.hexlin("#3f8f9a")
            out = next(n for n in w.node_tree.nodes if n.type == "OUTPUT_WORLD")
            w.node_tree.links.new(vol.outputs[0], out.inputs["Volume"])
        except Exception:
            pass

    anchors = {"hole": (0.05, 0.0, ST.R_SRB * 0 + 0.0), "fragment": (0.8, 0.0, 0.3)}
    return parts, anchors, [anim], [post], [env], free, ["seabed"], embed, ""


def build(mode="float", **kw):
    M = ST.mats()
    M["burnt"] = L.principled("burnt_edge", "#1c1814", 0.3, 0.75)[0]
    parts, anchors, anim, post, after, free, ground, embed, _ = (build_float if mode == "float" else build_seabed)(M, **kw)
    return L.finish(parts, anchors=anchors, animate=anim, post_camera=post, after=after, free=free, ground=ground,
                    floor_z=None, embed_ok=embed, clip=(0.05, 3000.0))
