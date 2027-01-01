"""Builds the flat in Blender from web/data/plan.json and saves build/house.blend.

    blender -b --factory-startup --python-exit-code 1 --python scripts/house.py

Plan axes: x east, y south. Blender axes: x east, y north, so y changes sign here and nowhere else.
Every mesh carries two notes for bake.py: "room" (which light map it goes in) and "charts" (how to unfold it).
"""
import json
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ASSETS = os.path.join(ROOT, "assets")
with open(os.path.join(ROOT, "web", "data", "plan.json"), encoding="utf-8") as f:
    PLAN = json.load(f)
H = PLAN["height"]
rad = math.radians

random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
SCENE = bpy.context.scene
MATERIALS = {}
ROOM = None  # room of the pieces being built
BUILT = []   # objects of the piece being built, see place()


# ---------------------------------------------------------------- materials
def image(path, space):
    i = bpy.data.images.load(path, check_existing=True)
    i.colorspace_settings.name = space
    return i


def material(name, colour=None, rough=0.5, metal=0, texture=None, size=1, bump=1, tint=False, glow=None, alpha=1, two_sided=False):
    """size = metres covered by one repeat of the texture; glow = (r, g, b, strength)"""
    m = bpy.data.materials.new(name)
    MATERIALS[name] = m
    m.use_nodes = True
    m.use_backface_culling = not two_sided
    m["size"] = size
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    base = nodes["Principled BSDF"]
    base.inputs["Roughness"].default_value = rough
    base.inputs["Metallic"].default_value = metal
    if colour:
        base.inputs["Base Color"].default_value = (*[(int(colour[i:i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5)], 1)
    if texture:
        def picture(kind, space):
            t = nodes.new("ShaderNodeTexImage")
            t.image = image(os.path.join(ASSETS, "made", f"{texture}_{kind}.jpg"), space)
            return t.outputs[0]
        out = picture("colour", "sRGB")
        if tint:
            shade, mix = nodes.new("ShaderNodeVertexColor"), nodes.new("ShaderNodeMix")
            shade.layer_name = "Shade"
            mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
            mix.inputs[0].default_value = 1
            link(out, mix.inputs[6])
            link(shade.outputs[0], mix.inputs[7])
            out = mix.outputs[2]
        link(out, base.inputs["Base Color"])
        split, normal = nodes.new("ShaderNodeSeparateColor"), nodes.new("ShaderNodeNormalMap")
        link(picture("rough", "Non-Color"), split.inputs[0])
        link(split.outputs[1], base.inputs["Roughness"])
        normal.inputs[0].default_value = bump
        normal.uv_map = "UV"
        link(picture("normal", "Non-Color"), normal.inputs[1])
        link(normal.outputs[0], base.inputs["Normal"])
    if glow:
        base.inputs["Emission Color"].default_value = (*glow[:3], 1)
        base.inputs["Emission Strength"].default_value = glow[3]
    base.inputs["Alpha"].default_value = alpha
    return m


for colour in sorted({r["wall"].lower() for r in PLAN["rooms"]}):
    material("wall_" + colour[1:], texture="wall_" + colour[1:], size=2, bump=0.5)
material("planks", texture="planks", size=1.83, bump=0.6, tint=True)
material("oak", texture="oak", size=1.83, bump=0.6)
material("walnut", texture="walnut", size=0.9, bump=0.6)
material("linen", texture="linen", size=0.27, bump=1.3)
material("curtain", texture="curtain", size=0.27, bump=0.8, two_sided=True)
material("rust", texture="rust", size=0.27, bump=1.2, two_sided=True)
material("olive", texture="olive", size=0.27, bump=1.2)
material("sheets", texture="sheets", size=0.27, bump=0.8)
material("rug", texture="rug", size=0.6, bump=2.5)
material("terrazzo", texture="terrazzo", size=1.2, bump=0.4)
material("tiles", texture="tiles", size=1.27)
material("ceiling", "#e8e4dc", 0.9)
material("white", "#e6e2d9", 0.4)
material("cabinet", "#7f8a74", 0.42)
material("ceramic", "#ebe9e4", 0.12)
material("black", "#2b2a28", 0.45)
material("dark_glass", "#1c1c1d", 0.08)
material("brass", "#b08d4f", 0.28, 1)
material("steel", "#b9b9b6", 0.25, 1)
material("mirror", "#d8dcdc", 0.03, 1)
material("glass", "#ffffff", 0.02, alpha=0.07)
material("paper", "#ece6d8", 0.8)
material("gap", "#6f5a44", 0.9)
material("shade", "#efe2c8", 0.8, glow=(1, 0.74, 0.5, 2.4))
material("bulb", "#fff1dc", 0.5, glow=(1, 0.76, 0.52, 14))
material("globe", "#fff3e2", 0.5, glow=(1, 0.85, 0.68, 5))


# ---------------------------------------------------------------- shapes
def uv_layer(mesh):
    return mesh.uv_layers.get("UV") or mesh.uv_layers.new(name="UV")


def box_uv(o, grain=None):
    """Texture coordinates in real metres. The grain follows the long side."""
    me, uv = o.data, uv_layer(o.data).data
    shift = random.random() * 5, random.random() * 5
    size = o.dimensions[:]
    grain = max(range(3), key=lambda i: size[i]) if grain is None else grain
    for p in me.polygons:
        flat = max(range(3), key=lambda i: abs(p.normal[i]))
        across, along = [i for i in range(3) if i != flat]
        if across == grain:
            across, along = along, across
        repeat = o.material_slots[p.material_index].material.get("size", 1) if o.material_slots else 1
        for loop in p.loop_indices:
            c = me.vertices[me.loops[loop].vertex_index].co
            uv[loop].uv = ((c[across] + shift[0]) / repeat, (c[along] + shift[1]) / repeat)


def add(o, mat, charts="box", smooth=False, uv=True, grain=None):
    """charts: box, rings, own, unwrap, halves or vertex (see bake.py)"""
    SCENE.collection.objects.link(o)
    o.data.materials.append(MATERIALS[mat])
    if smooth:
        o.data.shade_smooth()
    bpy.context.view_layer.update()
    if uv:
        box_uv(o, grain)
    o["room"], o["charts"] = ROOM, charts
    BUILT.append(o)
    return o


def smooth_below(mesh, degrees):
    """Smooth shading, with a sharp edge wherever two faces meet at more than this angle."""
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=rad(degrees))


def new_mesh(name, vertices, faces, tidy=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in vertices], [], faces)
    if tidy:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    me.update()
    return bpy.data.objects.new(name, me)


def quad(name, corners, mat, towards):
    """One flat face that looks towards a direction (Blender axes)."""
    o = new_mesh(name, corners, [(0, 1, 2, 3)])
    if o.data.polygons[0].normal.dot(Vector(towards)) < 0:
        o.data.flip_normals()
    return add(o, mat)


def box(name, x0, x1, y0, y1, z0, z1, mat, bevel=0.002, grain=None):
    size = x1 - x0, y1 - y0, z1 - z0
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(size) * 0.4), segments=1, affect="EDGES", profile=0.5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if bevel:
        smooth_below(me, 50)
    o = bpy.data.objects.new(name, me)
    o.location = ((x0 + x1) / 2, -(y0 + y1) / 2, (z0 + z1) / 2)
    return add(o, mat, grain=grain)


def lathe(name, x, y, z, profile, mat, sides=32, stretch=1.0, rotation=(0, 0, 0), smooth=40):
    """Turned shape: profile = [(radius, height), ...]"""
    rings, faces, turns = [], [], [2 * math.pi * i / sides for i in range(sides)]
    for r, h in profile:
        rings += [(r * math.cos(a), r * math.sin(a) * stretch, h) for a in turns]
    for k in range(len(profile) - 1):
        for i in range(sides):
            j = (i + 1) % sides
            faces.append((k * sides + i, k * sides + j, (k + 1) * sides + j, (k + 1) * sides + i))
    if profile[0][0] > 1e-4:
        faces.append(tuple(reversed(range(sides))))
    if profile[-1][0] > 1e-4:
        faces.append(tuple((len(profile) - 1) * sides + i for i in range(sides)))
    o = new_mesh(name, rings, faces)
    smooth_below(o.data, smooth)
    o.location, o.rotation_euler, o["sides"] = (x, -y, z), rotation, sides
    return add(o, mat, "rings")


def tube(name, points, radius, mat, sides=10):
    """Bent pipe through points in plan axes. radius: one number, or one per point."""
    path = [Vector((x, -y, z)) for x, y, z in points]
    radii = radius if isinstance(radius, (list, tuple)) else [radius] * len(path)
    vertices, faces, n = [], [], len(path)
    for i, p in enumerate(path):
        way = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        u = way.cross(Vector((0, 0, 1)) if abs(way.z) < 0.95 else Vector((1, 0, 0))).normalized()
        v = way.cross(u)
        vertices += [p + (u * math.cos(2 * math.pi * k / sides) + v * math.sin(2 * math.pi * k / sides)) * radii[i] for k in range(sides)]
    for i in range(n - 1):
        faces += [(i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k) for k in range(sides)]
    faces += [tuple(reversed(range(sides))), tuple((n - 1) * sides + k for k in range(sides))]
    o = new_mesh(name, vertices, faces, tidy=True)
    o["sides"] = sides
    return add(o, mat, "rings", smooth=True)


def cushion(name, x, y, z, w, d, h, mat, r=0.05, bulge=0.03, wrinkles=0.004, cuts=12, tilt=0.0):
    """Padded block: round edges, full in the middle, light wrinkles. z is the bottom, tilt leans it backwards."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    half, seed = (w / 2, d / 2, h / 2), random.random() * 50
    r = min(r, *half)
    for v in bm.verts:
        c = v.co.copy()
        q = Vector([c[i] * half[i] for i in range(3)])
        inner = Vector([max(-half[i] + r, min(half[i] - r, q[i])) for i in range(3)])
        if (q - inner).length > 1e-6:
            q = inner + (q - inner).normalized() * r
        if abs(c.z) > 0.99:
            q.z += math.copysign(bulge * max(0, (1 - c.x ** 2) * (1 - c.y ** 2)) ** 0.5, c.z)
        q.z += noise.noise(Vector((q.x * 7 + seed, q.y * 7, q.z * 5))) * wrinkles
        v.co = q
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location, o.rotation_euler = (x, -y, z + h / 2), (-tilt, 0, 0)
    return add(o, mat, "unwrap", smooth=True)


def pillow(x, y, z, w, d, mat, lean, turn=0.0):
    """Pillow that leans back against something: lean 0 lies flat, 90 stands up."""
    o = cushion("pillow", 0, 0, 0, w, d, 0.05, mat, r=0.022, bulge=0.065, wrinkles=0.016, cuts=14)
    o.matrix_world = Matrix.Translation((x, -y, z)) @ Matrix.Rotation(rad(turn), 4, "Z") @ Matrix.Rotation(rad(lean), 4, "X")
    o["charts"] = "halves"


def lamp_light(x, y, z, watt, radius=0.05, colour=(1, 0.8, 0.6)):
    data = bpy.data.lights.new("lamp", "POINT")
    data.energy, data.shadow_soft_size, data.color = watt, radius, colour
    o = bpy.data.objects.new("lamp", data)
    o.location = (x, -y, z)
    SCENE.collection.objects.link(o)
    BUILT.append(o)


PLANTS = ("plant", "fern", "calathea", "pachira", "shrub", "leaves")


def model(p):
    """A Poly Haven model. It must be in assets/models, fetch.py puts it there."""
    name = p["model"]
    with bpy.data.libraries.load(os.path.join(ASSETS, "models", name, name + ".blend")) as (there, here):
        here.objects = [n for n in there.objects if not n.startswith(("wdg", "hlp", "cur_"))]
    loaded = [o for o in here.objects if o]
    for o in loaded:
        SCENE.collection.objects.link(o)
    for o in loaded:
        for mod in o.modifiers:
            if mod.type == "SUBSURF":
                mod.levels = min(mod.levels, 1)
    bpy.context.view_layer.update()
    # the models face south, like every piece at rot 0; "turn" corrects one that doesn't
    move = Matrix.Rotation(-rad(p.get("turn", 0)), 4, "Z") @ Matrix.Scale(p.get("scale", 1), 4)
    for o in [o for o in loaded if o.type == "MESH"]:
        def baked_mesh():
            graph = bpy.context.evaluated_depsgraph_get()
            return bpy.data.meshes.new_from_object(o.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
        me = baked_mesh()
        if len(me.polygons) > 15000:
            less = o.modifiers.new("less", "DECIMATE")
            less.ratio = 15000 / len(me.polygons)
            me = baked_mesh()
        me.transform(move @ o.matrix_world)
        while len(me.uv_layers) > 1:
            me.uv_layers.remove(me.uv_layers[-1])
        if me.uv_layers:
            me.uv_layers[0].name = "UV"
        for c in list(me.color_attributes):
            me.color_attributes.remove(c)
        q = bpy.data.objects.new(f"{name}_{o.name}", me)
        SCENE.collection.objects.link(q)
        q["room"], q["charts"] = ROOM, "vertex" if any(k in name for k in PLANTS) else "own"
        BUILT.append(q)
    for o in loaded:
        bpy.data.objects.remove(o, do_unlink=True)


# ---------------------------------------------------------------- furniture
# Each piece is drawn around (0, 0) with its back to the north (y = -d/2) and its front to the south.
def handle(x, y, z0, z1):
    tube("handle", [(x, y, z0), (x, y + 0.028, z0), (x, y + 0.028, z1), (x, y, z1)], 0.0055, "brass")


def sofa(p, w, d):
    arm = 0.18
    seats = max(1, round((w - 2 * arm) / 0.9))
    each = (w - 2 * arm) / seats
    cushion("base", 0, 0, 0.09, w - 0.02, d - 0.04, 0.2, "linen", bulge=0)
    cushion("back", 0, -d / 2 + 0.1, 0.09, w, 0.2, 0.68, "linen", r=0.07, bulge=0.01)
    for side in (-1, 1):
        cushion("arm", side * (w / 2 - arm / 2), 0, 0.09, arm, d, 0.52, "linen", r=0.06, bulge=0.012)
        for y in (-d / 2 + 0.08, d / 2 - 0.08):
            lathe("foot", side * (w / 2 - 0.1), y, 0, [(0, 0), (0.018, 0), (0.026, 0.1), (0, 0.1)], "walnut", 16)
    for i in range(seats):
        x = -w / 2 + arm + each * (i + 0.5)
        cushion("seat", x, 0.1, 0.275, each - 0.01, d - 0.22, 0.17, "linen", r=0.055, wrinkles=0.012)
        cushion("rest", x, -d / 2 + 0.29, 0.44, each - 0.02, 0.19, 0.42, "linen", r=0.075, bulge=0.02, wrinkles=0.014, tilt=rad(9))
    pillow(-w / 2 + arm + 0.22, -d / 2 + 0.47, 0.66, 0.46, 0.46, "rust", 60, 14)
    pillow(w / 2 - arm - 0.22, -d / 2 + 0.48, 0.66, 0.46, 0.46, "olive", 62, -11)


def bed(p, w, d):
    box("frame", -w / 2, w / 2, -d / 2 + 0.05, d / 2, 0.13, 0.32, "oak", bevel=0.006)
    for x in (-w / 2 + 0.12, w / 2 - 0.12):
        for y in (-d / 2 + 0.2, d / 2 - 0.15):
            box("foot", x - 0.03, x + 0.03, y - 0.03, y + 0.03, 0, 0.13, "oak")
    panels = max(2, round(w / 0.5))
    for i in range(panels):
        cushion("headboard", -w / 2 + w / panels * (i + 0.5), -d / 2 + 0.065, 0.34, w / panels - 0.005, 0.12, 0.76, "olive", r=0.045, bulge=0)
    cushion("mattress", 0, 0.06, 0.31, w - 0.1, d - 0.16, 0.24, "sheets", r=0.06, bulge=0.01, cuts=16)
    for x in ((-w / 4, w / 4) if w > 1.3 else (0,)):
        pillow(x, -d / 2 + 0.3, 0.72, 0.7, 0.46, "sheets", 50, random.uniform(-4, 4))
        pillow(x, -d / 2 + 0.5, 0.73, 0.6, 0.4, "linen", 54, random.uniform(-4, 4))
    cushion("duvet", 0, d * 0.13 + 0.03, 0.4, w + 0.06, d * 0.68, 0.23, "sheets", r=0.07, bulge=0.015, wrinkles=0.03, cuts=28)
    cushion("blanket", 0, d / 2 - 0.36, 0.38, w + 0.09, 0.5, 0.29, "rust", r=0.07, bulge=0.015, wrinkles=0.012, cuts=24)  # clear of the wrinkles of the duvet


def table(p, w, d, height=0.75):
    h = p.get("height", height)
    box("top", -w / 2, w / 2, -d / 2, d / 2, h - 0.028, h, "oak", bevel=0.005)
    if w > 0.8:
        box("rail", -w / 2 + 0.1, w / 2 - 0.1, -d / 2 + 0.08, -d / 2 + 0.1, h - 0.1, h - 0.028, "oak")
        box("rail", -w / 2 + 0.1, w / 2 - 0.1, d / 2 - 0.1, d / 2 - 0.08, h - 0.1, h - 0.028, "oak")
    inset = min(0.09, w * 0.12)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (w / 2 - inset), sy * (d / 2 - inset)
            tube("leg", [(x + sx * 0.02, y + sy * 0.02, 0), (x, y, h - 0.028)], [0.013, 0.022], "oak")


def chair(p, w, d):
    x, back, front = w / 2 - 0.03, -d / 2 + 0.025, d / 2 - 0.045
    for s in (-1, 1):
        tube("leg", [(s * x, front, 0), (s * (x - 0.005), front - 0.005, 0.44)], [0.012, 0.018], "oak")
        tube("leg", [(s * x, back + 0.01, 0), (s * (x - 0.01), back + 0.04, 0.44), (s * x, back, 0.8)], [0.012, 0.018, 0.012], "oak")
        tube("rail", [(s * x, front, 0.36), (s * (x - 0.007), back + 0.035, 0.36)], 0.009, "oak")
    for y in (front, back + 0.035):
        tube("rail", [(-x, y, 0.4), (x, y, 0.4)], 0.01, "oak")
    cushion("seat", 0, 0.01, 0.42, w - 0.01, d - 0.05, 0.045, "linen", r=0.02, bulge=0.012, cuts=8)
    n = 14
    vertices, faces = [], []
    for z in (0.66, 0.81):
        for depth in (0, 0.018):
            vertices += [((i / n * 2 - 1) * (w / 2 - 0.005), -(back - 0.03 * (1 - (i / n * 2 - 1) ** 2) + depth), z) for i in range(n + 1)]
    m = n + 1
    for i in range(n):
        faces += [(i, i + 1, 2 * m + i + 1, 2 * m + i), (m + i, 3 * m + i, 3 * m + i + 1, m + i + 1), (i, m + i, m + i + 1, i + 1), (2 * m + i, 2 * m + i + 1, 3 * m + i + 1, 3 * m + i)]
    faces += [(0, 2 * m, 3 * m, m), (n, m + n, 3 * m + n, 2 * m + n)]
    add(new_mesh("rest", vertices, faces, tidy=True), "oak")


def wardrobe(p, w, d):
    h, doors = p.get("height", 2.2), max(1, round(w / 0.5))
    box("carcass", -w / 2, w / 2, -d / 2, d / 2 - 0.022, 0.06, h, "white")
    box("plinth", -w / 2 + 0.02, w / 2 - 0.02, -d / 2, d / 2 - 0.05, 0, 0.06, "black", bevel=0)
    for i in range(doors):
        a, b = -w / 2 + w * i / doors + 0.0015, -w / 2 + w * (i + 1) / doors - 0.0015
        box("door", a, b, d / 2 - 0.02, d / 2, 0.065, h - 0.002, "white", bevel=0.0025)
        handle(b - 0.04 if i % 2 == 0 else a + 0.04, d / 2, 0.95, 1.15)


def sideboard(p, w, d):
    h, doors = p.get("height", 0.75), max(1, round(w / 0.5))
    box("carcass", -w / 2, w / 2, -d / 2, d / 2 - 0.02, 0.14, h, "oak", grain=0)
    for i in range(doors):
        a, b = -w / 2 + w * i / doors + 0.002, -w / 2 + w * (i + 1) / doors - 0.002
        box("door", a, b, d / 2 - 0.02, d / 2, 0.145, h - 0.022, "oak", grain=0)
        handle(b - 0.05 if i % 2 == 0 else a + 0.05, d / 2, h - 0.2, h - 0.09)
    for x in (-w / 2 + 0.08, w / 2 - 0.08):
        for y in (-d / 2 + 0.06, d / 2 - 0.07):
            lathe("foot", x, y, 0, [(0, 0), (0.013, 0), (0.022, 0.14), (0, 0.14)], "oak", 14)


def kitchen(p, w, d):
    """Units in a row, 60 cm each. The second has the sink, the last but one the oven (from three units up)."""
    units = max(1, round(w / 0.6))
    each, front, back = w / units, d / 2 - 0.02, -d / 2
    sink, oven = (1, units - 2 if units > 3 else 2) if units > 2 else (0, None)
    box("plinth", -w / 2, w / 2, back, front - 0.05, 0, 0.1, "black", bevel=0)
    box("carcass", -w / 2, w / 2, back, front - 0.001, 0.1, 0.87, "white", bevel=0)
    for i in range(units):
        a, b = -w / 2 + each * i, -w / 2 + each * (i + 1)
        if i == oven:
            box("oven", a + 0.002, b - 0.002, front, front + 0.018, 0.16, 0.72, "dark_glass", bevel=0.003)
            box("panel", a + 0.002, b - 0.002, front, front + 0.018, 0.725, 0.865, "steel")
            tube("bar", [(a + 0.07, front, 0.66), (a + 0.07, front + 0.05, 0.665), (b - 0.07, front + 0.05, 0.665), (b - 0.07, front, 0.66)], 0.008, "steel")
            box("hob", a + 0.02, b - 0.02, back + 0.06, front - 0.04, 0.905, 0.911, "dark_glass")
        elif i == sink:
            box("door", a + 0.0015, b - 0.0015, front, front + 0.02, 0.105, 0.862, "cabinet", bevel=0.0025)
            handle(b - 0.05, front + 0.02, 0.64, 0.78)
        else:
            for z0, z1 in ((0.105, 0.36), (0.363, 0.618), (0.621, 0.862)):
                box("drawer", a + 0.0015, b - 0.0015, front, front + 0.02, z0, z1, "cabinet", bevel=0.0025)
                x, y = (a + b) / 2, front + 0.02
                tube("handle", [(x - 0.07, y, z1 - 0.06), (x - 0.07, y + 0.028, z1 - 0.06), (x + 0.07, y + 0.028, z1 - 0.06), (x + 0.07, y, z1 - 0.06)], 0.0055, "brass")
    # worktop with the hole for the sink
    x0, x1 = -w / 2 + each * sink + 0.05, -w / 2 + each * (sink + 1) - 0.05
    y0, y1 = back + 0.12, d / 2 - 0.11
    for r in ((-w / 2, x0, back, d / 2), (x1, w / 2, back, d / 2), (x0, x1, back, y0), (x0, x1, y1, d / 2)):
        box("worktop", *r, 0.87, 0.905, "terrazzo", bevel=0.0015)
    for r in ((x0 - 0.01, x0 + 0.005, y0, y1), (x1 - 0.005, x1 + 0.01, y0, y1), (x0, x1, y0 - 0.01, y0 + 0.005), (x0, x1, y1 - 0.005, y1 + 0.01)):
        box("sink", *r, 0.871, 0.898, "steel", bevel=0)
    box("sink", x0, x1, y0, y1, 0.871, 0.876, "steel", bevel=0)
    x, y = (x0 + x1) / 2, back + 0.06
    tube("tap", [(x, y, 0.905), (x, y, 1.16), (x, y + 0.03, 1.235), (x, y + 0.1, 1.265), (x, y + 0.17, 1.235), (x, y + 0.185, 1.19)], 0.011, "brass")
    box("splashback", -w / 2, w / 2, back, back + 0.01, 0.905, 1.5, "tiles", bevel=0, grain=2)
    box("shelf", -w / 2 + 0.1, w / 2 - 0.1, back + 0.01, back + 0.21, 1.52, 1.548, "oak")


def lamp(p, height, base, radius, tall, watt):
    lathe("base", 0, 0, 0, [(0, 0), (base, 0), (base, 0.012), (base * 0.9, 0.018), (0.012, 0.02), (0.009, 0.05), (0.009, height - tall * 0.6), (0, height - tall * 0.6)], "brass")
    r, z = radius, height - tall
    lathe("shade", 0, 0, 0, [(r, z), (r * 0.78, height), (r * 0.77, height), (r * 0.985, z), (r, z)], "shade", 40)
    lamp_light(0, 0, height - tall / 2, watt)


def pendant(p, w, d):
    z = p.get("height", 1.6)
    arc = [(math.cos(i * math.pi / 24), math.sin(i * math.pi / 24), i / 12) for i in range(13)]
    tube("cord", [(0, 0, H), (0, 0, z + 0.26)], 0.0035, "black")
    lathe("rose", 0, 0, H - 0.03, [(0, 0), (0.05, 0), (0.05, 0.03), (0, 0.03)], "black")
    lathe("bell", 0, 0, z, [(w / 2 * c + 0.03 * t, 0.225 * s) for c, s, t in arc] + [(0.03, 0.27), (0, 0.271)], "cabinet", 48, smooth=80)
    lathe("lining", 0, 0, z, [((w / 2 - 0.004) * c + 0.024 * t, 0.219 * s + 0.0004) for c, s, t in reversed(arc)], "white", 48, smooth=80)
    lathe("bulb", 0, 0, z + 0.05, [(0, 0), (0.03, 0.012), (0.042, 0.04), (0.03, 0.07), (0.014, 0.1), (0, 0.1)], "bulb", 20)
    lamp_light(0, 0, z + 0.03, 7, 0.045)


def ceiling_light(p, w, d):
    r, z = w / 2, H - 0.27
    lathe("rose", 0, 0, H - 0.04, [(0, 0), (0.055, 0), (0.055, 0.04), (0, 0.04)], "brass")
    tube("stem", [(0, 0, H - 0.03), (0, 0, z)], 0.006, "brass")
    lathe("globe", 0, 0, z - 2 * r, [(r * math.sin(math.pi * i / 14), r - r * math.cos(math.pi * i / 14)) for i in range(15)], "globe", 28, smooth=80)
    lamp_light(0, 0, z - 2 * r - 0.05, 11, 0.09, (1, 0.88, 0.74))


def rug(p, w, d):
    box("rug", -w / 2, w / 2, -d / 2, d / 2, 0, 0.014, "rug", bevel=0.006)
    for x in (-w / 2, w / 2 - 0.05):
        box("border", x, x + 0.05, -d / 2, d / 2, 0.0002, 0.0155, "rust", bevel=0.005)


def curtain(p, w, d):
    top, folds = p.get("height", H - 0.23), max(3, round(w * 14))
    nx, nz, phase = folds * 12, 14, random.random() * 6
    vertices = []
    for k in range(nz + 1):
        t = k / nz
        for i in range(nx + 1):
            u = i / nx
            wave = d * 0.4 * (0.75 + 0.35 * (1 - t)) * math.sin(u * folds * 2 * math.pi + phase + 0.5 * math.sin(3 * t + u * 5))
            vertices.append(((u - 0.5) * w, wave, 0.012 + (top - 0.012) * t))
    faces = [(k * (nx + 1) + i, k * (nx + 1) + i + 1, (k + 1) * (nx + 1) + i + 1, (k + 1) * (nx + 1) + i) for k in range(nz) for i in range(nx)]
    o = add(new_mesh("curtain", vertices, faces), "curtain", "own", smooth=True, uv=False)
    uv = uv_layer(o.data).data
    for loop in o.data.loops:
        i, k = loop.vertex_index % (nx + 1), loop.vertex_index // (nx + 1)
        uv[loop.index].uv = (i / nx * w * 1.9 / 0.27, k / nz * top / 0.27)
    tube("rod", [(-w / 2 - 0.06, 0, top + 0.015), (w / 2 + 0.06, 0, top + 0.015)], 0.011, "brass")


def frame(w, h, back, mat, thick, deep):
    for x0, x1, z0, z1 in ((-w / 2, -w / 2 + thick, 0, h), (w / 2 - thick, w / 2, 0, h), (-w / 2 + thick, w / 2 - thick, 0, thick), (-w / 2 + thick, w / 2 - thick, h - thick, h)):
        box("frame", x0, x1, back + 0.002, back + deep, z0, z1, mat, bevel=0.0015)


def picture(p, w, d):
    h, back, edge = p.get("height", 0.7), -d / 2, 0.068
    frame(w, h, back, "oak", 0.018, 0.026)
    box("mount", -w / 2 + 0.018, w / 2 - 0.018, back + 0.004, back + 0.012, 0.018, h - 0.018, "paper", bevel=0)
    name = f"print{int(p.get('print', 1))}"
    if name not in MATERIALS:
        m = material(name, rough=0.7)
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = image(os.path.join(ASSETS, "made", name + ".jpg"), "sRGB")
        m.node_tree.links.new(t.outputs[0], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    x, y = w / 2 - edge, -(back + 0.0135)
    o = add(new_mesh("print", [(-x, y, edge), (x, y, edge), (x, y, h - edge), (-x, y, h - edge)], [(0, 1, 2, 3)]), name, uv=False)
    # the print is upright, 7 x 10: it is cropped, never stretched
    ratio = (x * 2) / (h - 2 * edge) / 0.7
    u, v = min(1, ratio) / 2, min(1, 1 / ratio) / 2
    for loop, (a, b) in zip(uv_layer(o.data).data, ((-u, -v), (u, -v), (u, v), (-u, v))):
        loop.uv = (0.5 + a, 0.5 + b)


def mirror(p, w, d):
    h, back = p.get("height", 0.8), -d / 2
    frame(w, h, back, "brass", 0.012, 0.022)
    box("mirror", -w / 2 + 0.012, w / 2 - 0.012, back + 0.004, back + 0.012, 0.012, h - 0.012, "mirror", bevel=0)


def glass_sheet(*r):
    o = box("glass", *r, "glass", bevel=0)
    o["charts"] = "glass"


def shower(p, w, d):
    box("tray", -w / 2, w / 2, -d / 2 + 0.01, d / 2, 0, 0.03, "ceramic", bevel=0.008)
    box("wall", -w / 2, w / 2, -d / 2, -d / 2 + 0.01, 0, 2.2, "tiles", bevel=0, grain=2)
    for x in (-w / 2, w / 2 - 0.008):
        glass_sheet(x, x + 0.008, -d / 2 + 0.01, d / 2, 0.03, 2.05)
    glass_sheet(-w / 2, 0, d / 2 - 0.008, d / 2, 0.03, 2.05)
    y = -d / 2 + 0.03
    tube("pipe", [(0, y, 1), (0, y, 2.12), (0, y + 0.04, 2.16), (0, y + 0.32, 2.16)], 0.01, "brass")
    lathe("head", 0, y + 0.32, 2.125, [(0, 0), (0.11, 0), (0.112, 0.008), (0.02, 0.02), (0.012, 0.04), (0, 0.04)], "brass")
    tube("mixer", [(-0.08, y + 0.02, 1.05), (0.08, y + 0.02, 1.05)], 0.02, "brass")


def toilet(p, w, d):
    r, y = w / 2, d / 2 - w / 2 * 1.42
    lathe("bowl", 0, y, 0.1, [(0, 0), (r * 0.5, 0), (r * 0.72, 0.05), (r * 0.92, 0.16), (r * 0.98, 0.27), (r * 0.99, 0.3)], "ceramic", 40, 1.42)
    lathe("lid", 0, y, 0.4, [(0, 0), (r, 0), (r, 0.012), (r * 0.97, 0.03), (r * 0.8, 0.036), (0, 0.038)], "ceramic", 40, 1.42)
    box("back", -r * 0.7, r * 0.7, -d / 2, y, 0.17, 0.4, "ceramic", bevel=0.02)
    box("plate", -0.11, 0.11, -d / 2, -d / 2 + 0.012, 0.95, 1.09, "white", bevel=0.004)


def basin(p, w, d):
    box("unit", -w / 2, w / 2, -d / 2, d / 2 - 0.01, 0.42, 0.78, "walnut", bevel=0.004, grain=0)
    box("gap", -w / 2 + 0.002, w / 2 - 0.002, d / 2 - 0.0105, d / 2 - 0.0085, 0.598, 0.602, "black", bevel=0)
    box("top", -w / 2, w / 2, -d / 2, d / 2, 0.78, 0.805, "terrazzo", bevel=0.003)
    lathe("bowl", 0, 0.02, 0.805, [(0, 0), (0.09, 0), (0.16, 0.05), (0.19, 0.12), (0.183, 0.122), (0.15, 0.055), (0.08, 0.012), (0, 0.01)], "ceramic", 44)
    y = -d / 2 + 0.03
    tube("tap", [(0, y, 0.805), (0, y, 1.03), (0, y + 0.03, 1.06), (0, y + 0.12, 1.05), (0, y + 0.13, 1.02)], 0.01, "brass")


def block(p, w, d):
    box("block", -w / 2, w / 2, -d / 2, d / 2, 0, p.get("height", 0.8), p.get("material", "white"), bevel=0.006)


BUILD = {
    "sofa": sofa, "bed": bed, "kitchen": kitchen, "chair": chair, "wardrobe": wardrobe, "sideboard": sideboard,
    "rug": rug, "curtain": curtain, "picture": picture, "mirror": mirror, "pendant": pendant, "ceiling_light": ceiling_light,
    "shower": shower, "toilet": toilet, "basin": basin, "block": block, "table": table,
    "coffee_table": lambda p, w, d: table(p, w, d, 0.4), "side_table": lambda p, w, d: table(p, w, d, 0.5),
    "floor_lamp": lambda p, w, d: lamp(p, p.get("height", 1.55), 0.14, 0.21, 0.26, 9),
    "table_lamp": lambda p, w, d: lamp(p, p.get("height", 0.42), 0.06, 0.12, 0.17, 3.2),
    "model": lambda p, w, d: model(p),
}


def place(p):
    global ROOM
    ROOM = p["room"]
    BUILT.clear()
    BUILD[p["type"]](p, *p["size"])
    bpy.context.view_layer.update()
    where = Matrix.Translation((p["at"][0], -p["at"][1], p["z"])) @ Matrix.Rotation(-rad(p["rot"]), 4, "Z")
    for o in BUILT:
        o.matrix_world = where @ o.matrix_world


# ---------------------------------------------------------------- walls, floors, doors and windows
WALLS = {w["id"]: w["rect"] for w in PLAN["walls"]}


def vertical(r):
    return r[2] - r[0] < r[3] - r[1]


def wall_side(room, across, at, facing, start, end):
    """One side of a room with its openings. across 'x': the wall runs north-south, at x = at."""
    walls, holes = [], []
    for wall_id, r in WALLS.items():
        face = (r[2] if facing > 0 else r[0]) if across == "x" else (r[3] if facing > 0 else r[1])
        a, b = (r[1], r[3]) if across == "x" else (r[0], r[2])
        if vertical(r) == (across == "x") and abs(face - at) < 0.011 and b > start and a < end:
            walls.append((max(a, start), min(b, end)))
            holes += [(o["from"], o["to"], o["sill"], o["head"]) for o in PLAN["openings"] if o["wall"] == wall_id and o["to"] > start and o["from"] < end]
    spot = start  # where two rooms touch with no wall between them, the side stays open
    for a, b in sorted(walls) + [(end, end)]:
        if a - spot > 0.001:
            holes.append((spot, a, 0, H))
        spot = max(spot, b)
    holes = [(max(a, start), min(b, end), z0, z1) for a, b, z0, z1 in holes]
    along = sorted({start, end, *[h[0] for h in holes], *[h[1] for h in holes]})
    up = sorted({0, H, *[h[2] for h in holes], *[h[3] for h in holes]})
    vertices, faces, known = [], [], {}

    def corner(a, z):
        if (a, z) not in known:
            known[a, z] = len(vertices)
            vertices.append((at, -a, z) if across == "x" else (a, -at, z))
        return known[a, z]

    for a, b in zip(along, along[1:]):
        for z0, z1 in zip(up, up[1:]):
            if not any(h[0] < (a + b) / 2 < h[1] and h[2] < (z0 + z1) / 2 < h[3] for h in holes):
                faces.append((corner(a, z0), corner(b, z0), corner(b, z1), corner(a, z1)))
    if faces:
        o = new_mesh("wall", vertices, faces)
        if o.data.polygons[0].normal.dot(Vector((facing, 0, 0) if across == "x" else (0, -facing, 0))) < 0:
            o.data.flip_normals()
        add(o, "wall_" + room["wall"].lower()[1:], grain=2)
    if room["floor"] == "wood":  # skirting
        spot = start
        for a, b in sorted((h[0] - 0.07, h[1] + 0.07) for h in holes if h[2] < 0.05) + [(end, end)]:
            if a - spot > 0.05:
                c = sorted((at, at + facing * 0.013))
                box("skirting", *((*c, spot, a) if across == "x" else (spot, a, *c)), 0, 0.075, "white", bevel=0.003)
            spot = max(spot, b)


def planks(x0, y0, x1, y1):
    """Real boards: each one has its own piece of texture and its own shade."""
    wide, gap, edge = 0.165, 0.0012, 0.0015
    vertices, faces, uvs, shades = [], [], [], []
    for i in range(math.ceil((x1 - x0) / wide)):
        a, b = x0 + i * wide, min(x0 + (i + 1) * wide, x1)
        y = y0 - random.random() * 1.4
        while y < y1:
            long = random.uniform(1.1, 2.1)
            p, q = max(y, y0), min(y + long, y1)
            y += long
            if q - p < 0.01 or b - a < 0.01:
                continue
            u0, v0, flip = random.random() * 3, random.random() * 3, random.choice((1, -1))
            light, warm = random.gauss(1, 0.065), random.gauss(0, 0.02)
            g, e, k = gap, gap + edge, len(vertices)
            outer = [(a + g, p + g), (b - g, p + g), (b - g, q - g), (a + g, q - g)]
            inner = [(a + e, p + e), (b - e, p + e), (b - e, q - e), (a + e, q - e)]
            vertices += [(x, -yy, -edge) for x, yy in outer] + [(x, -yy, 0) for x, yy in inner]
            uv = [((x - a + u0) * flip / 1.83, (yy - p + v0) / 1.83) for x, yy in outer + inner]
            for f in ((7, 6, 5, 4), (1, 5, 4, 0), (2, 6, 5, 1), (3, 7, 6, 2), (0, 4, 7, 3)):
                faces.append([k + j for j in f])
                uvs += [uv[j] for j in f]
                shades += [(light + warm, light, light - warm, 1)] * 4
    o = new_mesh("floor", vertices, faces)
    layer = uv_layer(o.data).data
    for i, u in enumerate(uvs):
        layer[i].uv = u
    colour = o.data.color_attributes.new("Shade", "FLOAT_COLOR", "CORNER")
    for i, c in enumerate(shades):
        colour.data[i].color = c
    for p in o.data.polygons:
        if p.normal.z < -0.01:
            p.flip()
    add(o, "planks", uv=False)
    under = quad("under", [(x0, -y1, -0.0025), (x1, -y1, -0.0025), (x1, -y0, -0.0025), (x0, -y0, -0.0025)], "gap", (0, 0, 1))
    under["share"] = 0.03  # nearly hidden: little room in the light map


def room_shell(room):
    x0, y0, x1, y1 = room["rect"]
    wall_side(room, "x", x0, 1, y0, y1)
    wall_side(room, "x", x1, -1, y0, y1)
    wall_side(room, "y", y0, 1, x0, x1)
    wall_side(room, "y", y1, -1, x0, x1)
    quad("ceiling", [(x0, -y0, H), (x1, -y0, H), (x1, -y1, H), (x0, -y1, H)], "ceiling", (0, 0, -1))
    if room["floor"] == "wood":
        planks(x0, y0, x1, y1)
    else:
        quad("floor", [(x0, -y1, 0), (x1, -y1, 0), (x1, -y0, 0), (x0, -y0, 0)], room["floor"], (0, 0, 1))


def opening(o):
    global ROOM
    r = WALLS[o["wall"]]
    v = vertical(r)
    c0, c1 = (r[0], r[2]) if v else (r[1], r[3])
    a, b, sill, head = o["from"], o["to"], o["sill"], o["head"]
    middle = (a + b) / 2

    def beside(side):
        c = c1 + 0.05 if side > 0 else c0 - 0.05
        x, y = (c, middle) if v else (middle, c)
        return next((q for q in PLAN["rooms"] if q["rect"][0] < x < q["rect"][2] and q["rect"][1] < y < q["rect"][3]), None)
    room = next((q for q in PLAN["rooms"] if q["id"] == o.get("into")), None) or beside(1) or beside(-1)
    ROOM, paint = room["id"], "wall_" + room["wall"].lower()[1:]

    def at(c, along, z):
        return (c, -along, z) if v else (along, -c, z)

    def part(name, a0, a1, d0, d1, z0, z1, mat="white", **more):
        d0, d1 = sorted((d0, d1))
        return box(name, *((d0, d1, a0, a1) if v else (a0, a1, d0, d1)), z0, z1, mat, **more)

    centre = Vector(at((c0 + c1) / 2, middle, (sill + head) / 2))
    reveals = [[at(c0, s, sill), at(c1, s, sill), at(c1, s, head), at(c0, s, head)] for s in (a, b)]
    reveals.append([at(c0, a, head), at(c1, a, head), at(c1, b, head), at(c0, b, head)])
    if sill > 0.05:
        reveals.append([at(c0, a, sill), at(c1, a, sill), at(c1, b, sill), at(c0, b, sill)])
    else:
        part("threshold", a, b, c0 - 0.01, c1 + 0.01, -0.01, 0.004, "walnut")
    for corners in reveals:
        quad("reveal", corners, paint, centre - sum((Vector(c) for c in corners), Vector()) / 4)

    if o["type"] == "window":
        out = o["outside"]
        inner, mid, t = c1 if out < 0 else c0, (c0 + c1) / 2 + out * 0.03, 0.055
        f0, f1 = mid - 0.03, mid + 0.03
        for r4 in ((a, a + t, sill, head), (b - t, b, sill, head), (a + t, b - t, sill, sill + t), (a + t, b - t, head - t, head)):
            part("frame", r4[0], r4[1], f0, f1, r4[2], r4[3], "oak")
        panes = 1 if b - a < 0.8 else 2 if b - a < 2 else 3
        for i in range(1, panes):
            p = a + (b - a) * i / panes
            part("mullion", p - 0.04, p + 0.04, f0, f1, sill + t, head - t, "oak")
        if panes > 1:
            p = a + (b - a) / panes
            part("handle", p - 0.008, p + 0.008, mid - out * 0.03, mid - out * 0.055, (sill + head) / 2 - 0.06, (sill + head) / 2 + 0.06, "brass", bevel=0.004)
        part("glass", a + t, b - t, mid - 0.004, mid + 0.004, sill + t, head - t, "glass", bevel=0)["charts"] = "glass"
        if sill > 0.5:
            part("sill", a - 0.04, b + 0.04, mid - out * 0.03, inner - out * 0.035, sill - 0.03, sill + 0.002, "terrazzo", bevel=0.004)
        # tells Cycles where the daylight comes in: much less noise
        light = bpy.data.lights.new("daylight", "AREA")
        light.shape, light.size, light.size_y = "RECTANGLE", b - a, head - sill
        light.cycles.is_portal = True
        q = bpy.data.objects.new("daylight", light)
        SCENE.collection.objects.link(q)
        q.location = at(c0 if out < 0 else c1, middle, (sill + head) / 2)
        q.rotation_euler = Vector((-out, 0, 0) if v else (0, out, 0)).to_track_quat("-Z", "Y").to_euler()
        return
    if o["type"] == "gap":
        return
    for side, c in ((-1, c0), (1, c1)):
        if beside(side):
            for a0, a1, z0 in ((a - 0.065, a + 0.004, 0), (b - 0.004, b + 0.065, 0), (a + 0.004, b - 0.004, head - 0.004)):
                part("architrave", a0, a1, c, c + side * 0.014, z0, head + 0.065, bevel=0.003)
    if o["type"] == "front":
        side = 1 if beside(1) else -1
        c = c1 if side > 0 else c0
        part("front door", a, b, c - side * 0.03, c - side * 0.085, 0.004, head, "walnut", bevel=0.003)
        for k in (1, 2, 3):
            part("groove", a + 0.002, b - 0.002, c - side * 0.0285, c - side * 0.031, head * k / 4 - 0.003, head * k / 4 + 0.003, "black", bevel=0)
        points = [(b - 0.09, 0.03), (b - 0.09, -0.03), (b - 0.2, -0.035)]
        tube("handle", [((c - side * k, s, 1.02) if v else (s, c - side * k, 1.02)) for s, k in points], 0.009, "brass")
        return
    # open door: built flat along x from the hinge, then turned to its place
    BUILT.clear()
    w, t = b - a - 0.01, 0.04
    box("door", 0.004, w, -t / 2, t / 2, 0.008, head - 0.004, "white", bevel=0.003)
    for side in (-1, 1):
        for z0, z1 in ((0.18, 0.95), (1.1, head - 0.15)):
            box("panel", 0.12, w - 0.12, *sorted((side * (t / 2 - 0.001), side * (t / 2 + 0.006))), z0, z1, "white", bevel=0.005)
        tube("handle", [(w - 0.07, side * t / 2, 1.02), (w - 0.07, side * (t / 2 + 0.045), 1.02), (w - 0.19, side * (t / 2 + 0.05), 1.02)], 0.008, "brass")
    x, y, dx, dy = o["leaf"]
    bpy.context.view_layer.update()
    turn = Matrix.Translation((x, -y, 0)) @ Matrix.Rotation(math.atan2(-dy, dx), 4, "Z")
    for q in BUILT:
        q.matrix_world = turn @ q.matrix_world


def daylight():
    """Sky photo with a low sun, turned so that the sun stands at plan['sun'] degrees from north."""
    world = bpy.data.worlds.new("sky")
    SCENE.world = world
    world.use_nodes = True
    nodes, link = world.node_tree.nodes, world.node_tree.links.new
    sky, where, turn, mix = (nodes.new("ShaderNode" + n) for n in ("TexEnvironment", "TexCoord", "Mapping", "Mix"))
    sky.image = image(os.path.join(ASSETS, "sky", "garden_nook.hdr"), "Linear Rec.709")
    sun = rad(PLAN.get("sun", 250))
    turn.inputs["Rotation"].default_value[2] = rad(-35.6) - math.atan2(math.cos(sun), math.sin(sun))  # -35.6: the sun in this photo
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1
    mix.inputs[7].default_value = (0.84, 0.98, 1.2, 1)  # cooler: the photo was taken at sunset
    link(where.outputs["Generated"], turn.inputs[0])
    link(turn.outputs[0], sky.inputs[0])
    link(sky.outputs[0], mix.inputs[6])
    link(mix.outputs[2], nodes["Background"].inputs[0])


for room in PLAN["rooms"]:
    ROOM = room["id"]
    room.setdefault("floor", "wood")
    room_shell(room)
for o in PLAN["openings"]:
    opening(o)
for p in PLAN["furniture"]:
    place(p)
daylight()
bpy.context.view_layer.update()
os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "build", "house.blend"), compress=True)
print(f"house ready: {len(bpy.data.objects)} objects, {sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')} faces")
