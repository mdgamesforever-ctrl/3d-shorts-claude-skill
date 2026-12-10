"""Set "cabin": instrument panels of the command module Odyssey (panel="cm") and the lunar module Aquarius (panel="lm").

Everything that moves moves by itself: toggle levers flip, caution-and-warning lights snap on, needles swing, the panel
floodlights and the integral (back-lit) lettering go dark one by one, frost grows on the window, condensation beads on
the cold panel, a ball of water floats (weightless: surface tension pulls it round, it wobbles slowly).
No people, no hands, no faces.
"""
import bpy, math, os, tempfile
import numpy as np
from mathutils import Vector, Matrix
import lib as L

PANEL_Y = 0.0                                   # panel face plane (faces -Y, toward the camera)


def _img_mat(name, spec):
    """A material whose colour is a drawn PNG (textures.py) mapped by the plate's UVs."""
    p = L.texture(name, spec)
    m, pr = L.principled(name, "#ffffff", 0.0, 0.5)
    nt = m.node_tree
    tc = L._node(nt, "ShaderNodeTexCoord", -900, 0)
    tex = L._node(nt, "ShaderNodeTexImage", -400, 0)
    tex.image = bpy.data.images.load(p, check_existing=True)
    tex.extension = "CLIP"
    nt.links.new(tc.outputs["UV"], tex.inputs[0])
    nt.links.new(tex.outputs["Color"], pr.inputs["Base Color"])
    return m, pr


def plate(name, c, w, h, mat, depth=0.004):
    """A flat plate in the XZ plane with UVs 0..1 across its front face (y = c.y - depth/2)."""
    x, y, z = c
    verts = [(x - w / 2, y - depth / 2, z - h / 2), (x + w / 2, y - depth / 2, z - h / 2), (x + w / 2, y - depth / 2, z + h / 2),
             (x - w / 2, y - depth / 2, z + h / 2),
             (x - w / 2, y + depth / 2, z - h / 2), (x + w / 2, y + depth / 2, z - h / 2), (x + w / 2, y + depth / 2, z + h / 2),
             (x - w / 2, y + depth / 2, z + h / 2)]
    faces = [(0, 1, 2, 3), (5, 4, 7, 6), (4, 0, 3, 7), (1, 5, 6, 2), (3, 2, 6, 7), (4, 5, 1, 0)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new()
    for li, loop in enumerate(me.loops):
        v = verts[loop.vertex_index]
        uv.data[li].uv = ((v[0] - (x - w / 2)) / w, (v[2] - (z - h / 2)) / h)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    return L.link(ob)


def annunciator(name, text, c, w=0.075, h=0.032, color="#ffb02e"):
    """A caution/warning lens: dark grey when off; lit, the whole lens glows with the legend in black."""
    m, pr = _img_mat(name, {"kind": "annunciator", "text": text})
    nt = m.node_tree
    # off: a dim smoky lens; lit: legend in black on a glowing lens
    tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    lit = L._node(nt, "ShaderNodeValue", -700, -300)
    lit.name = "lit"
    lit.outputs[0].default_value = 0.0
    mul = L._node(nt, "ShaderNodeMix", -150, -200)
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(tex.outputs["Color"], mul.inputs["A"])
    mul.inputs["B"].default_value = L.hexlin(color)
    nt.links.new(mul.outputs["Result"], pr.inputs["Emission Color"])
    em = L._node(nt, "ShaderNodeMath", -150, -400, operation="MULTIPLY")
    em.inputs[1].default_value = 6.0
    nt.links.new(lit.outputs[0], em.inputs[0])
    nt.links.new(em.outputs[0], pr.inputs["Emission Strength"])
    dim = L._node(nt, "ShaderNodeMix", -150, 100)
    dim.data_type = "RGBA"
    nt.links.new(lit.outputs[0], dim.inputs["Factor"])
    dim.inputs["A"].default_value = L.hexlin("#2e2f30")
    dim.inputs["B"].default_value = L.hexlin(color)
    mul2 = L._node(nt, "ShaderNodeMix", 50, 100)
    mul2.data_type = "RGBA"
    mul2.blend_type = "MULTIPLY"
    mul2.inputs["Factor"].default_value = 1.0
    nt.links.new(dim.outputs["Result"], mul2.inputs["A"])
    nt.links.new(tex.outputs["Color"], mul2.inputs["B"])
    nt.links.new(mul2.outputs["Result"], pr.inputs["Base Color"])
    pr.inputs["Roughness"].default_value = 0.25
    return plate(name, c, w, h, m, depth=0.006), m


def dial(name, c, r, title, lo, hi, ticks, unit="", red=None):
    """A round meter: face drawn with PIL (scale lo..hi over 270 deg), a needle that turns about the face centre."""
    m, pr = _img_mat(name, {"kind": "dial", "lo": lo, "hi": hi, "ticks": ticks, "title": title, "unit": unit, "red": red})
    pr.inputs["Roughness"].default_value = 0.4
    face = plate(name + "_face", c, 2 * r, 2 * r, m, depth=0.004)
    x, y, z = c
    bez = L.lathe(name + "_bezel", [(r, -0.004), (r + 0.008, -0.004), (r + 0.008, 0.002), (r, 0.002), (r, -0.004)],
                  L.metal(name + "_bz", "#3a3c3e", 0.4), axis="Y", center=(x, y - 0.002, z), n=48, smooth=False)
    nm = L.simple(name + "_needle_m", "#f2f2ea", 0.0, 0.4, Emission_Color=L.hexlin("#f2f2ea"), Emission_Strength=0.3)
    nd = L.mesh(name + "_needle", [(-0.0018, 0, -0.008), (0.0018, 0, -0.008), (0.0004, 0, r * 0.82), (-0.0004, 0, r * 0.82)],
                [(0, 1, 2, 3)], nm)
    nd.location = (x, y - 0.0045, z)
    hub = L.cyl(name + "_hub", (x, y - 0.002, z), (x, y - 0.006, z), 0.004, L.simple(name + "_hb", "#111111", 0.5, 0.4), n=16)

    def angle(v):
        v = max(lo, min(hi, v))
        return math.radians(-135 + 270 * (v - lo) / (hi - lo))
    return [face, bez, hub], nd, angle


def toggle(name, c, label=None):
    """A toggle switch: bezel nut, lever that flips between up and down (rotation about X through its base)."""
    x, y, z = c
    mt = L.metal(name + "_m", "#c9cac6", 0.25)
    nut = L.cyl(name + "_nut", (x, y, z), (x, y - 0.006, z), 0.007, mt, n=6)
    lev = L.cyl(name + "_lever", (x, y - 0.004, z), (x, y - 0.026, z), 0.0024, mt, n=12, r1=0.0016)
    tip = L.uv_sphere(name + "_tip", (x, y - 0.026, z), 0.0028, mt, seg=12, rings=8)
    lever = L.join([lev, tip], name + "_lever")
    return [nut], lever, Vector((x, y - 0.004, z))


def engraved(name, text, c, size=0.009, color="#e9e9e2"):
    m = L.simple(name + "_ink", color, 0.0, 0.6, Emission_Color=L.hexlin(color), Emission_Strength=0.0)
    t = L.text3d(name, text, (c[0], c[1] - 0.0005, c[2]), rot=(math.radians(90), 0, 0), size=size, mat=m, extrude=0.0002)
    return t, m


def build(panel="cm", alarms=None, fans=None, lights=1.0, frost=0.0, condense=0.0, water=False, gauges=None, shake=None,
          window=True, **_):
    """alarms: {"LEGEND": s_on, ...} lights that snap on (s = shot fraction).  fans: s when the O2 fan switches flip.
    lights: [[s, 0..1]] panel lighting level; at 0 everything is dark, the lettering and the lamps go out one by one.
    frost / condense: [[s, 0..1]] frost on the window / beads of condensation on the panel.
    gauges: {"name": [[s, value], ...]}.  water: a floating ball of water.  shake: s of the bang (panel vibrates)."""
    parts, anchors, anim, free = {}, {}, [], {}
    face_m = L.paint("panel_grey", "#3b3f42" if panel == "cm" else "#4a4d4f", 0.55, 0.06, 4.0)
    W, H = 1.10, 0.72
    back = L.box("panel", (0, PANEL_Y + 0.015, H / 2), (W, 0.03, H), face_m)
    frame = L.box("panel_frame", (0, PANEL_Y + 0.05, H / 2), (W + 0.12, 0.05, H + 0.12), L.paint("frame", "#25282a", 0.5))
    parts["panel"] = [back, frame]
    inks, lamps, items = [], [], []
    al = alarms or {}
    tiles = {}
    if panel == "cm":
        legends = ["O2 FLOW\nHIGH", "CRYO\nPRESS", "FC 1", "FC 2", "FC 3",
                   "MAIN BUS A\nUNDERVOLT", "MAIN BUS B\nUNDERVOLT", "AC BUS 1", "AC BUS 2", "BUS 1\nOVERLOAD",
                   "CMC", "SPS\nPRESS", "GLYCOL\nTEMP LOW", "SUIT\nCOMPRESSOR", "CO2 PP\nHIGH"]
        for i, lg in enumerate(legends):
            r_, c_ = divmod(i, 5)
            c = (-0.50 + 0.085 * c_ + 0.04, PANEL_Y - 0.004, H - 0.09 - 0.042 * r_)
            col = "#ff3b2e" if lg in ("MAIN BUS B\nUNDERVOLT",) else "#ffb02e"
            ob, m = annunciator("cw_" + lg.replace("\n", "_").replace(" ", "_"), lg, c, color=col)
            tiles[lg.replace("\n", " ")] = (ob, m)
            items.append(ob)
        anchors["warning"] = (-0.29, PANEL_Y - 0.01, H - 0.13)
        # master alarm
        ma, mam = annunciator("master_alarm", "MASTER\nALARM", (-0.48 + 0.0, PANEL_Y - 0.006, H - 0.24), w=0.07, h=0.05, color="#ff2a1f")
        tiles["MASTER ALARM"] = (ma, mam)
        items.append(ma)
        anchors["master_alarm"] = (-0.48, PANEL_Y - 0.01, H - 0.24)
        # O2 / H2 fan switches with engraved labels
        sw_levers = []
        for j, (lab, x) in enumerate((("H2 FAN 1", 0.12), ("H2 FAN 2", 0.20), ("O2 FAN 1", 0.30), ("O2 FAN 2", 0.38))):
            nuts, lev, piv = toggle(f"fan_sw{j}", (x, PANEL_Y - 0.0, H - 0.12))
            items += nuts
            sw_levers.append((lev, piv, lab.startswith("O2")))
            t, m = engraved(f"lbl_fan{j}", lab, (x, PANEL_Y, H - 0.075), size=0.011)
            inks.append(m)
            items.append(t)
        parts["fan_switches"] = [l for l, _, _ in sw_levers]
        anchors["fan_switch"] = (0.34, PANEL_Y - 0.03, H - 0.12)
        t, m = engraved("lbl_cryo", "CRYOGENIC TANKS - FANS", (0.25, PANEL_Y, H - 0.045), size=0.012)
        inks.append(m)
        items.append(t)
        dials = [("o2_press", (0.18, PANEL_Y, 0.30), 0.07, "O2 TANK\nPRESS", 0, 1200, [0, 300, 600, 900, 1200], "PSI", (950, 1200)),
                 ("bus_volts", (0.40, PANEL_Y, 0.30), 0.07, "MAIN BUS\nVOLTS", 0, 35, [0, 10, 20, 30], "V", (0, 26)),
                 ("fc_flow", (-0.06, PANEL_Y, 0.30), 0.07, "FUEL CELL\nO2 FLOW", 0, 2.0, [0, 0.5, 1.0, 1.5, 2.0], "LB/HR", None)]
    else:
        legends = ["CO2\nHIGH", "WATER\nQTY LOW", "ASC\nPRESS", "DES\nQTY", "BATTERY", "SUIT/FAN"]
        for i, lg in enumerate(legends):
            r_, c_ = divmod(i, 3)
            c = (-0.45 + 0.085 * c_, PANEL_Y - 0.004, H - 0.10 - 0.042 * r_)
            ob, m = annunciator("lm_cw_" + lg.replace("\n", "_").replace(" ", "_"), lg, c)
            tiles[lg.replace("\n", " ")] = (ob, m)
            items.append(ob)
        anchors["warning"] = (-0.37, PANEL_Y - 0.01, H - 0.12)
        dials = [("co2", (0.12, PANEL_Y, 0.42), 0.08, "PART PRESS\nCO2", 0, 30, [0, 5, 10, 15, 20, 25, 30], "MM HG", (7.6, 30)),
                 ("cabin_temp", (0.36, PANEL_Y, 0.42), 0.07, "CABIN\nTEMP", 20, 100, [20, 40, 60, 80, 100], "DEG F", None),
                 ("water", (0.36, PANEL_Y, 0.20), 0.06, "WATER\nQTY", 0, 100, [0, 25, 50, 75, 100], "%", (0, 15))]
        sw_levers = []
    dial_objs = {}
    for name, c, r, title, lo, hi, ticks, unit, red in dials:
        objs, nd, ang = dial(name, c, r, title, lo, hi, ticks, unit, red)
        items += objs
        parts[name + "_needle"] = [nd]
        dial_objs[name] = (nd, ang)
        anchors[name] = (c[0], c[1] - 0.01, c[2] + r + 0.02)
    parts["instruments"] = items
    # window with frost (beside the panel)
    if window:
        wm = bpy.data.materials.new("window_frost")
        wm.use_nodes = True
        nt = wm.node_tree
        nt.nodes.clear()
        o = L._node(nt, "ShaderNodeOutputMaterial", 700, 0)
        gl = L._node(nt, "ShaderNodeBsdfGlossy", 0, 150)
        gl.inputs["Roughness"].default_value = 0.02
        tr = L._node(nt, "ShaderNodeBsdfTransparent", 0, 0)
        fr = L._node(nt, "ShaderNodeBsdfDiffuse", 0, -150)
        fr.inputs["Color"].default_value = L.hexlin("#e9f1f6")
        fv = L._node(nt, "ShaderNodeValue", -700, -300)
        fv.name = "frost"
        vec = L._coords(nt, (30, 30, 30))
        vo = L._node(nt, "ShaderNodeTexVoronoi", -500, -150)
        vo.feature = "DISTANCE_TO_EDGE"
        vo.inputs["Scale"].default_value = 2.0
        nt.links.new(vec, vo.inputs["Vector"])
        nz = L._noise(nt, L._coords(nt, (4, 4, 4), x=-1100), 2.0, 6.0, 0.6, y=-450)
        # frost grows in from the frame edges (UV distance to the border) and along crystal edges
        tc = L._node(nt, "ShaderNodeTexCoord", -1100, 200)
        sep = L._node(nt, "ShaderNodeSeparateXYZ", -900, 200)
        nt.links.new(tc.outputs["UV"], sep.inputs[0])
        e1 = L._node(nt, "ShaderNodeMath", -750, 300, operation="PINGPONG")
        e1.inputs[1].default_value = 0.5
        nt.links.new(sep.outputs["X"], e1.inputs[0])
        e2 = L._node(nt, "ShaderNodeMath", -750, 150, operation="PINGPONG")
        e2.inputs[1].default_value = 0.5
        nt.links.new(sep.outputs["Y"], e2.inputs[0])
        mn = L._node(nt, "ShaderNodeMath", -600, 220, operation="MINIMUM")
        nt.links.new(e1.outputs[0], mn.inputs[0])
        nt.links.new(e2.outputs[0], mn.inputs[1])
        mix_n = L._node(nt, "ShaderNodeMath", -450, 150, operation="MULTIPLY_ADD")
        nt.links.new(nz.outputs["Fac"], mix_n.inputs[0])
        mix_n.inputs[1].default_value = 0.25
        nt.links.new(mn.outputs[0], mix_n.inputs[2])
        thr = L._node(nt, "ShaderNodeMath", -300, 150, operation="MULTIPLY")
        nt.links.new(fv.outputs[0], thr.inputs[0])
        thr.inputs[1].default_value = 0.62
        cov = L._node(nt, "ShaderNodeMath", -150, 150, operation="LESS_THAN")
        nt.links.new(mix_n.outputs[0], cov.inputs[0])
        nt.links.new(thr.outputs[0], cov.inputs[1])
        cry = L._node(nt, "ShaderNodeMath", -150, -100, operation="LESS_THAN")
        nt.links.new(vo.outputs["Distance"], cry.inputs[0])
        cry.inputs[1].default_value = 0.08
        amt = L._node(nt, "ShaderNodeMath", 0, 300, operation="MULTIPLY_ADD")
        nt.links.new(cov.outputs[0], amt.inputs[0])
        amt.inputs[1].default_value = 0.85
        nt.links.new(cry.outputs[0], amt.inputs[2])
        am2 = L._node(nt, "ShaderNodeMath", 120, 300, operation="MULTIPLY")
        nt.links.new(amt.outputs[0], am2.inputs[0])
        nt.links.new(cov.outputs[0], am2.inputs[1])
        mx1 = L._node(nt, "ShaderNodeMixShader", 250, 100)
        mx1.inputs[0].default_value = 0.12
        nt.links.new(tr.outputs[0], mx1.inputs[1])
        nt.links.new(gl.outputs[0], mx1.inputs[2])
        mx2 = L._node(nt, "ShaderNodeMixShader", 450, 0)
        nt.links.new(am2.outputs[0], mx2.inputs[0])
        nt.links.new(mx1.outputs[0], mx2.inputs[1])
        nt.links.new(fr.outputs[0], mx2.inputs[2])
        nt.links.new(mx2.outputs[0], o.inputs[0])
        L._blend(wm)
        wx = 0.78
        if panel == "cm":
            wglass = plate("window", (wx, PANEL_Y - 0.01, 0.46), 0.26, 0.30, wm, depth=0.006)
        else:                                               # the LM's triangular window
            me_ = [(wx - 0.18, PANEL_Y - 0.013, 0.62), (wx + 0.18, PANEL_Y - 0.013, 0.62), (wx - 0.10, PANEL_Y - 0.013, 0.22)]
            wglass = L.mesh("window", me_, [(0, 1, 2)], wm)
            uv = wglass.data.uv_layers.new()
            for li, loop in enumerate(wglass.data.loops):
                v = me_[loop.vertex_index]
                uv.data[li].uv = ((v[0] - (wx - 0.18)) / 0.36, (v[2] - 0.22) / 0.40)
        # frame: four bars round an opening a little smaller than the glass, so the view outside shows through
        fm = L.paint("wframe", "#2b2e30", 0.5)
        hw, hh, zc = (0.11, 0.13, 0.46) if panel == "cm" else (0.16, 0.18, 0.44)
        ow, oh = 0.21, 0.25
        bars = [L.box("window_frame_t", (wx, PANEL_Y + 0.02, zc + (hh + oh) / 2), (2 * ow, 0.05, oh - hh), fm),
                L.box("window_frame_b", (wx, PANEL_Y + 0.02, zc - (hh + oh) / 2), (2 * ow, 0.05, oh - hh), fm),
                L.box("window_frame_l", (wx - (hw + ow) / 2, PANEL_Y + 0.02, zc), (ow - hw, 0.05, 2 * hh), fm),
                L.box("window_frame_r", (wx + (hw + ow) / 2, PANEL_Y + 0.02, zc), (ow - hw, 0.05, 2 * hh), fm)]
        wf = L.join(bars, "window_frame")
        if panel != "cm":                                   # the triangular LM pane sits on a closed dark backing
            wf = L.join([wf, L.box("window_backing", (wx, PANEL_Y + 0.03, zc), (2 * hw + 0.002, 0.03, 2 * hh + 0.002), fm)], "window_frame")
        # the outside: black space with a slice of Earth far below (an emissive backdrop behind the glass)
        sky = plate("outside", (wx, PANEL_Y + 0.6, 0.44), 1.2, 1.2, L.emit("space_black", "#010203", 1.0), depth=0.01)
        parts["window"] = [wglass, wf]
        parts["outside"] = [sky]
        free["outside"] = "the view out of the window (backdrop)"
        anchors["window"] = (wx, PANEL_Y - 0.02, 0.62)
        ftk = L.track(frost)

        def _frost(s, t):
            L.set_value(wm, "frost", ftk(s))
        anim.append(_frost)
        parts["panel"] = [back, frame]
        # the panel/frame has a hole: keep the window inside the frame margin (frame is behind the glass)
    # ---- panel lighting: floods + integral lettering; lamps go dark one by one
    floods = [L.light(f"flood{i}", "SPOT", (x, PANEL_Y - 0.5, H + 0.25), (x, PANEL_Y, H * 0.5), 6.0, "#ffe8c8", size=0.05, spot_deg=60)
              for i, x in enumerate((-0.4, 0.0, 0.4))]
    key = L.light("cabin_key", "AREA", (-0.6, -0.9, 0.9), (0, 0, 0.36), 14.0, "#fff0dc", size=0.6)
    fill = L.light("cabin_fill", "AREA", (0.8, -0.8, 0.2), (0, 0, 0.36), 4.0, "#d8e4ff", size=0.8)
    ltk = L.track(lights)
    n_l = len(floods) + len(inks)
    order = np.random.default_rng(2).permutation(n_l)

    def _lights(s, t):
        lv = ltk(s)
        key.data.energy = 14.0 * (0.12 + 0.88 * lv)        # what is left: dim light through the windows
        fill.data.energy = 4.0 * (0.25 + 0.75 * lv)
        for i, f in enumerate(floods):
            on = order[i] / n_l < lv
            f.data.energy = 6.0 if on else 0.0
        for j, m in enumerate(inks):
            on = order[len(floods) + j] / n_l < lv
            n_ = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            n_.inputs["Emission Strength"].default_value = 1.2 if on else 0.0
    anim.append(_lights)
    # ---- alarms snap on (no fade)
    al_items = [(tiles[k][1], float(v) * L.SECONDS) for k, v in al.items() if k in tiles]

    def _alarms(s, t):
        tl = t - L.T0
        for m, ts in al_items:
            L.set_value(m, "lit", 1.0 if tl >= ts else 0.0)
    anim.append(_alarms)
    # ---- fan switches flip by themselves (only O2 switches flip)
    if fans is not None and sw_levers:
        tf = float(fans) * L.SECONDS

        def _fans(s, t):
            tl = t - L.T0
            for k, (lev, piv, o2) in enumerate(sw_levers):
                if not o2:
                    lev.matrix_world = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(-28), 4, "X") @ Matrix.Translation(-piv)
                    continue
                d = tl - tf - 0.25 * (k - 2)
                u = 0.0 if d < 0 else min(1.0, d / 0.06)     # a toggle goes over centre in a few hundredths of a second
                a = -28 + 56 * u
                lev.matrix_world = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(a), 4, "X") @ Matrix.Translation(-piv)
        anim.append(_fans)
    else:
        def _rest(s, t):
            for lev, piv, o2 in sw_levers:
                lev.matrix_world = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(-28), 4, "X") @ Matrix.Translation(-piv)
        anim.append(_rest)
    # ---- needles
    gks = {k: L.track(v) for k, v in (gauges or {}).items() if k in dial_objs}
    rest = {"o2_press": 900, "bus_volts": 28.5, "fc_flow": 0.7, "co2": 2.0, "cabin_temp": 68, "water": 60}

    def _needles(s, t):
        tl = t - L.T0
        for k, (nd, ang) in dial_objs.items():
            v = gks[k](s) if k in gks else rest.get(k, 0)
            nd.rotation_euler = (0, ang(v) + 0.004 * math.sin(tl * 9.0 + len(k)), 0)
    anim.append(_needles)
    # ---- the bang: the whole panel shudders (a few mm, damped in half a second)
    if shake is not None:
        tb = float(shake) * L.SECONDS
        movers = [o for v in parts.values() for o in v if o.name != "outside"]
        base = {o.name: o.matrix_world.copy() for o in movers}

        def _shake(s, t):
            d = (t - L.T0) - tb
            a = 0.0 if d < 0 else 0.004 * math.exp(-d / 0.18) * math.sin(d * 2 * math.pi * 17)
            for o in movers:
                o.matrix_world = Matrix.Translation((a * 0.6, 0, a)) @ base[o.name]
        anim.insert(0, _shake)
    # ---- condensation beads on the cold panel (they grow; weightless, they cling, they don't run)
    if condense:
        cm_ = L.simple("droplet", "#ffffff", 0.0, 0.02, Transmission_Weight=1.0, IOR=1.33)
        nb = 260
        bob, bbase = L.particle_mesh("droplets", nb, cm_, 0.0022, "tet")
        rng = np.random.default_rng(9)
        bx = rng.uniform(-0.52, 0.52, nb)
        bz = rng.uniform(0.04, H - 0.04, nb)
        br = rng.uniform(0.3, 1.0, nb)
        ctk = L.track(condense)

        def _cond(s, t):
            c_ = ctk(s)
            sc = np.clip((c_ - (1 - br)) / np.maximum(1e-3, br), 0, 1) * br
            L.set_particles(bob, bbase, np.stack([bx, np.full(nb, PANEL_Y - 0.0035), bz], 1), sc)
        anim.append(_cond)
        parts["droplets"] = [bob]
        free["droplets"] = "beads of condensation clinging to the panel"
    if water:                                              # a floating ball of drinking water, wobbling
        wmat = L.glass("water_ball", tint="#d8ecff", alpha=0.12, rough=0.01)
        ball = L.uv_sphere("water_ball", (0, 0, 0), 0.03, wmat, seg=48, rings=24)
        ball.location = (-0.05, PANEL_Y - 0.25, 0.42)
        valve = L.cyl("drink_valve", (-0.05, PANEL_Y - 0.0, 0.42 + 0.2), (-0.05, PANEL_Y - 0.12, 0.42 + 0.2), 0.008,
                      L.metal("valve", "#b8b8b2", 0.3), n=16)
        parts["water"] = [ball]
        parts["valve"] = [valve]
        free["water"] = "weightless: a ball of water floating in the cabin"

        def _wob(s, t):
            tl = t - L.T0
            a = 0.08 * math.sin(tl * 2 * math.pi * 1.6)
            ball.scale = (1 + a, 1 - a * 0.5, 1 - a * 0.5)
            ball.location = (-0.05 + 0.01 * math.sin(tl * 0.7), PANEL_Y - 0.25, 0.42 + 0.008 * math.sin(tl * 0.5))
        anim.append(_wob)

    def _env():
        L.hide_studio()
        L.world_grad("#0d1013", "#040506", strength=0.25)
    for k in parts:
        free.setdefault(k, "instrument panel: mounted in the cabin wall, which continues outside the frame")
    embed = {"instruments": "instruments set into the panel", "fan_switches": "levers in their bushings",
             "window": "glass set in its frame", "panel": "panel in its frame", "droplets": "on the panel surface"}
    for k in list(parts):
        if k.endswith("_needle"):
            embed[k] = "needle on its hub under the glass"
    return L.finish(parts, anchors, {}, anim, after=[_env], free=free, floor_z=None, embed_ok=embed,
                    self_group={"instruments": "separate instruments on one panel", "droplets": "separate drops"},
                    clip=(0.005, 20.0))
