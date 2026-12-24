"""Двор за проходной: здесь заканчивается смена (финальные сцены, intro.SHOTS "end-*").

Настоящая 3D-площадка в стороне от здания: стена цеха, забор, ворота, фонари, автобус с
включённым салоном, дальние трубы и рассветное небо. Модели — tools/blender/models_d.py,
остальное строится здесь. Лужи отражают двор честно: под землёй стоит его зеркальная копия,
а асфальт в лужах прозрачный (assets/outdoor.frag). Вне сцен двор спрятан и ничего не стоит.
"""
import math
import random

from panda3d.core import (CardMaker, ColorBlendAttrib, CullFaceAttrib, DepthWriteAttrib, Geom, GeomNode, GeomTriangles,
                          GeomVertexData, GeomVertexFormat, GeomVertexWriter, LineSegs, LVecBase4f, PNMImage,
                          PTA_LVecBase4f, Shader, Texture, TransparencyAttrib)

from intro import YARD
from night import ROOT

WALL, GROUND, METAL, GLOW, SKY, FAR = 1, 2, 3, 5, 9, 10     # номера материалов в outdoor.frag
CONCRETE, PLASTER, BURGUNDY = (.40, .40, .41), (.46, .45, .43), (.25, .10, .09)
STEEL, DARK = (.24, .25, .27), (.07, .07, .08)
HAZE = (.225, .195, .205, .017)             # цвет и плотность утренней дымки
AMBIENT = .52
# x, y, z, r, g, b — фонари у ворот и остановки, лампа над дверью, салон автобуса, фары, свет за спиной игрока.
LAMPS = [(3.3, 6.0, 5.6, 1.5, .98, .55), (-8.2, 13.6, 5.6, 1.5, .98, .55), (-5.6, -1.2, 3.1, 1.1, .70, .38),
         (-1.4, 10.2, 1.7, .85, .52, .26), (2.0, 10.4, 1.7, .55, .34, .17), (7.6, 11.4, .9, 1.0, .92, .76), (1.6, -5.2, 3.6, 1.0, .78, .56)]


class Plot:
    """Копит прямоугольники и отдаёт один узел (вершины в метрах, материал — в целой части UV.x, как у здания)."""

    def __init__(self):
        self.rows = []

    def quad(self, a, b, c, d, color, material):
        u, v = [b[i] - a[i] for i in range(3)], [d[i] - a[i] for i in range(3)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        size = math.sqrt(sum(k * k for k in n)) or 1.0
        normal = [k / size for k in n]
        w, h = math.dist(a, b), math.dist(a, d)
        for p, uv in ((a, (0, 0)), (b, (w, 0)), (c, (w, h)), (a, (0, 0)), (c, (w, h)), (d, (0, h))):
            self.rows.append((p, normal, color, (64 * material + min(uv[0], 63.0), uv[1])))

    def box(self, x0, x1, y0, y1, z0, z1, color, material=0):
        a, b, c, d = (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)
        e, f, g, h = (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)
        for q in ((a, b, f, e), (b, c, g, f), (c, d, h, g), (d, a, e, h), (e, f, g, h)):
            self.quad(*q, color, material)

    def tower(self, x, y, r0, r1, z0, z1, color, material, sides=14):
        ring = [(math.cos(math.tau * i / sides), math.sin(math.tau * i / sides)) for i in range(sides + 1)]
        for (ca, sa), (cb, sb) in zip(ring, ring[1:]):
            self.quad((x + r0 * ca, y + r0 * sa, z0), (x + r0 * cb, y + r0 * sb, z0),
                      (x + r1 * cb, y + r1 * sb, z1), (x + r1 * ca, y + r1 * sa, z1), color, material)

    def node(self, name):
        data = GeomVertexData(name, GeomVertexFormat.getV3n3c4t2(), Geom.UHStatic)
        data.setNumRows(len(self.rows))
        vertex, normal, tint, uv = (GeomVertexWriter(data, key) for key in ("vertex", "normal", "color", "texcoord"))
        for p, n, c, t in self.rows:
            vertex.addData3(*p)
            normal.addData3(*n)
            tint.addData4(*c, 1)
            uv.addData2(*t)
        faces = GeomTriangles(Geom.UHStatic)
        faces.addNextVertices(len(self.rows))
        geom = Geom(data)
        geom.addPrimitive(faces)
        node = GeomNode(name)
        node.addGeom(geom)
        return node


def buildings():
    """Стена цеха слева, площадка перед дверью, дорога за воротами."""
    p, rng = Plot(), random.Random(94)
    p.box(-9.0, -5.8, -9, 7.4, 0, 1.15, BURGUNDY, WALL)
    p.box(-9.0, -5.8, -9, 7.4, 1.15, 6.4, PLASTER, WALL)
    p.box(-9.1, -5.65, -9, 7.5, 6.4, 6.62, STEEL, METAL)
    p.box(-5.8, -5.72, -9, 7.4, 1.12, 1.2, (.42, .2, .12))
    for k, y in enumerate((-4.6, 1.3, 4.6)):                                            # окна цеха
        p.box(-5.8, -5.7, y - 1.0, y + 1.0, 1.75, 1.85, CONCRETE, WALL)
        for i in range(4):
            for j in range(3):
                lit = k == 1 and rng.random() < .8 or rng.random() < .12
                tone = (.86, .56, .28) if lit else (.075, .085, .11)
                p.box(-5.8, -5.77, y - .88 + i * .45, y - .47 + i * .45, 1.9 + j * .62, 2.46 + j * .62, tone, GLOW)
        for i in range(5):
            p.box(-5.8, -5.74, y - .93 + i * .45, y - .89 + i * .45, 1.85, 3.78, STEEL, METAL)
        for j in range(4):
            p.box(-5.8, -5.74, y - .93, y + .93, 1.85 + j * .63, 1.89 + j * .63, STEEL, METAL)
    p.box(-5.8, -5.72, -1.85, -.55, 0, 2.3, (.16, .165, .175), METAL)                    # дверь, откуда вышли
    p.box(-5.8, -5.0, -2.1, -.3, 2.55, 2.63, STEEL, METAL)
    p.box(-5.62, -5.52, -1.34, -1.06, 2.36, 2.46, (1.0, .72, .4), GLOW)
    for y, r in ((-2.6, .06), (3.0, .05), (6.6, .09)):                                    # стояки
        p.tower(-5.66, y, r, r, 0, 6.4, STEEL, METAL, 10)
    for x0, x1 in ((-2.95, -2.5), (2.5, 2.95)):                                           # столбы ворот
        p.box(x0, x1, 6.3, 6.75, 0, 2.75, CONCRETE, WALL)
        p.box(x0 - .06, x1 + .06, 6.24, 6.81, 2.75, 2.87, CONCRETE, WALL)
    p.box(-30, 30, 8.7, 8.95, 0, .13, CONCRETE, WALL)                                     # бордюр
    # Остановка: навес на стойках и скамейка.
    p.box(-7.4, -4.0, 13.6, 15.2, 2.35, 2.45, BURGUNDY, METAL)
    p.box(-7.4, -4.0, 15.1, 15.2, .25, 2.35, (.28, .29, .31), METAL)
    for x in (-7.3, -4.1):
        p.box(x - .04, x + .04, 13.7, 13.78, 0, 2.35, STEEL, METAL)
    p.box(-6.9, -4.5, 14.6, 15.0, .44, .5, (.30, .19, .12))
    return p.node("yard buildings")


def distance():
    """Небо и силуэты завода: их красит только дымка."""
    p, rng = Plot(), random.Random(17)
    arc = [(82 * math.sin(math.radians(a)), 82 * math.cos(math.radians(a))) for a in range(-80, 81, 10)]
    for (xa, ya), (xb, yb) in zip(arc, arc[1:]):
        p.quad((xa, ya, -1), (xb, yb, -1), (xb, yb, 46), (xa, ya, 46), (1, 1, 1), SKY)
    for x, y, r, h in ((-15, 52, 1.5, 27), (-9.5, 56, 1.3, 23), (18, 58, 1.7, 31)):       # трубы
        p.tower(x, y, r, r * .66, 0, h, (.10, .10, .115), FAR)
        p.box(x - .16, x + .16, y - r - .1, y - r + .1, h - 1.2, h - .9, (.75, .12, .08), GLOW)
    p.tower(9.5, 44, .28, .28, 0, 11.5, DARK, FAR, 8)                                     # водонапорная башня
    p.tower(9.5, 44, 1.2, 2.1, 11.5, 12.4, DARK, FAR)
    p.tower(9.5, 44, 2.1, 2.1, 12.4, 15.2, DARK, FAR)
    p.tower(9.5, 44, 2.2, .1, 15.2, 16.4, DARK, FAR)
    x = -44
    while x < 44:
        w, h, y = rng.uniform(5, 10), rng.uniform(4.5, 10), rng.uniform(33, 42)
        p.box(x, x + w, y, y + 6, 0, h, (.085, .085, .10), FAR)
        for _ in range(int(w)):
            wx, wz = x + rng.uniform(.6, w - 1), rng.uniform(1.4, h - 1.2)
            if rng.random() < .3:
                p.box(wx, wx + .5, y - .05, y, wz, wz + .62, (.62, .38, .18), GLOW)
        x += w + rng.uniform(-.6, 2.4)
    return p.node("yard distance")


def halo_texture():
    """Мягкое пятно света вокруг лампы."""
    size = 64
    image = PNMImage(size, size)
    for i in range(size):
        for j in range(size):
            k = max(0.0, 1 - math.hypot(i - 31.5, j - 31.5) / 31.5)
            image.setXel(i, j, k * k * k)
    texture = Texture("halo")
    texture.load(image)
    return texture


class Yard:
    def __init__(self, site):
        self.site, app = site, site.app
        self.root = app.render.attachNewNode("yard")
        self.root.setPos(*YARD)
        self.solid = self.root.attachNewNode("yard solid")          # всё, что отражается в лужах
        self.solid.attachNewNode(buildings())
        self.solid.attachNewNode(distance())
        self.models()
        self.ground = self.root.attachNewNode(self.asphalt())
        self.mirror = self.root.attachNewNode("yard mirror")
        self.mirror.setScale(1, 1, -1)
        self.mirror.setAttrib(CullFaceAttrib.makeReverse())
        self.solid.instanceTo(self.mirror)
        self.twins = app.render.attachNewNode("mirror figures")     # отражения фигур: их узлы стоят в координатах мира
        self.twins.setScale(1, 1, -1)
        self.twins.setAttrib(CullFaceAttrib.makeReverse())
        for figure in site.actors.values():
            figure.instanceTo(self.twins)
        self.halos()
        self.rain = self.build_rain()
        self.light(self.root)
        if site.shader_ok:
            shader = Shader.load(Shader.SL_GLSL, self.path("scene.vert"), self.path("outdoor.frag"))
            for node in (*self.solid.findAllMatches("**/yard buildings"), *self.solid.findAllMatches("**/yard distance"), self.ground):
                node.setShader(shader, 60)
                self.textures(node)
        self.ground.setTransparency(TransparencyAttrib.MAlpha)
        self.ground.setBin("fixed", 5)
        self.show(False)

    @staticmethod
    def path(name):
        from panda3d.core import Filename
        return Filename.fromOsSpecific(str(ROOT / "assets" / name))

    def textures(self, node):
        from world import MATERIALS
        loader = self.site.app.loader
        for uniform in ("wall", "floor", "metal"):
            for suffix, name in (("_d", "diff.jpg"), ("_nr", "nr.png")):
                texture = loader.loadTexture(self.path("materials/" + MATERIALS[uniform] + "/" + name))
                texture.setWrapU(Texture.WMRepeat)
                texture.setWrapV(Texture.WMRepeat)
                texture.setMinfilter(Texture.FTLinearMipmapLinear)
                node.setShaderInput(uniform + suffix, texture)

    def light(self, node):
        """Свои лампы, дымка и рассвет — для двора и для фигур, пока они в нём стоят."""
        if not hasattr(self, "lamp_pos"):
            self.lamp_pos, self.lamp_col, self.lamp_box = (PTA_LVecBase4f.emptyArray(24) for _ in range(3))
            for i, (x, y, z, r, g, b) in enumerate(LAMPS):
                self.lamp_pos[i] = LVecBase4f(YARD[0] + x, YARD[1] + y, YARD[2] + z, 1)
                self.lamp_col[i] = LVecBase4f(r, g, b, 1)
                self.lamp_box[i] = LVecBase4f(-1000, 1000, -1000, 1000)
        node.setShaderInput("lamp_pos", self.lamp_pos, 5)
        node.setShaderInput("lamp_col", self.lamp_col, 5)
        node.setShaderInput("lamp_box", self.lamp_box, 5)
        node.setShaderInput("lamp_count", float(len(LAMPS)), 0, 0, 0, 5)
        node.setShaderInput("emer_count", 0.0, 0, 0, 0, 5)
        node.setShaderInput("ambient", AMBIENT, 0, 0, 0, 5)
        node.setShaderInput("haze", LVecBase4f(*HAZE), 5)

    @staticmethod
    def unlight(node):
        for name in ("lamp_pos", "lamp_col", "lamp_box", "lamp_count", "emer_count", "ambient", "haze"):
            node.clearShaderInput(name)

    def models(self):
        place = self.site.instance

        def put(model, x, y, h=0.0, z=0.0, scale=1.0, glow=0.0):
            node = place({"model": model, "pos": [x, y, z], "h": h, "scale": scale}, self.solid)
            if node is not None:
                node.setShaderInput("lamp_glow", glow)
        put("old_bus", .4, 11.6, 90, glow=.75)
        put("street_lamp", 3.3, 7.4, 0, glow=1.0)
        put("street_lamp", -8.2, 15.1, 0, glow=1.0)
        for i in range(4):
            put("fence_panel", 4.45 + i * 3, 6.55)
        put("fence_panel", -4.45, 6.55)
        put("yard_gate", -2.5, 6.45, 118)
        put("yard_gate", 2.5, 6.45, 58)
        for x, y, h, model in ((5.3, 4.9, 20, "Barrel_01"), (6.0, 5.4, 75, "Barrel_02"), (5.2, 3.4, 12, "wooden_crate_01"),
                               (-5.1, 5.5, 0, "metal_trash_can"), (-5.2, 2.6, 90, "painted_wooden_bench"),
                               (4.7, 2.2, 0, "old_tyre")):
            put(model, x, y, h)

    @staticmethod
    def asphalt():
        p = Plot()
        for i in range(-8, 8):                  # плитками: длинные треугольники дают неровный туман
            for j in range(-3, 12):
                x, y = i * 6, j * 6
                p.quad((x, y, 0), (x + 6, y, 0), (x + 6, y + 6, 0), (x, y + 6, 0), (.15, .15, .16), GROUND)
        return p.node("yard ground")

    def halos(self):
        texture = halo_texture()
        for (x, y, z, r, g, b), size in zip(LAMPS, (2.6, 2.6, 1.4, 0, 0, 1.6, 0)):
            if not size:
                continue
            maker = CardMaker("halo")
            maker.setFrame(-size, size, -size, size)
            node = self.root.attachNewNode(maker.generate())
            node.setPos(x, y, z)
            node.setBillboardPointEye()
            node.setTexture(texture)
            node.setShaderOff(100)
            node.setColor(r * .34, g * .34, b * .34, 1)
            node.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OOne, ColorBlendAttrib.OOne))
            node.setAttrib(DepthWriteAttrib.make(DepthWriteAttrib.MOff))
            node.setBin("fixed", 20)

    def build_rain(self):
        """Редкий мелкий дождь: штрихи падают по кругу."""
        rng, lines = random.Random(5), LineSegs()
        lines.setThickness(1)
        for layer in (0, 6):
            for _ in range(260):
                x, y, z = rng.uniform(-6, 7), rng.uniform(-4, 10), rng.uniform(0, 6)
                lines.setColor(.5, .52, .58, rng.uniform(.06, .2))
                lines.moveTo(x, y, z + layer)
                lines.drawTo(x + .02, y, z + layer + rng.uniform(.14, .3))
        node = self.root.attachNewNode(lines.create())
        node.setShaderOff(100)
        node.setTransparency(TransparencyAttrib.MAlpha)
        node.setAttrib(DepthWriteAttrib.make(DepthWriteAttrib.MOff))
        node.setBin("fixed", 30)
        return node

    def show(self, on):
        self.active = on
        for node in (self.root, self.twins):
            node.show() if on else node.hide()

    def update(self, dt, on):
        if on != self.active:
            self.show(on)
        if on:
            self.rain.setZ((self.rain.getZ() - dt * 7.5) % -6.0)
