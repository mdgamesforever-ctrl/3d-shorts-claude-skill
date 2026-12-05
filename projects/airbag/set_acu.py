"""The airbag control unit (lid off) and the crash sensor inside it.

view="board": 1 unit = 1 cm.  Die-cast aluminium base, green circuit board with the processor (QFP), the MEMS
              accelerometer (small LGA package), two firing driver chips, the energy-reserve capacitor (keeps the unit
              alive if the battery is torn off in the crash), passives and the yellow airbag connector.  On "a computer
              sends a signal" a pulse runs sensor -> processor -> driver -> connector along the copper traces.
view="mems":  1 unit = 0.1 mm.  The sensor's silicon die: a perforated proof mass hung on folded springs, its comb
              fingers interleaved with fixed fingers (the gaps are what the chip measures).  When the car stops the
              mass keeps going and swings forward against its springs (shown exaggerated: the real motion is ~1 um).
Car forward = +X in both.
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import lib as Lb
from story import ramp, sm, lin

VIEWS = {
    "board": (-3.6, 3.6, -2.9, 2.9, -0.4, 1.9),
    "sensor": (-2.4, 0.6, -2.2, 0.2, -0.2, 0.8),
    "mems": (-3.3, 3.3, -3.3, 3.3, -0.3, 0.6),
}


def M():
    return {
        "al": Lb.mat_metal("acu_cast", "#b4b8bb", 0.42, 0.12, 30.0),
        "pcb": Lb.base_mat("soldermask", "#0f5a2a", 0.0, 0.32, spec=0.55, coat=0.6, coat_rough=0.12)[0],
        "copper": Lb.mat_metal("gold_pad", "#d9b46a", 0.22, 0.03, 300.0),
        "chip": Lb.mat_plastic("epoxy", "#141516", 0.55, 0.4, 260.0),
        "pins": Lb.mat_metal("pins_tin", "#c9ccce", 0.2, 0.03, 200.0),
        "cap_sleeve": Lb.mat_plastic("cap_sleeve", "#1f2a4a", 0.35, 0.5),
        "cap_top": Lb.mat_metal("cap_top", "#c5c9cc", 0.25, 0.04, 100.0),
        "ceramic": Lb.mat_plastic("ceramic", "#3a3b3c", 0.5),
        "smd": Lb.mat_plastic("smd", "#2b2723", 0.5),
        "smd_end": Lb.mat_metal("smd_end", "#cfd2d4", 0.25),
        "connector": Lb.mat_plastic("conn_y", "#e8b81e", 0.42),
        "signal": Lb.mat_emit("signal_b", "#c36bff", 30.0),
        "si": Lb.base_mat("silicon", "#8d939c", 0.85, 0.22, spec=0.6)[0],
        "si_dark": Lb.base_mat("silicon_sub", "#4a4f57", 0.7, 0.35, spec=0.5)[0],
        "gold": Lb.mat_metal("bondpad", "#d9b46a", 0.2, 0.02, 300.0),
    }


def _poly_path(points, n=6):
    P = [np.array(p, float) for p in points]
    out = []
    for a, b in zip(P, P[1:]):
        for k in range(n):
            out.append(a + (b - a) * k / n)
    out.append(P[-1])
    return np.array(out)


def board(st, Mt):
    parts = {}

    def add(nm, ob):
        parts.setdefault(nm, []).append(ob)
        return ob

    # die-cast base with mounting ears
    bm = bmesh.new()
    Lb.box_bm(bm, (-3.5, -2.7, -0.45), (3.5, 2.7, -0.3))
    for sx in (-1, 1):
        Lb.box_bm(bm, (sx * 3.5 - (0.0 if sx > 0 else 0.0) - (0 if sx > 0 else 0), -2.7, -0.3), (sx * 3.25, 2.7, 0.55))
    for sy in (-1, 1):
        Lb.box_bm(bm, (-3.25, sy * 2.7, -0.3), (3.25, sy * 2.45, 0.55))
    for sx in (-1, 1):
        for sy in (-1, 1):
            Lb.cyl_bm(bm, Vector((sx * 3.75, sy * 2.2, -0.45)), Vector((sx * 3.75, sy * 2.2, -0.3)), 0.38, 24)
    add("housing", Lb.bm_to_obj(bm, "base", [Mt["al"]], False))
    # board
    bm = bmesh.new()
    Lb.box_bm(bm, (-3.2, -2.4, -0.08), (3.2, 2.4, 0.08))
    add("board", Lb.bm_to_obj(bm, "pcb", [Mt["pcb"]], False))
    # processor (QFP 1.6 x 1.6) with gull-wing pins
    bm = bmesh.new()
    Lb.box_bm(bm, (-0.8, -0.8, 0.1), (0.8, 0.8, 0.27))
    mcu = add("computer", Lb.bm_to_obj(bm, "mcu", [Mt["chip"]], False))
    bm = bmesh.new()
    for k in range(16):
        o = -0.7 + 1.4 * k / 15
        for sgn in (-1, 1):
            Lb.box_bm(bm, (sgn * 0.8, o - 0.025, 0.09), (sgn * 0.98, o + 0.025, 0.13))
            Lb.box_bm(bm, (o - 0.025, sgn * 0.8, 0.09), (o + 0.025, sgn * 0.98, 0.13))
    add("computer", Lb.bm_to_obj(bm, "mcu_pins", [Mt["pins"]], False))
    # MEMS accelerometer (LGA 0.5 x 0.5) on its own pads, near the board centre-left
    sx, sy = -1.8, -1.2
    bm = bmesh.new()
    Lb.box_bm(bm, (sx - 0.25, sy - 0.25, 0.08), (sx + 0.25, sy + 0.25, 0.22))
    sensor = add("sensor", Lb.bm_to_obj(bm, "accel", [Mt["ceramic"]], False))
    sensor["glow"] = 0.0
    # firing drivers (SOIC)
    drivers = []
    for k, (dx, dy) in enumerate(((1.7, 0.9), (1.7, -0.6))):
        bm = bmesh.new()
        Lb.box_bm(bm, (dx - 0.45, dy - 0.25, 0.1), (dx + 0.45, dy + 0.25, 0.22))
        drivers.append(add("driver", Lb.bm_to_obj(bm, "driver%d" % k, [Mt["chip"]], False)))
        bm = bmesh.new()
        for j in range(8):
            px = dx - 0.38 + 0.76 * j / 7
            for sgn in (-1, 1):
                Lb.box_bm(bm, (px - 0.025, dy + sgn * 0.25, 0.09), (px + 0.025, dy + sgn * 0.36, 0.12))
        add("driver", Lb.bm_to_obj(bm, "driver_pins%d" % k, [Mt["pins"]], False))
    # energy reserve capacitor (electrolytic can) lying near the edge
    bm = bmesh.new()
    Lb.cyl_bm(bm, Vector((-2.2, 1.4, 0.65)), Vector((-0.6, 1.4, 0.65)), 0.55, 40)
    add("capacitor", Lb.bm_to_obj(bm, "ecap", [Mt["cap_sleeve"]], True))
    bm = bmesh.new()
    Lb.cyl_bm(bm, Vector((-2.23, 1.4, 0.65)), Vector((-2.19, 1.4, 0.65)), 0.5, 40)
    add("capacitor", Lb.bm_to_obj(bm, "ecap_top", [Mt["cap_top"]], True))
    # passives
    rng = np.random.default_rng(3)
    bm = bmesh.new()
    bm2 = bmesh.new()
    for k in range(60):
        x, y = rng.uniform(-3.0, 3.0), rng.uniform(-2.2, 2.2)
        if abs(x) < 1.1 and abs(y) < 1.1 or (x < -0.4 and y > 0.7) or (x > 1.0 and abs(y) < 1.4) or (abs(x - sx) < 0.5 and abs(y - sy) < 0.5) or x > 2.4:
            continue
        rot = rng.integers(0, 2)
        w, h = (0.2, 0.1) if rot else (0.1, 0.2)
        Lb.box_bm(bm, (x - w / 2 + 0.03 * (1 - rot) * 0, y - h / 2, 0.08), (x + w / 2, y + h / 2, 0.15))
    add("board", Lb.bm_to_obj(bm, "passives", [Mt["smd"]], False))
    bm2.free()
    # connector: yellow housing with pins, at the +X edge (toward the front of the car)
    bm = bmesh.new()
    Lb.box_bm(bm, (2.5, -1.9, 0.08), (3.4, 1.9, 0.95))
    con = add("connector", Lb.bm_to_obj(bm, "header", [Mt["connector"]], False))
    bm = bmesh.new()
    for j in range(10):
        yy = -1.6 + 3.2 * j / 9
        Lb.box_bm(bm, (2.3, yy - 0.04, 0.3), (2.55, yy + 0.04, 0.38))
    add("connector", Lb.bm_to_obj(bm, "header_pins", [Mt["pins"]], False))
    # traces: sensor -> processor -> driver -> connector (gold-finished copper, slightly raised)
    paths = {
        "a": [(sx + 0.25, sy, 0.085), (-1.2, sy, 0.085), (-1.0, -0.6, 0.085), (-0.8, -0.6, 0.085)],
        "b": [(0.8, 0.4, 0.085), (1.0, 0.4, 0.085), (1.25, 0.9, 0.085)],
        "c": [(2.15, 0.9, 0.085), (2.3, 0.9, 0.085), (2.3, 0.2, 0.085), (2.5, 0.2, 0.085)],
    }
    bm = bmesh.new()
    for pth in paths.values():
        for p, q in zip(pth, pth[1:]):
            p, q = Vector(p), Vector(q)
            d = (q - p)
            nrm = Vector((-d.y, d.x, 0)).normalized() * 0.03
            vs = [bm.verts.new(p - nrm), bm.verts.new(q - nrm), bm.verts.new(q + nrm), bm.verts.new(p + nrm)]
            bm.faces.new(vs)
    for k in range(40):
        y0 = -2.2 + 4.4 * k / 39
        if abs(y0) < 1.2:
            continue
        vs = [bm.verts.new(Vector(v)) for v in ((-3.0, y0 - 0.015, 0.082), (2.4, y0 - 0.015, 0.082), (2.4, y0 + 0.015, 0.082), (-3.0, y0 + 0.015, 0.082))]
        bm.faces.new(vs)
    add("traces", Lb.bm_to_obj(bm, "traces", [Mt["copper"]], False))
    route = np.concatenate([_poly_path(paths["a"], 10), _poly_path(paths["b"], 10)])
    route2 = _poly_path(paths["c"], 10)
    sig = []
    for k in range(6):
        bm = bmesh.new()
        Lb.sphere_bm(bm, Vector((0, 0, 0)), 0.06 * (1 - 0.13 * k), 12)
        o = Lb.bm_to_obj(bm, "pulse%d" % k, [Mt["signal"]], True)
        o.visible_shadow = False
        sig.append(add("signal", o))
    glow_m = Lb.mat_emit("mcu_glow", "#c36bff", 0.0)
    mcu.data.materials.append(glow_m)

    def animate(tau):
        u = st.pcb_u(tau)
        for k, o in enumerate(sig):
            uk = u - 0.05 * k
            if u < 0 or uk < 0 or (1.0 < uk < 1.0001):
                o.hide_render = True
                continue
            if uk <= 1.0:
                i = min(len(route) - 1, int(uk * (len(route) - 1)))
                o.location = tuple(route[i])
            else:
                i = min(len(route2) - 1, int(min(1.0, uk - 1.0) * (len(route2) - 1)))
                o.location = tuple(route2[i])
                if uk > 1.98:
                    o.hide_render = True
                    continue
            o.hide_render = False
        busy = ramp(u, 0.95, 1.0) * (1 - ramp(u, 1.05, 1.3)) if u >= 0 else 0.0

    anchors = {"sensor": (sx, sy, 0.24), "computer": (0.0, 0.0, 0.3), "connector": (2.9, 1.2, 0.98), "capacitor": (-1.4, 1.4, 1.2)}
    return parts, anchors, animate


def mems(st, Mt):
    """Comb-drive accelerometer die (unit = 0.1 mm)."""
    parts = {}

    def add(nm, ob):
        parts.setdefault(nm, []).append(ob)
        return ob

    T = 0.25                                         # structural layer thickness
    bm = bmesh.new()
    Lb.box_bm(bm, (-3.2, -3.2, -0.3), (3.2, 3.2, 0.0))
    add("die", Lb.bm_to_obj(bm, "substrate", [Mt["si_dark"]], False))
    # bond pads along one edge
    bm = bmesh.new()
    for k in range(6):
        y = -2.5 + 5.0 * k / 5
        Lb.box_bm(bm, (-3.05, y - 0.22, 0.0), (-2.6, y + 0.22, 0.04))
    add("die", Lb.bm_to_obj(bm, "pads", [Mt["gold"]], False))
    # proof mass: perforated plate (release holes)
    bm = bmesh.new()
    mx, my = 1.5, 1.1
    Lb.box_bm(bm, (-mx, -my, 0.06), (mx, my, 0.06 + T))
    mass = Lb.bm_to_obj(bm, "mass", [Mt["si"]], False)
    hc = bmesh.new()
    for i in range(13):
        for j in range(9):
            x = -mx + 0.2 + (2 * mx - 0.4) * i / 12
            y = -my + 0.2 + (2 * my - 0.4) * j / 8
            Lb.box_bm(hc, (x - 0.055, y - 0.055, 0.0), (x + 0.055, y + 0.055, 0.5))
    me = bpy.data.meshes.new("holes"); hc.to_mesh(me); hc.free()
    ho = bpy.data.objects.new("holes", me); bpy.context.scene.collection.objects.link(ho); ho.hide_render = True
    Lb.apply_bool(mass, ho)
    bpy.data.objects.remove(ho)
    moving = [add("mass", mass)]
    # moving comb fingers (attached to the mass, pointing +-Y) and fixed fingers anchored on the substrate
    bm = bmesh.new()
    bf = bmesh.new()
    for sgn in (-1, 1):
        for i in range(14):
            x = -mx + 0.1 + (2 * mx - 0.2) * i / 13
            Lb.box_bm(bm, (x - 0.035, sgn * my, 0.06), (x + 0.035, sgn * (my + 0.9), 0.06 + T))
            xf = x + (2 * mx - 0.2) / 26
            if i < 13:
                Lb.box_bm(bf, (xf - 0.035, sgn * (my + 0.15), 0.06), (xf + 0.035, sgn * (my + 1.2), 0.06 + T))
        Lb.box_bm(bf, (-mx - 0.1, sgn * (my + 1.2), 0.0), (mx + 0.1, sgn * (my + 1.45), 0.06 + T))
    moving.append(add("mass", Lb.bm_to_obj(bm, "fingers", [Mt["si"]], False)))
    add("fixed", Lb.bm_to_obj(bf, "fixed", [Mt["si"]], False))
    # folded springs at the +-X ends: meander beams from the mass to an anchor
    springs = []
    for sgn in (-1, 1):
        bm = bmesh.new()
        add("anchor", Lb.bm_to_obj(_box(Vector((sgn * 2.75, 0, 0.0)), (0.3, 0.6, 0.06 + T)), "anchor", [Mt["si"]], False))
        springs.append((sgn, add("springs", Lb.obj_from("spring%d" % sgn, [(0, 0, 0)] * 3, [(0, 1, 2)], [Mt["si"]], False))))

    def spring_mesh(sgn, dx):
        """Meander between the mass edge (x = sgn*mx + dx) and the anchor (x = sgn*2.6): 5 legs along Y."""
        x0, x1 = sgn * mx + dx, sgn * 2.6
        bm = bmesh.new()
        n = 5
        for k in range(n):
            x = x0 + (x1 - x0) * (k + 0.5) / n
            Lb.box_bm(bm, (x - 0.03, -0.55, 0.06), (x + 0.03, 0.55, 0.06 + T))
            xa = x0 + (x1 - x0) * k / n
            xb = x0 + (x1 - x0) * (k + 1) / n
            yy = 0.55 if k % 2 == 0 else -0.55
            Lb.box_bm(bm, (min(xa, xb), yy - 0.03, 0.06), (max(xa, xb), yy + 0.03, 0.06 + T))
        Lb.box_bm(bm, (min(x0, x0 + sgn * 0.05), -0.08, 0.06), (max(x0, x0 + sgn * 0.05), 0.08, 0.06 + T))
        return bm

    def animate(tau):
        dx = 0.32 * st.decel(tau)                     # forward (+X) against the springs
        for o in moving:
            o.location.x = dx
        for sgn, o in springs:
            bm = spring_mesh(sgn, dx)
            bm.to_mesh(o.data)
            bm.free()
            o.data.update()

    anchors = {"sensor": (0.0, -0.4, 0.4), "mass": (0.0, 0.0, 0.35), "springs": (2.2, 0.6, 0.35), "fingers": (-0.8, 1.7, 0.35)}
    return parts, anchors, animate


def _box(c, half):
    bm = bmesh.new()
    Lb.box_bm(bm, (c.x - half[0], c.y - half[1], c.z), (c.x + half[0], c.y + half[1], c.z + half[2]))
    return bm


def build(st, view="board", tau_offset=0.0, hide=(), **_):
    Mt = M()
    if view == "mems":
        parts, anchors, anim = mems(st, Mt)
    else:
        parts, anchors, anim = board(st, Mt)
    for nm in hide:
        for o in parts.get(nm, []):
            o.hide_render = True

    def animate(s, t):
        anim(t + tau_offset)

    h = {"parts": parts, "shell": [], "modules": [], "spin": {}, "anchors": anchors, "flows": {}, "notes": ""}
    h["animate"] = animate
    x0, x1, y0, y1, z0, z1 = VIEWS.get(view, VIEWS["board"])
    h["frame_points"] = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    animate(0.0, 0.0)
    return h
