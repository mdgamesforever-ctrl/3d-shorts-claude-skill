"""Set "co2": the carbon-dioxide filters, true size, on the lunar module's ascent-engine cover (the crew's work surface).

  lm canister  round lithium-hydroxide cartridge (15 cm across) and the LM's round socket it plugs into; in cutaway the
               white LiOH granules turn grey as they fill, the grey front climbing up the bed
  cm canister  the command module's square cartridge (17 cm square), several spares stacked
  kit          a plastic bag, a sheet of cardboard (a flight-plan cover), a suit hose, a roll of grey tape
  adapter      the "mailbox": the square cartridge's open end boxed with cardboard, sealed in the bag with tape, the suit hose
               taped into the bag - air is drawn through the cartridge and out through the hose
Weightless cabin: loose items float and drift slowly in straight lines; nothing falls.
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L

SURF = 0.0                                     # work surface top
SQ, SQH = 0.17, 0.25                           # square cartridge (CM)
RD, RDH = 0.075, 0.25                          # round cartridge (LM) radius, height


def mats():
    M = {}
    M["alu"] = L.metal("cart_alu", "#b9bab6", 0.34, 0.05, 20.0)
    M["anod"] = L.paint("cart_blue", "#5f6f7d", 0.45, 0.06, 10.0)
    M["grill"] = L.metal("grill", "#6c6e6c", 0.45, 0.04, 30.0)
    M["surface"] = L.paint("engine_cover", "#5f6464", 0.6, 0.1, 3.0)
    M["bag"] = L.film("plastic_bag")
    M["card"] = L.paint("cardboard", "#cdb48a", 0.85, 0.08, 20.0)
    M["hose"] = L.paint("suit_hose", "#3d4a57", 0.55, 0.05, 30.0)
    M["hose_end"] = L.metal("hose_fitting", "#a6a7a3", 0.3)
    M["tape"] = L.paint("grey_tape", "#8e9192", 0.45, 0.06, 40.0)
    M["lioh"] = _lioh()
    return M


def _lioh():
    """LiOH granules: white, matt, grainy; Value "front" (0..1 of the bed height) - below it the bed is spent (grey)."""
    m, p = L.principled("lioh", "#f1efea", 0.0, 0.85)
    nt = m.node_tree
    fv = L._node(nt, "ShaderNodeValue", -1100, 300)
    fv.name = "front"
    tc = L._node(nt, "ShaderNodeTexCoord", -1100, 0)
    sep = L._node(nt, "ShaderNodeSeparateXYZ", -900, 0)
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    hz = L._node(nt, "ShaderNodeMath", -750, 0, operation="MULTIPLY")
    hz.inputs[1].default_value = 1.0 / RDH
    nt.links.new(sep.outputs["Z"], hz.inputs[0])
    vo = L._node(nt, "ShaderNodeTexVoronoi", -900, -250)
    vo.inputs["Scale"].default_value = 260.0
    nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
    jit = L._node(nt, "ShaderNodeMath", -600, -100, operation="MULTIPLY_ADD")
    nt.links.new(vo.outputs["Distance"], jit.inputs[0])
    jit.inputs[1].default_value = 0.12
    nt.links.new(hz.outputs[0], jit.inputs[2])
    lt = L._node(nt, "ShaderNodeMath", -450, 0, operation="LESS_THAN")
    nt.links.new(jit.outputs[0], lt.inputs[0])
    nt.links.new(fv.outputs[0], lt.inputs[1])
    mx = L._node(nt, "ShaderNodeMix", -250, 150)
    mx.data_type = "RGBA"
    mx.inputs["A"].default_value = L.hexlin("#f1efea")
    mx.inputs["B"].default_value = L.hexlin("#8c8f8e")
    nt.links.new(lt.outputs[0], mx.inputs["Factor"])
    nt.links.new(mx.outputs["Result"], p.inputs["Base Color"])
    nt.links.new(L._bump(nt, vo.outputs["Distance"], 0.6, 0.002), p.inputs["Normal"])
    return m


def square_cart(M, c, name="cm_cartridge"):
    x, y, z = c
    objs = [L.box(name + "_body", (x, y, z + SQH / 2), (SQ, SQ, SQH), M["alu"], bevel=0.006),
            L.box(name + "_grill", (x, y - SQ / 2 - 0.001, z + SQH / 2), (SQ * 0.8, 0.004, SQH * 0.75), M["grill"]),
            L.box(name + "_band", (x, y, z + SQH - 0.02), (SQ + 0.006, SQ + 0.006, 0.025), M["anod"]),
            L.cyl(name + "_strap", (x - 0.05, y, z + SQH), (x + 0.05, y, z + SQH), 0.006, M["anod"], n=10)]
    return L.join(objs, name)


def round_cart(M, c, name="lm_cartridge", cut=False):
    x, y, z = c
    a0, a1 = (0.0, 180.0) if cut else (0.0, 360.0)
    shell = L.lathe(name + "_shell", [(RD - 0.003, 0.0), (RD, 0.0), (RD, RDH), (RD - 0.003, RDH), (RD - 0.003, 0.0)],
                    [M["alu"], M["alu"]], a0=a0, a1=a1, n=64, cap=cut, center=(x, y, z), smooth=True)
    objs = [shell, L.lathe(name + "_cap", [(0.0, RDH), (RD + 0.004, RDH), (RD + 0.004, RDH + 0.012), (0.0, RDH + 0.012)],
                           M["anod"], a0=a0, a1=a1, n=64, center=(x, y, z), cap=cut),
            L.lathe(name + "_base", [(0.0, -0.01), (RD + 0.002, -0.01), (RD + 0.002, 0.0), (0.0, 0.0)], M["grill"], a0=a0, a1=a1, n=64,
                    center=(x, y, z), cap=cut)]
    bed = None
    if cut:
        bed = L.lathe(name + "_lioh", [(0.0, 0.004), (RD - 0.004, 0.004), (RD - 0.004, RDH - 0.004), (0.0, RDH - 0.004), (0.0, 0.004)],
                      [M["lioh"], M["lioh"]], a0=0.0, a1=180.0, n=64, cap=True, center=(x, y, z))
    return L.join(objs, name), bed


def build(show=("lm_cart",), cut=False, front=0.0, spares=0, try_fit=None, kit=None, build=None, flow=False, **_):
    """show: any of lm_cart, socket, cm_cart, spares, kit, adapter.  front: [[s, 0..1]] spent fraction of the LM bed.
    try_fit: s when the square cartridge drifts to the round socket and stops at its rim.
    kit: s at which the four items arrive (one after another).  build: [[s, 0..4]] adapter assembly steps."""
    M = mats()
    parts, anchors, anim, free = {}, {}, [], {}
    surf = L.box("work_surface", (0, 0.1, SURF - 0.03), (1.4, 0.9, 0.06), M["surface"])
    parts["surface"] = [surf]
    show = list(show)
    if "lm_cart" in show:
        cart, bed = round_cart(M, (-0.22, 0.0, SURF), cut=cut)
        parts["lm_cart"] = [cart]
        anchors["lm_cart"] = (-0.22, -RD, SURF + RDH * 0.8)
        if bed:
            parts["lioh"] = [bed]
            anchors["lioh"] = (-0.22, -0.01, SURF + RDH * 0.4)
            ft = L.track(front)

            def _front(s, t):
                L.set_value(M["lioh"], "front", ft(s))
            anim.append(_front)
    if "socket" in show:                                   # the LM's round cartridge socket (ECS panel), standing on the surface
        sock = [L.box("ecs_block", (0.22, 0.05, SURF + 0.09), (0.26, 0.24, 0.18), M["anod"]),
                L.lathe("socket_ring", [(RD + 0.004, 0.0), (RD + 0.02, 0.0), (RD + 0.02, 0.025), (RD + 0.004, 0.025), (RD + 0.004, 0.0)],
                        M["alu"], center=(0.22, 0.05, SURF + 0.18), n=64, smooth=False),
                L.cyl("socket_hole", (0.22, 0.05, SURF + 0.1805), (0.22, 0.05, SURF + 0.181), RD + 0.004, L.simple("hole", "#050505", 0, 0.9),
                      n=64)]
        parts["socket"] = [L.join(sock, "round_socket")]
        anchors["socket"] = (0.22, -0.02, SURF + 0.21)
    if "cm_cart" in show:
        sq = square_cart(M, (0.22 if try_fit is not None else 0.0, -0.02, SURF if try_fit is None else SURF + 0.205), "cm_cartridge")
        parts["cm_cart"] = [sq]
        anchors["cm_cart"] = (0.22 if try_fit is not None else 0.0, -0.11, SURF + 0.2)
        if try_fit is not None:                            # it drifts down onto the round opening and stops on the rim
            tf = float(try_fit) * L.SECONDS

            def _fit(s, t):
                d = (t - L.T0) - tf
                u = L.smooth(d / 0.9) if d > 0 else 0.0
                z = 0.30 * (1 - u)
                bump = 0.0
                if d > 0.9:                                # touches the rim: a small rebound, it can't go in
                    dd = d - 0.9
                    bump = 0.006 * math.exp(-dd / 0.15) * abs(math.sin(dd * 18))
                sq.matrix_world = Matrix.Translation((0, 0, z + bump))
            anim.append(_fit)
            free["cm_cart"] = "weightless: drifting onto the socket"
    if "spares" in show:
        sp = []
        for i in range(int(spares or 4)):
            sp.append(square_cart(M, (-0.42 + 0.19 * i, 0.22, SURF), f"spare{i}"))
        parts["spares"] = sp
        anchors["spares"] = (-0.13, 0.12, SURF + SQH + 0.05)
    # ---- the kit and the adapter
    if "kit" in show or "adapter" in show:
        base = Vector((0.0, -0.02, SURF))
        sq = square_cart(M, tuple(base), "cm_cartridge")
        parts["cm_cart"] = [sq]
        anchors["cm_cart"] = (base.x - 0.12, base.y - 0.1, SURF + 0.15)
        # finished positions
        card = L.box("cardboard", (base.x, base.y - SQ / 2 - 0.004, SURF + SQH / 2), (SQ + 0.03, 0.004, SQH + 0.02), M["card"])
        bag = L.lathe("plastic_bag", [(0.0, SURF + SQH * 0.45), (0.13, SURF + SQH * 0.45), (0.135, SURF + SQH + 0.03),
                                      (0.10, SURF + SQH + 0.07), (0.0, SURF + SQH + 0.08)], M["bag"], n=12,
                      center=(base.x, base.y, 0.0))
        tapes = [L.lathe(f"tape{i}", [(0.128 + 0.002 * i, z), (0.131 + 0.002 * i, z), (0.131 + 0.002 * i, z + 0.045),
                                      (0.128 + 0.002 * i, z + 0.045), (0.128 + 0.002 * i, z)], M["tape"], n=12,
                         center=(base.x, base.y, 0.0), smooth=False)
                 for i, z in enumerate((SURF + SQH * 0.5, SURF + SQH * 0.75))]
        hose_pts = [base + Vector((0.0, 0.0, SQH + 0.075)), base + Vector((0.0, 0.0, SQH + 0.16)), base + Vector((0.12, 0.05, SQH + 0.26)),
                    base + Vector((0.34, 0.12, SQH + 0.26)), base + Vector((0.5, 0.16, SQH + 0.18))]
        hose = L.tube_path("suit_hose", hose_pts, 0.022, M["hose"], n=20)
        fit = L.cyl("hose_fitting", hose_pts[0] + Vector((0, 0, -0.01)), hose_pts[0] + Vector((0, 0, 0.03)), 0.026, M["hose_end"], n=24)
        tape_roll = L.lathe("tape_roll", [(0.03, -0.025), (0.055, -0.025), (0.055, 0.025), (0.03, 0.025), (0.03, -0.025)], M["tape"],
                            axis="Y", n=48, center=(0.42, -0.12, SURF + 0.055), smooth=False)
        kit_items = {"card": [card], "bag": [bag], "hose": [hose, fit], "tape": tapes}
        parts["cardboard"] = [card]
        parts["bag"] = [bag]
        parts["hose"] = [hose, fit]
        parts["tape"] = tapes + [tape_roll]
        anchors.update({"cardboard": (base.x - 0.1, base.y - 0.1, SURF + 0.2), "bag": (base.x + 0.1, base.y - 0.12, SURF + 0.3),
                        "hose": (0.3, 0.0, SQH + 0.3), "tape": (0.42, -0.18, SURF + 0.1)})
        # where each item waits before it is used (floating in from the cabin), and the step that puts it in place
        start = {"card": Vector((-0.55, -0.25, 0.30)), "bag": Vector((-0.35, -0.35, 0.45)), "hose": Vector((0.45, -0.1, 0.25)),
                 "tape": Vector((0.40, -0.25, 0.12))}
        step_of = {"card": 1, "bag": 2, "tape": 3, "hose": 4}
        arrive = {"card": 0.0, "bag": 0.25, "hose": 0.5, "tape": 0.75}
        bt = L.track(build if build is not None else (4.0 if "adapter" in show else 0.0))
        t_kit = None if kit is None else float(kit) * L.SECONDS

        def _kit(s, t):
            st = bt(s)
            tl = t - L.T0
            for k, objs in kit_items.items():
                u = L.clamp01(st - (step_of[k] - 1))       # 0: still waiting, 1: in place
                off = start[k] * (1 - L.smooth(u))
                vis = 1.0
                if t_kit is not None and "adapter" not in show and st <= 0:
                    a = tl - (t_kit + arrive[k] * 2.0)      # floats in from the cabin, one item after the other
                    vis = 1.0 if a >= 0 else 0.0
                    off = off + Vector((0, -0.6, 0.15)) * (1 - L.smooth(a / 0.8)) if a >= 0 else off
                rot = Matrix.Rotation(0.35 * (1 - L.smooth(u)), 4, "Z")
                for o in objs:
                    o.hide_render = vis < 0.5
                    c = Vector(o.location)
                    o.matrix_world = Matrix.Translation(off) @ rot
            tape_roll.hide_render = (t_kit is not None and "adapter" not in show and st <= 0 and tl < t_kit + 1.5)
        anim.append(_kit)
        for k in ("cardboard", "bag", "hose", "tape"):
            free[k] = "weightless cabin: floating in and into place"
        if flow:
            anchors["flow_in"] = (base.x, base.y - 0.12, SURF + 0.08)

    def _env():
        L.hide_studio()
        L.world_grad("#1b2024", "#07090a", strength=0.35)
        L.light("co2_key", "AREA", (-0.7, -0.9, 1.1), (0, 0, 0.1), 60.0, "#fff2e2", size=0.7)
        L.light("co2_fill", "AREA", (0.9, -0.7, 0.4), (0, 0, 0.1), 18.0, "#dde7f4", size=0.9)
        L.light("co2_rim", "AREA", (0.2, 1.0, 0.9), (0, 0, 0.1), 30.0, "#e8f0ff", size=0.6)
    embed = {"lioh": "granules packed in the cartridge", "bag": "bag wraps the cartridge", "tape": "tape around the bag",
             "hose": "hose fitting pushed into the bag", "cardboard": "cardboard pressed against the cartridge",
             "socket": "socket block on the surface", "lm_cart": "on the surface"}
    for k in parts:
        free.setdefault(k, "weightless cabin: held against the engine cover by velcro")
    return L.finish(parts, anchors, {}, anim, after=[_env], free=free, floor_z=SURF - 0.06, embed_ok=embed,
                    self_group={"spares": "separate spare cartridges", "tape": "tape strips and roll"}, clip=(0.01, 30.0))
