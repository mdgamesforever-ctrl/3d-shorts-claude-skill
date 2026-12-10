"""Set "switch": macro of one thermostatic switch from the heater tube, cut in half (true size: the can is 16 mm across).

Inside the steel can: a bimetal snap disc at the bottom, a ceramic push pin, a spring contact arm (beryllium copper)
riveted to one terminal, its silver contact resting on the silver contact of the other terminal.  Above 80 F the disc
snaps from concave to convex in a few milliseconds, the pin lifts the arm and the contacts part.
  volts 28: the contacts part cleanly (a pin-point spark at most).
  volts 65: an arc jumps the gap the instant they part, melts the silver, and the contacts weld together: the arm is
            pulled back down onto a glowing bead that cools dark; the disc stays snapped, the pin pushes on a welded arm.
Physics kept: metal parts stay rigid (only the arm, a spring, flexes by a degree or so), the snap is instantaneous,
sparks fly on straight, fast-decaying paths, molten metal glows by temperature (black-body).
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L

R_O, R_I, H = 0.0080, 0.0074, 0.011            # can outer / inner radius, height (bottom at z = 0)
TX = 0.0035                                     # terminals at x = +-TX
Z_C = 0.0066                                    # contact plane
ARM_T = 0.0003
DISC_R, DISC_Z, DOME = 0.0062, 0.0016, 0.0007


def mats():
    M = {}
    M["can"] = L.metal("switch_can", "#a8a9a6", 0.32, 0.04, 60.0)
    M["cut"] = L.metal("switch_cut", "#d9d8d2", 0.2, 0.03, 60.0)
    M["glass"] = L.simple("header_glass", "#22362f", 0.0, 0.18)
    M["pin"] = L.metal("terminal", "#bfbfb8", 0.25, 0.03, 60.0)
    M["arm"] = L.metal("be_cu", "#c08a52", 0.28, 0.04, 60.0)
    M["silver"] = L.hot_metal("contact_silver", "#d8d8d4", 0.2)
    M["brass"] = L.metal("bimetal_top", "#b99a5a", 0.32, 0.04, 60.0)
    M["steel"] = L.metal("bimetal_bottom", "#8e918f", 0.32, 0.04, 60.0)
    M["ceramic"] = L.simple("ceramic_pin", "#ece6d8", 0.0, 0.45)
    M["tube"] = L.metal("heater_tube_macro", "#9fa09c", 0.38, 0.04, 60.0, brushed=(30.0, 30.0, 2000.0))
    M["teflon"] = L.teflon("lead_teflon")
    M["stamp"] = L.simple("stamp_ink", "#1d1d1d", 0.0, 0.6)
    return M


def _half(name, prof, mats_, n=64, center=(0, 0, 0)):
    """Revolve the y >= 0 half (the y < 0 half is cut away toward the camera)."""
    return L.lathe(name, prof, mats_, a0=0.0, a1=180.0, n=n, cap=True, center=center)


def disc_obj(M, k):
    """Bimetal disc: k = -1 concave (cold), +1 convex (snapped).  Two layers so the cut edge shows both metals."""
    out = []
    for j, (mat, z0) in enumerate(((M["steel"], 0.0), (M["brass"], 0.00015))):
        prof = []
        n = 14
        for i in range(n + 1):
            r = DISC_R * i / n
            prof.append((r + 1e-6, DISC_Z + z0 + k * DOME * (1 - (r / DISC_R) ** 2)))
        top = [(r, z + 0.00015) for r, z in reversed(prof)]
        out.append(_half(f"disc_layer{j}", prof + top + [prof[0]], [mat, mat], n=48))
    return L.join(out, "bimetal_disc")


def build(volts=28, snap=0.5, mount=True, **_):
    """snap: shot fraction at which the disc snaps (None = stays cold)."""
    M = mats()
    parts, anchors, anim, free = {}, {}, [], {}
    can = _half("can", [(R_I, 0.0006), (R_O, 0.0006), (R_O, H), (R_I, H), (R_I, 0.0006)], [M["can"], M["cut"]])
    base = _half("can_base", [(0.0, 0.0), (R_O, 0.0), (R_O, 0.0006), (0.0, 0.0006), (0.0, 0.0)], [M["can"], M["cut"]])
    header = _half("header", [(0.0, H - 0.0022), (R_I, H - 0.0022), (R_I, H), (0.0, H), (0.0, H - 0.0022)], [M["glass"], M["glass"]])
    lid = _half("lid", [(0.0, H), (R_O, H), (R_O, H + 0.0007), (0.0, H + 0.0007), (0.0, H)], [M["can"], M["cut"]])
    parts["can"] = [L.join([can, base], "switch_can")]
    parts["header"] = [header, lid]
    # terminals: A carries the fixed contact, B the arm's rivet; both run up through the header to the leads
    tA = L.cyl("terminal_A", (TX, 0.0, Z_C - 0.0012), (TX, 0.0, H + 0.004), 0.0006, M["pin"], n=16)
    tB = L.cyl("terminal_B", (-TX, 0.0, Z_C + ARM_T), (-TX, 0.0, H + 0.004), 0.0006, M["pin"], n=16)
    cA = L.cyl("contact_A", (TX, 0.0, Z_C - 0.0006), (TX, 0.0, Z_C), 0.0009, M["silver"], n=24)
    parts["terminals"] = [tA, tB]
    parts["contact_fixed"] = [cA]
    # spring arm with its contact button (one object: it flexes about the rivet at terminal B)
    arm = L.box("arm_blade", (0.0, 0.0, Z_C + ARM_T / 2), (2 * TX + 0.0014, 0.0018, ARM_T), M["arm"])
    rivet = L.cyl("rivet", (-TX, 0.0, Z_C + ARM_T), (-TX, 0.0, Z_C + ARM_T + 0.0003), 0.0008, M["pin"], n=16)
    cB = L.cyl("contact_B", (TX, 0.0, Z_C), (TX, 0.0, Z_C + 0.0001), 0.0009, M["silver"], n=24)
    arm_obj = L.join([arm, rivet], "contact_arm")
    parts["arm"] = [arm_obj, cB]
    # disc, pin
    disc = disc_obj(M, -1)
    parts["disc"] = [disc]
    pin_len = Z_C - 0.0002 - (DISC_Z + 0.0003 - DOME)
    pin = L.cyl("push_pin", (0, 0, DISC_Z + 0.0003 - DOME), (0, 0, DISC_Z + 0.0003 - DOME + pin_len), 0.0006, M["ceramic"], n=20)
    parts["pin"] = [pin]
    # leads (Teflon insulated) leaving the terminals
    leads = [L.tube_path(f"lead{i}", [(x, 0, H + 0.0035), (x * 1.2, 0, H + 0.008), (x * 2.5, 0.0, H + 0.013)], 0.0009, M["teflon"], n=12)
             for i, x in enumerate((TX, -TX))]
    parts["leads"] = leads
    if mount:                                              # the section of heater tube it is strapped to
        tube = L.cyl("heater_tube_section", (-0.03, 0.012, -0.0045), (0.03, 0.012, -0.0045), 0.0045, M["tube"], n=48)
        strap = _half("strap", [(R_O, -0.0005), (R_O + 0.0006, -0.0005), (R_O + 0.0006, 0.004), (R_O, 0.004), (R_O, -0.0005)],
                      [M["pin"], M["cut"]])
        parts["mount"] = [tube, strap]
    # rating stamped on the lid (seen from above)
    txt = L.text3d("stamp", f"{int(volts)} V", (0.0, 0.0042, H + 0.00072), size=0.0026, mat=M["stamp"], extrude=0.00002)
    parts["stamp"] = [txt]
    anchors.update({"disc": (0.0, -0.0005, DISC_Z), "contacts": (TX, -0.0012, Z_C), "arm": (-0.001, -0.001, Z_C + 0.0004),
                    "pin": (0.0, -0.0007, 0.004), "switch": (0.0, -R_O, H * 0.7), "stamp": (0.0, 0.0, H + 0.002)})
    # ---- animation
    t_snap = None if snap is None else float(snap) * L.SECONDS
    weld = volts >= 50
    pivot = Vector((-TX, 0.0, Z_C + ARM_T / 2))
    smat = L.spark_mat("switch_spark", 90.0)
    ns = 60
    sob = L.streak_mesh("arc_sparks", ns, smat)
    rng = np.random.default_rng(13)
    sd = rng.normal(size=(ns, 3))
    sd[:, 1] = -np.abs(sd[:, 1]) - 0.3
    sd /= np.linalg.norm(sd, axis=1)[:, None]
    sv = rng.uniform(0.02, 0.12, ns)
    sdel = rng.uniform(0.0, 0.25, ns)
    parts["sparks"] = [sob]
    free["sparks"] = "sparks thrown from the arc"
    arc_m = L.emit("arc", "#cfe2ff", 0.0)
    arc_em = arc_m.node_tree.nodes["Emission"]
    arc = L.cyl("arc", (TX, 0, Z_C), (TX, 0, Z_C + 0.0001), 0.00035, arc_m, n=12)
    parts["arc"] = [arc]
    free["arc"] = "the electric arc between the contacts (glowing gas, not a part)"
    alight = L.light("arc_light", "POINT", (TX, -0.002, Z_C + 0.0002), (0, 0, 0), 0.0, "#cfe0ff", size=0.0004)
    bead_m = L.hot_metal("weld_bead", "#cfcfca", 0.25)
    bead = L.uv_sphere("weld_bead", (0.0, 0.0, 0.0), 0.00095, bead_m, seg=24, rings=12)
    bead.location = (TX, 0.0, Z_C + 0.00005)
    bead.scale = (1.0, 1.0, 0.45)
    bead.hide_render = True
    parts["bead"] = [bead]
    pin_z0 = pin.matrix_world.copy()

    dcache = {}

    def _anim(s, t):
        tl = t - L.T0
        d = None if t_snap is None else tl - t_snap
        snapped = d is not None and d >= 0
        # pin travel: the disc centre rises 2 x DOME when it snaps; the first 0.2 mm closes the gap under the arm
        if not snapped:
            p = 0.0
        elif weld:                                          # contacts part by a hair, then the weld holds the arm there
            p = 0.0002 + 0.00012 * min(1.0, d / 0.004)
        else:
            p = 2 * DOME
        k = round(-1 + 2 * p / (2 * DOME), 3)
        if dcache.get("k") != k:
            L.swap_mesh(disc, disc_obj(M, k))
            dcache["k"] = k
        lift = max(0.0, p - 0.0002) * 2                     # at the contact (twice the lift at the pin, mid-span)
        ang = math.atan2(lift, 2 * TX)
        Rm = Matrix.Translation(pivot) @ Matrix.Rotation(ang, 4, Vector((0, -1, 0))) @ Matrix.Translation(-pivot)
        for o in parts["arm"]:
            o.matrix_world = Rm
        pin.matrix_world = Matrix.Translation((0, 0, p)) @ pin_z0
        # arc, sparks, molten silver
        arc_on = snapped and d < (0.35 if weld else 0.03)
        e = 0.0
        if arc_on:
            e = (1.0 if weld else 0.25) * (0.75 + 0.25 * math.sin(tl * 173.0) * math.sin(tl * 61.0))
        arc_em.inputs["Strength"].default_value = 160.0 * e
        arc.hide_render = not arc_on
        alight.data.energy = 0.25 * e
        temp = 70.0
        if snapped and weld:
            temp = 1800.0 if d < 0.3 else 1800.0 * math.exp(-(d - 0.3) / 0.6) + 70.0
            bead.hide_render = d < 0.05
            bead.scale = (1.0, 1.0, 0.45 * min(1.0, max(0.0, (d - 0.05) / 0.2)) + 1e-3)
        L.set_value(M["silver"], "temp", temp)
        L.set_value(bead_m, "temp", temp)
        if snapped and d < 0.6 and (weld or d < 0.05):
            dd = np.clip(d - sdel * (1.0 if weld else 0.05), 0, None)
            tau = 0.05
            head = np.array([TX, -0.0009, Z_C]) + sd * (sv * tau * (1 - np.exp(-dd / tau)))[:, None]
            tail = np.array([TX, -0.0009, Z_C]) + sd * (sv * tau * (1 - np.exp(-np.clip(dd - 0.012, 0, None) / tau)))[:, None]
            w = 0.00004 * (dd > 0) * np.exp(-dd / 0.15) * (1.0 if weld else 0.4)
            L.set_streaks(sob, tail, head, w)
        else:
            L.set_streaks(sob, np.zeros((ns, 3)), np.zeros((ns, 3)), 0.0)
    anim.append(_anim)

    def _env():
        import studio as S
        L.hide_studio()
        L.world_grad("#20262b", "#050607", strength=0.4)
        L.light("key_m", "AREA", (-0.05, -0.06, 0.06), (0, 0, 0.006), 0.32, "#fff1e2", size=0.05)
        L.light("rim_m", "AREA", (0.05, 0.05, 0.04), (0, 0, 0.006), 0.2, "#d8e6ff", size=0.04)
        L.light("fill_m", "AREA", (0.02, -0.08, -0.01), (0, 0, 0.006), 0.08, "#e8eef4", size=0.06)
    for k in parts:
        free.setdefault(k, "macro view inside the tank: the switch is strapped to the heater tube, which runs on outside the frame")
    embed = {"pin": "pin rests on the disc", "terminals": "terminals pass through the glass header",
             "contact_fixed": "silver contact brazed to its terminal", "arm": "arm riveted to terminal B, its contact on contact A",
             "disc": "disc sits in the can's base", "leads": "leads crimped onto the terminals", "stamp": "ink on the lid",
             "mount": "strap clamps the can to the tube", "bead": "weld bead fuses the contacts", "header": "header seals the can"}
    return L.finish(parts, anchors, {}, anim, after=[_env], free=free, floor_z=None, embed_ok=embed,
                    self_group={"disc": "two states of one disc (only one is visible at a time)", "arm": "arm and its contact"},
                    clip=(0.0003, 5.0))
