"""Общий набор для моделей «Соңғы ауысым» в Blender: материалы и примитивы.

Модель = функция, которая рисует предмет в метрах: Z вверх, лицом к -Y, начало координат
на полу в центре (для светильников — в точке крепления). Каждая модель вызывает begin(имя)
и возвращает корень. Подробность умеренная: фаски в 1–2 сегмента, 24–32 грани, без мелких винтов.
"""
import math
import random

import bmesh
import bpy
from mathutils import Euler, Vector

CUR = {"coll": None, "root": None}
MATS = {}


def hexc(h):
    """'#rrggbb' → линейный цвет."""
    h = h.lstrip("#")
    return tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))


# ------------------------------------------------------------------ материалы
def _mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    return m, nt, b


def _n(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def surface(name, color, rough=.5, metal=0., bump=.08, scale=300., wear=0., wear_color="#4a2410",
            bevel=.003, coat=0., spec=.5, dents=.0, chips=0., chip_color="#8c8f92"):
    """Универсальный материал: цвет, шероховатость, рельеф, износ.

    wear — пятна ржавчины или грязи, dents — пологие вмятины, chips — сколы краски
    до металла вдоль рёбер. Рельеф рассчитан на текстуры 512–1024 px (зерно 5–20 мм)."""
    if name in MATS:
        return MATS[name]
    m, nt, b = _mat(name)
    link = nt.links.new
    base = hexc(color) if isinstance(color, str) else color
    b.inputs["Base Color"].default_value = (*base, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = .12
    tc = _n(nt, "ShaderNodeTexCoord").outputs["Object"]

    def noise(scale_, detail=6, rough_=.6):
        n = _n(nt, "ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale_
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough_
        link(tc, n.inputs["Vector"])
        return n.outputs["Fac"]

    def ramp(fac, lo, hi):
        n = _n(nt, "ShaderNodeMapRange")
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = lo, hi
        link(fac, n.inputs["Value"])
        return n.outputs["Result"]

    def op(kind, x, y):
        n = _n(nt, "ShaderNodeMath", operation=kind)
        for i, v in enumerate((x, y)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                link(v, n.inputs[i])
        return n.outputs[0]

    def mix(fac, x, y):
        n = _n(nt, "ShaderNodeMix", data_type="RGBA")
        for i, v in ((0, fac), (6, x), (7, y)):
            if isinstance(v, tuple):
                n.inputs[i].default_value = (*v, 1)
            else:
                link(v, n.inputs[i])
        return n.outputs[2]

    # Цвет: лёгкие разводы, чтобы крупные плоскости не были заливкой.
    tone = noise(3.5, 8, .65)
    col = mix(ramp(tone, .3, .7), tuple(c * .78 for c in base), tuple(min(1., c * 1.14) for c in base))
    rgh = op("ADD", op("MULTIPLY", op("SUBTRACT", tone, .5), .35), rough)
    met = metal
    height = op("MULTIPLY", noise(min(scale, 160.), 4), bump * .6)
    if dents:
        height = op("ADD", height, op("MULTIPLY", noise(6., 2, .4), dents))
    if wear:
        spots = ramp(noise(5., 9, .7), .72 - wear * .3, .80 - wear * .3)
        col = mix(spots, col, hexc(wear_color))
        rgh = op("MAXIMUM", rgh, op("MULTIPLY", spots, .85))
        height = op("SUBTRACT", height, op("MULTIPLY", spots, .12))
    if chips:
        # Ребро: где скруглённая нормаль расходится с настоящей; рваный край даёт шум.
        wide = _n(nt, "ShaderNodeBevel")
        wide.inputs["Radius"].default_value = .009
        wide.samples = 6
        dot = _n(nt, "ShaderNodeVectorMath", operation="DOT_PRODUCT")
        link(wide.outputs["Normal"], dot.inputs[0])
        link(_n(nt, "ShaderNodeNewGeometry").outputs["Normal"], dot.inputs[1])
        edge = op("SUBTRACT", 1., dot.outputs["Value"])
        chip = ramp(op("MULTIPLY", edge, op("ADD", op("MULTIPLY", noise(28., 8, .75), 2.6), -.75)), .05 / chips, .11 / chips)
        col = mix(chip, col, hexc(chip_color))
        met = op("MAXIMUM", op("MULTIPLY", chip, .25), metal)
        rgh = op("SUBTRACT", rgh, op("MULTIPLY", chip, .12))
        height = op("SUBTRACT", height, op("MULTIPLY", chip, .10))
    link(col, b.inputs["Base Color"])
    link(rgh, b.inputs["Roughness"])
    if not isinstance(met, (int, float)):
        link(met, b.inputs["Metallic"])
    bv = _n(nt, "ShaderNodeBevel")
    bv.inputs["Radius"].default_value = bevel
    bv.samples = 4
    bp = _n(nt, "ShaderNodeBump")
    bp.inputs["Strength"].default_value = 1.
    bp.inputs["Distance"].default_value = .01
    link(height, bp.inputs["Height"])
    link(bv.outputs["Normal"], bp.inputs["Normal"])
    link(bp.outputs["Normal"], b.inputs["Normal"])
    MATS[name] = m
    return m


def emission(name, color, strength=8.):
    if name in MATS:
        return MATS[name]
    m, nt, b = _mat(name)
    b.inputs["Base Color"].default_value = (*hexc(color), 1)
    b.inputs["Emission Color"].default_value = (*hexc(color), 1)
    b.inputs["Emission Strength"].default_value = strength
    MATS[name] = m
    return m


def glass(name="glass", tint="#e8f2ee"):
    if name in MATS:
        return MATS[name]
    m, nt, b = _mat(name)
    b.inputs["Base Color"].default_value = (*hexc(tint), 1)
    b.inputs["Roughness"].default_value = .04
    b.inputs["IOR"].default_value = 1.45
    b.inputs["Transmission Weight"].default_value = 1.
    b.inputs["Specular IOR Level"].default_value = .2
    MATS[name] = m
    return m


def wood(name, light="#9a6b3c", dark="#5a3a1c", scale=3., rough=.62, gloss=0.):
    """Дерево: волокна вдоль каждой доски (атрибут grain), свой тон у каждой доски, рельеф волокон."""
    if name in MATS:
        return MATS[name]
    m, nt, b = _mat(name)
    link = nt.links.new
    at = _n(nt, "ShaderNodeAttribute", attribute_name="grain")

    def noise(sc, detail, rough_=.6):
        mp = _n(nt, "ShaderNodeMapping")
        mp.inputs["Scale"].default_value = sc
        link(at.outputs["Vector"], mp.inputs["Vector"])
        n = _n(nt, "ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 1.
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough_
        link(mp.outputs["Vector"], n.inputs["Vector"])
        return n.outputs["Fac"]

    fibre = noise((scale * .9, scale * 24, scale * 24), 6, .65)
    tone = noise((.25, 1.5, 1.5), 3)
    ramp = _n(nt, "ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .34, .66
    ramp.color_ramp.elements[0].color = (*hexc(dark), 1)
    ramp.color_ramp.elements[1].color = (*hexc(light), 1)
    link(fibre, ramp.inputs["Fac"])
    dim = _n(nt, "ShaderNodeMapRange")
    dim.inputs["From Min"].default_value, dim.inputs["From Max"].default_value = .3, .7
    dim.inputs["To Min"].default_value, dim.inputs["To Max"].default_value = .62, 1.12
    link(tone, dim.inputs["Value"])
    mul = _n(nt, "ShaderNodeVectorMath", operation="SCALE")
    link(ramp.outputs["Color"], mul.inputs[0])
    link(dim.outputs["Result"], mul.inputs["Scale"])
    link(mul.outputs["Vector"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    bv = _n(nt, "ShaderNodeBevel")
    bv.inputs["Radius"].default_value = .003
    bp = _n(nt, "ShaderNodeBump")
    bp.inputs["Strength"].default_value = .5
    bp.inputs["Distance"].default_value = .003
    link(fibre, bp.inputs["Height"])
    link(bv.outputs["Normal"], bp.inputs["Normal"])
    link(bp.outputs["Normal"], b.inputs["Normal"])
    MATS[name] = m
    return m


def cardboard(name="cardboard", color="#8a7150"):
    if name in MATS:
        return MATS[name]
    m, nt, b = _mat(name)
    tc = _n(nt, "ShaderNodeTexCoord")
    mp = _n(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1, 120, 1)
    nz = _n(nt, "ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 8.
    nz.inputs["Detail"].default_value = 8
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    ramp = _n(nt, "ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*[c * .72 for c in hexc(color)], 1)
    ramp.color_ramp.elements[1].color = (*hexc(color), 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = .88
    bp = _n(nt, "ShaderNodeBump")
    bp.inputs["Strength"].default_value = .25
    bp.inputs["Distance"].default_value = .001
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    MATS[name] = m
    return m


def cloth(name, color, rough=.95):
    return surface(name, color, rough, 0., .35, 900., 0.)


def build_materials():
    s = surface
    s("steel", "#74787c", .38, 1., .05, 400., dents=.05)
    s("dark_steel", "#32353a", .42, 1., .06, 400., 0.15, "#3b2a1c", dents=.05)
    s("chrome", "#9a9da1", .2, 1., .02, 400.)
    s("alu", "#868a8e", .3, 1., .04, 500., dents=.05)
    s("brass", "#b08838", .32, 1., .03, 400.)
    s("tape", "#a8956c", .5, 0., .02, 600.)
    s("rust", "#6b3a1e", .8, .4, .25, 40., 0., "#2a1308")
    s("black", "#0e0f11", .45, 0., .05, 500.)
    s("rubber", "#101010", .85, 0., .12, 300.)
    s("plastic_white", "#d6d2c4", .4, 0., .04, 500., .15, "#8a7a52")
    s("plastic_beige", "#a89c82", .42, 0., .05, 500., .2, "#7a6a48")
    s("plastic_gray", "#6d7276", .45, 0., .05, 500.)
    s("plastic_red", "#7e2c24", .38, 0., .04, 500.)
    s("plastic_blue", "#354b63", .4, 0., .04, 500.)
    s("plastic_yellow", "#b8962a", .42, 0., .04, 500., .1)
    s("paint_green", "#4a5f50", .5, 0., .1, 400., .35, dents=.10, chips=1.)
    s("paint_olive", "#585b42", .55, 0., .1, 400., .4, dents=.10, chips=1.)
    s("paint_blue", "#46566a", .5, 0., .1, 400., .35, dents=.10, chips=1.)
    s("paint_red", "#74302a", .5, 0., .1, 400., .4, dents=.10, chips=1.)
    s("paint_gray", "#73777a", .55, 0., .1, 400., .4, dents=.10, chips=1.)
    s("paint_cream", "#a39a80", .55, 0., .1, 400., .35, dents=.10, chips=1.)
    s("paint_black", "#17181a", .5, 0., .1, 400., .2, dents=.10, chips=1.)
    s("paint_yellow", "#a88a34", .5, 0., .1, 400., .35, dents=.10, chips=1.)
    s("drum_blue", "#3d5064", .5, 0., .1, 400., .5, dents=.35, chips=1.4)
    s("drum_green", "#44574a", .5, 0., .1, 400., .5, dents=.35, chips=1.4)
    s("drum_red", "#712c24", .5, 0., .1, 400., .5, dents=.35, chips=1.4)
    s("drum_gray", "#62666a", .5, 0., .1, 400., .55, dents=.35, chips=1.4)
    s("enamel_white", "#dedcd2", .25, 0., .03, 500., .2, "#7a5a2c", coat=.3)
    s("paper", "#d9d3bf", .75, 0., .05, 600., .1, "#9a8a60")
    s("leather", "#3d2a1c", .6, 0., .2, 700.)
    wood("wood_pine", "#94764e", "#5f4528")
    wood("wood_dark", "#64452c", "#352316")
    wood("wood_paint", "#8a7a5a", "#6a5a40", rough=.8)
    wood("plywood", "#a58a62", "#836845", 2.)
    cardboard()
    cardboard("cardboard_dark", "#6f5a3e")
    cloth("fabric_green", "#4a5a46")
    cloth("fabric_gray", "#585b5e")
    cloth("fabric_work", "#4d5f6e")
    cloth("fabric_blue", "#3a4d66")
    cloth("wool_blue", "#2b3c60")
    cloth("knit_cream", "#b39d6e")
    s("zinc", "#767d80", .5, .55, .08, 300., .12, "#4c4a44", dents=.12)
    s("rubber_olive", "#474a36", .5, 0., .05, 200.)
    s("lcd", "#55614c", .35, 0., .01, 300.)
    s("dial", "#93805a", .5, 0., .02, 300.)
    s("ink", "#1c1b19", .8, 0., .02, 300.)
    s("stencil", "#c8c4b4", .8, 0., .04, 300.)
    glass()
    emission("lamp_white", "#fff6e0", 10.)
    emission("lamp_warm", "#ffc878", 8.)
    emission("lamp_red", "#ff2a14", 10.)
    emission("lamp_green", "#38ff6a", 6.)
    emission("screen", "#7ac8b0", 2.)


def M(name):
    return MATS[name]


# ------------------------------------------------------------------ модель = коллекция + корень
def begin(name):
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    root = bpy.data.objects.new(name, None)
    coll.objects.link(root)
    CUR["coll"], CUR["root"] = coll, root
    return root


def _grain(me):
    """Атрибут grain: координаты детали с осью X вдоль самой длинной стороны и своим сдвигом.
    По нему дерево рисует волокна вдоль доски, и доски не похожи одна на другую."""
    CUR["n"] = CUR.get("n", 0) + 1
    rnd = random.Random(CUR["n"])
    off = [rnd.uniform(-40, 40) for _ in range(3)]
    size = [max(v.co[i] for v in me.vertices) - min(v.co[i] for v in me.vertices) for i in range(3)]
    order = sorted(range(3), key=lambda i: -size[i])
    at = me.attributes.new("grain", "FLOAT_VECTOR", "POINT")
    for v in me.vertices:
        at.data[v.index].vector = [v.co[order[i]] + off[i] for i in range(3)]


def _add(name, bm, loc, rot, mat, bev=0., segs=2, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    _grain(me)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = Euler(rot)
    CUR["coll"].objects.link(ob)
    ob.parent = CUR["root"]
    if mat:
        me.materials.append(MATS[mat])
    if bev:
        m = ob.modifiers.new("bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bev, segs, "ANGLE"
        m.angle_limit = math.radians(40)
    return ob


def box(size, loc, mat, bev=.004, segs=2, rot=(0, 0, 0), name="box"):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    return _add(name, bm, loc, rot, mat, bev, segs)


def cyl(r, h, loc, mat, verts=32, rot=(0, 0, 0), bev=0., name="cyl", r2=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts, radius1=r,
                          radius2=r if r2 is None else r2, depth=h)
    return _add(name, bm, loc, rot, mat, bev, 2)


def sphere(r, loc, mat, scale=(1, 1, 1), seg=24, name="sphere"):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(8, seg // 2), radius=r)
    bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts)
    return _add(name, bm, loc, (0, 0, 0), mat)


def pipe(r, h, wall, loc, mat, verts=32, rot=(0, 0, 0), name="pipe", r2=None):
    """Труба/кольцо без днищ: толщина стенки wall идёт внутрь. r2 — верхний радиус (конус)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=verts, radius1=r, radius2=r if r2 is None else r2, depth=h)
    ob = _add(name, bm, loc, rot, mat, 0., 2)
    s = ob.modifiers.new("wall", "SOLIDIFY")
    s.thickness, s.offset = wall, -1
    return ob


def torus(R, r, loc, mat, rot=(0, 0, 0), seg=40, minor=8, name="torus"):
    bm = bmesh.new()
    verts = []
    for i in range(seg):
        a = math.tau * i / seg
        ring = []
        for j in range(minor):
            b = math.tau * j / minor
            ring.append(bm.verts.new(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b))))
        verts.append(ring)
    for i in range(seg):
        for j in range(minor):
            bm.faces.new((verts[i][j], verts[(i + 1) % seg][j], verts[(i + 1) % seg][(j + 1) % minor], verts[i][(j + 1) % minor]))
    return _add(name, bm, loc, rot, mat)


def plane(w, h, loc, mat, rot=(0, 0, 0), name="plane"):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=.5)
    bmesh.ops.scale(bm, vec=Vector((w, h, 1)), verts=bm.verts)
    return _add(name, bm, loc, rot, mat)


def _align(p1, p2):
    d = Vector(p2) - Vector(p1)
    return d.length, (Vector(p1) + Vector(p2)) / 2, d.to_track_quat("Z", "Y").to_euler()


def bar(p1, p2, r, mat, verts=12, name="bar"):
    """Круглый пруток/труба между двумя точками."""
    L, mid, rot = _align(p1, p2)
    return cyl(r, L, mid, mat, verts, tuple(rot), name=name)


def rbar(p1, p2, w, h, mat, bev=.002, name="rbar"):
    """Прямоугольный брус между двумя точками: w — по X локальной оси, h — по Y."""
    L, mid, rot = _align(p1, p2)
    return box((w, h, L), mid, mat, bev, 1, tuple(rot), name)


def wire(points, r, mat, closed=False, name="wire", res=2):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for p, c in zip(sp.points, points):
        p.co = (*c, 1)
    sp.use_cyclic_u = closed
    cu.bevel_depth, cu.resolution_u = r, res
    cu.bevel_resolution = 3
    ob = bpy.data.objects.new(name, cu)
    CUR["coll"].objects.link(ob)
    ob.parent = CUR["root"]
    cu.materials.append(MATS[mat])
    return ob


def arc(center, radius, a0, a1, plane_="xz", n=14, ry=None):
    """Точки дуги в плоскости xz/yz/xy от угла a0 до a1 (градусы)."""
    pts = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        u, v = radius * math.cos(a), (ry or radius) * math.sin(a)
        x, y, z = center
        pts.append({"xz": (x + u, y, z + v), "yz": (x, y + u, z + v), "xy": (x + u, y + v, z)}[plane_])
    return pts


def mirror_x(ob_fn):
    """Вызывает функцию для -1 и +1 (симметричные детали)."""
    for s in (-1, 1):
        ob_fn(s)


def polygon(points, loc, mat, rot=(0, 0, 0), name="polygon"):
    """Плоский многоугольник из точек (x, y) в своей плоскости (например, знак опасности)."""
    bm = bmesh.new()
    verts = [bm.verts.new((x, y, 0)) for x, y in points]
    bm.faces.new(verts)
    return _add(name, bm, loc, rot, mat)


def label(w, h, loc, color, rot=(0, 0, 0), name="label"):
    """Цветная наклейка/табличка без текстуры."""
    key = "lab_" + color
    if key not in MATS:
        surface(key, color, .6, 0., .02, 600.)
    return plane(w, h, loc, key, rot, name)


def lathe(profile, loc, mat, seg=36, name="lathe"):
    """Тело вращения вокруг Z: profile — точки (радиус, высота) снаружи снизу вверх."""
    bm = bmesh.new()
    rings = []
    for rad, z in profile:
        if rad < 1e-5:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((rad * math.cos(2 * math.pi * i / seg), rad * math.sin(2 * math.pi * i / seg), z))
                          for i in range(seg)])
    for lo, hi in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            if len(lo) == 1 and len(hi) == 1:
                continue
            if len(lo) == 1:
                bm.faces.new((lo[0], hi[j], hi[i]))
            elif len(hi) == 1:
                bm.faces.new((lo[i], lo[j], hi[0]))
            else:
                bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    return _add(name, bm, loc, (0, 0, 0), mat)


def wrap(rad, width, top, z, mat, lift=.0015, cols=14, name="decal"):
    """Наклейка на цилиндре радиуса rad со стороны −Y: top(t) — высота над z при t от −1 до 1."""
    bm = bmesh.new()
    low, high = [], []
    for i in range(cols + 1):
        t = -1 + 2 * i / cols
        a = t * width / 2 / rad
        x, y = (rad + lift) * math.sin(a), -(rad + lift) * math.cos(a)
        low.append(bm.verts.new((x, y, z)))
        high.append(bm.verts.new((x, y, z + max(1e-4, top(t)))))
    for i in range(cols):
        bm.faces.new((low[i], low[i + 1], high[i + 1], high[i]))
    return _add(name, bm, (0, 0, 0), (0, 0, 0), mat)


def text(body, size, loc, mat, rot=(math.radians(90), 0, 0), name="text"):
    """Надпись по центру точки loc; по умолчанию смотрит в −Y."""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.size, cu.resolution_u = body, size, 2
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    ob = bpy.data.objects.new(name, cu)
    ob.location, ob.rotation_euler = loc, Euler(rot)
    CUR["coll"].objects.link(ob)
    ob.parent = CUR["root"]
    cu.materials.append(MATS[mat])
    return ob


def danger(w, loc, name="danger"):
    """Знак «осторожно, напряжение»: чёрная кайма, жёлтое поле, молния. Смотрит в −Y."""
    x, y, z = loc
    up = (math.radians(90), 0, 0)
    for k_, (scale, mat) in enumerate(((1., "ink"), (.8, "plastic_yellow"))):
        q = w * scale / 2
        polygon([(-q, -q * .75), (q, -q * .75), (0, q)], (x, y - .001 * k_, z), mat, up, name)
    q = w * .2
    polygon([(q * .25, q), (-q * .55, -q * .12), (-q * .05, -q * .12), (-q * .3, -q * 1.1), (q * .55, q * .16), (q * .05, q * .16)],
            (x, y - .002, z), "ink", up, name)


def loft(rings, mat, name="loft", caps=True):
    """Оболочка по замкнутым сечениям с одинаковым числом точек (снизу вверх, обход против часовой)."""
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(vs[0])
    for lo, hi in zip(vs, vs[1:]):
        for i in range(n):
            bm.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i]))
    if caps:
        bm.faces.new(vs[0][::-1])
        bm.faces.new(vs[-1])
    return _add(name, bm, (0, 0, 0), (0, 0, 0), mat)
