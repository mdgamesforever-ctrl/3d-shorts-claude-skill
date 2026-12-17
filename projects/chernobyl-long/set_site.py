"""Set "site": the outside of units 3 and 4 (metres, ground z = 0, the unit 4 reactor at the origin, x = east, y = north).

  buildings  unit 4 and unit 3 main blocks (36 m) with their tall reactor halls (71 m), the auxiliary block between them
             carrying the 150 m red-and-white ventilation stack in its steel lattice, the deaerator gallery (50 m) and the
             long turbine hall (31 m) to the north
  wreck      unit 4's reactor hall without its roof, the upper walls broken off in jagged panels, rubble inside with the
             upper lid standing almost on edge, red-hot graphite glowing in the open core, debris on the nearby roofs
  smoke      a plume rising from the open core and leaning with the wind, lit orange from below by the fire
  heli       a transport helicopter (tinted windows, no one visible) crossing over the core; sacks drop from it on
             ballistic arcs into the glowing opening
  shelter    the 1986 concrete shell: walls rising around the wreck (south, west buttress, the stepped north cascade wall),
             then the roof beams laid across
  arch       the 2016 New Safe Confinement (span 257 m, height 108 m, length 162 m) sliding east along its rails
args: time "night" | "dawn" | "day", wreck bool, fire 0..1, smoke 0..1, heli None or [[s, x], ...] (helicopter x, m),
sacks: drop starts at shot fraction (None: no sacks), shelter 0..1 (or keys), arch 0..1 (or keys; 0 = 330 m west, 1 = in
place), stack bool (dismantled 2013-14, so off in the arch view), lights bool (site floodlights at night).
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L

H_MAIN, H_HALL, H_DEA, H_TURB = 36.0, 71.0, 50.0, 31.0
U4 = dict(x0=-35.0, x1=35.0, y0=-35.0, y1=30.0, hx0=-16.0, hx1=16.0, hy0=-30.0, hy1=25.0)
DX3 = -95.0                                               # unit 3 is the mirror of unit 4, 95 m to the west
AUX = dict(x0=-60.0, x1=-35.0, y0=-35.0, y1=30.0, h=45.0)
STACK = (-47.5, -2.5)
DEA = dict(x0=-140.0, x1=45.0, y0=30.0, y1=45.0)
TURB = dict(x0=-420.0, x1=45.0, y0=45.0, y1=95.0)
ARCH_SPAN, ARCH_H, ARCH_LEN, ARCH_T = 257.0, 108.0, 162.0, 12.0
ARCH_X1 = 15.0                                            # east end of the arch when in place
ARCH_TRAVEL = 327.0
PANEL = 6.0


def mats():
    M = {}
    M["concrete"] = L.concrete("site_concrete", "#9a978d", 0.08, 0.45)
    M["concrete_dark"] = L.concrete("site_concrete_dark", "#7d7a72", 0.08, 0.5)
    M["new_conc"] = L.concrete("shelter_concrete", "#a6a49b", 0.1, 0.25)
    M["ground"] = L.paint("site_ground", "#4c5040", 0.95, 0.25, 0.01)
    M["apron"] = L.concrete("site_apron", "#6e6c66", 0.05, 0.3)
    M["window"] = L.simple("site_window", "#1b2228", 0.0, 0.15)
    M["window_lit"] = L.simple("site_window_lit", "#2a2a24", 0.0, 0.3, Emission_Color=L.hexlin("#ffd9a0"), Emission_Strength=1.2)
    M["red"] = L.paint("stack_red", "#a3231c", 0.6, 0.06, 0.05)
    M["white"] = L.paint("stack_white", "#d8d6cf", 0.6, 0.06, 0.05)
    M["lattice"] = L.paint("stack_lattice", "#7b7d78", 0.55, 0.08, 0.05)
    M["rubble"] = L.concrete("rubble", "#5d5a54", 0.2, 0.6)
    M["hot"] = L.red_hot("site_hot_graphite", "#2a2a2c")
    M["lid"] = L.metal("site_lid", "#5d5850", 0.5, 0.08)
    M["steel"] = L.paint("shelter_steel", "#6d6a62", 0.6, 0.12, 0.05)
    M["arch"] = L.metal("arch_skin", "#b9bcbd", 0.5, 0.08, 0.02)
    M["arch_truss"] = L.paint("arch_truss", "#9a9ea0", 0.5, 0.05, 0.05)
    M["rail"] = L.metal("arch_rail", "#6a6a66", 0.35, 0.06)
    M["heli"] = L.paint("heli_paint", "#4d5540", 0.55, 0.1, 0.3)
    M["heli_glass"] = L.simple("heli_glass", "#0c1012", 0.0, 0.05, Coat_Weight=1.0)
    M["rotor"] = L.paint("rotor_blade", "#262725", 0.5, 0.05, 0.3)
    M["rotor_blur"] = L.puff_mat("rotor_blur", "#3a3b38", 0.25, "#000000", 0.0, soft=0.4, detail=1.0)
    M["sack"] = L.paint("sand_sack", "#9b8b6c", 0.95, 0.15, 3.0)
    M["smoke"] = L.puff_mat("site_smoke", "#3b3936", 0.55, "#ff6a24", 0.0, soft=1.5)
    M["lamp"] = L.emit("site_lamp", "#ffcf8a", 8.0)
    M["pole"] = L.paint("lamp_pole", "#5a5c58", 0.6, 0.05, 0.5)
    return M


def _windows(M, x0, x1, y, z_rows, face="-y", step=3.0, w=2.0, h=1.6, lit_frac=0.0, rng=None, x_skip=None):
    """Window strips on a facade: boxes 0.3 m deep, set 0.1 m into the wall (attached)."""
    cs, mi = [], []
    for z in z_rows:
        for x in np.arange(x0 + step / 2, x1, step):
            if x_skip and x_skip(x, z):
                continue
            if face in ("-y", "+y"):
                cs.append((x, y + (-0.1 if face == "-y" else 0.1), z))
            else:
                cs.append((y + (-0.1 if face == "-x" else 0.1), x, z))
            mi.append(1 if rng is not None and rng.random() < lit_frac else 0)
    if not cs:
        return None
    size = (w, 0.3, h) if face in ("-y", "+y") else (0.3, w, h)
    return L.boxes(f"windows_{face}_{x0:.0f}_{y:.0f}", cs, size, [M["window"], M["window_lit"]], mat_index=mi)


def _hall_walls(M, ox, damaged, rng):
    """The tall reactor hall's four walls as 6 m panels (0.5 m thick) from z = H_MAIN up; damaged: the top edge is
    broken off jaggedly (most on the north and east sides), the roof is gone."""
    x0, x1, y0, y1 = U4["hx0"] + ox, U4["hx1"] + ox, U4["hy0"], U4["hy1"]
    cs, ss = [], []
    T = 0.5

    def topz(side, u):
        if not damaged:
            return H_HALL
        base = {"s": 63.0, "w": 60.0, "n": 44.0, "e": 50.0}[side]
        amp = {"s": 9.0, "w": 8.0, "n": 8.0, "e": 12.0}[side]
        return base - amp * (0.5 + 0.5 * math.sin(u * 0.37 + {"s": 0.3, "w": 1.1, "n": 2.0, "e": 2.9}[side])) - rng.uniform(0, 9)

    sides = {"s": ((x0, y0), (x1, y0)), "n": ((x0, y1), (x1, y1)), "w": ((x0, y0), (x0, y1)), "e": ((x1, y0), (x1, y1))}
    for side, (a, b) in sides.items():
        a, b = np.array(a), np.array(b)
        L_ = np.linalg.norm(b - a)
        npn = int(round(L_ / PANEL))
        d = (b - a) / L_
        for i in range(npn):
            c = a + d * (i + 0.5) * L_ / npn
            zt = max(H_MAIN + 1.0, topz(side, i))
            nz = int(math.floor((zt - H_MAIN) / 3.0))
            for k in range(nz):                                    # 3 m courses so the broken edge is stepped
                z = H_MAIN + 3.0 * k + 1.5
                if damaged and k == nz - 1 and rng.random() < 0.35:
                    continue
                if side in "sn":
                    cs.append((c[0], c[1], z))
                    ss.append((L_ / npn - 0.05, T, 2.98))
                else:
                    cs.append((c[0], c[1], z))
                    ss.append((T, L_ / npn - 0.05, 2.98))
    return L.boxes("hall_walls" + ("_u3" if ox else ""), cs, ss, M["concrete"])


def _arch_mesh(M):
    """The NSC: an arch of two skins 12 m apart (span 257 m, top 108 m), 162 m long along x; ribs every 13.5 m with a
    diagonal truss between the skins; built at x in [-ARCH_LEN, 0] and moved by its object location."""
    ang = np.linspace(0, math.pi, 49)
    a_o, b_o = ARCH_SPAN / 2, ARCH_H
    a_i, b_i = a_o - ARCH_T, b_o - ARCH_T

    def prof(a, b):
        return np.stack([a * np.cos(ang), b * np.sin(ang)], 1)        # (y, z)
    Po, Pi = prof(a_o, b_o), prof(a_i, b_i)
    xs = np.linspace(-ARCH_LEN, 0, 13)
    verts, faces = [], []
    for skin, P in (("o", Po), ("i", Pi)):
        b = len(verts)
        for x in (xs[0], xs[-1]):
            for y, z in P:
                verts.append((x, y, z))
        n = len(P)
        for k in range(n - 1):
            if skin == "o":
                faces.append((b + k, b + k + 1, b + n + k + 1, b + n + k))
            else:
                faces.append((b + k, b + n + k, b + n + k + 1, b + k + 1))
    skin = L.mesh("nsc_skin", verts, faces, M["arch"])
    # ribs (end frames and every 13.5 m) between the skins, plus the truss diagonals at the two open ends
    ribs = []
    for x in xs:
        for k in range(0, len(ang) - 1, 2):
            p0o, p1o = Po[k], Po[k + 1]
            p0i, p1i = Pi[k], Pi[k + 1]
            ribs.append(L.tube_path(f"rib_{x:.0f}_{k}", [(x, p0o[0] * 0.995, p0o[1] * 0.995 if p0o[1] > 1 else 0.6), (x, p1i[0], p1i[1] if p1i[1] > 1 else 0.6)], 0.5, M["arch_truss"], n=6))
        ribs.append(L.tube_path(f"rib_in_{x:.0f}", [(x, y, max(z, 0.6)) for y, z in Pi], 0.6, M["arch_truss"], n=8))
    truss = L.join(ribs, "nsc_truss")
    feet = L.boxes("nsc_feet", [(-ARCH_LEN / 2, s * (a_o - ARCH_T / 2), 1.5) for s in (-1, 1)], (ARCH_LEN, ARCH_T + 2, 3.0), M["concrete_dark"])
    ob = L.join([skin, truss, feet], "nsc_arch")
    return ob


def _helicopter(M):
    """A generic heavy transport helicopter, 18 m long, nose toward +x: built at the origin with the rotor hub on top."""
    body = L.lathe("heli_body", [(0.0, -9.0), (0.6, -8.6), (1.25, -7.6), (1.35, -6.5), (1.35, -2.0), (1.15, 0.0), (0.5, 3.0),
                                 (0.35, 6.5), (0.0, 6.9)], [M["heli"]], axis="X", n=32)
    body.data.transform(Matrix.Scale(-1, 4, (1, 0, 0)))         # lathe profile ran nose -> tail along +x: flip the nose to +x
    cab = L.boxes("heli_glass", [(7.5, -1.17, 0.35), (7.5, 1.17, 0.35), (8.35, 0.0, 0.3)], [(1.3, 0.12, 0.6), (1.3, 0.12, 0.6), (0.12, 1.0, 0.5)], M["heli_glass"])
    eng = L.box("heli_engines", (2.5, 0, 1.55), (6.0, 1.6, 0.9), M["heli"])
    mast = L.cyl("heli_mast", (2.0, 0, 1.9), (2.0, 0, 2.6), 0.22, M["rotor"], n=12)
    fin = L.box("heli_fin", (-6.4, 0, 1.4), (1.2, 0.18, 2.6), M["heli"])
    gear = [L.cyl(f"heli_leg_{s}", (4.0 if s == 0 else -1.0, (0.0 if s == 0 else 1.1 * (1 if s == 1 else -1)), -0.9),
                  (4.0 if s == 0 else -1.0, (0.0 if s == 0 else 1.1 * (1 if s == 1 else -1)), -1.9), 0.1, M["rotor"], n=8) for s in (0, 1, 2)]
    hull = L.join([body, cab, eng, mast, fin] + gear, "helicopter")
    bl = []
    for q, a in enumerate(np.linspace(0, 2 * math.pi, 5, endpoint=False)):
        b = L.box(f"blade_{q}", (5.3, 0, 0), (10.6, 0.52, 0.07), M["rotor"])
        b.data.transform(Matrix.Translation((2.0, 0, 2.62)) @ Matrix.Rotation(a, 4, "Z"))
        bl.append(b)
    rotor = L.join(bl, "main_rotor")
    for v in rotor.data.vertices:
        v.co -= Vector((2.0, 0, 0))
    disc = L.sprite_mesh("rotor_disc", 1, M["rotor_blur"])
    tail_r = L.cyl("tail_rotor", (-6.4, 0.1, 2.2), (-6.4, 0.16, 2.2), 1.8, M["rotor_blur"], n=24)
    return hull, rotor, disc, tail_r


def build(time="night", wreck=False, fire=0.0, smoke=0.0, heli=None, sacks=None, shelter=0.0, arch=None, stack=True,
          lights=True, turbine=True, unit3=True, **_):
    M = mats()
    rng = np.random.default_rng(7)
    parts, anchors, anim, post, free, embed = {}, {}, [], [], {}, {}
    T = {k: L.track(v) for k, v in dict(fire=fire, smoke=smoke, shelter=shelter, arch=arch or 0.0).items()}
    # ---------------------------------------------------------------- ground
    g = L.box("ground", (0, 0, -0.5), (3000, 3000, 1.0), M["ground"])
    apron = L.box("apron", (-150, 20, 0.05), (520, 240, 0.1), M["apron"])
    parts["ground"] = [g, apron]
    # ---------------------------------------------------------------- buildings
    blds = []
    for ox, dmg in ((0.0, wreck), (DX3, False)) if unit3 else ((0.0, wreck),):
        blds.append(L.box(f"main_block_{ox:.0f}", (ox, (U4["y0"] + U4["y1"]) / 2, H_MAIN / 2 + 0.1), (U4["x1"] - U4["x0"], U4["y1"] - U4["y0"], H_MAIN), M["concrete"]))
        if not dmg:
            blds.append(L.box(f"hall_roof_{ox:.0f}", (ox, (U4["hy0"] + U4["hy1"]) / 2, H_HALL - 0.6), (U4["hx1"] - U4["hx0"], U4["hy1"] - U4["hy0"], 1.2), M["concrete_dark"]))
        parts[f"hall_{ox:.0f}"] = [_hall_walls(M, ox, dmg, rng)]
        blds.append(_windows(M, ox + U4["x0"], ox + U4["x1"], U4["y0"], (8.0, 16.0, 24.0, 32.0), "-y", rng=rng, lit_frac=0.25 if time == "night" and ox else 0.0))
    if unit3:
        blds.append(L.box("aux_block", ((AUX["x0"] + AUX["x1"]) / 2, (AUX["y0"] + AUX["y1"]) / 2, AUX["h"] / 2 + 0.1), (AUX["x1"] - AUX["x0"], AUX["y1"] - AUX["y0"], AUX["h"]), M["concrete_dark"]))
        blds.append(_windows(M, AUX["x0"], AUX["x1"], AUX["y0"], (10.0, 20.0, 30.0, 40.0), "-y", step=4.0))
    if turbine:
        blds.append(L.box("deaerator", ((DEA["x0"] + DEA["x1"]) / 2, (DEA["y0"] + DEA["y1"]) / 2, H_DEA / 2 + 0.1), (DEA["x1"] - DEA["x0"], DEA["y1"] - DEA["y0"], H_DEA), M["concrete"]))
        blds.append(L.box("turbine_hall", ((TURB["x0"] + TURB["x1"]) / 2, (TURB["y0"] + TURB["y1"]) / 2, H_TURB / 2 + 0.1), (TURB["x1"] - TURB["x0"], TURB["y1"] - TURB["y0"], H_TURB), M["concrete"]))
        blds.append(_windows(M, TURB["y0"] + 2, TURB["y1"] - 2, TURB["x1"], (12.0, 20.0, 27.0), "+x", step=4.0, w=3.0, h=4.0))
    parts["buildings"] = [L.join([b for b in blds if b is not None], "plant_buildings")]
    anchors["unit4"] = (0.0, U4["y0"], 50.0)
    anchors["turbine_hall"] = (20.0, TURB["y0"], 32.0)
    # ---------------------------------------------------------------- ventilation stack (150 m) on the aux block
    if stack and unit3:
        sx, sy = STACK
        segs = []
        for k, z in enumerate(np.arange(AUX["h"], 150.0, 7.5)):
            segs.append(L.cyl(f"stack_{k}", (sx, sy, z), (sx, sy, min(150.0, z + 7.5)), 3.0, M["red" if (k // 1) % 2 == 0 else "white"], n=32))
        lat = []
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            lat.append(L.tube_path(f"leg_{k}", [(sx + 9.0 * math.cos(a), sy + 9.0 * math.sin(a), AUX["h"]), (sx + 4.4 * math.cos(a), sy + 4.4 * math.sin(a), 146.0)], 0.35, M["lattice"], n=8))
        for z in np.arange(AUX["h"] + 8, 146.0, 10.0):
            u = (z - AUX["h"]) / (146.0 - AUX["h"])
            r = (9.0 + (4.4 - 9.0) * u) * math.sqrt(2) / 2 * 1.414
            ring = [(sx + r * math.cos(math.pi / 4 + q * math.pi / 2), sy + r * math.sin(math.pi / 4 + q * math.pi / 2), z) for q in range(5)]
            lat.append(L.tube_path(f"ring_{z:.0f}", ring, 0.18, M["lattice"], n=6))
            for q in range(4):                                   # struts from the ring to the stack
                a = math.pi / 4 + q * math.pi / 2
                lat.append(L.tube_path(f"strut_{z:.0f}_{q}", [(sx + r * math.cos(a), sy + r * math.sin(a), z), (sx + 3.0 * math.cos(a), sy + 3.0 * math.sin(a), z)], 0.14, M["lattice"], n=6))
        parts["stack"] = [L.join(segs, "vent_stack"), L.join(lat, "stack_lattice")]
        anchors["stack"] = (sx, sy, 120.0)
        embed["stack"] = "stack and lattice stand on the aux block roof, struts welded to the stack"
    # ---------------------------------------------------------------- wreck: rubble, lid, hot core, roof debris
    hot_obs = []
    if wreck:
        hx0, hx1, hy0, hy1 = U4["hx0"], U4["hx1"], U4["hy0"], U4["hy1"]
        hot = L.cyls_z("open_core", np.array([[0.0, -2.0]]), 7.0, H_MAIN - 0.2, H_MAIN + 0.3, M["hot"], n=40)
        pcs, psz = [], []
        for i in range(220):
            x, y = rng.uniform(hx0 + 2, hx1 - 2), rng.uniform(hy0 + 2, hy1 - 2)
            if math.hypot(x, y + 2.0) < 7.5:
                continue
            s = rng.uniform(0.8, 3.2)
            pcs.append((x, y, H_MAIN + s * 0.35 - 0.1))
            psz.append((s, s * rng.uniform(0.5, 1.4), s * 0.7))
        chunks = L.boxes("rubble_chunks", pcs, psz, M["rubble"])
        hb = [(x, y, H_MAIN + 0.35) for x, y in rng.uniform(-6.0, 6.0, (40, 2)) + np.array([0, -2.0]) if math.hypot(x, y + 2.0) < 6.5]
        hot_ch = L.boxes("hot_graphite", hb, (0.6, 0.6, 0.6), M["hot"])
        lid = L.cyl("upper_lid", (0, 0, 0), (0, 0, 3.0), 8.5, M["lid"], n=48)
        lid.data.transform(Matrix.Translation((0.0, -2.0 + 6.5, H_MAIN - 1.5)) @ Matrix.Rotation(math.radians(-75), 4, "X") @ Matrix.Translation((0, -8.5, 0)))
        parts["wreck"] = [chunks, hot_ch, hot, lid]
        hot_obs = [hot, hot_ch]
        # debris on the turbine hall and main block roofs
        dcs, dsz = [], []
        for i in range(160):
            if i % 2:
                x, y, z0 = rng.uniform(-30, 45), rng.uniform(TURB["y0"] + 1, TURB["y0"] + 40), H_TURB + 0.1
            else:
                x, y, z0 = rng.uniform(-34, 34), rng.uniform(-34, 29), H_MAIN + 0.1
                if U4["hx0"] - 1 < x < U4["hx1"] + 1 and U4["hy0"] - 1 < y < U4["hy1"] + 1:
                    continue
            s = rng.uniform(0.3, 1.6)
            dcs.append((x, y, z0 + s * 0.3))
            dsz.append((s, s * rng.uniform(0.4, 1.2), s * 0.6))
        parts["roof_debris"] = [L.boxes("roof_debris", dcs, dsz, M["rubble"])]
        embed.update({"wreck": "rubble bed and chunks heaped inside the hall, the lid sunk in the rubble at an angle",
                      "roof_debris": "debris lying on the roofs"})
        anchors["core_open"] = (0.0, -2.0, H_MAIN + 2.0)
        anchors["lid"] = (0.0, 4.5, H_MAIN + 8.0)
    # ---------------------------------------------------------------- smoke plume (sprites)
    NSM = 150
    sm_seed = rng.uniform(0, 1, (NSM, 4))
    smoke_ob = L.sprite_mesh("plume", NSM, M["smoke"])
    smoke_ob.visible_shadow = False                 # 150 see-through sprites in every shadow map cost minutes a frame
    parts["smoke"] = [smoke_ob]
    free["smoke"] = "smoke (gas)"
    # ---------------------------------------------------------------- helicopter and sacks
    if heli is not None:
        hull, rotor, disc, tail_r = _helicopter(M)
        parts["helicopter"] = [hull, rotor, tail_r]
        parts["rotor_disc"] = [disc]
        free.update({"helicopter": "flying", "rotor_disc": "blur of the turning rotor"})
        hx = L.track(heli)
        NS = 10
        sack_list = [L.box(f"sack_{i}", (0, 0, 0), (0.9, 0.55, 0.32), M["sack"], bevel=0.12) for i in range(NS)]
        sacks_ob = sack_list
        parts["sacks"] = sacks_ob
        free["sacks"] = "falling"
        HZ = 200.0
        sack_t = None if sacks is None else float(sacks)     # seconds after the shot starts (negative: dropped before it began)
        sv = rng.uniform(-1, 1, (NS, 3))
        anchors["helicopter"] = (0.0, -2.0, HZ)

        def heli_pos(s):
            return Vector((hx(s), -2.0, HZ))

        def _h(s, t):
            p = heli_pos(s)
            for o in (hull, tail_r):
                o.location = p
            rotor.location = p + Vector((2.0, 0.0, 0.0))
            rotor.rotation_euler = (0, 0, (t * 3.2 * 2 * math.pi) % (2 * math.pi))     # ~3.2 turns a second
            # sacks: pushed out of the side door one by one, then fall freely (the helicopter's forward speed carries them)
            tl = t - L.T0
            dx_ds = (hx(min(1.0, s + 0.01)) - hx(max(0.0, s - 0.01))) / (0.02 * L.SECONDS)
            for i, o in enumerate(sacks_ob):
                if sack_t is None or tl < sack_t + 0.35 * i:
                    o.location = (0, 0, -5000)
                    continue
                td = tl - sack_t - 0.35 * i
                s_rel = max(0.0, s - td / L.SECONDS)
                p0 = heli_pos(s_rel) + Vector((0.5, 1.5, -1.0))
                v0 = np.array([dx_ds + sv[i, 0] * 0.5, 1.0 + sv[i, 1] * 0.4, 0.0])
                pos = np.asarray(L.gravity_arc(np.array(p0[:]), v0, td, drag=0.05)).ravel()
                o.location = (float(pos[0]), float(pos[1]), float(pos[2]))
                if o.location.z < H_MAIN + 0.4:
                    o.location = (o.location.x, o.location.y, -5000)
                o.rotation_euler = (td * (1 + sv[i, 0]), td * (0.7 + sv[i, 1]), td * sv[i, 2])
        anim.append(_h)

        def _disc(s, t):
            p = heli_pos(s) + Vector((2.0, 0, 2.66))
            # a flat disc in the rotor plane: build it from the sprite quad with fixed axes
            R = 10.6
            v = np.array([[-R, -R, 0], [R, -R, 0], [R, R, 0], [-R, R, 0]]) + np.array(p[:])
            disc.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
            disc.data.update()
        post.append(_disc)
    # ---------------------------------------------------------------- the 1986 shelter: walls rising, then roof beams
    sh_walls = None
    if shelter or isinstance(shelter, list):
        x0, x1, y0, y1 = -38.0, 40.0, -42.0, 34.0
        wl = []
        # south wall (stepped buttress panels), west wall, north cascade (3 steps), east wall
        wl.append(("s", L.box("shelter_south", ((x0 + x1) / 2, y0, 0.5), (x1 - x0, 3.0, 1.0), M["new_conc"]), 66.0))
        wl.append(("w", L.box("shelter_west", (x0, (y0 + y1) / 2, 0.5), (3.0, y1 - y0, 1.0), M["new_conc"]), 62.0))
        wl.append(("e", L.box("shelter_east", (x1, (y0 + y1) / 2, 0.5), (3.0, y1 - y0, 1.0), M["new_conc"]), 60.0))
        for k, (yy, hh) in enumerate(((y1 - 2.0, 24.0), (y1 - 5.0, 42.0), (y1 - 8.0, 58.0))):
            wl.append((f"n{k}", L.box(f"shelter_cascade_{k}", ((x0 + x1) / 2, yy, 0.5), (x1 - x0, 5.0, 1.0), M["new_conc"]), hh))
        beams = []
        for k, x in enumerate(np.linspace(x0 + 3, x1 - 3, 14)):
            beams.append(L.cyl(f"roof_pipe_{k}", (x, y0, 66.5), (x, y1 - 8.0, 58.5), 0.6, M["steel"], n=12))
        parts["shelter"] = [o for _, o, _h in wl]
        parts["shelter_roof"] = beams
        embed.update({"shelter": "walls poured against the ruined building", "shelter_roof": "pipe beams resting on the shelter walls"})
        anchors["shelter"] = ((x0 + x1) / 2, y0, 40.0)
        wl_s = [(o, hh, i) for i, (_, o, hh) in enumerate(wl)]

        def _sh(s, t):
            u = T["shelter"](s)
            for o, hh, i in wl_s:
                ui = L.clamp01((u * 1.25 - i * 0.07) / 0.75)
                o.scale = (1.0, 1.0, max(0.001, hh * ui))
            nb = int(math.floor(L.clamp01((u - 0.9) / 0.1) * 14 + 1e-6))     # roof pipes laid one by one, west to east
            for k, b in enumerate(beams):
                b.hide_render = bool(k >= nb)
        anim.append(_sh)
    # ---------------------------------------------------------------- NSC arch on its rails
    if arch is not None:
        A = _arch_mesh(M)
        rails = L.boxes("nsc_rails", [((ARCH_X1 - ARCH_TRAVEL - ARCH_LEN + ARCH_X1) / 2, s * (ARCH_SPAN / 2 - ARCH_T / 2), 0.15) for s in (-1, 1)],
                        (ARCH_TRAVEL + ARCH_LEN + 40, ARCH_T + 6, 0.3), M["rail"])
        parts["arch"] = [A]
        parts["rails"] = [rails]
        embed.update({"rails": "rail beams set into the ground", "arch": "the arch's feet sit on the rails"})
        anchors["arch"] = (ARCH_X1 - ARCH_LEN / 2, -ARCH_SPAN / 2, ARCH_H)

        def _ar(s, t):
            A.location = (ARCH_X1 - ARCH_TRAVEL * (1 - T["arch"](s)), 0.0, 0.3)
        anim.append(_ar)
    # ---------------------------------------------------------------- site floodlights at night
    if time == "night" and lights:
        poles = []
        for (x, y) in ((-70, -70), (30, -75), (70, -20), (-150, -60), (90, 60)):
            poles.append(L.cyl(f"pole_{x}_{y}", (x, y, 0.0), (x, y, 25.0), 0.3, M["pole"], n=8))
            poles.append(L.box(f"lamp_{x}_{y}", (x, y, 25.2), (1.6, 0.8, 0.5), M["lamp"]))
        parts["poles"] = [L.join(poles, "light_poles")]
        embed["poles"] = "poles stand in the ground"
    # ---------------------------------------------------------------- animation: fire, smoke
    st = {}

    def _anim(s, t):
        f = T["fire"](s)
        st["fire"], st["smoke"] = f, T["smoke"](s)
        L.set_value(M["hot"], "temp", 450.0 + 420.0 * f)
        L.set_value(M["hot"], "flick", 0.6 * f)
        L.set_value(M["hot"], "t", t)
        M["smoke"].node_tree.nodes["emit"].outputs[0].default_value = 0.07 * f
        if "fire_light" in st:
            st["fire_light"].data.energy = 2.5e4 * f
    anim.append(_anim)

    def _smoke(s, t):
        sm = st.get("smoke", 0.0)
        if sm <= 0:
            L.set_sprites(smoke_ob, np.zeros((NSM, 3)), np.zeros(NSM), np.zeros(NSM))
            return
        ph = (t * 0.018 + sm_seed[:, 0]) % 1.0                # a puff takes ~55 s to climb out of view
        h = 6.0 + 520.0 * ph ** 0.8
        wind = np.array([0.55, -0.35])                          # leans with a light wind (toward the north-west in 1986 at
        px = (sm_seed[:, 1] - 0.5) * (8 + 0.35 * h) + wind[0] * h * 0.9   # the ground; drawn simply as a steady lean)
        py = -2.0 + (sm_seed[:, 2] - 0.5) * (8 + 0.35 * h) + wind[1] * h * 0.9
        pz = H_MAIN + h
        rad = 6.0 + 0.32 * h
        fade = sm * np.clip(ph * 8, 0, 1) * np.clip((1 - ph) * 3, 0, 1)
        L.set_sprites(smoke_ob, np.stack([px, py, pz], 1), 2.0 * rad, fade, spin=sm_seed[:, 3] * 6.28 + t * 0.03)
    post.append(_smoke)

    def _env():
        L.hide_studio()
        if time == "night":
            L.world_grad("#0b1424", "#020305", horizon="#18222f", strength=1.0)
            L.light("moon", "SUN", (0, 0, 100), (200, 300, 0), 0.35, "#9fb2d8", size=0.4)
            if lights:
                for i, (x, y) in enumerate(((-70, -70), (30, -75), (70, -20), (-150, -60), (90, 60))):
                    L.light(f"flood_{i}", "SPOT", (x, y, 24.0), (0.0, 0.0, 20.0), 4.0e5, "#ffc88a", size=1.0, spot_deg=70, blend=0.8)
        elif time == "dawn":
            L.world_grad("#6f86a6", "#2c2a2e", horizon="#d8a888", strength=0.9)
            L.light("dawn_sun", "SUN", (0, 0, 100), (-300, 400, 0), 1.6, "#ffc69a", size=0.6)
        else:
            L.world_grad("#7fa0c8", "#3c3f3e", horizon="#c9d4dc", strength=1.1)
            L.light("sun", "SUN", (0, 0, 100), (-250, 300, 0), 4.0, "#fff4e6", size=0.4)
        if wreck:
            st["fire_light"] = L.light("fire_glow", "AREA", (0.0, -2.0, H_MAIN + 3.0), (0.0, -2.0, H_MAIN + 200.0), 0.0, "#ff6a24", size=14.0, shadow=False)
            L.light("fire_low", "POINT", (0.0, -2.0, H_MAIN + 1.5), (0, 0, 0), 1.5e3 * float(T["fire"](0.5)), "#ff6020", size=1.0)
    free.update({})
    ground = ["ground"]
    embed.update({"ground": "ground and apron", "buildings": "buildings stand on the apron",
                  "hall_0": "hall walls stand on the main block", f"hall_{DX3:.0f}": "hall walls stand on the main block"})
    self_group = {k: "one structure" for k in parts}
    return L.finish(parts, anchors, {}, anim, post, after=[_env], free=free, ground=ground, floor_z=None, embed_ok=embed,
                    self_group=self_group, clip=(0.5, 6000.0), mist=None)
