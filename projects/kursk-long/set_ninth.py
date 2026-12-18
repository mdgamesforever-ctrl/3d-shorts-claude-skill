"""Set "ninth": the ninth compartment, the last space at the stern of the Kursk (true scale, empty).

Frame: x forward, floor (lower deck plates) z = 0, the pressure hull narrowing aft: radius 4.0 m at the forward bulkhead
(x = 12) to 3.0 m at the aft end (x = 0), axis z = 1.9.  Inside: the two propeller shafts low along both sides with their
bearings, steering hydraulics and pumps, pipe runs along the hull, electrical cabinets; the escape trunk with its ladder
up to the aft hatch at x = 6; a shelf on the forward bulkhead with the oxygen cartridges in their tin and the folded
note; a ship's clock on the bulkhead; the watertight door forward (shut).

args (tracks): lights (0..1 the normal lights), lamp (0..1 one dim emergency lamp), water (0..1: oily sea water on the
floor, 0.35 m at 1; "flooded": 1 fills the compartment), cartridge (0..1: the cartridge slipping off the shelf and
falling into the water; it lands at 0.7), react (0..1 fizz and steam where it lies), flash (0..1 the flash fire racing
over the water through the compartment), hatch (0..1 the escape hatch's lid opening, seen from inside: a light
from above), clock: time on the ship's clock in hours (15.75 = a quarter to four), note (bool: the note lies open)
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L
import sub as K
import set_torpedo as ST

AX_Z = 1.9
X0, X1 = 0.0, 12.0
R0, R1 = 3.0, 4.0
TRUNK = (6.0, 0.0)
SHELF = Vector((11.55, -1.1, 1.25))


def rr(x):
    return R0 + (R1 - R0) * (x - X0) / (X1 - X0)


def hy(x, z):
    r = rr(x) - 0.05
    return math.sqrt(max(0.0, r * r - (z - AX_Z) ** 2))


def build(lights=0.0, lamp=1.0, water=0.0, flooded=0.0, cartridge=0.0, react=0.0, flash=0.0, hatch=0.0, clock=15.75,
          note=True, frost=0.0, **_):
    T = {k: L.track(v) for k, v in dict(lights=lights, lamp=lamp, water=water, flooded=flooded, cartridge=cartridge,
                                         react=react, flash=flash, hatch=hatch, clock=clock).items()}
    parts, anchors, posts, free, embed, sg = {}, {}, [], {}, {}, {}
    paint = L.paint("n_paint", "#9fa89a", 0.6, 0.1, 2.5)
    xs = np.linspace(X0 - 0.2, X1 + 0.2, 13)
    hull = ST.rev("n_hull", [(x, rr(x)) for x in xs], [L.paint("n_out", "#3c3330", 0.6, 0.1, 2.0), paint,
                  L.metal("n_cut", "#b4b8b6", 0.3, 0.05, 20.0)], n=96, center=(0.0, AX_Z), inner=[(x, rr(x) - 0.05) for x in xs])
    parts["hull"] = [hull]
    # floor plates (with a grating texture by bump)
    fl_m = L.metal("n_floor", "#5e615c", 0.5, 0.15, 10.0, bump=0.2)
    floor = L.mesh("n_floor", [(X0 + 0.15, -hy(X0 + 0.15, 0), 0), (X1 - 0.15, -hy(X1 - 0.15, 0), 0), (X1 - 0.15, hy(X1 - 0.15, 0), 0),
                                (X0 + 0.15, hy(X0 + 0.15, 0), 0)], [(0, 1, 2, 3)], fl_m)
    parts["floor"] = [floor]
    bk = L.paint("n_bulk", "#aab2a4", 0.55, 0.08, 3.0)
    aft = K.disc_x("n_aft", X0, R0 - 0.06, 0.2, "none", bk, n=96)
    fwd = K.disc_x("n_fwd", X1, R1 - 0.06, 0.25, "none", bk, n=96)
    for o in (aft, fwd):
        o.data.transform(Matrix.Translation((0, 0, AX_Z)))
    door = L.cyl("n_door", (X1 - 0.13, 0.8, 1.2), (X1 - 0.2, 0.8, 1.2), 0.45, L.paint("n_door", "#7f897b", 0.5, 0.06, 3.0), n=40)
    wheel = L.cyl("n_door_wheel", (X1 - 0.2, 0.8, 1.2), (X1 - 0.26, 0.8, 1.2), 0.16, L.metal("wheel", "#8a8e8a", 0.35, 0.06, 6.0), n=24)
    parts["bulkheads"] = [aft, fwd, door, wheel]
    sg["bulkheads"] = "bulkheads with their door"
    embed["bulkheads"] = "door and wheel set in the bulkhead"
    # machinery
    mach = L.paint("n_mach", "#7a8580", 0.45, 0.08, 2.0)
    dark = L.paint("n_dark", "#3a403e", 0.5, 0.06, 2.0)
    pipe = L.metal("n_pipe", "#8b8f8a", 0.35, 0.08, 6.0)
    objs = []
    for sy in (-1, 1):
        y = sy * 1.55
        objs.append(L.cyl(f"shaft_{sy}", (X0 - 0.1, y, 0.55), (X1 - 0.1, y, 0.55), 0.17, pipe, n=24))
        for x in (2.0, 7.0, 10.5):
            objs.append(L.box(f"bearing_{sy}_{x}", (x, y, 0.33), (0.7, 0.6, 0.66), mach, bevel=0.04))
        objs.append(L.box(f"steer_pump_{sy}", (3.8, sy * 0.45, 0.45), (1.3, 0.6, 0.9), mach, bevel=0.05))
        objs.append(L.cyl(f"steer_motor_{sy}", (3.1, sy * 0.45, 0.55), (2.5, sy * 0.45, 0.55), 0.28, dark, n=24))
        objs.append(L.box(f"cabinet_{sy}", (8.6, sy * (hy(8.6, 1.4) - 0.35), 1.4), (1.6, 0.5, 2.2), mach))
    for k, (z, a) in enumerate(((3.2, 0.9), (2.8, -0.9), (3.4, 1.2), (3.6, -1.1))):
        y = (hy(6.0, z) - 0.25) * math.copysign(1, a)
        pts = [(X0 + 0.15, y * rr(X0) / rr(6.0), z), (X1 - 0.15, y * rr(X1) / rr(6.0), z)]
        objs.append(L.tube_path(f"pipe_run_{k}", pts, 0.06 + 0.02 * k, pipe, n=12))
    parts["machinery"] = [L.join(objs, "machinery")]
    embed["machinery"] = "shafts in their bearings; machines bolted to the floor; pipes clipped to the hull"
    sg["machinery"] = "machinery"
    # escape trunk and ladder to the hatch
    tx, ty = TRUNK
    ztop = AX_Z + rr(tx)
    trunk = ST.rev("trunk", [(0, 0.55), (1, 0.55)], [paint, paint, paint], n=40, center=(0, 0), inner=[(0, 0.5), (1, 0.5)])
    trunk.data.transform(Matrix.Translation((tx, ty, ztop - 0.3)) @ Matrix.Rotation(-math.pi / 2, 4, "Y") @ Matrix.Diagonal((1.6, 1, 1, 1)))
    lad = [L.cyl(f"ladder_rail_{k}", (tx - 0.3, ty + yy, 0.0), (tx - 0.3, ty + yy, ztop + 1.0), 0.02, pipe, n=8) for k, yy in enumerate((-0.22, 0.22))]
    lad += [L.cyl(f"ladder_rung_{k}", (tx - 0.3, ty - 0.22, z), (tx - 0.3, ty + 0.22, z), 0.015, pipe, n=8) for k, z in enumerate(np.arange(0.35, ztop + 0.9, 0.3))]
    parts["trunk"] = [trunk, L.join(lad, "ladder")]
    embed["trunk"] = "the trunk passes through the hull; the ladder stands on the floor inside it"
    sg["trunk"] = "trunk and ladder"
    lid = L.cyl("inner_hatch", (0, 0, 0), (0, 0, 0.08), 0.5, L.metal("hatch", "#7c807c", 0.4, 0.08, 6.0), n=40)
    hinge = Vector((tx, ty + 0.5, ztop + 1.25))
    parts["hatch"] = [lid]
    embed["hatch"] = "the hatch lid seats in the top of the trunk"
    free["hatch"] = "the hatch lid on its hinge"
    sky = L.emit("hatch_light", "#cfe6ff", 0.0)
    skyd = L.cyl("hatch_light", (tx, ty, ztop + 1.4), (tx, ty, ztop + 1.42), 0.48, sky, n=32)
    parts["hatch_light"] = [skyd]
    free["hatch_light"] = "light from the open hatch"
    embed["hatch_light"] = "light from the open hatch"
    # shelf with the cartridge tin, loose cartridges and the note; the clock
    shelf = L.box("shelf", (SHELF.x + 0.1, SHELF.y, SHELF.z), (0.45, 1.0, 0.04), dark)
    brk = [L.box(f"shelf_brk_{k}", (SHELF.x + 0.165, SHELF.y + yy, SHELF.z - 0.12), (0.29, 0.03, 0.22), dark) for k, yy in enumerate((-0.4, 0.4))]
    tin_m = L.metal("cart_tin", "#7f8379", 0.45, 0.12, 8.0)
    tin = L.box("cartridge_tin", (SHELF.x, SHELF.y - 0.25, SHELF.z + 0.2), (0.22, 0.3, 0.36), tin_m, bevel=0.01)
    parts["shelf"] = [shelf] + brk + [tin]
    sg["shelf"] = "shelf, brackets and the tin on it"
    embed["shelf"] = "the shelf is bolted to the bulkhead"
    cart = L.box("cartridge", (0, 0, 0), (0.09, 0.2, 0.28), L.metal("cartridge", "#9ea296", 0.4, 0.1, 10.0), bevel=0.006)
    parts["cartridge"] = [cart]
    free["cartridge"] = "the cartridge slipping and falling into the water"
    note_png = L.texture("note_23", {"kind": "note", "num": "23"})
    nm, npb = L.principled("note_paper", "#ffffff", 0.0, 0.8)
    im = L._node(nm.node_tree, "ShaderNodeTexImage", -400, 0)
    im.image = bpy.data.images.load(note_png, check_existing=True)
    nm.node_tree.links.new(im.outputs["Color"], npb.inputs["Base Color"])
    # the note: a sheet folded once, lying open on the shelf (a shallow V along the fold)
    nw, nh = 0.16, 0.22
    verts = [(-nw / 2, -nh / 2, 0.004), (0, -nh / 2, 0.0), (nw / 2, -nh / 2, 0.006), (nw / 2, nh / 2, 0.006), (0, nh / 2, 0.0), (-nw / 2, nh / 2, 0.004)]
    note_ob = L.mesh("note", verts, [(0, 1, 4, 5), (1, 2, 3, 4)], nm)
    uv = note_ob.data.uv_layers.new(name="UVMap")
    uvs = {0: (0, 0), 1: (0.5, 0), 2: (1, 0), 3: (1, 1), 4: (0.5, 1), 5: (0, 1)}
    for poly in note_ob.data.polygons:
        for li in poly.loop_indices:
            uv.data[li].uv = uvs[note_ob.data.loops[li].vertex_index]
    note_ob.matrix_world = Matrix.Translation(SHELF + Vector((-0.01, 0.25, 0.021))) @ Matrix.Rotation(math.radians(80), 4, "Z")
    parts["note"] = [note_ob] if note else []
    embed["note"] = "a sheet of paper lying on the shelf"
    clock_png = L.texture("ship_clock", {"kind": "clock"})
    cface = L.text_tex_plane("clock_face", (X1 - 0.15, -2.0, 2.4), 0.34, 0.34, clock_png, rot=(math.pi / 2, 0, math.pi / 2))
    crim = L.cyl("clock_rim", (X1 - 0.13, -2.0, 2.4), (X1 - 0.2, -2.0, 2.4), 0.19, L.metal("clock_brass", "#a5874a", 0.3, 0.05, 6.0), n=40)
    hm = L.paint("clock_hand", "#141414", 0.4, 0.0, 1.0)
    hh = L.box("hour_hand", (0, 0, 0.045), (0.004, 0.012, 0.09), hm)
    mh = L.box("minute_hand", (0, 0, 0.065), (0.004, 0.008, 0.13), hm)
    for h_ in (hh, mh):
        h_.location = (X1 - 0.21, -2.0, 2.4)
    parts["clock"] = [cface, crim, hh, mh]
    sg["clock"] = "the clock"
    embed["clock"] = "the clock on the bulkhead"
    free["clock"] = "the hands on their spindle"
    # water: a sheet on the floor that rises; "flooded" fills the hull
    oil = L.oily_water("n_oily")
    wat = L.mesh("n_water", [(0, 0, 0)] * 3, [(0, 1, 2)], oil)
    parts["water"] = [wat]
    free["water"] = "sea water"
    embed["water"] = "sea water around everything on the floor"
    # fizz, steam, the flash fire
    st_m = L.puff_mat("n_steam", "#eef0f0", 0.5, "#ffb070", 0.0)
    fi_m = L.flame_mat("n_fire", 1.0)
    NS, NF = 30, 70
    steam = L.sprite_mesh("n_steam", NS, st_m)
    fire = L.sprite_mesh("n_fire", NF, fi_m)
    bub, bbase = L.particle_mesh("n_bubbles", 120, L.bubbles_mat("n_bub"), size=1.0, kind="ico")
    parts["fx"] = [steam, fire, bub]
    free["fx"] = "steam, flames and bubbles"
    embed["fx"] = "steam, flames and bubbles"
    # lights: normal deckhead lights, and one dim emergency lamp on the aft bulkhead
    lamp_m = L.emit("n_lamp", "#fff1d6", 6.0)
    em_m = L.emit("n_emlamp", "#ffcf8a", 3.0)
    lamps = [L.box(f"n_lamp_{k}", (x, 0.0, AX_Z + rr(x) - 0.12), (0.9, 0.2, 0.06), lamp_m) for k, x in enumerate((2.5, 9.0))]
    elamp = L.uv_sphere("n_emlamp", (X0 + 0.25, 0.9, 2.6), 0.07, em_m, seg=12, rings=6)
    elamp2 = L.uv_sphere("n_emlamp2", (X1 - 0.12, 0.9, 2.75), 0.07, em_m, seg=12, rings=6)      # battery lamp, forward
    parts["lamps"] = lamps + [elamp, elamp2]
    embed["lamps"] = "fittings on the deckhead and bulkhead"
    sg["lamps"] = "lamps"
    ar = []
    for k, x in enumerate((2.5, 9.0)):
        lt = bpy.data.lights.new(f"n_light_{k}", "AREA")
        lt.size, lt.color = 0.5, (1.0, 0.95, 0.86)
        lo = bpy.data.objects.new(f"n_light_{k}", lt)
        L.link(lo)
        lo.location = (x, 0.0, AX_Z + rr(x) - 0.35)
        lt.use_shadow = k == 0
        ar.append(lt)
    el = bpy.data.lights.new("n_emlight", "POINT")
    el.color = (1.0, 0.78, 0.5)
    el.shadow_soft_size = 0.1
    elo = bpy.data.objects.new("n_emlight", el)
    L.link(elo)
    elo.location = (X0 + 0.45, 0.9, 2.55)
    el2 = bpy.data.lights.new("n_emlight2", "POINT")
    el2.color = (1.0, 0.8, 0.55)
    el2.shadow_soft_size = 0.1
    el2.use_shadow = False
    elo2 = bpy.data.objects.new("n_emlight2", el2)
    L.link(elo2)
    elo2.location = (X1 - 0.35, 0.9, 2.65)
    # faint cold fill: what little light the eye still finds (keeps shapes readable as the lamps die; no shadows)
    fil = bpy.data.lights.new("n_fill", "AREA")
    fil.size, fil.color, fil.use_shadow = 6.0, (0.7, 0.8, 0.9), False
    filo = bpy.data.objects.new("n_fill", fil)
    L.link(filo)
    filo.location = (6.0, 0.0, AX_Z + 2.4)
    fl = bpy.data.lights.new("n_firelight", "POINT")
    fl.color = (1.0, 0.55, 0.22)
    fl.use_shadow = False
    flo = bpy.data.objects.new("n_firelight", fl)
    L.link(flo)
    hl = bpy.data.lights.new("n_hatchlight", "SPOT")
    hl.color = (0.8, 0.9, 1.0)
    hl.spot_size = math.radians(50)
    hlo = bpy.data.objects.new("n_hatchlight", hl)
    L.link(hlo)
    hlo.location = (tx, ty, ztop + 1.3)
    lamp_e = [n for n in lamp_m.node_tree.nodes if n.type == "EMISSION"]
    em_e = [n for n in em_m.node_tree.nodes if n.type == "EMISSION"]
    sky_e = [n for n in sky.node_tree.nodes if n.type == "EMISSION"]
    rng = np.random.default_rng(31)
    ss, fs, bs = rng.random((NS, 5)), rng.random((NF, 5)), rng.random((120, 4))
    LAND = Vector((10.9, -1.25, 0.0))
    st = {}

    def cart_pose(u):
        """Slides to the shelf edge, tips and falls 1.3 m (0.5 s free fall), lands on the floor in the water."""
        p0 = SHELF + Vector((0.0, 0.05, 0.16))
        if u < 0.3:
            k = u / 0.3
            return Matrix.Translation(p0 + Vector((-0.12 * k, 0, 0))) @ Matrix.Rotation(-0.25 * k, 4, "Y")
        if u < 0.7:
            k = (u - 0.3) / 0.4
            p = p0 + Vector((-0.12, 0, 0)) + (LAND + Vector((0, 0, 0.05)) - p0 - Vector((-0.12, 0, 0))) * Vector((k, k, k * k))
            return Matrix.Translation(p) @ Matrix.Rotation(-0.25 - 1.3 * k, 4, "Y")
        return Matrix.Translation(LAND + Vector((0, 0, 0.05))) @ Matrix.Rotation(-math.pi / 2, 4, "Y")

    def _anim(s, t):
        lt = T["lights"](s)
        for e in lamp_e:
            e.inputs["Strength"].default_value = 6.0 * lt
        for a in ar:
            a.energy = 350.0 * lt
        lm = T["lamp"](s)
        for e in em_e:
            e.inputs["Strength"].default_value = 3.0 * lm
        el.energy = 260.0 * lm
        el2.energy = 140.0 * lm
        fil.energy = 70.0 + 50.0 * lm
        fz = T["flash"](s)
        fl.energy = 900.0 * fz * (0.8 + 0.2 * math.sin(23 * t))
        flo.location = (X1 - 1.0 - 9.0 * min(1.0, fz * 1.3), 0.0, 1.0)
        h = T["hatch"](s)
        lid.matrix_world = Matrix.Translation(hinge) @ Matrix.Rotation(-math.radians(100) * h, 4, "X") @ Matrix.Translation((0, -0.5, -0.05))
        for e in sky_e:
            e.inputs["Strength"].default_value = 8.0 * h
        hl.energy = 1500.0 * h
        hlo.rotation_euler = (0, 0, 0)
        hlo.rotation_euler = Vector((0, 0, -1)).to_track_quat("-Z", "Y").to_euler()
        c = T["clock"](s)
        mh.rotation_euler = (math.radians(-360 * (c % 1.0)), 0, 0)
        hh.rotation_euler = (math.radians(-30 * (c % 12.0)), 0, 0)
        cu = T["cartridge"](s)
        cart.matrix_world = cart_pose(cu)
        cart.hide_render = cu <= 0.0 and False
        # water
        fd = T["flooded"](s)
        lv = 0.35 * T["water"](s) + (2 * R1 - 0.2) * fd
        if lv < 0.01:
            wat.hide_render = True
        else:
            wat.hide_render = False
            zl = min(lv, AX_Z + R0 - 0.1)
            xa, xb = X0 + 0.15, X1 - 0.15
            ya, yb = hy(xa, min(zl, AX_Z)) if zl > AX_Z else hy(xa, zl), hy(xb, min(zl, AX_Z)) if zl > AX_Z else hy(xb, zl)
            verts = [(xa, -ya, 0.005), (xb, -yb, 0.005), (xb, yb, 0.005), (xa, ya, 0.005), (xa, -ya, zl), (xb, -yb, zl), (xb, yb, zl), (xa, ya, zl)]
            wat.data.clear_geometry()
            wat.data.from_pydata(verts, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
            wat.data.update()
        st["lv"] = lv
        r = T["react"](s)
        P = np.stack([LAND.x + (bs[:, 0] - 0.5) * 0.3, LAND.y + (bs[:, 1] - 0.5) * 0.3, ((t * (0.8 + bs[:, 2]) + bs[:, 3]) % 1.0) * max(0.02, lv)], 1)
        L.set_particles(bub, bbase, P, np.where(bs[:, 2] < r, 0.003 + 0.006 * bs[:, 3], 0.0))

    def _fx(s, t):
        lv = st.get("lv", 0.0)
        r = T["react"](s)
        age = (t * 0.7 + ss[:, 0]) % 1.0
        P = np.stack([LAND.x + (ss[:, 1] - 0.5) * 0.4, LAND.y + (ss[:, 2] - 0.5) * 0.4, lv + 0.05 + 0.8 * age], 1)
        L.set_sprites(steam, P, 0.15 + 0.5 * age, r * 0.6 * (1 - age), spin=ss[:, 4] * 6.28)
        fz = T["flash"](s)
        front = X1 - 0.5 - 11.0 * min(1.0, fz * 1.4)               # the fire runs over the water from the cartridge aft
        age = (t * (1.0 + 0.6 * fs[:, 3]) + fs[:, 0]) % 1.0
        xx = front + (X1 - 0.5 - front) * fs[:, 1]
        yy = (fs[:, 2] - 0.5) * 2 * np.array([hy(x, max(lv, 0.05)) * 0.9 for x in xx])
        P = np.stack([xx, yy, lv + 0.05 + 1.4 * age * (0.5 + 0.5 * fs[:, 4])], 1)
        L.set_sprites(fire, P, (0.6 + 1.0 * fs[:, 4]) * (1 - 0.4 * age), fz * np.sin(np.pi * age) * 0.85, spin=fs[:, 4] * 6.28 + 0.5 * t)
    posts.append(_fx)
    anchors.update({"note": tuple(SHELF + Vector((-0.01, 0.25, 0.03))), "cartridge": tuple(SHELF + Vector((0, 0.05, 0.2))),
                    "tin": tuple(SHELF + Vector((0, -0.25, 0.25))), "hatch": (tx, ty, ztop + 0.9), "clock": (X1 - 0.2, -2.0, 2.4),
                    "water": (8.0, 0.5, 0.2), "land": tuple(LAND), "shafts": (5.0, -1.55, 0.6)})

    def _env():
        L.hide_studio()
        L.world_grad("#080a0b", "#020303", strength=0.1)
        L.exposure(1.2)
    return L.finish(parts, anchors, {}, [_anim], post_camera=posts, after=[_env], free=free, ground=["floor", "hull"], embed_ok=embed,
                    self_group=sg, clip=(0.02, 60.0))
