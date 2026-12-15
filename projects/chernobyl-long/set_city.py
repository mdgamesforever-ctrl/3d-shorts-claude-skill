"""Set "city": Pripyat at dawn, empty (metres, ground z = 0).

  blocks     prefabricated concrete apartment blocks, 9 and 16 storeys (3 m a floor), panel joints, rows of windows and
             balconies, small machine rooms on the roofs; laid along two streets around a square
  square     paved square with a few lamp posts; a fairground Ferris wheel (26 m) with yellow gondolas at its edge, still
  trees      young birches and poplars in early leaf along the streets
  mist       low morning mist (mist pass): distant blocks fade into it
args: wheel_turn (deg, the wheel is still unless keyed), light "dawn" | "day", windows_open 0..1 (a few windows left
open), leaves 0..1.
Nothing moves except the mist drifting and the wheel's gondolas swinging very slightly in the wind.
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L

FLOOR_H = 2.8


def mats():
    M = {}
    M["panel"] = L.concrete("block_panel", "#c9c4b6", 0.15, 0.35)
    M["panel_b"] = L.concrete("block_panel_b", "#bdb8ab", 0.15, 0.4)
    M["window"] = L.simple("block_window", "#1d2227", 0.0, 0.08, Coat_Weight=0.5)
    M["frame"] = L.paint("window_frame", "#d9d6cc", 0.6, 0.08, 1.0)
    M["balcony"] = L.concrete("balcony_slab", "#b3aea1", 0.4, 0.4)
    M["asphalt"] = L.concrete("asphalt", "#3d3c3a", 0.3, 0.2)
    M["paving"] = L.concrete("paving", "#8b877d", 0.6, 0.25)
    M["grass"] = L.paint("grass", "#56653d", 0.95, 0.2, 0.05)
    M["bark"] = L.paint("birch_bark", "#cfcac0", 0.8, 0.25, 2.0)
    M["leaf"] = L.simple("young_leaves", "#7c9a48", 0.0, 0.7, Subsurface_Weight=0.2)
    M["wheel"] = L.paint("wheel_steel", "#d8d2c4", 0.5, 0.12, 0.4)
    M["gondola"] = L.paint("gondola_yellow", "#d9a917", 0.5, 0.12, 0.5)
    M["pole"] = L.paint("lamp_post", "#5c5e5a", 0.55, 0.1, 0.5)
    M["roof"] = L.concrete("roof_felt", "#4b4a47", 0.3, 0.2)
    return M


def _block(M, name, c, w, d, floors, rot=0.0, rng=None, mat="panel"):
    """One apartment block centred at c (x, y), w along its facade, d deep; windows and balconies on both long faces."""
    h = floors * FLOOR_H + 1.2
    R = Matrix.Translation((c[0], c[1], 0)) @ Matrix.Rotation(rot, 4, "Z")
    body = L.box(name, (0, 0, h / 2), (w, d, h), M[mat])
    roof = L.box(name + "_roof", (0, 0, h + 0.15), (w + 0.3, d + 0.3, 0.3), M["roof"])
    mrooms = [L.box(f"{name}_mr{k}", (x, 0, h + 1.6), (5.0, 6.0, 2.6), M[mat]) for k, x in enumerate(np.linspace(-w / 2 + 8, w / 2 - 8, max(1, int(w // 30))))]
    win, bal, frm = [], [], []
    bay = 3.6
    nb = int(w // bay)
    x0 = -nb * bay / 2 + bay / 2
    for side in (-1, 1):
        y = side * d / 2
        for f in range(floors):
            z = 1.2 + f * FLOOR_H + 1.35
            for i in range(nb):
                x = x0 + i * bay
                win.append((x, y + side * 0.02, z))
                frm.append((x, y + side * 0.03, z - 0.78))
                if side == -1 and i % 4 == 1 and f > 0:
                    bal.append((x + bay / 2, y - 0.6, z - 1.28))
    wins = L.boxes(name + "_windows", win, (1.8, 0.1, 1.45), M["window"])
    sills = L.boxes(name + "_sills", frm, (2.0, 0.14, 0.1), M["frame"])
    bals = L.boxes(name + "_balconies", bal, (bay * 1.6, 1.3, 0.16), M["balcony"]) if bal else None
    rails = L.boxes(name + "_rails", [(b[0], b[1] - 0.6, b[2] + 0.55) for b in bal], (bay * 1.6, 0.08, 0.95), M["balcony"]) if bal else None
    ob = L.join([body, roof] + mrooms + [wins, sills, bals, rails], name)
    ob.data.transform(R)
    return ob, h


def _tree(M, name, p, h, rng, leaves=1.0):
    tr = L.cyl(name + "_trunk", (p[0], p[1], 0.0), (p[0], p[1], h * 0.75), 0.09 + 0.012 * h, M["bark"], n=8)
    blobs = []
    if leaves > 0:
        for k in range(6):
            q = (p[0] + rng.normal(0, 0.8), p[1] + rng.normal(0, 0.8), h * (0.55 + 0.4 * rng.random()))
            blobs.append(L.uv_sphere(f"{name}_crown{k}", q, h * 0.16 * (0.7 + 0.5 * rng.random()) * (0.5 + 0.5 * leaves), M["leaf"], seg=10, rings=6))
    return L.join([tr] + blobs, name)


def _wheel(M, c, R=12.0):
    """Ferris wheel: two rims with spokes on an axle carried by two A-frames; 16 gondolas hanging from the rim."""
    cx, cy = c
    hub_z = R + 2.5
    parts = []
    for s in (-1.2, 1.2):
        rim = [(cx + R * math.cos(a), cy + s, hub_z + R * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 65)]
        parts.append(L.tube_path(f"wheel_rim_{s}", rim, 0.12, M["wheel"], n=8))
        for a in np.linspace(0, 2 * math.pi, 16, endpoint=False):
            parts.append(L.tube_path(f"spoke_{s}_{a:.2f}", [(cx, cy + s * 0.4, hub_z), (cx + R * math.cos(a), cy + s, hub_z + R * math.sin(a))], 0.05, M["wheel"], n=6))
        for dx in (-1, 1):                                 # A-frame legs
            parts.append(L.tube_path(f"leg_{s}_{dx}", [(cx + dx * 6.5, cy + s * 2.2, 0.0), (cx, cy + s * 1.5, hub_z)], 0.25, M["wheel"], n=10))
    parts.append(L.cyl("axle", (cx, cy - 1.6, hub_z), (cx, cy + 1.6, hub_z), 0.35, M["wheel"], n=16))
    frame = L.join(parts, "ferris_wheel")
    gond = []
    for k, a in enumerate(np.linspace(0, 2 * math.pi, 16, endpoint=False)):
        px, pz = cx + R * math.cos(a), hub_z + R * math.sin(a)
        hanger = L.cyl(f"g_hanger_{k}", (px, cy - 1.2, pz), (px, cy + 1.2, pz), 0.06, M["wheel"], n=6)
        body = L.box(f"g_body_{k}", (px, cy, pz - 1.3), (1.5, 1.9, 1.2), M["gondola"], bevel=0.15)
        roof = L.box(f"g_roof_{k}", (px, cy, pz - 0.25), (1.6, 2.0, 0.12), M["gondola"])
        rods = [L.cyl(f"g_rod_{k}_{q}", (px + 0.7 * sx, cy + 0.9 * sy, pz - 0.25), (px + 0.7 * sx, cy + 0.9 * sy, pz - 0.7), 0.03, M["wheel"], n=6)
                for q, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1)))]
        stem = L.cyl(f"g_stem_{k}", (px, cy, pz), (px, cy, pz - 0.25), 0.05, M["wheel"], n=6)
        gond.append(L.join([hanger, body, roof, stem] + rods, f"gondola_{k}"))
    return frame, gond, hub_z


def build(light="dawn", leaves=1.0, wheel=True, **_):
    M = mats()
    rng = np.random.default_rng(5)
    parts, anchors, anim, free, embed = {}, {}, [], {}, {}
    g = L.box("ground", (0, 0, -0.5), (3000, 3000, 1.0), M["grass"])
    roads = L.boxes("roads", [(0, -40, 0.03), (-60, 60, 0.03), (0, 160, 0.03)], [(900, 14, 0.06), (14, 600, 0.06), (900, 14, 0.06)], M["asphalt"])
    square = L.box("square", (0, 60, 0.04), (90, 70, 0.08), M["paving"])
    parts["ground"] = [g, roads, square]
    # blocks: a ring of 16-storey towers and long 9-storey slabs around the square, more beyond fading into mist
    blocks = []
    lay = [((-150, 20), 120, 14, 9, math.pi / 2), ((60, 120), 30, 30, 16, 0.0), ((110, 120), 30, 30, 16, 0.0), ((160, 120), 30, 30, 16, 0.0),
           ((0, 210), 160, 14, 9, 0.0), ((-150, 190), 120, 14, 9, 0.0), ((150, -100), 160, 14, 9, 0.0), ((-60, -110), 30, 30, 16, 0.0),
           ((-150, -110), 100, 14, 9, 0.0), ((260, 40), 120, 14, 9, math.pi / 2), ((-300, 80), 30, 30, 16, 0.0), ((-300, 160), 30, 30, 16, 0.0),
           ((330, 230), 140, 14, 9, 0.0), ((-280, 300), 140, 14, 9, 0.0), ((80, 330), 30, 30, 16, 0.0), ((140, 330), 30, 30, 16, 0.0)]
    for k, (c, w, d, fl, rot) in enumerate(lay):
        ob, h = _block(M, f"block_{k}", c, w, d, fl, rot, rng, mat="panel" if k % 2 else "panel_b")
        blocks.append(ob)
    parts["blocks"] = blocks
    anchors["blocks"] = (60.0, 105.0, 30.0)
    # lamp posts round the square
    lp = []
    for k, (x, y) in enumerate([(-40, 30), (40, 30), (-40, 90), (40, 90), (0, 25)]):
        lp.append(L.join([L.cyl(f"lp_{k}", (x, y, 0.0), (x, y, 8.0), 0.09, M["pole"], n=8),
                          L.cyl(f"lp_arm_{k}", (x, y, 7.9), (x + 1.2, y, 7.9), 0.05, M["pole"], n=6),
                          L.box(f"lp_head_{k}", (x + 1.3, y, 7.85), (0.6, 0.25, 0.15), M["pole"])], f"lamp_post_{k}"))
    parts["lamps"] = lp
    # trees along the streets
    tr = []
    for k in range(70):
        side = rng.choice([-1, 1])
        if k % 2:
            p = (rng.uniform(-350, 350), -40 + side * rng.uniform(10, 14))
        else:
            p = (-60 + side * rng.uniform(10, 14), rng.uniform(-150, 300))
        tr.append(_tree(M, f"tree_{k}", p, rng.uniform(7, 13), rng, leaves))
    parts["trees"] = [L.join(tr, "trees")]
    # Ferris wheel at the square's edge
    if wheel:
        frame, gond, hz = _wheel(M, (-10.0, 100.0))
        parts["wheel"] = [frame]
        parts["gondolas"] = gond
        anchors["wheel"] = (-10.0, 100.0, hz + 12.0)
        pivots = []
        for k, a in enumerate(np.linspace(0, 2 * math.pi, 16, endpoint=False)):
            pivots.append(Vector((-10.0 + 12.0 * math.cos(a), 100.0, hz + 12.0 * math.sin(a))))
        for g_, pv in zip(gond, pivots):
            g_.data.transform(Matrix.Translation(-pv))
            g_.location = pv

        def _sw(s, t):
            for k, g_ in enumerate(gond):
                g_.rotation_euler = (0.0, 0.012 * math.sin(0.9 * t + k * 0.7), 0.0)     # a gentle swing in the breeze
        anim.append(_sw)
        embed.update({"wheel": "legs stand on the paving", "gondolas": "each gondola hangs on its pin through the rims"})

    def _env():
        L.hide_studio()
        if light == "dawn":
            L.world_grad("#8d9cb3", "#3a3a3c", horizon="#e6b894", strength=1.0)
            L.light("dawn_sun", "SUN", (0, 0, 100), (-500, -300, -60), 2.2, "#ffbf8c", size=2.0)
            L.light("sky_fill", "SUN", (0, 0, 100), (100, 200, -300), 0.4, "#a9b9d6", size=20.0, shadow=False)
        else:
            L.world_grad("#86a6cc", "#43463f", horizon="#d3dbe1", strength=1.0)
            L.light("sun", "SUN", (0, 0, 100), (-200, -300, -260), 3.5, "#fff2e2", size=1.0)
    embed.update({"ground": "ground, roads and square", "blocks": "blocks stand on the ground", "lamps": "posts in the paving",
                  "trees": "trees rooted in the ground"})
    sg = {k: "one structure" for k in parts}
    return L.finish(parts, anchors, {}, anim, after=[_env], free=free, ground=["ground"], embed_ok=embed, self_group=sg,
                    clip=(0.3, 4000.0), mist={"start": 60.0, "depth": 700.0, "color": "#c9c3bb", "max": 0.75, "falloff": "LINEAR"})
