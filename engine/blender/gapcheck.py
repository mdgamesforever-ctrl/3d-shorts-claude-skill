"""No-floating-parts check (runs INSIDE Blender; make_short.py --gapcheck calls it).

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
Exit code 1 when anything floats, so a render can refuse to start.  Free parts are listed with their reason, so a human
can see what was exempted and why.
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
    a = {"project": None, "shots": "", "tol": "0.01", "out": "", "timing": ""}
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
    ev.to_mesh_clear()
    return V, P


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
        V, Pl = world_mesh(o, dg)
        if not V or not Pl:
            continue
        A = np.array([tuple(v) for v in V])
        objs.append({"o": o, "name": o.name, "part": part_of.get(o.name, "studio" if o.name.startswith("Studio_") else "?"),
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
        for x, y in ((a, b), (b, a)):
            V = x["V"]
            idx = range(0, len(V), max(1, len(V) // 4000))
            lo, hi = y["lo"] - tol, y["hi"] + tol
            for i in idx:
                v = V[i]
                if lo[0] <= v[0] <= hi[0] and lo[1] <= v[1] <= hi[1] and lo[2] <= v[2] <= hi[2]:
                    if y["bvh"].find_nearest(v, tol)[0] is not None:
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
    return floating, exempt


def main():
    a = parse_args()
    project = os.path.abspath(a["project"])
    cfg = json.load(open(os.path.join(project, "shots.json")))
    tol = float(a["tol"])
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
            bad += 1 if report[shot["id"]]["floating"] else 0
            continue
        seen[key] = shot["id"]
        res = {"floating": [], "exempt": {}}
        for s in (0.0, 1.0):
            hero = build_scene(cfg, project, shot, float(t["start"]), float(t["seconds"]), s)
            fl, ex = check(hero, tol)
            for f in fl:
                f["at"] = s
            res["floating"] += fl
            res["exempt"].update(ex)
        report[shot["id"]] = res
        if res["floating"]:
            bad += 1
        msg = "OK" if not res["floating"] else f"FLOATING ({len(res['floating'])} unsupported group(s))"
        print(f"gapcheck [{shot['id']}] {msg}" + (f"  (free: {', '.join(res['exempt'])})" if res["exempt"] else ""), flush=True)
        for f in res["floating"][:12]:
            gb = f"{f['gap_below_m'] * 100:.1f} cm above {f['surface_below']}" if f["gap_below_m"] is not None else "nothing below"
            print(f"    s={f['at']:.0f} {f['n_objects']} object(s) [{', '.join(f['parts'])[:90]}] lowest {f['object']} "
                  f"z {f['lowest'][2]:.3f}: {gb}", flush=True)
    if a["out"]:
        json.dump(report, open(a["out"], "w"), indent=1)
    print(f"gapcheck: {len(report)} shots, {bad} with floating parts (tolerance {tol * 100:.1f} cm)", flush=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
