# Builds the RepoXR wrist terminal: an original low-poly wrist computer styled to sit next to R.E.P.O.'s map tool
# (worn cream plastic, painted brown edges, scratches and grime, retro TV screen, orange power button).
# Run: blender --background --factory-startup --python wrist_terminal.py -- <out_dir>
# Outputs WristTerminal.blend/.fbx, WristTerminal_Albedo.png (baked, 512 px) and preview renders.
#
# Axes (Blender): forearm along +Y (towards the hand), +Z out of the back of the wrist. Origin at the bottom of
# the saddle; the straps are generated in game to fit the arm (see RepoXR WristHud).
# Children: ScreenAnchor (empty at the screen centre), MapScreen (quad, UV 0..1, the map feed goes here).

import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

out_dir = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(os.path.dirname(__file__), "out")
os.makedirs(out_dir, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
TEX = 512

# ---------------------------------------------------------------- painted material (baked later)
COLORS = {
    "cream":   (0.76, 0.60, 0.38),
    "cream2":  (0.86, 0.73, 0.50),
    "leather": (0.30, 0.17, 0.09),
    "glass":   (0.035, 0.05, 0.045),
    "orange":  (0.95, 0.40, 0.06),
    "metal":   (0.55, 0.52, 0.47),
    "dark":    (0.09, 0.075, 0.06),
    "red":     (0.85, 0.10, 0.06),
    "green":   (0.25, 0.85, 0.30),
}
EDGE_BROWN = (0.42, 0.22, 0.07)
NO_WEAR = {"glass", "red", "green"}


def painted(name, base):
    """Principled material whose base colour fakes hand painting: brown worn edges, grime, scratches, AO."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    n, l = nt.nodes, nt.links
    bsdf = n["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.8

    col = n.new("ShaderNodeRGB")
    col.outputs[0].default_value = (*base, 1)
    if name in NO_WEAR:
        l.new(col.outputs[0], bsdf.inputs["Base Color"])
        return m

    tc = n.new("ShaderNodeTexCoord")

    # edge mask: bevelled normal deviates from the face normal near hard edges
    bev = n.new("ShaderNodeBevel")
    bev.inputs["Radius"].default_value = 0.005
    geo = n.new("ShaderNodeNewGeometry")
    dot = n.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
    l.new(bev.outputs[0], dot.inputs[0]); l.new(geo.outputs["Normal"], dot.inputs[1])
    edge = n.new("ShaderNodeMapRange")
    edge.inputs["From Min"].default_value, edge.inputs["From Max"].default_value = 0.992, 0.93
    l.new(dot.outputs["Value"], edge.inputs["Value"])
    # break the outline up like a brush stroke
    brk = n.new("ShaderNodeTexNoise"); brk.inputs["Scale"].default_value = 140; brk.inputs["Detail"].default_value = 3
    l.new(tc.outputs["Object"], brk.inputs["Vector"])
    edge_mul = n.new("ShaderNodeMath"); edge_mul.operation = "MULTIPLY"
    l.new(edge.outputs[0], edge_mul.inputs[0])
    brk_ramp = n.new("ShaderNodeMapRange"); brk_ramp.inputs["From Min"].default_value, brk_ramp.inputs["From Max"].default_value = 0.25, 0.5
    l.new(brk.outputs["Fac"], brk_ramp.inputs["Value"]); l.new(brk_ramp.outputs[0], edge_mul.inputs[1])

    # scratches: noise stretched along one axis
    mp = n.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (60, 900, 60)
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(35))
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    scr = n.new("ShaderNodeTexNoise"); scr.inputs["Scale"].default_value = 1; scr.inputs["Detail"].default_value = 1
    l.new(mp.outputs[0], scr.inputs["Vector"])
    scr_r = n.new("ShaderNodeMapRange"); scr_r.inputs["From Min"].default_value, scr_r.inputs["From Max"].default_value = 0.62, 0.72
    scr_r.inputs["To Max"].default_value = 0.45
    l.new(scr.outputs["Fac"], scr_r.inputs["Value"])

    # grime: soft blotches + specks
    gr = n.new("ShaderNodeTexNoise"); gr.inputs["Scale"].default_value = 35; gr.inputs["Detail"].default_value = 6
    l.new(tc.outputs["Object"], gr.inputs["Vector"])
    gr_r = n.new("ShaderNodeMapRange"); gr_r.inputs["From Min"].default_value, gr_r.inputs["From Max"].default_value = 0.45, 0.75
    gr_r.inputs["To Max"].default_value = 0.35
    l.new(gr.outputs["Fac"], gr_r.inputs["Value"])
    ao = n.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.01
    ao_inv = n.new("ShaderNodeMath"); ao_inv.operation = "SUBTRACT"; ao_inv.inputs[0].default_value = 1
    l.new(ao.outputs["AO"], ao_inv.inputs[1])
    grime = n.new("ShaderNodeMath"); grime.operation = "ADD"; grime.use_clamp = True
    l.new(gr_r.outputs[0], grime.inputs[0]); l.new(ao_inv.outputs[0], grime.inputs[1])

    def mix(a, b, fac):
        mx = n.new("ShaderNodeMix"); mx.data_type = "RGBA"
        l.new(fac, mx.inputs["Factor"])
        if isinstance(a, tuple): mx.inputs["A"].default_value = (*a, 1)
        else: l.new(a, mx.inputs["A"])
        if isinstance(b, tuple): mx.inputs["B"].default_value = (*b, 1)
        else: l.new(b, mx.inputs["B"])
        return mx.outputs["Result"]

    c = mix(col.outputs[0], (base[0] * 0.55, base[1] * 0.45, base[2] * 0.35), grime.outputs[0])
    c = mix(c, EDGE_BROWN, scr_r.outputs[0])
    c = mix(c, EDGE_BROWN, edge_mul.outputs[0])
    l.new(c, bsdf.inputs["Base Color"])
    return m


MATS = {k: painted(k, v) for k, v in COLORS.items()}


# ---------------------------------------------------------------- modelling helpers
def finish(o, mat):
    o.data.materials.append(MATS[mat])
    return o


def apply_mods(o):
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def box(name, size, loc, mat, bevel=0.0, segs=1, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, segs, "ANGLE"
        apply_mods(o)
    return finish(o, mat)


def cyl(name, verts, r, depth, loc, rot, mat, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    if bevel:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, 1, "ANGLE"
        apply_mods(o)
    return finish(o, mat)


def cone(name, verts, r1, r2, depth, loc, rot, mat):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    return finish(o, mat)


# ---------------------------------------------------------------- geometry (metres)
# Device only: the game wraps two straps around the arm at STRAP_Y, fitted to the arm's actual radius there.
# Origin: centre of the saddle's underside, which rests on the straps.
CASE_W, CASE_L, CASE_H = 0.060, 0.084, 0.022
SADDLE_H = 0.005
BODY_Z = SADDLE_H + CASE_H / 2
FACE_Z = SADDLE_H + CASE_H    # top face of the case
GLASS_W, GLASS_L = 0.048, 0.050
SCREEN_Y = 0.009              # screen sits towards the hand, controls towards the elbow
CTRL_Y = -0.031
STRAP_Y = 0.030               # strap centres, +-; must match WristHud.StrapOffset
parts = []

# saddle with a lug over each strap
parts.append(box("Saddle", (0.034, 0.074, SADDLE_H), (0, 0, SADDLE_H / 2), "dark", bevel=0.0015))
for y in (-STRAP_Y, STRAP_Y):
    parts.append(box(f"Lug{y}", (0.044, 0.018, SADDLE_H + 0.002), (0, y, SADDLE_H / 2 + 0.001), "cream2", bevel=0.0015))

# case
parts.append(box("Case", (CASE_W, CASE_L, CASE_H), (0, 0, BODY_Z), "cream", bevel=0.006, segs=2))
parts.append(box("SeamBand", (CASE_W + 0.002, CASE_L + 0.002, 0.003), (0, 0, BODY_Z - 0.003), "cream2", bevel=0.001))

# CRT screen: raised frame, recessed dark glass, and the map quad on top of the glass
parts.append(box("ScreenFrame", (GLASS_W + 0.010, GLASS_L + 0.012, 0.004), (0, SCREEN_Y, FACE_Z + 0.0012), "cream2", bevel=0.007, segs=3))
parts.append(box("ScreenLip", (GLASS_W + 0.004, GLASS_L + 0.004, 0.0035), (0, SCREEN_Y, FACE_Z + 0.0024), "dark", bevel=0.005, segs=3))
GLASS_Z = FACE_Z + 0.0042
parts.append(box("Glass", (GLASS_W, GLASS_L, 0.0008), (0, SCREEN_Y, GLASS_Z), "glass", bevel=0.0003))

# control strip at the elbow end: two knobs, a square button, speaker slots
for i, x in enumerate((-0.018, 0.018)):
    parts.append(cyl(f"Knob{i}", 12, 0.0062, 0.005, (x, CTRL_Y, FACE_Z + 0.0025), (0, 0, 0), "cream2", bevel=0.0012))
    parts.append(cyl(f"KnobCap{i}", 8, 0.003, 0.0025, (x, CTRL_Y, FACE_Z + 0.0055), (0, 0, 0), "metal"))
parts.append(box("Button", (0.009, 0.007, 0.0035), (0, CTRL_Y, FACE_Z + 0.0017), "cream2", bevel=0.0012))
for i in range(3):
    parts.append(box(f"Slot{i}", (0.0025, 0.012, 0.001), (-0.003 + i * 0.003, CTRL_Y - 0.0075, FACE_Z + 0.0002), "dark"))

# orange power button on the outer wall, like the map tool's
parts.append(cyl("Power", 10, 0.0048, 0.005, (CASE_W / 2 + 0.0015, -0.014, BODY_Z + 0.0015), (0, math.radians(90), 0), "orange", bevel=0.0012))
parts.append(box("PowerMark", (0.001, 0.001, 0.0045), (CASE_W / 2 + 0.0042, -0.014, BODY_Z + 0.003), "dark"))

# speaker grille on the inner wall
for r in range(2):
    for c in range(3):
        parts.append(cyl(f"Grille{r}{c}", 6, 0.0013, 0.002, (-(CASE_W / 2 + 0.0004), -0.008 + c * 0.0065, BODY_Z - 0.002 + r * 0.0065),
                         (0, math.radians(90), 0), "dark"))

# antenna: tapered cone with a rod and red tip light
ant_base = Vector((0.023, -0.040, FACE_Z - 0.003))
tilt = math.radians(28)
ant_dir = Vector((0, -math.sin(tilt), math.cos(tilt)))
parts.append(cone("AntennaBase", 8, 0.0055, 0.0034, 0.009, ant_base + ant_dir * 0.0045, (tilt, 0, 0), "cream2"))
parts.append(cyl("AntennaRod", 6, 0.0014, 0.020, ant_base + ant_dir * 0.019, (tilt, 0, 0), "metal"))
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.003, location=ant_base + ant_dir * 0.030)
tip = bpy.context.object; tip.name = "AntennaTip"
parts.append(finish(tip, "red"))

# frame screws and status LEDs
for sx in (-1, 1):
    for sy in (-1, 1):
        parts.append(cyl(f"Screw{sx}{sy}", 6, 0.0017, 0.002,
                         (sx * (GLASS_W / 2 + 0.0028), SCREEN_Y + sy * (GLASS_L / 2 + 0.0032), FACE_Z + 0.0032), (0, 0, 0), "metal"))
parts.append(cyl("LEDGreen", 6, 0.0017, 0.002, (0.0085, CTRL_Y - 0.0075, FACE_Z + 0.0005), (0, 0, 0), "green"))
parts.append(cyl("LEDRed", 6, 0.0017, 0.002, (-0.0115, CTRL_Y - 0.0075, FACE_Z + 0.0005), (0, 0, 0), "red"))

# ---------------------------------------------------------------- join, unwrap, bake
bpy.ops.object.select_all(action="DESELECT")
for p in parts:
    p.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
device = bpy.context.object
device.name = "WristTerminal"

bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.006, area_weight=0.0, scale_to_bounds=True)
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.shade_flat()

albedo = bpy.data.images.new("WristTerminal_Albedo", TEX, TEX, alpha=False)
for m in device.data.materials:
    node = m.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = albedo
    m.node_tree.nodes.active = node

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 32
scene.render.bake.use_pass_direct = False
scene.render.bake.use_pass_indirect = False
scene.render.bake.use_pass_color = True
scene.render.bake.margin = 4
bpy.ops.object.select_all(action="DESELECT")
device.select_set(True)
bpy.context.view_layer.objects.active = device
bpy.ops.object.bake(type="DIFFUSE")
albedo.filepath_raw = os.path.join(out_dir, "WristTerminal_Albedo.png")
albedo.file_format = "PNG"
albedo.save()

# one material in the export, using the baked image
final = bpy.data.materials.new("WristTerminal")
final.use_nodes = True
img_node = final.node_tree.nodes.new("ShaderNodeTexImage")
img_node.image = albedo
img_node.interpolation = "Closest"
final.node_tree.links.new(img_node.outputs["Color"], final.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
final.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
device.data.materials.clear()
device.data.materials.append(final)

# ---------------------------------------------------------------- map screen quad and anchor (children, not joined)
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, SCREEN_Y, GLASS_Z + 0.0006))
map_quad = bpy.context.object
map_quad.name = "MapScreen"
map_quad.scale = (GLASS_W - 0.002, GLASS_L - 0.002, 1)
bpy.ops.object.transform_apply(scale=True)
map_mat = bpy.data.materials.new("WristMapScreen")
map_mat.diffuse_color = (0.02, 0.05, 0.03, 1)
map_quad.data.materials.append(map_mat)
map_quad.parent = device

anchor = bpy.data.objects.new("ScreenAnchor", None)
anchor.empty_display_type = "ARROWS"
anchor.empty_display_size = 0.02
anchor.location = (0, SCREEN_Y, GLASS_Z + 0.0012)
anchor.parent = device
scene.collection.objects.link(anchor)

tris = sum(len(p.vertices) - 2 for p in device.data.polygons)
print(f"[wrist_terminal] triangles={tris}")
assert tris < 4000, "over the prop budget"

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, "WristTerminal.blend"))
bpy.ops.export_scene.fbx(
    filepath=os.path.join(out_dir, "WristTerminal.fbx"),
    use_selection=False, object_types={"MESH", "EMPTY"},
    apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y",
    bake_space_transform=True, mesh_smooth_type="FACE", path_mode="STRIP")

# ---------------------------------------------------------------- preview renders (EEVEE, map quad shows a test grid)
grid = bpy.data.images.new("Grid", 64, 64)
grid.generated_type = "COLOR_GRID"
map_mat.use_nodes = True
g = map_mat.node_tree.nodes.new("ShaderNodeTexImage"); g.image = grid; g.interpolation = "Closest"
em = map_mat.node_tree.nodes["Principled BSDF"]
map_mat.node_tree.links.new(g.outputs["Color"], em.inputs["Emission Color"])
em.inputs["Emission Strength"].default_value = 0.6
em.inputs["Base Color"].default_value = (0, 0, 0, 1)

engines = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys()
scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y = 900, 700
world = bpy.data.worlds.new("W")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.32, 0.33, 0.35, 1)
scene.world = world
bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.022, depth=0.30, location=(0, 0.02, -0.025), rotation=(math.radians(90), 0, 0))
arm = bpy.context.object
arm_mat = bpy.data.materials.new("Arm")
arm_mat.use_nodes = True
arm_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.25, 0.25, 0.27, 1)
arm.data.materials.append(arm_mat)
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(40), math.radians(20), math.radians(30)))
bpy.context.object.data.energy = 3.5
cam_data = bpy.data.cameras.new("Cam"); cam_data.lens = 60
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
target = Vector((0, 0, FACE_Z - 0.008))
for name, pos in (("preview_three_quarter", (0.22, -0.20, 0.22)), ("preview_top", (0.0, 0.0001, 0.36)),
                  ("preview_side", (0.32, 0.02, 0.07)), ("preview_back", (-0.20, 0.22, 0.18))):
    cam.location = pos
    cam.rotation_euler = (target - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(out_dir, name + ".png")
    bpy.ops.render.render(write_still=True)

print("[wrist_terminal] done")
