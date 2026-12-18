"""Set "pad": Launch Complex 39B, January 1986.  The stack on the Mobile Launcher Platform, the Fixed Service Structure
beside it (with the night's icicles), the pad surface and the coast.  Times of day: night (xenon floodlights), dawn,
morning (cold low sun).  The launch itself: main-engine start at T-6.6 s, booster ignition at T 0, first motion at
0.25 s, the grey puff at the right booster's aft field joint at 0.678 s and eight blacker puffs from 0.836 to 2.5 s
(Rogers ch. III), then the climb.

Physics kept: steel is rigid; the stack rises with a = 5 m/s^2 (thrust 30 MN on 2,030 t) after first motion; puffs of
smoke are left behind in still air as the vehicle climbs past them and spread slowly; the exhaust goes down into the
flame holes and the steam billows out sideways and rises; icicles hang straight down from the tower's beams.
Coordinates: the deck of the launcher at z = 0, the stack as in stack.py; the tower on +Y behind the orbiter.
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L
import stack as ST

Z_PAD = -11.0                                  # pad surface (the launcher stands on pedestals over the flame trench)
TOWER = (-4.0, 19.5)                           # tower centre (x, y); 12 x 12 m footprint
TOWER_H = 75.0
A_LIFT = 5.0                                   # m/s^2 after first motion


def beams(name, segs, mat):
    """Many square beams in one mesh: segs = [(p0, p1, width)]."""
    V, F = [], []
    for p0, p1, w in segs:
        p0, p1 = np.array(p0, float), np.array(p1, float)
        d = p1 - p0
        L_ = np.linalg.norm(d)
        if L_ < 1e-6:
            continue
        d /= L_
        a = np.cross(d, [0, 0, 1.0]) if abs(d[2]) < 0.95 else np.cross(d, [1.0, 0, 0])
        a /= np.linalg.norm(a)
        b = np.cross(d, a)
        h = w / 2
        k = len(V)
        for p in (p0, p1):
            for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                V.append(tuple(p + a * h * sa + b * h * sb))
        F += [(k, k + 1, k + 2, k + 3), (k + 7, k + 6, k + 5, k + 4)]
        for i in range(4):
            F.append((k + i, k + 4 + i, k + 4 + (i + 1) % 4, k + (i + 1) % 4))
    return L.mesh(name, V, F, mat)


def build_tower(M, ice=0.0):
    cx, cy = TOWER
    h = 6.0
    segs = []
    cs = [(cx - 6, cy - 6), (cx + 6, cy - 6), (cx + 6, cy + 6), (cx - 6, cy + 6)]
    for x, y in cs:
        segs.append(((x, y, Z_PAD), (x, y, TOWER_H), 0.7))
    levels = np.arange(Z_PAD + h, TOWER_H + 0.1, h)
    for z in levels:
        for i in range(4):
            (x0, y0), (x1, y1) = cs[i], cs[(i + 1) % 4]
            segs.append(((x0, y0, z), (x1, y1, z), 0.45))
    for z0 in levels[:-1]:
        z1 = z0 + h
        for i in range(4):
            (x0, y0), (x1, y1) = cs[i], cs[(i + 1) % 4]
            segs.append(((x0, y0, z0), (x1, y1, z1), 0.22))
            segs.append(((x1, y1, z0), (x0, y0, z1), 0.22))
    tw = beams("tower", segs, M["tower"])
    # deck grating at every level, the hammerhead crane and the lightning mast
    floors = L.boxes("tower_floors", [(cx, cy, z - 0.25) for z in levels], [(12.0, 12.0, 0.12)] * len(levels), M["grating"])
    crane = beams("tower_crane", [((cx, cy - 8.0, TOWER_H + 0.6), (cx, cy + 8.0, TOWER_H + 0.6), 1.2),
                                  ((cx, cy, TOWER_H - 2.2), (cx, cy, TOWER_H + 1.2), 1.2)], M["tower"])
    mast = L.cyl("tower_mast", (cx, cy, TOWER_H + 1.2), (cx, cy, TOWER_H + 24.0), 0.5, M["tower"], n=10, r1=0.15)
    parts = {"tower": [tw, floors, crane, mast]}
    # access arm toward the orbiter's cockpit side (swung back on launch day: it stays at the tower)
    arm = beams("tower_arm", [((cx - 6.0, cy - 6.0, 40.0), (cx - 6.0, cy - 13.5, 40.0), 1.6)], M["tower"])
    parts["tower_arm"] = [arm]
    if ice > 0:
        parts["icicles"] = [icicles(M, cx, cy, levels, ice)]
    return parts


def icicles(M, cx, cy, levels, amount):
    """Icicles hanging from the beams between about 95 ft and 215 ft above the ground (Rogers ch. V): thin cones."""
    rng = np.random.default_rng(7)
    V, F = [], []
    for z in levels:
        hz = z - Z_PAD
        if not (29 <= hz <= 70):
            continue
        for side in range(4):
            for _ in range(int(30 * amount)):
                u = rng.uniform(-5.6, 5.6)
                x, y = [(cx + u, cy - 6), (cx + 6, cy + u), (cx + u, cy + 6), (cx - 6, cy + u)][side]
                ln = rng.uniform(0.15, 0.9) * (0.6 + amount * 0.6)
                r = ln * rng.uniform(0.05, 0.09)
                top = z - 0.22
                k = len(V)
                n = 6
                for i in range(n):
                    a = 2 * math.pi * i / n
                    V.append((x + r * math.cos(a), y + r * math.sin(a), top))
                V.append((x, y, top - ln))
                V.append((x, y, top))
                for i in range(n):
                    F.append((k + i, k + (i + 1) % n, k + n))
                    F.append((k + (i + 1) % n, k + i, k + n + 1))
    return L.mesh("icicles", V, F, M["ice"])


def build_ground(M):
    g = L.box("pad_surface", (0, 0, Z_PAD - 0.5), (260.0, 260.0, 1.0), M["concrete"])
    land = L.box("land", (0, 0, Z_PAD - 6.0), (3000.0, 3000.0, 1.0), M["scrub"])
    berm = L.lathe("pad_berm", [(130.0, Z_PAD), (175.0, Z_PAD - 5.5), (175.0, Z_PAD - 5.6), (130.0, Z_PAD - 5.6)], M["scrub"], n=48)
    sea = L.box("ocean", (2600.0, 0, Z_PAD - 6.3), (4000.0, 9000.0, 0.2), M["sea"])
    trench = L.box("flame_trench", (0, 0, Z_PAD - 0.45), (14.0, 120.0, 1.0), M["trench"])
    return {"pad_surface": [g, trench], "land": [land, berm], "ocean": [sea]}


def build_mlp(M):
    deck = L.box("mlp", (0, 1.5, -3.8), (49.0, 41.0, 7.6), M["mlp"])
    holes = L.boxes("mlp_holes", [(-ST.XS, 0, -0.04), (ST.XS, 0, -0.04), (0, ST.OY, -0.04)],
                    [(5.4, 5.4, 0.1), (5.4, 5.4, 0.1), (7.0, 6.0, 0.1)], M["hole"])
    peds = L.boxes("mlp_pedestals", [(x, y, (Z_PAD - 7.6) / 2) for x in (-20, 0, 20) for y in (-15, 18)],
                   [(4.0, 4.0, -Z_PAD - 7.6)] * 6, M["concrete"])
    posts = []
    for x in (-ST.XS, ST.XS):
        for a in (45, 135, 225, 315):
            posts.append((x + 2.3 * math.cos(math.radians(a)), 2.3 * math.sin(math.radians(a)), 0.025))
    hd = L.boxes("holddown_posts", posts, [(0.7, 0.7, 0.05)] * len(posts), M["strut"])
    tsm = L.boxes("tail_masts", [(4.6, ST.OY + 0.5, 4.6), (-4.6, ST.OY + 0.5, 4.6)], [(2.6, 4.5, 9.2)] * 2, M["mlp"])
    return {"mlp": [deck, peds], "mlp_holes": [holes], "holddown": [hd], "tail_masts": [tsm]}


def pad_mats():
    M = ST.mats()
    M["tower"] = L.paint("tower_red", "#8a3d2c", rough=0.6, dirt=0.12, scale=0.7)
    M["grating"] = L.metal("grating", "#55585b", rough=0.6, var=0.1)
    M["concrete"] = L.paint("pad_concrete", "#9d9a92", rough=0.85, dirt=0.15, scale=0.05)
    M["scrub"] = L.paint("scrub", "#5e6a45", rough=0.95, dirt=0.25, scale=0.01)
    M["sea"] = L.principled("atlantic", "#1d3c52", 0.0, 0.12)[0]
    M["trench"] = L.principled("trench", "#2b2a28", 0.0, 0.9)[0]
    M["mlp"] = L.paint("mlp_grey", "#7c7f80", rough=0.7, dirt=0.1, scale=0.2)
    M["hole"] = L.principled("mlp_hole", "#0c0c0c", 0.0, 0.95)[0]
    m, p = L.principled("ice", "#e8f2f8", 0.0, 0.12, Transmission_Weight=0.6, IOR=1.31)
    L._set(p, "Alpha", 0.85)
    L._blend(m)
    M["ice"] = m
    return M


def env(time):
    L.hide_studio()
    sc = bpy.context.scene
    if time == "night":
        L.world_grad("#04070d", "#0a0d12", horizon="#141c28", strength=0.6)
        # xenon floodlights from the pad perimeter
        for k, (x, y) in enumerate(((-90, -70), (80, -85), (-110, 40))):
            L.light(f"xenon{k}", "SPOT", (x, y, 6.0), (0, 0, 24.0), 2.6e5, "#e9f0ff", size=1.5, spot_deg=14, blend=0.3)
        L.light("tower_glow", "AREA", (TOWER[0], TOWER[1] - 7.0, 30.0), (0, 0, 30.0), 6.0e3, "#ffd9a8", size=20.0, shadow=False)
        sc.view_settings.exposure = 0.0
    elif time == "dawn":
        L.world_grad("#3b5679", "#1b2430", horizon="#d89a72", strength=0.9)
        L.light("sun", "SUN", (300, -150, 40), (0, 0, 0), 2.2, "#ffc08a", size=1.0)
    else:                                                    # cold clear late morning (sun from the south-east, 35 deg up)
        L.world_grad("#3f74b5", "#8b8f8a", horizon="#cfe1ef", strength=1.1)
        L.light("sun", "SUN", (120, -170, 160), (0, 0, 0), 4.2, "#fff4e6", size=0.6)


def build(time="morning", ice=0.0, stack=True, met=None, puffs=False, steam=None, smoke_rate=1.0, tower=True, rings=None, bad=0.0,
          follow=0.0, **_):
    """met: None = stack at rest; else [[s, MET seconds], ...] (eased) - the launch: main engines from -6.6 s, booster
    ignition at 0, first motion at 0.25 s.  puffs: draw the 0.678 s grey puff and the eight black puffs at the right
    booster's aft field joint.  steam: override the steam/smoke amount (0..1)."""
    M = pad_mats()
    parts = {}
    parts.update(build_ground(M))
    parts.update(build_mlp(M))
    if tower:
        parts.update(build_tower(M, ice))
    anchors = {}
    animate, post = [], []
    free = {}
    if stack:
        sp, anchors = ST.build(M)
        parts.update(sp)
        root = ST.stack_group(sp)
        metf = L.track_lin(met, -60.0) if met is not None else None
        if met is not None and max(v for _, v in (met if isinstance(met, list) else [[0, met]])) > 0.25:
            for k_ in sp:                     # after first motion the whole stack flies, carried by its engines' thrust
                free.setdefault(k_, "the vehicle in flight, carried by its engines' thrust")
        # ---------------- exhaust: booster plumes (white-hot aluminium flame), main-engine plumes (faint blue)
        fl_srb = L.plume_mat("srb_flame", z0=0.3, z1=-58.0, strength=55.0)
        fl_ssme = L.plume_mat("ssme_flame", "#dfe9ff", "#7fa6ff", z0=ST.Z_ORB0 - 2.8, z1=ST.Z_ORB0 - 22.0, strength=8.0, alpha=0.35)
        plumes = []
        for x in (-ST.XS, ST.XS):
            plumes.append(L.lathe(f"plume_{'r' if x < 0 else 'l'}", [(0.001, 0.4), (1.7, 0.2), (2.6, -6.0), (3.6, -24.0),
                                                                     (2.4, -52.0), (0.001, -60.0)], fl_srb, n=32, center=(x, 0, 0)))
        for k, o in enumerate(sp["ssme"]):
            c = o.matrix_world @ Vector((0, 0, 0))
            bb = [o.matrix_world @ Vector(v) for v in o.bound_box]
            cx_ = sum(v.x for v in bb) / 8
            cy_ = sum(v.y for v in bb) / 8
            plumes.append(L.lathe(f"plume_ssme{k}", [(0.001, ST.Z_ORB0 - 2.8), (1.05, ST.Z_ORB0 - 2.95), (1.3, ST.Z_ORB0 - 14.0),
                                                     (0.001, ST.Z_ORB0 - 22.0)], fl_ssme, n=24, center=(cx_, cy_, 0)))
        for p_ in plumes:
            p_.parent = root
            p_.hide_render = True
        parts["plumes"] = plumes
        free["plumes"] = "exhaust flame (gas), attached to the nozzles"
        # ---------------- steam and smoke out of the flame trench, and the joint puffs
        st_mat = L.puff_mat("pad_steam", "#e9ebec", 0.62, "#ffb066", 0.0)
        NST = 70
        steam_ob = L.sprite_mesh("pad_steam", NST, st_mat)
        parts["steam"] = [steam_ob]
        free["steam"] = "steam and exhaust cloud (gas)"
        rng = np.random.default_rng(3)
        st_dir = rng.choice([-1.0, 1.0], NST)
        st_seed = rng.uniform(0, 1, (NST, 4))
        pf_mat = L.puff_mat("joint_smoke", "#6c6a67", 0.85, "#000000", 0.0, soft=1.3)
        NPF = 9 * 6
        puff_ob = L.sprite_mesh("joint_puffs", NPF, pf_mat)
        parts["puffs"] = [puff_ob]
        free["puffs"] = "smoke (gas)"
        PUFF_T = [0.678] + list(np.linspace(0.836, 2.5, 8))
        leak = np.array(anchors["leak"], float)
        anchors["leak_world"] = tuple(leak)

        def z_of(m_):
            return 0.0 if m_ < 0.25 else 0.5 * A_LIFT * (m_ - 0.25) ** 2

        state = {}

        def anim(s, t):
            m_ = metf(s) if metf else -60.0
            state["m"] = m_
            root.location.z = z_of(m_)
            ign = m_ >= 0.0
            ssme_on = m_ >= -6.6
            for p_ in plumes:
                is_srb = p_.name.startswith("plume_r") or p_.name.startswith("plume_l")
                on = ign if is_srb else ssme_on
                p_.hide_render = not on
                if on:
                    g = L.clamp01((m_ - (0.0 if is_srb else -6.6)) / (0.25 if is_srb else 2.0))
                    p_.scale = (1.0, 1.0, 0.3 + 0.7 * g)
            for mat in (fl_srb, fl_ssme):
                L.set_t(mat, t * 7.0)
            anchors["leak"] = tuple(leak + np.array([0, 0, root.location.z]))

        def post_cam(s, t):
            m_ = state.get("m", -60.0)
            if follow:                       # the camera rides up with the vehicle (a tracking camera), keeping its aim
                bpy.context.scene.camera.location.z += follow * z_of(m_)
            # trench steam: from main-engine start, out both ends of the flame trench (+-Y), billowing up and out
            amt = (L.clamp01((m_ + 6.6) / 3.0) * 0.5 + L.clamp01(m_ / 1.5) * 0.5) if steam is None else steam
            if amt > 0 and m_ > -6.6:
                age = (m_ + 6.6) - st_seed[:, 0] * 6.0
                ok = (age > 0)
                a = np.clip(age, 0, None)
                dist = 18 + 9.0 * a * (0.6 + st_seed[:, 1])
                pos = np.stack([(st_seed[:, 2] - 0.5) * 30.0 + (st_seed[:, 3] - 0.5) * a * 4.0,
                                st_dir * dist, Z_PAD + 2.0 + 2.6 * a * (0.5 + st_seed[:, 3])], 1)
                size = (8.0 + 5.0 * a) * (0.7 + st_seed[:, 1])
                fade = np.where(ok, amt * np.clip(a / 0.6, 0, 1), 0.0)
                L.set_sprites(steam_ob, pos, size, fade, spin=st_seed[:, 0] * 6.28 + a * 0.1)
            else:
                L.set_sprites(steam_ob, np.zeros((NST, 3)), np.zeros(NST), np.zeros(NST))
            if puffs:
                P, Sz, Fd = [], [], []
                rr = np.random.default_rng(11)
                for k_, tp in enumerate(PUFF_T):
                    age = m_ - tp
                    for j in range(6):
                        jit = rr.uniform(-1, 1, 3)
                        if age <= 0:
                            P.append((0, 0, -50)); Sz.append(0.0); Fd.append(0.0)
                            continue
                        # spurts out toward the tank side, then hangs in the air where it was left; the stack climbs on
                        out = np.array([0.35, -0.94, 0.15]) * (1.4 * (1 - math.exp(-age * 3.0)))
                        p0 = leak + np.array([0, 0, z_of(tp)])
                        pos = p0 + out + jit * 0.35 * (0.4 + age) + np.array([0, 0, 0.5 * age])
                        P.append(tuple(pos)); Sz.append((0.7 + 1.6 * min(age, 1.5)) * (0.8 + 0.3 * j / 6))
                        dark = 0.6 if k_ == 0 else 0.9
                        Fd.append(dark * min(1.0, age * 6.0) * max(0.0, 1.0 - age / 9.0))
                L.set_sprites(puff_ob, np.array(P), np.array(Sz), np.array(Fd))
                # grey first, then each puff blacker (colour of the material by age of the newest puff)
                newest = max([k_ for k_, tp in enumerate(PUFF_T) if m_ >= tp] or [0])
                g = 0.42 - 0.04 * newest
                pf_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (g * 0.5, g * 0.5, g * 0.48, 1)
            else:
                L.set_sprites(puff_ob, np.zeros((NPF, 3)), np.zeros(NPF), np.zeros(NPF))

        animate.append(anim)
        post.append(post_cam)
        if rings is not None:
            # the six field joints marked by thin glowing bands (counted one by one; then all but the failed one dim)
            rf, bf = L.track(rings), L.track(bad)
            ring_m = [L.emit(f"joint_mark{k}", "#ffd36b", 0.0) for k in range(6)]
            order = [(-ST.XS, z) for z in ST.FIELD_JOINTS] + [(ST.XS, z) for z in ST.FIELD_JOINTS]
            marks = []
            for k, (x, z) in enumerate(order):
                mk = L.lathe(f"joint_mark{k}", [(ST.R_SRB + 0.03, z - 0.25), (ST.R_SRB + 0.06, z - 0.25), (ST.R_SRB + 0.06, z + 0.25),
                                                 (ST.R_SRB + 0.03, z + 0.25)], ring_m[k], n=48, center=(x, 0, 0))
                mk.parent = root
                marks.append(mk)
            parts["joint_marks"] = marks
            embed_marks = True

            def mark_anim(s, t):
                n_, b_ = rf(s), bf(s)
                for k, m_ in enumerate(ring_m):
                    on = L.clamp01(n_ - k)
                    failed = k == 0
                    col = (1.0, 0.25, 0.12, 1) if failed and b_ > 0 else (1.0, 0.82, 0.42, 1)
                    m_.node_tree.nodes["Emission"].inputs["Color"].default_value = col
                    m_.node_tree.nodes["Emission"].inputs["Strength"].default_value = 6.0 * on * (1.0 if failed else 1 - 0.85 * b_)
            animate.append(mark_anim)
        for k in ("srb_r_p12", "srb_r_p11", "srb_r_p10", "srb_l_p12", "srb_l_p11", "srb_l_p10", "srb_r_fwd", "srb_l_fwd", "orb_attach"):
            pass
    ground = ["pad_surface", "land", "ocean"]
    embed_ok = {"srb_r_p12": "strut end in its fitting", "srb_r_p11": "strut end in its fitting", "srb_r_p10": "strut end in its fitting",
                "srb_l_p12": "strut end in its fitting", "srb_l_p11": "strut end in its fitting", "srb_l_p10": "strut end in its fitting",
                "srb_r_fwd": "forward attach fitting", "srb_l_fwd": "forward attach fitting", "orb_attach": "attach fittings",
                "srb_r_bands": "bands are part of the case", "srb_l_bands": "bands are part of the case",
                "srb_r_nozzle": "nozzle inside the aft skirt", "srb_l_nozzle": "nozzle inside the aft skirt",
                "srb_r_tunnel": "tunnel fairing on the case", "srb_l_tunnel": "tunnel fairing on the case",
                "et_lines": "feedline and cable tray on the tank", "et_intertank": "welded tank sections",
                "et_lo2": "welded tank sections", "ssme": "engines in the orbiter's aft fuselage", "mlp_holes": "openings in the deck",
                "flame_trench": "trench in the pad", "mlp": "pedestals under the deck", "pad_surface": "trench in the pad",
                "land": "the pad mound", "tower": "welded frame", "tower_arm": "bolted to the tower", "plumes": "flame (gas)",
                "orbiter": "orbiter assembly", "joint_marks": "marker band painted on the joint"}
    return L.finish(parts, anchors=anchors, animate=animate, post_camera=post, free=free, ground=ground, floor_z=Z_PAD,
                    embed_ok=embed_ok, clip=(0.5, 9000.0), after=[lambda: env(time)])
