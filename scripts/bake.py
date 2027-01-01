"""Works out the light once and stores it in one picture per room, so any phone can show it.

    blender -b build/house.blend --python-exit-code 1 --python scripts/bake.py -- [samples] [pixels]

Writes build/bake: the light (.npy), the reflections (.npy) and the geometry (.glb).
How a mesh is unfolded for the light map ("charts" on each object):
box = one chart per direction; rings = turned shapes and pipes; own = the UV of the model; unwrap = Blender decides;
halves = front and back of a pillow; vertex = plants, one colour per vertex and no picture.
"""
import json
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SAMPLES = int(ARGS[0]) if ARGS else 256
SIZE = int(ARGS[1]) if len(ARGS) > 1 else 2048
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "build", "bake")
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(ROOT, "web", "data", "plan.json"), encoding="utf-8") as f:
    PLAN = json.load(f)
SCENE, LAYER = bpy.context.scene, bpy.context.view_layer


def use_graphics_card():
    """First kind of card that Blender finds; the processor does the job if there is none."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:  # not in this build of Blender
            continue
        prefs.refresh_devices()
        cards = [d for d in prefs.devices if d.type == kind]
        if cards:
            for d in prefs.devices:
                d.use = d.type == kind
            SCENE.cycles.device = "GPU"
            return f"{kind}: {cards[0].name}"
    SCENE.cycles.device = "CPU"
    return "processor (slow: use a small number of samples)"


SCENE.render.engine = "CYCLES"
print("DEVICE", use_graphics_card(), flush=True)
SCENE.cycles.max_bounces, SCENE.cycles.diffuse_bounces, SCENE.cycles.transparent_max_bounces = 10, 8, 16
SCENE.cycles.sample_clamp_indirect = 6
SCENE.cycles.use_adaptive_sampling = False


def select(objects):
    for o in SCENE.objects:
        o.select_set(False)
    for o in objects:
        o.select_set(True)
    LAYER.objects.active = objects[0]


# ---------------------------------------------------------------- charts: (loops, points in metres, width, height)
def chart(loops, points):
    points = np.array(points, float)
    points = points - points.min(0)
    return loops, points, *points.max(0)


def charts_box(o):
    me, groups = o.data, {}
    scale = [o.matrix_world.to_3x3().col[i].length for i in range(3)]
    for p in me.polygons:
        flat = max(range(3), key=lambda i: abs(p.normal[i]))
        groups.setdefault((flat, p.normal[flat] > 0), []).extend(p.loop_indices)
    out = []
    for (flat, _), loops in groups.items():
        i, j = [k for k in range(3) if k != flat]
        spots = [me.vertices[me.loops[n].vertex_index].co for n in loops]
        out.append(chart(loops, [(c[i] * scale[i], c[j] * scale[j]) for c in spots]))
    return out


def real_scale(o, uv):
    """Scales UV points so that one unit is one metre on the object."""
    me = o.data
    me.calc_loop_triangles()
    spots = np.array([(o.matrix_world @ v.co)[:] for v in me.vertices])
    flat = real = 0
    for t in me.loop_triangles:
        a, b, c = (uv[n] for n in t.loops)
        flat += abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
        a, b, c = (spots[n] for n in t.vertices)
        real += np.linalg.norm(np.cross(b - a, c - a))
    return uv * (real / max(flat, 1e-9)) ** 0.5


def charts_unwrap(o):
    select([o])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.012, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.array([u.uv[:] for u in o.data.uv_layers["Light"].data])
    return [chart(list(range(len(uv))), real_scale(o, uv))]


def charts_rings(o):
    me, n = o.data, o["sides"]
    spots = [o.matrix_world @ v.co for v in me.vertices]
    rings = len(spots) // n
    centre = [sum((spots[k * n + i] for i in range(n)), Vector()) / n for k in range(rings)]
    radius = [sum((spots[k * n + i] - centre[k]).length for i in range(n)) / n for k in range(rings)]
    height = [0]
    for k in range(1, rings):
        height.append(height[-1] + max((spots[k * n + i] - spots[(k - 1) * n + i]).length for i in (0, n // 4)))
    side_loops, side, discs, out = [], [], {}, []
    for p in me.polygons:
        ids = [me.loops[i].vertex_index for i in p.loop_indices]
        ks = {i // n for i in ids}
        if len(ids) == n and n != 4 or min(radius[k] for k in ks) < 1e-4:
            discs.setdefault(tuple(sorted(ks)), []).extend(p.loop_indices)
            continue
        seam = {0, n - 1} <= {i % n for i in ids}
        for loop, i in zip(p.loop_indices, ids):
            side_loops.append(loop)
            side.append(((n if seam and i % n == 0 else i % n) / n * 2 * math.pi * max(radius), height[i // n]))
    for ks, loops in discs.items():
        k = max(ks, key=lambda k: radius[k])
        u = (spots[k * n] - centre[k]).normalized()
        v = spots[k * n + n // 4] - centre[k]
        v = (v - u * v.dot(u)).normalized()
        flat = [spots[me.loops[i].vertex_index] - centre[k] for i in loops]
        out.append(chart(loops, [(c.dot(u), c.dot(v)) for c in flat]))
    if side:
        out.append(chart(side_loops, side))
    return out


def charts_own(o):
    """The UV of the model is fine if no two parts of it overlap. Otherwise Blender unfolds it again."""
    me = o.data
    layer = me.uv_layers.get("UV")
    if not layer:
        return charts_unwrap(o)
    uv = np.array([u.uv[:] for u in layer.data])
    uv = (uv - uv.min(0)) / max(np.ptp(uv, 0).max(), 1e-6)
    grid, area = np.zeros((512, 512), bool), 0
    me.calc_loop_triangles()
    for t in me.loop_triangles:
        a, b, c = (uv[i] * 511 for i in t.loops)
        area += abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2
        x0, y0 = np.minimum(np.minimum(a, b), c).astype(int)
        x1, y1 = np.maximum(np.maximum(a, b), c).astype(int) + 2
        x, y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        e = [(q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0]) for p, q in ((a, b), (b, c), (c, a))]
        inside = ((e[0] >= 0) & (e[1] >= 0) & (e[2] >= 0)) | ((e[0] <= 0) & (e[1] <= 0) & (e[2] <= 0))
        cell = grid[y0:y1, x0:x1]
        cell |= inside[:cell.shape[0], :cell.shape[1]]
    if 2000 < area < 1.1 * grid.sum():
        return [chart(list(range(len(uv))), real_scale(o, uv))]
    return charts_unwrap(o)


def charts_halves(o):
    me, out = o.data, []
    for front in (True, False):
        loops = [i for p in me.polygons if (p.center.z >= 0) == front for i in p.loop_indices]
        out.append(chart(loops, [[c * 1.1 for c in me.vertices[me.loops[i].vertex_index].co[:2]] for i in loops]))
    return out


CHARTS = {"box": charts_box, "rings": charts_rings, "own": charts_own, "unwrap": charts_unwrap, "halves": charts_halves}


def pack(sizes, side, density, gap=3):
    """Skyline packing. sizes in metres, returns [(x, y, turned)] in pixels, or None if they don't fit."""
    px = [(math.ceil(w * density) + 1 + gap, math.ceil(h * density) + 1 + gap) for w, h in sizes]
    sky, spots = [(0, 0, side)], [None] * len(px)
    for i in sorted(range(len(px)), key=lambda i: (-max(px[i]), -min(px[i]))):
        best = None
        for turned in (0, 1):
            w, h = px[i][::-1] if turned else px[i]
            for k, (x, _, _) in enumerate(sky):
                if x + w > side:
                    break
                y, left, j = 0, w, k
                while left > 0:
                    y = max(y, sky[j][1])
                    left -= sky[j][2]
                    j += 1
                if y + h <= side and (best is None or (y + h, x) < best[:2]):
                    best = y + h, x, y, turned, w
        if not best:
            return None
        top, x, y, turned, w = best
        spots[i] = x, y, turned
        cut = [(x, top, w)]
        for a, b, c in sky:
            if a + c <= x or a >= x + w:
                cut.append((a, b, c))
                continue
            if a < x:
                cut.append((a, b, x - a))
            if a + c > x + w:
                cut.append((x + w, b, a + c - x - w))
        sky = []
        for a, b, c in sorted(cut):
            if sky and sky[-1][1] == b:
                sky[-1] = (sky[-1][0], b, sky[-1][2] + c)
            else:
                sky.append((a, b, c))
    return spots


def lay_out(objects):
    """Gives every surface of a room its place in the light map, all at the same density."""
    parts = []
    for o in objects:
        if o.data.users > 1:
            o.data = o.data.copy()
        o.data.uv_layers.active = o.data.uv_layers.new(name="Light")
        share = o.get("share", 1)
        parts += [(o.name, loops, points * share, w * share, h * share) for loops, points, w, h in CHARTS[o["charts"]](o)]
    low, high, best = 1, 800, None
    while high - low > 0.5:
        density = (low + high) / 2
        spots = pack([p[3:] for p in parts], SIZE, density)
        if spots:
            best, low = (density, spots), density
        else:
            high = density
    if not best:
        sys.exit("too many pieces for this light map: use more pixels")
    density, spots = best
    for (name, loops, points, _, _), (x, y, turned) in zip(parts, spots):
        uv = SCENE.objects[name].data.uv_layers["Light"].data
        points = points * density
        points = ((points[:, ::-1] if turned else points) + (x + 1.5, y + 1.5)) / SIZE
        for loop, p in zip(loops, points):
            uv[loop].uv = p
    return density


def denoise(picture, name):
    scene = bpy.data.scenes.new("denoise")
    scene.render.resolution_x, scene.render.resolution_y = picture.size
    tree = bpy.data.node_groups.new("denoise", "CompositorNodeTree")
    scene.compositing_node_group = tree
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    source, clean, out = (tree.nodes.new(n) for n in ("CompositorNodeImage", "CompositorNodeDenoise", "NodeGroupOutput"))
    source.image = picture
    for s in clean.inputs:
        if s.name == "HDR":
            s.default_value = True
    tree.links.new(source.outputs[0], clean.inputs[0])
    tree.links.new(clean.outputs[0], out.inputs[0])
    scene.camera = bpy.data.objects.new("denoise", bpy.data.cameras.new("denoise"))
    scene.collection.objects.link(scene.camera)
    scene.render.engine, scene.cycles.samples, scene.view_settings.view_transform = "CYCLES", 1, "Raw"
    pixels = render(scene, os.path.join(OUT, name + ".exr"))
    bpy.data.scenes.remove(scene)
    return pixels


def render(scene, path):
    """Renders a scene and gives back its pixels, top row first."""
    s = scene.render
    s.resolution_percentage = 100
    s.image_settings.file_format, s.image_settings.color_mode, s.image_settings.color_depth = "OPEN_EXR", "RGB", "32"
    s.filepath = path
    bpy.ops.render.render(write_still=True, scene=scene.name)
    picture = bpy.data.images.load(path)
    picture.colorspace_settings.name = "Linear Rec.709"
    w, h = picture.size
    pixels = np.empty(w * h * 4, np.float32)
    picture.pixels.foreach_get(pixels)
    bpy.data.images.remove(picture)
    os.remove(path)
    return pixels.reshape(h, w, 4)[::-1, :, :3]


def bake_picture(o, name):
    picture = bpy.data.images.new("light", SIZE, SIZE, float_buffer=True, alpha=False)
    picture.colorspace_settings.name = "Linear Rec.709"
    added = []
    for m in {s.material for s in o.material_slots}:
        node = m.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = picture
        for n in m.node_tree.nodes:
            n.select = n == node
        m.node_tree.nodes.active = node
        added.append((m, node))
    o.data.uv_layers.active = o.data.uv_layers["Light"]
    SCENE.cycles.samples = SAMPLES
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, target="IMAGE_TEXTURES", margin=6, margin_type="EXTEND", uv_layer="Light", use_clear=True)
    pixels = denoise(picture, name)
    for m, node in added:
        m.node_tree.nodes.remove(node)
    bpy.data.images.remove(picture)
    np.save(os.path.join(OUT, name + "-light.npy"), pixels.astype(np.float16))


def bake_vertices(o):
    me = o.data
    me.color_attributes.active_color = me.color_attributes.new("light", "FLOAT_COLOR", "POINT")
    SCENE.cycles.samples = SAMPLES * 2
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, target="VERTEX_COLORS")
    light = np.empty(len(me.vertices) * 4, np.float32)
    me.color_attributes["light"].data.foreach_get("color", light)
    light = light.reshape(-1, 4)[:, :3]
    edges = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", edges)
    edges = edges.reshape(-1, 2)
    for _ in range(4):  # the mean with the neighbours takes the noise away
        total, count = light.copy(), np.ones((len(light), 1), np.float32)
        for i, j in ((0, 1), (1, 0)):
            np.add.at(total, edges[:, i], light[edges[:, j]])
            np.add.at(count, edges[:, i], 1)
        light = np.minimum(total / count, 8)
    light = light * 1.8  # leaves also let light through
    me.color_attributes.remove(me.color_attributes["light"])
    coded = np.clip(np.log2(1 + light * 200) / np.log2(2401), 0, 1).astype(np.float32)  # same scale as pack.py
    me.attributes.new("_LIGHT", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.ascontiguousarray(coded).ravel())


def export(objects, name):
    select(objects)
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(OUT, name + ".glb"), export_format="GLB", use_selection=True, export_yup=True,
        export_attributes=True, export_vertex_color="MATERIAL", export_animations=False)


# ---------------------------------------------------------------- the work
start = time.time()
meshes = [o for o in SCENE.objects if o.type == "MESH"]
glass = [o for o in meshes if o["charts"] == "glass"]
rooms = {}
for room in PLAN["rooms"]:
    mine = [o for o in meshes if o["room"] == room["id"]]
    solid = [o for o in mine if o["charts"] not in ("glass", "vertex")]
    density = lay_out(solid)
    print(f"{room['id']}: {len(solid)} objects, {density:.0f} pixels per metre", flush=True)
    rooms[room["id"]] = (solid, "Light"), ([o for o in mine if o["charts"] == "vertex"], None)

joined = {}
for name, (solid, plants) in rooms.items():
    for (objects, layer), key in ((solid, name), (plants, name + "-plants")):
        if objects:
            select(objects)
            if len(objects) > 1:
                bpy.ops.object.join()
            o = LAYER.objects.active
            select([o])
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            joined[key] = o

for o in glass:
    o.hide_render = True
metal = []  # metal has no diffuse light: it counts as matt while the light is baked
for m in bpy.data.materials:
    for n in m.node_tree.nodes if m.node_tree else []:
        if n.type == "BSDF_PRINCIPLED":
            i = n.inputs["Metallic"]
            metal.append((m, i, i.default_value, i.links[0].from_socket if i.links else None))
            if i.links:
                m.node_tree.links.remove(i.links[0])
            i.default_value = 0
for name, o in joined.items():
    t = time.time()
    select([o])
    if name.endswith("-plants"):
        bake_vertices(o)
    else:
        bake_picture(o, name)
    print(f"BAKED {name} in {time.time() - t:.0f} s", flush=True)
for m, i, value, source in metal:
    i.default_value = value
    if source:
        m.node_tree.links.new(source, i)
for o in glass:
    o.hide_render = False

for name, o in joined.items():
    if o.data.uv_layers.get("UV"):
        o.data.uv_layers["UV"].active_render = True
    export([o], name)
if glass:
    export(glass, "glass")

# reflections: one round picture from the middle of each room, and one of the sky alone
camera = bpy.data.objects.new("round", bpy.data.cameras.new("round"))
SCENE.collection.objects.link(camera)
SCENE.camera = camera
camera.data.type, camera.data.panorama_type, camera.data.clip_start = "PANO", "EQUIRECTANGULAR", 0.05
camera.rotation_euler = (math.pi / 2, 0, -math.pi / 2)
SCENE.cycles.use_denoising, SCENE.cycles.denoiser = True, "OPENIMAGEDENOISE"
for room in PLAN["rooms"]:
    x, z, y = room["probe"]
    camera.location = (x, -y, z)
    SCENE.render.resolution_x, SCENE.render.resolution_y, SCENE.cycles.samples = 512, 256, SAMPLES
    np.save(os.path.join(OUT, room["id"] + "-probe.npy"), render(SCENE, os.path.join(OUT, "probe.exr")).astype(np.float16))
for o in SCENE.objects:
    if o.type in ("MESH", "LIGHT"):
        o.hide_render = True
SCENE.render.resolution_x, SCENE.render.resolution_y, SCENE.cycles.samples = 4096, 2048, 16
sky = np.minimum(render(SCENE, os.path.join(OUT, "sky.exr")), 65504)  # the sun is brighter than float16 can hold
np.save(os.path.join(OUT, "sky.npy"), sky.astype(np.float16))
print(f"bake ready in {time.time() - start:.0f} s")
