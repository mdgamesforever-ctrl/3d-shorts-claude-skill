"""Set "flight": STS-51-L in the air, from the climb to the breakup (times from the Rogers report, ch. III).

The stack is held at the origin (as in stack.py) and the air streams past it: the exhaust trail and the smoke move
down -Z at the vehicle's speed.  met = mission elapsed time, seconds (number or [[s, met], ...]; the shots run it in
real time, never slowed).  Events:
  37 - 64 s   wind shear: the stack shakes, the booster nozzles and main engines gimbal hard to steer
  58.788 s    a flame at the right booster's aft field joint, on the tank side; it grows into a jet that the airflow
              bends aft onto the strut P12 and the tank's lower part
  64.66 s     the jet burns through the hydrogen tank: hydrogen pours out and burns (the plume brightens and widens)
  72.20 s     the lower strut P12 fails; the booster's bottom swings out about its forward attach
  73.12 s     the booster's nose strikes the intertank; the tank fails: hydrogen and oxygen burst out in a huge cloud
  73.2 s +    the orbiter, thrown sideways at about Mach 1.9, is torn apart by the airloads inside the cloud (shown
              only far away, as a few fragments; the crew cabin is never shown); the two boosters fly out of the cloud
              on their own, trailing smoke
far: for the far views the cloud and the boosters' trails are drawn at their full size (hundreds of metres).
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L
import stack as ST

T_FLAME, T_H2, T_STRUT, T_FAIL = 58.788, 64.66, 72.20, 73.12
V_AIR = 450.0                      # m/s past the vehicle around T+60 (Mach 1.5 .. 1.9)


def sky_env(alt=1.0):
    L.hide_studio()
    # high altitude: deep blue above, a pale hazy horizon far below
    L.world_grad("#0d3a7a", "#9fb4c9", horizon="#cfdce8", strength=1.0)
    L.light("sun", "SUN", (200, -300, 260), (0, 0, 0), 4.5, "#fff6ea", size=0.6)


def pivot_group(objs, name, pivot, parent):
    """An empty at pivot that carries objs (whose meshes are in world coordinates) without moving them."""
    e = bpy.data.objects.new(name, None)
    L.link(e)
    e.parent = parent
    e.location = pivot
    for o in objs:
        o.parent = e
        o.matrix_parent_inverse = Matrix.Translation(-Vector(pivot))
    return e


def build(met=60.0, far=False, trail=True, shake=None, freeze=None, throttle=None, **_):
    M = ST.mats()
    parts, anchors = ST.build(M)
    root = ST.stack_group(parts)
    metf = L.track_lin(met, 60.0)
    free, embed = {}, {}
    # exhaust plumes
    fl_srb = L.plume_mat("srb_flame_f", z0=0.3, z1=-90.0, strength=60.0)
    fl_ssme = L.plume_mat("ssme_flame_f", "#e6eeff", "#8fb0ff", z0=ST.Z_ORB0 - 2.8, z1=ST.Z_ORB0 - 30.0, strength=8.0, alpha=0.4)
    plumes = {}
    for side, x in (("r", -ST.XS), ("l", ST.XS)):
        plumes[side] = L.lathe(f"fplume_{side}", [(0.001, 0.4), (1.7, 0.2), (2.9, -8.0), (4.2, -35.0), (3.0, -80.0), (0.001, -92.0)],
                               fl_srb, n=32, center=(x, 0, 0))
    ss = []
    for k, o in enumerate(parts["ssme"]):
        bb = [Vector(v) for v in o.bound_box]
        cx_, cy_ = sum(v.x for v in bb) / 8, sum(v.y for v in bb) / 8
        ss.append(L.lathe(f"fplume_ssme{k}", [(0.001, ST.Z_ORB0 - 2.8), (1.05, ST.Z_ORB0 - 2.95), (1.5, ST.Z_ORB0 - 18.0),
                                              (0.001, ST.Z_ORB0 - 30.0)], fl_ssme, n=24, center=(cx_, cy_, 0)))
    # the right booster (with its plume and struts' upper ends) can swing about its forward attach
    srb_r = [o for k in ("srb_r_case", "srb_r_bands", "srb_r_nozzle", "srb_r_tunnel") for o in parts[k]] + [plumes["r"]]
    srb_l = [o for k in ("srb_l_case", "srb_l_bands", "srb_l_nozzle", "srb_l_tunnel") for o in parts[k]] + [plumes["l"]]
    for o in [plumes["l"]] + ss:
        o.parent = root
    pivot_r = Vector((-ST.XS + ST.R_SRB, 0.0, ST.Z_FWD_ATTACH))
    g_r = pivot_group(srb_r, "srb_r_group", pivot_r, root)
    g_l = pivot_group(srb_l, "srb_l_group", Vector((ST.XS, 0, 25.0)), root)
    parts["plumes"] = list(plumes.values()) + ss
    free["plumes"] = "exhaust flame (gas), attached to the nozzles"
    # P12 broken halves (shown after the strut fails)
    p12 = parts["srb_r_p12"][0]
    # sprite systems
    smoke_m = L.puff_mat("trail_smoke", "#eeeeea", 0.75, "#ffb060", 0.0, soft=1.5)
    fire_m = L.puff_mat("joint_jet", "#ffb050", 0.7, "#ffa63a", 2.6, soft=1.0)
    h2_m = L.puff_mat("h2_fire", "#fff4d8", 0.55, "#ffc070", 9.0, soft=1.3)
    cloud_m = L.puff_mat("tank_cloud", "#f4f1ea", 0.9, "#ff9440", 0.0, soft=1.4)
    core_m = L.puff_mat("tank_fire", "#ffd9a0", 0.9, "#ff7a20", 25.0, soft=1.0)
    NT, NF, NH, NC, NK = 220, 140, 50, 160, 60
    trail_ob = L.sprite_mesh("trail", NT, smoke_m)
    jet_ob = L.sprite_mesh("jet", NF, fire_m)
    jcore_m = L.puff_mat("jet_core", "#ffe6b0", 1.0, "#ffd27a", 9.0, soft=0.7)
    NJ = 60
    jcore_ob = L.sprite_mesh("jet_core", NJ, jcore_m)
    h2_ob = L.sprite_mesh("h2", NH, h2_m)
    cloud_ob = L.sprite_mesh("cloud", NC, cloud_m)
    core_ob = L.sprite_mesh("cloud_fire", NK, core_m)
    parts["gas"] = [trail_ob, jet_ob, jcore_ob, h2_ob, cloud_ob, core_ob]
    free["gas"] = "smoke, flame and vapour (gas)"
    # orbiter fragments (far views only): a wing, the tail fin, the engine section - never the crew cabin
    frag_src = [o for o in parts["orbiter"] if o.name in ("orbiter_wing_l", "orbiter_wing_r", "orbiter_fin")] + parts["ssme"]
    rng = np.random.default_rng(21)
    leak = Vector(anchors["leak"])
    tank_objs = [o for k in ("et_lh2", "et_intertank", "et_lo2", "et_lines") for o in parts[k]]
    orb_objs = parts["orbiter"] + parts["ssme"] + parts["orb_attach"]
    strut_objs = [o for k in ("srb_r_p11", "srb_r_p10", "srb_r_fwd", "srb_l_p12", "srb_l_p11", "srb_l_p10", "srb_l_fwd") for o in parts[k]]
    sd = rng.uniform(0, 1, (NT, 4))
    jd = rng.uniform(0, 1, (NF, 4))
    hd = rng.uniform(0, 1, (NH, 4))
    cd = rng.uniform(0, 1, (NC, 5))
    kd = rng.uniform(0, 1, (NK, 4))
    state = {}
    shk = L.track(shake) if shake is not None else None

    def booster_free(m_):
        """After the tank fails the boosters fly on by themselves: out of the cloud, apart, turning slowly."""
        if m_ < T_FAIL:
            return 0.0
        return m_ - T_FAIL

    def anim(s, t):
        m_ = metf(s)
        state["m"] = m_
        # wind shear: a shudder of the whole stack and hard steering
        sh = (L.clamp01((m_ - 37.0) / 3.0) * (1 - L.clamp01((m_ - 64.0) / 3.0))) if shk is None else shk(s)
        ang = sh * 0.006 * math.sin(t * 17.0) + sh * 0.004 * math.sin(t * 6.3 + 1.0)
        root.rotation_euler = (sh * 0.003 * math.sin(t * 11.0 + 2.0), ang, 0.0)
        gim = math.radians(4.0) * sh * math.sin(t * 2.1)
        for nm in ("srb_r_nozzle", "srb_l_nozzle"):
            for o in parts[nm]:
                o.rotation_euler = (0.0, 0.0, 0.0)
        for o in parts["ssme"]:
            o.rotation_euler = (gim * 0.15, 0.0, 0.0)
        # the strut failure and the swing of the right booster about its top mount
        sw = L.clamp01((m_ - T_STRUT) / (T_FAIL - T_STRUT))
        g_r.rotation_euler = (0.0, math.radians(9.0) * L.smooth(sw), 0.0)
        p12.hide_render = m_ >= T_STRUT
        fly = booster_free(m_)
        # after the failure: tank and orbiter vanish into the cloud; the boosters fly out of it, diverging
        gone = m_ >= T_FAIL + 0.35
        for o in tank_objs + orb_objs + strut_objs:
            o.hide_render = gone
        p12.hide_render = gone or m_ >= T_STRUT
        if fly > 0:
            g_r.location = pivot_r + Vector((-18.0 * fly, -4.0 * fly, 60.0 * fly))
            g_r.rotation_euler = (math.radians(6.0 * fly), math.radians(9.0 + 25.0 * fly), math.radians(10 * fly))
            g_l.location = Vector((ST.XS, 0, 25.0)) + Vector((20.0 * fly, 6.0 * fly, 55.0 * fly))
            g_l.rotation_euler = (math.radians(-5.0 * fly), math.radians(-18.0 * fly), 0.0)
        else:
            g_r.location = pivot_r
            g_l.location = (ST.XS, 0, 25.0)
            g_l.rotation_euler = (0, 0, 0)
        for mat in (fl_srb, fl_ssme):
            L.set_t(mat, t * 7.0)
        for o in ss:
            o.hide_render = gone

    def post(s, t):
        m_ = state.get("m", 60.0)
        bpy.context.view_layer.update()
        # ---- exhaust trail: fixed in the air, so it streams down past the vehicle; it widens as it ages
        if trail:
            age = (sd[:, 0] + t * 0.9) % 1.0
            zz = -60.0 - age * (500.0 if not far else 1500.0)
            side = np.where(sd[:, 1] < 0.5, -ST.XS, ST.XS)
            spread = 3.0 + 25.0 * age
            if m_ >= T_FAIL:
                age = age * 0.0 + 1.0
            pos = np.stack([side + (sd[:, 2] - 0.5) * spread, (sd[:, 3] - 0.5) * spread, zz], 1)
            size = 9.0 + 40.0 * age
            L.set_sprites(trail_ob, pos, size, 0.8 * (1 - 0.4 * age) * (1.0 if m_ < T_FAIL + 0.5 else 0.0), spin=sd[:, 0] * 6)
        else:
            L.set_sprites(trail_ob, np.zeros((NT, 3)), np.zeros(NT), np.zeros(NT))
        # ---- the joint jet
        jf = L.clamp01((m_ - T_FLAME) / 1.4)
        if m_ >= T_FLAME and m_ < T_FAIL + 0.4:
            lk = g_r.matrix_world @ (leak - pivot_r)            # the leak rides on the (swinging) booster
            u = (jd[:, 0] + t * 3.0) % 1.0
            length = 1.5 + 16.0 * jf + 6.0 * L.clamp01((m_ - T_H2) / 3.0)
            out = Vector((0.35, -0.94, 0.0))       # out of the gap between booster and tank, then bent down by the air
            pos = []
            for i in range(NF):
                w = u[i]
                p = Vector(lk) + out * (1.6 * min(1.0, w * 3.0)) * (0.3 + 0.7 * jf) + Vector((0, 0, -length * w * w))
                p += Vector((1.4 * w * jf, 0.0, 0.0))     # the airflow presses it against the tank's side
                p += Vector(((jd[i, 1] - 0.5) * 0.8 * w, (jd[i, 2] - 0.5) * 0.8 * w, 0))
                pos.append(tuple(p))
            size = (0.6 + 2.6 * u) * (0.45 + 0.55 * jf)
            L.set_sprites(jet_ob, np.array(pos), size, (1 - u ** 1.5) * min(1.0, (m_ - T_FLAME) * 4 + 0.2), spin=jd[:, 3] * 6)
            # the white-hot core where the jet leaves the joint
            uc = ((jd[:NJ, 1] + t * 4.0) % 1.0) * 0.35
            pc = [tuple(Vector(lk) + out * (1.6 * min(1.0, w * 3.0)) * (0.3 + 0.7 * jf) + Vector((1.4 * w * jf, 0.0, -length * w * w)))
                  for w in uc]
            L.set_sprites(jcore_ob, np.array(pc), (0.7 + 2.4 * uc) * (0.5 + 0.5 * jf), (1 - uc * 2.0) * min(1.0, (m_ - T_FLAME) * 4 + 0.2),
                          spin=jd[:NJ, 2] * 6)
        else:
            L.set_sprites(jet_ob, np.zeros((NF, 3)), np.zeros(NF), np.zeros(NF))
            L.set_sprites(jcore_ob, np.zeros((NJ, 3)), np.zeros(NJ), np.zeros(NJ))
        # ---- hydrogen pouring out of the tank's lower part and burning
        hf = L.clamp01((m_ - T_H2) / 2.5)
        if hf > 0 and m_ < T_FAIL + 0.4:
            u = (hd[:, 0] + t * 2.0) % 1.0
            pos = np.stack([-ST.R_ET * 0.9 + (hd[:, 1] - 0.5) * 2.0, (hd[:, 2] - 0.3) * 3.0, 10.0 - u * (25.0 + 30 * hf)], 1)
            L.set_sprites(h2_ob, pos, (1.5 + 5.0 * u) * hf, (1 - u) * 0.8 * hf)
        else:
            L.set_sprites(h2_ob, np.zeros((NH, 3)), np.zeros(NH), np.zeros(NH))
        # ---- the tank failure: a fireball of burning hydrogen and oxygen inside a fast-growing white vapour cloud
        cf = m_ - T_FAIL
        if far:
            far_post(m_, t)
            return
        if cf > 0:
            R_ = 35.0 * (1 - math.exp(-cf * 1.4)) + 18.0 * cf          # radius, m
            dirs = cd[:, :3] - 0.5
            dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
            rr = R_ * (0.35 + 0.65 * cd[:, 3] ** 0.5)
            ctr = np.array([0.0, 0.0, 30.0 - 40.0 * cf])                 # the cloud is left behind by the air stream
            pos = ctr + dirs * rr[:, None] * np.array([1.0, 1.0, 1.25])
            L.set_sprites(cloud_ob, pos, (14.0 + 0.5 * R_) * (0.7 + 0.6 * cd[:, 4]), np.clip(0.95 - 0.1 * cf, 0.5, 0.95) * np.ones(NC),
                          spin=cd[:, 4] * 6)
            kf = math.exp(-cf * 0.9)
            pos = ctr + (kd[:, :3] - 0.5) * R_ * 0.8
            L.set_sprites(core_ob, pos, (10.0 + 0.4 * R_) * np.ones(NK), np.clip(kf, 0, 1) * np.ones(NK), spin=kd[:, 3] * 6)
            core_m.node_tree.nodes["emit"].outputs[0].default_value = 25.0 * kf
        else:
            L.set_sprites(cloud_ob, np.zeros((NC, 3)), np.zeros(NC), np.zeros(NC))
            L.set_sprites(core_ob, np.zeros((NK, 3)), np.zeros(NK), np.zeros(NK))

    # ---------------------------------------------------------------- far views (air-fixed frame, metres)
    NB = 140
    btrail = [L.sprite_mesh(f"btrail_{k}", NB, smoke_m) for k in range(2)]
    parts["gas"] += btrail
    bd = rng.uniform(0, 1, (NB, 3))
    climb_dir = np.array([0.35, 0.0, 1.0]) / np.linalg.norm([0.35, 0.0, 1.0])

    def bpath(k, tau):
        """Where booster k is tau seconds after the breakup, relative to the cloud's centre: out of the cloud, climbing
        on, then arcing over (out of control)."""
        sgn = -1 if k == 0 else 1
        return np.stack([sgn * 120.0 * tau + 40.0 * tau * tau * sgn * 0.3, sgn * 40.0 * tau, 300.0 * tau - 9.0 * tau * tau], -1)

    def far_post(m_, t):
        cf = m_ - T_FAIL
        # the climb trail: a column of smoke below the cloud along the flight path
        u = bd[:, 0] if False else None
        s_ = sd[:, 0]
        pos = -climb_dir[None, :] * (40.0 + s_[:, None] * 3200.0) + (sd[:, 1:4] - 0.5) * (8.0 + 60.0 * s_[:, None])
        L.set_sprites(trail_ob, pos, 70.0 + 140.0 * s_, 0.85 * np.ones(NT), spin=sd[:, 0] * 6)
        for k in range(2):
            if cf <= 0:
                L.set_sprites(btrail[k], np.zeros((NB, 3)), np.zeros(NB), np.zeros(NB))
                continue
            tau = bd[:, 0] * cf
            p = bpath(k, tau)[:, :3] + (bd[:, 1:3, None].mean(axis=1) - 0.5) * 10.0
            age = cf - tau
            L.set_sprites(btrail[k], p, 30.0 + 30.0 * age, 0.85 * np.ones(NB), spin=bd[:, 2] * 6)
        if cf > 0:
            R_ = 160.0 * (1 - math.exp(-cf * 1.2)) + 22.0 * cf
            dirs = cd[:, :3] - 0.5
            dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
            rr = R_ * (0.3 + 0.7 * cd[:, 3] ** 0.5)
            pos = dirs * rr[:, None] * np.array([1.0, 1.0, 0.85])
            L.set_sprites(cloud_ob, pos, (60.0 + 0.7 * R_) * (0.7 + 0.6 * cd[:, 4]), 0.95 * np.ones(NC), spin=cd[:, 4] * 6)
            kf = math.exp(-cf * 1.1)
            pos = (kd[:, :3] - 0.5) * R_ * 0.7
            L.set_sprites(core_ob, pos, (40.0 + 0.5 * R_) * np.ones(NK), np.clip(kf, 0, 1) * np.ones(NK), spin=kd[:, 3] * 6)
            core_m.node_tree.nodes["emit"].outputs[0].default_value = 25.0 * kf
        else:
            L.set_sprites(cloud_ob, np.zeros((NC, 3)), np.zeros(NC), np.zeros(NC))
            L.set_sprites(core_ob, np.zeros((NK, 3)), np.zeros(NK), np.zeros(NK))

    def far_anim(s, t):
        m_ = state.get("m", 60.0)
        cf = m_ - T_FAIL
        # place the vehicle in the air-fixed frame: climbing at ~V_AIR along climb_dir up to the breakup; the stack
        # model is drawn at true size (tiny at these distances); after the breakup only the boosters fly on
        if cf <= 0:
            root.location = tuple(climb_dir * V_AIR * cf)
            return
        root.location = (0.0, 0.0, 0.0)
        for k, g in enumerate((g_r, g_l)):
            p = bpath(k, np.array([cf]))[0]
            base = Vector((-ST.XS, 0, 25.0)) if k == 0 else Vector((ST.XS, 0, 25.0))
            g.location = Vector(p) + (pivot_r if k == 0 else Vector((ST.XS, 0, 25.0))) - base
            g.rotation_euler = (0.0, math.radians((-1 if k == 0 else 1) * (25 + 30 * cf)), 0.0)

    # far view: a few small dark pieces dropping out of the bottom of the cloud (the orbiter, torn apart; tiny and brief)
    deb_m = L.puff_mat("debris", "#2a2622", 1.0, "#000000", 0.0, soft=0.25, detail=1.0)
    NDB = 26
    deb = L.sprite_mesh("debris", NDB, deb_m)
    parts["gas"].append(deb)
    dbd = rng.uniform(0, 1, (NDB, 4))
    dz_m = L.puff_mat("destruct", "#d9d5cc", 0.9, "#ffb050", 12.0, soft=1.2)
    NDZ = 30
    dz_ob = L.sprite_mesh("destruct", NDZ, dz_m)
    parts["gas"].append(dz_ob)
    dzd = rng.uniform(0, 1, (NDZ, 4))
    T_RSO = 110.25                                     # range safety destroyed both boosters (Rogers ch. III)

    def far_extra(m_, t):
        cf = m_ - T_FAIL
        if far and 0.6 < cf < 14.0:
            tau = np.clip(cf - 0.6 - dbd[:, 0] * 2.0, 0, None)
            pos = np.stack([(dbd[:, 1] - 0.5) * 140 + (dbd[:, 1] - 0.5) * 40 * tau, (dbd[:, 2] - 0.5) * 60,
                            -80 - 60 * tau - 4.9 * tau * tau * 0.4], 1)
            L.set_sprites(deb, pos, 7.0 + 6.0 * dbd[:, 3], np.where(tau > 0, 0.9, 0.0))
        else:
            L.set_sprites(deb, np.zeros((NDB, 3)), np.zeros(NDB), np.zeros(NDB))
        if far and m_ >= T_RSO:
            a_ = m_ - T_RSO
            P = []
            for k in range(2):
                c = bpath(k, np.array([T_RSO - T_FAIL]))[0]
                P.append(c + (dzd[k * 15:(k + 1) * 15, :3] - 0.5) * (30 + 60 * a_))
            P = np.concatenate(P)
            L.set_sprites(dz_ob, P, 40 + 50 * a_, np.clip(1.0 - 0.15 * a_, 0.3, 1.0) * np.ones(NDZ))
            dz_m.node_tree.nodes["emit"].outputs[0].default_value = 12.0 * math.exp(-a_ * 2.0)
        else:
            L.set_sprites(dz_ob, np.zeros((NDZ, 3)), np.zeros(NDZ), np.zeros(NDZ))

    def far_hide(s, t):
        m_ = state.get("m", 60.0)
        if far and m_ >= T_RSO:
            for g in (g_r, g_l):
                for o in g.children:
                    o.hide_render = True

    thr = L.track(throttle) if throttle is not None else None

    def throttle_anim(s, t):
        if thr is None:
            return
        k = thr(s)                                      # 0 = throttled down (65 %), 1 = full power (104 %)
        for o in ss:
            o.scale = (0.85 + 0.15 * k, 0.85 + 0.15 * k, 0.6 + 0.4 * k)

    anim_list = [anim, far_anim, far_hide, throttle_anim] if far else [anim, throttle_anim]
    post_list = [post, lambda s, t: far_extra(state.get("m", 60.0), t)] if far else [post]
    if freeze is not None:
        # the flash-forward: the picture stops dead at s = freeze (everything held: flame, smoke, shake)
        def held(fns):
            def f(s, t, fns=fns):
                if s > freeze:
                    s, t = freeze, state.setdefault("t_freeze", t)
                else:
                    state["t_freeze"] = t
                for fn in fns:
                    fn(s, t)
            return f
        anim_list = [held(anim_list)]
        post_list = [held(post_list)]

    anchors.update({"jet": tuple(leak + Vector((0.5, -1.4, -3.0))), "strut": (-ST.XS + ST.R_SRB + 1.0, 0.0, ST.Z_RING - 0.6),
                    "tank_low": (-ST.R_ET, 0.0, 12.0), "nose_r": (-ST.XS + 0.8, 0.0, 43.5), "cloud": (0.0, 0.0, 30.0),
                    "stack": (0.0, 0.0, 28.0)})
    embed.update({"et_lines": "lines on the tank", "et_intertank": "welded tank sections", "et_lo2": "welded tank sections",
                  "ssme": "engines in the orbiter", "orb_attach": "attach struts", "orbiter": "orbiter assembly",
                  "srb_r_bands": "bands on the case", "srb_l_bands": "bands on the case", "srb_r_nozzle": "nozzle in the skirt",
                  "srb_l_nozzle": "nozzle in the skirt", "srb_r_tunnel": "tunnel on the case", "srb_l_tunnel": "tunnel on the case",
                  "srb_r_p12": "strut end in its fitting", "srb_r_p11": "strut end in its fitting", "srb_r_p10": "strut end in its fitting",
                  "srb_l_p12": "strut end in its fitting", "srb_l_p11": "strut end in its fitting", "srb_l_p10": "strut end in its fitting",
                  "srb_r_fwd": "forward attach", "srb_l_fwd": "forward attach", "plumes": "flame (gas)"})
    if far:                      # 73 s: the swinging right booster strikes the failing tank, hidden inside the vapour cloud
        embed["et_lh2"] = "the rotating right booster strikes the failing tank at 73 s (Rogers ch. III), inside the cloud"
    free.update({"stack": "a rocket in flight: nothing under it"})
    return L.finish(parts, anchors=anchors, animate=anim_list, post_camera=post_list, free=dict(free, **{k: "in flight" for k in parts}),
                    ground=[], floor_z=None, embed_ok=embed, clip=(0.5, 30000.0), after=[sky_env])
