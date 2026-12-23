"""Катушечный магнитофон «Катушка-17» — подробная модель в Blender.

    blender -b --factory-startup -P tools/blender/reel_recorder.py -- ВЫХОДНАЯ_ПАПКА [качество]

Перед запуском: python tools/blender/reel_textures.py qa/blender/tex
Делает: сцену с моделью, два рендера (общий план и крупный план) и файл .blend.
Размеры в метрах: корпус 0.40 × 0.32 × 0.13, верхняя панель на высоте z = 0.13.
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = Path(argv[0] if argv else "qa/blender").resolve()
QUALITY = argv[1] if len(argv) > 1 else "draft"       # draft | final
TEX = OUT / "tex" if (OUT / "tex").exists() else Path(__file__).resolve().parents[2] / "qa" / "blender" / "tex"
OUT.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
TOP = 0.13                                               # высота верхней панели


# ------------------------------------------------------------------ материалы
def new_material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    out.location, bsdf.location = (600, 0), (300, 0)
    return m, nt, bsdf


def node(nt, kind, x=0, y=0, **kw):
    n = nt.nodes.new(kind)
    n.location = (x, y)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def set_in(b, name, value):
    b.inputs[name].default_value = value


def bevel_normal(nt, bsdf, radius=0.0012):
    """Скруглённые блики на гранях: нормаль из узла Bevel (только Cycles)."""
    b = node(nt, "ShaderNodeBevel", -200, -300)
    b.inputs["Radius"].default_value = radius
    b.samples = 6
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return b


def noise_bump(nt, bsdf, scale, strength, bevel=None, coord="Object", detail=8):
    tc = node(nt, "ShaderNodeTexCoord", -900, -300)
    nz = node(nt, "ShaderNodeTexNoise", -700, -300)
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    bump = node(nt, "ShaderNodeBump", -450, -300)
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(tc.outputs[coord], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
    if bevel is not None:
        nt.links.new(bevel.outputs["Normal"], bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return nz


def make_paint(name, color, rough=.55, bump=.12, scale=900, metal=0.):
    m, nt, b = new_material(name)
    set_in(b, "Base Color", (*color, 1))
    set_in(b, "Roughness", rough)
    set_in(b, "Metallic", metal)
    bv = bevel_normal(nt, b)
    noise_bump(nt, b, scale, bump, bv)
    return m


def make_metal(name, color, rough=.25, aniso=0.):
    m, nt, b = new_material(name)
    set_in(b, "Base Color", (*color, 1))
    set_in(b, "Metallic", 1.)
    set_in(b, "Roughness", rough)
    if aniso:
        set_in(b, "Anisotropic", aniso)
    bv = bevel_normal(nt, b)
    noise_bump(nt, b, 500, .05, bv)
    return m


def make_brushed():
    """Матовый алюминий верхней панели со шлифовкой вдоль оси X и надписями из PNG."""
    m, nt, b = new_material("brushed aluminium")
    tc = node(nt, "ShaderNodeTexCoord", -1100, 200)
    mp = node(nt, "ShaderNodeMapping", -900, 200)
    mp.inputs["Scale"].default_value = (3, 900, 900)
    nz = node(nt, "ShaderNodeTexNoise", -700, 200)
    nz.inputs["Scale"].default_value = 1.
    nz.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    ramp = node(nt, "ShaderNodeValToRGB", -500, 200)
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .35, .75
    ramp.color_ramp.elements[0].color = (.42, .42, .42, 1)
    ramp.color_ramp.elements[1].color = (.62, .62, .62, 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    bump = node(nt, "ShaderNodeBump", -350, -150)
    bump.inputs["Strength"].default_value = .18
    bump.inputs["Distance"].default_value = .0006
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    # надписи
    img = node(nt, "ShaderNodeTexImage", -700, 500)
    img.image = bpy.data.images.load(str(TEX / "plate_legend.png"))
    img.image.colorspace_settings.name = "sRGB"
    img.interpolation = "Cubic"
    mix = node(nt, "ShaderNodeMix", -100, 350, data_type="RGBA")
    mix.inputs[6].default_value = (.5, .51, .53, 1)       # A: алюминий
    nt.links.new(img.outputs["Color"], mix.inputs[7])      # B: краска надписей
    nt.links.new(img.outputs["Alpha"], mix.inputs[0])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    rmix = node(nt, "ShaderNodeMath", -100, 100, operation="MULTIPLY")
    nt.links.new(ramp.outputs["Color"], rmix.inputs[0])
    nt.links.new(img.outputs["Alpha"], rmix.inputs[1])
    rough = node(nt, "ShaderNodeMath", 100, 100, operation="ADD")
    rough.inputs[1].default_value = 0.
    nt.links.new(ramp.outputs["Color"], rough.inputs[0])
    nt.links.new(rough.outputs[0], b.inputs["Roughness"])
    # метал там, где нет краски
    inv = node(nt, "ShaderNodeMath", -100, -50, operation="SUBTRACT")
    inv.inputs[0].default_value = 1.
    nt.links.new(img.outputs["Alpha"], inv.inputs[1])
    nt.links.new(inv.outputs[0], b.inputs["Metallic"])
    set_in(b, "Anisotropic", .55)
    return m


def make_glass(name="glass"):
    m, nt, b = new_material(name)
    set_in(b, "Base Color", (1, 1, 1, 1))
    set_in(b, "Roughness", .02)
    set_in(b, "IOR", 1.45)
    set_in(b, "Transmission Weight", 1.)
    set_in(b, "Specular IOR Level", .12)
    return m


def make_image_mat(name, path, rough=.35):
    m, nt, b = new_material(name)
    img = node(nt, "ShaderNodeTexImage", -400, 100)
    img.image = bpy.data.images.load(str(path))
    img.interpolation = "Cubic"
    nt.links.new(img.outputs["Color"], b.inputs["Base Color"])
    set_in(b, "Roughness", rough)
    set_in(b, "Specular IOR Level", .3)
    return m


def make_wood():
    m, nt, b = new_material("walnut veneer")
    tc = node(nt, "ShaderNodeTexCoord", -1200, 0)
    mp = node(nt, "ShaderNodeMapping", -1000, 0)
    mp.inputs["Scale"].default_value = (1, 18, 18)
    wave = node(nt, "ShaderNodeTexWave", -800, 0, wave_type="BANDS", bands_direction="X")
    wave.inputs["Scale"].default_value = 14
    wave.inputs["Distortion"].default_value = 5
    wave.inputs["Detail"].default_value = 3
    wave.inputs["Detail Scale"].default_value = 1.5
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    ramp = node(nt, "ShaderNodeValToRGB", -500, 0)
    ramp.color_ramp.elements[0].color = (.045, .021, .010, 1)
    ramp.color_ramp.elements[1].color = (.17, .085, .040, 1)
    nt.links.new(wave.outputs["Color"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    set_in(b, "Roughness", .36)
    set_in(b, "Coat Weight", .35)
    set_in(b, "Coat Roughness", .15)
    bv = bevel_normal(nt, b, .0015)
    bump = node(nt, "ShaderNodeBump", -250, -250)
    bump.inputs["Strength"].default_value = .15
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bv.outputs["Normal"], bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def make_emission(name, color, strength):
    m, nt, b = new_material(name)
    set_in(b, "Base Color", (*color, 1))
    set_in(b, "Emission Color", (*color, 1))
    set_in(b, "Emission Strength", strength)
    set_in(b, "Roughness", .15)
    return m


def make_concrete():
    m, nt, b = new_material("concrete")
    tc = node(nt, "ShaderNodeTexCoord", -900, 0)
    nz = node(nt, "ShaderNodeTexNoise", -700, 0)
    nz.inputs["Scale"].default_value = 18
    nz.inputs["Detail"].default_value = 12
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = node(nt, "ShaderNodeValToRGB", -450, 0)
    ramp.color_ramp.elements[0].color = (.025, .027, .028, 1)
    ramp.color_ramp.elements[1].color = (.075, .078, .078, 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    set_in(b, "Roughness", .75)
    bump = node(nt, "ShaderNodeBump", -250, -250)
    bump.inputs["Strength"].default_value = .4
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


MAT = {}


def build_materials():
    MAT["alu"] = make_brushed()
    MAT["body"] = make_paint("wrinkle paint", (.010, .011, .012), .62, .22, 1500)
    MAT["black"] = make_paint("black plastic", (.008, .008, .009), .42, .05, 700)
    MAT["bakelite"] = make_paint("bakelite", (.025, .018, .014), .22, .03, 400)
    MAT["cream"] = make_paint("cream key", (.62, .58, .46), .3, .03, 500)
    MAT["redkey"] = make_paint("red key", (.45, .035, .025), .3, .03, 500)
    MAT["chrome"] = make_metal("chrome", (.82, .83, .85), .12)
    MAT["steel"] = make_metal("steel", (.55, .56, .58), .32, .3)
    MAT["brass"] = make_metal("brass", (.78, .55, .22), .3)
    MAT["rubber"] = make_paint("rubber", (.006, .006, .006), .85, .1, 300)
    MAT["flange"] = make_metal("reel flange", (.62, .64, .67), .22, .2)
    MAT["tape"] = make_paint("tape", (.09, .045, .022), .32, .05, 1200)
    MAT["tapepack"] = make_paint("tape pack", (.075, .036, .018), .4, .15, 600)
    MAT["glass"] = make_glass()
    MAT["wood"] = make_wood()
    MAT["lamp"] = make_emission("record lamp", (1, .05, .03), 18)
    MAT["floor"] = make_concrete()
    MAT["meter_l"] = make_image_mat("meter L", TEX / "meter_l.png")
    MAT["meter_r"] = make_image_mat("meter R", TEX / "meter_r.png")
    MAT["needle"] = make_paint("needle", (.01, .01, .01), .4, 0, 300)
    MAT["screw"] = make_metal("screw", (.5, .5, .52), .35)


# ------------------------------------------------------------------ примитивы
COLL = bpy.data.collections.new("recorder")
scene.collection.children.link(COLL)


def put(obj, mat=None, smooth=True, parent=None):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    COLL.objects.link(obj)
    if mat:
        obj.data.materials.append(MAT[mat])
    if smooth and obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True
    if parent is not None:
        obj.parent = parent
    return obj


def apply_scale(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.select_set(False)


def bevel(obj, width=.0015, segs=3, angle=40):
    m = obj.modifiers.new("bevel", "BEVEL")
    m.width, m.segments, m.limit_method = width, segs, "ANGLE"
    m.angle_limit = math.radians(angle)
    m.harden_normals = False


def box(name, size, loc, mat, bev=.0015, segs=3, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    apply_scale(o)
    if bev:
        bevel(o, bev, segs)
    return put(o, mat, True, parent)


def cyl(name, r, depth, loc, mat, verts=48, rot=(0, 0, 0), bev=0., parent=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    if bev:
        bevel(o, bev, 2, 35)
    return put(o, mat, True, parent)


def torus(name, R, r, loc, mat, rot=(0, 0, 0), segs=96, parent=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=segs, minor_segments=10,
                                     location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    return put(o, mat, True, parent)


def plane(name, w, h, loc, mat, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = (w, h, 1)
    apply_scale(o)
    return put(o, mat, True, parent)


def boolean(obj, cutter, op="DIFFERENCE"):
    m = obj.modifiers.new("cut", "BOOLEAN")
    m.object, m.operation, m.solver = cutter, op, "EXACT"
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def knob(name, x, y, r=.0165, h=.0145):
    """Ручка с накаткой, юбкой, колпачком и белой риской."""
    base = Vector((x, y, TOP))
    n = 28
    bm = bmesh.new()
    vs = [bm.verts.new((math.cos(math.pi * 2 * i / (2 * n)) * (r if i % 2 == 0 else r * .925),
                        math.sin(math.pi * 2 * i / (2 * n)) * (r if i % 2 == 0 else r * .925), 0)) for i in range(2 * n)]
    face = bm.faces.new(vs)
    ex = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, vec=(0, 0, h), verts=[v for v in ex["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = base + Vector((0, 0, .004))
    COLL.objects.link(o)
    bevel(o, .0009, 2, 50)
    put(o, "bakelite")
    cyl(name + " skirt", r * 1.2, .0045, base + Vector((0, 0, .00225)), "chrome", 64, bev=.0006)
    cyl(name + " cap", r * .66, .0028, base + Vector((0, 0, .004 + h + .0008)), "chrome", 48, bev=.0008)
    cyl(name + " dimple", r * .22, .0012, base + Vector((0, 0, .004 + h + .0024)), "black", 24)
    ang = math.radians(35)
    box(name + " mark", (.0016, r * .6, .0006), base + Vector((math.cos(ang) * r * .6 * -1, -math.sin(ang) * r * .6 * -1, .004 + h + .0012)),
        "chrome", bev=.0002, segs=1, rot=(0, 0, ang))


def screw(name, loc, r=.0036, parent=None):
    cyl(name, r, .0018, loc, "screw", 24, bev=.0005, parent=parent)
    box(name + " slot a", (r * 1.6, .0006, .0004), loc + Vector((0, 0, .00095)), "black", 0, parent=parent)
    box(name + " slot b", (.0006, r * 1.6, .0004), loc + Vector((0, 0, .00095)), "black", 0, parent=parent)


# ------------------------------------------------------------------ сборка
def build():
    build_materials()
    # --- корпус
    box("case", (.40, .32, TOP - .0012), (0, 0, (TOP - .0012) / 2), "body", .004, 4)
    side_x = .2 + .0085
    for sx in (-1, 1):                                   # деревянные щёки
        box("wood cheek", (.017, .328, TOP + .006), (sx * side_x, 0, (TOP + .006) / 2 - .0005), "wood", .003, 4)
    # --- верхняя панель
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, TOP))
    plate = bpy.context.active_object
    plate.name = "top plate"
    plate.scale = (.40, .32, 1)
    apply_scale(plate)
    sol = plate.modifiers.new("solid", "SOLIDIFY")
    sol.thickness, sol.offset = .0035, -1
    put(plate, "alu")
    # --- ножки
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl("foot", .0115, .01, (sx * .17, sy * .13, -.005), "rubber", 32, bev=.0015)
    # --- катушки
    flange = cyl("flange", .082, .0022, (0, 0, 0), "flange", 128)
    for i in range(3):                                   # три окна в щёках
        a = math.radians(90 + i * 120)
        cut = cyl("hole", .0295, .02, (math.cos(a) * .0505, math.sin(a) * .0505, 0), "flange", 64)
        boolean(flange, cut)
    for cx in (-.105, .105):
        f = flange.copy()
        f.data = flange.data.copy()
        COLL.objects.link(f)
        f.location = (cx, .068, TOP + .0145)
        g = flange.copy()
        g.data = flange.data.copy()
        COLL.objects.link(g)
        g.location = (cx, .068, TOP + .0145 - .0125)
        for fl in (f, g):
            bevel(fl, .0004, 2)
        torus("flange rim", .0818, .0017, (cx, .068, TOP + .0145 + .0003), "flange", segs=128)
        torus("flange rim", .0818, .0017, (cx, .068, TOP + .0145 - .0125 + .0003), "flange", segs=128)
        cyl("pack", .056 if cx < 0 else .031, .0118, (cx, .068, TOP + .0145 - .0063), "tapepack", 96)
        cyl("core", .0235, .0118, (cx, .068, TOP + .0145 - .0063), "black", 64)
        cyl("hub", .0148, .013, (cx, .068, TOP + .0145 - .0062), "chrome", 6, bev=.001)
        cyl("spindle", .0056, .026, (cx, .068, TOP + .0145 + .004), "steel", 32)
        cyl("spindle cap", .0105, .0025, (cx, .068, TOP + .0145 + .0165), "chrome", 40, bev=.0008)
        screw("hub screw", Vector((cx, .068, TOP + .0145 + .0182)), .0035)
        for i in range(3):                               # лапки-фиксаторы на втулке
            a = math.radians(i * 120 + 20)
            box("hub dog", (.0022, .0075, .006), (cx + math.cos(a) * .0165, .068 + math.sin(a) * .0165, TOP + .0145 + .002),
                "steel", .0004, 1, rot=(0, 0, a - math.pi / 2))
    bpy.data.objects.remove(flange, do_unlink=True)
    # --- лентопротяжный тракт
    guides = [(-.098, -.018), (-.058, -.060), (.057, -.060)]
    for i, (gx, gy) in enumerate(guides):
        cyl("tape guide", .0036, .016, (gx, gy, TOP + .008), "steel", 24)
        cyl("tape guide flange", .0052, .0012, (gx, gy, TOP + .0145), "chrome", 24)
        cyl("tape guide base", .0055, .0012, (gx, gy, TOP + .0006), "chrome", 24)
    cyl("capstan", .0024, .026, (.078, -.063, TOP + .011), "chrome", 24)
    cyl("capstan base", .0058, .0035, (.078, -.063, TOP + .0017), "brass", 32, bev=.0006)
    cyl("pinch roller", .0072, .0085, (.078, -.0448, TOP + .0072), "rubber", 40)
    cyl("pinch pin", .0022, .0155, (.078, -.0448, TOP + .0093), "steel", 16)
    arm = box("pinch arm", (.0048, .026, .0024), (.078, -.032, TOP + .0125), "steel", .0006, 2)
    cyl("guide post R", .0036, .016, (.098, -.028, TOP + .008), "steel", 24)
    cyl("guide post R flange", .0052, .0012, (.098, -.028, TOP + .0145), "chrome", 24)
    # --- блок головок
    box("head cover", (.108, .024, .0075), (0, -.040, TOP + .00375), "black", .0014, 3)
    box("head cover lip", (.108, .004, .014), (0, -.0535, TOP + .007), "black", .001, 2)
    for hx, mat in ((-.032, "steel"), (0, "steel"), (.032, "steel")):
        box("head", (.0185, .0125, .0125), (hx, -.0515, TOP + .0092), mat, .0007, 2)
        box("head gap", (.0185, .0012, .0125), (hx, -.0582, TOP + .0092), "black", 0)
        box("head coil", (.0115, .0045, .0102), (hx, -.0448, TOP + .0092), "black", .0005, 1)
        for sx in (-1, 1):
            cyl("head screw", .0017, .0036, (hx + sx * .0125, -.0455, TOP + .011), "screw", 12)
    # --- лента (плоская кривая)
    pts = [(-.101, .0165, .0), (-.099, -.0165, 0), (-.0585, -.0585, 0), (.057, -.0585, 0),
           (.0715, -.0540, 0), (.0865, -.0420, 0), (.0925, -.0265, 0), (.0990, .0050, 0), (.1035, .0370, 0)]
    cu = bpy.data.curves.new("tape", "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, (x, y, _) in zip(sp.points, pts):
        p.co = (x, y, TOP + .0079, 1)
    cu.bevel_depth, cu.extrude = .00028, .0030
    cu.resolution_u = 4
    tape = bpy.data.objects.new("tape", cu)
    COLL.objects.link(tape)
    cu.materials.append(MAT["tape"])
    # --- индикаторы уровня
    for name, mx, key in (("meter L", -.122, "meter_l"), ("meter R", .122, "meter_r")):
        emp = bpy.data.objects.new(name, None)
        emp.location = (mx, -.083, TOP + .0005)
        emp.rotation_euler = Euler((math.radians(32), 0, 0))
        COLL.objects.link(emp)
        box(name + " housing", (.068, .050, .0095), (0, 0, .00475), "black", .0016, 3, parent=emp)
        plane(name + " face", .0545, .0385, (0, 0, .0098), key, parent=emp)
        plane(name + " glass", .0545, .0385, (0, 0, .0118), "glass", parent=emp).visible_shadow = False
        for sx, w, h in ((-1, .0026, .0385), (1, .0026, .0385)):
            box(name + " bezel", (w, h + .0026, .0035), (sx * (.0545 / 2 + .0013), 0, .0108), "chrome", .0004, 2, parent=emp)
        for sy in (-1, 1):
            box(name + " bezel", (.0545, .0026, .0035), (0, sy * (.0385 / 2 + .0013), .0108), "chrome", .0004, 2, parent=emp)
        ned = box(name + " needle", (.0007, .0335, .0004), (0, .0335 / 2 - .0188 + .0, .0104), "needle", 0, parent=emp)
        ned.location = (0, -.0188, .0104)
        ned.rotation_euler = Euler((0, 0, math.radians(-12 if mx < 0 else -3)))
        # точка вращения — внизу шкалы: сдвигаем меш на половину длины
        for v in ned.data.vertices:
            v.co.y += .0335 / 2
        cyl(name + " pivot", .0021, .0010, (0, -.0188, .0108), "chrome", 20, parent=emp)
        for sx in (-1, 1):
            for sy in (-1, 1):
                screw(name + " screw", Vector((sx * .0305, sy * .0212, .0108)), .0021, parent=emp)
    # --- ручки, клавиши, переключатель
    for kx in (-.15, -.095, .105, .15):
        knob(f"knob {kx}", kx, -.128)
    for i, kx in enumerate((-.035, -.012, .011, .034, .057)):
        box("key", (.0205, .036, .0115), (kx, -.1355, TOP + .0058), "redkey" if i == 3 else "cream", .0013, 3)
        box("key shine", (.016, .004, .0006), (kx, -.1235, TOP + .0118), "chrome", .0002, 1)
    box("key slot", (.126, .042, .0016), (.011, -.1345, TOP + .0008), "black", .0006, 1)
    box("key slot frame", (.131, .002, .0014), (.011, -.1545, TOP + .0007), "chrome", .0003, 1)
    box("key slot frame", (.131, .002, .0014), (.011, -.1145, TOP + .0007), "chrome", .0003, 1)
    cyl("lamp ring", .0066, .0022, (-.062, -.1065, TOP + .0011), "chrome", 32, bev=.0005)
    cyl("lamp", .0048, .0030, (-.062, -.1065, TOP + .0017), "lamp", 32, bev=.0008)
    # переключатель
    cyl("toggle nut", .0062, .0036, (-.062, -.146, TOP + .0018), "chrome", 6, bev=.0005)
    cyl("toggle lever", .0021, .0215, (-.062 + .0035, -.146 - .0025, TOP + .012), "chrome", 16,
        rot=(math.radians(10), math.radians(-15), 0))
    cyl("toggle tip", .0035, .0075, (-.062 + .0066, -.146 - .0046, TOP + .0235), "black", 20,
        rot=(math.radians(10), math.radians(-15), 0), bev=.0008)
    # --- передняя стенка: гнёзда DIN и джек
    for sx in (-.105, -.075):
        cyl("din ring", .0095, .0034, (sx, -.1612, .058), "chrome", 40, rot=(math.radians(90), 0, 0), bev=.0005)
        cyl("din hole", .0066, .0044, (sx, -.1620, .058), "black", 32, rot=(math.radians(90), 0, 0))
        for k in range(5):
            a = math.radians(-90 - 90 + k * 45)
            cyl("din pin", .0006, .0046, (sx + math.cos(a) * .0042, -.1624, .058 + math.sin(a) * .0042), "brass", 8,
                rot=(math.radians(90), 0, 0))
    cyl("jack ring", .0078, .0034, (.105, -.1612, .058), "chrome", 40, rot=(math.radians(90), 0, 0), bev=.0005)
    cyl("jack hole", .0043, .0044, (.105, -.1620, .058), "black", 32, rot=(math.radians(90), 0, 0))
    box("name plate", (.062, .0016, .018), (.04, -.1608, .054), "steel", .0006, 2)
    for sx in (-1, 1):
        screw("plate screw", Vector((.04 + sx * .0275, -.1616, .054)), .0021)
        scr = bpy.context.active_object
    # --- боковая решётка вентиляции (задняя кромка верхней панели)
    box("vent frame", (.12, .0032, .0125), (0, .1575, TOP - .0035), "black", .001, 2)
    for i in range(11):
        box("louver", (.0095, .0016, .0105), (-.05 + i * .01, .1592, TOP - .0035), "black", .0004, 1, rot=(math.radians(-28), 0, 0))
    # --- винты по углам панели
    for sx in (-1, 1):
        for sy in (-1, 1):
            screw("plate corner screw", Vector((sx * .190, sy * .1495, TOP + .0009)), .0036)


# ------------------------------------------------------------------ сцена и рендер
def build_scene():
    plane("floor", 3, 3, (0, 0, -.0102), "floor")
    # свет: тёплая настольная лампа слева-сверху, холодный контровой справа-сзади, тусклый зелёный от мониторов
    def area(name, loc, target, color, power, size, shape="RECTANGLE"):
        l = bpy.data.lights.new(name, "AREA")
        l.energy, l.size, l.color, l.shape = power, size, color, shape
        if shape == "RECTANGLE":
            l.size_y = size * .7
        o = bpy.data.objects.new(name, l)
        o.location = loc
        scene.collection.objects.link(o)
        d = Vector(target) - Vector(loc)
        o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        return o
    area("key", (-.42, -.30, .50), (0, 0, .1), (1, .72, .42), 38, .35)
    area("rim", (.48, .55, .28), (0, 0, .1), (.45, .62, 1.), 22, .30)
    area("monitor glow", (.25, -.55, .16), (0, -.05, .12), (.35, 1., .8), 5, .40)
    def card(name, loc, target, size, color, strength):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*color, 1)
        em.inputs["Strength"].default_value = strength
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(em.outputs[0], out.inputs[0])
        bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
        o = bpy.context.active_object
        o.name = name
        o.scale = size
        o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("Z", "Y").to_euler()
        o.data.materials.append(m)
        o.visible_camera = False
        o.visible_shadow = False
        for c in list(o.users_collection):
            c.objects.unlink(o)
        scene.collection.objects.link(o)
    card("softbox top", (0, -.1, 1.0), (0, 0, 0), (1.4, 1.0, 1), (1, .95, .88), 1.6)
    card("softbox left", (-.9, .05, .35), (0, 0, .1), (.8, .5, 1), (1, .85, .65), 2.5)
    card("softbox right", (.95, -.1, .3), (0, 0, .1), (.8, .45, 1), (.7, .82, 1), 1.8)
    card("softbox back", (0, .9, .4), (0, 0, .1), (1.2, .5, 1), (.9, .95, 1), 1.0)
    w = bpy.data.worlds.new("world")
    scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (.045, .05, .06, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.
    # камеры
    def camera(name, loc, target, lens, fstop):
        c = bpy.data.cameras.new(name)
        c.lens = lens
        c.dof.use_dof = True
        c.dof.aperture_fstop = fstop
        o = bpy.data.objects.new(name, c)
        o.location = loc
        scene.collection.objects.link(o)
        empty = bpy.data.objects.new(name + " target", None)
        empty.location = target
        scene.collection.objects.link(empty)
        tr = o.constraints.new("TRACK_TO")
        tr.target, tr.track_axis, tr.up_axis = empty, "TRACK_NEGATIVE_Z", "UP_Y"
        c.dof.focus_object = empty
        return o
    camera("wide", (.60, -.78, .48), (0, 0, .08), 58, 6.0)
    camera("close", (.10, -.30, .22), (.005, -.03, .13), 70, 7.0)
    camera("meters", (-.085, -.225, .20), (-.122, -.083, .142), 80, 9.0)


def render(cam_name, name, res=(1600, 1000)):
    scene.camera = bpy.data.objects[cam_name]
    scene.render.engine = "CYCLES"
    cy = scene.cycles
    cy.samples = 96 if QUALITY == "final" else 40
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.max_bounces = 10
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.device = "CPU"
    if QUALITY == "final":
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = "ONEAPI"
            prefs.get_devices()
            for d in prefs.devices:
                d.use = True
            cy.device = "GPU"
        except Exception:
            pass
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100 if QUALITY == "final" else 60
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = .3
    scene.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


build()
build_scene()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "reel_recorder.blend"))
for cam, nm in (("wide", "reel_wide"), ("close", "reel_close"), ("meters", "reel_meters")):
    if "--only" in argv and nm not in argv:
        continue
    render(cam, nm)
