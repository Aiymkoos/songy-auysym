"""Каталог моделей: собирает партию моделей в одну сцену и рендерит.

    blender -b --factory-startup -P tools/blender/catalog.py -- ПАПКА ПАРТИЯ [draft|final] [--export]

ПАРТИЯ — имя из BATCHES ниже. Модели лежат в models_*.py, у каждого файла список MODELS.
С ключом --export каждая модель сохраняется ещё и в assets_src/blender/ИМЯ.glb.
"""
import importlib
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kit  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = Path(argv[0]).resolve()
BATCH = argv[1]
QUALITY = argv[2] if len(argv) > 2 and argv[2] in ("draft", "final") else "draft"
EXPORT = "--export" in argv
OUT.mkdir(parents=True, exist_ok=True)

# (имена моделей, число колонок)
BATCHES = {
    "light": (["mounted_fluorescent_lights", "hanging_industrial_lamp", "caged_hanging_light", "industrial_wall_lamp",
               "desk_lamp_arm_01", "vintage_flashlight"], 3),
    "seats": (["modern_arm_chair_01", "SchoolChair_01", "SchoolDesk_01", "metal_stool_01", "painted_wooden_bench",
               "Rockingchair_01", "wheelchair_01", "metal_office_desk"], 4),
}
for f in sorted(HERE.glob("batch_*.py")):                       # партии, объявленные в файлах моделей
    pass

MODELS = {}
for f in sorted(HERE.glob("models_*.py")):
    mod = importlib.import_module(f.stem)
    for name, fn in mod.MODELS:
        MODELS[name] = fn
    BATCHES.update(getattr(mod, "BATCHES", {}))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
kit.build_materials()
kit.surface("floor_c", "#2c2e30", .85, 0., .3, 12.)


def bbox(root):
    pts = []
    for ob in [root] + list(root.children_recursive):
        if ob.type in ("MESH", "CURVE"):
            for c in ob.bound_box:
                pts.append(ob.matrix_world @ Vector(c))
    xs, ys, zs = zip(*pts)
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


names, ncols = BATCHES[BATCH]
roots = []
for n in names:
    try:
        roots.append((n, MODELS[n]()))
    except Exception as e:                                       # одна ошибка не должна ронять всю партию
        print("MODEL FAILED", n, repr(e))
bpy.context.view_layer.update()

sizes = []
for n, r in roots:
    lo, hi = bbox(r)
    sizes.append((lo, hi))
    print("SIZE", n, [round(v, 2) for v in (hi - lo)], "z0", round(lo.z, 3))
cell_w = max(hi.x - lo.x for lo, hi in sizes) + .3
tall = max(hi.z - lo.z for lo, hi in sizes)
rows_n = math.ceil(len(roots) / ncols)
cell_d = max(hi.y - lo.y for lo, hi in sizes) + .15 + (.75 * tall if rows_n > 1 else 0)
rows = math.ceil(len(roots) / ncols)
for i, ((n, r), (lo, hi)) in enumerate(zip(roots, sizes)):
    c, rw = i % ncols, i // ncols
    cx = (c - (ncols - 1) / 2) * cell_w
    cy = -(rw - (rows - 1) / 2) * cell_d
    r.location = (cx - (lo.x + hi.x) / 2, cy - (lo.y + hi.y) / 2, -lo.z)
    # подпись
    cu = bpy.data.curves.new("t_" + n, "FONT")
    cu.body = n
    cu.size = .06
    cu.align_x = "CENTER"
    t = bpy.data.objects.new("t_" + n, cu)
    scene.collection.objects.link(t)
    t.location = (cx, cy - cell_d / 2 + .02, .002)
    cu.materials.append(kit.glass("txt") if False else kit.emission("txt", "#f0f0e8", 2.5))

# если у лампы начало в точке подвеса — подвешиваем на высоте 1.4 м, чтобы было видно целиком
span_x, span_y = cell_w * ncols, cell_d * rows
floor = kit.plane(60, 60, (0, 0, -.001), "floor_c", name="floor")
floor.parent = None
scene.collection.objects.link(floor) if floor.name not in scene.collection.objects else None


def area(name, loc, target, color, power, size):
    l = bpy.data.lights.new(name, "AREA")
    l.energy, l.size, l.color = power, size, color
    o = bpy.data.objects.new(name, l)
    o.location = loc
    scene.collection.objects.link(o)
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


scale = max(span_x, span_y, 1.0)
area("key", (-scale * .5, -scale * .8, scale * .9), (0, 0, .3), (1, .84, .62), 420 * scale ** 2 * .25, scale * .8)
area("rim", (scale * .7, scale * .6, scale * .7), (0, 0, .3), (.55, .7, 1.), 260 * scale ** 2 * .25, scale * .7)
area("front", (scale * .3, -scale * 1.2, scale * .4), (0, 0, .3), (.8, .95, 1.), 120 * scale ** 2 * .25, scale)
w = bpy.data.worlds.new("w")
scene.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (.2, .21, .24, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = .35

cam = bpy.data.cameras.new("cam")
cam.lens = 34
co = bpy.data.objects.new("cam", cam)
scene.collection.objects.link(co)
tall = max(hi.z - lo.z for lo, hi in sizes)
dist = max(span_x * 1.25, span_y * 1.15 + tall * .6, 1.0)
elev = math.radians(46)
co.location = (0, -dist * math.cos(elev), dist * math.sin(elev) + tall * .25)
tgt = bpy.data.objects.new("tgt", None)
tgt.location = (0, 0, tall * .2)
scene.collection.objects.link(tgt)
tr = co.constraints.new("TRACK_TO")
tr.target, tr.track_axis, tr.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
scene.camera = co

scene.render.engine = "CYCLES"
cy = scene.cycles
cy.samples = 64 if QUALITY == "final" else 24
cy.use_denoising = True
cy.denoiser = "OPENIMAGEDENOISE"
cy.max_bounces = 8
cy.caustics_reflective = cy.caustics_refractive = False
cy.device = "CPU"
scene.render.resolution_x, scene.render.resolution_y = 1700, 1000
scene.render.resolution_percentage = 100 if QUALITY == "final" else 60
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = .2
scene.render.filepath = str(OUT / f"{BATCH}.png")
bpy.ops.render.render(write_still=True)
print("RENDERED", scene.render.filepath)

if EXPORT:
    exp = HERE.parents[1] / "assets_src" / "blender"
    exp.mkdir(parents=True, exist_ok=True)
    for n, r in roots:
        bpy.ops.object.select_all(action="DESELECT")
        for ob in [r] + list(r.children_recursive):
            ob.select_set(True)
        loc = r.location.copy()
        r.location = (0, 0, 0)
        bpy.ops.export_scene.gltf(filepath=str(exp / f"{n}.glb"), use_selection=True, export_format="GLB",
                                  export_apply=True, export_yup=True)
        r.location = loc
