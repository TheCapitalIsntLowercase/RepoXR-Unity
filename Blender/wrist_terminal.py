# Builds the RepoXR wrist terminal: an original low-poly wrist computer in R.E.P.O.'s chunky style.
# Run: blender --background --factory-startup --python wrist_terminal.py -- <out_dir>
# Outputs WristTerminal.blend, WristTerminal.fbx, WristTerminal_Palette.png and preview renders.
#
# Axes (Blender): forearm along +Y (towards the hand), +Z out of the back of the wrist.
# The screen faces +Z; screen "up" is +X, screen "right" is +Y.

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

out_dir = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.dirname(__file__)
os.makedirs(out_dir, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------------------------------------------------------------- palette texture (64x64, 8x8 cells of 8 px)
PAL = {
    "body":   (0.20, 0.22, 0.20),
    "body2":  (0.15, 0.16, 0.15),
    "trim":   (0.93, 0.58, 0.10),
    "strap":  (0.10, 0.09, 0.085),
    "metal":  (0.52, 0.53, 0.55),
    "bezel":  (0.05, 0.05, 0.055),
    "screen": (0.015, 0.045, 0.03),
    "red":    (0.80, 0.12, 0.08),
    "green":  (0.20, 0.85, 0.35),
}
CELL = {name: i for i, name in enumerate(PAL)}
SIZE, CELLPX, PER_ROW = 64, 8, 8

random.seed(7)
img = bpy.data.images.new("WristTerminal_Palette", SIZE, SIZE, alpha=False)
pixels = [0.0] * (SIZE * SIZE * 4)
for name, col in PAL.items():
    cx, cy = (CELL[name] % PER_ROW) * CELLPX, (CELL[name] // PER_ROW) * CELLPX
    for y in range(cy, cy + CELLPX):
        for x in range(cx, cx + CELLPX):
            # light wear noise, like the game's low-res painted metal
            n = 1.0 + (random.random() - 0.5) * (0.0 if name in ("screen", "green") else 0.18)
            i = (y * SIZE + x) * 4
            pixels[i:i + 4] = [min(1, col[0] * n), min(1, col[1] * n), min(1, col[2] * n), 1.0]
img.pixels = pixels
img.filepath_raw = os.path.join(out_dir, "WristTerminal_Palette.png")
img.file_format = "PNG"
img.save()

mat = bpy.data.materials.new("WristTerminal")
mat.use_nodes = True
bsdf = mat.node_tree.nodes["Principled BSDF"]
tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
tex.image = img
tex.interpolation = "Closest"
mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.7


def paint(obj, cell_name, faces=None):
    """Map faces into the centre of a palette cell (planar per face, so noise reads as wear)."""
    me = obj.data
    if not me.uv_layers:
        me.uv_layers.new()
    uv = me.uv_layers.active.data
    cx, cy = (CELL[cell_name] % PER_ROW) * CELLPX, (CELL[cell_name] // PER_ROW) * CELLPX
    u0, v0, span = (cx + 1) / SIZE, (cy + 1) / SIZE, (CELLPX - 2) / SIZE
    for poly in me.polygons:
        if faces is not None and poly.index not in faces:
            continue
        nrm = poly.normal
        ax = max(range(3), key=lambda k: abs(nrm[k]))
        a, b = [k for k in range(3) if k != ax]
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv[li].uv = (u0 + (co[a] * 20 % 1) * span, v0 + (co[b] * 20 % 1) * span)


def finish(obj, cell_name):
    obj.data.materials.append(mat)
    paint(obj, cell_name)
    return obj


def apply_mods(obj):
    bpy.context.view_layer.objects.active = obj
    for m in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def box(name, size, loc, cell, bevel=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, 1, "ANGLE"
        apply_mods(o)
    return finish(o, cell)


def cyl(name, verts, r, depth, loc, rot, cell):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    return finish(o, cell)


def open_band(name, r_out, thick, length, y, cell, verts=16, gap_deg=70):
    """A cuff band around the forearm (Y axis) with an opening underneath."""
    bm = bmesh.new()
    half_gap = math.radians(gap_deg) / 2
    start, end = -math.pi / 2 + half_gap, 3 * math.pi / 2 - half_gap
    rings = []
    for r in (r_out, r_out - thick):
        for yy in (y - length / 2, y + length / 2):
            ring = []
            for i in range(verts + 1):
                t = start + (end - start) * i / verts
                ring.append(bm.verts.new((math.cos(t) * r, yy, math.sin(t) * r)))
            rings.append(ring)
    o_a, o_b, i_a, i_b = rings
    for i in range(verts):
        bm.faces.new((o_a[i], o_a[i + 1], o_b[i + 1], o_b[i]))          # outer
        bm.faces.new((i_b[i], i_b[i + 1], i_a[i + 1], i_a[i]))          # inner
        bm.faces.new((i_a[i], i_a[i + 1], o_a[i + 1], o_a[i]))          # back rim
        bm.faces.new((o_b[i], o_b[i + 1], i_b[i + 1], i_b[i]))          # front rim
    for ring_o, ring_i in ((o_a, i_a), (o_b, i_b)):
        pass
    for k in (0, verts):  # close the two edges of the gap
        bm.faces.new((o_a[k], o_b[k], i_b[k], i_a[k]) if k == 0 else (o_b[k], o_a[k], i_a[k], i_b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return finish(o, cell)


# ---------------------------------------------------------------- geometry (metres)
ARM_R = 0.046
parts = []

parts.append(open_band("Cuff", ARM_R + 0.006, 0.006, 0.105, 0.0, "strap"))
parts.append(open_band("TrimBack", ARM_R + 0.009, 0.004, 0.010, -0.050, "trim"))
parts.append(open_band("TrimFront", ARM_R + 0.009, 0.004, 0.010, 0.050, "trim"))

top = ARM_R + 0.004
parts.append(box("Housing", (0.084, 0.116, 0.026), (0, 0, top + 0.013), "body", bevel=0.006))
parts.append(box("Bezel", (0.074, 0.102, 0.006), (0, 0, top + 0.028), "bezel", bevel=0.0025))
SCREEN_Z = top + 0.0313
parts.append(box("Screen", (0.064, 0.090, 0.0006), (0, 0, SCREEN_Z), "screen"))

# side controls: dial and two buttons on +X (screen-top side), vents on -X
parts.append(cyl("Dial", 8, 0.009, 0.010, (0.046, -0.022, top + 0.013), (0, math.radians(90), 0), "trim"))
parts.append(cyl("DialCap", 8, 0.0045, 0.004, (0.0525, -0.022, top + 0.013), (0, math.radians(90), 0), "metal"))
parts.append(box("ButtonA", (0.006, 0.010, 0.008), (0.044, 0.014, top + 0.016), "red", bevel=0.0015))
parts.append(box("ButtonB", (0.006, 0.010, 0.008), (0.044, 0.031, top + 0.016), "metal", bevel=0.0015))
for i in range(3):
    parts.append(box(f"Vent{i}", (0.003, 0.060, 0.0035), (-0.0425, 0.0, top + 0.006 + i * 0.0065), "body2"))

# antenna stub at the elbow end with a status light tip
ANT_LEN, ANT_TILT = 0.034, math.radians(25)
ant_base = Vector((0.030, -0.060, top + 0.016))  # on the back wall, clear of the bezel
ant_dir = Vector((0, -math.sin(ANT_TILT), math.cos(ANT_TILT)))  # leans back towards the elbow
parts.append(cyl("Antenna", 6, 0.0026, ANT_LEN, ant_base + ant_dir * (ANT_LEN / 2), (ANT_TILT, 0, 0), "metal"))
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.0045, location=ant_base + ant_dir * ANT_LEN)
tip = bpy.context.object
tip.name = "AntennaTip"
parts.append(finish(tip, "red"))

# bolts on the housing corners and a status LED by the screen
for sx in (-1, 1):
    for sy in (-1, 1):
        parts.append(cyl(f"Bolt{sx}{sy}", 6, 0.0028, 0.003,
                         (sx * 0.0375, sy * 0.054, top + 0.0265), (0, 0, 0), "metal"))
parts.append(box("LED", (0.004, 0.004, 0.002), (0.0335, 0.047, top + 0.0315), "green"))

# straps' buckle blocks on the cuff sides
for sx in (-1, 1):
    parts.append(box(f"Buckle{sx}", (0.008, 0.030, 0.014), (sx * (ARM_R + 0.007), 0.0, 0.0), "metal", bevel=0.002))

# ---------------------------------------------------------------- join into one mesh, keep a screen anchor
bpy.ops.object.select_all(action="DESELECT")
for p in parts:
    p.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
device = bpy.context.object
device.name = "WristTerminal"
bpy.ops.object.shade_flat()

anchor = bpy.data.objects.new("ScreenAnchor", None)
anchor.empty_display_type = "ARROWS"
anchor.empty_display_size = 0.02
anchor.location = (0, 0, SCREEN_Z + 0.0005)
anchor.parent = device
scene.collection.objects.link(anchor)

tris = sum(len(p.vertices) - 2 for p in device.data.polygons)
print(f"[wrist_terminal] triangles={tris}")
assert tris < 1500, "over the prop budget"

# ---------------------------------------------------------------- export
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, "WristTerminal.blend"))
bpy.ops.export_scene.fbx(
    filepath=os.path.join(out_dir, "WristTerminal.fbx"),
    use_selection=False, object_types={"MESH", "EMPTY"},
    apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y",
    bake_space_transform=True, mesh_smooth_type="FACE", path_mode="STRIP")

# ---------------------------------------------------------------- preview renders
scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys() else "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y = 900, 700
world = bpy.data.worlds.new("W")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.35, 0.36, 0.38, 1)
scene.world = world

# stand-in forearm for scale
bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=ARM_R, depth=0.30, location=(0, 0.02, 0), rotation=(math.radians(90), 0, 0))
arm = bpy.context.object
arm_mat = bpy.data.materials.new("Arm")
arm_mat.diffuse_color = (0.55, 0.5, 0.45, 1)
arm_mat.use_nodes = True
arm_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.45, 0.42, 0.38, 1)
arm.data.materials.append(arm_mat)

bpy.ops.object.light_add(type="SUN", rotation=(math.radians(40), math.radians(20), math.radians(30)))
bpy.context.object.data.energy = 3.5

cam_data = bpy.data.cameras.new("Cam")
cam_data.lens = 70
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
target = Vector((0, 0, top + 0.01))
for name, pos in (("preview_three_quarter", (0.20, -0.16, 0.20)), ("preview_top", (0.0, 0.0001, 0.34)), ("preview_side", (0.30, 0.02, 0.06))):
    cam.location = pos
    cam.rotation_euler = (target - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(out_dir, name + ".png")
    bpy.ops.render.render(write_still=True)

print("[wrist_terminal] done")
