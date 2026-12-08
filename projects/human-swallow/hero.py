"""Hero: human head and torso (X-ray) with a glowing food pipe (oesophagus), stomach and a ball of food that slides down.

Body mesh: Blender Studio "Human Base Meshes" bundle v1.4.1 (CC0), object GEO-body_male_stylized.  The bundle is NOT in
git: download it to .tmp/ (see brief.md).  The body is cut below the waist, scaled to ~3.2 units tall and centred.
The person faces -Y (camera az about -90 = straight on).  hero["animate"](s) moves the food ball and the squeeze ring.
"""
import math, os
import bpy, bmesh
import numpy as np
from mathutils import Vector
import kit
import studio as S

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BUNDLE = os.environ.get("HUMAN_BASE_MESHES", os.path.join(ROOT, ".tmp", "human-base-meshes-bundle-v1.4.1", "human_base_meshes_bundle.blend"))
OBJ = "GEO-body_male_stylized"
CUT = 0.50            # keep everything above this fraction of full height (just below the navel)
TALL = 3.2            # scene units, cut body


def emit_mat(name, hexcol, strength, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    c = kit.hexlin(hexcol)
    p.inputs["Base Color"].default_value = c
    p.inputs["Emission Color"].default_value = c
    p.inputs["Emission Strength"].default_value = strength
    p.inputs["Roughness"].default_value = 0.35
    if alpha < 1.0:
        p.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            pass
    return m


def curve_to_mesh(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    new = bpy.data.objects.new(ob.name + "_m", me)
    bpy.context.scene.collection.objects.link(new)
    bpy.data.objects.remove(ob)
    return new


def tube_along(pts, r, name, material):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (p.x, p.y, p.z, 1.0)
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    cu.materials.append(material)
    ob = curve_to_mesh(ob)
    ob.data.shade_smooth()
    return ob


def load_body():
    if not os.path.exists(BUNDLE):
        raise SystemExit(f"Human Base Meshes bundle missing: {BUNDLE} (see projects/human-swallow/brief.md)")
    with bpy.data.libraries.load(BUNDLE) as (src, dst):
        dst.objects = [OBJ]
    ob = dst.objects[0]
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))      # modifiers (subsurf) applied
    me.transform(ob.matrix_world)
    body = bpy.data.objects.new("body", me)
    bpy.context.scene.collection.objects.link(body)
    bpy.data.objects.remove(ob)
    me.materials.clear()
    me.materials.append(kit.mat("steel"))
    return body


def build():
    body = load_body()
    V = np.array([v.co[:] for v in body.data.vertices])
    z0, z1 = V[:, 2].min(), V[:, 2].max()
    H = z1 - z0
    zc = z0 + CUT * H
    # cut below the waist
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, zc), plane_no=(0, 0, 1), clear_inner=True)
    bm.to_mesh(body.data)
    bm.free()
    body.data.shade_smooth()
    V = np.array([v.co[:] for v in body.data.vertices])
    xc = (V[:, 0].min() + V[:, 0].max()) / 2

    def depth(f):
        """front (min y) and back (max y) of the body near the mid-line at height fraction f."""
        z = z0 + f * H
        sel = V[(np.abs(V[:, 2] - z) < 0.012 * H) & (np.abs(V[:, 0] - xc) < 0.03 * H)]
        if len(sel) == 0:
            return None
        return sel[:, 1].min(), sel[:, 1].max()

    def inside(f, t, dx=0.0):
        a, b = depth(f)
        return Vector((xc + dx * H, a + t * (b - a), z0 + f * H))

    # food pipe: mouth -> throat (behind the windpipe) -> chest, in front of the spine -> stomach (to the body's left = +X)
    ctrl = [inside(0.862, 0.14), inside(0.852, 0.45), inside(0.825, 0.62), inside(0.79, 0.62),
            inside(0.72, 0.60), inside(0.655, 0.55, 0.014), inside(0.622, 0.48, 0.032)]
    path = S.catmull(ctrl, 10)
    pipe = tube_along(path, 0.0095 * H, "pipe", emit_mat("pipe_glow", "#5ef2c8", 2.4))
    # stomach: J-ish blob, tilted, on the body's left below the ribs
    st_c = inside(0.598, 0.42, 0.058)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=24, radius=1.0, location=st_c)
    stomach = bpy.context.active_object
    stomach.name = "stomach"
    stomach.scale = (0.052 * H, 0.033 * H, 0.036 * H)
    stomach.rotation_euler = (0, math.radians(-28), 0)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    stomach.data.shade_smooth()
    stomach.data.materials.append(emit_mat("stomach_glow", "#ff8a5c", 1.6, alpha=0.85))
    # food ball + squeeze ring
    rb = 0.016 * H
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=rb, location=path[0])
    ball = bpy.context.active_object
    ball.name = "food"
    ball.data.shade_smooth()
    ball.data.materials.append(emit_mat("food_glow", "#ffd257", 4.0))
    bpy.ops.mesh.primitive_torus_add(major_radius=0.0125 * H, minor_radius=0.0045 * H, location=path[0])
    ring = bpy.context.active_object
    ring.name = "squeeze"
    ring.data.shade_smooth()
    ring.data.materials.append(emit_mat("ring_glow", "#b58cff", 4.0))

    # ---- normalise: scale so the cut body is TALL units high, centre at the origin
    allobs = [body, pipe, stomach, ball, ring]
    k = TALL / (z1 - zc)
    off = Vector((-xc, -(V[:, 1].min() + V[:, 1].max()) / 2, -(zc + z1) / 2))
    for o in (body, pipe, stomach):
        o.data.transform(__import__("mathutils").Matrix.Diagonal((k, k, k, 1)) @ __import__("mathutils").Matrix.Translation(off))
    path = [(p + off) * k for p in path]
    end = (st_c + off) * k + Vector((-0.02, 0, 0.06)) * k * H / 3.0
    track = path + [end]
    seg = [0.0]
    for a, b in zip(track, track[1:]):
        seg.append(seg[-1] + (b - a).length)
    L = seg[-1]
    for o in (ball, ring):
        o.scale = (k, k, k)

    def at(u):
        d = max(0.0, min(1.0, u)) * L
        for i in range(len(seg) - 1):
            if d <= seg[i + 1]:
                w = (d - seg[i]) / max(1e-9, seg[i + 1] - seg[i])
                return track[i].lerp(track[i + 1], w), (track[i + 1] - track[i]).normalized()
        return track[-1], (track[-1] - track[-2]).normalized()

    def animate(s):
        u = S.smooth01(min(1.0, max(0.0, (s - 0.08) / 0.8)))
        p, d = at(u)
        ball.location = p
        q, d2 = at(u - 0.045)                      # the squeeze ring rides just behind the ball
        ring.location = q
        ring.rotation_euler = d2.to_track_quat("Z", "Y").to_euler()
        ring.hide_render = u > 0.97
        sq = 1.0 - 0.25 * math.sin(math.pi * min(1.0, u * 1.05))
        ball.scale = (k * sq, k * sq, k * (2 - sq))
    animate(0.0)

    top = (path[0] + path[2]) / 2
    h = kit.hero_dict(parts={"body": [body], "pipe": [pipe], "stomach": [stomach], "food": [ball], "squeeze": [ring]},
                      shell=["body"], anchors={"pipe_mid": tuple(path[len(path) // 2]), "stomach_c": tuple((st_c + off) * k), "mouth": tuple(top)})
    h["animate"] = animate
    return h
