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
Exit code 1 when anything floats or clips, so a render can refuse to start.  Exempt parts are listed with their reason,
so a human can see what was exempted and why.
"""
import bpy, os, sys, json, math, importlib.util
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "props"))
import studio as S


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = {"project": None, "shots": "", "tol": "0.01", "clip_tol": "0.02", "out": "", "timing": ""}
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
    if anim:
        anim(s, t0 + s * seconds)
    bpy.context.view_layer.update()
    return hero


def check(hero, tol):
    dg = bpy.context.evaluated_depsgraph_get()
    part_of = {o.name: nm for nm, v in hero["parts"].items() for o in v}
    free = hero.get("free", {}) or {}
    ground_parts = set(hero.get("ground", []) or [])
    objs = []
    for o in bpy.context.scene.objects:
        if o.type not in ("MESH", "CURVE") or o.hide_render or o.hide_get():
            continue
        if o.name.startswith("Studio_") and o.name != "Studio_cyc":
            continue
        V, Pl, T = world_mesh(o, dg)
        if not V or not Pl:
            continue
        A = np.array([tuple(v) for v in V])
        objs.append({"o": o, "name": o.name, "T": T, "part": part_of.get(o.name, "studio" if o.name.startswith("Studio_") else "?"),
                     "V": V, "A": A, "lo": A.min(0), "hi": A.max(0), "bvh": BVHTree.FromPolygons(V, Pl, epsilon=0.0)})
    n = len(objs)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def near(a, b):
        if a["bvh"].overlap(b["bvh"]):
            return True
        for x, y in ((a, b), (b, a)):                     # vertices AND an even grid over the faces (two flat faces
            lo, hi = y["lo"] - tol, y["hi"] + tol         # resting on each other may have no corner over the other)
            for q in _samples(x, lo, hi, cap=6000):
                if y["bvh"].find_nearest(Vector(q), tol)[0] is not None:
                    return True
        return False

    for i in range(n):
        for j in range(i + 1, n):
            a, b = objs[i], objs[j]
            if np.any(a["lo"] - tol > b["hi"]) or np.any(b["lo"] - tol > a["hi"]):
                continue
            if find(i) != find(j) and near(a, b):
                parent[find(i)] = find(j)
    groups = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    floating, exempt = [], {}
    for g in groups.values():
        names = [objs[i] for i in g]
        if any(x["name"] == "Studio_cyc" or x["part"] in ground_parts for x in names):
            continue
        fr = [x["part"] for x in names if x["part"] in free]
        if fr:
            exempt.setdefault(fr[0], free[fr[0]])
            continue
        gset = {x["name"] for x in names}
        low = min(names, key=lambda x: float(x["lo"][2]))
        A = low["A"]
        k = int(np.argmin(A[:, 2]))
        p = Vector(A[k]) - Vector((0, 0, 1e-4))
        best = None
        for y in objs:                                    # the surface straight under the group's lowest point
            if y["name"] in gset:
                continue
            hit = y["bvh"].ray_cast(p, Vector((0, 0, -1)))
            if hit[0] is not None and (best is None or hit[3] < best[0]):
                best = (hit[3], y["name"])
        floating.append({"object": low["name"], "part": low["part"], "lowest": [round(float(c), 3) for c in A[k]],
                         "gap_below_m": round(best[0], 3) if best else None, "surface_below": best[1] if best else None,
                         "n_objects": len(names), "parts": sorted({x["part"] for x in names}),
                         "objects": [x["name"] for x in names][:40]})
    return floating, exempt, objs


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


def _depth(x, y, lo, hi, tol=0.0):
    """Deepest point of x's surface inside y (metres) and where it is.  A point counts as inside when it lies clearly
    behind y's nearest surface (not beside a flush face) and the ray crossing count agrees."""
    best, where = 0.0, None
    bvh = y["bvh"]
    for q in _samples(x, lo, hi):
        v = Vector(q)
        loc, nrm, _, d = bvh.find_nearest(v)
        if loc is None or d <= max(best, tol):
            continue
        if (v - loc).dot(nrm) < -0.3 * d and _inside_parity(bvh, v):
            best, where = d, q
    return best, where


def clip_check(hero, objs, tol):
    part_ok = dict(hero.get("embed_ok", {}) or {})
    for k_, why in (hero.get("free", {}) or {}).items():  # particles and diagram graphics are not solid objects
        if k_ in ("snow", "arrows", "sphere_arrows"):
            part_ok.setdefault(k_, why)
    clipping, exempt = [], {}
    n = len(objs)
    for i in range(n):
        for j in range(i + 1, n):
            a, b = objs[i], objs[j]
            lo, hi = np.maximum(a["lo"], b["lo"]), np.minimum(a["hi"], b["hi"])
            if np.any(lo > hi):
                continue
            ex = [p for p in (a["part"], b["part"]) if p in part_ok]
            if ex:
                exempt.setdefault(ex[0], part_ok[ex[0]])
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
        res = {"floating": [], "exempt": {}, "clipping": [], "clip_exempt": {}}
        for s in (0.0, 1.0):
            hero = build_scene(cfg, project, shot, float(t["start"]), float(t["seconds"]), s)
            fl, ex, objs = check(hero, tol)
            for f in fl:
                f["at"] = s
            res["floating"] += fl
            res["exempt"].update(ex)
            cl, cex = clip_check(hero, objs, ctol)
            for c in cl:
                c["s"] = s
            res["clipping"] += cl
            res["clip_exempt"].update(cex)
        report[shot["id"]] = res
        if res["floating"] or res["clipping"]:
            bad += 1
        msg = "OK" if not res["floating"] else f"FLOATING ({len(res['floating'])} unsupported group(s))"
        print(f"gapcheck [{shot['id']}] {msg}" + (f"  (free: {', '.join(res['exempt'])})" if res["exempt"] else ""), flush=True)
        for f in res["floating"][:12]:
            gb = f"{f['gap_below_m'] * 100:.1f} cm above {f['surface_below']}" if f["gap_below_m"] is not None else "nothing below"
            print(f"    s={f['at']:.0f} {f['n_objects']} object(s) [{', '.join(f['parts'])[:90]}] lowest {f['object']} "
                  f"z {f['lowest'][2]:.3f}: {gb}", flush=True)
        cmsg = "OK" if not res["clipping"] else f"CLIPPING ({len(res['clipping'])} pair(s))"
        print(f"clipcheck [{shot['id']}] {cmsg}" + (f"  (embedded on purpose: {', '.join(res['clip_exempt'])})" if res["clip_exempt"] else ""), flush=True)
        for c in res["clipping"][:15]:
            print(f"    s={c['s']:.0f} {c['object']} ({c['part']}) is {c['depth_m'] * 100:.1f} cm inside {c['inside']} "
                  f"({c['inside_part']}) at {c['at']}", flush=True)
    if a["out"]:
        json.dump(report, open(a["out"], "w"), indent=1)
    print(f"gapcheck: {len(report)} shots, {bad} with floating or clipping parts (gap tolerance {tol * 100:.1f} cm, "
          f"clipping tolerance {ctol * 100:.1f} cm)", flush=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
