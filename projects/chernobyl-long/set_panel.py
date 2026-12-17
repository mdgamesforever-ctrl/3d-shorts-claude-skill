"""Set "panel": the unit 4 control room at night, empty (true scale, floor z = 0, the panel wall faces -Y at y = 2.0).

  desk      the reactor operator's sloping desk in front of the wall (top at 0.85 - 1.05 m): rows of key switches and,
            at its right, the AZ-5 button - a round red push button in a guard ring, an engraved plate "АЗ-5" above it
  rod map   on the wall, the rod-position display: 211 small round dials laid out like the rods in the core (a circle
            1.7 m across); each needle shows how far its rod is in
  power     a tall power meter (percent of design power) with its needle
  clock     the wall clock (hands at 01:23)
  alarms    a row of annunciator tiles above the meter; they flash red when alarm > 0
args (numbers or [[s, v], ...] keys): power 0..1.2 (fraction of full design power; the needle pins at the top beyond 1),
rods_in (how many of the 211 rods are in the core, the rest withdrawn), rod_d 0..1 (how far every rod has travelled in
after the button: needles sweep together), press (shot fraction at which the button goes in), alarm 0/1, clock "01:23".
Physics kept: the button travels 6 mm and springs back; needles move smoothly (damped meters).
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L

WALL_Y = 2.0


def mats():
    M = {}
    M["panel"] = L.paint("panel_paint", "#8fa3a4", 0.55, 0.03)
    M["panel_dark"] = L.paint("panel_dark", "#55666a", 0.55, 0.03)
    M["desk"] = L.paint("desk_paint", "#b9b7a8", 0.5, 0.03)
    M["floor"] = L.paint("cr_floor", "#6f6658", 0.6, 0.05)
    M["wall"] = L.paint("cr_wall", "#a9b1a6", 0.8, 0.03)
    M["ceiling"] = L.paint("cr_ceiling", "#d9d8d0", 0.9, 0.02)
    M["steel"] = L.metal("cr_steel", "#9a9c98", 0.3, 0.05, 30.0)
    M["black"] = L.simple("cr_black", "#151617", 0.0, 0.4)
    M["dial"] = L.simple("cr_dial_face", "#e9e7dc", 0.0, 0.45)
    M["needle"] = L.simple("cr_needle", "#121212", 0.0, 0.4)
    M["button"] = L.simple("az5_red", "#b11d18", 0.0, 0.28, Coat_Weight=0.6, Emission_Color=L.hexlin("#ff2a1a"), Emission_Strength=0.0)
    M["key"] = L.simple("key_switch", "#1d1e1f", 0.2, 0.35)
    M["alarm_off"] = L.simple("alarm_off", "#5a3a36", 0.0, 0.35, Emission_Color=L.hexlin("#ff3020"), Emission_Strength=0.0)
    M["lamp"] = L.emit("cr_lamp", "#f4f8ff", 4.0)
    M["chair"] = L.simple("chair_vinyl", "#3a2e28", 0.0, 0.55)
    M["glass"] = L.glass("cr_glass", "#eef4f4", 0.12, 0.03)
    return M


def _lattice_rods():
    import set_core as C
    G = C.lattice()
    k = np.where(G["rod"])[0]
    return G["x"][k], G["y"][k]


def build(power=0.0, rods_in=211, rod_d=0.0, press=None, alarm=0.0, clock="01:23", glow=0.0, **_):
    M = mats()
    parts, anchors, anim, free, embed = {}, {}, [], {}, {}
    T = {k: L.track(v) for k, v in dict(power=power, rods_in=rods_in, rod_d=rod_d, alarm=alarm).items()}
    # ---------------------------------------------------------------- room
    floor = L.box("cr_floor", (0, 0, -0.1), (16, 10, 0.2), M["floor"])
    wall = L.box("cr_back_wall", (0, WALL_Y + 0.35, 1.8), (16, 0.1, 3.6), M["wall"])
    side = [L.box(f"cr_side_{sx}", (sx * 8.05, -2.0, 1.8), (0.1, 8.8, 3.6), M["wall"]) for sx in (-1, 1)]
    ceil_ = L.box("cr_ceiling", (0, -2.0, 3.65), (16, 8.8, 0.1), M["ceiling"])
    lamps = [L.box(f"cr_lamp_{x}_{y}", (x, y, 3.58), (1.2, 0.3, 0.04), M["lamp"]) for x in (-4.5, -1.5, 1.5, 4.5) for y in (-3.0, 0.0)]
    parts["room"] = [floor, wall, L.join(side, "side_walls"), ceil_]
    parts["lamps"] = [L.join(lamps, "ceiling_lamps")]
    # ---------------------------------------------------------------- the panel wall: cabinets with their faces at y = WALL_Y
    cab = []
    for k, x0 in enumerate(np.arange(-7.0, 7.0, 1.0)):
        cab.append(L.box(f"cabinet_{k}", (x0 + 0.5, WALL_Y + 0.17, 1.7), (0.98, 0.34, 3.4), M["panel"]))
    parts["cabinets"] = [L.join(cab, "panel_cabinets")]
    # rod-position display: 211 dials laid out like the core
    rx, ry = _lattice_rods()
    sc = 0.85 / 5.95
    cx0, cz0 = -2.0, 2.0
    px = cx0 + rx * sc
    pz = cz0 + ry * sc
    disc_r = 0.032
    nseg = 16
    verts, faces = [], []
    bez_v, bez_f = [], []
    for i in range(len(px)):
        b = len(verts)
        verts.append((px[i], WALL_Y - 0.012, pz[i]))
        for q in range(nseg):
            a = 2 * math.pi * q / nseg
            verts.append((px[i] + disc_r * math.cos(a), WALL_Y - 0.012, pz[i] + disc_r * math.sin(a)))
        for q in range(nseg):
            faces.append((b, b + 1 + (q + 1) % nseg, b + 1 + q))
    faces_ob = L.mesh("rod_dial_faces", verts, faces, M["dial"])
    # rims: open tubes along Y round each dial (built vertical, then turned so the axis points along -Y)
    bezels = L.cyls_z("rod_dial_rims", np.stack([px, pz], 1), disc_r + 0.006, 0.0, 0.016, M["black"], n=16, cap=False)
    bezels.data.transform(Matrix.Translation((0, WALL_Y - 0.004, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    plate = L.box("rod_map_plate", (cx0, WALL_Y - 0.004, cz0), (1.95, 0.008, 1.95), M["panel_dark"])
    parts["rod_map"] = [plate, faces_ob, bezels]
    nd_base = np.array([[-0.0025, 0, 0.0], [0.0025, 0, 0.0], [0.0025, 0, 0.027], [-0.0025, 0, 0.027]])
    nv, nf = [], []
    for i in range(len(px)):
        nv += [(0, 0, 0)] * 4
        nf.append((4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3))
    needles = L.mesh("rod_needles", nv, nf, M["needle"])
    parts["rod_needles"] = [needles]
    order = np.random.default_rng(3).permutation(len(px))
    anchors["rod_map"] = (cx0, WALL_Y - 0.05, cz0 + 1.0)
    # power meter (tall scale with a needle)
    pm_png = L.texture("power_meter", {"kind": "power"})
    pm = L.text_tex_plane("power_face", (0.4, WALL_Y - 0.0135, 2.0), 0.5, 1.0, pm_png, emit_strength=0.1)
    pm_frame = L.box("power_frame", (0.4, WALL_Y - 0.006, 2.0), (0.58, 0.012, 1.08), M["black"])
    pneedle = L.box("power_needle", (0.0, 0.0, 0.0), (0.12, 0.006, 0.014), M["button"])
    parts["power_meter"] = [pm_frame, pm, pneedle]
    anchors["power"] = (0.4, WALL_Y - 0.05, 2.62)
    # annunciators above the meter: a grid of tiles; some go red with the alarm
    tiles = []
    for i in range(10):
        for j in range(3):
            tiles.append(((1.2 + i * 0.16), WALL_Y - 0.01, 2.75 + j * 0.1))
    tl = L.boxes("annunciators", tiles, (0.14, 0.02, 0.08), [M["dial"], M["alarm_off"]], mat_index=[1 if (i * 7 + 3) % 4 == 0 else 0 for i in range(30)])
    parts["alarms"] = [tl]
    # rows of small instrument faces and indicator lamps over the rest of the wall (the real panel is dense with them)
    rng = np.random.default_rng(11)
    inst, lampc = [], []
    for x in np.arange(-6.8, 6.9, 0.16):
        if -3.05 < x < 1.05:
            continue
        for z in (1.25, 1.42, 2.25, 2.42):
            if x > 3.2 and z > 2.2:
                continue
            inst.append((x, WALL_Y - 0.006, z))
        for z in (1.62, 1.68):
            if rng.random() < 0.8:
                lampc.append((x + 0.04 * rng.uniform(-1, 1), WALL_Y - 0.006, z))
    parts["instruments"] = [L.boxes("instrument_faces", inst, (0.11, 0.012, 0.09), M["dial"]),
                            L.boxes("instrument_bezels", [(c[0], c[1] + 0.002, c[2]) for c in inst], (0.13, 0.008, 0.11), M["black"]),
                            L.boxes("indicator_lamps", lampc, (0.03, 0.014, 0.03), [M["key"], M["alarm_off"]],
                                    mat_index=[1 if rng.random() < 0.2 else 0 for _ in lampc])]
    anchors["alarms"] = (1.9, WALL_Y - 0.05, 3.05)
    # clock
    ck = L.text_tex_plane("clock_face", (3.6, WALL_Y - 0.012, 2.9), 0.5, 0.5, L.texture("clock", {"kind": "clock", "bg": [143, 163, 164]}))
    ckr = L.cyl("clock_rim", (3.6, WALL_Y - 0.004, 2.9), (3.6, WALL_Y - 0.03, 2.9), 0.27, M["black"], n=48, cap=False)
    hh, mm_ = [int(v) for v in clock.split(":")]
    h_hand = L.box("hour_hand", (0, 0, 0.06), (0.014, 0.004, 0.13), M["needle"])
    m_hand = L.box("minute_hand", (0, 0, 0.09), (0.01, 0.004, 0.19), M["needle"])
    s_hand = L.box("second_hand", (0, 0, 0.09), (0.004, 0.004, 0.21), M["button"])
    for o, ang in ((h_hand, (hh % 12 + mm_ / 60) * 30), (m_hand, mm_ * 6)):
        o.data.transform(Matrix.Rotation(math.radians(ang), 4, "Y"))
        o.location = (3.6, WALL_Y - 0.035, 2.9)
    s_hand.location = (3.6, WALL_Y - 0.04, 2.9)
    parts["clock"] = [ckr, ck, h_hand, m_hand, s_hand]
    anchors["clock"] = (3.6, WALL_Y - 0.05, 3.2)
    # ---------------------------------------------------------------- the desk
    D0, D1 = -0.2, 1.1                                     # desk y range (front edge at -0.2)
    body = L.box("desk_body", (0, (D0 + D1) / 2, 0.42), (9.0, D1 - D0, 0.84), M["desk"])
    slope = L.mesh("desk_top", [(-4.5, D0, 0.84), (4.5, D0, 0.84), (4.5, D1, 1.06), (-4.5, D1, 1.06),
                                (-4.5, D0, 0.80), (4.5, D0, 0.80), (4.5, D1, 0.80), (-4.5, D1, 0.80)],
                   [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], M["panel"])
    parts["desk"] = [body, slope]
    # key switches in rows on the slope
    keys = []
    nrm = Vector((0, -0.22, 1.3)).normalized()
    for i in range(36):
        for j in range(3):
            x = -4.1 + i * 0.2
            if x > 0.6:
                continue
            yv = D0 + 0.25 + j * 0.28
            zv = 0.84 + (yv - D0) / (D1 - D0) * 0.22
            keys.append((x, yv, zv + 0.012))
    kob = L.boxes("key_switches", keys, (0.03, 0.03, 0.03), M["key"])
    parts["keys"] = [kob]
    # AZ-5: guard ring, button, plate
    bx, byy = 1.5, D0 + 0.45
    bz = 0.84 + (byy - D0) / (D1 - D0) * 0.22
    tilt = math.atan2(0.22, D1 - D0)
    Mb = Matrix.Translation((bx, byy, bz)) @ Matrix.Rotation(tilt, 4, "X")
    guard = L.lathe("az5_guard", [(0.032, 0.0), (0.05, 0.0), (0.05, 0.03), (0.042, 0.034), (0.032, 0.03), (0.032, 0.0)], [M["steel"]], n=48)
    guard.data.transform(Mb)
    btn = L.lathe("az5_button", [(0.0, 0.006), (0.028, 0.006), (0.029, 0.022), (0.022, 0.03), (0.0, 0.031)], [M["button"]], n=48)
    btn.data.transform(Mb)
    plate_png = L.texture("az5_plate", {"kind": "plate", "text": "АЗ-5", "size": [512, 192]})
    pl = L.text_tex_plane("az5_plate", (0, 0, 0), 0.11, 0.04, plate_png, rot=(0, 0, 0), rough=0.4)
    pl.data.transform(Matrix.Translation((0, 0.1, 0.0015)))  # up-slope of the guard ring (outer r 0.05)
    pl.data.transform(Mb)
    pl.location = (0, 0, 0)
    pl.rotation_euler = (0, 0, 0)
    parts["az5"] = [guard, pl]
    parts["az5_button"] = [btn]
    anchors["az5"] = tuple(Mb @ Vector((0, 0, 0.04)))
    # chair, pushed back, empty
    seat = L.box("chair_seat", (1.4, -1.2, 0.48), (0.5, 0.5, 0.08), M["chair"])
    back = L.box("chair_back", (1.4, -1.47, 0.8), (0.5, 0.06, 0.6), M["chair"])
    leg = L.cyl("chair_post", (1.4, -1.2, 0.08), (1.4, -1.2, 0.44), 0.03, M["steel"], n=12)
    base = [L.cyl(f"chair_leg_{q}", (1.4, -1.2, 0.06), (1.4 + 0.3 * math.cos(a), -1.2 + 0.3 * math.sin(a), 0.03), 0.018, M["steel"], n=8)
            for q, a in enumerate(np.linspace(0, 2 * math.pi, 5, endpoint=False))]
    casters = [L.uv_sphere(f"caster_{q}", (1.4 + 0.3 * math.cos(a), -1.2 + 0.3 * math.sin(a), 0.03), 0.03, M["black"], seg=12, rings=6)
               for q, a in enumerate(np.linspace(0, 2 * math.pi, 5, endpoint=False))]
    parts["chair"] = [L.join([seat, back, leg] + base + casters, "chair")]
    press_t = None if press is None else float(press) * L.SECONDS
    btn_M0 = btn.matrix_world.copy()
    axis_n = Mb.to_3x3() @ Vector((0, 0, 1))
    st = {}

    def _anim(s, t):
        tl = t - L.T0
        # button travel
        dz = 0.0
        if press_t is not None and tl >= press_t:
            u = tl - press_t
            dz = -0.006 * (min(1.0, u / 0.08) if u < 0.5 else max(0.0, 1.0 - (u - 0.5) / 0.08))
        btn.matrix_world = Matrix.Translation(axis_n * dz) @ btn_M0
        lit = press_t is not None and tl >= press_t
        bsdf = next(n for n in M["button"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Emission Strength"].default_value = 0.0      # the real button has no light
        # rod needles: angle 0 (up) = withdrawn .. 270 deg = fully in
        n_in = T["rods_in"](s)
        d = T["rod_d"](s)
        frac = np.where(order < n_in, 1.0, d)
        ang = np.radians(-135 + 270 * frac)
        ca, sa = np.cos(ang), np.sin(ang)
        V = np.zeros((len(px), 4, 3))
        for q in range(4):
            lx, lz = nd_base[q, 0], nd_base[q, 2]
            V[:, q, 0] = px + lx * ca + lz * sa
            V[:, q, 2] = pz - lx * sa + lz * ca
        V[:, :, 1] = WALL_Y - 0.016
        needles.data.vertices.foreach_set("co", V.reshape(-1).astype(np.float32))
        needles.data.update()
        # power needle: moves along the vertical scale (0 at the bottom, 100 % at the top; pins above)
        p_ = min(1.04, max(0.0, T["power"](s)))
        pneedle.location = (0.4 + 0.12, WALL_Y - 0.021, 2.0 - 0.42 + 0.84 * p_)
        # alarms flash at 2 Hz
        a = T["alarm"](s)
        on = a > 0.5 and (t * 2.0) % 1.0 < 0.6
        bs = next(n for n in M["alarm_off"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bs.inputs["Emission Strength"].default_value = 6.0 if on else 0.0
        # the second hand ticks
        sec = (23 * 60 + t) % 60
        s_hand.rotation_euler = (0.0, math.radians(6 * math.floor(sec)), 0.0)
    anim.append(_anim)

    def _env():
        L.hide_studio()
        L.world_grad("#20262a", "#08090a", strength=0.3)
        L.light("cr_key", "AREA", (0.0, -2.0, 3.5), (0.0, 1.5, 1.5), 300, "#f2f6ff", size=6.0)
        L.light("cr_fill", "AREA", (-4.0, -4.0, 2.0), (0.0, 1.5, 1.5), 90, "#fff1e2", size=3.0)
        L.light("cr_desk", "AREA", (1.5, -0.8, 2.2), (1.5, 0.3, 0.9), 40, "#fff6e8", size=1.2)
    free.update({"lamps": "fixed to the ceiling", "rod_needles": "needles on their dial spindles"})
    embed.update({"room": "floor, walls, ceiling", "cabinets": "panel cabinets stand on the floor against the wall", "rod_map": "dials set into the panel",
                  "rod_needles": "on the dials", "power_meter": "set into the panel", "alarms": "set into the panel", "instruments": "set into the panel", "clock": "on the wall",
                  "desk": "desk on the floor", "keys": "switches set into the desk top", "az5": "set into the desk top",
                  "az5_button": "the button sits in its guard ring", "chair": "on the floor", "lamps": "in the ceiling"})
    return L.finish(parts, anchors, {}, anim, after=[_env], free=free, ground=["room"], floor_z=None, embed_ok=embed,
                    self_group={k: "one assembly" for k in parts}, clip=(0.005, 60.0))
