"""Set "booster": one Solid Rocket Booster and its parts at true scale (metres).

  mode "segments"  the booster stacked from its segments on the launcher deck inside the assembly building: each
                   segment hangs from the crane's lifting beam and is lowered onto the one below (stack = how many are
                   in place, 0..5: aft skirt + aft segment, two centre segments, forward segment, forward skirt + nose)
  mode "cut"       the booster with a quarter wedge cut away along its length (x < 0, y < 0; a camera on that side looks in): steel case,
                   insulation, the propellant with its bore (a star-shaped bore in the forward segment); burn lights the
                   bore and fills it with flame flowing to the nozzle; bulge swells the case between the joints
                   (drawn exaggerated; the true swelling is a few millimetres)
  mode "joint3d"   one field joint at true scale, three quarters of the ring (a 90-degree wedge cut away toward -Y):
                   the clevis with the two O-rings in their grooves all the way round, the upper segment's tang
                   lowering into the slot (mate), the 177 pins sliding in from outside (pins)
  mode "fuel"      a cut block of propellant: rubbery binder, white ammonium-perchlorate crystals, aluminium powder;
                   a steel probe presses into it and it springs back like a rubber eraser

Coordinates: booster axis = z axis, the bottom of the aft skirt at z = 0 ("segments", "cut"); "joint3d": the top of
the clevis at z = 0, the booster axis at x = y = 0; "fuel": block top at z = 0.
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L
import stack as ST
import set_joint as SJ

R = ST.R_SRB
SEG_Z = [0.0, 3.3, ST.FIELD_JOINTS[0], ST.FIELD_JOINTS[1], ST.FIELD_JOINTS[2], 38.4, 45.5]   # skirt, segments, nose
T_CASE = 0.0127
T_INS = 0.04
R_PROP = R - T_CASE - T_INS
R_BORE = 0.60                                       # cylindrical bore radius (aft segments; it tapers wider at the aft end)


def mats():
    M = ST.mats()
    M["steel_cut"] = L.metal("case_cut", "#9a9da1", rough=0.38, var=0.05, scale=60.0)
    M["insul"] = L.principled("insul_b", "#34372f", 0.0, 0.85)[0]
    m, p = L.principled("prop_b", "#6f675d", 0.0, 0.85)
    nt = m.node_tree
    vec = L._coords(nt, (6, 6, 6))
    nz = L._noise(nt, vec, 3.0, 6.0, 0.7)
    nt.links.new(L._bump(nt, nz.outputs["Fac"], 0.2, 0.01), p.inputs["Normal"])
    M["prop"] = m
    # the bore surface: the same propellant, glowing when it burns
    m, p = L.principled("bore_fire", "#4a443d", 0.0, 0.9, **{"Emission Color": L.hexlin("#ffb54d"), "Emission Strength": 0.0})
    M["bore"] = m
    M["fire"] = L.puff_mat("bore_flame", "#ffe0a0", 0.85, "#ff9a3a", 10.0, soft=1.0)
    M["deck"] = L.steel_paint("deck", "#55585a", 0.6, 0.25)
    M["cable"] = L.metal("crane_cable", "#3a3a3a", rough=0.5)
    M["beam"] = L.steel_paint("lift_beam", "#c9a227", 0.5, 0.2)
    M["concrete"] = L.concrete("vab_floor", "#7c7a74")
    M["viton"] = L.principled("viton_b", "#141417", 0.0, 0.45, **{"Coat Weight": 0.2})[0]
    M["pin"] = L.metal("pin_b", "#9a9b9c", rough=0.28)
    M["clevis_steel"] = L.metal("clevis_steel_b", "#8e9093", rough=0.42, var=0.08, scale=20.0)
    return M


# ------------------------------------------------------------------------------------------- segments
def seg_profile(z0, z1, first=False, last=False):
    """Outer skin of one piece of the booster between z0 and z1 (lathe profile)."""
    full = ST.srb_profile()
    pts = [(r, z) for r, z in full if z0 - 1e-6 <= z <= z1 + 1e-6]
    if not first:
        pts = [(0.001, z0), (R, z0)] + [p for p in pts if p[1] > z0 + 1e-6]
    if not last:
        pts = [p for p in pts if p[1] < z1 - 1e-6] + [(R, z1), (0.001, z1)]
    return pts


def pin_ring(name, zc, mat, n=177, r0=R - 0.002, r1=R + 0.014, rp=0.017, k=8):
    """The heads of the 177 pins round a field joint (one mesh): short radial cylinders on the clevis's outer face."""
    V, F = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        u = np.array([math.cos(a), math.sin(a), 0.0])
        t = np.array([-math.sin(a), math.cos(a), 0.0])
        zz = np.array([0.0, 0.0, 1.0])
        b = len(V)
        for r in (r0, r1):
            for j in range(k):
                c = 2 * math.pi * j / k
                V.append(tuple(u * r + (t * math.cos(c) + zz * math.sin(c)) * rp + zz * zc))
        for j in range(k):
            j2 = (j + 1) % k
            F.append((b + j, b + j2, b + k + j2, b + k + j))
        F.append(tuple(b + k + j for j in range(k)))
    return L.mesh(name, V, F, mat)


def build_segments(M, stack=5.0, **_):
    parts = {}
    floor = L.box("vab_floor", (0, 0, -0.9), (80, 80, 1.2), M["concrete"])     # floor top at -0.3
    deck = L.box("ml_deck", (0, 0, -0.15), (16, 12, 0.3), M["deck"])           # the launcher deck standing on it
    posts = [L.cyl(f"holddown{k}", (math.cos(a) * 2.2, math.sin(a) * 2.2, 0.0), (math.cos(a) * 2.2, math.sin(a) * 2.2, 0.35), 0.25,
                   M["deck"], n=12) for k, a in enumerate(np.radians([45, 135, 225, 315]))]
    parts["floor"] = [floor]
    parts["deck"] = [deck] + posts
    pieces = []
    names = ["aft_skirt", "aft_segment", "aft_centre", "fwd_centre", "fwd_segment", "nose"]
    groups = []
    for i in range(6):
        z0, z1 = SEG_Z[i], SEG_Z[i + 1]
        ob = L.lathe(f"seg_{names[i]}", seg_profile(z0, z1, first=(i == 0), last=(i == 5)), M["srb"], n=64, smooth=True)
        objs = [ob]
        if i == 0:
            objs.append(L.lathe("seg_nozzle", [(1.86, 0.25), (1.45, 1.1), (0.92, 2.0), (0.62, 2.9), (0.95, 3.2), (R - 0.004, 3.3)], M["srb_dark"], n=48))
        if 1 <= i <= 3:                                      # the clevis at the top of each lower segment: bare steel, pin heads
            objs.append(L.lathe(f"clevis_band{i}", [(R - 0.01, z1 - 0.42), (R + 0.006, z1 - 0.41), (R + 0.006, z1 - 0.002),
                                                     (R - 0.01, z1 - 0.001)], M["clevis_steel"], n=96, smooth=True))
            objs.append(pin_ring(f"pin_heads{i}", z1 - 0.2, M["pin"]))
        # lifting beam and cables on every piece but the aft skirt (it already stands on the deck)
        if i >= 1:
            zt = z1 if i < 5 else z1
            beam = L.box(f"lift_beam{i}", (0, 0, zt + 1.2), (5.2, 0.5, 0.5), M["beam"])
            cables = [L.cyl(f"sling{i}{k}", (sx * 1.7, sy * 0.0 + sy * 1.2, zt), (sx * 2.2, 0.0, zt + 1.0), 0.03, M["cable"], n=8)
                      for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (1, -1), (-1, -1)))]
            hook = L.cyl(f"hoist{i}", (0, 0, zt + 1.45), (0, 0, zt + 120.0), 0.05, M["cable"], n=8)
            objs += [beam, hook] + cables
        root = L.parent_to(objs, f"piece{i}")
        groups.append((root, objs))
        pieces.append(objs)
        parts[f"piece{i}"] = objs
    sf = L.track(stack, 5.0)

    def anim(s, t):
        n = sf(s)
        for i, (root, objs) in enumerate(groups):
            k = L.clamp01(n - (i - 1)) if i >= 1 else 1.0
            # lowered slowly on the crane, the last metre creeping (a few cm/s), then it sits on the joint
            off = 30.0 * (1 - L.smooth(k)) ** 1.6
            root.location.z = off
            hide = k <= 0.0 and i >= 1
            for o in objs:
                o.hide_render = hide
                if o.name.startswith(("lift_beam", "hoist", "sling")):
                    o.hide_render = hide or k >= 1.0

    def env():
        L.hide_studio()
        L.world_grad("#6b7178", "#2a2c2f", strength=1.0)
        L.light("high_bay", "AREA", (0, -10, 80), (0, 0, 20), 1.2e5, "#f4f1e8", size=30)
        L.light("side", "AREA", (-30, -25, 25), (0, 0, 20), 2.5e4, "#dfe8f5", size=15)
        L.light("rim", "AREA", (25, 30, 30), (0, 0, 20), 1.5e4, "#ffe9d2", size=12)
        vs = L.principled("vab_steel", "#5b5f63", 0.5, 0.6)[0]
        cols = [L.box(f"vab_col{k}", (x, 35.0, 59.7), (2.0, 2.0, 120.0), vs) for k, x in enumerate((-30, -10, 10, 30))]
        # the high bay's back wall and work platforms (the booster stands clear of them)
        L.box("vab_wall", (0.0, 37.5, 59.7), (120.0, 1.0, 120.0), L.concrete("vab_wall_c", "#8a8c8c", scale=0.2))
        for k, z in enumerate((12.0, 24.0, 36.0)):
            for sx in (-1, 1):
                L.box(f"vab_platform{k}{sx}", (sx * 17.2, 31.0, z), (12.0, 12.0, 0.6), vs)

    joints = {f"joint{k}": (R + 0.05, 0.0, z) for k, z in enumerate(ST.FIELD_JOINTS)}
    anchors = dict(joints, booster=(0, -R, 25.0), segment=(R, 0, 17.0))
    free = {f"piece{i}": "hangs from the crane's hoist cable (crane above the frame)" for i in range(1, 6)}
    embed = {f"piece{i}": "lifting slings fixed to the segment's lifting points" for i in range(6)}
    embed["deck"] = "hold-down posts in the deck"
    embed["piece0"] = "nozzle inside the aft skirt"
    return parts, anchors, [anim], [], [env], free, ["floor"], embed, {}


# ------------------------------------------------------------------------------------------- cut
def half_tube(name, z0, z1, r_in, r_out, mat_side, mat_cut, nz=2, na=48, r_in_f=None, a0=0.0, a1=180.0):
    """A thick tube between z0..z1 and radii r_in..r_out over angles a0..a1 (degrees), closed on the cut planes and the
    ends.  r_in_f(theta) may shape the inner surface (a star bore)."""
    V, F, MI = [], [], []
    angs = np.radians(np.linspace(a0, a1, na + 1))
    zs = np.linspace(z0, z1, nz + 1)
    for z in zs:
        for a in angs:
            ri = r_in_f(a) if r_in_f else r_in
            V.append((ri * math.cos(a), ri * math.sin(a), z))
        for a in angs:
            V.append((r_out * math.cos(a), r_out * math.sin(a), z))
    m = na + 1
    row = 2 * m
    for k in range(nz):
        b0, b1 = k * row, (k + 1) * row
        for i in range(na):
            F.append((b0 + i + 1, b0 + i, b1 + i, b1 + i + 1)); MI.append(0)              # inner surface
            F.append((b0 + m + i, b0 + m + i + 1, b1 + m + i + 1, b1 + m + i)); MI.append(0)  # outer surface
        # cut planes at a0 and a1
        F.append((b0 + 0, b0 + m, b1 + m, b1 + 0)); MI.append(1)
        F.append((b0 + m + na, b0 + na, b1 + na, b1 + m + na)); MI.append(1)
    for b, flip in ((0, False), (nz * row, True)):
        for i in range(na):
            f = (b + i, b + i + 1, b + m + i + 1, b + m + i)
            F.append(tuple(reversed(f)) if not flip else f); MI.append(1)
    ob = L.mesh(name, V, F, [mat_side, mat_cut], mat_index=MI)
    for pg in ob.data.polygons:
        pg.use_smooth = pg.material_index == 0
    return ob


def build_cut(M, burn=0.0, bulge=0.0, **_):
    parts = {}
    A0, A1 = -90.0, 180.0                     # a quarter wedge (x < 0, y < 0) cut away; a camera on that side looks in
    pad = L.box("stand", (0, 0, -0.25), (12, 12, 0.6), M["deck"])          # top at 0.05: the skirt stands on it
    parts["stand"] = [pad]
    case_objs, ins_objs, prop_objs = [], [], []
    # aft skirt and nozzle as solid outer shells (cut in half), the motor from z 3.3 to 38.4
    skirt = L.lathe("cut_skirt", [(2.10, 0.05), (2.62, 0.12), (2.55, 0.6), (R + 0.04, 3.2), (R, 3.3), (R - 0.03, 3.3), (2.5, 0.6),
                                  (2.05, 0.12), (2.10, 0.05)], [M["srb"], M["steel_cut"]], a0=A0, a1=A1, n=64, cap=True)
    noz = L.lathe("cut_nozzle", [(1.86, 0.25), (1.45, 1.1), (0.92, 2.0), (0.62, 2.9), (0.95, 3.2), (R - 0.004, 3.3), (R - 0.05, 3.3),
                                 (0.92, 3.24), (0.58, 2.9), (0.88, 2.0), (1.4, 1.1), (1.8, 0.25), (1.86, 0.25)], [M["srb_dark"], M["steel_cut"]], a0=A0, a1=A1,
                  n=48, cap=True)
    parts["skirt"] = [skirt, noz]
    zj = [3.3] + list(ST.FIELD_JOINTS) + [38.4]
    for k in range(4):
        z0, z1 = zj[k], zj[k + 1]
        case_objs.append(half_tube(f"case{k}", z0, z1, R - T_CASE, R, M["srb"], M["steel_cut"], nz=12, na=72, a0=A0, a1=A1))
        ins_objs.append(half_tube(f"ins{k}", z0 + 0.01, z1 - 0.01, R_PROP, R - T_CASE, M["insul"], M["insul"], nz=12, na=72, a0=A0, a1=A1))
        if k == 3:
            star = lambda a: R_BORE * 0.75 + 0.42 * abs(((a * 11 / (2 * math.pi)) % 1.0) - 0.5) * 2   # 11-point star bore
            prop_objs.append(half_tube(f"prop{k}", z0 + 0.06, z1 - 0.2, 0, R_PROP, M["bore"], M["prop"], nz=12, na=198, r_in_f=star, a0=A0, a1=A1))
        else:
            rb = R_BORE + (0.35 if k == 0 else 0.0)
            prop_objs.append(half_tube(f"prop{k}", z0 + 0.06, z1 - 0.06, rb, R_PROP, M["bore"], M["prop"], nz=12, na=72, a0=A0, a1=A1))
    top = L.lathe("cut_nose", [(R, 38.4), (R + 0.02, 38.5), (R + 0.02, 39.6), (R, 39.7), (0.98, 43.5), (0.001, 45.5), (0.001, 45.4),
                               (0.95, 43.45), (R - 0.03, 39.7), (R - 0.03, 38.4), (R, 38.4)], [M["srb"], M["steel_cut"]], a0=A0, a1=A1,
                  n=64, cap=True)
    parts["case"] = case_objs + [top]
    parts["insulation"] = ins_objs
    parts["propellant"] = prop_objs
    fire = L.sprite_mesh("bore_fire", 120, M["fire"])
    parts["fire"] = [fire]
    bf, bgf = L.track(burn), L.track(bulge)
    base = {}
    for o in case_objs + ins_objs + prop_objs:
        co = np.zeros(len(o.data.vertices) * 3)
        o.data.vertices.foreach_get("co", co)
        base[o.name] = co.reshape(-1, 3)
    seed = np.random.default_rng(1).uniform(0, 1, (120, 4))

    def bulge_at(z, b):
        """Outward swelling (m) at height z: zero at the stiff joints, most mid-segment.  Drawn exaggerated."""
        out = np.zeros_like(z)
        for z0, z1 in zip(zj[:-1], zj[1:]):
            inside = (z >= z0) & (z <= z1)
            out = np.where(inside, np.sin(np.pi * (z - z0) / (z1 - z0)) * b * 0.22, out)
        return out

    def anim(s, t):
        b = bgf(s)
        for o in case_objs + ins_objs + prop_objs:
            co = base[o.name]
            r = np.hypot(co[:, 0], co[:, 1])
            d = bulge_at(co[:, 2], b) if b > 0 else 0.0
            f = (r + d) / np.maximum(r, 1e-6)
            new = co.copy()
            new[:, 0] *= f
            new[:, 1] *= f
            o.data.vertices.foreach_set("co", new.astype(np.float32).ravel())
            o.data.update()
        M["bore"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 9.0 * bf(s)

    def post(s, t):
        b = bf(s)
        if b <= 0:
            L.set_sprites(fire, np.tile([0.0, 0.0, 20.0], (120, 1)), np.zeros(120), np.zeros(120))   # parked in the bore
            return
        # hot gas streams down the bore toward the nozzle (here at a few hundred m/s; drawn as flowing flame)
        ph = (seed[:, 0] + t * 1.2) % 1.0
        z = 37.0 - ph * 36.0
        a = seed[:, 1] * 2 * math.pi
        rr = seed[:, 2] * 0.45
        pos = np.stack([rr * np.cos(a), rr * np.sin(a), z], 1)
        L.set_sprites(fire, pos, (0.6 + 0.8 * seed[:, 3]) * b, 0.75 * b * np.ones(120), spin=seed[:, 0] * 6.28)

    def env():
        L.hide_studio()
        L.world_grad("#3b4047", "#121416", strength=0.9)
        L.light("key", "AREA", (14, -30, 40), (0, 0, 20), 4.5e4, "#fff3e6", size=14)
        L.light("fill", "AREA", (-25, -20, 10), (0, 0, 20), 1.4e4, "#dce6f2", size=18)
        L.light("rim", "AREA", (10, 25, 30), (0, 0, 20), 1.0e4, "#cfe0ff", size=10)

    # anchors on the two cut faces (y = 0 for x < 0, x = 0 for y < 0) and the outside
    anchors = {"case": (R * 0.7, -R * 0.72, 17.0), "propellant": (-1.2, -0.02, 17.0), "bore": (0.0, 0.0, 25.0),
               "star": (-0.6, -0.02, 34.0), "insulation": (-(R - 0.03), -0.02, 26.0), "nozzle": (-1.4, -0.02, 1.5),
               "joint0": (-(R + 0.03), -0.02, ST.FIELD_JOINTS[0])}
    free = {"fire": "flame and hot gas in the bore"}
    embed = {"insulation": "bonded inside the case", "propellant": "cast against the insulation", "case": "segments pinned at the joints",
             "skirt": "nozzle inside the aft skirt", "fire": "flame sprites, invisible (size 0) until the bore burns"}
    return parts, anchors, [anim], [post], [env], free, ["stand"], embed, {}


# ------------------------------------------------------------------------------------------- joint3d
def build_joint3d(M, mate=1.0, pins=1.0, cut=90.0, **_):
    """True-scale joint ring; the wedge between angles -cut/2 .. +cut/2 around -Y is removed."""
    parts = {}
    k = 0.001
    a0 = -90.0 + cut / 2
    a1 = 270.0 - cut / 2

    def prof(loop):
        return [((SJ.R_IN + u) * k, z * k) for u, z in loop] + [((SJ.R_IN + loop[0][0]) * k, loop[0][1] * k)]
    cl = L.lathe("j3_clevis", prof(SJ.clevis_loop("old")), [M["srb"], M["steel_cut"]], a0=a0, a1=a1, n=360, cap=True)
    tg = L.lathe("j3_tang", prof(SJ.tang_loop("old")), [M["srb"], M["steel_cut"]], a0=a0, a1=a1, n=360, cap=True)
    for ob in (cl, tg):
        for pg in ob.data.polygons:
            if pg.material_index == 0:
                c = pg.center
                rr = math.hypot(c.x, c.y)
                pg.material_index = 0 if rr > (SJ.R_IN + 12.0) * k and pg.normal.z < 0.9 and pg.normal.z > -0.9 and \
                    (abs(rr - (SJ.R_IN + SJ.OUTER_LEG_OUT) * k) < 0.003 or abs(rr - (SJ.R_IN + 12.7) * k) < 0.002) else 1
    ZL, ZH = -1400.0, 1400.0                  # a short length of each segment's wall, so the ends read as two segments
    ins_lo = L.lathe("j3_ins_lo", prof([(-38, ZL), (0, ZL), (0, 0), (-38, 0)]), [M["insul"]], a0=a0, a1=a1, n=180, cap=True, cap_mat=0)
    ins_up = L.lathe("j3_ins_up", prof([(-38, SJ.Z_SHOULDER), (0, SJ.Z_SHOULDER), (0, ZH), (-38, ZH)]), [M["insul"]], a0=a0, a1=a1,
                     n=180, cap=True, cap_mat=0)
    case_lo = L.lathe("j3_case_lo", prof([(0, ZL), (12.7, ZL), (12.7, SJ.Z_LO), (0, SJ.Z_LO)]), [M["srb"], M["steel_cut"]], a0=a0, a1=a1,
                      n=180, cap=True)
    case_up = L.lathe("j3_case_up", prof([(0, SJ.Z_HI), (12.7, SJ.Z_HI), (12.7, ZH), (0, ZH)]), [M["srb"], M["steel_cut"]], a0=a0, a1=a1,
                      n=180, cap=True)
    prop_lo = L.lathe("j3_prop_lo", prof([(-1240, ZL), (-38, ZL), (-38, -60), (-1240, -60)]), [M["bore"], M["prop"]], a0=a0, a1=a1, n=180,
                      cap=True)
    prop_up = L.lathe("j3_prop_up", prof([(-1240, 60), (-38, 60), (-38, ZH), (-1240, ZH)]), [M["bore"], M["prop"]], a0=a0, a1=a1, n=180,
                      cap=True)
    parts["segment_walls"] = [case_lo, prop_lo]
    parts["upper_walls"] = [case_up, prop_up]
    rings = []
    for nm, zc in (("primary", SJ.Z_PRI), ("secondary", SJ.Z_SEC)):
        au = (SJ.TANG_IN - SJ.GROOVE_FLOOR) / 2
        az = (SJ.RING_D / 2) ** 2 / au
        loop = SJ.ring_profile(SJ.GROOVE_FLOOR + au, zc, au, az, n=16)
        rings.append(L.lathe(f"j3_oring_{nm}", prof(loop), [M["viton"]], a0=a0, a1=a1, n=360, cap=True, cap_mat=0))
    # 177 pins (one mesh): each slides in radially from outside
    NP = 177
    pin_ang = np.radians(np.arange(NP) * 360.0 / NP)
    keep = [i for i in range(NP) if not (-90 - cut / 2 < (math.degrees(pin_ang[i]) + 180) % 360 - 180 < -90 + cut / 2)]
    V, F = [], []
    nn = 10
    for j, i in enumerate(keep):
        a = pin_ang[i]
        d = np.array([math.cos(a), math.sin(a), 0.0])
        e1 = np.array([-math.sin(a), math.cos(a), 0.0])
        e2 = np.array([0, 0, 1.0])
        b = len(V)
        for uu in (4.2, SJ.OUTER_LEG_OUT + 3.0):
            for q in range(nn):
                th = 2 * math.pi * q / nn
                p = d * (SJ.R_IN + uu) * k + (e1 * math.cos(th) + e2 * math.sin(th)) * SJ.PIN_R * k + np.array([0, 0, SJ.PIN_Z * k])
                V.append(tuple(p))
        for q in range(nn):
            q2 = (q + 1) % nn
            F.append((b + q, b + q2, b + nn + q2, b + nn + q))
        F.append(tuple(b + q for q in range(nn - 1, -1, -1)))
        F.append(tuple(b + nn + q for q in range(nn)))
    pins_ob = L.mesh("j3_pins", V, F, M["pin"])
    pbase = np.array(V, float)
    pcen = np.repeat(pbase.reshape(-1, 2 * nn, 3).mean(axis=1), 2 * nn, axis=0)
    pdir = np.repeat(np.array([[math.cos(pin_ang[i]), math.sin(pin_ang[i]), 0.0] for i in keep]), 2 * nn, axis=0)
    order = np.repeat(np.array([((math.degrees(pin_ang[i]) - a0) % 360) / (a1 - a0) for i in keep]), 2 * nn)
    parts.update({"clevis": [cl], "tang": [tg], "insulation": [ins_lo, ins_up], "orings": rings, "pins": [pins_ob]})
    mf, pf = L.track(mate, 1.0), L.track(pins, 1.0)
    tg_base = {}
    for o in (tg, ins_up, case_up, prop_up):
        co = np.zeros(len(o.data.vertices) * 3)
        o.data.vertices.foreach_get("co", co)
        tg_base[o.name] = co.reshape(-1, 3)

    def anim(s, t):
        m_ = mf(s)
        lift = (1 - L.smooth(m_)) * 0.45
        for o in (tg, ins_up, case_up, prop_up):
            co = tg_base[o.name].copy()
            co[:, 2] += lift
            o.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
            o.data.update()
        p = pf(s)
        # each pin slides in from 0.25 m outside its hole, one after the other around the ring
        prog = np.clip((p * 1.15 - order) * 8.0, 0.0, 1.0)
        out = (1 - prog) * 0.25
        hide = prog <= 0.0
        co = pbase + pdir * out[:, None]
        co[hide] = pcen[hide]                 # a pin not yet fetched: collapsed to a point inside its hole (not drawn)
        pins_ob.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
        pins_ob.data.update()

    def env():
        L.hide_studio()
        L.world_grad("#3b4047", "#121416", strength=0.9)
        L.light("key", "AREA", (3.0, -5.0, 3.5), (0, 0, 0), 1800, "#fff3e6", size=3)
        L.light("fill", "AREA", (-5.0, -3.0, 1.0), (0, 0, 0), 600, "#dce6f2", size=4)
        L.light("rim", "AREA", (1.0, 5.0, 3.0), (0, 0, 0), 700, "#cfe0ff", size=3)
        L.light("face", "AREA", (2.6, -2.6, 0.8), (1.3, -1.3, 0.0), 220, "#fff6ec", size=1.2)

    a_c = math.radians(-90 + cut / 2 + 2)
    rr = (SJ.R_IN + 11.0) * k
    anchors = {"tang": (math.cos(a_c) * (SJ.R_IN + 20) * k, math.sin(a_c) * (SJ.R_IN + 20) * k, -0.03),
               "clevis": (math.cos(a_c) * (SJ.R_IN + 33) * k, math.sin(a_c) * (SJ.R_IN + 33) * k, -0.09),
               "oring": (math.cos(a_c) * rr, math.sin(a_c) * rr, SJ.Z_PRI * k),
               "pins": (math.cos(a_c) * (SJ.R_IN + 42) * k, math.sin(a_c) * (SJ.R_IN + 42) * k, SJ.PIN_Z * k),
               "ring_far": (0.0, (SJ.R_IN + 14) * k, SJ.Z_PRI * k)}
    free = {"tang": "the upper segment hangs from the crane while it is lowered", "insulation": "bonded to its segment",
            "upper_walls": "the upper segment (with its tang) hangs from the crane while it is lowered",
            "pins": "pins slide in through the clevis"}
    embed = {"orings": "squeezed in their grooves", "pins": "pins in their holes", "tang": "tang in the clevis slot",
             "insulation": "bonded inside the case", "segment_walls": "the lower segment's wall and propellant, one piece with the clevis",
             "upper_walls": "the upper segment's wall and propellant, one piece with the tang"}
    return parts, anchors, [anim], [], [env], free, ["j3_clevis"], embed, {}


# ------------------------------------------------------------------------------------------- fuel
def build_fuel(M, press=0.0, **_):
    """A 10 cm cut block of PBAN propellant on a steel plate; a probe presses 6 mm into it and lifts; the rubbery solid
    dents and springs back."""
    parts = {}
    plate = L.box("plate", (0, 0, -0.106), (0.3, 0.3, 0.012), M["strut"])
    # block as a subdivided grid on top so the dent can form
    n = 60
    S = 0.1
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=S / 2)
    for v in bm.verts:
        v.co.z = 0.0
    top_verts = list(bm.verts)
    ret = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
    ext = [e for e in ret["geom"] if isinstance(e, bmesh.types.BMVert)]
    for v in ext:
        v.co.z = -0.1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m, p = L.principled("pban_macro", "#77706a", 0.0, 0.8)
    nt = m.node_tree
    vec = L._coords(nt, (1, 1, 1))
    vo = L._node(nt, "ShaderNodeTexVoronoi", -600, 200)
    vo.inputs["Scale"].default_value = 420.0                # ammonium perchlorate crystals ~ 0.2 mm
    nt.links.new(vec, vo.inputs["Vector"])
    crystals = L._maprange(nt, vo.outputs["Distance"], 1.0, 0.0, fa=0.18, fb=0.32)
    nz = L._noise(nt, vec, 2400.0, 2.0, 0.5, x=-600, y=-200)   # aluminium powder: fine bright flecks
    al = L._maprange(nt, nz.outputs["Fac"], 0.0, 1.0, fa=0.62, fb=0.70)
    col = L._mixc(nt, crystals, "#5d5650", "#e9e6df", x=-200, y=250)
    col2 = L._mixc(nt, al, col, "#c8cbcf", x=-50, y=250)
    nt.links.new(col2, p.inputs["Base Color"])
    nt.links.new(L._maprange(nt, al, 0.0, 1.0, fa=0.0, fb=1.0), p.inputs["Metallic"])
    nt.links.new(L._maprange(nt, crystals, 0.85, 0.45), p.inputs["Roughness"])
    blk = L.from_bm("propellant_block", bm, [m], smooth=False)
    probe = L.cyl("probe", (0, 0, 0.0), (0, 0, 0.25), 0.006, M["strut"], n=24)
    tipc = L.uv_sphere("probe_tip", (0, 0, 0.0), 0.006, M["strut"], seg=24, rings=12)
    probe_g = L.parent_to([probe, tipc], "probe_root")
    parts.update({"plate": [plate], "block": [blk], "probe": [probe, tipc]})
    co0 = np.zeros(len(blk.data.vertices) * 3)
    blk.data.vertices.foreach_get("co", co0)
    co0 = co0.reshape(-1, 3)
    pf = L.track(press)

    def anim(s, t):
        d = pf(s) * 0.006                                 # dent depth
        probe_g.location.z = 0.006 - d + 0.0
        co = co0.copy()
        top = co[:, 2] > -1e-5
        r = np.hypot(co[:, 0], co[:, 1])
        dent = d * np.exp(-(r / 0.012) ** 2)              # rubbery: a smooth dent, no crack
        co[top, 2] -= dent[top]
        blk.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
        blk.data.update()

    def env():
        L.hide_studio()
        L.world_grad("#16181b", "#08090a", strength=0.4)
        L.light("key", "AREA", (0.25, -0.35, 0.35), (0, 0, -0.02), 12, "#fff3e6", size=0.25)
        L.light("rim", "AREA", (-0.3, 0.3, 0.25), (0, 0, -0.02), 6, "#cfe0ff", size=0.3)
        L.light("fill", "AREA", (-0.4, -0.3, 0.05), (0, 0, -0.02), 3, "#dce6f2", size=0.4)

    anchors = {"block": (0.03, -0.05, -0.03), "probe": (0, 0, 0.05)}
    free = {"probe": "the probe hangs from the test stand above the frame"}
    return parts, anchors, [anim], [], [env], free, ["plate"], {"probe": "the probe tip presses into the rubbery block"}, {}


BUILD = {"segments": build_segments, "cut": build_cut, "joint3d": build_joint3d, "fuel": build_fuel}


def build(mode="segments", **kw):
    M = mats()
    parts, anchors, anim, post, after, free, ground, embed, selfg = BUILD[mode](M, **kw)
    return L.finish(parts, anchors=anchors, animate=anim, post_camera=post, after=after, free=free, ground=ground,
                    floor_z=None, embed_ok=embed, self_group=selfg, clip=(0.005, 3000.0))
