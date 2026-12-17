"""Set "channel": macro of one fuel channel and the control-rod channel next to it, sliced lengthwise (true size).

Graphite columns 0.25 m square (blocks 0.6 m tall) with a 114 mm bore; zirconium pressure tube 88 / 80 mm; fuel bundle of
18 rods (13.6 mm zircaloy cladding) in two rings (6 at r 16 mm, 12 at r 32 mm) round a carrier rod, spacer grids every
0.36 m; uranium-oxide pellets 11.5 mm across, 15 mm tall.  Fuel channel at x = 0, rod channel at x = +0.25, the cut
plane is y = 0 (the y < 0 halves are removed toward the camera).  Core bottom at z = 0, top at z = 7; the lower plate
below z = -0.5.
Modes / args (numbers or [[s, v], ...] keys on shot progress):
  power, bias        the reaction's strength and its height profile (bias 1 = crowded at the bottom); drives the blue
                     glow of the water, the number of neutrons in flight and the boiling
  boil               0 water, 1 heavy boiling (bubbles leave the hot cladding and rise, coalescing into steam)
  rod_d              metres the rod has moved down from fully withdrawn (displacer mid-core, 1.25 m of water below it)
  neutrons           show neutrons (small glowing particles: born in the fuel, slowed in graphite, soaked up by water)
  xenon              0..1 dark violet xenon atoms piling up in the fuel
  pellets            0..1 the pellets dropping one by one into an open fuel rod (a separate rig on the bench)
Physics kept: the rod and the displacer are rigid and move together; water is incompressible, so the water the tip
displaces flows out of the bottom of the channel at the same rate; bubbles rise faster as they grow; pellets fall under
gravity and stop dead on the stack (ceramic, no bounce).
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L

P, HB, BORE = 0.25, 0.1225, 0.0575
TO, TI = 0.044, 0.040
Z0, Z1 = -0.5, 7.5
DISP_LEN, ABS_LEN, LINK_LEN, DISP_Z0 = 4.5, 5.12, 1.35, 1.25
RODX = 0.25


def mats():
    M = {}
    M["graphite"] = L.graphite("ch_graphite", hexcol="#2f2f32")
    M["graphite_cut"] = L.graphite("ch_graphite_cut", hexcol="#3c3c40")
    M["zirc"] = L.metal("ch_zirc", "#a3a39c", 0.3, 0.05, 80.0, brushed=(4.0, 4.0, 400.0))
    M["zirc_cut"] = L.metal("ch_zirc_cut", "#cfcec7", 0.2, 0.03, 80.0)
    M["clad"] = L.metal("ch_clad", "#b2b1aa", 0.26, 0.04, 120.0, brushed=(6.0, 6.0, 800.0))
    M["pellet"] = L.simple("ch_uo2", "#1d1815", 0.15, 0.48)
    M["pellet_cut"] = L.simple("ch_uo2_cut", "#2b221d", 0.1, 0.7)
    M["steel"] = L.metal("ch_steel", "#8c8e8c", 0.34, 0.05, 30.0)
    M["steel_cut"] = L.metal("ch_steel_cut", "#c4c3bd", 0.22, 0.03, 30.0)
    M["b4c"] = L.simple("ch_b4c", "#2a2b2d", 0.1, 0.9)
    M["disp_cut"] = L.graphite("ch_displacer_cut", joint=0.0, hexcol="#5a5a60")                # freshly machined graphite
    M["alu"] = L.metal("ch_alu_clad", "#c7cacb", 0.3, 0.05, 60.0, brushed=(4.0, 4.0, 300.0))     # the displacer's aluminium shell
    M["water"] = L.water("ch_water", tint="#d4ecf6", deep="#2a6f9a", alpha=0.06, emit=0.0)
    M["rod_water"] = L.water("ch_rod_water", tint="#c4e4f6", deep="#2f7fc0", alpha=0.12, emit=0.07)
    M["glow"] = L.channel_glow("ch_glow", z0=0.0, h=7.0)
    M["glow_water"] = L.channel_glow("ch_glow_water", z0=0.0, h=7.0, transparent=True)
    M["bubble"] = L.simple("ch_bubble", "#eef7ff", 0.0, 0.04, Alpha=0.7, Emission_Color=L.hexlin("#bfe2ff"), Emission_Strength=0.6)
    L._blend(M["bubble"])
    M["neutron"] = L.emit("ch_neutron", "#cfeaff", 22.0)
    M["xenon"] = L.simple("ch_xenon", "#3b1f5c", 0.1, 0.35, Emission_Color=L.hexlin("#6a2fb0"), Emission_Strength=0.4)
    M["plate"] = L.metal("ch_lower_plate", "#6b6e6e", 0.4, 0.08, 4.0)
    M["bench"] = L.metal("ch_bench", "#55595b", 0.5, 0.1, 3.0)
    return M


def _half_cyl(name, r, z0, z1, mats_, n=20, cx=0.0, r_in=0.0, cy=0.0):
    if r_in > 0:
        prof = [(r_in, z0), (r, z0), (r, z1), (r_in, z1), (r_in, z0)]
    else:
        prof = [(0.0, z0), (r, z0), (r, z1), (0.0, z1), (0.0, z0)]
    return L.lathe(name, prof, mats_, a0=0.0, a1=180.0, n=n, cap=True, center=(cx, cy, 0.0))


def _column_outline(bore=True, n=14):
    ol = [(-HB, 0.0)]
    if bore:
        ol.append((-BORE, 0.0))
        for k in range(1, n):
            a = math.pi - math.pi * k / n
            ol.append((BORE * math.cos(a), BORE * math.sin(a)))
        ol.append((BORE, 0.0))
    ol += [(HB, 0.0), (HB, HB), (-HB, HB)]
    return ol


def _prism(name, outline, cx, z0, z1, mat):
    import set_core as C
    m = len(outline)
    verts = [(x + cx, y, z0) for x, y in outline] + [(x + cx, y, z1) for x, y in outline]
    faces = [(k, (k + 1) % m, m + (k + 1) % m, m + k) for k in range(m)]
    for a, b, c in C._earclip(outline):
        faces.append((c, b, a))
        faces.append((m + a, m + b, m + c))
    return L.mesh(name, verts, faces, mat)


def build(power=1.0, bias=0.0, boil=0.0, rod_d=0.0, neutrons=True, xenon=0.0, pellets=None, window=(-0.6, 2.4), steam_low=0.0,
          flow=1.0, **_):
    M = mats()
    parts, anchors, anim, free, embed = {}, {}, [], {}, {}
    trk = {k: L.track(v) for k, v in dict(power=power, bias=bias, boil=boil, rod_d=rod_d, xenon=xenon, steam_low=steam_low,
                                           flow=flow).items()}
    if pellets is not None:
        return _pellet_rig(M, L.track(pellets))
    # ---------------------------------------------------------------- graphite: sliced columns and a row behind
    XS = (-0.5, -0.25, 0.0, 0.25, 0.5, 0.75)
    FUELX = [cx for cx in XS if cx != RODX]
    cols = []
    for k, cx in enumerate(XS):
        z = Z0
        while z < Z1 - 1e-6:
            z1 = min(Z1, z + 0.6)
            cols.append(_prism(f"blk_{k}_{z:.1f}", _column_outline(True), cx, z + 0.0015, z1 - 0.0015, M["graphite_cut"]))
            z = z1
    behind = L.boxes("graphite_behind", [(cx, 0.25, (Z0 + Z1) / 2) for cx in XS], (2 * HB, 2 * HB, Z1 - Z0), M["graphite"])
    parts["graphite"] = [L.join(cols, "graphite_blocks"), behind]
    parts["sleeves"] = [_half_cyl(f"sleeves_{cx}", BORE - 0.0005, Z0 + 0.002, Z1 - 0.002, [M["graphite"], M["graphite_cut"]], n=24, cx=cx,
                                  r_in=TO + 0.0005) for cx in XS]
    parts["plate"] = [L.box("lower_plate", (0.125, 0.06, Z0 - 0.4), (1.6, 0.6, 0.8), M["plate"])]
    # ---------------------------------------------------------------- tubes
    parts["tubes"] = [_half_cyl(f"tube_{cx}", TO, -1.4, 8.6, [M["zirc"], M["zirc_cut"]], n=32, cx=cx, r_in=TI) for cx in XS]
    # ---------------------------------------------------------------- fuel bundles (sliced); pellets drawn in the camera's window
    fz0, fz1 = 0.0, 7.0
    rods_cut, rods_back = [], []
    for ring_r, n_r in ((0.016, 6), (0.032, 12)):
        for q in range(n_r):
            a = 2 * math.pi * q / n_r
            px, py = ring_r * math.cos(a), ring_r * math.sin(a)
            if py < -1e-6:
                continue
            if abs(py) < 1e-6:
                rods_cut.append(px)
            else:
                rods_back.append((px, py))
    w0, w1 = window
    fu = []
    for cx in FUELX:
        detail = abs(cx) < 1e-6
        for px, py in rods_back:
            fu.append(L.cyl(f"fuelrod_{cx}_{px:.3f}_{py:.3f}", (cx + px, py, fz0), (cx + px, py, fz1), 0.0068, M["clad"], n=12 if not detail else 16))
        for px in rods_cut:
            fu.append(_half_cyl(f"clad_cut_{cx}_{px}", 0.0068, fz0, fz1, [M["clad"], M["zirc_cut"]], n=16, cx=cx + px, r_in=0.0059))
            if detail:
                z = fz0 + math.floor((max(fz0, w0) - fz0) / 0.015) * 0.015
                pel = []
                while z < min(fz1, w1) - 1e-6:
                    pel.append(_half_cyl(f"pel_{px}_{z:.3f}", 0.00575, z + 0.0004, z + 0.0146, [M["pellet"], M["pellet_cut"]], n=12, cx=px))
                    z += 0.015
                if pel:
                    fu.append(L.join(pel, f"pellets_{px}"))
            else:
                fu.append(_half_cyl(f"fill_{cx}_{px}", 0.00575, fz0, fz1, [M["pellet"], M["pellet_cut"]], n=12, cx=cx + px))
        fu.append(_half_cyl(f"carrier_{cx}", 0.0075, fz0 - 0.2, fz1 + 0.2, [M["clad"], M["zirc_cut"]], n=16, cx=cx))
        for zg in np.arange(0.2, 7.0, 0.36):
            fu.append(_half_cyl(f"grid_{cx}_{zg:.2f}", 0.0395, zg, zg + 0.02, [M["steel"], M["steel_cut"]], n=32, cx=cx, r_in=0.0375))
    parts["fuel"] = [L.join(fu, "fuel_bundles")]
    anchors.update({"fuel": (0.032, -0.01, 1.2), "pellets": (0.016, -0.005, 0.9), "tube": (-0.044, -0.01, 1.6),
                    "graphite": (-0.125, -0.01, 1.4), "water": (-0.026, -0.01, 0.5)})
    # ---------------------------------------------------------------- water in the fuel channels (glowing with the reaction)
    parts["water"] = [_half_cyl(f"channel_water_{cx}", TI - 0.0004, -1.4, 8.6, [M["glow_water"], M["glow_water"]], n=24, cx=cx, cy=0.0006) for cx in FUELX]
    parts["water"] += [L.lathe(f"channel_glow_{cx}", [(TI - 0.0006, 0.0), (TI - 0.0006, 7.0)], [M["glow"]], a0=0.0, a1=180.0, n=24,
                               cap=False, center=(cx, 0, 0)) for cx in FUELX]
    # ---------------------------------------------------------------- control rod in its channel
    rr = 0.0345
    ab = _half_cyl("absorber", rr, 0.0, ABS_LEN, [M["steel"], M["b4c"]], n=24, cx=RODX)
    lk = _half_cyl("telescope", 0.014, 0.0, LINK_LEN, [M["steel"], M["steel_cut"]], n=16, cx=RODX)
    dp = _half_cyl("displacer", rr, 0.0, DISP_LEN, [M["alu"], M["disp_cut"]], n=24, cx=RODX)    # graphite in an aluminium tube
    rw = _half_cyl("rod_water", TI - 0.0008, 0.0, 1.0, [M["rod_water"], M["rod_water"]], n=24, cx=RODX, cy=0.0006)
    parts["absorber"], parts["link"], parts["displacer"], parts["rod_water"] = [ab], [lk], [dp], [rw]
    # ---------------------------------------------------------------- bubbles (vapour leaving the hot cladding)
    NB = 700
    bob, bbase = L.particle_mesh("bubbles", NB, M["bubble"], 0.0022, "tet")
    rb = np.random.default_rng(3)
    b_src = np.array([rods_cut[q % len(rods_cut)] for q in range(NB)]) + rb.choice([-1, 1], NB) * 0.0075
    b_y = rb.uniform(-0.012, 0.03, NB)
    b_ph = rb.uniform(0, 1, NB)
    b_z0 = rb.uniform(0.0, 7.0, NB)
    b_sz = rb.uniform(0.5, 1.6, NB)
    b_rnd = rb.uniform(0, 1, NB)
    parts["bubbles"] = [bob]
    # ---------------------------------------------------------------- water pushed out of the bottom of the rod channel
    NW = 160
    wob, wbase = L.particle_mesh("displaced_water", NW, M["rod_water"], 0.0035, "tet")
    rw2 = np.random.default_rng(4)
    w_off = rw2.uniform(-0.03, 0.03, (NW, 2))
    w_ph = rw2.uniform(0, 1, NW)
    parts["outflow"] = [wob]
    # ---------------------------------------------------------------- neutrons
    NN = 260 if neutrons else 0
    nob = None
    if NN:
        nob, nbase = L.particle_mesh("neutrons", NN, M["neutron"], 0.0028, "ico")
        rn = np.random.default_rng(6)
        n_z = rn.uniform(0.0, 7.0, NN)
        n_ang = rn.uniform(0, 2 * math.pi, NN)
        n_life = rn.uniform(0.5, 1.1, NN)
        n_ph = rn.uniform(0, 1, NN)
        n_r = rn.uniform(0, 1, NN)
        n_k = rn.uniform(0, 1, NN)
        parts["neutrons"] = [nob]
        anchors["neutrons"] = (-0.12, -0.02, 1.0)
    # ---------------------------------------------------------------- xenon
    NX = 120
    xob, xbase = L.particle_mesh("xenon", NX, M["xenon"], 0.0045, "ico")
    rx_ = np.random.default_rng(8)
    x_pos = np.stack([rx_.choice(rods_cut + [p for p, _ in rods_back], NX) + rx_.uniform(-0.004, 0.004, NX),
                      rx_.uniform(-0.002, 0.004, NX) - 0.008, rx_.uniform(0.0, 7.0, NX)], 1)
    x_rank = rx_.uniform(0, 1, NX)
    parts["xenon"] = [xob]
    anchors["xenon"] = (0.0, -0.02, 1.2)
    anchors.update({"absorber": (RODX, -0.02, 5.0), "displacer": (RODX, -0.02, 3.0), "tip": (RODX, -0.02, DISP_Z0 + 0.3),
                    "rod_water": (RODX, -0.02, 0.5), "rod": (RODX, -0.02, 3.0)})
    view = {}

    def profile(z, b):
        zn = np.clip(z / 7.0, 0, 1)
        return (1 - b) * np.sin(np.pi * (0.1 + 0.8 * zn)) + b * 2.2 * np.exp(-5 * zn)

    def _anim(s, t):
        pw, b, bo = trk["power"](s), trk["bias"](s), trk["boil"](s)
        for key, v in (("power", pw), ("bias", b), ("steam", bo), ("t", t), ("steam_low", trk["steam_low"](s))):
            L.set_value(M["glow"], key, v)
            L.set_value(M["glow_water"], key, v * (0.35 if key == "power" else 1.0))
        # rod
        dep = trk["rod_d"](s)
        zd = DISP_Z0 - dep
        dp.matrix_world = Matrix.Translation((0, 0, zd))
        lk.matrix_world = Matrix.Translation((0, 0, zd + DISP_LEN))
        ab.matrix_world = Matrix.Translation((0, 0, zd + DISP_LEN + LINK_LEN))
        wl = max(1e-3, zd + 1.4)
        rw.matrix_world = Matrix.Translation((0, 0, -1.4)) @ Matrix.Scale(wl, 4, Vector((0, 0, 1)))
        # displaced water: streams out of the channel bottom while the rod moves (speed = the rod's speed)
        ds = 0.02
        v_rod = (trk["rod_d"](min(1.0, s + ds)) - trk["rod_d"](max(0.0, s - ds))) / (2 * ds * L.SECONDS)
        if v_rod > 0.02:
            ph = (w_ph + t * 0.9) % 1.0
            wp = np.stack([RODX + w_off[:, 0], 0.012 + np.abs(w_off[:, 1]) * 0.5, -1.4 - 1.2 * ph + zd * 0], 1)
            wp[:, 2] = np.minimum(zd - 0.05, -0.05) - 1.3 * ph
            L.set_particles(wob, wbase, wp, np.clip(v_rod * 4, 0, 1) * (1 - ph))
        else:
            L.set_particles(wob, wbase, np.zeros((NW, 3)), np.zeros(NW))
        # bubbles: born on the cladding where it is hot enough, rise and grow; more and higher with boiling
        if bo > 0.01:
            ph = (b_ph + t * (0.6 + 0.8 * b_sz) / 1.5) % 1.0
            zb = b_z0 + 1.5 * ph
            heat = profile(zb, b)
            on = (b_rnd < bo * (0.25 + 0.9 * np.clip(zb / 7.0, 0, 1)) + trk["steam_low"](s) * np.exp(-zb / 1.2)) & (zb < 7.0) & (zb > 0)
            sc = b_sz * (0.4 + 1.4 * ph) * on * np.clip(heat, 0.2, 1.5)
            xb = b_src + 0.004 * np.sin(t * 9 + b_rnd * 30) * ph
            L.set_particles(bob, bbase, np.stack([xb, b_y, zb], 1), sc)
        else:
            L.set_particles(bob, bbase, np.zeros((NB, 3)), np.zeros(NB))
        # neutrons: each lives a short flight out of the fuel into the graphite and back; density follows the power
        if NN:
            ph = (n_ph + t / n_life) % 1.0
            cyc = np.floor(n_ph + t / n_life)
            zz = (n_z + 0.37 * cyc * 7.0) % 7.0
            dens = pw * profile(zz, b) / 2.2
            alive = n_k < np.clip(dens, 0, 1)
            # flight: out radially from the fuel (fast, straight), then slow zig-zag in the graphite (moderated)
            d1 = np.minimum(ph, 0.25) / 0.25
            d2 = np.clip((ph - 0.25) / 0.75, 0, 1)
            reach = 0.06 + 0.22 * n_r
            xx = np.cos(n_ang) * reach * d1 + 0.03 * np.sin(n_ang * 7 + ph * 9) * d2
            yy = np.full(NN, -0.012)
            zz2 = zz + np.sin(n_ang) * reach * 0.6 * d1 + 0.05 * np.cos(n_ang * 5 + ph * 7) * d2
            soaked = (np.abs(xx) < TI) & (d2 > 0.2) & (bo < 0.5)         # most that wander back into water are soaked up
            vis = alive & ~(soaked & (n_r < 0.6))
            sc = vis * (1.0 - 0.6 * d2)
            L.set_particles(nob, nbase, np.stack([xx, yy, zz2], 1), sc)
        xn = trk["xenon"](s)
        L.set_particles(xob, xbase, x_pos, (x_rank < xn).astype(float))
    anim.append(_anim)

    def _env():
        L.hide_studio()
        L.world_grad("#161b20", "#050607", strength=0.35)
        L.light("key_ch", "AREA", (-0.9, -1.6, 2.2), (0.1, 0, 0.8), 160, "#fff1e2", size=1.2)
        L.light("fill_ch", "AREA", (1.2, -1.2, 0.4), (0.1, 0, 0.8), 45, "#dce8ff", size=1.4)
        L.light("rim_ch", "AREA", (0.2, 1.5, 3.0), (0.1, 0, 1.0), 80, "#e8eef8", size=1.0)
        L.light("glow_ch", "AREA", (0.0, -0.25, 1.0), (0.0, 0.5, 1.0), 0.0, "#5f9dff", size=0.6, shadow=False)
    for k in ("bubbles", "neutrons", "xenon", "outflow"):
        free[k] = {"bubbles": "vapour bubbles in the water", "neutrons": "neutrons in flight (shown as glowing dots)",
                   "xenon": "xenon atoms inside the fuel (shown as dark violet dots)", "outflow": "water flowing out of the channel"}[k]
        embed[k] = "inside the channel"
    free.update({"absorber": "hangs on its drive cable (above the frame)", "link": "part of the rod", "displacer": "part of the rod",
                 "rod_water": "water inside the rod channel", "water": "water inside the fuel channel",
                 "fuel": "the bundle hangs from the channel head (above the frame)", "tubes": "held by the lid and the lower plate (outside the frame)",
                 "sleeves": "graphite rings around the tube"})
    embed.update({"graphite": "graphite blocks stacked into columns", "sleeves": "rings fit in the bore", "tubes": "tube runs in the bore",
                  "fuel": "inside the tube", "water": "inside the tube", "absorber": "inside its tube", "link": "inside its tube",
                  "displacer": "inside its tube", "rod_water": "inside its tube", "plate": "the columns stand on the lower plate"})
    return L.finish(parts, anchors, {}, anim, after=[_env], free=free, ground=["plate"], floor_z=None, embed_ok=embed,
                    self_group={"graphite": "blocks stacked on each other", "fuel": "the fuel bundle assembly"}, clip=(0.003, 60.0))


def _pellet_rig(M, fill):
    """One open fuel rod standing in a jig on the bench, pellets dropping into it one after another and stacking."""
    parts, anchors, free, embed = {}, {}, {}, {}
    H = 0.45
    bench = L.box("bench", (0, 0.05, -0.02), (0.6, 0.4, 0.04), M["bench"])
    jig = L.box("jig", (0, 0.0, 0.03), (0.08, 0.08, 0.06), M["steel"])
    clad = L.lathe("clad_open", [(0.0059, 0.0), (0.0068, 0.0), (0.0068, H), (0.0059, H), (0.0059, 0.0)], [M["clad"], M["zirc_cut"]],
                   a0=0.0, a1=180.0, n=24, cap=True, center=(0, 0, 0.0))
    clad_back = L.lathe("clad_back", [(0.0059, 0.0), (0.0068, 0.0), (0.0068, H), (0.0059, H), (0.0059, 0.0)], [M["clad"], M["zirc_cut"]],
                        a0=180.0, a1=360.0, n=24, cap=True, center=(0, 0, 0.0))
    clad_back.hide_render = bool(True)                                         # the front half is cut away to show the stack
    endcap = L.cyl("end_plug", (0, 0, 0.0), (0, 0, 0.012), 0.0068, M["clad"], n=24)
    for o in (clad, endcap):
        o.location = (0, 0, 0.06)
    parts["bench"], parts["jig"], parts["rod"] = [bench], [jig], [clad, endcap]
    N = 28
    pels = []
    for q in range(N):
        p = L.cyl(f"pellet_{q}", (0, 0, 0), (0, 0, 0.0146), 0.00575, M["pellet"], n=24)
        pels.append(p)
    parts["pellets"] = pels
    tray = L.box("pellet_tray", (0.14, 0.0, 0.006), (0.12, 0.08, 0.012), M["steel"])
    parts["tray"] = [tray]
    anchors.update({"pellets": (0.0, -0.01, 0.12), "rod": (0.0, -0.007, 0.3)})
    z_base = 0.06 + 0.012
    g = 9.81

    def _anim(s, t):
        f = fill(s)
        k = f * N
        for q, p in enumerate(pels):
            zr = z_base + q * 0.015
            # each pellet is released from the rod mouth at its turn and falls freely down the tube onto the stack
            u = k - q
            if u <= 0:
                p.location = (0.14 + (q % 4 - 1.5) * 0.017, (q // 4 % 2 - 0.5) * 0.02, 0.012)
                p.rotation_euler = (math.pi / 2, 0, 0)
                p.hide_render = bool(q > N - 1)
            else:
                drop = 0.06 + H - (zr - 0.06)
                tf = math.sqrt(2 * drop / g)
                tt = min(u * 0.25, tf + 0.0)
                z = 0.06 + H + 0.01 - 0.5 * g * tt * tt
                p.location = (0.0, 0.0, max(zr, z))
                p.rotation_euler = (0, 0, 0)
    for k in ("pellets",):
        free[k] = "pellets in the tray or falling into the rod"
        embed[k] = "pellets sit in the tray, stack on each other inside the rod"
    embed.update({"rod": "end plug welded into the cladding; the rod stands in the jig", "jig": "on the bench", "tray": "on the bench"})

    def _env():
        L.hide_studio()
        L.world_grad("#1a1f24", "#060708", strength=0.35)
        L.light("key_p", "AREA", (-0.3, -0.5, 0.7), (0, 0, 0.2), 40, "#fff1e2", size=0.4)
        L.light("fill_p", "AREA", (0.5, -0.4, 0.2), (0, 0, 0.2), 10, "#dce8ff", size=0.5)
        L.light("rim_p", "AREA", (0.1, 0.5, 0.8), (0, 0, 0.2), 25, "#e8eef8", size=0.3)
    return L.finish(parts, anchors, {}, [_anim], after=[_env], free=free, ground=["bench"], floor_z=None, embed_ok=embed,
                    self_group={"pellets": "pellets stacked on each other", "rod": "rod and its plug"}, clip=(0.002, 20.0))
