"""Set "control": the Kursk's central control room (compartment 2), empty - true scale.

Frame: x forward, floor z = 0, the pressure hull a cylinder of radius 4.6 m around the axis z = 2.4 (as in set_torpedo),
the forward bulkhead (to the torpedo room) at x = 10, the aft one at x = 0.  Consoles line both sides; the diving
station faces forward on the port side: the depth gauge (0 - 600 m) and the main ballast blow panel (a row of red
valve handles that send high-pressure air into the ballast tanks); two periscope columns in the middle; two empty chairs.

args: depth (track, metres on the gauge), lights (track 0..1), red (track 0..1 the red emergency lamps), smoke (track
0..1 smoke pushing in from forward), wall (track 0..1 the forward bulkhead torn and buckled in), flicker (0/1),
blow (track 0..1 the blow handles turned - only for the diagram of what nobody could do; default 0)
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L
import sub as K
import set_torpedo as ST

R_HULL, AX_Z = 4.6, 2.4
X_AFT, X_FWD = 0.0, 10.0
GAUGE = Vector((7.6, 2.62, 1.75))          # depth gauge centre (port diving station), face toward -Y
BLOW = Vector((5.6, 2.9, 1.35))            # blow panel centre


def hy(z, r=R_HULL - 0.05):
    return math.sqrt(max(0.0, r * r - (z - AX_Z) ** 2))


def build(depth=20.0, lights=1.0, red=0.0, smoke=0.0, wall=0.0, flicker=0, blow=0.0, **_):
    T = {k: L.track(v) for k, v in dict(depth=depth, lights=lights, red=red, smoke=smoke, wall=wall, blow=blow).items()}
    parts, anchors, anims, posts, free, embed, sg = {}, {}, [], [], {}, {}, {}
    paint = L.paint("cr_paint", "#a9b2a4", 0.55, 0.06, 2.5)
    hull = ST.rev("cr_hull", [(X_AFT - 0.2, R_HULL), (X_FWD + 0.2, R_HULL)], [L.paint("cr_out", "#3c3330", 0.6, 0.1, 2.0), paint,
                  L.metal("cr_cut", "#b4b8b6", 0.3, 0.05, 20.0)], n=96, center=(0.0, AX_Z), inner=[(X_AFT - 0.2, R_HULL - 0.05), (X_FWD + 0.2, R_HULL - 0.05)])
    parts["hull"] = [hull]
    w = hy(0.0)
    floor = L.box("cr_floor", ((X_AFT + X_FWD) / 2, 0, -0.03), (X_FWD - X_AFT, 2 * w, 0.06), L.paint("cr_lino", "#5b5f56", 0.6, 0.12, 4.0))
    parts["floor"] = [floor]
    bk = L.paint("cr_bulk", "#b2b9ab", 0.55, 0.06, 3.0)
    aft = K.disc_x("cr_aft", X_AFT, R_HULL - 0.06, 0.2, "none", bk, n=96)
    fwd = K.disc_x("cr_fwd", X_FWD, R_HULL - 0.06, 0.25, "none", bk, n=96)
    for o in (aft, fwd):
        o.data.transform(Matrix.Translation((0, 0, AX_Z)))
    door_m = L.paint("cr_door", "#7f897b", 0.5, 0.06, 3.0)
    doors = [L.cyl(f"cr_door_{k}", (x, 0.0, 1.1), (x + d, 0.0, 1.1), 0.42, door_m, n=40) for k, (x, d) in enumerate(((X_AFT + 0.1, 0.08), (X_FWD - 0.18, 0.08)))]
    parts["bulkheads"] = [aft, fwd]
    parts["doors"] = doors
    embed["doors"] = "round watertight doors set in the bulkheads"
    embed["bulkheads"] = "bulkheads welded through the deck plating to the hull"
    embed["hull"] = "the deck plating is welded into the hull"
    free["doors"] = "the watertight door hangs on its hinges in the bulkhead (torn around it by the blast)"
    tear = K.tearable(fwd, Vector((X_FWD, -1.6, 2.2)), 2.6, petal=-1.0, seed=7, crumple=0.5)
    # consoles: a run of cabinets on both sides with sloped desks, dials and screens
    con_m = L.paint("cr_console", "#7d8b86", 0.5, 0.05, 2.0)
    desk_m = L.paint("cr_desk", "#4b5553", 0.5, 0.04, 2.0)
    scr = L.simple("cr_screen", "#0d1514", 0.0, 0.15, Emission_Color=L.hexlin("#7fd8b0"), Emission_Strength=0.0)
    cons, dials = [], []
    dial_png = L.texture("cr_dial", {"kind": "dial", "lo": 0, "hi": 10, "ticks": [0, 2, 4, 6, 8, 10], "title": "", "unit": ""})
    for sy in (-1, 1):
        for k, x in enumerate(np.arange(0.9, 9.3, 1.25)):
            if sy > 0 and 4.8 < x < 8.4:
                continue                                    # the diving station stands here
            yc = sy * (hy(1.0) - 0.45)
            cons.append(L.box(f"cab_{sy}_{k}", (x, yc, 0.75), (1.15, 0.8, 1.5), con_m))
            cons.append(L.box(f"desk_{sy}_{k}", (x, yc - sy * 0.45, 0.92), (1.15, 0.35, 0.05), desk_m))
            cons.append(L.box(f"upper_{sy}_{k}", (x, yc + sy * 0.05, 1.95), (1.15, 0.55, 0.9), con_m))
            for j, dz in enumerate((1.75, 2.15)):
                d = L.text_tex_plane(f"cdial_{sy}_{k}_{j}", (x - 0.25 + 0.5 * j, yc - sy * 0.231, dz), 0.22, 0.22, dial_png,
                                     rot=(math.pi / 2, 0, 0 if sy > 0 else math.pi))
                dials.append(d)
            cons.append(L.box(f"scr_{sy}_{k}", (x, yc - sy * 0.226, 1.25), (0.6, 0.02, 0.4), scr))
    parts["consoles"] = [L.join(cons, "consoles")]
    parts["dials"] = dials
    embed["consoles"] = "cabinets bolted to the deck and the hull"
    embed["dials"] = "dial faces set into the consoles"
    sg["dials"] = "dial faces"
    # diving station: a tall panel with the big depth gauge and the ballast blow handles
    ds = L.box("diving_panel", (6.6, 3.05, 1.3), (3.6, 0.6, 2.6), con_m)
    parts["diving_panel"] = [ds]
    dpng = L.texture("depth_gauge", {"kind": "dial", "lo": 0, "hi": 600, "ticks": [0, 100, 200, 300, 400, 500, 600],
                                     "title": "DEPTH", "unit": "m"})
    face = L.text_tex_plane("depth_face", (GAUGE.x, GAUGE.y - 0.068, GAUGE.z), 0.62, 0.62, dpng)
    rim = L.cyl("depth_rim", (GAUGE.x, GAUGE.y + 0.14, GAUGE.z), (GAUGE.x, GAUGE.y - 0.06, GAUGE.z), 0.34, L.metal("gauge_brass", "#a5874a", 0.3, 0.05, 6.0), n=48)
    needle = L.box("depth_needle", (0, 0, 0.12), (0.022, 0.008, 0.26), L.paint("needle_w", "#f0ede2", 0.4, 0.0, 1.0))
    needle.location = (GAUGE.x, GAUGE.y - 0.08, GAUGE.z)
    parts["depth_gauge"] = [face, rim, needle]
    embed["depth_gauge"] = "the gauge is set into the diving panel"
    sg["depth_gauge"] = "one gauge"
    vm = L.paint("blow_red", "#a3241a", 0.45, 0.05, 3.0)
    handles, stems = [], []
    for k in range(5):
        p = BLOW + Vector((-0.8 + 0.4 * k, -0.33, 0.0))
        stems.append(L.cyl(f"blow_stem_{k}", p + Vector((0, 0.19, 0)), p - Vector((0, 0.08, 0)), 0.025, L.metal("stem", "#9a9d99", 0.3, 0.05, 6.0), n=12))
        h = L.box(f"blow_handle_{k}", (0, 0, 0), (0.05, 0.03, 0.3), vm, bevel=0.01)
        h.location = p - Vector((0, 0.1, 0))
        handles.append(h)
    parts["blow_valves"] = stems + handles
    embed["blow_valves"] = "valve stems in the panel; handles on the stems"
    sg["blow_valves"] = "valve handles on their stems"
    lab_png = L.texture("blow_plate", {"kind": "plate", "text": "ПРОДУВАНИЕ ЦГБ", "size": [768, 160], "scale": 0.5})
    plate = L.text_tex_plane("blow_plate", (BLOW.x, BLOW.y - 0.157, BLOW.z + 0.3), 0.9, 0.19, lab_png)
    parts["blow_plate"] = [plate]
    embed["blow_plate"] = "a plate on the panel"
    # periscopes and chairs
    pm = L.metal("peri", "#8e928e", 0.32, 0.05, 6.0)
    peris = [L.cyl(f"periscope_{k}", (x, y, 0.0), (x, y, AX_Z + hy(0.0, 1e-3) * 0 + 4.4), 0.2, pm, n=24) for k, (x, y) in enumerate(((3.6, -0.3), (5.0, 0.4)))]
    for k, o in enumerate(peris):
        o.data.transform(Matrix.Identity(4))
    parts["periscopes"] = peris
    embed["periscopes"] = "the masts pass through the deck and the hull"
    ch_m = L.paint("chair", "#3f4846", 0.6, 0.05, 2.0)
    chairs = []
    for k, (x, y, a) in enumerate(((6.6, 1.9, 0.3), (2.2, -2.3, 2.6))):
        post = L.cyl(f"chair_post_{k}", (x, y, 0.0), (x, y, 0.45), 0.04, pm, n=12)
        seat = L.box(f"chair_seat_{k}", (x, y, 0.5), (0.5, 0.5, 0.1), ch_m, bevel=0.03)
        back = L.box(f"chair_back_{k}", (x - 0.22 * math.cos(a), y - 0.22 * math.sin(a), 0.82), (0.08, 0.48, 0.55), ch_m, bevel=0.03)
        back.data.transform(Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((-x, -y, 0)))
        foot = L.cyl(f"chair_foot_{k}", (x, y, 0.0), (x, y, 0.04), 0.3, pm, n=24)
        chairs.append(L.join([post, seat, back, foot], f"chair_{k}"))
    parts["chairs"] = chairs
    # lamps
    lamp_m = L.emit("cr_lamp", "#fff1d6", 8.0)
    red_m = L.emit("cr_red", "#ff2a1a", 0.0)
    lamps = [L.box(f"cr_lamp_{k}", (x, y, AX_Z + math.sqrt((R_HULL - 0.05) ** 2 - y * y) - 0.02), (1.0, 0.2, 0.06), lamp_m)
             for k, (x, y) in enumerate(((2.0, -1.0), (2.0, 1.0), (5.0, -1.0), (5.0, 1.0), (8.0, -1.0), (8.0, 1.0)))]
    reds = [L.uv_sphere(f"cr_red_{k}", (x, 0.0, AX_Z + R_HULL - 0.05 - 0.07), 0.08, red_m, seg=12, rings=6) for k, x in enumerate((3.5, 6.5))]
    parts["lamps"] = lamps + reds
    embed["lamps"] = "fitted to the deckhead"
    sg["lamps"] = "light fittings"
    area = []
    for k, x in enumerate((2.0, 5.0, 8.0)):
        lt = bpy.data.lights.new(f"cr_light_{k}", "AREA")
        lt.size, lt.color = 0.5, (1.0, 0.95, 0.86)
        lo = bpy.data.objects.new(f"cr_light_{k}", lt)
        L.link(lo)
        lo.location = (x, 0.0, AX_Z + R_HULL - 0.4)
        lt.use_shadow = k == 1                         # one shadow-casting key; shadows cost half the render time
        area.append(lt)
    rl = bpy.data.lights.new("cr_red_light", "POINT")
    rl.color = (1.0, 0.12, 0.06)
    rl.use_shadow = False
    rlo = bpy.data.objects.new("cr_red_light", rl)
    L.link(rlo)
    rlo.location = (5.0, 0.0, AX_Z + R_HULL - 0.6)
    smoke_m = L.puff_mat("cr_smoke", "#3b3734", 0.65, "#ff6a24", 0.0)
    NSM = 50
    smo = L.sprite_mesh("cr_smoke", NSM, smoke_m)
    parts["smoke"] = [smo]
    free["smoke"] = "smoke"
    embed["smoke"] = "smoke"
    rng = np.random.default_rng(14)
    ms = rng.random((NSM, 5))
    lamp_e = [n for n in lamp_m.node_tree.nodes if n.type == "EMISSION"]
    red_e = [n for n in red_m.node_tree.nodes if n.type == "EMISSION"]
    scr_p = next(n for n in scr.node_tree.nodes if n.type == "BSDF_PRINCIPLED")

    def _anim(s, t):
        tl = t - L.T0
        lt = T["lights"](s)
        if flicker:
            lt *= 0.55 + 0.45 * (math.sin(37 * t) * math.sin(11.3 * t) > -0.3)
        for e in lamp_e:
            e.inputs["Strength"].default_value = 8.0 * lt
        for a in area:
            a.energy = 450.0 * lt
        r = T["red"](s)
        for e in red_e:
            e.inputs["Strength"].default_value = 20.0 * r
        rl.energy = 250.0 * r
        L._set(scr_p, "Emission Strength", 1.5 * lt)
        tear[1](T["wall"](s))
        d = T["depth"](s)
        needle.rotation_euler = (0.0, math.radians(-135 + 270 * min(1.0, d / 600.0)), 0.0)
        b = T["blow"](s)
        for h in handles:
            h.rotation_euler = (0.0, math.radians(90 * b), 0.0)

    def _smoke(s, t):
        sm = T["smoke"](s)
        pos = np.stack([X_FWD - 0.5 - 9.0 * ms[:, 0] * (0.3 + 0.7 * sm), (ms[:, 1] - 0.5) * 6.0, AX_Z + 0.6 + 2.6 * ms[:, 2]], 1)
        L.set_sprites(smo, pos, 2.0 + 2.0 * ms[:, 3], np.full(NSM, 0.8 * sm), spin=ms[:, 4] * 6.28 + 0.05 * t)
    posts.append(_smoke)
    anchors.update({"depth_gauge": tuple(GAUGE), "blow": tuple(BLOW + Vector((0, -0.4, 0))), "periscope": (3.6, -0.3, 2.0),
                    "fwd_wall": (X_FWD, -1.6, 2.2), "chair": (6.6, 1.9, 0.6)})

    def _env():
        L.hide_studio()
        L.world_grad("#0b0f10", "#030404", strength=0.15)
        L.exposure(0.6)
    return L.finish(parts, anchors, {}, [_anim], post_camera=posts, after=[_env], free=free, ground=["floor"], embed_ok=embed,
                    self_group=sg, clip=(0.02, 100.0))
