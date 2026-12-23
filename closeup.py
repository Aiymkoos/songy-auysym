"""Задания крупным планом: камера «наезжает» на предмет, игрок работает мышью.

Когда на шаге сюжета есть поле "closeup", осмотр точки открывает отдельную
маленькую 3D-сцену: детальная модель предмета (собирается кодом из фасок,
тел вращения, торов и трубок), фототекстуры, лампа с настоящими тенями,
туман и та же финальная обработка кадра, что и в здании. Курсор свободен:
наведение подсвечивает деталь, ЛКМ — взять/нажать/потянуть, колесо —
приблизить (лупа). Сами задания описаны в closeup_tasks.py.

Сцена висит под render далеко внизу (z = -80), у неё свой шейдер
(автоматический генератор Panda3D) и свои источники света.
"""
import math

from direct.showbase.DirectObject import DirectObject
from panda3d.core import (
    AmbientLight, BitMask32, CollisionHandlerQueue, CollisionNode, CollisionRay, CollisionTraverser,
    Fog, Geom, GeomNode, GeomTriangles, GeomVertexArrayFormat, GeomVertexData, GeomVertexFormat,
    GeomVertexRewriter, GeomVertexWriter, LColorf, Material, NodePath, PerlinNoise2, PNMBrush,
    PNMImage, PNMPainter, Point2, Point3, PointLight, SamplerState, Spotlight, TextNode, Texture,
    TextureStage, TransparencyAttrib, Vec3, Vec4,
)

import i18n
from night import ROOT

PICK = BitMask32.bit(6)
ORIGIN = Point3(0, 0, -80)
FONT_COLOR = (.06, .055, .05, 1)


def filename(path):
    from panda3d.core import Filename
    return Filename.fromOsSpecific(str(path))


# --- тексты заданий: (қазақша, русский) -------------------------------------------------
TEXT = {}


def say(table):
    TEXT.update(table)


def t(key, **values):
    pair = TEXT.get(key, (key, key))
    text = pair[0] if i18n.current == "kk" else pair[1]
    return text.format(**values) if values else text


say({
    "controls": ("ТЫШҚАН — ұстау, бұрау, тарту     ДӨҢГЕЛЕК — жақындату     ESC — шегіну",
                 "МЫШЬ — взять, повернуть, потянуть     КОЛЕСО — приблизить     ESC — отойти"),
    "done": ("Тексерілді", "Проверено"),
    "found": ("Байқалғаны", "Замечено"),
})


# --- построение геометрии -----------------------------------------------------------------
class Mesh:
    """Треугольники с нормалями, цветом вершин и UV; ориентация граней исправляется сама."""

    def __init__(self, uv=4.0):
        self.rows = []
        self.idx = []
        self.uv = uv

    def v(self, p, n, c, uv=None):
        p, n = Vec3(*p), Vec3(*n)
        if n.length() > 0:
            n.normalize()
        if uv is None:
            axis = max(range(3), key=lambda i: abs(n[i]))
            a, b = ((1, 2), (0, 2), (0, 1))[axis]
            uv = (p[a] * self.uv, p[b] * self.uv)
        self.rows.append((p, n, c, uv))
        return len(self.rows) - 1

    def tri(self, a, b, c):
        pa, pb, pc = self.rows[a][0], self.rows[b][0], self.rows[c][0]
        geometric = (pb - pa).cross(pc - pa)
        if geometric.lengthSquared() < 1e-14:
            return
        if geometric.dot(self.rows[a][1] + self.rows[b][1] + self.rows[c][1]) < 0:
            b, c = c, b
        self.idx += (a, b, c)

    def poly(self, pts, normals, col):
        ids = [self.v(p, n, col) for p, n in zip(pts, normals)]
        for i in range(1, len(ids) - 1):
            self.tri(ids[0], ids[i], ids[i + 1])

    def node(self, name="mesh"):
        # Касательные для карт нормалей: из UV каждого треугольника, усреднённые по вершинам.
        tangents = [Vec3(0) for _ in self.rows]
        binormals = [Vec3(0) for _ in self.rows]
        for i in range(0, len(self.idx), 3):
            a, b, c = self.idx[i:i + 3]
            (p0, _, _, t0), (p1, _, _, t1), (p2, _, _, t2) = self.rows[a], self.rows[b], self.rows[c]
            e1, e2 = p1 - p0, p2 - p0
            du1, dv1 = t1[0] - t0[0], t1[1] - t0[1]
            du2, dv2 = t2[0] - t0[0], t2[1] - t0[1]
            det = du1 * dv2 - du2 * dv1
            if abs(det) < 1e-12:
                continue
            r = 1.0 / det
            tan = (e1 * dv2 - e2 * dv1) * r
            bit = (e2 * du1 - e1 * du2) * r
            for k in (a, b, c):
                tangents[k] += tan
                binormals[k] += bit
        data = GeomVertexData(name, mesh_format(), Geom.UHStatic)
        data.setNumRows(len(self.rows))
        writers = [GeomVertexWriter(data, column) for column in
                   ("vertex", "normal", "color", "texcoord", "tangent", "binormal")]
        for k, (p, n, c, uv) in enumerate(self.rows):
            tan = tangents[k] - n * n.dot(tangents[k])
            if tan.lengthSquared() < 1e-12:
                tan = n.cross(Vec3(0, 0, 1)) if abs(n.z) < .9 else n.cross(Vec3(1, 0, 0))
            tan.normalize()
            bit = n.cross(tan)
            if bit.dot(binormals[k]) < 0:
                bit = -bit
            writers[0].addData3(p)
            writers[1].addData3(n)
            writers[2].addData4(*c)
            writers[3].addData2(*uv)
            writers[4].addData3(tan)
            writers[5].addData3(bit)
        prim = GeomTriangles(Geom.UHStatic)
        for i in range(0, len(self.idx), 3):
            prim.addVertices(*self.idx[i:i + 3])
        geom = Geom(data)
        geom.addPrimitive(prim)
        node = GeomNode(name)
        node.addGeom(geom)
        return NodePath(node)


_FORMAT = []


def mesh_format():
    if not _FORMAT:
        array = GeomVertexArrayFormat()
        array.addColumn("vertex", 3, Geom.NT_float32, Geom.C_point)
        array.addColumn("normal", 3, Geom.NT_float32, Geom.C_normal)
        array.addColumn("color", 4, Geom.NT_float32, Geom.C_color)
        array.addColumn("texcoord", 2, Geom.NT_float32, Geom.C_texcoord)
        array.addColumn("tangent", 3, Geom.NT_float32, Geom.C_vector)
        array.addColumn("binormal", 3, Geom.NT_float32, Geom.C_vector)
        _FORMAT.append(GeomVertexFormat.registerFormat(GeomVertexFormat(array)))
    return _FORMAT[0]


def rgba(col):
    return tuple(col) + (1,) if len(col) == 3 else tuple(col)


def box(m, center, size, col, bevel=0.0):
    """Параллелепипед с фаской: на скруглённых рёбрах ловится блик — предмет выглядит «настоящим»."""
    col = rgba(col)
    h = [s / 2 for s in size]
    b = min(bevel, min(h) * .45)
    c = Vec3(*center)

    def P(axis, signs):
        return c + Vec3(*[signs[i] * (h[i] if i == axis else h[i] - b) for i in range(3)])

    def N(axis, sign):
        n = [0, 0, 0]
        n[axis] = sign
        return n
    corners = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    for axis in range(3):
        for sign in (-1, 1):
            pts = [P(axis, s) for s in corners if s[axis] == sign]
            pts = [pts[0], pts[1], pts[3], pts[2]]
            m.poly(pts, [N(axis, sign)] * 4, col)
    if b <= 0:
        return
    for a in range(3):
        for e in range(a + 1, 3):
            third = 3 - a - e
            for sa in (-1, 1):
                for se in (-1, 1):
                    def s(t3, first):
                        signs = [0, 0, 0]
                        signs[a], signs[e], signs[third] = sa, se, t3
                        return P(first, signs)
                    pts = [s(-1, a), s(1, a), s(1, e), s(-1, e)]
                    ns = [N(a, sa), N(a, sa), N(e, se), N(e, se)]
                    m.poly(pts, ns, col)
    for s in corners:
        m.poly([P(0, s), P(1, s), P(2, s)], [N(0, s[0]), N(1, s[1]), N(2, s[2])], col)


def _orient(local, axis):
    x, y, z = local
    if axis == "x":
        return Vec3(z, x, y)
    if axis == "y":
        return Vec3(x, z, y)
    return Vec3(x, y, z)


def lathe(m, profile, col, center=(0, 0, 0), axis="z", seg=28, scale=(1, 1), smooth=False):
    """Тело вращения по профилю [(радиус, высота), ...]: ручки, болты, шкалы, пломбы."""
    col = rgba(col)
    c = Vec3(*center)
    sx, sy = scale
    for k in range(len(profile) - 1):
        (r0, z0), (r1, z1) = profile[k], profile[k + 1]
        dr, dz = r1 - r0, z1 - z0
        length = math.hypot(dr, dz) or 1
        nr, nz = dz / length, -dr / length
        for i in range(seg):
            ids = []
            for j, (r, z) in ((i, (r0, z0)), (i + 1, (r0, z0)), (i + 1, (r1, z1)), (i, (r1, z1))):
                a = 2 * math.pi * j / seg
                ca, sa = math.cos(a), math.sin(a)
                p = c + _orient((r * ca * sx, r * sa * sy, z), axis)
                n = _orient((nr * ca / sx, nr * sa / sy, nz), axis)
                flat = abs(nz) > .7          # торцы — плоская развёртка, без «воронки»
                ids.append(m.v(p, n, col, None if flat else (j / seg * 2 * math.pi * max(r, .01) * m.uv, z * m.uv)))
            m.tri(ids[0], ids[1], ids[2])
            m.tri(ids[0], ids[2], ids[3])


def cylinder(m, r, h, col, center=(0, 0, 0), axis="z", seg=24, bevel=0.0):
    b = min(bevel, r * .4, h * .4)
    if b:
        prof = [(0, 0), (r - b, 0), (r, b), (r, h - b), (r - b, h), (0, h)]
    else:
        prof = [(0, 0), (r, 0), (r, h), (0, h)]
    lathe(m, prof, col, center, axis, seg)


def torus(m, R, r, col, center=(0, 0, 0), axis="z", seg=40, sides=12, arc=2 * math.pi):
    col = rgba(col)
    c = Vec3(*center)
    for i in range(seg):
        for j in range(sides):
            ids = []
            for a_i, b_j in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                a = arc * a_i / seg
                b = 2 * math.pi * b_j / sides
                ring = Vec3(math.cos(a), math.sin(a), 0)
                n = ring * math.cos(b) + Vec3(0, 0, math.sin(b))
                p = ring * R + n * r
                ids.append(m.v(c + _orient(p, axis), _orient(n, axis), col, (a * R * m.uv, b * r * m.uv)))
            m.tri(ids[0], ids[1], ids[2])
            m.tri(ids[0], ids[2], ids[3])


def tube(m, pts, r, col, sides=8):
    """Трубка вдоль ломаной: провода, кабели, проволока пломбы."""
    col = rgba(col)
    pts = [Vec3(*p) for p in pts]
    rings = []
    for i, p in enumerate(pts):
        a = pts[max(0, i - 1)]
        b = pts[min(len(pts) - 1, i + 1)]
        tangent = b - a
        tangent.normalize()
        ref = Vec3(0, 0, 1) if abs(tangent.z) < .9 else Vec3(1, 0, 0)
        u = tangent.cross(ref)
        u.normalize()
        w = tangent.cross(u)
        rings.append([(p + (u * math.cos(2 * math.pi * k / sides) + w * math.sin(2 * math.pi * k / sides)) * r,
                       u * math.cos(2 * math.pi * k / sides) + w * math.sin(2 * math.pi * k / sides))
                      for k in range(sides + 1)])
    for i in range(len(rings) - 1):
        for k in range(sides):
            ids = [m.v(rings[i + di][k + dk][0], rings[i + di][k + dk][1], col, ((i + di) * .05 * m.uv, (k + dk) / sides))
                   for di, dk in ((0, 0), (1, 0), (1, 1), (0, 1))]
            m.tri(ids[0], ids[1], ids[2])
            m.tri(ids[0], ids[2], ids[3])
    return rings


def bezier(a, b, sag=.1, n=18):
    """Провисающая кривая между двумя точками."""
    a, b = Vec3(*a), Vec3(*b)
    mid = (a + b) * .5 - Vec3(0, 0, sag)
    return [a * (1 - s) ** 2 + mid * 2 * s * (1 - s) + b * s * s for s in (i / n for i in range(n + 1))]


# --- материалы ----------------------------------------------------------------------------
class Materials:
    """Фототекстуры (цвет + нормали) и блеск. Цвет вершины окрашивает текстуру."""

    SPEC = {   # текстура, блик, жёсткость блика, обесцветить
        "metal": ("mat:painted_metal", .35, 28, True),
        "steel": ("mat:painted_metal", .85, 70, True),
        "brass": ("mat:painted_metal", .9, 55, True),
        "lead": ("mat:rust", .45, 22, True),
        "rust": ("mat:rust", .12, 10, False),
        "concrete": ("mat:wall", .04, 6, True),
        "floor": ("mat:floor", .1, 10, True),
        "wood": ("mat:crate_wood", .1, 10, True),
        "card": ("paper", .03, 4, False),
        "paper": ("paper", .03, 4, False),
        "plastic": (None, .45, 36, False),
        "rubber": (None, .06, 5, False),
        "glass": (None, 1.0, 96, False),
        "flat": (None, 0, 1, False),
    }

    def __init__(self, app):
        self.app = app
        self.cache = {}

    def texture(self, path, gray=False):
        key = (str(path), gray)
        if key not in self.cache:
            image = PNMImage()
            if not image.read(filename(path)):
                self.cache[key] = None
                return None
            if gray:
                image.makeGrayscale()
                image.makeRgb()
            tex = Texture(path.stem)
            tex.load(image)
            tex.setWrapU(Texture.WMRepeat)
            tex.setWrapV(Texture.WMRepeat)
            tex.setMinfilter(SamplerState.FT_linear_mipmap_linear)
            tex.setAnisotropicDegree(4)
            self.cache[key] = tex
        return self.cache[key]

    def paper(self):
        if "paper" not in self.cache:
            image = PNMImage(256, 256, 3)
            noise = PerlinNoise2(18, 18, 256, 7)
            fine = PerlinNoise2(3, 3, 256, 11)
            for y in range(256):
                for x in range(256):
                    v = .9 + .035 * noise.noise(x, y) + .02 * fine.noise(x, y)
                    image.setXel(x, y, v, v * .985, v * .93)
            tex = Texture("paper")
            tex.load(image)
            tex.setWrapU(Texture.WMRepeat)
            tex.setWrapV(Texture.WMRepeat)
            tex.setMinfilter(SamplerState.FT_linear_mipmap_linear)
            self.cache["paper"] = tex
        return self.cache["paper"]

    def apply(self, node, kind):
        source, spec, shine, gray = self.SPEC.get(kind, self.SPEC["metal"])
        diffuse = normal = None
        if source == "paper":
            diffuse = self.paper()
        elif source and source.startswith("mat:"):
            folder = ROOT / "assets/materials" / source[4:]
            diffuse = self.texture(folder / "diff.jpg", gray)
            normal = self.texture(folder / "nr.png")
        elif source and source.startswith("model:"):
            name = source[6:]
            folder = ROOT / "assets/models" / name / "textures"
            diffuse = self.texture(folder / f"{name}_diff_1k.jpg", gray)
            normal = self.texture(folder / f"{name}_nor_gl_1k.jpg")
        if diffuse:
            node.setTexture(TextureStage.getDefault(), diffuse, 1)
        else:
            node.setTextureOff(TextureStage.getDefault(), 1)
        if normal:
            stage = TextureStage("normal")
            stage.setMode(TextureStage.MNormal)
            node.setTexture(stage, normal, 1)
        mat = Material(kind)          # без diffuse/ambient: цвет берётся из вершин
        mat.setSpecular((spec, spec, spec, 1))
        mat.setShininess(shine)
        node.setMaterial(mat, 1)
        if kind == "glass":
            node.setTag("glass", "1")
            node.setTransparency(TransparencyAttrib.MAlpha)
            node.setDepthWrite(False)
            node.setBin("transparent", 10)


def lit_text(node):
    """У букв TextNode нет нормалей: добавляем их (буквы смотрят на −y), чтобы надписи освещались."""
    for geom_np in node.findAllMatches("**/+GeomNode"):
        geom_node = geom_np.node()
        for g in range(geom_node.getNumGeoms()):
            geom = geom_node.modifyGeom(g)
            data = geom.modifyVertexData()
            if data.hasColumn("normal"):
                continue
            fmt = GeomVertexFormat(data.getFormat())
            array = GeomVertexArrayFormat()
            array.addColumn("normal", 3, Geom.NT_float32, Geom.C_normal)
            fmt.addArray(array)
            data = GeomVertexData(data.convertTo(GeomVertexFormat.registerFormat(fmt)))
            writer = GeomVertexWriter(data, "normal")
            for _ in range(data.getNumRows()):
                writer.setData3(0, -1, 0)
            geom.setVertexData(data)


# --- сцена крупного плана ---------------------------------------------------------------------
class Stage:
    """Одно задание. Подклассы строят модель и отвечают на мышь."""

    title = goal = ""
    cam = ((0, -.8, .1), (0, 0, 0))        # позиция камеры и точка взгляда (локально)
    key_light = ((.5, -.6, .9), (1.0, .86, .68), 2.2)    # позиция, цвет, яркость
    fill = (.09, .12, .14)
    fov = 38
    zoom = (1.0, .45)                      # нормальная дальность и самый близкий наезд
    reach = 1.45                           # общий отъезд камеры от точки cam

    def __init__(self, cu, step, **kw):
        self.cu = cu
        self.app = cu.app
        self.step = step
        self.kw = kw
        self.facts = []
        self.finished = False

    # Помощники для подклассов.
    def part(self, parent, kind, build, uv=6.0, name="part", pos=(0, 0, 0)):
        mesh = Mesh(uv)
        build(mesh)
        node = mesh.node(name)
        node.reparentTo(parent)
        node.setPos(*pos)
        self.cu.materials.apply(node, kind)
        return node

    def label(self, parent, text, pos, size, col=FONT_COLOR, h=0, r=0, p=0, font="mono", align=TextNode.ACenter,
              wrap=None):
        if font == "hand" and any(ch in text for ch in "ӘәҒғҚқҢңӨөҰұҮүҺһІі"):
            font = "regular"          # в рукописном шрифте нет казахских букв
        node = TextNode("label")
        node.setFont({"mono": self.app.font_m, "bold": self.app.font_b, "hand": getattr(self.app, "font_hand", None)
                      or self.app.font}.get(font, self.app.font))
        node.setText(text)
        node.setAlign(align)
        node.setTextColor(*col)
        if wrap:
            node.setWordwrap(wrap)
        path = parent.attachNewNode(node.generate())
        lit_text(path)
        path.setScale(size)
        path.setPos(*pos)
        path.setHpr(h, p, r)
        path.flattenStrong()
        path.setTag("text", "1")
        path.setDepthOffset(2)
        self.cu.materials.apply(path, "flat")
        path.setTextureOff(TextureStage.getDefault(), 0)
        return path

    def lamp(self, pos, col, attenuation=(1, 0, 25)):
        """Дополнительный точечный свет сцены (лампочка, искра, индикатор)."""
        light = PointLight("lamp")
        light.setColor(Vec4(*col, 1))
        light.setAttenuation(attenuation)
        node = self.cu.root.attachNewNode(light)
        node.setPos(*pos)
        self.cu.root.setLight(node)
        self.cu.lights.append(node)
        return node

    def glow(self, node, col):
        """Светящаяся деталь (лампа, шкала): не освещается, а светит сама."""
        node.setLightOff(2)
        if node.find("**/+TextNode").isEmpty() and not node.getTag("text"):
            node.setTextureOff(2)
        node.setColorScale(*col, 1)
        return node

    def item(self, node, name):
        node.setTag("cu", name)
        return node

    def fact(self, key, text):
        """Отметить находку (один раз). Возвращает True, если она новая."""
        for f in self.facts:
            if f[0] == key:
                if f[2]:
                    return False
                f[1], f[2] = text, True
                self.cu.refresh()
                self.app.audio.play("contact", .45)
                return True
        return False

    def need(self, key, text):
        self.facts.append([key, text, False])

    def all_found(self):
        return all(f[2] for f in self.facts)

    def say(self, text, seconds=2.6):
        self.cu.message(text, seconds)

    # Обработчики (переопределяются).
    def build(self, root):
        pass

    def hover(self, name):
        return None

    def press(self, name, hit):
        """Нажатие ЛКМ: короткое — click(), удержание и движение — grab()/drag()/let_go()."""
        self._press = (name, hit, self.app.elapsed, self.cu.mouse_pos())
        self.grab(name, hit)

    def release(self):
        press = getattr(self, "_press", None)
        self._press = None
        if press is None:
            return
        name, hit, when, at = press
        now = self.cu.mouse_pos()
        moved = (now - at).length() if (now is not None and at is not None) else 0
        self.let_go(name)
        if self.app.elapsed - when < .3 and moved < .03:
            self.click(name, hit)

    def grab(self, name, hit):
        pass

    def let_go(self, name):
        pass

    def click(self, name, hit):
        pass

    def drag(self, mouse, delta):
        pass

    def stop(self):
        pass

    def tick(self, dt):
        pass

    def solve(self):
        for f in self.facts:
            f[2] = True


class Hand:
    """Рука героини: следует за курсором, чтобы было видно, чем она делает задание.

    Локальная система: +Y — куда указывает палец, рука тянется назад (−Y) к нижнему правому краю кадра.
    Указательный палец вытянут, остальные согнуты; рукав тёмно-синий, как форма охраны.
    """
    SKIN = (.70, .54, .45)
    SLEEVE = (.07, .09, .15)

    def __init__(self, closeup):
        self.cu = closeup
        self.pos = None
        self.rig = None

    def build(self, root):
        m = Mesh(3.0)
        skin, sleeve = self.SKIN, self.SLEEVE
        tube(m, [(0, -.07, -.002), (0, -.035, 0), (0, .0, -.002)], .0088, skin, 8)           # указательный
        for x, r in ((.02, .0088), (.039, .0084), (.056, .0072)):
            tube(m, [(x, -.074, 0), (x, -.046, -.005), (x, -.036, -.019), (x, -.05, -.027)], r, skin, 8)
        tube(m, [(-.032, -.1, -.006), (-.047, -.078, -.012), (-.034, -.056, -.017)], .0095, skin, 8)  # большой
        box(m, (.014, -.108, -.003), (.088, .074, .026), skin, .009)                      # ладонь
        tube(m, [(.014, -.14, -.002), (.014, -.19, -.003)], .027, skin, 10)                # запястье
        tube(m, [(.014, -.18, -.003), (.014, -.205, -.004)], .0375, (.55, .58, .62), 12)   # манжета рубашки
        tube(m, [(.014, -.2, -.004), (.02, -.42, .02), (.03, -.8, .06)], .041, sleeve, 12) # рукав
        node = m.node("hand")
        node.reparentTo(root)
        self.cu.materials.apply(node, "rubber")
        node.setCollideMask(BitMask32.allOff())
        node.setTag("hand", "1")
        self.node = node
        self.rig = self.cu.app.camera.attachNewNode("hand rig")

    def tick(self, dt, target):
        """target — точка касания в координатах сцены или None."""
        if self.rig is None:
            return
        camera = self.cu.app.camera
        if target is None:
            at = self.cu.mouse_pos()
            if at is None:
                self.node.hide()
                return
            far = Point3()
            self.cu.app.camLens.extrude(at, Point3(), far)
            ahead = max(.25, self.cu.cam_pos.length() * .4)
            local = far * (ahead / max(.01, far.length()))
        else:
            local = camera.getRelativePoint(self.cu.root, Point3(*target))
        # Палец касается поверхности, а не вдавлен в неё; при нажатии идёт чуть ближе.
        v = Vec3(local)
        v.normalize()
        local = local - v * (.004 if self.cu.held else .016)
        self.pos = Point3(local) if self.pos is None else self.pos + (local - self.pos) * min(1.0, dt * 14)
        self.node.show()
        self.rig.setPos(self.pos)
        sway = math.sin(self.cu.app.elapsed * 1.7) * 1.2
        self.rig.setHpr(34 + sway, 30, 0)
        self.rig.setScale(.72)
        self.node.setTransform(self.cu.root, self.rig.getTransform(self.cu.root))

    def remove(self):
        if self.rig is not None:
            self.rig.removeNode()
            self.rig = None


class Closeup(DirectObject):
    def __init__(self, app):
        DirectObject.__init__(self)
        self.app = app
        self.materials = Materials(app)
        self.stage = None
        self.root = None
        self.lights = []
        self.hand = None
        self.ray_np = None
        self.saved_fov = app.camLens.getFov()[0]
        self.available = bool(getattr(app.site, "shader_ok", True))
        self.reset_input()

    def reset_input(self):
        """Мышь и захват детали. Нужны уже во время stage.build: сцена спрашивает, что держит рука."""
        self.mouse = Point2(0, 0)
        self.prev_mouse = None
        self.held = None
        self.hovered = None
        self.fade = 1.0
        self.finish_at = None
        self.notice_until = 0

    # --- открыть / закрыть -------------------------------------------------------------------
    def open(self, kind, on_done, step=None, **kw):
        from closeup_tasks import TASKS
        app = self.app
        app.page("closeup")
        self.on_done = on_done
        self.stage = TASKS[kind](self, step or {}, **kw)
        self.root = app.render.attachNewNode("closeup")
        self.root.setPos(ORIGIN)
        self.root.setShaderAuto(100)
        self.root.setAntialias(0)
        self.lights = []
        self.saved_fov = app.camLens.getFov()[0]
        self.reset_input()
        stage = self.stage
        stage.build(self.root)
        # Любая деталь заслоняет луч мыши (кроме стекла): нельзя «нажать» сквозь корпус.
        self.root.setCollideMask(PICK)
        for glass in self.root.findAllMatches("**/=glass"):
            glass.setCollideMask(BitMask32.allOff())
        self.light_rig()
        self.hand = Hand(self)
        self.hand.build(self.root)
        fog = Fog("closeup fog")
        fog.setColor(.008, .011, .012)
        fog.setExpDensity(.32)
        self.root.setFog(fog)
        # Камера, линза, луч для мыши.
        app.camLens.setFov(stage.fov)
        app.camLens.setNearFar(.02, 30)
        self.cam_look = Vec3(*stage.cam[1])
        self.cam_pos = self.cam_look + (Vec3(*stage.cam[0]) - self.cam_look) * stage.reach
        self.distance = 1.0
        self.dolly = 1.35            # въезд камеры при открытии
        ray = CollisionRay()
        self.ray = ray
        node = CollisionNode("closeup ray")
        node.addSolid(ray)
        node.setFromCollideMask(PICK)
        node.setIntoCollideMask(BitMask32.allOff())
        self.ray_np = app.camera.attachNewNode(node)
        self.trav = CollisionTraverser("closeup")
        self.queue = CollisionHandlerQueue()
        self.trav.addCollider(self.ray_np, self.queue)
        self.accept("mouse1", self.down)
        self.accept("mouse1-up", self.up)
        self.accept("wheel_up", self.wheel, [1])
        self.accept("wheel_down", self.wheel, [-1])
        self.hud()
        self.place_camera(0)
        app.audio.play("creak", .25)

    def light_rig(self):
        stage, root = self.stage, self.root
        amb = AmbientLight("ambient")
        amb.setColor((.06, .068, .075, 1))
        pos, col, power = stage.key_light
        key = Spotlight("key")
        key.setColor(Vec4(*[c * power * 1.35 for c in col], 1))
        key.setExponent(14)
        key.setAttenuation((1, 0, .35))
        key.setShadowCaster(True, 2048, 2048)
        lens = key.getLens()
        lens.setFov(72)
        lens.setNearFar(.08, 6)
        key_np = root.attachNewNode(key)
        key_np.setPos(*pos)
        key_np.lookAt(Point3(*stage.cam[1]))
        fill = PointLight("fill")
        fill.setColor(Vec4(*stage.fill, 1))
        fill.setAttenuation((1, 0, .8))
        fill_np = root.attachNewNode(fill)
        fill_np.setPos(Vec3(*stage.cam[0]) + Vec3(-.6, -.2, .5))
        hand = Spotlight("hand")
        hand.setColor((.3, .28, .24, 1))
        hand.setExponent(30)
        hand.getLens().setFov(40)
        hand_np = self.app.camera.attachNewNode(hand)
        hand_np.setPos(.12, 0, -.05)
        for np_ in (root.attachNewNode(amb), key_np, fill_np, hand_np):
            root.setLight(np_)
            self.lights.append(np_)
        self.key_np = key_np

    def teardown(self):
        if self.root is None:
            return
        self.ignoreAll()
        if self.stage:
            try:
                self.stage.stop()
            except Exception as error:
                print("closeup stop:", error)
        for np_ in self.lights:
            np_.removeNode()
        self.lights = []
        # Сцена могла не достроиться: руки и луча тогда ещё нет.
        if self.hand is not None:
            self.hand.remove()
            self.hand = None
        self.root.removeNode()
        self.root = None
        if self.ray_np is not None:
            self.ray_np.removeNode()
            self.ray_np = None
        self.app.camLens.setFov(self.saved_fov)
        self.app.camLens.setNearFar(.06, 95)
        self.app.camera.setR(0)

    def close(self):
        callback = self.on_done
        self.teardown()
        self.stage = None
        self.app.repose()
        callback()

    def abort(self):
        self.teardown()
        self.stage = None
        self.app.walk()

    def solve(self):
        """Автоматическое прохождение (самопроверка игры)."""
        self.stage.solve()
        self.close()

    # --- интерфейс -------------------------------------------------------------------------
    def hud(self):
        from interface import AMBER, FADE, MINT, PAPER
        ui = self.app.ui
        ui.rect(-1.75, .96, 1.3, .235, (.018, .036, .037, .86))
        ui.rect(-1.75, .96, .015, .235, AMBER)
        ui.text(self.stage.title.upper(), -1.68, .875, .042, MINT, mono=True)
        self.goal_text = ui.text(self.stage.goal, -1.68, .8, .04, PAPER, wrap=1.2)
        self.fact_nodes = []
        for i in range(len(self.stage.facts)):
            self.fact_nodes.append(ui.text("", 1.02, .88 - i * .07, .038, FADE, align=TextNode.ALeft))
        self.found_title = ui.text(t("found").upper() if self.stage.facts else "", 1.02, .95, .032, AMBER, mono=True)
        self.hover_text = ui.plated("", 0, -.72, .048, AMBER, True, align=TextNode.ACenter)
        self.notice = ui.plated("", 0, -.84, .044, PAPER, align=TextNode.ACenter, wrap=2.6)
        ui.text(t("controls"), 0, -.95, .03, FADE, mono=True, align=TextNode.ACenter)
        self.curtain = ui.rect(-4, 2.5, 8, 5, (0, 0, 0, 1))
        self.refresh()

    def refresh(self):
        from interface import FADE, MINT
        if not self.stage:
            return
        for node, (key, text, done) in zip(self.fact_nodes, self.stage.facts):
            node.setText(("•  " if done else "·  ") + (text if done else "· · ·"))
            node.setTextColor(*(MINT if done else FADE))

    def message(self, text, seconds=2.6):
        self.app.ui.put(self.notice, text)
        self.notice_until = self.app.elapsed + seconds

    # --- мышь ----------------------------------------------------------------------------
    def mouse_pos(self):
        watcher = getattr(self.app, "mouseWatcherNode", None)
        if watcher is not None and watcher.hasMouse():
            return Point2(watcher.getMouse())
        return None

    def pick(self, at=None):
        at = at or self.mouse_pos()
        if at is None or self.root is None:
            return None, None
        self.ray.setFromLens(self.app.camNode, at.x, at.y)
        self.trav.traverse(self.root)
        if not self.queue.getNumEntries():
            return None, None
        self.queue.sortEntries()
        entry = self.queue.getEntry(0)
        node = entry.getIntoNodePath().findNetTag("cu")
        name = node.getTag("cu") if not node.isEmpty() else None
        return name or None, entry.getSurfacePoint(self.root)

    def on_plane(self, point, normal, at=None):
        """Где луч мыши пересекает плоскость (в координатах сцены)."""
        at = at or self.mouse_pos()
        if at is None:
            return None
        near, far = Point3(), Point3()
        self.app.camLens.extrude(at, near, far)
        a = self.root.getRelativePoint(self.app.camera, near)
        b = self.root.getRelativePoint(self.app.camera, far)
        d = b - a
        point, normal = Vec3(*point), Vec3(*normal)
        denom = d.dot(normal)
        if abs(denom) < 1e-6:
            return None
        s = (point - a).dot(normal) / denom
        return a + d * s

    def down(self):
        if self.finish_at is not None or self.fade > .5:
            return
        name, hit = self.pick()
        self.held = name
        self.prev_mouse = self.mouse_pos()
        self.stage.press(name, hit)

    def up(self):
        if self.stage:
            self.stage.release()
        self.held = None

    def wheel(self, direction):
        if hasattr(self.stage, "wheel") and self.stage.wheel(direction):
            return
        near = self.stage.zoom[1]
        self.distance = max(near, min(self.stage.zoom[0], self.distance - direction * .09))

    # --- кадр ------------------------------------------------------------------------------
    def place_camera(self, dt):
        cam = self.app.camera
        mouse = self.mouse_pos() or Point2(0, 0)
        self.mouse += (mouse - self.mouse) * min(1, dt * 3)
        self.dolly += (1.0 - self.dolly) * min(1, dt * 3.2)
        look = self.cam_look
        offset = (self.cam_pos - look) * self.distance * self.dolly
        right = offset.cross(Vec3(0, 0, 1))
        right.normalize()
        sway = right * (-self.mouse.x * .012) + Vec3(0, 0, self.mouse.y * .008)
        breathe = Vec3(0, 0, math.sin(self.app.elapsed * 1.3) * .0025)
        cam.setPos(self.root, look + offset + sway + breathe)
        cam.lookAt(self.root, Point3(look))
        cam.setR(math.sin(self.app.elapsed * .7) * .25)

    def tick(self, dt):
        if self.root is None:
            return
        self.fade = max(0.0, self.fade - dt * 2.2)
        if self.finish_at is None:
            self.curtain.setAlphaScale(self.fade)
        else:
            self.curtain.setAlphaScale(max(0.0, min(1.0, 1 - (self.finish_at - self.app.elapsed) / .7)))
        self.place_camera(dt)
        stage = self.stage
        mouse = self.mouse_pos()
        if self.held is not None and mouse is not None and self.prev_mouse is not None:
            stage.drag(mouse, mouse - self.prev_mouse)
        if mouse is not None:
            self.prev_mouse = Point2(mouse)
        stage.tick(dt)
        name = None
        hit = None
        if self.held is None and self.finish_at is None:
            name, hit = self.pick()
        elif self.held is not None:
            _, hit = self.pick()
        self.hand.tick(dt, hit)
        label = stage.hover(name) if name else None
        if name != self.hovered:
            self.highlight(self.hovered, False)
            self.highlight(name if label else None, True)
            self.hovered = name if label else None
        self.app.ui.put(self.hover_text, label or "")
        if self.app.elapsed > self.notice_until:
            self.app.ui.put(self.notice, "")
        if stage.finished and self.finish_at is None:
            self.finish_at = self.app.elapsed + 1.6
            self.message(t("done"), 2)
            self.app.audio.play("contact", .6)
        if self.finish_at is not None and self.app.elapsed >= self.finish_at:
            self.close()

    def highlight(self, name, on):
        if not name or self.root is None:
            return
        for node in self.root.findAllMatches(f"**/=cu={name}"):
            node.setColorScale((1.28, 1.24, 1.14, 1) if on else (1, 1, 1, 1))
