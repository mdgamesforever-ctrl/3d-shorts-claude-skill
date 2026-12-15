"""No-floating-parts + no-clipping check (runs INSIDE Blender; make_short.py runs it before every render).

  blender -b --factory-startup -P gapcheck.py -- --project projects/<slug> [--shots s01,s02] [--tol 0.01] [--out report.json]
          [--timing out/<slug>/timing.json]

Every shot's scene is built exactly as shots.py builds it (hero + hero_args, studio, the hero's own environment) at the
start (s = 0) and the end (s = 1) of the shot.  Then, for every visible mesh object:
  1. touching: two objects touch when their surfaces intersect or come within --tol (1 cm) of each other;
  2. support: objects that touch form groups; a group is supported when it contains a ground object - the studio floor
     (when it is visible), or a hero part listed in hero["ground"] (sea surface, seafloor, asphalt) - or a part listed in
     hero["free"] (part -> reason: a submerged sub is neutrally buoyant, marine snow drifts, diagram arrows are graphics);
  3. an unsupported group is FLOATING: the report names its parts, its lowest object and point, and the gap from that
     point straight down to the first surface outside the group (or "nothing below").
Intersection (clipping) check, on the same scenes: for every two separate objects whose bounds overlap, points are
sampled over each one's surface (vertices, face centres and an even grid on large faces, inside the shared region) and
tested against the other object (nearest surface + its normal: behind the surface = inside).  The deepest point of one
object inside the other is the pair's penetration.  More than --clip_tol (2 cm) is CLIPPING: walls through a hull, a
deckhouse sunk into a deck, a post through a boat.  Shallow contact (a window set 1 cm into its wall, a foot on the
floor) is attachment, not clipping.  Parts that are meant to be inside something are listed in the hero's
"embed_ok" (part -> reason): the sea surface (hulls float in it), sediment (wreckage sinks into it).
Moving objects: the first and the last frame of a shot get the full check (every object).  In between, every 10th frame
(the frames shots.py renders at 30 fps) is checked too, but only for the objects that move in that shot - any object
whose shape, position or visibility differs from the first frame.  Objects that move together as one rigid body (a
ship riding the swell: hull, deckhouses and mast share one motion) are not re-checked against each other, only against
everything else.  A part listed in the hero's "self_group" (part -> reason: carbon layers separating, a hull collapsing)
deforms on purpose: its objects are checked against OTHER objects only, never against each other.
Exit code 1 when anything floats or clips, so a render can refuse to start.  Exempt parts are listed with their reason,
so a human can see what was exempted and why.  --cache <file> keeps each shot's result keyed on the hero code, the
engine code, the shot and its timing, so an unchanged shot is not checked again.
"""
import bpy, os, sys, json, math, hashlib, importlib.util
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "props"))
import studio as S


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = {"project": None, "shots": "", "tol": "0.01", "clip_tol": "0.02", "out": "", "timing": "", "cache": "", "every": "10"}
    for i in range(0, len(argv) - 1, 2):
        a[argv[i].lstrip("-")] = argv[i + 1]
    return a


def load_hero(spec, project_dir, shot_args, t0, seconds):
    sys.argv = [sys.argv[0], "--", "--t0", str(t0), "--seconds", str(seconds)]      # heroes read their shot clock here
    path = spec["script"] if os.path.isabs(spec.get("script", "")) else os.path.join(project_dir, spec["script"]) \
        if "script" in spec else os.path.join(HERE, "props", spec["module"] + ".py")
    sp = importlib.util.spec_from_file_location("hero_mod", path)
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return mod.build(**{**spec.get("args", {}), **(shot_args or {})})


def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.node_groups, bpy.data.curves):
        for d in list(coll):
            try:
                coll.remove(d)
            except Exception:
                pass


def world_mesh(o, dg):
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    mw = o.matrix_world
    V = [mw @ v.co for v in me.vertices]
    P = [tuple(p.vertices) for p in me.polygons]
    me.calc_loop_triangles()
    T = np.array([tuple(t.vertices) for t in me.loop_triangles], dtype=np.int64).reshape(-1, 3)
    ev.to_mesh_clear()
    return V, P, T


def build_scene(cfg, project, shot, t0, seconds, s):
    clear_scene()
    hero = load_hero(cfg["hero"], project, shot.get("hero_args"), t0, seconds)
    anim = hero.get("animate")
    if anim:
        import inspect
        if len(inspect.signature(anim).parameters) < 2:
            anim = (lambda f: (lambda s_, t_: f(s_)))(hero["animate"])
        anim(0.0, t0)
    all_objs = [o for v in hero["parts"].values() for o in v]
    P = S.hero_points(all_objs)
    floor_z = float(hero["floor_z"]) if hero.get("floor_z") is not None else float(P[:, 2].min()) - 0.08
    land = cfg.get("format") == "landscape"
    S.build_studio("16:9" if land else "9:16", res=(320, 180) if land else (180, 320), samples=1, floor_z=floor_z)
    if hero.get("after_studio"):
        hero["after_studio"]()
    hero["_anim"] = anim
    if anim:
        anim(s, t0 + s * seconds)
    bpy.context.view_layer.update()
    return hero


def records(hero, dg):
    """Every visible solid object as a record: world vertices, triangles, bounds, BVH, plus its local shape and matrix
    (to tell later frames whether it moved, and whether it moved rigidly)."""
    part_of = {o.name: nm for nm, v in hero["parts"].items() for o in v}
    recs = {}
    for o in bpy.context.scene.objects:
        if o.type not in ("MESH", "CURVE") or o.hide_render or o.hide_get():
            continue
        if o.name.startswith("Studio_") and o.name != "Studio_cyc":
            continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        L = np.empty(len(me.vertices) * 3, np.float64)
        me.vertices.foreach_get("co", L)
        L = L.reshape(-1, 3)
        P = [tuple(p.vertices) for p in me.polygons]
        me.calc_loop_triangles()
        T = np.array([tuple(t.vertices) for t in me.loop_triangles], dtype=np.int64).reshape(-1, 3)
        ev.to_mesh_clear()
        if not len(L) or not P:
            continue
        M = np.array(o.matrix_world)
        A = L @ M[:3, :3].T + M[:3, 3]
        V = [Vector(v) for v in A]
        recs[o.name] = {"o": o, "name": o.name, "T": T, "P": P, "L": L, "M": M,
                        "part": part_of.get(o.name, "studio" if o.name.startswith("Studio_") else "?"),
                        "V": V, "A": A, "lo": A.min(0), "hi": A.max(0), "bvh": BVHTree.FromPolygons(V, P, epsilon=0.0)}
    return recs


def near(a, b, tol):
    """Do two objects touch (surfaces intersect or come within tol)?"""
    if np.any(a["lo"] - tol > b["hi"]) or np.any(b["lo"] - tol > a["hi"]):
        return False
    if a["bvh"].overlap(b["bvh"]):
        return True
    for x, y in ((a, b), (b, a)):                         # vertices AND an even grid over the faces (two flat faces
        lo, hi = y["lo"] - tol, y["hi"] + tol             # resting on each other may have no corner over the other)
        for q in _samples(x, lo, hi, cap=6000):
            if y["bvh"].find_nearest(Vector(q), tol)[0] is not None:
                return True
    return False


def support(hero, recs, edges, focus=None):
    """Groups of touching objects; report every unsupported group (only those holding a `focus` object if given)."""
    free = hero.get("free", {}) or {}
    ground_parts = set(hero.get("ground", []) or [])
    names = list(recs)
    idx = {n: i for i, n in enumerate(names)}
    parent = list(range(len(names)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b in edges:
        if a in idx and b in idx:
            ra, rb = find(idx[a]), find(idx[b])
            if ra != rb:
                parent[ra] = rb
    groups = {}
    for n in names:
        groups.setdefault(find(idx[n]), []).append(recs[n])
    floating, exempt = [], {}
    for g in groups.values():
        if focus is not None and not any(x["name"] in focus for x in g):
            continue
        if any(x["name"] == "Studio_cyc" or x["part"] in ground_parts for x in g):
            continue
        fr = [x["part"] for x in g if x["part"] in free]
        if fr:
            exempt.setdefault(fr[0], free[fr[0]])
            continue
        gset = {x["name"] for x in g}
        low = min(g, key=lambda x: float(x["lo"][2]))
        A = low["A"]
        k = int(np.argmin(A[:, 2]))
        p = Vector(A[k]) - Vector((0, 0, 1e-4))
        best = None
        for y in recs.values():                           # the surface straight under the group's lowest point
            if y["name"] in gset:
                continue
            hit = y["bvh"].ray_cast(p, Vector((0, 0, -1)))
            if hit[0] is not None and (best is None or hit[3] < best[0]):
                best = (hit[3], y["name"])
        floating.append({"object": low["name"], "part": low["part"], "lowest": [round(float(c), 3) for c in A[k]],
                         "gap_below_m": round(best[0], 3) if best else None, "surface_below": best[1] if best else None,
                         "n_objects": len(g), "parts": sorted({x["part"] for x in g}),
                         "objects": [x["name"] for x in g][:40]})
    return floating, exempt


def _samples(x, lo, hi, cap=30000):
    """Points on object x's surface inside the box lo..hi: vertices, triangle centres, and an even barycentric grid on
    triangles bigger than the spacing (spacing grows with the area so a pair never costs more than `cap` points)."""
    A, T = x["A"], x["T"]
    if not len(T):
        return A[np.all((A >= lo) & (A <= hi), axis=1)]
    P0, P1, P2 = A[T[:, 0]], A[T[:, 1]], A[T[:, 2]]
    tlo = np.minimum(np.minimum(P0, P1), P2)
    thi = np.maximum(np.maximum(P0, P1), P2)
    keep = np.all((thi >= lo) & (tlo <= hi), axis=1)
    P0, P1, P2 = P0[keep], P1[keep], P2[keep]
    if not len(P0):
        return np.zeros((0, 3))
    area = 0.5 * np.linalg.norm(np.cross(P1 - P0, P2 - P0), axis=1)
    sp = max(0.02, math.sqrt(area.sum() / cap))
    pts = [P0, (P0 + P1 + P2) / 3]
    big = np.nonzero(area > sp * sp)[0]
    for i in big[:20000]:
        n = min(400, int(math.ceil(math.sqrt(area[i]) / sp)) + 1)
        u, v = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n))
        m = (u + v) <= 1.0
        u, v = u[m], v[m]
        pts.append(P0[i] + np.outer(u, P1[i] - P0[i]) + np.outer(v, P2[i] - P0[i]))
    Q = np.vstack(pts)
    return Q[np.all((Q >= lo) & (Q <= hi), axis=1)]


RAY_DIRS = [Vector(d).normalized() for d in ((0.31, 0.52, 0.79), (-0.67, 0.23, -0.71), (0.12, -0.93, 0.35))]


def _inside_parity(bvh, v):
    """Ray crossing count in three skew directions: inside a closed surface when most of them cross it an odd number
    of times (a point on a flush face or a mesh with a small hole cannot fool all three)."""
    odd = 0
    for d in RAY_DIRS:
        o, n = v + d * 1e-4, 0
        for _ in range(64):
            hit = bvh.ray_cast(o, d)
            if hit[0] is None:
                break
            n += 1
            o = hit[0] + d * 1e-4
        odd += n % 2
    return odd >= 2


def _depth(x, y, lo, hi, tol=0.0, cap=12000):
    """Deepest point of x's surface inside y (metres) and where it is.  A point counts as inside when it lies clearly
    behind y's nearest surface (not beside a flush face) and the ray crossing count agrees."""
    best, where = 0.0, None
    bvh = y["bvh"]
    for q in _samples(x, lo, hi, cap):
        v = Vector(q)
        loc, nrm, _, d = bvh.find_nearest(v)
        if loc is None or d <= max(best, tol):
            continue
        if (v - loc).dot(nrm) < -0.3 * d and _inside_parity(bvh, v):
            best, where = d, q
    return best, where


def clip_pairs(hero, recs, pairs, tol):
    """Penetration test on the given pairs of object names."""
    part_ok = dict(hero.get("embed_ok", {}) or {})
    for k_, why in (hero.get("free", {}) or {}).items():  # particles and diagram graphics are not solid objects
        if k_ in ("snow", "arrows", "sphere_arrows"):
            part_ok.setdefault(k_, why)
    selfg = hero.get("self_group", {}) or {}
    clipping, exempt = [], {}
    for an, bn in pairs:
        a, b = recs[an], recs[bn]
        lo, hi = np.maximum(a["lo"], b["lo"]), np.minimum(a["hi"], b["hi"])
        if np.any(lo > hi):
            continue
        ex = [p for p in (a["part"], b["part"]) if p in part_ok]
        if ex:
            exempt.setdefault(ex[0], part_ok[ex[0]])
            continue
        if a["part"] == b["part"] and a["part"] in selfg:   # deforms on purpose: not checked against itself
            exempt.setdefault(a["part"], selfg[a["part"]])
            continue
        d1, w1 = _depth(a, b, lo, hi, tol)
        d2, w2 = _depth(b, a, lo, hi, tol)
        d, w, inner, outer = (d1, w1, a, b) if d1 >= d2 else (d2, w2, b, a)
        if d > tol:
            clipping.append({"object": inner["name"], "part": inner["part"], "inside": outer["name"],
                             "inside_part": outer["part"], "depth_m": round(d, 3),
                             "at": [round(float(c), 2) for c in w]})
    clipping.sort(key=lambda c: -c["depth_m"])
    return clipping, exempt


def check_shot(cfg, project, shot, t0, seconds, tol, ctol, every=10, fps=30):
    """Full check at the first and last frame; every `every` frames in between, only the objects that moved."""
    hero = build_scene(cfg, project, shot, t0, seconds, 0.0)
    anim = hero["_anim"]
    n = max(2, int(round(seconds * fps)))
    frames = sorted(set(list(range(0, n, every)) + [n - 1])) if anim else [0]
    res = {"floating": [], "exempt": {}, "clipping": [], "clip_exempt": {}, "frames": frames, "moving": []}
    base, base_edges, moving_all = None, set(), set()
    selfg = hero.get("self_group", {}) or {}

    def one_body(x, y, recs):                             # objects of one self_group part: one body, never tested
        return recs[x]["part"] == recs[y]["part"] and recs[x]["part"] in selfg
    for k in frames:
        s = k / (n - 1)
        if anim:
            anim(s, t0 + k / fps)
            bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        recs = records(hero, dg)
        names = list(recs)
        full = k == frames[0] or k == frames[-1]
        if base is None:                                  # first frame: everything, and remember who touched whom
            base = recs
            pairs = [(names[i], names[j]) for i in range(len(names)) for j in range(i + 1, len(names))]
            base_edges = {pr for pr in pairs if one_body(*pr, recs) or near(recs[pr[0]], recs[pr[1]], tol)}
            pairs = [pr for pr in pairs if not one_body(*pr, recs)]
            edges, moved = base_edges, set()
        else:
            moved, rigid = set(), {}
            for nm, r in recs.items():                    # what moved since the first frame, and how
                b = base.get(nm)
                if b is None or len(b["L"]) != len(r["L"]):
                    moved.add(nm)
                    continue
                shape_same = np.abs(b["L"] - r["L"]).max() < 1e-6
                if shape_same and np.abs(b["M"] - r["M"]).max() < 1e-7:
                    continue
                moved.add(nm)
                if shape_same:                            # rigid move: key = the transform delta
                    D = r["M"] @ np.linalg.inv(b["M"])
                    rigid[nm] = tuple(np.round(D, 5).ravel())
            moved |= {nm for nm in base if nm not in recs and nm in moving_all}
            moving_all |= moved

            def same_body(x, y):
                return x in rigid and y in rigid and rigid[x] == rigid[y]
            pairs = [(names[i], names[j]) for i in range(len(names)) for j in range(i + 1, len(names))
                     if (names[i] in moved or names[j] in moved) and not same_body(names[i], names[j])
                     and not one_body(names[i], names[j], recs)]
            edges = {pr for pr in base_edges if pr[0] in recs and pr[1] in recs
                     and not ((pr[0] in moved or pr[1] in moved) and not same_body(*pr) and not one_body(*pr, recs))}
            edges |= {pr for pr in pairs if near(recs[pr[0]], recs[pr[1]], tol)}
            # a self_group part that changes (or appears) mid-shot is still one body, as on the first frame
            edges |= {(names[i], names[j]) for i in range(len(names)) for j in range(i + 1, len(names))
                      if (names[i] in moved or names[j] in moved) and one_body(names[i], names[j], recs)}
            if full:                                      # last frame: the full clipping check again
                pairs = [(names[i], names[j]) for i in range(len(names)) for j in range(i + 1, len(names))
                         if not one_body(names[i], names[j], recs)]
        fl, ex = support(hero, recs, edges, focus=None if full else moved)
        cl, cex = clip_pairs(hero, recs, pairs, ctol)
        for f in fl:
            f["at"], f["frame"] = round(s, 3), k
        for c in cl:
            c["s"], c["frame"] = round(s, 3), k
        res["floating"] += fl
        res["exempt"].update(ex)
        res["clipping"] += cl
        res["clip_exempt"].update(cex)
    res["moving"] = sorted(moving_all)[:60]
    res["clip_exempt"].update({k_: v for k_, v in selfg.items() if any(o.name in base for o in hero["parts"].get(k_, []))})
    return res


def main():
    a = parse_args()
    project = os.path.abspath(a["project"])
    cfg = json.load(open(os.path.join(project, "shots.json")))
    tol, ctol = float(a["tol"]), float(a["clip_tol"])
    want = [x for x in a["shots"].split(",") if x]
    tm = {}
    if a["timing"] and os.path.exists(a["timing"]):
        tm = {x["id"]: x for x in json.load(open(a["timing"]))["shots"]}
    report, bad, seen = {}, 0, {}
    cache = json.load(open(a["cache"])) if a["cache"] and os.path.exists(a["cache"]) else {}
    hspec = cfg["hero"]
    hpath = (hspec["script"] if os.path.isabs(hspec.get("script", "")) else os.path.join(project, hspec["script"])) \
        if "script" in hspec else os.path.join(HERE, "props", hspec.get("module", "") + ".py")
    extra = sorted(os.path.join(project, f) for f in os.listdir(project)          # hero split over several modules
                   if f.endswith(".py") and not f.startswith("make_")) if "script" in hspec else []
    code = b"".join(open(f, "rb").read() for f in [hpath, os.path.abspath(__file__), os.path.join(HERE, "studio.py")] + extra
                    if os.path.exists(f))
    code += json.dumps([hspec, cfg.get("format"), tol, ctol, a["every"]], sort_keys=True).encode()
    for shot in cfg["shots"]:
        if want and shot["id"] not in want:
            continue
        t = tm.get(shot["id"], {"start": 0.0, "seconds": 4.0})
        key = json.dumps(shot.get("hero_args", {}), sort_keys=True) + f"|{t['start']:.2f}|{t['seconds']:.2f}"
        if key in seen:                                   # same set + same moment: same answer
            report[shot["id"]] = dict(report[seen[key]], same_as=seen[key])
            bad += 1 if (report[shot["id"]]["floating"] or report[shot["id"]]["clipping"]) else 0
            continue
        seen[key] = shot["id"]
        ckey = hashlib.sha1(code + json.dumps(shot, sort_keys=True).encode()
                            + f"{t['start']:.3f}|{t['seconds']:.3f}".encode()).hexdigest()
        if ckey in cache:
            res = dict(cache[ckey], cached=True)
        else:
            res = check_shot(cfg, project, shot, float(t["start"]), float(t["seconds"]), tol, ctol, int(a["every"]))
            cache[ckey] = res
            if a["cache"]:
                json.dump(cache, open(a["cache"], "w"))
        report[shot["id"]] = res
        if res["floating"] or res["clipping"]:
            bad += 1
        msg = "OK" if not res["floating"] else f"FLOATING ({len(res['floating'])} unsupported group(s))"
        msg += f"  [{len(res.get('frames', []))} frame(s), {len(res.get('moving', []))} moving object(s)"
        msg += ", cached]" if res.get("cached") else "]"
        print(f"gapcheck [{shot['id']}] {msg}" + (f"  (free: {', '.join(res['exempt'])})" if res["exempt"] else ""), flush=True)
        for f in res["floating"][:12]:
            gb = f"{f['gap_below_m'] * 100:.1f} cm above {f['surface_below']}" if f["gap_below_m"] is not None else "nothing below"
            print(f"    frame {f.get('frame', 0)} {f['n_objects']} object(s) [{', '.join(f['parts'])[:90]}] lowest {f['object']} "
                  f"z {f['lowest'][2]:.3f}: {gb}", flush=True)
        cmsg = "OK" if not res["clipping"] else f"CLIPPING ({len(res['clipping'])} pair(s))"
        print(f"clipcheck [{shot['id']}] {cmsg}" + (f"  (embedded on purpose: {', '.join(res['clip_exempt'])})" if res["clip_exempt"] else ""), flush=True)
        for c in res["clipping"][:15]:
            print(f"    frame {c.get('frame', 0)} {c['object']} ({c['part']}) is {c['depth_m'] * 100:.1f} cm inside {c['inside']} "
                  f"({c['inside_part']}) at {c['at']}", flush=True)
    if a["out"]:
        json.dump(report, open(a["out"], "w"), indent=1)
    print(f"gapcheck: {len(report)} shots, {bad} with floating or clipping parts (gap tolerance {tol * 100:.1f} cm, "
          f"clipping tolerance {ctol * 100:.1f} cm)", flush=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
