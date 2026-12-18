"""Set "chem": the chemistry of hydrogen peroxide (true scale in "bottle"; molecule diagram in "molecules").

  bottle     a brown first aid bottle of 3 % hydrogen peroxide on a counter tips and pours into a glass dish holding
             slices of raw potato: the catalase in the potato splits the peroxide and white foam fizzes up (the same
             reaction as on a cut).  Frame: counter top z = 0, dish centre at the origin (dish 0.15 m across).
             args: pour (track 0..1 the bottle tipping), fizz (track 0..1 foam), stream (track 0..1 liquid running)
  molecules  hydrogen peroxide molecules (H-O-O-H: oxygen red, hydrogen white) landing on a copper surface and
             splitting: 2 H2O2 -> 2 H2O + O2; each split flashes heat into the copper, steam and oxygen fly off.
             Units: 1 = 1 nm drawn 1 m (a diagram).  args: rate (track: how many split per second, 0..1), heat (track
             0..1 the copper's glow)
  tank       a closed steel tank cut open: peroxide fizzing, gas filling the space above it, the pressure gauge's
             needle climbing, the walls straining.  args: pressure (track 0..1)
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L


def build(mode="bottle", pour=0.0, fizz=0.0, stream=0.0, rate=0.0, heat=0.0, pressure=0.0, **_):
    if mode == "molecules":
        return _molecules(L.track(rate), L.track(heat))
    if mode == "tank":
        return _tank(L.track(pressure))
    return _bottle(L.track(pour), L.track(fizz), L.track(stream))


# ------------------------------------------------------------------------------------------------ bottle
def _bottle(TP, TF, TS):
    parts, anchors, free, embed, sg = {}, {}, {}, {}, {}
    counter = L.box("counter", (0.0, 0.05, -0.02), (1.6, 0.9, 0.04), L.paint("counter_top", "#8f8b82", 0.35, 0.08, 6.0))
    parts["counter"] = [counter]
    # glass dish (petri style, 15 cm across, 2.2 cm deep)
    glass = L.glass("dish_glass", "#eef6f4", 0.12, 0.02)
    prof_o = [(0.0, 0.0), (0.075, 0.0), (0.0752, 0.022)]
    dish = L.lathe("dish", [(0.0, 0.0005), (0.075, 0.0005), (0.0755, 0.022), (0.0725, 0.022), (0.0722, 0.0035), (0.0, 0.0035)],
                   [glass], axis="Z", n=96, cap=False)
    parts["dish"] = [dish]
    embed["dish"] = "the dish stands on the counter"
    potato = L.paint("potato", "#e9dcae", 0.6, 0.12, 30.0)
    skin = L.paint("potato_skin", "#9b7a4c", 0.7, 0.2, 20.0)
    slices = []
    for k, (x, y, a) in enumerate(((-0.025, 0.01, 0.3), (0.022, -0.012, 1.4), (0.008, 0.03, 2.5))):
        c = L.cyl(f"potato_{k}", (x, y, 0.0035), (x, y, 0.0115), 0.021, potato, n=32)
        c.data.transform(Matrix.Translation((x, y, 0)) @ Matrix.Diagonal((1.0, 0.75, 1.0, 1.0)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((-x, -y, 0)))
        slices.append(c)
    parts["potato"] = slices
    embed["potato"] = "slices lie in the dish"
    sg["potato"] = "potato slices"
    # the liquid in the dish: a thin disc whose level rises as the bottle pours
    liq_m = L.water("peroxide_3pct", "#eef6f8", "#b9d0d8", 0.18)
    liq = L.cyl("dish_liquid", (0, 0, 0.0036), (0, 0, 0.0037), 0.0718, liq_m, n=64)
    parts["liquid"] = [liq]
    embed["liquid"] = "liquid in the dish around the potato"
    free["liquid"] = "liquid in the dish"
    # bottle: brown PET/glass, 16 oz class (~0.2 m tall), label, white cap lying beside it
    # brown PET (light-blocking) plastic: opaque, glossy; reads brown in every light (EEVEE glass without ray-traced
    # refraction came out grey-clear)
    brown = L.principled("brown_bottle", "#3c1a07", 0.0, 0.18, Coat_Weight=0.6, Coat_Roughness=0.08)[0]
    prof = [(0.0, 0.0), (0.034, 0.0), (0.036, 0.004), (0.036, 0.14), (0.03, 0.165), (0.013, 0.185), (0.012, 0.2), (0.0125, 0.2)]
    bot = L.lathe("bottle", prof, [brown], axis="Z", n=64, cap=False)
    lab_png = L.texture("bottle_label", {"kind": "bottle_label"})
    lab = L.lathe("bottle_label", [(0.03615, 0.045), (0.03615, 0.108)], [L.principled("label_paper", "#ffffff", 0.0, 0.5)[0]], axis="Z", n=64, cap=False)
    lm = lab.data.materials[0]
    nt = lm.node_tree
    im = L._node(nt, "ShaderNodeTexImage", -400, 0)
    im.image = bpy.data.images.load(lab_png, check_existing=True)
    pb = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    nt.links.new(im.outputs["Color"], pb.inputs["Base Color"])
    me = lab.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uvl = me.uv_layers[0]
    for poly in me.polygons:
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            uvl.data[li].uv = (((math.atan2(v.y, v.x) / (2 * math.pi) + 0.25) % 1.0) / 0.55, (v.z - 0.045) / 0.063)
    # the label wraps a little over half the bottle (front, toward -Y); the brown plastic shows elsewhere
    import bmesh as _bm
    bm = _bm.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    uvb = bm.loops.layers.uv[0]
    _bm.ops.delete(bm, geom=[f for f in bm.faces if max(l[uvb].uv.x for l in f.loops) > 1.001], context="FACES")
    bm.to_mesh(me)
    bm.free()
    inside = L.lathe("bottle_fluid", [(0.0, 0.004), (0.033, 0.004), (0.033, 0.12), (0.0, 0.12)], [liq_m], axis="Z", n=48, cap=False)
    bottle = [bot, lab, inside]
    broot = bpy.data.objects.new("bottle_root", None)
    L.link(broot)
    for o in bottle:
        o.parent = broot
    parts["bottle"] = bottle
    free["bottle"] = "the bottle tips and pours on its own (objects move by themselves on this channel)"
    sg["bottle"] = "one bottle: glass, label, the liquid inside"
    embed["bottle"] = "label and liquid are on / in the bottle"
    cap = L.cyl("cap", (0.17, 0.08, 0.0), (0.17, 0.08, 0.022), 0.016, L.paint("cap_white", "#f1f1ee", 0.35, 0.04, 4.0), n=32)
    parts["cap"] = [cap]
    embed["cap"] = "the cap lies on the counter"
    # the stream: a tube from the bottle's mouth down into the dish, following a falling jet
    st_m = L.water("stream", "#f2f8fa", "#c2d6dc", 0.3)
    stream = L.mesh("stream", [(0, 0, 0)] * 3, [(0, 1, 2)], st_m)
    parts["stream"] = [stream]
    free["stream"] = "a stream of liquid falling"
    embed["stream"] = "the stream runs from the bottle into the dish"
    # foam: many small white bubbles growing on the potato and the liquid
    foam_m = L.principled("foam", "#f7f7f3", 0.0, 0.22, Specular_IOR_Level=0.8, Subsurface_Weight=0.3)[0]
    NB = 2600
    foam, fbase = L.particle_mesh("foam", NB, foam_m, size=1.0, kind="ico")
    rng = np.random.default_rng(4)
    fpos = []
    for i in range(NB):
        k = i % 3
        cx, cy = ((-0.025, 0.01), (0.022, -0.012), (0.008, 0.03))[k]
        a, r = rng.uniform(0, 6.28), 0.024 * math.sqrt(rng.random())
        fpos.append((cx + r * math.cos(a) * 1.1, cy + r * math.sin(a) * 0.85, 0.0115 + rng.random() * 0.004))
    fpos = np.array(fpos)
    frad = np.exp(rng.uniform(math.log(0.0003), math.log(0.0014), NB))
    fbirth = rng.random(NB)
    fpop = rng.uniform(0.7, 1.6, NB)
    parts["foam"] = [foam]
    free["foam"] = "foam bubbles"
    embed["foam"] = "foam on the potato and the liquid"
    pivot = Vector((0.12, 0.0, 0.0))                     # the bottle's base edge it tips over
    mouth_local = Vector((0.0, 0.0, 0.2))

    def _anim(s, t):
        u = TP(s)
        ang = math.radians(105.0) * u
        # upright beside the dish -> tipped over it, mouth ~5 cm above the dish (it moves on its own: no hands)
        base = Vector((0.17, 0.0, 0.0)).lerp(Vector((0.2, 0.0, 0.115)), u)
        Mb = Matrix.Translation(base) @ Matrix.Rotation(-ang, 4, "Y")
        broot.matrix_world = Mb
        mouth = Mb @ mouth_local
        f = TS(s)
        if f > 0.01 and mouth.z > 0.03:
            # jet: leaves the mouth at ~0.4 m/s, falls freely
            v0 = (Mb.to_3x3() @ Vector((0, 0, 1))).normalized() * 0.35
            pts = []
            for k in range(14):
                tt = k * 0.012
                p = mouth + v0 * tt + Vector((0, 0, -4.9 * tt * tt))
                if p.z < 0.006:
                    p.z = 0.006
                    pts.append(p)
                    break
                pts.append(p)
            verts, faces = [], []
            n = 8
            for i, p in enumerate(pts):
                d = (pts[min(i + 1, len(pts) - 1)] - pts[max(0, i - 1)]).normalized()
                q = d.to_track_quat("Z", "Y").to_matrix()
                r = 0.0035 * f * (1.0 - 0.4 * i / len(pts))
                for j in range(n):
                    a = 2 * math.pi * j / n
                    verts.append(tuple(p + q @ Vector((r * math.cos(a), r * math.sin(a), 0))))
            for i in range(len(pts) - 1):
                for j in range(n):
                    faces.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
            stream.data.clear_geometry()
            stream.data.from_pydata(verts, [], faces)
            stream.data.update()
            stream.hide_render = False
        else:
            stream.hide_render = True
        lvl = 0.0036 + 0.0035 * min(1.0, max(0.0, (u - 0.5) * 2.0))
        liq.scale = (1, 1, 1)
        liq.location = (0, 0, lvl - 0.0036)
        inside.hide_render = u > 0.95
        fz = TF(s)
        tl = t - L.T0
        grow = np.clip((fz - fbirth * 0.8) / 0.2, 0, 1)
        wob = 1.0 + 0.15 * np.sin(fpop * 9 * tl + fbirth * 20)
        P = fpos + np.array([0, 0, 1.0])[None, :] * (0.006 * fz * fbirth)[:, None]
        L.set_particles(foam, fbase, P, frad * grow * wob)
    anchors.update({"bottle": (0.12, 0.0, 0.12), "dish": (0.0, 0.0, 0.015), "foam": (0.0, 0.0, 0.02)})

    def _env():
        L.hide_studio()
        L.world_grad("#d9dcd8", "#6d706c", strength=0.6)
        L.light("window", "AREA", (-0.6, -0.5, 0.7), (0.0, 0.0, 0.0), 22.0, "#fff4e6", size=0.8)
        L.light("rim", "AREA", (0.5, 0.6, 0.4), (0.0, 0.0, 0.05), 10.0, "#dfeaff", size=0.5)
        L.exposure(0.0)
    return L.finish(parts, anchors, {}, [_anim], after=[_env], free=free, ground=["counter"], embed_ok=embed, self_group=sg,
                    clip=(0.005, 20.0))


# ------------------------------------------------------------------------------------------------ molecules
def _molecules(TR, TH):
    parts, anchors, free, embed, sg = {}, {}, {}, {}, {}
    cu = L.copper("copper_plate", "#c98a5e", 0.42)
    cup = next(n for n in cu.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    hv = L._value(cu.node_tree, "heat", 0.0, -900, -900)
    bb = L._node(cu.node_tree, "ShaderNodeBlackbody", -600, -900)
    bb.inputs[0].default_value = 1100.0
    cu.node_tree.links.new(bb.outputs[0], cup.inputs["Emission Color"])
    cu.node_tree.links.new(L._math(cu.node_tree, "MULTIPLY", hv, 0.05, -400, -900), cup.inputs["Emission Strength"])
    plate = L.box("copper", (0, 0, -0.15), (9.0, 6.0, 0.3), cu, bevel=0.02)
    parts["copper"] = [plate]
    O_m = L.principled("oxygen_atom", "#d8392b", 0.0, 0.3)[0]
    H_m = L.principled("hydrogen_atom", "#f2f2ee", 0.0, 0.3)[0]
    B_m = L.principled("bond", "#c9ccd0", 0.2, 0.35)[0]
    flash_m = L.emit("heat_flash", "#ff8a3a", 0.0)
    NP = 5                                                 # pairs of molecules
    rng = np.random.default_rng(8)
    atoms, bonds, flashes = [], [], []
    for p in range(NP):
        A = []
        for k in range(8):                                 # per pair: A.O1 A.O2 B.O1 B.O2, A.H1 A.H2 B.H1 B.H2
            if k < 4:
                A.append(L.uv_sphere(f"O_{p}_{k}", (0, 0, 0), 0.30, O_m, seg=24, rings=12))
            else:
                A.append(L.uv_sphere(f"H_{p}_{k}", (0, 0, 0), 0.19, H_m, seg=18, rings=9))
        atoms.append(A)
        bonds.append([L.cyl(f"bond_{p}_{k}", (0, 0, 0), (0, 0, 1), 0.07, B_m, n=10) for k in range(6)])
        fl = L.cyl(f"flash_{p}", (0, 0, 0.002), (0, 0, 0.004), 1.0, L.emit(f"heat_flash_{p}", "#ff8a3a", 0.0), n=32)
        flashes.append(fl)
    parts["atoms"] = [o for A in atoms for o in A]
    parts["bonds"] = [o for B in bonds for o in B]
    parts["flashes"] = flashes
    free.update({"atoms": "molecules in the liquid (a diagram)", "bonds": "chemical bonds (a diagram)", "flashes": "heat released into the copper"})
    embed.update({"atoms": "atoms of one molecule overlap", "bonds": "bonds join atoms", "flashes": "glow on the copper's surface"})
    sg.update({"atoms": "molecules", "bonds": "molecules"})
    pair_xy = [(-3.0, -1.2), (0.2, 1.6), (3.1, -0.9), (-1.2, 2.2), (1.6, -2.0)]
    phase = rng.random(NP)
    spin = rng.uniform(-1, 1, (NP, 3))
    steam_m = L.puff_mat("mol_steam", "#f4f6f7", 0.5, "#ffc890", 0.0)
    NS = 40
    steam = L.sprite_mesh("mol_steam", NS, steam_m)
    parts["steam"] = [steam]
    free["steam"] = "steam"
    embed["steam"] = "steam"
    S_ = {"spl": []}

    def mol(c, rot, sep=1.0):
        """H-O-O-H (skewed, dihedral ~110 deg): returns 2 O + 2 H positions."""
        R = rot
        o1, o2 = c + R @ Vector((-0.37 * sep, 0, 0)), c + R @ Vector((0.37 * sep, 0, 0))
        h1 = o1 + R @ Vector((-0.25, 0.42, 0.1))
        h2 = o2 + R @ Vector((0.25, -0.15, 0.4))
        return o1, o2, h1, h2

    def place_bond(ob, a, b):
        d = b - a
        if d.length < 1e-4:
            ob.hide_render = True
            return
        ob.hide_render = False
        ob.matrix_world = Matrix.Translation(a) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Diagonal((1, 1, d.length, 1))

    def _anim(s, t):
        rate = TR(s)
        per = 4.2 / max(0.35, 0.4 + rate)
        steam_pos, steam_sz, steam_f = [], [], []
        cu.node_tree.nodes["heat"].outputs[0].default_value = TH(s)
        for p in range(NP):
            u = ((t / per) + phase[p]) % 1.0
            active = rate > 0.02 or u < 0.45
            cx, cy = pair_xy[p]
            A, B = atoms[p], bonds[p]
            R1 = (Matrix.Rotation(spin[p, 0] * t * 0.8, 3, "X") @ Matrix.Rotation(spin[p, 1] * t * 0.7, 3, "Z"))
            R2 = (Matrix.Rotation(spin[p, 2] * t * 0.9 + 1.0, 3, "Y") @ Matrix.Rotation(spin[p, 0] * t * 0.6, 3, "Z"))
            if u < 0.45 or rate <= 0.02:                    # drifting down onto the copper
                k = min(1.0, u / 0.45) if rate > 0.02 else 0.3 + 0.1 * math.sin(t + p)
                z = 4.0 - 3.3 * k
                ca, cb = Vector((cx - 0.9, cy, z)), Vector((cx + 0.9, cy + 0.3, z + 0.3))
                a = mol(ca, R1)
                b = mol(cb, R2)
                pos = [a[0], a[1], b[0], b[1], a[2], a[3], b[2], b[3]]
                bl = [(0, 4), (0, 1), (1, 5), (2, 6), (2, 3), (3, 7)]
                fl = 0.0
            else:
                # split on the surface: water A = A.O1 + A.H1 + A.H2, water B = B.O1 + B.H1 + B.H2, oxygen = A.O2 + B.O2
                k = min(1.0, (u - 0.45) / 0.12)
                fly = max(0.0, (u - 0.57) / 0.43)
                ks = k * k * (3 - 2 * k)
                ca, cb = Vector((cx - 0.9, cy, 0.7)), Vector((cx + 0.9, cy + 0.3, 1.0))
                a, b = mol(ca, R1), mol(cb, R2)
                wa = Vector((cx - 1.6, cy - 0.4, 0.6)) + Vector((-0.6, -0.3, 3.5)) * fly
                wb = Vector((cx + 1.7, cy + 0.5, 0.6)) + Vector((0.6, 0.4, 3.8)) * fly
                ox = Vector((cx, cy + 0.2, 0.9)) + Vector((0.1, 0.2, 4.5)) * fly
                tgt = [wa, ox + Vector((-0.6, 0, 0)), wb, ox + Vector((0.6, 0, 0)), wa + Vector((-0.6, 0.45, 0.1)),
                       wa + Vector((0.6, 0.45, 0.1)), wb + Vector((-0.6, 0.45, 0.1)), wb + Vector((0.6, 0.45, 0.1))]
                src = [a[0], a[1], b[0], b[1], a[2], a[3], b[2], b[3]]
                pos = [s_.lerp(t_, ks) for s_, t_ in zip(src, tgt)]
                bl = [(0, 4), (0, 5), (2, 6), (2, 7), (1, 3), (1, 3)] if k > 0.5 else [(0, 4), (0, 1), (1, 5), (2, 6), (2, 3), (3, 7)]
                fl = math.exp(-max(0.0, u - 0.45) / 0.05) if u >= 0.45 else 0.0
                if fly > 0:
                    for w_ in (wa, wb):
                        steam_pos.append(tuple(w_))
                        steam_sz.append(1.2 + 2.0 * fly)
                        steam_f.append(0.35 * (1 - fly))
            for o, P in zip(A, pos):
                o.matrix_world = Matrix.Translation(P)
                o.hide_render = not active
            for j, (i0, i1) in enumerate(bl):
                d = pos[i1] - pos[i0]
                off = Vector((0, 0, 0.09)) if (j == 5 and bl[4] == bl[5]) else Vector((0, 0, -0.09)) if (j == 4 and bl[4] == bl[5]) else Vector()
                place_bond(B[j], pos[i0] + off, pos[i1] + off)
                if not active:
                    B[j].hide_render = True
            fx = flashes[p]
            fx.matrix_world = Matrix.Translation((cx, cy, 0.0)) @ Matrix.Diagonal((0.3 + 0.9 * (1 - fl), 0.3 + 0.9 * (1 - fl), 1, 1))
            fx.hide_render = fl < 0.12
            em = [n for n in fx.active_material.node_tree.nodes if n.type == "EMISSION"][0]
            em.inputs["Strength"].default_value = 12.0 * max(fl, 0.0)
        S_["steam"] = (steam_pos, steam_sz, steam_f)

    def _steam_post(s, t):
        steam_pos, steam_sz, steam_f = S_.get("steam", ([], [], []))
        n = len(steam_pos)
        P = np.zeros((NS, 3))
        Sz = np.zeros(NS)
        F = np.zeros(NS)
        if n:
            P[:min(n, NS)] = np.array(steam_pos[:NS])
            Sz[:min(n, NS)] = np.array(steam_sz[:NS])
            F[:min(n, NS)] = np.array(steam_f[:NS])
        L.set_sprites(steam, P, Sz, F)
    anchors.update({"copper": (2.5, -2.0, 0.0), "molecule": (pair_xy[0][0], pair_xy[0][1], 2.5)})

    def _env():
        L.hide_studio()
        L.world_grad("#1d2326", "#060708", strength=0.5)
        L.light("key", "AREA", (-4.0, -7.0, 8.0), (0.0, 0.0, 1.0), 4500.0, "#fff2e2", size=5.0)
        L.light("rim", "AREA", (6.0, 6.0, 4.0), (0.0, 0.0, 1.0), 1800.0, "#bfe0ff", size=4.0)
        L.exposure(0.0)
    return L.finish(parts, anchors, {}, [_anim], post_camera=[_steam_post], after=[_env], free=free, ground=["copper"], embed_ok=embed,
                    self_group=sg, clip=(0.05, 200.0))


# ------------------------------------------------------------------------------------------------ tank
def _tank(TPr):
    parts, anchors, free, embed, sg = {}, {}, {}, {}, {}
    steel = L.metal("tank_steel", "#8c908d", 0.35, 0.06, 6.0)
    cut = L.metal("tank_cut", "#c4c6c3", 0.25, 0.04, 20.0)
    inner = L.metal("tank_inner", "#6f736f", 0.45, 0.06, 6.0)
    import set_torpedo as ST
    R, X0, X1 = 0.6, -1.5, 1.5
    prof = [(X0, 0.05), (X0 + 0.15, R * 0.85), (X0 + 0.35, R), (X1 - 0.35, R), (X1 - 0.15, R * 0.85), (X1, 0.05)]
    tank = ST.rev("tank", prof, [steel, inner, cut], cut=True, n=64, center=(0.0, 0.0), inner=[(x, r - 0.02) for x, r in prof])
    parts["tank"] = [tank]
    stand = [L.box(f"tank_saddle_{k}", (x, 0.0, -R - 0.25), (0.3, 0.9, 0.5), L.paint("saddle", "#3a3f3e", 0.5, 0.06, 3.0)) for k, x in enumerate((-0.9, 0.9))]
    floor = L.box("tank_floor", (0, 0, -R - 0.52), (12, 12, 0.04), L.paint("floor_dark", "#141718", 0.7, 0.04, 2.0))
    parts["stand"] = stand
    parts["floor"] = [floor]
    embed["tank"] = "the tank sits in its saddles"
    htp = L.water("tank_htp", "#eef6f8", "#a9c1c9", 0.3)
    liq = ST.rev("tank_liquid", [(x, max(0.0, r - 0.025)) for x, r in prof], [htp, htp, htp], cut=True, n=48, center=(0, 0))
    # flatten the liquid's top: everything above z = 0.1 squashed down
    for v in liq.data.vertices:
        v.co.z = min(v.co.z, 0.1)
    parts["liquid"] = [liq]
    embed["liquid"] = "liquid in the tank"
    sg["tank"] = "tank"
    # gauge on a stub on top
    stub = L.cyl("gauge_stub", (0.4, 0.0, R - 0.03), (0.4, 0.0, R + 0.3), 0.04, steel, n=16)
    case = L.cyl("gauge_case", (0.4, 0.03, R + 0.45), (0.4, -0.06, R + 0.45), 0.16, steel, n=48)
    face_png = L.texture("pressure_dial", {"kind": "dial", "lo": 0, "hi": 100, "ticks": [0, 20, 40, 60, 80, 100], "red": [80, 100],
                                           "title": "PRESSURE", "unit": ""})
    face = L.text_tex_plane("gauge_face", (0.4, -0.061, R + 0.45), 0.3, 0.3, face_png)
    needle = L.box("needle", (0.0, 0.0, 0.07), (0.012, 0.004, 0.14), L.paint("needle", "#e2382a", 0.4, 0.0, 1.0))
    needle.location = (0.4, -0.066, R + 0.45)
    parts["gauge"] = [stub, case, face, needle]
    sg["gauge"] = "gauge"
    embed["gauge"] = "the gauge is screwed onto the tank"
    gas_m = L.puff_mat("tank_gas", "#f1f4f5", 0.55, "#000000", 0.0)
    NG = 60
    gas = L.sprite_mesh("tank_gas", NG, gas_m)
    parts["gas"] = [gas]
    free["gas"] = "steam and oxygen"
    embed["gas"] = "steam and oxygen in the tank"
    bub, bbase = L.particle_mesh("tank_bubbles", 400, L.bubbles_mat("tank_bub"), size=1.0, kind="ico")
    parts["bubbles"] = [bub]
    free["bubbles"] = "bubbles rising"
    embed["bubbles"] = "bubbles in the liquid"
    rng = np.random.default_rng(5)
    bs = rng.random((400, 4))
    gs = rng.random((NG, 4))

    def _anim(s, t):
        p = TPr(s)
        needle.rotation_euler = (0.0, math.radians(-135 + 270 * min(1.0, p)), 0.0)
        sc = 1.0 + 0.015 * p ** 3 + 0.002 * p * math.sin(40 * t)
        tank.scale = (1.0, sc, sc)
        P = np.stack([X0 + 0.3 + (X1 - X0 - 0.6) * bs[:, 0], bs[:, 1] * 0.5, -0.5 + ((t * (0.3 + 0.4 * bs[:, 2]) + bs[:, 3]) % 1.0) * 0.6], 1)
        L.set_particles(bub, bbase, P, np.where(bs[:, 2] < p + 0.1, 0.004 + 0.01 * bs[:, 2], 0.0))


    def _gas_post(s, t):
        p = TPr(s)
        gp = np.stack([X0 + 0.4 + (X1 - X0 - 0.8) * gs[:, 0], 0.1 + gs[:, 1] * 0.35, 0.15 + gs[:, 2] * 0.38], 1)
        L.set_sprites(gas, gp, 0.3 + 0.3 * gs[:, 3], np.full(NG, 0.55 * p), spin=gs[:, 3] * 6.28 + 0.3 * t)
    anchors.update({"gauge": (0.4, -0.06, R + 0.45), "tank": (0.0, 0.0, 0.0)})

    def _env():
        L.hide_studio()
        L.world_grad("#1b2225", "#060708", strength=0.4)
        L.light("key", "AREA", (-2.0, -4.0, 3.0), (0.0, 0.0, 0.0), 700.0, "#fff2e2", size=2.5)
        L.light("rim", "AREA", (3.0, 3.0, 2.0), (0.0, 0.0, 0.0), 300.0, "#bfe0ff", size=2.0)
        L.exposure(0.0)
    return L.finish(parts, anchors, {}, [_anim], post_camera=[_gas_post], after=[_env], free=free, ground=["floor"], embed_ok=embed,
                    self_group=sg, clip=(0.02, 100.0))
