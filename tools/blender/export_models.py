"""Экспорт моделей из Blender для игры: геометрия в glTF + запечённые текстуры.

    blender -b --factory-startup -P tools/blender/export_models.py -- ПАПКА [--only имя,имя] [--draft]

Для каждой модели в ПАПКА/ИМЯ/ появляются:
    ИМЯ.gltf, ИМЯ.bin               геометрия с UV, без материалов
    diff.png, ao.png, rough.png, metal.png, emit.png (если есть светящиеся детали)
Дальше tools/build_models.py собирает из них игровой .bam (как у моделей Poly Haven).

Что делает скрипт с каждой моделью:
* применяет модификаторы, превращает кривые в сетку, выбрасывает стекло (в игре нет прозрачности);
* склеивает детали в один объект (у наборов — в части с именами, которые ищет игра);
* сдвигает модель так, чтобы её габариты совпали с габаритами старой модели (tools/blender/ref_bounds.json);
* делает UV-развёртку и запекает цвет, затенение, шероховатость, металличность и свечение.
"""
import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import importlib  # noqa: E402

import kit  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = Path(argv[0]).resolve()
ONLY = None
if "--only" in argv:
    ONLY = set(argv[argv.index("--only") + 1].split(","))
DRAFT = "--draft" in argv
PART = [int(v) for v in argv[argv.index("--part") + 1].split("/")] if "--part" in argv else None   # --part 1/3
REF = json.loads((HERE / "ref_bounds.json").read_text("utf-8"))

# Наборы: имя детали, которую ищет игра → какие объекты в неё входят ("*" — все, иначе префикс имени).
KITS = {
    "modular_pipes": {"pipe_200cm_metal": "pipe_200cm_metal", "pipe_thin_200cm_metal": "pipe_thin_200cm_metal"},
    "modular_electric_cables": {"cable_straight_long": "cable_straight_long", "cable_lightswitch": "cable_lightswitch",
                                "cable_mount": "cable_mount"},
    "modular_airduct_rectangular_01": {"modular_airduct_rectangular_01_tripple_01": "*"},
    "rollershutter_door": {"rollershutter_door": "*"},
}
NO_ALIGN = set(KITS)       # у наборов начало координат не важно: игра сама ставит деталь по габаритам

MODELS = {}
for f in sorted(HERE.glob("models_*.py")):
    mod = importlib.import_module(f.stem)
    for name, fn in mod.MODELS:
        MODELS[name] = fn


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    world = bpy.data.worlds.new("w")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
    world.light_settings.distance = .5
    kit.MATS.clear()
    kit.build_materials()


SHARP_ANGLE = math.radians(50)


def sharpen(mesh):
    """Рёбра с изломом больше 50° — острые: плоские днища и грани больше не «круглятся»
    от соседних стенок, фаски (шаг 45°) и цилиндры остаются гладкими."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.) > SHARP_ANGLE:
            e.smooth = False
    bm.to_mesh(mesh)
    bm.free()


def triangulate(ob):
    """Треугольники до запекания: касательные игры и карты нормалей считаются по одной и той же сетке."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.to_mesh(ob.data)
    bm.free()


def meshify(root):
    """Деталь за деталью: применённые модификаторы, мировые координаты, без стекла. Возвращает [объект]."""
    dg = bpy.context.evaluated_depsgraph_get()
    result = []
    for ob in list(root.children_recursive):
        if ob.type not in ("MESH", "CURVE", "FONT"):
            continue
        mat = ob.material_slots[0].material if ob.material_slots else None
        if mat is not None and mat.name == "glass":
            continue
        mesh = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
        mesh.transform(ob.matrix_world)
        if not len(mesh.polygons):
            bpy.data.meshes.remove(mesh)
            continue
        sharpen(mesh)
        new = bpy.data.objects.new(ob.name, mesh)
        kit.CUR["coll"].objects.link(new)
        result.append(new)
    for ob in list(root.children_recursive):
        bpy.data.objects.remove(ob)
    return result


def group_parts(name, objs):
    """{имя детали: [объекты]} — по таблице KITS или одна деталь на всю модель."""
    spec = KITS.get(name)
    if not spec:
        return {name + "_geo": objs}
    groups = {part: [] for part in spec}
    for ob in objs:
        for part, prefix in spec.items():
            if prefix == "*" or ob.name.startswith(prefix):
                groups[part].append(ob)
                break
        else:
            groups.setdefault(ob.name, []).append(ob)
    return {k: v for k, v in groups.items() if v}


def join(objs, name):
    objs[0].name = name
    if len(objs) > 1:
        with bpy.context.temp_override(active_object=objs[0], selected_editable_objects=objs, selected_objects=objs):
            bpy.ops.object.join()
    objs[0].data.name = name + "_mesh"
    return objs[0]


def bounds(objs):
    pts = [ob.matrix_world @ Vector(c) for ob in objs for c in ob.bound_box]
    return Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))), \
        Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))


def align(name, objs):
    """Сдвигает модель к габаритам старой: центр по X и Y, по Z — пол, потолок или центр."""
    ref = REF.get(name)
    if not ref or name in NO_ALIGN:
        return None
    lo, hi = bounds(objs)
    rlo, rhi = Vector(ref["lo"]), Vector(ref["hi"])
    delta = Vector(((rlo.x + rhi.x - lo.x - hi.x) / 2, (rlo.y + rhi.y - lo.y - hi.y) / 2, 0))
    if abs(rlo.z) <= abs(rhi.z) and abs(rlo.z) < .06:
        delta.z = rlo.z - lo.z                       # предмет стоит на полу
    elif abs(rhi.z) < .06:
        delta.z = rhi.z - hi.z                       # предмет висит на потолке
    else:
        delta.z = (rlo.z + rhi.z - lo.z - hi.z) / 2
    for ob in objs:
        ob.data.transform(Matrix.Translation(delta))
    size, rsize = hi - lo, rhi - rlo
    return [round(size[i] / max(rsize[i], 1e-6), 2) for i in range(3)]


def used_materials(objs):
    mats = []
    for ob in objs:
        for slot in ob.material_slots:
            if slot.material and slot.material not in mats:
                mats.append(slot.material)
    return mats


def principled(mat):
    return mat.node_tree.nodes["Principled BSDF"]


def target(mats, img):
    for mat in mats:
        nt = mat.node_tree
        node = nt.nodes.get("BAKE") or nt.nodes.new("ShaderNodeTexImage")
        node.name = "BAKE"
        node.image = img
        nt.nodes.active = node


def new_image(name, res, data):
    img = bpy.data.images.new(name, res, res, alpha=False)
    img.colorspace_settings.name = "Non-Color" if data else "sRGB"
    return img


def save(img, path):
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()


def bake(kind, mats, objs, res, folder, filename, data=True, **options):
    img = new_image(filename, res, data)
    target(mats, img)
    with bpy.context.temp_override(active_object=objs[0], selected_objects=objs, selected_editable_objects=objs):
        bpy.ops.object.bake(type=kind, margin=8, margin_type="EXTEND", use_clear=True, **options)
    save(img, folder / filename)
    bpy.data.images.remove(img)


def bake_input(socket, mats, objs, res, folder, filename, data=True):
    """Запекает вход материала (цвет, шероховатость, металличность) через Emission.

    Обычное запекание DIFFUSE даёт для металла чёрный цвет: у него нет диффузной части."""
    saved = []
    for mat in mats:
        nt = mat.node_tree
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        saved.append((nt, out, out.inputs["Surface"].links[0].from_socket))
        em = nt.nodes.new("ShaderNodeEmission")
        em.name = "TMP_EM"
        src = principled(mat).inputs[socket]
        v = src.default_value
        em.inputs["Color"].default_value = tuple(v) if hasattr(v, "__len__") else (v, v, v, 1)
        if src.is_linked:
            nt.links.new(src.links[0].from_socket, em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    bake("EMIT", mats, objs, res, folder, filename, data=data)
    for nt, out, link in saved:
        nt.links.new(link, out.inputs["Surface"])
        nt.nodes.remove(nt.nodes["TMP_EM"])


def bake_emission(mats, objs, res, folder):
    """Свечение с единичной яркостью (оттенок сохраняется), остальное — чёрное."""
    lit = [(m, principled(m).inputs["Emission Strength"].default_value) for m in mats]
    if not any(s > .01 for _m, s in lit):
        return False
    for mat, strength in lit:
        if strength > .01:
            principled(mat).inputs["Emission Strength"].default_value = 1.0
    bake("EMIT", mats, objs, res, folder, "emit.png", data=False)
    for mat, strength in lit:
        principled(mat).inputs["Emission Strength"].default_value = strength
    return True


def process(name, fn):
    folder = OUT / name
    folder.mkdir(parents=True, exist_ok=True)
    root = fn()
    bpy.context.view_layer.update()
    objs = meshify(root)
    parts = group_parts(name, objs)
    joined = [join(group, part) for part, group in parts.items()]
    ratio = align(name, joined)
    lo, hi = bounds(joined)
    size = max(hi - lo)
    res = 128 if DRAFT else (512 if size < .5 else 2048 if size > 5 else 1024)
    for ob in joined:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = joined[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.02)
    bpy.ops.object.mode_set(mode="OBJECT")
    for ob in joined:
        triangulate(ob)
    mats = used_materials(joined)
    scene = bpy.context.scene
    scene.cycles.samples = 1
    scene.cycles.samples = 2
    bake_input("Base Color", mats, joined, res, folder, "diff.png", data=False)
    scene.cycles.samples = 1
    bake_input("Roughness", mats, joined, res, folder, "rough.png")
    bake_input("Metallic", mats, joined, res, folder, "metal.png")
    scene.cycles.samples = 4
    bake("NORMAL", mats, joined, res, folder, "nor.png", normal_space="TANGENT")
    scene.cycles.samples = 8 if DRAFT else 24
    bake("AO", mats, joined, res // 2, folder, "ao.png")      # мягкие тени: половины размера достаточно
    scene.cycles.samples = 1
    emissive = bake_emission(mats, joined, res, folder)
    # Экспорт: корень-пустышка с именем модели и детали под ним.
    rootobj = bpy.data.objects.new(name, None)
    kit.CUR["coll"].objects.link(rootobj)
    for ob in joined:
        ob.parent = rootobj
    bpy.ops.object.select_all(action="DESELECT")
    rootobj.select_set(True)
    for ob in joined:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(folder / (name + ".gltf")), export_format="GLTF_SEPARATE", use_selection=True,
                              export_materials="NONE", export_yup=True, export_tangents=True, export_apply=False, export_cameras=False,
                              export_lights=False)
    (folder / "info.json").write_text(json.dumps({"emissive": emissive, "res": res, "parts": list(parts),
                                                  "ratio": ratio}), "utf-8")
    print("EXPORTED", name, "res", res, "ratio", ratio, "parts", len(joined), "tris", sum(len(o.data.polygons) for o in joined))
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)


names = [n for n in MODELS if not ONLY or n in ONLY]
if PART:
    names = names[PART[0] - 1::PART[1]]
for n in names:
    setup_scene() if n == names[0] else None
    try:
        kit.CUR["coll"] = None
        t0 = time.time()
        process(n, MODELS[n])
        print("TIME", n, round(time.time() - t0, 1), flush=True)
    except Exception as e:                      # одна ошибка не должна ронять всю партию
        import traceback
        traceback.print_exc()
        print("EXPORT FAILED", n, repr(e))
