"""Set "atoms": the reaction at the scale of nuclei (a diagram view, not to scale: a nucleus is drawn ~1 m across).

Objects only: nuclei are clusters of protons (copper red) and neutrons (grey); free neutrons are small glowing dots with a
short motion trail; graphite is a stack of hexagonal carbon sheets (dark grey atoms); water molecules are one oxygen (red)
and two hydrogens (white); xenon atoms are large and dark violet.
Scenes (mode):
  fission   a neutron hits a uranium-235 nucleus, it splits into two fragments and three new neutrons; one of them hits
            a second nucleus, which splits too
  chain     a field of nuclei splitting one after another (the count grows each generation)
  moderate  a fast neutron flies past a nucleus (miss); then through graphite, losing speed at each bounce, and the slow
            neutron is caught by a nucleus, which splits
  water     neutrons cross a region of water: many are soaked up (a small flash, the dot is gone);  steam (0..1) spreads
            the molecules apart (water turning to steam), so more neutrons get through
  xenon     xenon atoms (0..1 "xenon") pile up in the fuel and swallow neutrons; burn (0..1) makes them vanish as they
            absorb (full power burns xenon away)
Physics kept (in the diagram): neutrons fly in straight lines between collisions; a collision with carbon changes the
direction and takes away part of the speed; momentum is conserved in the split (the fragments fly apart back to back).
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L


def mats():
    M = {}
    M["proton"] = L.simple("proton", "#b5523a", 0.0, 0.35, Coat_Weight=0.4)
    M["neutron_n"] = L.simple("nucleon_n", "#8f989d", 0.0, 0.35, Coat_Weight=0.4)
    M["free_n"] = L.emit("free_neutron", "#d8f0ff", 14.0)
    M["trail"] = L.emit("neutron_trail", "#7cc4ff", 3.0)
    M["carbon"] = L.simple("carbon", "#3a3b3f", 0.1, 0.45)
    M["bond"] = L.simple("bond", "#2a2b2e", 0.1, 0.5)
    M["oxygen"] = L.simple("oxygen", "#c4423a", 0.0, 0.3, Coat_Weight=0.5)
    M["hydrogen"] = L.simple("hydrogen", "#e8ecef", 0.0, 0.3, Coat_Weight=0.5)
    M["xenon"] = L.simple("xenon_atom", "#3d2160", 0.1, 0.32, Coat_Weight=0.4, Emission_Color=L.hexlin("#5b2aa0"), Emission_Strength=0.25)
    M["flash"] = L.emit("flash", "#fff1c9", 30.0)
    return M


def nucleus(name, M, n=40, r=0.5, seed=1):
    """Packed nucleons: points on a jittered spiral inside a sphere; returns one object (origin at its centre)."""
    rng = np.random.default_rng(seed)
    objs = []
    rn = 0.16
    k = 0
    pts = []
    while len(pts) < n and k < 4000:
        k += 1
        p = rng.uniform(-1, 1, 3) * (r - rn)
        if np.linalg.norm(p) > r - rn:
            continue
        if all(np.linalg.norm(p - q) > rn * 1.55 for q in pts):
            pts.append(p)
    for i, p in enumerate(pts):
        objs.append(L.uv_sphere(f"{name}_n{i}", tuple(p), rn, M["proton"] if i % 2 == 0 else M["neutron_n"], seg=16, rings=8))
    return L.join(objs, name)


def build(mode="fission", steam=0.0, xenon=0.0, burn=0.0, **_):
    M = mats()
    parts, anchors, anim, free, embed = {}, {}, [], {}, {}
    trk = {k: L.track(v) for k, v in dict(steam=steam, xenon=xenon, burn=burn).items()}
    rng = np.random.default_rng(11)
    NN = 160
    nob, nbase = L.particle_mesh("free_neutrons", NN, M["free_n"], 0.07, "ico")
    tob = L.streak_mesh("trails", NN, M["trail"])
    fob, fbase = L.particle_mesh("flashes", 40, M["flash"], 0.12, "ico")
    parts["neutrons"] = [nob, tob]
    parts["flashes"] = [fob]
    # each neutron: a polyline path with times (birth .. death); absorbed at the end (flash) or leaves
    paths = []                 # (pts (k,3), times (k,), absorb_flash)
    nuclei = []                # dict(ob_a, ob_b, pos, t_split, dir)
    absorbers = []             # (obj, t_absorbed or None)

    def add_nucleus(pos, t_split=None, d=(1, 0, 0), seed=1):
        a = nucleus(f"nuc{len(nuclei)}a", M, 22, 0.42, seed)
        b = nucleus(f"nuc{len(nuclei)}b", M, 20, 0.40, seed + 50)
        dd = Vector(d).normalized()
        nuclei.append(dict(a=a, b=b, pos=Vector(pos), t=t_split, d=dd))
        return nuclei[-1]

    def split_neutrons(pos, t0, dirs, speed=6.0, until=None, ends=None):
        for k, d in enumerate(dirs):
            if ends and ends[k] is not None:
                e, te = ends[k]
                paths.append((np.array([tuple(pos), tuple(e)]), np.array([t0, te]), True))
            else:
                d = Vector(d).normalized()
                L_ = speed * (until or 6.0)
                paths.append((np.array([tuple(pos), tuple(pos + d * L_)]), np.array([t0, t0 + (until or 6.0)]), False))
    S = L.SECONDS
    if mode == "fission":
        A = add_nucleus((-1.6, 0, 0), 0.25 * S, (0.3, 0, 1), 1)
        B = add_nucleus((2.2, 0.4, 0.6), 0.68 * S, (-0.2, 0, 1), 7)
        paths.append((np.array([(-9.0, 0, 0), (-1.6, 0, 0)]), np.array([0.25 * S - 1.0, 0.25 * S]), True))
        tA, tB = A["t"], B["t"]
        split_neutrons(A["pos"], tA, [(-0.4, -0.3, 1), (0.2, 0.6, -1), None], ends=[None, None, (B["pos"], tB)])
        split_neutrons(B["pos"], tB, [(0.6, -0.2, 1), (1, 0.4, -0.6), (0.3, -0.7, -0.2)])
        anchors.update({"uranium": tuple(A["pos"] + Vector((0, 0, 0.5))), "neutron": (-4.5, 0, 0.15), "second": tuple(B["pos"] + Vector((0, 0, 0.5)))})
    elif mode == "chain":
        gens = [[Vector((-4.0, 0, 0))]]
        times = [0.12 * S]
        nid = 0
        paths.append((np.array([(-11.0, 0, 0), tuple(gens[0][0])]), np.array([times[0] - 1.0, times[0]]), True))
        add_nucleus(gens[0][0], times[0], (0.2, 0, 1), 1)
        for g in range(1, 4):
            prev = gens[-1]
            new = []
            tg = times[-1] + 0.22 * S
            for p in prev:
                for k in range(2):
                    q = p + Vector((2.6, rng.uniform(-1.0, 1.0), (k - 0.5) * 2.4 * (1.25 ** (g - 1)) + rng.uniform(-0.3, 0.3)))
                    new.append(q)
                    add_nucleus(q, tg, (rng.uniform(-1, 1), 0, 1), 10 + nid)
                    nid += 1
                    paths.append((np.array([tuple(p), tuple(q)]), np.array([times[-1], tg]), True))
                # a third neutron flies off
                split_neutrons(p, times[-1], [(rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))])
            gens.append(new)
            times.append(tg)
        for p in gens[-1]:
            split_neutrons(p, times[-1], [(1, rng.uniform(-1, 1), rng.uniform(-1, 1)) for _ in range(2)])
        anchors["uranium"] = tuple(gens[0][0] + Vector((0, 0, 0.6)))
    elif mode == "moderate":
        # part 1: a fast neutron passes a nucleus (miss); part 2: through graphite, slowed, caught
        U1 = add_nucleus((-3.0, 0, 1.8), None, (0, 0, 1), 3)
        paths.append((np.array([(-12, 0, 2.6), (8, 0, 2.6)]), np.array([0.0, 0.32 * S]), False))
        # graphite: three hexagonal sheets of carbon (between x = -1 and 3), bounces at their atoms
        C = []
        for layer, xl in enumerate((-0.4, 0.9, 2.2)):
            for a in range(-5, 6):
                for b in range(-3, 4):
                    yy = a * 0.42 + (b % 2) * 0.21
                    zz = b * 0.364 - 0.8
                    C.append((xl, yy, zz))
        C = np.array(C)
        cob = L.particle_mesh("carbon_atoms", len(C), M["carbon"], 0.13, "ico")
        L.set_particles(cob[0], cob[1], C)
        parts["graphite"] = [cob[0]]
        anchors["graphite"] = (0.9, -0.3, 0.6)
        pts = [(-11.0, 0, -0.3), (-0.4, -0.21, -0.43), (0.9, 0.21, -1.16), (2.2, 0.0, -0.07), (0.9, -0.21, 0.66), (2.2, 0.0, 1.02)]
        U2 = add_nucleus((4.6, 0, 0.6), None, (0, 0, 1), 9)
        pts.append((4.6, 0, 0.6))
        # speed drops ~ 30% per bounce: segment times grow
        t = 0.38 * S
        times = [t]
        sp = 26.0
        for k in range(1, len(pts)):
            dl = (Vector(pts[k]) - Vector(pts[k - 1])).length
            t += dl / sp
            times.append(t)
            if k >= 1:
                sp *= 0.62
        U2["t"] = times[-1]
        paths.append((np.array(pts), np.array(times), True))
        split_neutrons(U2["pos"], U2["t"], [(0.5, -0.5, 1), (1, 0.4, -0.8), (0.2, 0.9, 0.1)], speed=4.0)
        anchors.update({"uranium": tuple(U1["pos"] + Vector((0, 0, 0.6))), "fast": (-6.0, 0, 2.75)})
    elif mode in ("water", "xenon"):
        # a region of molecules / atoms between x = -2 and 2; neutrons stream across from the left
        NM = 90
        mp = np.stack([rng.uniform(-2.2, 2.2, NM), rng.uniform(-1.2, 1.2, NM), rng.uniform(-1.8, 1.8, NM)], 1)
        mol = []
        if mode == "water":
            for i, p in enumerate(mp):
                o = L.uv_sphere(f"O{i}", (0, 0, 0), 0.16, M["oxygen"], seg=16, rings=8)
                h1 = L.uv_sphere(f"H{i}a", (0.15, 0.0, 0.1), 0.09, M["hydrogen"], seg=12, rings=6)
                h2 = L.uv_sphere(f"H{i}b", (-0.15, 0.0, 0.1), 0.09, M["hydrogen"], seg=12, rings=6)
                m_ = L.join([o, h1, h2], f"water_{i}")
                m_.rotation_euler = tuple(rng.uniform(0, 6.3, 3))
                mol.append(m_)
            parts["molecules"] = mol
            anchors["water"] = (0.0, -1.3, 1.9)
        else:
            for i, p in enumerate(mp):
                mol.append(L.uv_sphere(f"Xe{i}", (0, 0, 0), 0.26, M["xenon"], seg=20, rings=10))
            parts["xenon"] = mol
            anchors["xenon"] = (0.0, -1.3, 1.9)
            # fuel nuclei in the background (they split when a neutron gets through)
            for k in range(5):
                add_nucleus((3.6 + 0.4 * (k % 2), rng.uniform(-1, 1), -2.0 + k * 1.0), None, (0, 0, 1), 30 + k)
        order = rng.permutation(NM) / NM
        spread = np.stack([rng.normal(0, 1, NM) * 3.5, rng.normal(0, 1, NM) * 1.5, rng.normal(0, 1, NM) * 3.0], 1)
        # neutrons: straight lines from the left; each is caught by the molecule nearest its line if that molecule is
        # "present" and close (decided per frame, so the count follows the steam / xenon level)
        NL = 46
        lz = rng.uniform(-1.7, 1.7, NL)
        ly = rng.uniform(-1.0, 1.0, NL)
        lt0 = rng.uniform(-0.5, S, NL)
        lsp = 7.0
        catch = []
        for i in range(NL):
            d = np.hypot(mp[:, 1] - ly[i], mp[:, 2] - lz[i])
            j = int(np.argmin(d + rng.uniform(0, 0.25, NM)))
            catch.append((j, mp[j, 0]))
        state = dict(lz=lz, ly=ly, lt0=lt0, lsp=lsp, catch=catch, mp=mp, mol=mol, order=order, spread=spread, mode=mode)
    nuc_objs = [o for n in nuclei for o in (n["a"], n["b"])]
    if nuc_objs:
        parts["nuclei"] = nuc_objs
    for k in parts:
        free[k] = "a diagram at the scale of atoms: nothing rests on anything"
        embed[k] = "diagram"

    def _anim(s, t):
        tl = t - L.T0
        # nuclei: whole until split, then the two fragments fly apart back to back and fade on
        for n in nuclei:
            if n["t"] is None or tl < n["t"]:
                n["a"].location = n["pos"]
                n["b"].location = n["pos"] + Vector((0.0, 0.0, 0.0))
                n["a"].scale = n["b"].scale = (1, 1, 1)
                # whole nucleus: draw b nested inside a (a slightly larger cluster) - offset so both show as one ball
                n["b"].location = n["pos"] + n["d"] * 0.12
                n["a"].location = n["pos"] - n["d"] * 0.12
            else:
                u = tl - n["t"]
                off = n["d"] * (0.12 + 3.2 * u / (1 + 0.6 * u))
                n["a"].location = n["pos"] - off
                n["b"].location = n["pos"] + off
                n["a"].rotation_euler = (0.0, 2.0 * u, 0.0)
                n["b"].rotation_euler = (0.0, -2.2 * u, 0.0)
        P_, T_ = np.zeros((NN, 3)), np.zeros((NN, 3))
        sc = np.zeros(NN)
        fl, fsc = np.zeros((40, 3)), np.zeros(40)
        k = 0
        f = 0
        for pts, times, absorb in paths:
            if k >= NN:
                break
            if times[0] <= tl <= times[-1]:
                i = int(np.searchsorted(times, tl, side="right") - 1)
                i = min(i, len(times) - 2)
                u = (tl - times[i]) / max(1e-6, times[i + 1] - times[i])
                p = pts[i] + (pts[i + 1] - pts[i]) * u
                spd = np.linalg.norm(pts[i + 1] - pts[i]) / max(1e-6, times[i + 1] - times[i])
                back = (pts[i + 1] - pts[i]) / max(1e-6, np.linalg.norm(pts[i + 1] - pts[i]))
                tail = p - back * min(spd * 0.06, np.linalg.norm(p - pts[i]) + 1e-6)
                P_[k], T_[k], sc[k] = p, tail, 1.0
                k += 1
            elif absorb and 0 <= tl - times[-1] < 0.25 and f < 40:
                fl[f], fsc[f] = pts[-1], 1.0 - (tl - times[-1]) / 0.25
                f += 1
        if mode in ("water", "xenon"):
            st = state
            frac = trk["steam"](s) if mode == "water" else 1.0
            amount = 1.0 if mode == "water" else trk["xenon"](s)
            burn_ = trk["burn"](s)
            # molecules: present ones jiggle in place; steam spreads them out (fewer per volume in view)
            for i, o in enumerate(st["mol"]):
                present = st["order"][i] < amount
                pos = st["mp"][i] + st["spread"][i] * frac
                pos = pos + 0.03 * np.array([math.sin(t * 3 + i), math.cos(t * 2.3 + i * 1.7), math.sin(t * 2.7 + i * 0.7)])
                o.location = tuple(pos)
                o.hide_render = bool(not present)
            for i in range(len(st["lz"])):
                if k >= NN:
                    break
                x0 = -9.0 + (tl - st["lt0"][i]) * st["lsp"]
                if x0 < -9.0 or x0 > 9.0:
                    continue
                j, xc = st["catch"][i]
                mpos = st["mp"][j] + st["spread"][j] * frac
                present = st["order"][j] < amount
                close = math.hypot(mpos[1] - st["ly"][i], mpos[2] - st["lz"][i]) < 0.45
                caught = present and close and (i % 3 != 0 or mode == "xenon")
                if caught and x0 > mpos[0]:
                    dt = (x0 - mpos[0]) / st["lsp"]
                    if dt < 0.25 and f < 40:
                        fl[f], fsc[f] = mpos, 1.0 - dt / 0.25
                        f += 1
                    if mode == "xenon" and burn_ > 0.5:
                        st["mol"][j].hide_render = bool(st["mol"][j].hide_render or dt > 0.1)
                    continue
                p = np.array([x0, st["ly"][i], st["lz"][i]])
                P_[k], T_[k], sc[k] = p, p - np.array([0.42, 0, 0]), 1.0
                k += 1
        L.set_particles(nob, nbase, P_, sc)
        L.set_streaks(tob, T_, P_, 0.025 * sc)
        L.set_particles(fob, fbase, fl, fsc)
    anim.append(_anim)

    def _env():
        L.hide_studio()
        L.world_grad("#10161d", "#040506", strength=0.5)
        L.light("key_a", "AREA", (-6, -10, 8), (0, 0, 0), 2600, "#fff1e2", size=6)
        L.light("fill_a", "AREA", (8, -8, -2), (0, 0, 0), 700, "#dce8ff", size=8)
        L.light("rim_a", "AREA", (0, 9, 6), (0, 0, 0), 1500, "#e8eef8", size=5)
    return L.finish(parts, anchors, {}, anim, after=[_env], free=free, ground=[], floor_z=None, embed_ok=embed,
                    self_group={k: "diagram" for k in parts}, clip=(0.05, 200.0))
