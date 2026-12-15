"""Set "plant": the machines of unit 4 outside the core (true scale, metres; floor z = 0).

view = "pumps"    the 8 main circulation pumps in one row along x (-14 .. +14, 4 m apart), each a vertical centrifugal
                  pump (volute casing, open coupling, 2.6 m motor on a stool); suction header behind them, pressure
                  header above; a speed dial in front of each.  slow: 0..1 how far the turbine-fed four (x > 0) have
                  coasted down.  inlet: the suction header cut open, its water just below boiling (shimmering,
                  tiny bubbles forming and collapsing on the wall)
view = "turbine"  turbine-generator 8: high-pressure cylinder, four low-pressure cylinders, generator, exciter on a
                  concrete deck (shaft along x at z 1.6); the two steam stop valves in front with the main steam pipe
                  (cut open: steam flowing); valve: 0 open .. 1 shut; coast: 0..1 rotor speed lost (3000 rpm -> 0)
view = "diesel"   three diesel generators in their hall; start: 0..1 run-up of the flywheels; a one-minute dial on the
                  wall (dial: seconds shown, 0..60)
view = "eccs"     the emergency core cooling line and its gate valve (cut open); shut: 0 open .. 1 closed (handwheel
                  turns, stem rises, the gate drops across the bore)
Physics kept: rotors keep their speed on their own momentum and lose it slowly (coast-down follows the friction curve
w = w0 / (1 + k t)); steel parts are rigid; water through a closing valve slows to a stop; a rotating part at speed is
seen motion-blurred (the blur narrows as it slows).
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L


def mats():
    M = {}
    M["pump"] = L.paint("pump_paint", "#3f6c8a", 0.42, 0.035)
    M["motor"] = L.paint("motor_paint", "#5a7f5a", 0.45, 0.035)
    M["steel"] = L.metal("pl_steel", "#8d8f8d", 0.34, 0.06, 6.0)
    M["steel_cut"] = L.metal("pl_steel_cut", "#c6c5be", 0.22, 0.03, 6.0)
    M["dark"] = L.metal("pl_dark", "#4a4d4f", 0.45, 0.08, 4.0)
    M["pipe"] = L.paint("pipe_paint", "#b9b6aa", 0.5, 0.03)
    M["insul"] = L.simple("pipe_lagging", "#c9c7be", 0.0, 0.85)
    M["turbine"] = L.paint("turbine_paint", "#c8c3a8", 0.38, 0.03)
    M["gen"] = L.paint("generator_paint", "#7e8f6f", 0.4, 0.03)
    M["concrete"] = L.concrete("pl_concrete", "#85837c", 0.4, 0.25)
    M["floor"] = L.paint("pl_floor", "#6c6a62", 0.55, 0.05)
    M["wall"] = L.paint("pl_wall", "#9aa49a", 0.75, 0.04)
    M["diesel"] = L.paint("diesel_paint", "#4b5a63", 0.42, 0.04)
    M["valve"] = L.paint("valve_paint", "#5e6f86", 0.42, 0.04)
    M["wheel"] = L.paint("handwheel_paint", "#b8352b", 0.4, 0.03)
    M["water"] = L.water("pl_water", tint="#cfe8f4", deep="#2a6f9a", alpha=0.1, emit=0.05)
    M["stripe"] = L.paint("stripe_paint", "#f2c21b", 0.45, 0.05)
    M["blur"] = L.simple("stripe_blur", "#f2c21b", 0.0, 0.5, Alpha=0.12)
    L._blend(M["blur"])
    M["lamp"] = L.emit("pl_lamp", "#fff3dc", 5.0)
    return M


def dial_face(name, spec, c, r, rot=(math.pi / 2, 0, 0)):
    png = L.texture(name, spec)
    return L.text_tex_plane(name, c, 2 * r, 2 * r, png, rot=rot, emit_strength=0.15, rough=0.3)


def needle(name, c, r, mat, normal=(0, -1, 0)):
    """A needle pivoting about the dial's axis (dial faces -Y); returns obj whose rotation_euler[1] sets the angle."""
    ob = L.box(name, (0, 0, r * 0.4), (r * 0.06, 0.004, r * 0.9), mat)
    hub = L.cyl(name + "_hub", (0, 0.0, 0), (0, -0.01, 0), r * 0.08, mat, n=16)
    nd = L.join([ob, hub], name)
    nd.location = c
    return nd


class Spinner:
    """A rotating part with a painted stripe, drawn motion-blurred at speed: K translucent copies of the stripe spread over
    the angle turned in half a frame (a 180 degree shutter)."""
    def __init__(self, name, pivot, axis, stripe_obj, M, K=10):
        self.pivot, self.axis = Vector(pivot), Vector(axis).normalized()
        self.solid = stripe_obj
        self.copies = []
        for k in range(K):
            c = stripe_obj.copy()
            c.data = stripe_obj.data.copy()
            c.data.materials.clear()
            c.data.materials.append(M["blur"])
            bpy.context.scene.collection.objects.link(c) if not c.users_collection else None
            self.copies.append(c)
        self.K = K

    def objs(self):
        return [self.solid] + self.copies

    def set(self, angle, omega):
        sweep = abs(omega) / 60.0                         # radians turned while the shutter is open
        blur = sweep > 0.35
        R = lambda a: Matrix.Translation(self.pivot) @ Matrix.Rotation(a, 4, self.axis) @ Matrix.Translation(-self.pivot)
        self.solid.matrix_world = R(angle)
        self.solid.hide_render = bool(blur)
        for k, c in enumerate(self.copies):
            c.hide_render = bool(not blur)
            c.matrix_world = R(angle - min(sweep, 2 * math.pi) * k / self.K)


def coast(w0, k, t):
    """Speed and angle turned after t seconds of coast-down from w0 (rad/s): w = w0 / (1 + k t)."""
    t = max(0.0, t)
    return w0 / (1 + k * t), (w0 / k) * math.log(1 + k * t)


def build(view="pumps", slow=0.0, inlet=False, valve=0.0, coast_=0.0, start=0.0, dial=0.0, shut=0.0, cut=True, **kw):
    M = mats()
    coast_ = kw.get("coast", coast_)
    fn = {"pumps": _pumps, "turbine": _turbine, "diesel": _diesel, "eccs": _eccs}[view]
    return fn(M, dict(slow=L.track(slow), valve=L.track(valve), coast=L.track(coast_), start=L.track(start), dial=L.track(dial),
                      shut=L.track(shut)), inlet=inlet, cut=cut)


def _room(M, x0, x1, y0, y1, h, parts, lamps=True, front=False):
    fl = L.box("floor", ((x0 + x1) / 2, (y0 + y1) / 2, -0.15), (x1 - x0, y1 - y0, 0.3), M["floor"])
    walls = [L.box("wall_back", ((x0 + x1) / 2, y1 + 0.15, h / 2), (x1 - x0, 0.3, h), M["wall"]),
             L.box("wall_l", (x0 - 0.15, (y0 + y1) / 2, h / 2), (0.3, y1 - y0, h), M["wall"]),
             L.box("wall_r", (x1 + 0.15, (y0 + y1) / 2, h / 2), (0.3, y1 - y0, h), M["wall"])]
    parts["floor"] = [fl]
    parts["walls"] = [L.join(walls, "walls")]
    if lamps:
        ls = [L.box(f"lamp_{x:.0f}", (x, (y0 + y1) / 2, h - 0.05), (1.2, 0.25, 0.08), M["lamp"]) for x in np.arange(x0 + 3, x1 - 1, 6.0)]
        parts["lamps"] = [L.join(ls, "lamps")]


def _env_hall(key=1.0, c=(0, 0, 2), w=20):
    L.hide_studio()
    L.world_grad("#1d2226", "#07080a", strength=0.4)
    L.light("key_pl", "AREA", (c[0] - w * 0.4, c[1] - w * 0.6, c[2] + w * 0.5), c, 2600 * key * (w / 20) ** 2, "#fff1e2", size=w * 0.35)
    L.light("fill_pl", "AREA", (c[0] + w * 0.5, c[1] - w * 0.5, c[2] + 1), c, 700 * key * (w / 20) ** 2, "#dce8ff", size=w * 0.4)
    L.light("top_pl", "AREA", (c[0], c[1], c[2] + w * 0.6), c, 1800 * key * (w / 20) ** 2, "#fff3dc", size=w * 0.6)


# ================================================================ pumps
def _pumps(M, T, inlet=False, **_):
    parts, anchors, free, embed, anim = {}, {}, {}, {}, []
    _room(M, -17, 17, -5, 6, 11, parts)
    XS = [-14 + 4 * k for k in range(8)]
    sp = []
    dials = []
    for k, x in enumerate(XS):
        cas = L.uv_sphere(f"volute_{k}", (x, 0, 1.4), 1.15, M["pump"], seg=40, rings=20)
        cas.scale = (1.0, 1.0, 0.8)
        bpy.context.view_layer.objects.active = cas
        cas.data.transform(Matrix.Translation((x, 0, 1.4)) @ Matrix.Scale(0.8, 4, Vector((0, 0, 1))) @ Matrix.Translation((-x, 0, -1.4)))
        cas.scale = (1, 1, 1)
        feet = L.box(f"pump_feet_{k}", (x, 0, 0.25), (2.0, 1.6, 0.5), M["dark"])
        neck = L.cyl(f"pump_neck_{k}", (x, 0, 2.2), (x, 0, 2.75), 0.55, M["pump"], n=32)
        fl = L.cyl(f"pump_flange_{k}", (x, 0, 2.75), (x, 0, 2.9), 0.75, M["steel"], n=40)
        shaft = L.cyl(f"shaft_{k}", (x, 0, 2.9), (x, 0, 4.3), 0.16, M["steel"], n=24)
        cpl = L.cyl(f"coupling_{k}", (x, 0, 3.45), (x, 0, 3.75), 0.42, M["steel"], n=40)
        stool = [L.box(f"stool_{k}_{q}", (x + 0.85 * math.cos(a), 0.85 * math.sin(a), 3.6), (0.18, 0.18, 1.4), M["dark"])
                 for q, a in enumerate((0.785, 2.356, 3.927, 5.498))]
        ring = L.cyl(f"stool_ring_{k}", (x, 0, 4.3), (x, 0, 4.5), 1.25, M["dark"], n=40)
        motor = L.cyl(f"motor_{k}", (x, 0, 4.5), (x, 0, 7.1), 1.3, M["motor"], n=48)
        fins = [L.box(f"fin_{k}_{q}", (x + 1.33 * math.cos(a), 1.33 * math.sin(a), 5.8), (0.08, 0.08, 2.4), M["motor"])
                for q, a in enumerate(np.linspace(0, 2 * math.pi, 24, endpoint=False))]
        cap = L.cyl(f"motor_cap_{k}", (x, 0, 7.1), (x, 0, 7.6), 1.0, M["motor"], n=40, r1=0.7)
        suct = L.cyl(f"suction_{k}", (x, 0.6, 1.4), (x, 4.0, 1.4), 0.45, M["pipe"], n=32)
        disc = L.tube_path(f"discharge_{k}", [(x + 0.6, -0.2, 1.4), (x + 1.3, -0.2, 1.4), (x + 1.3, -0.2, 8.8), (x + 1.3, 3.4, 8.8)], 0.38,
                           M["pipe"], n=24)
        parts[f"pump{k}"] = [L.join([cas, feet, neck, fl, ring] + stool, f"pump_{k}"), L.join([motor, cap] + fins, f"motor_{k}"), suct, disc]
        parts[f"rotor{k}"] = [shaft, cpl]
        # stripe on the coupling (shows the rotation) and its blur copies
        st = L.box(f"stripe_{k}", (x + 0.36, -0.0, 3.6), (0.14, 0.86, 0.32), M["stripe"])
        spn = Spinner(f"spin_{k}", (x, 0, 3.6), (0, 0, 1), st, M)
        sp.append(spn)
        parts[f"stripe{k}"] = spn.objs()
        # speed dial on a post in front
        post = L.cyl(f"dial_post_{k}", (x - 1.2, -2.2, 0.0), (x - 1.2, -2.2, 1.5), 0.05, M["dark"], n=12)
        box_ = L.box(f"dial_box_{k}", (x - 1.2, -2.2, 1.75), (0.5, 0.12, 0.5), M["dark"])
        face = dial_face(f"pump_dial_{k}", {"kind": "rpm", "max": 1000, "label": "RPM"}, (x - 1.2, -2.262, 1.75), 0.22)
        nd = needle(f"pump_needle_{k}", (x - 1.2, -2.27, 1.75), 0.19, M["dark"])
        parts[f"dial{k}"] = [post, box_, face, nd]
        dials.append(nd)
        anchors[f"pump{k}"] = (x, -1.3, 5.5)
    # headers: suction (behind, low) and pressure (high)
    hdr = L.cyl("suction_header", (-16, 4.0, 1.4), (16, 4.0, 1.4), 0.8, M["pipe"], n=48)
    phdr = L.cyl("pressure_header", (-16, 3.4, 8.8), (16, 3.4, 8.8), 0.6, M["pipe"], n=48)
    sups = [L.box(f"hdr_sup_{x}", (x, 4.0, 0.3), (0.6, 1.0, 0.6), M["dark"]) for x in (-15, -9, -3, 3, 9, 15)]
    hang = [L.cyl(f"hanger_{x}", (x, 3.4, 9.4), (x, 3.4, 11.0), 0.06, M["dark"], n=10) for x in (-15, -9, -3, 3, 9, 15)]
    parts["headers"] = [hdr, phdr] + sups + hang
    anchors.update({"turbine_fed": (8.0, -1.3, 7.8), "header": (-6.0, 3.0, 2.5), "pumps": (0.0, -1.3, 7.8)})
    if inlet:
        # cut-open window of the suction header (front half removed over 6 m) with water just below boiling
        hdr.hide_render = True
        win = L.lathe("suction_cut", [(0.72, -16.0), (0.8, -16.0), (0.8, 16.0), (0.72, 16.0), (0.72, -16.0)], [M["pipe"], M["steel_cut"]],
                      axis="X", a0=-90.0, a1=90.0, n=64, cap=True, center=(0, 4.0, 1.4))
        back = L.lathe("suction_back", [(0.72, -16.0), (0.8, -16.0), (0.8, 16.0), (0.72, 16.0), (0.72, -16.0)], [M["pipe"], M["steel_cut"]],
                       axis="X", a0=-90.0, a1=90.0, n=64, cap=True, center=(0, 4.0, 1.4))
        win.hide_render = True
        wt = L.lathe("inlet_water", [(0.0, -16.0), (0.715, -16.0), (0.715, 16.0), (0.0, 16.0), (0.0, -16.0)], [M["water"], M["water"]],
                     axis="X", a0=-90.0, a1=90.0, n=48, cap=True, center=(0, 4.0, 1.4))
        # the cut: we keep the back half (y > 4) only; the water fills the bore; the shimmer is in the water's normal
        parts["headers"] = [back, phdr] + sups + hang
        parts["inlet_water"] = [wt]
        m = M["water"]
        nt = m.node_tree
        gl = next(n for n in nt.nodes if n.type == "BSDF_GLOSSY")
        tv = L._value(nt, "t", 0.0, -900, -600)
        vec = L._coords(nt, (2.0, 2.0, 2.0), x=-1100)
        add = L._node(nt, "ShaderNodeVectorMath", -700, -500, operation="ADD")
        cz = L._node(nt, "ShaderNodeCombineXYZ", -850, -650)
        nt.links.new(L._math(nt, "MULTIPLY", tv, 0.8, -900, -700), cz.inputs["Z"])
        nt.links.new(vec, add.inputs[0])
        nt.links.new(cz.outputs[0], add.inputs[1])
        nz = L._noise(nt, add.outputs[0], 6.0, 3.0, 0.5, x=-550, y=-500)
        nt.links.new(L._bump(nt, nz.outputs["Fac"], 0.35, 0.02, x=-300, y=-500), gl.inputs["Normal"])
        NB = 260
        bmat = L.simple("micro_bubble", "#f2f8ff", 0.0, 0.05, Alpha=0.8)
        L._blend(bmat)
        bob, bbase = L.particle_mesh("subcooled_bubbles", NB, bmat, 0.012, "ico")
        rb = np.random.default_rng(2)
        bx = rb.uniform(-15, 15, NB)
        ba = rb.uniform(-math.pi * 0.45, math.pi * 0.45, NB)
        bph = rb.uniform(0, 1, NB)
        bper = rb.uniform(0.25, 0.6, NB)
        parts["bubbles"] = [bob]
        free["bubbles"] = "tiny vapour bubbles forming on the hot wall and collapsing in the cooler water"
        embed["bubbles"] = "in the water"
        anchors["inlet"] = (-4.0, 3.3, 1.9)

        def _bub(s, t):
            L.set_value(m, "t", t)
            ph = (bph + t / bper) % 1.0
            life = np.sin(np.pi * ph)                     # grows, then collapses back into the water (subcooled)
            r_ = 0.69 - 0.05 * ph
            pos = np.stack([bx + 0.4 * ph, 4.0 + r_ * np.cos(ba + np.pi), 1.4 + r_ * np.sin(ba)], 1)
            pos[:, 1] = 4.0 + np.abs(r_ * np.cos(ba))   # on the back half of the wall (the half we see)
            L.set_particles(bob, bbase, pos, life * 0.9)
        anim.append(_bub)
        embed["inlet_water"] = "water fills the header"
        free["inlet_water"] = "inside the header"
    w0 = 1000 * 2 * math.pi / 60

    def _anim(s, t):
        sl = T["slow"](s)
        for k, spn in enumerate(sp):
            if XS[k] > 0:
                # coast-down: keyed fraction of speed lost; the angle integrates the speed (continuous across shots)
                w = w0 * (1 - 0.55 * sl)
                ang = (w0 * t - 0.55 * w0 * sl * t * 0.5) % (2 * math.pi)
            else:
                w = w0
                ang = (w0 * t + k) % (2 * math.pi)
            spn.set(ang + k, w)
            frac = w / w0
            dials[k].rotation_euler = (0.0, math.radians(-135 + 270 * frac * 1.0), 0.0)
    anim.append(_anim)
    for k in list(parts):
        if k.startswith("rotor") or k.startswith("stripe"):
            embed[k] = "the rotor turns inside the pump and its coupling"
    embed.update({k: "pump assembly: casing, stool and motor bolted together; pipes welded on" for k in parts if k.startswith("pump")})
    embed.update({"headers": "headers welded to the pump nozzles; supports and hangers carry them", "floor": "floor", "walls": "walls on the floor",
                  "lamps": "on the ceiling"})
    embed.update({k: "dial on its post" for k in parts if k.startswith("dial")})
    free["lamps"] = "fixed to the ceiling slab (not modelled)"
    free["headers"] = "the pressure header hangs from the ceiling slab on its hangers"
    return L.finish(parts, anchors, {}, anim, after=[lambda: _env_hall(1.0, (0, 0, 4), 22)], free=free, ground=["floor"], floor_z=None,
                    embed_ok=embed, self_group={k: "one machine" for k in parts}, clip=(0.05, 300.0))


# ================================================================ turbine
def _turbine(M, T, cut=True, **_):
    parts, anchors, free, embed, anim = {}, {}, {}, {}, []
    deck = L.box("turbine_deck", (2, 0, -0.6), (52, 18, 1.2), M["concrete"])
    parts["deck"] = [deck]
    AX = 1.9
    bodies = []
    hp = L.cyl("hp_cylinder", (-18, 0, AX), (-11, 0, AX), 1.7, M["turbine"], n=64)
    hpf = L.box("hp_flange", (-14.5, 0, AX), (7.2, 3.7, 0.18), M["turbine"])
    bodies += [hp, hpf]
    for q, x0 in enumerate((-9.0, -3.2, 2.6, 8.4)):
        lp = L.box(f"lp_{q}", (x0 + 2.5, 0, AX - 0.4), (5.0, 7.0, 3.4), M["turbine"])
        hood = L.lathe(f"lp_hood_{q}", [(0.0, -2.5), (3.4, -2.5), (3.4, 2.5), (0.0, 2.5)], [M["turbine"]], axis="X", a0=0, a1=180, n=48,
                       center=(x0 + 2.5, 0, AX + 1.3))
        hood.data.transform(Matrix.Translation((x0 + 2.5, 0, AX + 1.3)) @ Matrix.Scale(0.55, 4, Vector((0, 0, 1))) @ Matrix.Translation((-(x0 + 2.5), 0, -(AX + 1.3))))
        bodies += [lp, hood]
    for sy in (-1, 1):
        bodies.append(L.tube_path(f"crossover_{sy}", [(-12.0, sy * 1.0, AX + 1.5), (-12.0, sy * 1.0, AX + 3.6), (-6.5, sy * 1.0, AX + 3.6),
                                                     (11.0, sy * 1.0, AX + 3.6), (11.0, sy * 1.0, AX + 2.6)], 0.55, M["turbine"], n=32))
        for x in (-6.5, -0.7, 5.1, 10.9):
            bodies.append(L.cyl(f"xdrop_{sy}_{x}", (x, sy * 1.0, AX + 3.6), (x, sy * 1.0, AX + 2.1), 0.5, M["turbine"], n=32))
    for q, x0 in enumerate((-9.0, -3.2, 2.6, 8.4)):
        bodies.append(L.box(f"lp_joint_{q}", (x0 + 2.5, 0, AX + 1.32), (5.1, 7.1, 0.12), M["dark"]))
    gen = L.cyl("generator", (15.0, 0, AX), (24.0, 0, AX), 2.1, M["gen"], n=64)
    genb = L.box("generator_base", (19.5, 0, 0.0), (9.0, 4.4, 0.2), M["gen"])
    exc = L.cyl("exciter", (25.2, 0, AX), (27.4, 0, AX), 1.0, M["gen"], n=48)
    bodies += [gen, genb, exc]
    peds = [L.box(f"bearing_{x}", (x, 0, 0.8), (1.0, 2.2, 1.6), M["dark"]) for x in (-19.0, -10.0, 14.2, 24.6)]
    parts["turbine"] = [L.join(bodies, "turbine_generator")] + peds
    # exposed shaft + couplings with stripes at the bearings
    sp = []
    shafts = []
    for q, x in enumerate((-10.0, 14.2, 24.6)):
        sh = L.cyl(f"tshaft_{q}", (x - 0.8, 0, AX), (x + 0.8, 0, AX), 0.32, M["steel"], n=32)
        cp = L.cyl(f"tcoupling_{q}", (x - 0.15, 0, AX), (x + 0.15, 0, AX), 0.62, M["steel"], n=40)
        shafts += [sh, cp]
        st = L.box(f"tstripe_{q}", (x, -0.58, AX), (0.32, 0.12, 0.2), M["stripe"])
        spn = Spinner(f"tspin_{q}", (x, 0, AX), (1, 0, 0), st, M)
        sp.append(spn)
        parts[f"tstripe{q}"] = spn.objs()
    parts["shaft"] = shafts
    # stop valves and the main steam pipe (in front, -Y), steam flowing in a cut-open section
    vx = [-22.0, -16.5]
    valves = []
    plugs = []
    for q, x in enumerate(vx):
        body = L.lathe(f"valve_body_{q}", [(0.0, 0.0), (0.75, 0.0), (0.85, 0.6), (0.85, 1.9), (0.55, 2.3), (0.0, 2.3)], [M["valve"], M["steel_cut"]],
                       a0=0.0 if cut else 0.0, a1=180.0 if cut else 360.0, n=48, cap=cut, center=(x, -6.0, 0.0))
        act = L.cyl(f"actuator_{q}", (x, -6.0, 2.3), (x, -6.0, 3.8), 0.42, M["valve"], n=32)
        yoke = L.cyl(f"yoke_{q}", (x, -6.0, 3.8), (x, -6.0, 4.1), 0.55, M["dark"], n=32)
        stem = L.cyl(f"stem_{q}", (x, -6.0, 0.9), (x, -6.0, 3.9), 0.07, M["steel"], n=16)
        plug = L.lathe(f"plug_{q}", [(0.0, 0.0), (0.42, 0.0), (0.46, 0.18), (0.42, 0.5), (0.0, 0.5)], [M["steel"], M["steel_cut"]],
                       a0=0.0, a1=180.0 if cut else 360.0, n=40, cap=cut, center=(x, -6.0, 0.0))
        seat = L.lathe(f"seat_{q}", [(0.48, 0.55), (0.7, 0.55), (0.7, 0.75), (0.48, 0.75)], [M["steel"], M["steel_cut"]], a0=0.0, a1=180.0 if cut else 360.0,
                       n=40, cap=cut, center=(x, -6.0, 0.0))
        valves += [body, act, yoke, seat]
        plugs.append((plug, stem))
        parts[f"valve{q}"] = [body, act, yoke, seat]
        parts[f"plug{q}"] = [plug, stem]
        anchors[f"valve{q}"] = (x, -6.8, 2.0)
    pipe_in = L.tube_path("main_steam_in", [(-30.0, -6.0, 1.3), (-22.85, -6.0, 1.3)], 0.6, M["insul"], n=32)
    pipe_mid = L.tube_path("steam_to_hp", [(-21.15, -6.0, 1.3), (-17.35, -6.0, 1.3)], 0.6, M["insul"], n=32)
    pipe_out = L.tube_path("steam_to_turbine", [(-15.65, -6.0, 1.3), (-14.5, -6.0, 1.3), (-14.5, -1.9, 1.3), (-14.5, -1.6, AX)], 0.55, M["insul"], n=32)
    psup = [L.box(f"pipe_sup_{x}", (x, -6.0, 0.35), (0.5, 0.6, 0.7), M["dark"]) for x in (-28.0, -25.0)]
    parts["steam_pipe"] = [pipe_in, pipe_mid, pipe_out] + psup
    # steam inside the cut valve: puffs drifting through the open seat
    steam_m = L.puff_mat("valve_steam", "#eef1f2", 0.35, "#ffffff", 0.0)
    NS = 120
    sob = L.sprite_mesh("valve_steam", NS, steam_m)
    rs = np.random.default_rng(3)
    s_ph = rs.uniform(0, 1, NS)
    s_v = rs.choice(vx, NS)
    s_r = rs.uniform(0, 0.4, NS)
    parts["steam"] = [sob]
    free["steam"] = "steam inside the valve (gas)"
    embed["steam"] = "gas inside the valve"
    # rpm dial on a stand in front
    post = L.cyl("tdial_post", (-6.0, -6.5, 0.0), (-6.0, -6.5, 1.8), 0.06, M["dark"], n=12)
    dbox = L.box("tdial_box", (-6.0, -6.5, 2.15), (0.9, 0.16, 0.9), M["dark"])
    face = dial_face("turbine_dial", {"kind": "rpm", "max": 3000, "label": "RPM"}, (-6.0, -6.585, 2.15), 0.4)
    nd = needle("turbine_needle", (-6.0, -6.595, 2.15), 0.34, M["dark"])
    parts["dial"] = [post, dbox, face, nd]
    anchors.update({"turbine": (2.0, -3.5, 4.2), "generator": (19.5, -2.2, 4.0), "dial": (-6.0, -6.6, 2.7), "valve": (-22.0, -6.9, 2.6)})
    w0 = 3000 * 2 * math.pi / 60

    def _anim(s, t):
        v = T["valve"](s)
        for plug, stem in plugs:
            dz = 0.05 + 0.5 * (1 - v)                     # the plug sits on its seat when shut
            plug.matrix_world = Matrix.Translation((0, 0, dz + 0.0))
            stem.matrix_world = Matrix.Translation((0, 0, dz - 0.05))
        c = T["coast"](s)
        w = w0 * (1 - c)
        ang = (w0 * t * (1 - 0.5 * c)) % (2 * math.pi)
        for q, spn in enumerate(sp):
            spn.set(ang + q, w)
        nd.rotation_euler = (0.0, math.radians(-135 + 270 * (w / w0)), 0.0)
        L.set_value(steam_m, "emit", 0.0)
    anim.append(_anim)

    def _pc(s, t):
        v = T["valve"](s)
        flow = max(0.0, 1.0 - v)
        ph = (s_ph + t * 0.9 * (0.2 + flow)) % 1.0
        x = s_v - 0.75 + 1.5 * ph
        z = 0.65 + 0.6 * np.sin(np.pi * ph) * 0.4
        pos = np.stack([x, -6.0 + 0.05 + s_r * 0.5, z + s_r], 1)
        L.set_sprites(sob, pos, 0.35 + 0.3 * s_r, flow * np.sin(np.pi * ph) * 0.9, spin=s_ph * 6.3)
    embed.update({"deck": "concrete", "turbine": "casings bolted to the deck", "shaft": "shaft runs in its bearings",
                  "steam_pipe": "welded to the valves and the turbine inlet", "dial": "dial on its post"})
    for k in parts:
        if k.startswith("valve") or k.startswith("plug") or k.startswith("tstripe"):
            embed[k] = "valve body, seat, plug and stem fit inside each other" if not k.startswith("tstripe") else "paint stripe on the coupling"
    return L.finish(parts, anchors, {}, anim, post_camera=[_pc], after=[lambda: _env_hall(1.0, (0, -2, 2), 30)], free=free, ground=["deck"],
                    floor_z=None, embed_ok=embed, self_group={k: "one machine" for k in parts}, clip=(0.05, 400.0))


# ================================================================ diesels
def _diesel(M, T, **_):
    parts, anchors, free, embed, anim = {}, {}, {}, {}, []
    _room(M, -12, 12, -5, 5, 9, parts)
    sp = []
    smokes = []
    for q, x in enumerate((-7.5, 0.0, 7.5)):
        blk = L.box(f"engine_{q}", (x - 1.2, 0, 1.3), (6.0, 2.0, 2.2), M["diesel"])
        base = L.box(f"skid_{q}", (x, 0, 0.2), (9.0, 2.6, 0.4), M["dark"])
        heads = [L.box(f"head_{q}_{c}", (x - 3.6 + c * 0.7, 0, 2.6), (0.55, 1.2, 0.4), M["diesel"]) for c in range(8)]
        rock = L.box(f"rocker_{q}", (x - 1.2, 0, 2.95), (5.6, 0.8, 0.3), M["steel"])
        turbo = L.cyl(f"turbo_{q}", (x - 4.4, 0, 2.6), (x - 4.4, 0, 3.4), 0.45, M["steel"], n=32)
        exh = L.tube_path(f"exhaust_{q}", [(x - 4.4, 0, 3.4), (x - 4.4, 0, 5.0), (x - 4.4, 2.5, 6.0), (x - 4.4, 2.5, 9.3)], 0.3, M["dark"], n=24)
        gen = L.cyl(f"dgen_{q}", (x + 2.5, 0, 1.6), (x + 4.4, 0, 1.6), 1.25, M["gen"], n=48)
        gfeet = L.box(f"dgen_feet_{q}", (x + 3.45, 0, 0.55), (1.9, 2.0, 0.3), M["dark"])
        fly = L.cyl(f"flywheel_{q}", (x + 1.9, 0, 1.6), (x + 2.3, 0, 1.6), 1.15, M["steel"], n=64)
        crank = L.cyl(f"crank_{q}", (x + 1.75, 0, 1.6), (x + 2.55, 0, 1.6), 0.18, M["steel"], n=24)     # carries the flywheel
        parts[f"diesel{q}"] = [L.join([blk, base] + heads + [rock, turbo, gfeet, crank], f"diesel_{q}"), exh, gen]
        parts[f"flywheel{q}"] = [fly]
        st = L.box(f"fstripe_{q}", (x + 2.1, -0.0, 2.5), (0.42, 0.3, 0.45), M["stripe"])
        spn = Spinner(f"fspin_{q}", (x + 2.1, 0, 1.6), (1, 0, 0), st, M)
        sp.append(spn)
        parts[f"fstripe{q}"] = spn.objs()
        smokes.append((x - 4.4, 2.5, 9.3))
        anchors[f"diesel{q}"] = (x - 1.2, -1.2, 3.4)
    # the one-minute dial on the back wall
    face = dial_face("minute_dial", {"kind": "minute"}, (0.0, 4.9, 6.0), 1.1)
    bez = L.cyl("minute_bezel", (0.0, 5.0, 6.0), (0.0, 4.93, 6.0), 1.2, M["dark"], n=64)
    hand = L.box("minute_hand", (0, 0, 0.45), (0.06, 0.01, 1.0), M["wheel"])
    hand.data.transform(Matrix.Identity(4))
    hand.location = (0.0, 4.88, 6.0)
    parts["dial"] = [bez, face, hand]
    anchors["dial"] = (0.0, 4.6, 7.4)
    # exhaust smoke above the roof line (outside, seen through the high windows? kept inside: puffs at the stack mouths)
    sm = L.puff_mat("diesel_smoke", "#4a4846", 0.55, "#000000", 0.0)
    NS = 90
    sob = L.sprite_mesh("diesel_smoke", NS, sm)
    rs = np.random.default_rng(4)
    s_ph, s_k, s_j = rs.uniform(0, 1, NS), rs.integers(0, 3, NS), rs.normal(0, 1, (NS, 3))
    parts["smoke"] = [sob]
    free["smoke"] = "exhaust smoke (gas)"
    embed["smoke"] = "gas"
    w_run = 500 * 2 * math.pi / 60

    def _anim(s, t):
        st = T["start"](s)
        w = w_run * st
        ang = (w_run * st * t * 0.5) % (2 * math.pi)
        for q, spn in enumerate(sp):
            spn.set(ang + q * 1.3, w)
        d = T["dial"](s)
        hand.rotation_euler = (0.0, math.radians(360.0 * d / 60.0), 0.0)

    def _pc(s, t):
        st = T["start"](s)
        ph = (s_ph + t * 0.4) % 1.0
        base = np.array([smokes[k] for k in s_k])
        pos = base + np.stack([s_j[:, 0] * 0.3 * ph, s_j[:, 1] * 0.3 * ph - 0.6, 0.1 + 1.2 * ph], 1)
        # first puffs are thick (cold start), then the exhaust clears
        fade = (st > 0.05) * np.sin(np.pi * ph) * (0.9 - 0.6 * st)
        L.set_sprites(sob, pos, 0.4 + 1.0 * ph, fade, spin=s_ph * 6)
    anim.append(_anim)
    embed.update({k: "engine, generator and skid bolted together" for k in parts if k.startswith("diesel") or k.startswith("flywheel")})
    embed.update({k: "paint stripe on the flywheel" for k in parts if k.startswith("fstripe")})
    embed.update({"dial": "dial on the wall", "floor": "floor", "walls": "walls", "lamps": "ceiling"})
    free["lamps"] = "fixed to the ceiling slab (not modelled)"
    free["dial"] = "screwed to the wall"
    return L.finish(parts, anchors, {}, anim, post_camera=[_pc], after=[lambda: _env_hall(1.0, (0, 0, 3), 18)], free=free, ground=["floor"],
                    floor_z=None, embed_ok=embed, self_group={k: "one machine" for k in parts}, clip=(0.05, 200.0))


# ================================================================ emergency core cooling valve
def _eccs(M, T, cut=True, **_):
    parts, anchors, free, embed, anim = {}, {}, {}, {}, []
    _room(M, -6, 6, -3, 3, 5, parts, lamps=True)
    Z = 1.3
    a0, a1 = (-90.0, 90.0) if cut else (0.0, 360.0)
    pipe_l = L.lathe("eccs_pipe_l", [(0.26, -6.0), (0.3, -6.0), (0.3, -0.55), (0.26, -0.55), (0.26, -6.0)], [M["pipe"], M["steel_cut"]], axis="X",
                     a0=a0, a1=a1, n=48, cap=cut, center=(0, 0, Z))
    pipe_r = L.lathe("eccs_pipe_r", [(0.26, 0.55), (0.3, 0.55), (0.3, 6.0), (0.26, 6.0), (0.26, 0.55)], [M["pipe"], M["steel_cut"]], axis="X",
                     a0=a0, a1=a1, n=48, cap=cut, center=(0, 0, Z))
    body = L.lathe("eccs_body", [(0.26, -0.55), (0.42, -0.55), (0.42, 0.55), (0.26, 0.55), (0.26, -0.55)], [M["valve"], M["steel_cut"]], axis="X",
                   a0=a0, a1=a1, n=48, cap=cut, center=(0, 0, Z))
    bonnet = L.box("eccs_bonnet", (0, 0.0, Z + 0.75), (0.36, 0.36 if not cut else 0.18, 0.9), M["valve"])
    if cut:
        bonnet.location = (0, 0.09, 0)
    yoke = [L.box(f"yoke_{sx}", (sx * 0.14, 0, Z + 1.55), (0.06, 0.12, 0.7), M["dark"]) for sx in (-1, 1)]
    ytop = L.box("yoke_top", (0, 0, Z + 1.92), (0.36, 0.16, 0.06), M["dark"])
    stem = L.cyl("eccs_stem", (0, 0, Z), (0, 0, Z + 2.1), 0.03, M["steel"], n=16)
    gate = L.box("eccs_gate", (0, 0.0 if not cut else 0.06, Z), (0.06, 0.52 if not cut else 0.26, 0.56), M["steel"])
    wheel = L.tube_path("handwheel", [(0.36 * math.cos(a), 0.36 * math.sin(a), 0.0) for a in np.linspace(0, 2 * math.pi, 49)], 0.025, M["wheel"], n=10)
    spokes = [L.cyl(f"spoke_{q}", (0, 0, 0), (0.36 * math.cos(a), 0.36 * math.sin(a), 0), 0.015, M["wheel"], n=8) for q, a in enumerate((0, 2.09, 4.19))]
    hub = L.cyl("hub", (0, 0, -0.03), (0, 0, 0.03), 0.05, M["wheel"], n=16)
    wh = L.join([wheel, hub] + spokes, "handwheel")
    sup = [L.box(f"eccs_sup_{x}", (x, 0, (Z - 0.3) / 2), (0.3, 0.4, Z - 0.3), M["dark"]) for x in (-4.0, 4.0)]
    parts["pipe"] = [pipe_l, pipe_r, body] + sup
    parts["bonnet"] = [bonnet] + yoke + [ytop]
    parts["gate"] = [gate, stem]
    parts["wheel"] = [wh]
    water = L.lathe("eccs_water", [(0.0, -6.0), (0.255, -6.0), (0.255, 6.0), (0.0, 6.0)], [M["water"]], axis="X", a0=a0, a1=a1, n=40,
                    cap=cut, center=(0, 0, Z))
    parts["water"] = [water]
    NP = 140
    pm = L.simple("flow_specks", "#e6f3ff", 0.0, 0.2, Alpha=0.6, Emission_Color=L.hexlin("#bfe0ff"), Emission_Strength=0.4)
    L._blend(pm)
    pob, pbase = L.particle_mesh("flow_specks", NP, pm, 0.008, "ico")
    rp = np.random.default_rng(5)
    p_ph, p_r, p_a = rp.uniform(0, 1, NP), np.sqrt(rp.uniform(0, 1, NP)) * 0.22, rp.uniform(math.pi / 2, 1.5 * math.pi, NP)
    parts["flow"] = [pob]
    anchors.update({"valve": (0.0, -0.45, Z + 0.9), "wheel": (0.0, -0.4, Z + 2.2), "pipe": (-3.0, -0.35, Z + 0.4)})

    def _anim(s, t):
        sh = T["shut"](s)
        drop = 0.56 * sh
        gate.matrix_world = Matrix.Translation((0, 0, 0.56 - drop))
        stem.matrix_world = Matrix.Translation((0, 0, 0.56 - drop))
        wh.matrix_world = Matrix.Translation((0, 0, Z + 2.1 + 0.56 - drop)) @ Matrix.Rotation(sh * 2 * math.pi * 6, 4, "Z")
        flow = max(0.0, 1.0 - sh) ** 1.5
        x = -6.0 + ((p_ph + t * 0.35 * flow) % 1.0) * 12.0 if flow > 0 else -6.0 + p_ph * 12.0
        x = np.where((np.abs(x) < 0.08) & (sh > 0.98), np.sign(x) * 0.1, x)
        pos = np.stack([x, p_r * np.cos(p_a), Z + p_r * np.sin(p_a)], 1)
        L.set_particles(pob, pbase, pos, np.full(NP, 1.0))
    anim.append(_anim)
    free.update({"flow": "specks carried by the water", "water": "inside the pipe", "lamps": "fixed to the ceiling slab (not modelled)"})
    embed.update({"pipe": "pipe flanged to the valve body; supports under it", "bonnet": "bolted on the valve body", "gate": "gate slides in the body",
                  "wheel": "handwheel on the stem", "water": "inside the pipe", "flow": "in the water", "floor": "floor", "walls": "walls",
                  "lamps": "ceiling"})
    return L.finish(parts, anchors, {}, anim, after=[lambda: _env_hall(0.5, (0, 0, 1.3), 8)], free=free, ground=["floor"], floor_z=None,
                    embed_ok=embed, self_group={k: "one assembly" for k in parts}, clip=(0.02, 100.0))
