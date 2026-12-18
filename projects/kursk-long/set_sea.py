"""Set "sea": the Kursk in the Barents Sea (true scale; the sea surface at z = 0, the seabed at z = -108).

args (numbers or [[s, v], ...] keys on shot progress):
  env       "under" (in the water near the surface) | "deep" (at the seabed: almost dark, floodlit) | "surface" (above
            the waves: grey arctic sky) | "void" (dark water around a cut-open boat, a diagram view)
  depth     depth of the hull axis below the surface (m) - the boat's pose: x, depth, pitch (deg, + = bow up), roll;
            "rest" puts it on the seabed (axis 101.6 m down, hull bedded 0.5 m into the clay)
  cut, interior, wreck, tube_open, flood, ballast, blow, lights, props: passed to sub.kursk
  blast1_at / blast2_at   shot seconds of the first (torpedo, ~100 kg TNT vented through tube 4) / second (warheads, several
            tonnes) explosion; the gas bubble follows the Rayleigh-Willis scaling R = 3.38 (W / (z + 10))^(1/3) m,
            period T = 2.11 W^(1/3) / (z + 10)^(5/6) s, then breaks into a rising bubble cloud
  freeze    [t0, t1] shot seconds in which the event clock stops (the flash-forward's held moment)
  fire1, fire2  fire in compartment 1 / 2 (seen in the "half" cut)
  warship   {"x": .., "y": ..} the target ship on the surface; rescue: track 0..1 of one docking attempt at the aft hatch
  barge     track 0..1: the salvage - the hull (bow cut away at x = 42) lifted on cables toward the barge; saw: track
            0..1 of the cutting cable sawing down through the hull at x = 42; ghost: track 0..1 opacity of the outline of
            the "foreign submarine"
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L
import sub as K
import vessels as V

SEABED_Z = -108.0
REST = 101.6


def bubble_R(tau, Rm, T):
    """Gas bubble radius tau seconds after an underwater explosion: first pulse, a weaker second pulse, then 0."""
    if tau < 0:
        return 0.0
    if tau < T:
        return Rm * math.sin(math.pi * tau / T) ** 0.45
    t2 = tau - T
    if t2 < 0.55 * T:
        return 0.45 * Rm * math.sin(math.pi * t2 / (0.55 * T)) ** 0.45
    return 0.0


def blast_bubble_mat(name="blast_bubble"):
    """The gas bubble of an underwater explosion seen from outside: a mirror-bright skin (total reflection at the gas /
    water boundary) that is almost clear face-on and silver at the rim, rippled."""
    m, p = L.principled(name, "#dfe9e6", 1.0, 0.06)
    nt = m.node_tree
    lw = L._node(nt, "ShaderNodeLayerWeight", -500, 300)
    lw.inputs["Blend"].default_value = 0.45
    a = L._math(nt, "ADD", L._math(nt, "MULTIPLY", lw.outputs["Facing"], 0.7, -300, 300), 0.3, -150, 300, clamp=True)
    nt.links.new(a, p.inputs["Alpha"])
    nz = L._noise(nt, L._coords(nt, (1, 1, 1)), 0.6, 4.0, 0.6, -500, -200)
    nt.links.new(L._bump(nt, nz.outputs["Fac"], 0.4, 0.3, x=-200, y=-300), p.inputs["Normal"])
    L._blend(m)
    return m


def build(env="under", depth=13.0, x=0.0, pitch=0.0, roll=0.0, cut="none", interior=True, wreck=0.0, tube_open=False,
          flood=None, ballast=0.0, blow=0.0, lights=0.0, fire1=0.0, fire2=0.0, props=0.0, seabed=None, surface=None,
          blast1_at=None, blast2_at=None, freeze=None, warship=None, rescue=None, barge=None, saw=None, ghost=None,
          tear_glow=0.0, **_):
    if depth == "rest":
        depth = REST
    T = {k: L.track(v) for k, v in dict(depth=depth, x=x, pitch=pitch, roll=roll, fire1=fire1, fire2=fire2).items()}
    TB = L.track(barge) if barge is not None else None
    S_ = {"tl": 0.0}
    W1 = 100.0                                               # kg TNT that vented out through the tube (most of 250 kg)
    W2 = 5000.0                                              # several tonnes
    # Rayleigh-Willis at the depths of the two events
    R1, P1 = 3.38 * (W1 / (25 + 10)) ** (1 / 3), 2.11 * W1 ** (1 / 3) / (25 + 10) ** (5 / 6)
    R2, P2 = 3.38 * (W2 / (106 + 10)) ** (1 / 3), 2.11 * W2 ** (1 / 3) / (106 + 10) ** (5 / 6)

    def clock(tl):
        if freeze:
            f0, f1 = freeze
            if tl > f0:
                return f0 if tl < f1 else tl - (f1 - f0)
        return tl

    def wreck_fn(s, tl):
        w = L.track(wreck)(s)
        if blast2_at is not None:
            tau = clock(tl) - blast2_at
            w = max(w, L.smooth(max(0.0, min(1.0, tau / (0.55 * P2)))))
        return w

    def seabed_local_z():
        return SEABED_Z + (REST if TB is not None else float(T["depth"](0.0)))

    k = K.kursk(cut=cut, interior=interior, wreck=wreck, tube_open=tube_open, flood=flood, ballast=ballast, blow=blow,
                lights=lights, props=props, caus=(env == "under"), wreck_fn=wreck_fn,
                debris_n=(26 if (blast2_at is not None or L.track(wreck)(1.0) > 0.5) else 0), seabed_local=seabed_local_z(),
                x_range=((K.STERN_X - 6, K.SPLIT) if TB is not None else (K.STERN_X - 6, K.BOW_X + 1)))
    M = k["M"]
    parts, anchors = dict(k["parts"]), {}
    root = k["root"]
    anims, posts, after, free, embed, ground = [], [], [], {}, {}, []
    free.update({nm: "the submerged boat is held by its own buoyancy and motion" for nm in k["parts"]})
    sg = {nm: "one welded boat: hull, bulkheads, frames and fittings (torn by the blast where it is wrecked)" for nm in k["parts"]}
    embed.update({nm: "welded into the boat" for nm in k["parts"]})
    if "debris" in parts:
        free["debris"] = "torn plates thrown out by the blast; they settle into the clay"
        embed["debris"] = "torn plates half-buried in the clay"

    def pose_at(dep, xx, pi, ro):
        return (Matrix.Translation((xx, 0.0, -dep)) @ Matrix.Rotation(math.radians(ro), 4, "X")
                @ Matrix.Rotation(math.radians(-pi), 4, "Y"))

    def pose(s):
        if TB is not None:                                   # the salvage: lifted from the seabed toward the barge
            u = TB(s)
            return pose_at(REST + (10.0 - REST) * u, T["x"](s), 0.0, T["roll"](s) * (1 - u))
        return pose_at(T["depth"](s), T["x"](s), T["pitch"](s), T["roll"](s))
    root.matrix_world = pose(0.0)
    for nm, p in k["anchors"].items():
        anchors[nm] = tuple(pose(0.0) @ Vector(p))

    want_bed = seabed if seabed is not None else env in ("deep",)
    want_surf = surface if surface is not None else env in ("under", "surface")
    if want_bed:
        bed = L.seabed("seabed", size=700.0, n=160, z=SEABED_Z)
        parts["seabed"] = [bed]
        ground.append("seabed")
        embed["seabed"] = "soft clay: the hull rests in it"
    if want_surf:
        oc, oc_anim = L.ocean("sea_surface", size=1600.0, n=150, z=0.0)
        parts["sea_surface"] = [oc]
        anims.append(lambda s, t, tl: oc_anim(s, t))
        embed["sea_surface"] = "the sail and masts break the surface; ships float in it"
        free["sea_surface"] = "the sea surface"
        ground.append("sea_surface")
    if env in ("under", "deep", "void"):
        snow, snow_post = L.marine_snow(n=1400, half=(25.0, 25.0, 15.0), ahead=22.0, size=0.013)
        parts["marine_snow"] = [snow]
        free["marine_snow"] = "particles drifting in the water"
        posts.append(snow_post)

    # ---------------------------------------------------------------- the bow left on the seabed (salvage)
    if TB is not None:
        bow = K.kursk(M=M, cut="none", interior=False, wreck=1.0, debris_n=20, seabed_local=SEABED_Z + REST,
                      x_range=(K.SPLIT, K.BOW_X + 1), name="bow")
        bow["root"].matrix_world = pose_at(REST, T["x"](0.0), 0.0, T["roll"](0.0))
        for nm, objs in bow["parts"].items():
            parts["bow_" + nm] = objs
            embed["bow_" + nm] = "the cut-off bow lies bedded in the clay"
            sg["bow_" + nm] = "the torn bow section, one piece"
        anims.append(lambda s, t, tl, f=bow["anim"]: f(s, t, tl))
        bpy.context.view_layer.update()
        # 26 lifting cables from the barge down to holes cut in the hull's top
        jx = np.linspace(-58.0, 36.0, 13)
        hooks = [(xx, sy * 1.3) for xx in jx for sy in (-1, 1)]
        bg, _ = V.barge(jacks=[(xx + 5.0, yy * 4.0) for xx, yy in hooks])
        for o in bg:
            o.matrix_world = Matrix.Translation((5.0, 0.0, 0.0)) @ o.matrix_world
        parts["barge"] = bg
        embed["barge"] = "floats in the sea surface"
        sg["barge"] = "one barge: hull, deck and lifting towers"
        cm = L.metal("cable_steel", "#3c3f3e", 0.4, 0.1, 30.0)
        cables = [L.cyl(f"cable_{i}", (0, 0, 0), (0, 0, 1), 0.06, cm, n=8, cap=False) for i in range(len(hooks))]
        parts["cables"] = cables
        embed["cables"] = "steel cables run from the barge's lifting towers through the hull's top plating"

        def _cables(s, t, tl):
            P = pose(s)
            for c, (xx, yy) in zip(cables, hooks):
                a, b, zc = K.outer_sec(xx)
                lo = P @ Vector((xx, yy, b - 0.6))
                top = Vector((xx + 5.0, yy * 4.0, 1.0))
                d = top - lo
                c.matrix_world = Matrix.Translation(lo) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Diagonal((1, 1, d.length, 1))
        anims.append(_cables)
    if saw is not None:
        TS = L.track(saw)
        sm = L.metal("saw_cable", "#4a4c49", 0.35, 0.1, 30.0)
        sw = L.cyl("saw_cable", (0, -12.0, 0), (0, 12.0, 0), 0.045, sm, n=8)
        tow = [L.cyl(f"saw_anchor_{sy}", (K.SPLIT, 13.0 * sy, SEABED_Z - 1.0), (K.SPLIT, 13.0 * sy, SEABED_Z + 9.0), 1.6,
                     L.paint("anchor_paint", "#b58f2e", 0.5, 0.1, 3.0), n=24) for sy in (-1, 1)]
        parts["saw"] = [sw]
        parts["saw_anchors"] = tow
        embed["saw"] = "the abrasive cable cuts into the hull it saws through"
        embed["saw_anchors"] = "suction anchors pressed into the clay"
        free["saw"] = "the cable hangs between the two anchors (their pulleys)"

        def _saw(s, t, tl):
            P = pose(s)
            z = K.HH + 0.3 - (2 * K.HH + 0.2) * TS(s)
            sw.matrix_world = P @ Matrix.Translation((K.SPLIT, 0.0, z)) @ Matrix.Rotation(0.12 * math.sin(9 * t), 4, "Z")
        anims.append(_saw)

    # ---------------------------------------------------------------- explosions: flash, gas bubble, bubble cloud, silt
    bub_m = blast_bubble_mat()
    fx = {}
    for key, at, src, Rm, Pp, W in (("b1", blast1_at, K.T4 + Vector((0.6, -0.4, 0.0)), R1, P1, W1),
                                     ("b2", blast2_at, K.TEAR_C + Vector((0.0, -1.5, 0.0)), R2, P2, W2)):
        if at is None:
            continue
        sph = L.uv_sphere(f"{key}_bubble", (0, 0, 0), 1.0, bub_m, seg=48, rings=24)
        from mathutils import noise
        for v in sph.data.vertices:                     # a turbulent, lumpy gas surface, not a perfect sphere
            v.co *= 1.0 + 0.09 * noise.noise(v.co * 2.3 + Vector((3.0, 1.0, 2.0)) * (2 if key == "b2" else 1))
        core = L.uv_sphere(f"{key}_fireball", (0, 0, 0), 1.0, L.emit(f"{key}_hot", "#ffb35c", 40.0), seg=24, rings=12)
        lt = bpy.data.lights.new(f"{key}_flash", "POINT")
        lt.color = (1.0, 0.82, 0.6)
        lt.shadow_soft_size = 2.0
        lt.use_shadow = False
        lo = bpy.data.objects.new(f"{key}_flash", lt)
        L.link(lo)
        cloud, cloud_fn = L.bubble_stream(f"{key}_cloud", [tuple(pose(0.0) @ src)], 700 if key == "b2" else 260, 0.0,
                                          rate_r=(0.03, 0.35) if key == "b2" else (0.02, 0.15), rise=1.1, spread=Rm * 0.35,
                                          seed=4, life=30.0, mat=bub_m, wobble=0.3)
        parts[key + "_bubble"] = [sph, core]
        parts[key + "_cloud"] = [cloud]
        free[key + "_bubble"] = "the explosion's gas bubble in the water"
        free[key + "_cloud"] = "bubbles rising after the blast"
        embed[key + "_bubble"] = "the gas bubble engulfs the hull where it forms"
        fx[key] = (at, src, Rm, Pp, sph, core, lo, lt, cloud_fn, W)
    silt = None
    if blast2_at is not None and want_bed:
        silt_m = L.puff_mat("silt", "#6d6a5c", 0.55, "#ffb070", 0.0)
        NSL = 90
        silt = L.sprite_mesh("silt_cloud", NSL, silt_m)
        rng = np.random.default_rng(12)
        sl_dir = rng.normal(0, 1, (NSL, 3)) * np.array([1.0, 1.0, 0.25])
        sl_dir /= np.linalg.norm(sl_dir, axis=1)[:, None]
        sl_sp = rng.uniform(0.5, 1.0, NSL)
        parts["silt"] = [silt]
        free["silt"] = "a cloud of stirred-up clay"
        embed["silt"] = "a cloud of stirred-up clay"

    def _fx(s, t, tl):
        ct = clock(tl)
        P = pose(s)
        for key, (at, src, Rm, Pp, sph, core, lo, lt, cloud_fn, W) in fx.items():
            tau = ct - at
            c = P @ src + Vector((0, 0, 0.8 * max(0.0, tau) * Rm / 6.0)) * (1 if tau < 2 * Pp else 0)
            R = bubble_R(tau, Rm, Pp)
            sph.matrix_world = Matrix.Translation(c) @ Matrix.Rotation(0.4 * tau, 4, "Z") @ Matrix.Diagonal((R, R, R * 0.92, 1)) if R > 0.05 else Matrix.Diagonal((0, 0, 0, 1))
            sph.hide_render = R <= 0.05
            rc = R * 0.75 * math.exp(-max(0.0, tau) / 0.05) if tau >= 0 else 0.0     # incandescent gas only for a few ms
            core.hide_render = rc < 0.05
            core.matrix_world = Matrix.Translation(c) @ Matrix.Diagonal((rc, rc, rc, 1))
            lo.location = c
            e = 0.0 if tau < 0 else math.exp(-tau / 0.045)
            lt.energy = (4e6 if key == "b2" else 6e5) * e
            cloud_fn(ct - at - 0.9 * Pp if tau > 0.9 * Pp else -1e3)

    def _silt_post(s, t):
        if silt is None:
            return
        tau = clock(t - L.T0) - blast2_at
        P = pose(s)
        c = P @ (K.TEAR_C + Vector((0, -2.0, 0)))
        if tau <= 0.15:
            L.set_sprites(silt, np.zeros((NSL, 3)), np.zeros(NSL), np.zeros(NSL))
            return
        u = tau - 0.15
        rr = 26.0 * (1 - math.exp(-u / 1.6))
        pos = np.array([c.x, c.y, SEABED_Z + 1.0]) + sl_dir * (rr * sl_sp)[:, None] + np.array([0, 0, 1.0]) * (0.6 * u)
        L.set_sprites(silt, pos, 6.0 + 9.0 * (1 - math.exp(-u / 2.0)) * sl_sp, np.full(NSL, min(1.0, u * 3) * 0.7),
                      spin=np.arange(NSL) * 1.7 + 0.05 * t)
    if fx:
        anims.append(_fx)
    if silt is not None:
        posts.append(_silt_post)

    # ---------------------------------------------------------------- fire in compartments 1-2 (seen in the half cut)
    fire_objs = []
    if cut == "half" and (fire1 or fire2):
        fl_m = L.puff_mat("fire_puff", "#ffb04a", 0.55, "#ff9a3a", 14.0, soft=2.2, detail=6.0)
        sm_m = L.puff_mat("fire_smoke", "#2b2725", 0.75, "#ff6a24", 0.4)
        NF_, NSM = 90, 40
        fo, so = L.sprite_mesh("fire_flames", 2 * NF_, fl_m), L.sprite_mesh("fire_smoke", 2 * NSM, sm_m)
        parts["fire"] = [fo, so]
        free["fire"] = "flames and smoke"
        embed["fire"] = "flames and smoke fill the compartment"
        rng = np.random.default_rng(21)
        seeds = rng.random((2 * NF_, 4))
        sseeds = rng.random((2 * NSM, 4))
        flights = []
        for ci in (1, 2):
            lt = bpy.data.lights.new(f"fire_light_{ci}", "POINT")
            lt.color = (1.0, 0.55, 0.22)
            lt.shadow_soft_size = 1.5
            lt.use_shadow = False
            lo = bpy.data.objects.new(f"fire_light_{ci}", lt)
            L.link(lo)
            x0, x1 = K.COMP_X[ci - 1]
            flights.append((lo, lt, Vector(((x0 + x1) / 2, 1.8, 0.5))))

        def _fire_post(s, t):
            P = pose(s)
            pos, size, fade = [], [], []
            for i in range(2 * NF_):
                ci = 1 if i < NF_ else 2
                f = T["fire%d" % ci](s)
                x0, x1 = K.COMP_X[ci - 1]
                a, b, c_, d = seeds[i]
                life = 0.9 + 0.6 * d
                age = ((t * 1.0 / life) + a) % 1.0
                deck = K.DECK_Z[0] if c_ < 0.5 else K.DECK_Z[1]
                p = Vector((x1 + 0.5 + (x0 - x1 - 1.0) * b, 0.3 + 3.3 * ((c_ * 7.3) % 1.0), deck + 0.15 + 1.9 * age))
                pos.append(tuple(P @ p))
                size.append((1.4 + 1.6 * d) * (1.0 - 0.45 * age) * (0.4 + 0.6 * f))
                fade.append(f * math.sin(math.pi * age) * 0.95)
            L.set_sprites(fo, np.array(pos), np.array(size), np.array(fade), spin=seeds[:, 3] * 6.28 + t * 0.6)
            pos, size, fade = [], [], []
            for i in range(2 * NSM):
                ci = 1 if i < NSM else 2
                f = T["fire%d" % ci](s)
                x0, x1 = K.COMP_X[ci - 1]
                a, b, c_, d = sseeds[i]
                age = ((t / 3.0) + a) % 1.0
                p = Vector((x1 + 0.6 + (x0 - x1 - 1.2) * b, 0.4 + 3.2 * c_, K.DECK_Z[1] + 1.2 + 2.0 * age))
                pos.append(tuple(P @ p))
                size.append(1.6 + 1.6 * d + 1.0 * age)
                fade.append(f * 0.8 * math.sin(math.pi * min(1.0, age * 1.3)))
            L.set_sprites(so, np.array(pos), np.array(size), np.array(fade), spin=sseeds[:, 3] * 6.28)
            for ci, (lo, lt, p) in enumerate(flights, 1):
                f = T["fire%d" % ci](s)
                lo.location = P @ p
                lt.energy = 2.5e4 * f * (0.85 + 0.15 * math.sin(23 * t + ci) * math.sin(7 * t))
        posts.append(_fire_post)

    # ---------------------------------------------------------------- ships
    if warship:
        ws, _ = V.warship()
        Mw = Matrix.Translation((warship.get("x", 0.0), warship.get("y", 0.0), 0.0)) @ Matrix.Rotation(math.radians(warship.get("heading", 0.0)), 4, "Z")
        for o in ws:
            o.matrix_world = Mw @ o.matrix_world
        parts["warship"] = ws
        embed["warship"] = "floats in the sea, hull below the waterline"
        sg["warship"] = "one ship"
    if rescue is not None:
        TR = L.track(rescue)
        rs, ra = V.rescue_sub()
        rroot = bpy.data.objects.new("rescue_root", None)
        L.link(rroot)
        for o in rs:
            o.parent = rroot
        parts["rescue"] = rs
        free["rescue"] = "the rescue submersible hovers on its thrusters"
        sg["rescue"] = "one rescue submersible"
        spl = []
        for k_, (p0, p1) in enumerate(ra["spots"]):
            lt = bpy.data.lights.new(f"rescue_spot_{k_}", "SPOT")
            lt.energy = 9e4
            lt.spot_size = math.radians(55)
            lt.spot_blend = 0.6
            lt.color = (1.0, 0.95, 0.86)
            lo = bpy.data.objects.new(f"rescue_spot_{k_}", lt)
            L.link(lo)
            lo.parent = rroot
            lo.location = p0
            d = Vector(p1) - Vector(p0)
            lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        hatch_local = Vector((-45.0, 0.0, K.outer_sec(-45.0)[1] + 0.33))

        def _rescue(s, t, tl):
            u = TR(s)
            P = pose(s)
            # approach from astern and above; settle toward the hatch; the skirt lands tilted and off-centre (the hatch
            # area was damaged and the boat lay listing), cannot seal, lifts off and backs away to try again
            if u < 0.45:
                k_ = L.smooth(u / 0.45)
                off = Vector((-16.0 * (1 - k_), 2.5 * (1 - k_), 1.2 + 7.0 * (1 - k_)))
                tilt = 0.0
            elif u < 0.7:
                k_ = L.smooth((u - 0.45) / 0.25)
                off = Vector((0.5 * k_, 0.9 * k_, 1.2 - 0.95 * k_))
                tilt = 9.0 * k_
            else:
                k_ = L.smooth((u - 0.7) / 0.3)
                off = Vector((0.5 - 4.0 * k_, 0.9 + 1.5 * k_, 0.25 + 4.0 * k_))
                tilt = 9.0 * (1 - k_)
            wob = Vector((0.05 * math.sin(1.3 * t), 0.06 * math.sin(1.7 * t + 1), 0.04 * math.sin(2.1 * t)))
            rroot.matrix_world = P @ Matrix.Translation(hatch_local + off + wob) @ Matrix.Rotation(math.radians(tilt), 4, "X") @ \
                Matrix.Rotation(math.radians(4 * math.sin(0.6 * t)), 4, "Z")
        anims.append(_rescue)
    if ghost is not None:
        TG = L.track(ghost)
        go, gm = V.ghost_sub()
        for o in go:
            o.matrix_world = Matrix.Translation((T["x"](0.0) + 10.0, -40.0, -T["depth"](0.0) + 4.0)) @ o.matrix_world
        parts["ghost"] = go
        free["ghost"] = "an outline, not a real object"
        embed["ghost"] = "an outline, not a real object"
        sg["ghost"] = "an outline"
        gem = [n for n in gm.node_tree.nodes if n.type == "EMISSION"][0]

        def _ghost(s, t, tl):
            g = TG(s) * (0.8 + 0.2 * math.sin(5 * t))
            gem.inputs["Strength"].default_value = 1.6 * g
            for o in go:
                o.hide_render = TG(s) < 0.02
        anims.append(_ghost)

    if env == "deep":
        # floodlights beside the camera (the way an ROV or a diver's lamp sees a wreck 108 m down, where no daylight reaches)
        fl = []
        for k_, off in enumerate(((3.0, 1.5), (-3.0, 0.5))):
            lt = bpy.data.lights.new(f"flood_{k_}", "SPOT")
            lt.spot_size = math.radians(70)
            lt.spot_blend = 0.8
            lt.color = (0.92, 0.97, 1.0)
            lt.shadow_soft_size = 0.6
            lt.use_shadow = k_ == 0
            lo = bpy.data.objects.new(f"flood_{k_}", lt)
            L.link(lo)
            fl.append((lo, lt, off))

        def _flood(s, t):
            cam = bpy.context.scene.camera
            if cam is None:
                return
            bpy.context.view_layer.update()
            Mc = cam.matrix_world
            fwd = Mc.to_3x3() @ Vector((0, 0, -1))
            # aim point: where the view ray meets the boat's depth (or 60 m out)
            zt = root.matrix_world.translation.z
            d = 60.0 if abs(fwd.z) < 1e-3 else max(10.0, min(120.0, (zt - Mc.translation.z) / fwd.z if (zt - Mc.translation.z) / fwd.z > 0 else 60.0))
            tgt = Mc.translation + fwd * d
            right = Mc.to_3x3() @ Vector((1, 0, 0))
            for k_, (lo, lt, (ox, oy)) in enumerate(fl):
                p = Mc.translation + (tgt - Mc.translation) * 0.5 + right * (ox * d * 0.12) + Vector((0, 0, 0.18 * d + 4.0))
                lo.location = p
                lo.rotation_euler = (tgt - p).to_track_quat("-Z", "Y").to_euler()
                lt.energy = (3800.0 if k_ == 0 else 1600.0) * (tgt - p).length ** 2 / 25.0
        posts.insert(0, _flood)

    mats_t = [m for m in bpy.data.materials]

    def _anim(s, t):
        tl = t - L.T0
        S_["tl"] = tl
        root.matrix_world = pose(s)
        k["anim"](s, t, tl)
        for f in anims:
            f(s, t, tl)
        L.set_time_nodes(mats_t, t)

    def _env():
        if env == "surface":
            L.env_surface()
        elif env == "deep":
            L.env_seabed()
        elif env == "void":
            L.env_under(depth=40.0, sun=0.8, fill=1.6)
        else:
            L.env_under(depth=float(T["depth"](0.0)))
    return L.finish(parts, anchors, {}, [_anim], post_camera=posts, after=[_env],
                    free=free, ground=ground, embed_ok=embed, self_group=sg, clip=(0.1, 3000.0),
                    mist=L.MIST.get(env if env in L.MIST else "under"))
