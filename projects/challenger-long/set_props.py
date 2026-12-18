"""Set "props": the objects that tell the human side of the story without people.

  oring     a booster O-ring lying on black (11.7 m around, 7.1 mm thick) with an ordinary pencil beside it for scale
  compare   two pieces of O-ring rubber pressed flat under steel platens, one warm (75 F), one frosted (36 F); the
            platens lift: the warm one springs back at once, the cold one stays squashed and creeps back slowly
  thermo    a dial thermometer on a frosted beam of the launch tower at night, its needle falling to 36 F
  phone     the 1986 teleconference as objects: a speakerphone, the engineers' charts ("not below 53 F"), the mute
            light of the off-line break, a fax printing the reversed recommendation
  memo      the July 1985 memo on a desk under a lamp; the "catastrophe" line is highlighted
  clamp     a small C-clamp squeezing a piece of O-ring rubber, a glass of ice water; it drops in, sinks; later, out and
            unclamped, the rubber stays squashed
  report    the commission's report on a table; the cover opens to the findings
  calendar  a wall calendar whose months flip from January 1986 to September 1988
  tv        an empty classroom, a television on a rolling cart showing the launch

Units: metres, true scale; table / floor top at z = 0.
"""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector, Matrix
import lib as L

HERE = os.path.dirname(os.path.abspath(__file__))
RING_R = 0.00355                 # O-ring section radius (0.280 in diameter)
RING_BIG = 1.86                  # radius of the ring around the booster (11.7 m around)


# --------------------------------------------------------------------------------------------- shapes
def torus(name, R, r, mat, center=(0, 0, 0), nmaj=256, nmin=20, a0=0.0, a1=360.0, flat=None):
    """Torus about Z (or an arc a0..a1 of it, capped).  flat(a) -> (sx, sz) squashes the section (rubber pressed)."""
    full = abs(a1 - a0) >= 359.99
    nm = nmaj if full else max(2, int(nmaj * abs(a1 - a0) / 360.0))
    V, F = [], []
    rows = nm if full else nm + 1
    for i in range(rows):
        a = math.radians(a0 + (a1 - a0) * i / nm)
        ca, sa = math.cos(a), math.sin(a)
        sx, sz = flat(a) if flat else (1.0, 1.0)
        for j in range(nmin):
            b = 2 * math.pi * j / nmin
            rr = R + r * sx * math.cos(b)
            V.append((center[0] + rr * ca, center[1] + rr * sa, center[2] + r * sz * math.sin(b)))
    for i in range(nm):
        i2 = (i + 1) % rows
        for j in range(nmin):
            j2 = (j + 1) % nmin
            F.append((i * nmin + j, i2 * nmin + j, i2 * nmin + j2, i * nmin + j2))
    if not full:
        F.append(tuple(range(nmin - 1, -1, -1)))
        F.append(tuple((rows - 1) * nmin + j for j in range(nmin)))
    ob = L.mesh(name, V, F, mat)
    for pg in ob.data.polygons:
        pg.use_smooth = len(pg.vertices) == 4
    return ob


def rod_piece(name, length, r, mat, sx=1.0, sz=1.0, n=28, rows=24):
    """A straight piece of O-ring cord along X, centred at the origin, cut square at both ends (cut faces = matte)."""
    V, F = [], []
    for i in range(rows + 1):
        x = -length / 2 + length * i / rows
        for j in range(n):
            b = 2 * math.pi * j / n
            V.append((x, r * sx * math.cos(b), r * sz * math.sin(b)))
    for i in range(rows):
        for j in range(n):
            j2 = (j + 1) % n
            F.append((i * n + j, (i + 1) * n + j, (i + 1) * n + j2, i * n + j2))
    F.append(tuple(range(n - 1, -1, -1)))
    F.append(tuple(rows * n + j for j in range(n)))
    ob = L.mesh(name, V, F, mat)
    for pg in ob.data.polygons:
        pg.use_smooth = len(pg.vertices) == 4
    return ob


def pencil(name, p, d=(1, 0, 0), roll=0.0, M=None):
    """An ordinary hexagonal yellow pencil (7 mm across the flats, 175 mm long, sharpened), lying on a flat face.
    p = centre of the hexagon at the eraser end's ferrule start; d = direction toward the point."""
    af = 0.0035                                            # half across flats
    rv = af / math.cos(math.radians(30))                   # corner radius
    parts = []
    body_len, cone_len, ferrule, eraser = 0.150, 0.018, 0.010, 0.007
    # hexagonal body: x from 0 to body_len, a flat face down
    V, F = [], []
    for i, x in enumerate((0.0, body_len)):
        for k in range(6):
            a = math.radians(60 * k)
            V.append((x, rv * math.cos(a), rv * math.sin(a)))
    for k in range(6):
        k2 = (k + 1) % 6
        F.append((k, 6 + k, 6 + k2, k2))
    F.append(tuple(range(5, -1, -1)))
    body = L.mesh(name + "_body", V, F, [M["pencil_paint"]])
    cone = L.cyl(name + "_wood", (body_len, 0, 0), (body_len + cone_len, 0, 0), af * 0.98, M["wood_raw"], n=24, r1=0.0011)
    lead = L.cyl(name + "_lead", (body_len + cone_len - 0.0001, 0, 0), (body_len + cone_len + 0.004, 0, 0), 0.0011, M["graphite"], n=16, r1=0.0002)
    fer = L.cyl(name + "_ferrule", (-ferrule, 0, 0), (0.0002, 0, 0), af * 1.03, M["ferrule"], n=32)
    era = L.cyl(name + "_eraser", (-ferrule - eraser, 0, 0), (-ferrule + 0.0005, 0, 0), af * 0.93, M["eraser"], n=32)
    obs = [body, cone, lead, fer, era]
    # lie on a flat (the hexagon has flats at +-90 deg from a corner at 0): rotate so a flat faces down, then place
    R = Matrix.Rotation(math.radians(30) + roll, 4, "X")
    dd = Vector(d).normalized()
    q = dd.to_track_quat("X", "Z").to_matrix().to_4x4()
    T = Matrix.Translation(Vector(p) + Vector((0, 0, af))) @ q @ R
    for o in obs:
        o.data.transform(T)
        o.data.update()
    return L.join(obs, name)


# --------------------------------------------------------------------------------------------- materials
def mats():
    M = {}
    m, p = L.principled("viton_ring", "#141417", 0.0, 0.42, **{"Coat Weight": 0.2, "Coat Roughness": 0.3})
    nt = m.node_tree
    vec = L._coords(nt, (300, 300, 300))
    nz = L._noise(nt, vec, 1.0, 4.0, 0.6)
    nt.links.new(L._bump(nt, nz.outputs["Fac"], 0.05, 0.0005), p.inputs["Normal"])
    M["rubber"] = m
    M["rubber_cold"] = L.principled("viton_frost", "#1a1d22", 0.0, 0.62, **{"Coat Weight": 0.1})[0]
    M["pencil_paint"] = L.principled("pencil_yellow", "#f2b705", 0.0, 0.32, **{"Coat Weight": 0.4})[0]
    M["wood_raw"] = L.principled("cedar", "#d9b48a", 0.0, 0.75)[0]
    M["graphite"] = L.principled("pencil_lead", "#2a2a2c", 0.6, 0.35)[0]
    M["ferrule"] = L.metal("ferrule", "#c9b27a", rough=0.28)
    M["eraser"] = L.principled("eraser", "#e58a96", 0.0, 0.85)[0]
    M["black"] = L.principled("black_void", "#010101", 0.0, 0.95, **{"Specular IOR Level": 0.1})[0]
    M["steel"] = L.metal("press_steel", "#9a9c9f", rough=0.3, var=0.06, scale=40.0, brushed=(1.0, 30.0, 1.0))
    M["chrome"] = L.metal("chrome", "#d6d8db", rough=0.08)
    M["frost"] = L.puff_mat("frost_glint", "#f4f9ff", 1.0, "#e6f2ff", 1.5, soft=0.5, detail=1.0)
    m, p = L.principled("table_wood", "#6b4428", 0.0, 0.5, **{"Coat Weight": 0.2, "Coat Roughness": 0.3})
    nt = m.node_tree
    vec = L._coords(nt, (1.5, 40.0, 1.5))
    nz = L._noise(nt, vec, 2.0, 6.0, 0.65)
    nt.links.new(L._mixc(nt, L._maprange(nt, nz.outputs["Fac"], 0.0, 1.0, fa=0.3, fb=0.7), "#3a2414", "#5e3d24", x=-300, y=200),
                 p.inputs["Base Color"])
    M["wood"] = m
    M["paper"] = L.principled("paper_plain", "#ece8dc", 0.0, 0.8)[0]
    M["beige"] = L.principled("abs_beige", "#c9c0aa", 0.0, 0.42)[0]
    M["dark_plastic"] = L.principled("abs_dark", "#2b2b2d", 0.0, 0.4)[0]
    M["grille"] = L.metal("grille", "#3a3a3c", rough=0.5)
    M["glass"] = L.glass("glass_clear", "#f2f8fa", 0.06, 0.02)
    M["water"] = L.water("ice_water", "#d8eef6", "#4b8aa8", 0.04)
    M["ice"] = L.glass("ice_cube", "#eaf6fc", 0.32, 0.12)
    M["drop"] = L.puff_mat("water_drop", "#f2f8fb", 0.8, "#ffffff", 0.3, soft=0.4, detail=1.0)
    M["red_paint"] = L.steel_paint("tower_red", "#9e2a1c", 0.55, 0.2)
    M["led_red"] = L.emit("led_red", "#ff2a1a", 0.0)
    M["led_green"] = L.emit("led_green", "#39ff6a", 0.0)
    M["cord"] = L.principled("cord", "#cfc6b0", 0.0, 0.5)[0]
    return M


def tex_plane(name, c, w, h, spec, rot=(0, 0, 0), emit=0.0, rough=0.7):
    png = L.texture(name, spec)
    return L.text_tex_plane(name, c, w, h, png, rot=rot, emit_strength=emit, rough=rough)


def tex_disc(name, c, r, spec, n=64):
    """A round face (dial) facing -Y with the PNG mapped onto it (the square image's inscribed circle)."""
    png = L.texture(name, spec)
    m, p = L.principled(name + "_m", "#ffffff", 0.0, 0.4)
    nt = m.node_tree
    im = L._node(nt, "ShaderNodeTexImage", -400, 0)
    im.image = bpy.data.images.load(png, check_existing=True)
    nt.links.new(im.outputs["Color"], p.inputs["Base Color"])
    V = [(0, 0, 0)] + [(r * math.cos(2 * math.pi * i / n), 0, r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    F = [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)]
    ob = L.mesh(name, V, F, m)
    uv = ob.data.uv_layers.new(name="UVMap")
    for poly in ob.data.polygons:
        for li in poly.loop_indices:
            v = V[ob.data.loops[li].vertex_index]
            uv.data[li].uv = (0.5 + 0.5 * v[0] / r, 0.5 + 0.5 * v[2] / r)
    ob.location = c
    return ob


def dark_env(key=(1.2, -1.0, 1.4), target=(0, 0, 0), energy=60.0, world="#050506", warm="#fff2e2", size=0.6, fill=0.25):
    L.hide_studio()
    L.world_grad(world, "#020202", strength=0.4)
    L.light("key", "AREA", key, target, energy, warm, size=size)
    L.light("fill", "AREA", (-key[0], key[1] * 1.2, key[2] * 0.6), target, energy * fill, "#dfe8f2", size=size * 2)
    L.light("rim", "AREA", (key[0] * -0.4, -key[1] * 1.5, key[2] * 0.9), target, energy * 0.6, "#e6eeff", size=size)


def table(M, size=(1.6, 1.0), name="table"):
    top = L.box(name, (0, 0, -0.02), (size[0], size[1], 0.04), M["wood"])
    return top


# --------------------------------------------------------------------------------------------- the props
def build_oring(M, frost=0.0, wide=False, **_):
    parts = {}
    floor = L.box("void_floor", (0, 0, -0.01), (12, 12, 0.02), M["black"])
    ring = torus("oring", RING_BIG, RING_R, M["rubber"], center=(0, RING_BIG, RING_R), nmaj=2048, nmin=20)
    pen = pencil("pencil", (-0.085, -0.016, 0.0), (1, 0, 0), M=M)
    parts.update({"floor": [floor], "oring": [ring], "pencil": [pen]})
    frf = L.track(frost)
    fr_ob = L.sprite_mesh("frost_glints", 160, M["frost"])
    parts["frost"] = [fr_ob]
    rng = np.random.default_rng(4)
    a = rng.uniform(-0.12, 0.12, 160)
    b = rng.uniform(0, math.pi, 160)
    fpos = np.stack([RING_BIG * np.sin(a) + 0.0, RING_BIG - (RING_BIG + RING_R * np.cos(b) * 1.02) * np.cos(a),
                     RING_R + RING_R * 1.02 * np.sin(b)], 1)

    def post(s, t):
        f = frf(s)
        L.set_sprites(fr_ob, fpos, 0.0009 * np.ones(160), f * (0.5 + 0.5 * rng.uniform(0, 1, 160)) if f > 0 else np.zeros(160))
        M["rubber"].node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.42 + 0.3 * f

    def env():
        dark_env(key=(0.25, -0.18, 0.32), target=(0, 0, 0), energy=9.0, size=0.25)
        # a broad soft light over the whole ring, so it reads as a ring curving away into the dark
        L.light("ring_top", "AREA", (0.0, RING_BIG, 2.2), (0.0, RING_BIG, 0.0), 1400.0 if wide else 260.0, "#eef2f8", size=4.5)

    anchors = {"oring": (0.02, 0.0, 0.004), "pencil": (0.0, -0.016, 0.004)}
    return parts, anchors, [], [post], [env], {"frost": "frost glints on the rubber (crystals)"}, ["void_floor"]


def build_compare(M, press=0.0, release=None, **_):
    """press: platens down (0..1, 1 = rubber pressed to 50 %); release: [[s, 0/1]] the platens lift; the warm piece springs
    back with the platen, the cold piece recovers only 15 % over the shot (Rogers ch. III; the ice-water demonstration)."""
    parts = {}
    base = L.box("press_base", (0, 0, -0.01), (0.30, 0.12, 0.02), L.metal("press_base_m", "#8f9194", rough=0.55, var=0.08, scale=30.0))
    parts["base"] = [base]
    pf = L.track(press)
    rf = L.track(release if release is not None else 0.0)
    pieces, platens, rods = [], [], []
    for k, (x, mat) in enumerate(((-0.07, M["rubber"]), (0.07, M["rubber_cold"]))):
        pc = rod_piece(f"rubber_{'warm' if k == 0 else 'cold'}", 0.07, RING_R, mat)
        pc.location = (x, 0, RING_R)
        pc.rotation_euler = (0, 0, math.radians(90))
        pieces.append(pc)
        pl = L.box(f"platen_{k}", (0, 0, 0.006), (0.04, 0.036, 0.012), M["steel"])
        pl.location = (x, 0, 2 * RING_R)
        rd = L.cyl(f"press_rod_{k}", (0, 0, 0.012), (0, 0, 0.30), 0.006, M["chrome"], n=20)
        rd.parent = pl
        platens.append(pl)
        rods.append(rd)
    parts["rubber"] = pieces
    parts["platens"] = platens + rods
    fr_ob = L.sprite_mesh("frost_cold", 120, M["frost"])
    parts["frost"] = [fr_ob]
    rng = np.random.default_rng(2)
    fx = rng.uniform(-0.034, 0.034, 120)
    fb = rng.uniform(0, math.pi, 120)
    state = {"rel_s": None}

    def anim(s, t):
        p = pf(s)
        r = rf(s)
        h_press = 2 * RING_R * (1 - 0.5 * p)
        for k, pc in enumerate(pieces):
            if r <= 0.0:
                h = h_press
            else:
                # time since release in shot progress: the warm piece is back at once, the cold creeps
                rec = 1.0 if k == 0 else 0.15 * r
                h = h_press + (2 * RING_R - h_press) * rec
            sz = h / (2 * RING_R)
            pc.scale = (1.0, 1.0 / max(sz, 0.3), sz)        # the section keeps its area: squashed = wider
            pc.location.z = h / 2
            plz = h if r <= 0.0 else h_press + r * 0.05
            if k == 0 and r > 0:
                plz = max(plz, h)
            platens[k].location.z = plz
        state["h_cold"] = pieces[1].scale[2] * 2 * RING_R

    def post(s, t):
        h = state.get("h_cold", 2 * RING_R)
        z = h / 2 + h / 2 * np.sin(fb)
        w = RING_R * 1.08 * np.cos(fb) * pieces[1].scale[1]
        L.set_sprites(fr_ob, np.stack([0.07 + w, fx, z], 1), 0.0009 * np.ones(120), 0.7 * rng.uniform(0.3, 1, 120))

    def env():
        dark_env(key=(0.25, -0.35, 0.4), target=(0, 0, 0.01), energy=4.0, size=0.3)
        L.light("warm_side", "SPOT", (-0.2, -0.25, 0.3), (-0.07, 0, 0), 2.5, "#ffc38a", size=0.05, spot_deg=30)
        L.light("cold_side", "SPOT", (0.2, -0.25, 0.3), (0.07, 0, 0), 2.5, "#a9cfff", size=0.05, spot_deg=30)

    anchors = {"warm": (-0.07, 0, 0.01), "cold": (0.07, 0, 0.01)}
    free = {"frost": "frost crystals on the cold rubber", "platens": "platens hang from the press rods (machine above)"}
    return parts, anchors, [anim], [post], [env], free, ["press_base"]


def build_thermo(M, temp=40.0, **_):
    """Dial thermometer (0.3 m) bolted to a tower beam; needle in degrees F; frost and icicles."""
    parts = {}
    beam = L.box("beam", (0, 0.06, 0.0), (1.4, 0.12, 0.3), M["red_paint"])
    parts["beam"] = [beam]
    face = tex_disc("thermo_face", (0, -0.026, 0.0), 0.142, {"kind": "thermo"})
    case = L.lathe("thermo_case", [(0.142, 0.0), (0.158, 0.0), (0.162, -0.01), (0.158, -0.035), (0.142, -0.035)], M["chrome"], axis="Y",
                   n=64, center=(0, 0, 0))
    glass = L.cyl("thermo_glass", (0, -0.033, 0), (0, -0.0345, 0), 0.148, M["glass"], n=64)
    hub = L.cyl("needle_hub", (0, -0.027, 0), (0, -0.031, 0), 0.008, M["dark_plastic"], n=20)
    needle = L.box("needle", (0, 0, 0.055), (0.006, 0.002, 0.13), M["dark_plastic"])
    needle.location = (0, -0.0295, 0)
    parts["thermo"] = [face, case, glass, hub, needle]
    # icicles along the beam's lower edge
    rng = np.random.default_rng(6)
    ics = []
    for i in range(14):
        x = -0.65 + 1.3 * i / 13 + rng.uniform(-0.03, 0.03)
        if abs(x) < 0.2:
            continue
        ln = rng.uniform(0.06, 0.22)
        ics.append(L.cyl(f"icicle{i}", (x, 0.06 + rng.uniform(-0.04, 0.04), -0.15), (x, 0.06, -0.15 - ln), rng.uniform(0.008, 0.016),
                         M["ice"], n=10, r1=0.0006))
    parts["icicles"] = ics
    tf = L.track(temp, 40.0)

    def anim(s, t):
        f = tf(s)
        a = math.radians(-135 + 270 * (f + 20.0) / 140.0)
        needle.rotation_euler = (0, a, 0)

    def env():
        L.hide_studio()
        L.world_grad("#06090f", "#020304", strength=0.5)
        L.light("flood", "SPOT", (1.5, -2.5, 1.2), (0, 0, 0), 220, "#e9f0ff", size=0.2, spot_deg=25)
        L.light("fill", "AREA", (-1.2, -1.5, -0.4), (0, 0, 0), 12, "#9fb6d9", size=1.0)
        L.light("rim", "AREA", (0.5, 1.5, 1.0), (0, 0, 0), 30, "#cfe0ff", size=0.8)

    anchors = {"thermo": (0, -0.04, 0.0), "needle": (0, -0.03, 0.06)}
    free = {}
    embed = {"thermo": "dial parts in the case", "icicles": "ice frozen to the beam"}
    return parts, anchors, [anim], [], [env], free, ["beam"], embed


def build_phone(M, mute=0.0, talk=0.0, fax=0.0, charts=1.0, night=True, **_):
    """The speakerphone and the faxed charts on a conference table at night."""
    parts = {"table": [table(M, (1.8, 1.1))]}
    body = L.box("phone_body", (0, 0.05, 0.03), (0.26, 0.20, 0.06), M["beige"], bevel=0.008)
    grille = L.box("phone_grille", (0, 0.07, 0.0605), (0.18, 0.10, 0.002), M["grille"])
    keys = [L.box(f"key{i}", (-0.09 + 0.03 * (i % 4), -0.015 - 0.022 * (i // 4), 0.0615), (0.022, 0.016, 0.004), M["dark_plastic"])
            for i in range(12)]
    led_m = L.box("mute_led", (0.08, -0.03, 0.0615), (0.014, 0.008, 0.003), M["led_red"])
    led_t = [L.box(f"talk_led{i}", (0.08 + 0.0 * i, 0.0 + 0.012 * i, 0.0615), (0.012, 0.006, 0.003), M["led_green"]) for i in range(3)]
    cord = L.tube_path("phone_cord", [(-0.13, 0.08, 0.02), (-0.22, 0.12, 0.004), (-0.40, 0.18, 0.004), (-0.8, 0.3, 0.004)], 0.003, M["cord"])
    parts["phone"] = [body, grille, led_m, cord] + keys + led_t
    pages = []
    spec = {"kind": "chart", "title": "O-RING TEMPERATURE",
            "rows": [["", "", ""], ["COLDEST LAUNCH SO FAR:", "", ""], ["   O-RINGS AT 53 °F (12 °C)", "", ""],
                     ["   SOOT PAST THE PRIMARY RING", "", ""], ["COLDER = STIFFER RUBBER", "", ""]],
            "rec": "NOT BELOW 53 °F (12 °C)"}
    for i in range(3):
        pg = tex_plane(f"chart{i}", (0.0, 0.0, 0.0), 0.279, 0.216, spec, rot=(0, 0, 0))
        pg.location = (0.30 + 0.02 * i, -0.05 - 0.015 * i, 0.0006 + 0.0006 * i)
        pg.rotation_euler = (0, 0, math.radians(-8 + 6 * i))
        pages.append(pg)
    parts["charts"] = pages
    # fax machine at the back with its page coming out
    fm = L.box("fax_body", (-0.45, 0.25, 0.05), (0.32, 0.26, 0.10), M["beige"], bevel=0.01)
    slot = L.box("fax_slot", (-0.45, 0.115, 0.07), (0.24, 0.012, 0.012), M["dark_plastic"])
    fax_spec = {"kind": "fax", "lines": ["!MTI RECOMMENDS", "!LAUNCH PROCEED", "", "Temperature data not",
                                        "conclusive on predicting", "primary O-ring blow-by."]}
    fpg = tex_plane("fax_page", (0, 0, 0), 0.216, 0.279, fax_spec, rot=(0, 0, 0))
    parts["fax"] = [fm, slot, fpg]
    mf, tkf, fxf, chf = L.track(mute), L.track(talk), L.track(fax), L.track(charts, 1.0)

    def anim(s, t):
        m_ = mf(s)
        M["led_red"].node_tree.nodes["Emission"].inputs["Strength"].default_value = 6.0 * m_
        tk = tkf(s) * (1 - m_)
        for i, o in enumerate(led_t):
            lvl = 0.5 + 0.5 * math.sin(t * (9 + 4 * i) + i)
            o.hide_render = not (tk > 0.05 and lvl * tk > 0.25 * (i + 1) / 3)
        M["led_green"].node_tree.nodes["Emission"].inputs["Strength"].default_value = 5.0
        f = fxf(s)
        # the fax page slides out of the slot and lies on the table in front of the machine
        L_ = 0.279
        out = f * L_
        fpg.location = (-0.45, 0.115 - out / 2 + 0.0, 0.0006 if f >= 1 else 0.065 - 0.06 * f)
        fpg.scale = (1.0, max(0.002, f), 1.0)
        fpg.rotation_euler = (math.radians(-12 * (1 - f)), 0, 0)
        c = chf(s)
        for i, pg in enumerate(pages):
            pg.hide_render = c < (i + 1) / 3 - 0.01

    def env():
        L.hide_studio()
        L.world_grad("#0c0f14", "#050608", strength=0.4)
        L.light("lamp", "AREA", (0.1, -0.2, 1.1), (0.0, 0.0, 0.0), 45, "#ffe2b8", size=0.5)
        L.light("window", "AREA", (-1.2, 1.0, 0.8), (0, 0, 0), 40, "#9fb2d4", size=1.2)
        L.light("rim", "AREA", (0.8, 1.0, 0.6), (0, 0, 0), 30, "#dfe6ff", size=0.6)

    anchors = {"phone": (0, 0.05, 0.07), "charts": (0.33, -0.07, 0.002), "fax": (-0.45, 0.0, 0.002), "mute": (0.08, -0.03, 0.065)}
    embed = {"phone": "keys and lights set into the case", "fax": "page comes out of the fax slot"}
    free = {"fax": "the page feeds out of the machine"}
    return parts, anchors, [anim], [], [env], free, ["table"], embed


def build_memo(M, hl=0.0, **_):
    parts = {"table": [table(M, (1.4, 0.9))]}
    lines = ["!MEMORANDUM", "", "July 31, 1985", "SUBJECT: SRM O-Ring Erosion /", "         Potential Failure Criticality", "",
             "If the same scenario should occur in a", "field joint (and it could), then it is a", "jump ball as to the success or failure",
             "of the joint.", "The result would be a catastrophe of the", "highest order - loss of human life."]
    pg = tex_plane("memo_page", (0, 0, 0.0006), 0.216, 0.279, {"kind": "memo", "lines": lines}, rot=(0, 0, 0))
    pg.rotation_euler = (0, 0, math.radians(4))
    parts["memo"] = [pg]
    # where the "catastrophe" line sits on the page (textures.memo layout: 1240 x 1600 px)
    y = 110
    for ln in lines:
        if ln == "":
            y += 46
            continue
        if "catastrophe" in ln:
            break
        y += 76 if ln.startswith("!") else 58
    v = 1 - (y + 22) / 1600.0
    hm = L.principled("highlighter", "#ffe94a", 0.0, 0.6)[0]
    hm.blend_method = "BLEND" if hasattr(hm, "blend_method") else None
    p_ = next(n for n in hm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p_.inputs["Alpha"].default_value = 0.45
    L._blend(hm)
    x0 = -0.108 + 0.216 * 94 / 1240
    wfull = 0.216 * (40 * 0.6 * 40 / 1240)
    hlq = L.mesh("highlight", [(0, -0.0045, 0), (1, -0.0045, 0), (1, 0.0045, 0), (0, 0.0045, 0)], [(0, 1, 2, 3)], hm)
    hlq.parent = pg
    hlq.location = (x0, -0.1395 + 0.279 * v, 0.0003)
    parts["highlight"] = [hlq]
    # a desk lamp and a pen
    lamp_base = L.cyl("lamp_base", (0.35, 0.25, 0.0), (0.35, 0.25, 0.02), 0.07, M["dark_plastic"], n=32)
    arm = L.cyl("lamp_arm", (0.35, 0.25, 0.02), (0.25, 0.15, 0.40), 0.008, M["chrome"], n=12)
    shade = L.cyl("lamp_shade", (0.25, 0.15, 0.40), (0.15, 0.06, 0.33), 0.03, M["dark_plastic"], n=24, r1=0.08)
    pen = L.cyl("pen", (-0.16, -0.08, 0.005), (-0.02, -0.14, 0.005), 0.005, M["dark_plastic"], n=16)
    parts["lamp"] = [lamp_base, arm, shade]
    parts["pen"] = [pen]
    hf = L.track(hl)
    hlen = 0.216 * 0.75

    def anim(s, t):
        h = hf(s)
        hlq.scale = (max(1e-4, h * hlen), 1.0, 1.0)
        hlq.hide_render = h <= 0.001

    def env():
        L.hide_studio()
        L.world_grad("#0b0c0e", "#040405", strength=0.35)
        L.light("bulb", "SPOT", (0.17, 0.08, 0.30), (0.0, -0.02, 0.0), 110, "#ffd9a0", size=0.04, spot_deg=80, blend=0.6)
        L.light("fill", "AREA", (-0.8, -0.8, 0.8), (0, 0, 0), 8, "#a9bcd8", size=1.0)

    anchors = {"memo": (0, 0, 0.002), "line": (x0 + hlen / 2, -0.1395 + 0.279 * v, 0.002)}
    embed = {"lamp": "lamp parts joined", "highlight": "ink on the page"}
    return parts, anchors, [anim], [], [env], {}, ["table"], embed


def build_clamp(M, phase="drop", dip=0.0, open_=0.0, **_):
    """phase "drop": the clamp (with the rubber) falls into the glass and sinks (dip 0..1); "out": it lies on the table,
    the screw opens (open_ 0..1) and the rubber stays squashed."""
    parts = {"table": [table(M, (1.2, 0.8))]}
    parts["wall"] = [L.box("bench_wall", (0, 0.42, 0.4), (1.6, 0.04, 0.84), L.principled("bench_wall", "#8e918f", 0.0, 0.9)[0])]
    GR, GH = 0.040, 0.13                                   # glass inner radius, height
    glass = L.lathe("glass", [(GR, GH), (GR, 0.004), (0.0001, 0.004), (0.0001, 0.0005), (GR + 0.003, 0.0005), (GR + 0.003, GH),
                              (GR, GH)], M["glass"], n=64, center=(0, 0, 0))
    WL = 0.095                                             # water level
    water = L.cyl("water", (0, 0, 0.0045), (0, 0, WL), GR - 0.0005, M["water"], n=64)
    rng = np.random.default_rng(8)
    ice = []
    for i in range(5):
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(0.0, 0.02)
        c = (rr * math.cos(a), rr * math.sin(a), WL - 0.006 + 0.004 * (i % 2))
        ob = L.box(f"ice{i}", c, (0.018, 0.018, 0.016), M["ice"], bevel=0.003)
        ob.rotation_euler = tuple(rng.uniform(0, 0.6, 3))
        ice.append(ob)
    parts["glass"] = [glass]
    parts["water"] = [water]
    parts["ice"] = ice
    # the clamp: a small C-frame with a screw; jaws squeeze a 25 mm piece of O-ring
    frame = []
    fm = M["steel"]
    frame.append(L.box("c_back", (-0.012, 0, 0), (0.006, 0.006, 0.05), fm))
    frame.append(L.box("c_top", (0.0, 0, 0.022), (0.03, 0.006, 0.006), fm))
    frame.append(L.box("c_bot", (0.0, 0, -0.022), (0.03, 0.006, 0.006), fm))
    clamp_frame = L.join(frame, "clamp_frame")
    screw = L.cyl("clamp_screw", (0.008, 0, 0.040), (0.008, 0, -0.008), 0.0025, M["chrome"], n=16)
    pad = L.cyl("clamp_pad", (0.008, 0, -0.008), (0.008, 0, -0.011), 0.005, M["chrome"], n=16)
    handle = L.cyl("clamp_handle", (-0.004, 0, 0.040), (0.020, 0, 0.040), 0.002, M["chrome"], n=12)
    sp = L.join([screw, pad, handle], "clamp_screw")
    rub = rod_piece("rubber_piece", 0.025, RING_R, M["rubber"])
    rub.rotation_euler = (0, 0, math.radians(90))
    rub.location = (0.008, 0, -0.019 + RING_R * 0.5)
    rub.scale = (1.0, 1.35, 0.5)
    root = L.parent_to([clamp_frame, sp, rub], "clamp_root")
    parts["clamp"] = [clamp_frame, sp]
    parts["rubber"] = [rub]
    df, of = L.track(dip), L.track(open_)
    drops = L.sprite_mesh("splash", 40, M["drop"])
    parts["splash"] = [drops]
    dseed = np.random.default_rng(3).uniform(0, 1, (40, 3))

    def anim(s, t):
        if phase == "drop":
            d = df(s)
            # free fall from 0.12 m above the rim: d is the fall's progress; below the surface it slows (drag)
            z_top = GH + 0.07
            z_bot = 0.004 + 0.025
            z = z_top - (z_top - z_bot) * d
            root.location = (0.0, 0.0, z)
            root.rotation_euler = (0, math.radians(8 * d), 0)
            glass.hide_render = False
        else:
            root.location = (0.12, 0.0, 0.025)
            root.rotation_euler = (math.radians(90), 0, 0)
            o = of(s)
            sp.location = (0, 0, 0.006 * o)
            rub.scale = (1.0, 1.35, 0.5)                      # stays squashed: cold rubber does not spring back

    def post(s, t):
        if phase == "drop":
            d = df(s)
            hit = 0.42
            age = max(0.0, (d - hit) * 3.0)
            if 0 < age < 1.0:
                ang = dseed[:, 0] * 2 * math.pi
                rr = 0.01 + 0.04 * age * (0.5 + dseed[:, 1])
                zz = WL + 0.05 * age * (1 - age) * 4 * dseed[:, 2]
                pos = np.stack([rr * np.cos(ang) * 0.8, rr * np.sin(ang) * 0.8, zz], 1)
                L.set_sprites(drops, pos, 0.003 * np.ones(40), (1 - age) * np.ones(40))
                return
        L.set_sprites(drops, np.zeros((40, 3)), np.zeros(40), np.zeros(40))

    def env():
        L.hide_studio()
        L.world_grad("#a7adb4", "#4a4540", strength=0.7)          # a lit room around the bench: glass and water reflect it
        L.light("key", "AREA", (0.35, -0.45, 0.5), (0, 0, 0.06), 18, "#fff3e6", size=0.4)
        L.light("back", "AREA", (-0.2, 0.6, 0.35), (0, 0, 0.06), 25, "#dbe8ff", size=0.6)
        L.light("fill", "AREA", (-0.6, -0.4, 0.2), (0, 0, 0.06), 6, "#cfd9e6", size=0.8)

    anchors = {"glass": (0, 0, 0.09), "clamp": (0.12, 0, 0.03), "rubber": (0.12, 0, 0.03)}
    free = {"clamp": "the clamp falls through the air / water", "rubber": "held in the clamp", "splash": "water drops",
            "ice": "ice floats in the water"}
    embed = {"water": "water fills the glass", "ice": "ice floats in the water", "rubber": "squeezed in the jaws",
             "clamp": "the clamp sits in the water"}
    return parts, anchors, [anim], [post], [env], free, ["table"], embed


def build_report(M, open_=0.0, **_):
    parts = {"table": [table(M, (1.4, 0.9))]}
    W_, H_, T_ = 0.215, 0.28, 0.02
    block = L.box("report_pages", (0, 0, T_ / 2), (W_ - 0.004, H_ - 0.004, T_ - 0.003), M["paper"])
    back = L.box("report_back", (0, 0, 0.0008), (W_, H_, 0.0016), M["dark_plastic"])
    cov = tex_plane("report_cover", (0, 0, 0), W_, H_, {"kind": "cover", "lines": ["!REPORT", "to the President", "", "BY THE",
                                                                                     "PRESIDENTIAL COMMISSION", "ON THE SPACE SHUTTLE",
                                                                                     "!CHALLENGER", "!ACCIDENT", "", "June 6th, 1986"]},
                    rot=(0, 0, 0), rough=0.5)
    board = L.box("report_board", (0, 0, -0.0007), (W_, H_, 0.0012), L.principled("cover_board", "#1f3561", 0.0, 0.55)[0])
    hinge = L.parent_to([cov, board], "cover_hinge", loc=(-W_ / 2, 0, T_ + 0.0014))
    cov.location = (W_ / 2, 0, 0)
    board.location = (W_ / 2, 0, 0)
    inner = tex_plane("report_page1", (0, 0, T_ + 0.0002), W_ - 0.01, H_ - 0.01,
                      {"kind": "memo", "lines": ["!FINDINGS", "", "The cause of the accident was a failure", "in the joint between the two lower",
                                                 "segments of the right Solid Rocket", "Motor.", "", "The decision to launch the Challenger",
                                                 "was flawed."]}, rot=(0, 0, 0))
    parts["report"] = [block, back, cov, inner]
    of = L.track(open_)

    def anim(s, t):
        hinge.rotation_euler = (0, -math.radians(178 * of(s)), 0)

    def env():
        L.hide_studio()
        L.world_grad("#15171b", "#060607", strength=0.4)
        L.light("key", "AREA", (0.3, -0.5, 0.8), (0, 0, 0), 40, "#fff1e0", size=0.6)
        L.light("rim", "AREA", (-0.6, 0.6, 0.5), (0, 0, 0), 20, "#d9e4ff", size=0.8)

    anchors = {"report": (0, 0, T_), "findings": (0, 0.06, T_)}
    embed = {"report": "pages bound in the covers"}
    free = {"report": "the cover swings on its hinge"}
    return parts, anchors, [anim], [], [env], free, ["table"], embed


MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def build_calendar(M, flip=0.0, secs_per_page=0.09, **_):
    """flip: months torn off since January 1986 (0 .. 32 = September 1988 showing).  Each torn page tips forward off
    the binding and falls (gravity, with a little flutter) out of the frame."""
    parts = {}
    wall = L.box("wall", (0, 0.02, 0.0), (2.0, 0.04, 2.0), L.principled("wall_paint", "#bdb9ae", 0.0, 0.85)[0])
    parts["wall"] = [wall]
    hinges = []
    n = 33
    for i in range(n):
        y = 1986 + (i // 12)
        m = MONTHS[i % 12]
        pg = tex_plane(f"cal_{i}", (0, 0, 0), 0.40, 0.44, {"kind": "calendar", "month": m, "year": y, "seed": i}, rot=(math.pi / 2, 0, 0))
        hinge = L.parent_to([pg], f"cal_hinge{i}", loc=(0, -0.0006 - 0.0003 * (n - i), 0.22))
        pg.matrix_parent_inverse.identity()
        pg.location = (0, 0, -0.22)
        pg.rotation_euler = (math.pi / 2, 0, 0)
        hinges.append(hinge)
        parts.setdefault("calendar", []).append(pg)
    nail = L.cyl("nail", (0, 0.0, 0.26), (0, -0.03, 0.26), 0.003, M["chrome"], n=10)
    bind = L.box("binding", (0, -0.012, 0.225), (0.42, 0.016, 0.012), M["dark_plastic"])
    parts["binding"] = [nail, bind]
    ff = L.track(flip)
    y0 = [h.location.y for h in hinges]

    def anim(s, t):
        f = ff(s)
        for i, h in enumerate(hinges):
            a = f - i
            pg = h.children[0]
            if a <= 0:
                h.location = (0, y0[i], 0.22)
                h.rotation_euler = (0, 0, 0)
                pg.hide_render = False
                continue
            tau = a * secs_per_page * 3.0                    # seconds since this page was torn off
            drop = 0.5 * 9.81 * tau ** 2 * 0.55              # paper falls slower than free fall (air drag)
            h.location = (0.03 * math.sin(tau * 9 + i), y0[i] - 0.05 * tau - 0.02, 0.22 - drop)
            h.rotation_euler = (math.radians(-25 - 40 * tau), math.radians(10 * math.sin(tau * 7 + i)), math.radians(8 * math.sin(i)))
            pg.hide_render = drop > 1.4

    def env():
        L.hide_studio()
        L.world_grad("#2a2b2d", "#101112", strength=0.5)
        L.light("key", "AREA", (0.5, -1.2, 0.8), (0, 0, 0), 22, "#fff4e6", size=0.8)
        L.light("fill", "AREA", (-0.8, -1.0, 0.0), (0, 0, 0), 6, "#dfe8f5", size=1.0)

    anchors = {"calendar": (0, -0.02, 0.0)}
    embed = {"binding": "nail in the wall", "calendar": "pages hang on the binding"}
    free = {"calendar": "torn pages fall through the air"}
    return parts, anchors, [anim], [], [env], free, ["wall"], embed


def build_tv(M, screen=None, glow=1.0, **_):
    """Empty classroom: rows of desks with books, a television on a tall rolling cart showing the launch."""
    parts = {}
    floor = L.box("floor", (0, 0, -0.02), (12, 12, 0.04), L.principled("tile", "#9b9686", 0.0, 0.5)[0])
    wall = L.box("front_wall", (0, 3.2, 1.5), (12, 0.1, 3.0), L.principled("wall_green", "#9fae98", 0.0, 0.85)[0])
    board = L.box("chalkboard", (-1.0, 3.14, 1.45), (3.4, 0.02, 1.1), L.principled("chalk", "#2c3b30", 0.0, 0.8)[0])
    parts["floor"] = [floor]
    parts["room"] = [wall, board]
    desks = []
    for r in range(3):
        for c in range(4):
            x, y = -2.4 + 1.3 * c, 0.4 - 1.2 * r
            top = L.box(f"desk{r}{c}", (x, y, 0.72), (0.6, 0.45, 0.025), M["wood"])
            legs = [L.cyl(f"leg{r}{c}{k}", (x + dx, y + dy, 0.0), (x + dx, y + dy, 0.71), 0.012, M["chrome"], n=8)
                    for k, (dx, dy) in enumerate(((-0.27, -0.2), (0.27, -0.2), (-0.27, 0.2), (0.27, 0.2)))]
            book = L.box(f"book{r}{c}", (x - 0.05, y, 0.745), (0.22, 0.28, 0.025), L.principled(f"book{r}{c}", ["#8a2c22", "#26466e", "#3d6b3a"][(r + c) % 3], 0.0, 0.6)[0])
            desks += [L.join([top] + legs, f"desk_{r}{c}"), book]
    parts["desks"] = desks
    # cart and TV
    cart = [L.box("cart_top", (1.6, 2.2, 1.45), (0.7, 0.55, 0.03), M["dark_plastic"]),
            L.box("cart_mid", (1.6, 2.2, 0.75), (0.7, 0.55, 0.03), M["dark_plastic"])]
    for k, (dx, dy) in enumerate(((-0.32, -0.25), (0.32, -0.25), (-0.32, 0.25), (0.32, 0.25))):
        cart.append(L.cyl(f"cart_post{k}", (1.6 + dx, 2.2 + dy, 0.06), (1.6 + dx, 2.2 + dy, 1.435), 0.012, M["chrome"], n=8))
        cart.append(L.cyl(f"wheel{k}", (1.6 + dx - 0.02, 2.2 + dy, 0.035), (1.6 + dx + 0.02, 2.2 + dy, 0.035), 0.035, M["dark_plastic"], n=12))
    tv = L.box("tv_body", (1.6, 2.25, 1.73), (0.62, 0.48, 0.52), L.principled("tv_wood", "#3c2a1c", 0.0, 0.5)[0], bevel=0.01)
    if screen and not os.path.isabs(screen):
        screen = os.path.join(HERE, "..", "..", screen)
    png = screen if screen and os.path.exists(screen) else L.texture("tv_test", {"kind": "label", "text": "LIVE", "size": [640, 480],
                                                                                 "bg": [40, 70, 120], "fg": [240, 240, 240]})
    scr = L.text_tex_plane("tv_screen", (1.6, 2.005, 1.75), 0.48, 0.36, png, rot=(math.pi / 2, 0, 0), emit_strength=2.0 * glow, rough=0.15)
    parts["cart"] = [L.join(cart, "tv_cart")]
    parts["tv"] = [tv, scr]

    def env():
        L.hide_studio()
        L.world_grad("#c9d6e3", "#6b6b66", strength=0.6)
        L.light("window", "AREA", (-5.5, -1.0, 2.2), (0, 0.5, 0.8), 1500, "#eaf2ff", size=3.0)
        L.light("ceiling", "AREA", (0, 0, 3.0), (0, 0, 0), 600, "#fff7ea", size=3.0)

    anchors = {"tv": (1.6, 2.0, 1.75)}
    embed = {"tv": "screen set in the cabinet", "desks": "desk frames", "cart": "cart frame", "room": "board on the wall"}
    return parts, anchors, [], [], [env], {}, ["floor"], embed


BUILDERS = {"oring": build_oring, "compare": build_compare, "thermo": build_thermo, "phone": build_phone, "memo": build_memo,
            "clamp": build_clamp, "report": build_report, "calendar": build_calendar, "tv": build_tv}


def build(prop="oring", **kw):
    M = mats()
    if prop == "clamp" and "open" in kw:
        kw["open_"] = kw.pop("open")
    if prop == "report" and "open" in kw:
        kw["open_"] = kw.pop("open")
    res = BUILDERS[prop](M, **kw)
    parts, anchors, anim, post, after, free, ground = res[:7]
    embed = res[7] if len(res) > 7 else {}
    return L.finish(parts, anchors=anchors, animate=anim, post_camera=post, after=after, free=free, ground=ground,
                    floor_z=0.0, embed_ok=embed, clip=(0.002, 60.0))
