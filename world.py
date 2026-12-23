"""Сцена объекта: здание, предметы, свет, камеры видеонаблюдения, фигура.

Здание — одна low-poly модель assets/site17.glb, которую строит
tools/build_site.py. Поверх неё во время игры создаются:
* постеры, часы, надписи и вентилятор в подвале;
* четыре камеры видеонаблюдения, которые рисуют сцену в текстуры
  (render-to-texture) для мониторов в караулке и пульта;
* «посетитель» — силуэт женщины в синем пальто: на камерах, в погоне
  и как внезапный «фантом» в коридоре;
* изменения обстановки по ходу ночи (пальто на стуле, мокрые следы);
* финальная обработка кадра (assets/finish.frag).
"""
import math
import random

import gltf
from direct.filter.FilterManager import FilterManager
from panda3d.core import (
    BitMask32, CardMaker, ColorWriteAttrib, Filename, FrameBufferProperties, Geom, GeomNode,
    GeomTriangles, GeomVertexData, GeomVertexFormat, GeomVertexWriter, GraphicsOutput, GraphicsPipe,
    LineSegs, Mat4, NodePath, PerspectiveLens, PNMImage, Point3, RenderState, SamplerState, Shader,
    ShaderAttrib, TextNode, Texture, TransparencyAttrib, Vec3, Vec4, WindowProperties,
)

import i18n
from lighting import Lights
from night import DYNAMIC_BLOCKERS, PROPS, ROOT, SET, SITE, floor_z, zone
from squeeze import bounds, sq     # комнаты сжаты: точки исходной планировки переносятся через sq()

PLAYER_MASK = BitMask32.bit(0)
FEED_MASKS = [BitMask32.bit(i + 1) for i in range(4)]
SENSOR_POS = (-0.5, 3.3, 1.42)
# Фототекстуры поверхностей (assets/materials, Poly Haven CC0) → имена в scene.frag.
MATERIALS = {"wall": "wall", "floor": "floor", "lino": "linoleum", "ceil": "ceiling",
             "metal": "painted_metal", "rust": "rust"}
GUARD_ROOM = Vec4(*bounds("G"))
TV_SCREEN = ((-.182, .182, -.148, .148), (-.072, -.214, .238))   # рамка и центр экрана в модели телевизора
TORCH_OFFSET = (.24, .05, -.24)   # фонарь в руке: правее и ниже глаз — так видны тени
# Где стоит фигура на каждом канале камеры (шаги с полем "ghost").
GHOST_SPOTS = [(*sq(x, y), z) for x, y, z in ((-15.6, 8.45, 0), (4.5, 10.3, 0), (-3.5, -9.6, 0), (18.5, 11, -2.7))]
POSTERS = [
    ("ears", -18.8, 12.86, 1.95, .91, 1.21, 0),
    ("shift", -20.87, 7.3, 2.13, .98, 1.31, 90),
    ("relay", -7.88, -8.1, 2.05, .97, 1.30, 90),
    ("ears", 17.1, 19.89, -.77, .93, 1.24, 0),
    ("shift", 13.65, 1.88, 1.98, .9, 1.2, 0),
    ("relay", 6.2, 18.88, 1.89, 1.27, 1.69, 0),
]


POSTERS = [(art, *sq(x, y, .3), *rest) for art, x, y, *rest in POSTERS]


def filename(path):
    """Путь Windows (в том числе с кириллицей) в формате Panda3D."""
    return Filename.fromOsSpecific(str(path)).getFullpath()


def card(parent, name, rect):
    maker = CardMaker(name)
    maker.setFrame(*rect)
    node = parent.attachNewNode(maker.generate())
    node.setTwoSided(True)
    return node


def solid_box(parent, name, w, d, h, color):
    """Параллелепипед с нормалями (центр основания в нуле) для освещаемых предметов."""
    data = GeomVertexData(name, GeomVertexFormat.getV3n3c4(), Geom.UHStatic)
    vertex = GeomVertexWriter(data, "vertex")
    normal = GeomVertexWriter(data, "normal")
    tint = GeomVertexWriter(data, "color")
    tris = GeomTriangles(Geom.UHStatic)
    x, y = w / 2, d / 2
    faces = [
        ((0, -1, 0), [(-x, -y, 0), (x, -y, 0), (x, -y, h), (-x, -y, h)]),
        ((1, 0, 0), [(x, -y, 0), (x, y, 0), (x, y, h), (x, -y, h)]),
        ((0, 1, 0), [(x, y, 0), (-x, y, 0), (-x, y, h), (x, y, h)]),
        ((-1, 0, 0), [(-x, y, 0), (-x, -y, 0), (-x, -y, h), (-x, y, h)]),
        ((0, 0, 1), [(-x, -y, h), (x, -y, h), (x, y, h), (-x, y, h)]),
        ((0, 0, -1), [(-x, y, 0), (x, y, 0), (x, -y, 0), (-x, -y, 0)]),
    ]
    for direction, corners in faces:
        start = data.getNumRows()
        for corner in corners:
            vertex.addData3(*corner)
            normal.addData3(*direction)
            tint.addData4(*color)
        tris.addVertices(start, start + 1, start + 2)
        tris.addVertices(start, start + 2, start + 3)
    geom = Geom(data)
    geom.addPrimitive(tris)
    node = GeomNode(name)
    node.addGeom(geom)
    return parent.attachNewNode(node)


def silhouette(parent, coat=(.07, .09, .15), head=(.17, .16, .14)):
    """Процедурная фигура из колец-сечений: ноги, пальто, плечи, голова, глаза."""
    data = GeomVertexData("night visitor", GeomVertexFormat.getV3n3c4(), Geom.UHStatic)
    verts = GeomVertexWriter(data, "vertex")
    norms = GeomVertexWriter(data, "normal")
    colors = GeomVertexWriter(data, "color")
    tri = GeomTriangles(Geom.UHStatic)
    sides = 10

    def rings(cx, cy, rows, col):
        start = data.getNumRows()
        for z, rx, ry, dx in rows:
            for i in range(sides):
                a = math.tau * i / sides
                verts.addData3(cx + dx + rx * math.cos(a), cy + ry * math.sin(a), z)
                norms.addData3(math.cos(a), math.sin(a), 0)
                shade = .75 + .25 * math.sin(a)
                colors.addData4(*[v * shade for v in col], 1)
        for j in range(len(rows) - 1):
            for i in range(sides):
                a = start + j * sides + i
                b = start + j * sides + (i + 1) % sides
                tri.addVertices(a, b, b + sides)
                tri.addVertices(a, b + sides, a + sides)

    tall = 1.06   # чуть выше человека — фигура «неправильная»
    for side in (-1, 1):
        rings(.1 * side, 0, [(0, .07, .12, 0), (.14, .07, .09, 0), (.98 * tall, .08, .085, 0)], (.04, .045, .05))
        rings(.27 * side, 0, [(.66 * tall, .05, .06, .05 * side), (.86 * tall, .06, .07, .045 * side),
                              (1.45 * tall, .085, .1, 0)], coat)
    rings(0, 0, [(.32, .29, .2, 0), (.5, .31, .21, 0), (1.15 * tall, .2, .14, 0),
                 (1.48 * tall, .28, .16, 0), (1.56 * tall, .12, .1, 0)], coat)
    rings(0, 0, [(1.5 * tall, .06, .06, 0), (1.6 * tall, .1, .1, 0), (1.69 * tall, .125, .12, 0),
                 (1.84 * tall, .125, .125, 0), (1.9 * tall, .04, .05, 0), (1.91 * tall, .002, .002, 0)], head)
    geom = Geom(data)
    geom.addPrimitive(tri)
    node = GeomNode("visitor")
    node.addGeom(geom)
    figure = parent.attachNewNode("visitor root")
    body = figure.attachNewNode(node)
    body.setTwoSided(True)
    # Глаза: два бледных пятна, которые светятся сами (emissive).
    for side in (-1, 1):
        eye = card(figure, "eye", (-.018, .018, -.009, .009))
        eye.setPos(.042 * side, .118, 1.77 * tall)
        eye.setColor(.85, .88, .8, 1)
        eye.setShaderInput("emissive", 1.0)
    return figure


def footprint_texture():
    """Текстура мокрого следа ботинка (рисуется при запуске, без файлов)."""
    image = PNMImage(32, 64, 4)
    image.fill(0, 0, 0)
    image.alphaFill(0)
    for y in range(64):
        for x in range(32):
            u, v = (x - 15.5) / 13.0, (y - 31.5) / 30.0
            sole = (u / (0.82 if v > 0 else 0.95)) ** 2 + ((v - 0.1) / 0.9) ** 2
            heel = (u / 0.8) ** 2 + ((v + 0.72) / 0.26) ** 2
            if sole < 1.0 and v > -0.38 or heel < 1.0:
                image.setAlpha(x, y, 0.9 - 0.4 * min(1.0, sole))
    texture = Texture("wet footprint")
    texture.load(image)
    return texture


class Phantom:
    """Внезапное появление фигуры, которое видит только игрок.

    vanish: "torch" — исчезает, если навести на неё фонарь;
            "look" — исчезает, если смотреть прямо на неё;
            "seconds" — исчезает через заданное время.
    """

    def __init__(self, site, figure):
        self.site = site
        self.figure = figure
        self.figure.hide()
        self.active = False
        self.mode = "seconds"
        self.left = 0.0
        self.watched = 0.0

    def appear(self, position, heading, vanish, seconds):
        self.figure.setPos(position)
        # show() снимает общий запрет, затем фигуру скрываем от камер наблюдения.
        self.figure.show()
        for mask in FEED_MASKS:
            self.figure.hide(mask)
        self.active = True
        self.mode = vanish
        self.left = min(8.0, seconds)
        self.watched = 0.0

    def vanish(self, quietly=False):
        if not self.active:
            return
        self.active = False
        self.figure.hide()
        if not quietly:
            app = self.site.app
            app.audio.play("static", .45)
            self.site.lights.flicker(lamps=None, seconds=.35, depth=.95)

    def update(self, app, dt):
        if not self.active:
            return
        eye = app.camera.getPos(app.render)
        here = self.figure.getPos(app.render)
        self.figure.lookAt(Point3(eye.x, eye.y, here.z))
        self.figure.setAlphaScale(random.uniform(.82, 1.0))
        offset = here + Vec3(0, 0, 1.2) - eye
        distance = offset.length()
        offset.normalize()
        facing = offset.dot(app.camera.getQuat(app.render).getForward())
        self.left -= dt
        if self.mode == "torch" and app.torch and facing > .975 and distance < 30:
            self.vanish()
        elif self.mode == "look" and facing > .97:
            self.watched += dt
            if self.watched > .35:
                self.vanish()
        if self.active and (self.left <= 0 or distance < 2.0 or app.mode != "walk"):
            self.vanish(quietly=app.mode != "walk")


class Site:
    def __init__(self, app):
        self.app = app
        render = app.render
        gsg = app.win.getGsg()
        version = (gsg.getDriverShaderVersionMajor(), gsg.getDriverShaderVersionMinor())
        # Шейдеры написаны на GLSL 1.30. На старых драйверах игра идёт без них.
        self.shader_ok = gsg.getSupportsBasicShaders() and version >= (1, 30)
        self.model_shader = None
        self.node = NodePath(gltf.load_model(str(ROOT / "assets/site17.glb")))
        self.node.reparentTo(render)
        self.node.setLightOff()
        render.setShaderInput("emissive", 0.0)
        render.setShaderInput("lamp_glow", 0.0)
        render.setShaderInput("tick", 0.0)
        render.setShaderInput("torch_pos", Vec3(0))
        render.setShaderInput("torch_dir", Vec3(0, 1, 0))
        render.setShaderInput("torch_on", 0.0)
        render.setShaderInput("visitor", Vec4(0, 0, -50, 0))
        render.setShaderInput("sensor", Vec4(*SENSOR_POS, 0))
        no_shadow = Texture("no shadow")
        no_shadow.setup2dTexture(1, 1, Texture.TFloat, Texture.FDepthComponent)
        render.setShaderInput("torch_shadow", no_shadow)
        render.setShaderInput("torch_matrix", Mat4.identMat())
        render.setShaderInput("torch_shadow_on", 0.0)
        self.lights = Lights(render, SET["lamps"], SET["emergency"])
        if self.shader_ok:
            def shader(vert, frag):
                return Shader.load(Shader.SL_GLSL, filename(ROOT / "assets" / vert), filename(ROOT / "assets" / frag))
            render.setShader(shader("prop.vert", "prop.frag"), 10)
            self.lights.build_shafts(render, filename(ROOT / "assets/shaft.vert"), filename(ROOT / "assets/shaft.frag"))
            self.model_shader = shader("model.vert", "model.frag")
            self.node.setShader(shader("scene.vert", "scene.frag"), 50)
            patina = app.loader.loadTexture(filename(ROOT / "assets/patina.png"))
            patina.setWrapU(Texture.WMRepeat)
            patina.setWrapV(Texture.WMRepeat)
            patina.setMinfilter(Texture.FTLinearMipmapLinear)
            self.node.setShaderInput("patina", patina)
            self.node.setShaderInput("floor_light", app.loader.loadTexture(filename(ROOT / "assets/floor-light.png")))
            self.load_materials()
        self.build_windows()
        self.fan = self.extractor()
        self.build_posters()
        self.seal = self.stencil(*sq(7.54, 15.13, .3), 1.08, .135)
        self.badge = self.stencil(9.6, -1.697, 1.19, .122, 180)
        self.label_root = render.attachNewNode("signs")
        self.relabel()
        self.changes = {}
        self.build_changes()
        # Фигуры: посетитель на камерах и в погоне, фантом, двойник игрока.
        self.visitor = self.figure()
        self.visitor.hide()
        self.menu_figure = self.figure()          # стоит в конце коридора на главном экране
        self.menu_figure.setPos(-2.6, .2, 0)
        self.menu_figure.setH(90)
        self.menu_figure.hide()
        self.phantom = Phantom(self, self.figure())
        self.double = self.figure(tint=(.62, .78, .62, 1), kind="stranger")
        self.double.hide()
        self.ghost_id = None
        self.sensor_until = 0.0
        self.clock = 0.0
        self.build_cctv()
        self.build_props()
        self.build_door()
        self.take_reference()
        self.build_torch_shadow()
        self.build_filter()

    # --- построение сцены --------------------------------------------------
    def figure(self, tint=None, kind="shifter"):
        """Фигура на камерах и в погоне.

        kind="shifter" — «Ауысымшы»: мокрое синее пальто, волосы на лице, голова
        набок (tools/make_shifter.py). kind="stranger" — обычная женщина
        (двойник героини). Узел смотрит лицом в +Y (как ожидают lookAt в коде).
        Если модели нет, используется процедурный силуэт.
        """
        path = ROOT / f"assets/models/{kind}/{kind}.bam"
        if not path.exists():
            path = ROOT / "assets/models/stranger/stranger.bam"
        if not path.exists():
            return silhouette(self.app.render)
        cache = getattr(self, "_models", {})
        self._models = cache
        if kind not in cache:
            cache[kind] = self.app.loader.loadModel(filename(path))
        root = self.app.render.attachNewNode(kind)
        body = cache[kind].copyTo(root)
        body.setH(180)
        if kind == "shifter":
            root.setScale(1.0, 1.0, 1.05)        # чуть выше человека
            self.twitchers = getattr(self, "twitchers", [])
            self.twitchers.append([body, 0.0, 0.0, 0.0])
        if self.model_shader:
            body.setShader(self.model_shader, 40)
        if tint:
            body.setColorScale(*tint)
        return root

    @staticmethod
    def pose(figure, path=None):
        """Поза фигуры: path — пройденный путь в метрах (кадр шага), None — стоит."""
        switch = figure.find("**/walk")
        if switch.isEmpty():
            return                                      # процедурный силуэт поз не имеет
        frame = 0
        if path is not None:
            holder = figure.find("**/=cycle")
            count = int(holder.getTag("walk"))
            frame = 1 + int(path / float(holder.getTag("cycle")) * count) % count
        if switch.node().getVisibleChild() != frame:
            switch.node().setVisibleChild(frame)

    def twitch(self, dt):
        """Редкие резкие рывки: тело на кадр-другой дёргается и медленно возвращается."""
        rng = getattr(self, "_twitch_rng", None) or random.Random(17)
        self._twitch_rng = rng
        for item in getattr(self, "twitchers", []):
            body, h, r, z = item
            if rng.random() < dt * .9:
                h, r, z = rng.uniform(-9, 9), rng.uniform(-5, 5), rng.uniform(-.03, .02)
            else:
                k = min(1.0, dt * 2.2)
                h, r, z = h * (1 - k), r * (1 - k), z * (1 - k)
            body.setHpr(180 + h, 0, r)
            body.setZ(z)
            item[1:] = [h, r, z]

    def build_windows(self):
        """Окна караулки и склада с видом на ночную промзону."""
        app = self.app
        self.glass = []
        yard = None
        if self.shader_ok:
            yard = Shader.load(Shader.SL_GLSL, filename(ROOT / "assets/scene.vert"), filename(ROOT / "assets/yard.frag"))
        panorama = app.loader.loadTexture(filename(ROOT / "assets/night-yard.png"))
        for x, y, z, w, h in [(*sq(-15.6, 12.76, .3), 2.05, 5.1, 1.3), (*sq(3., 18.77, .3), 2.41, 6.9, 2.15)]:
            glass = card(app.render, "yard beyond glass", (-w / 2, w / 2, -h / 2, h / 2))
            glass.setPos(x, y + .039, z)
            glass.setColor(.82, .88, .91, 1)
            glass.setTexture(panorama)
            if yard:
                glass.setShader(yard, 20)
            self.glass.append(glass)

    def build_posters(self):
        app = self.app
        for art, x, y, z, w, h, heading in POSTERS:
            poster = card(app.render, art, (-w / 2, w / 2, -h / 2, h / 2))
            poster.setPos(x, y, z)
            poster.setH(heading)
            poster.setTexture(app.loader.loadTexture(filename(ROOT / ("assets/" + art + ".png"))))
            poster.setColorScale(.8, .82, .75, 1)

    def stencil(self, x, y, z, size, heading=0):
        """Надпись на предмете, которая меняется по сюжету (номер пломбы, пропуск)."""
        text = TextNode("shift evidence")
        text.setFont(self.app.font_m)
        text.setTextColor(.93, .75, .46, 1)
        text.setAlign(TextNode.ACenter)
        node = self.app.render.attachNewNode(text)
        node.setPos(x, y, z)
        node.setH(heading)
        node.setScale(size)
        return text

    def relabel(self):
        """Надписи на стенах — на выбранном языке (вызывается и при смене языка)."""
        self.label_root.getChildren().detach()
        rooms = {room[0]: room[1] for room in SITE["rooms"]}
        for text, x, y, z, size, heading, color in SET["labels"]:
            key = text.split("   /   ")[0]
            if key in rooms and "   /   " in text:
                text = key + "   /   " + rooms[key].upper()
            else:
                text = i18n.sign(text)
            label = TextNode(text)
            label.setFont(self.app.font_b)
            label.setText(text)
            label.setTextColor(*color, 1)
            label.setAlign(TextNode.ACenter)
            node = self.label_root.attachNewNode(label)
            node.setPos(x, y, z)
            node.setH(heading)
            node.setScale(size)

    def extractor(self):
        """Вытяжной вентилятор в подвале: крутится, пока не начнётся погоня."""
        vent = self.app.render.attachNewNode("lower extraction fan")
        vent.setPos(*sq(19.6, 19.78, .3), -.65)
        back = card(vent, "housing", (-1., 1., -1., 1.))
        back.setColor(.075, .094, .099, 1)
        rotor = vent.attachNewNode("rotor")
        rotor.setY(-.035)
        for i in range(7):
            blade = card(rotor, "pressed blade", (.10, .27, .04, .75))
            blade.setR(i * 360 / 7)
            blade.setColor(.33, .35, .31, 1)
        bars = LineSegs()
        bars.setThickness(2)
        bars.setColor(.23, .27, .26, 1)
        for radius in (.15, .4, .61, .83, .88):
            for i in range(65):
                angle = i * math.tau / 64
                point = (radius * math.cos(angle), -.055, radius * math.sin(angle))
                (bars.moveTo if i == 0 else bars.drawTo)(*point)
        for i in range(8):
            a = i * math.tau / 8
            bars.moveTo(0, -.056, 0)
            bars.drawTo(.88 * math.cos(a), -.056, .88 * math.sin(a))
        vent.attachNewNode(bars.create())
        return rotor

    def build_changes(self):
        """Предметы, которые появляются по ходу ночи (данные в data/events.json)."""
        render = self.app.render
        # Синее пальто на стуле караулки — его упоминает голос в трубке.
        coat = render.attachNewNode("blue coat")
        solid_box(coat, "coat back", .66, .16, .62, (.1, .15, .3, 1)).setPos(0, 0, .5)
        solid_box(coat, "coat sleeve", .13, .13, .55, (.09, .13, .27, 1)).setPos(.3, -.08, .35)
        solid_box(coat, "coat collar", .5, .2, .08, (.08, .11, .22, 1)).setPos(0, .02, 1.12)
        mitten = solid_box(coat, "mitten", .09, .05, .11, (.7, .62, .45, 1))
        mitten.setPos(-.2, -.1, .46)
        coat.setPos(*sq(-13.9, 9.66), 0)
        coat.hide()
        self.changes["coat"] = coat
        # Мокрые следы от проходной до склада.
        trail = render.attachNewNode("wet footprints")
        texture = footprint_texture()
        points = [sq(*p) for p in ((-20.8, .4), (-15.0, .55), (-6.0, .7), (2.2, .9), (3.0, 2.6), (3.4, 6.0), (4.2, 9.4))]
        rng = random.Random(41)
        step = 0
        for (xa, ya), (xb, yb) in zip(points, points[1:]):
            length = math.hypot(xb - xa, yb - ya)
            heading = math.degrees(math.atan2(-(xb - xa), yb - ya))
            for k in range(int(length / .68)):
                t = k * .68 / length
                side = .11 if step % 2 else -.11
                nx, ny = -(yb - ya) / length, (xb - xa) / length
                print_card = card(trail, "footprint", (-.065, .065, -.14, .14))
                print_card.setPos(xa + (xb - xa) * t + nx * side, ya + (yb - ya) * t + ny * side, .012)
                print_card.setHpr(heading + rng.uniform(-6, 6), -90, 0)
                step += 1
        trail.setTexture(texture)
        trail.setColor(.04, .05, .06, .62)
        trail.setTransparency(TransparencyAttrib.MAlpha)
        trail.setDepthOffset(2)
        trail.hide()
        self.changes["footprints"] = trail

    def build_cctv(self):
        """Четыре камеры: каждая рисует сцену в свою текстуру 384×240."""
        app = self.app
        self.buffers, self.textures, self.feed_cams, self.screens = [], [], [], []
        self.crt = None
        if self.shader_ok:
            self.crt = Shader.load(Shader.SL_GLSL, filename(ROOT / "assets/crt.vert"), filename(ROOT / "assets/crt.frag"))
        app.cam.node().setCameraMask(PLAYER_MASK)
        for i, (_, _, pos, target) in enumerate(SITE["cameras"]):
            texture = Texture("channel " + str(i))
            buffer = app.win.makeTextureBuffer("CCTV " + str(i), 384, 240, texture)
            if not buffer:
                raise RuntimeError("Не удалось создать видеобуфер CCTV.")
            buffer.setClearColor((.012, .018, .02, 1))
            texture.setMinfilter(Texture.FTLinearMipmapLinear)
            cam = app.makeCamera(buffer, scene=app.render, camName="CAM" + str(i))
            cam.reparentTo(app.render)
            cam.setPos(*pos)
            cam.lookAt(*target)
            cam.node().setCameraMask(FEED_MASKS[i])
            lens = cam.node().getLens()
            lens.setAspectRatio(1.6)
            lens.setFov(79)
            lens.setNearFar(.08, 90)
            self.buffers.append(buffer)
            self.textures.append(texture)
            self.feed_cams.append(cam)

    def load_materials(self):
        """Фототекстуры стен, пола, потолка и металла для scene.frag."""
        loader = self.app.loader
        for uniform, folder in MATERIALS.items():
            for suffix, name in (("_d", "diff.jpg"), ("_nr", "nr.png")):
                texture = loader.loadTexture(filename(ROOT / "assets/materials" / folder / name))
                texture.setWrapU(Texture.WMRepeat)
                texture.setWrapV(Texture.WMRepeat)
                texture.setMinfilter(SamplerState.FT_linear_mipmap_linear)
                texture.setAnisotropicDegree(4)
                self.node.setShaderInput(uniform + suffix, texture)
        self.node.setShaderInput("guard_room", GUARD_ROOM)

    def build_props(self):
        """Мебель, техника, светильники и трассы — модели Poly Haven по data/props.json.

        Поля записи: model, pos, h или hpr, scale (число или [x, y, z]);
        part — одна деталь из набора (трубы, кабели, короба); anchor — какую точку
        детали ставить в pos (center, bottom, top, back); run — повторить деталь
        вдоль отрезка; lamp — светильник светится вместе с лампой N;
        hang — трос до потолка на высоте hang; feed — экран камеры N;
        camera — модель камеры наблюдения; change — появляется по сюжету.
        """
        self.props = []
        self.fixtures = []        # (узел, номер лампы)
        self.prop_cache = {}
        groups = {}
        for item in PROPS:
            parent = self.app.render
            if "change" in item:
                key = item["change"] + "+"
                if key not in groups:
                    groups[key] = self.app.render.attachNewNode(key)
                    self.changes[key] = groups[key]
                parent = groups[key]
            for spec in self.expand(item):
                node = self.instance(spec, parent)
                if node is None:
                    continue
                if "camera" in spec:
                    self.mount_camera(node, spec["camera"])
                if "feed" in spec:
                    rect, center = TV_SCREEN
                    screen = card(node.getChild(0), "CRT", rect)
                    screen.setPos(*center)
                    screen.hide(FEED_MASKS[0])   # иначе камера 01 видит сама себя
                    self.apply_feed(screen, spec["feed"])
                    self.screens.append(screen)
                if "lamp" in spec:
                    self.fixtures.append((node, spec["lamp"]))
                if "hang" in spec:
                    self.cable(node.getPos(), spec["hang"])
                self.props.append(node)

    @staticmethod
    def expand(item):
        """Запись с полем run превращается в ряд одинаковых деталей вдоль отрезка."""
        if "run" not in item:
            return [item]
        start, end, step = Vec3(*item["run"][0]), Vec3(*item["run"][1]), item["run"][2]
        length = (end - start).length()
        count = max(1, int(round(length / step)))
        result = []
        for i in range(count):
            spec = dict(item)
            spec.pop("run")
            spec["pos"] = list(start + (end - start) * ((i + .5) / count))
            result.append(spec)
        return result

    def instance(self, spec, parent):
        app = self.app
        name = spec["model"]
        if name not in self.prop_cache:
            path = ROOT / "assets/models" / name / (name + ".bam")
            self.prop_cache[name] = app.loader.loadModel(filename(path)) if path.exists() else None
        source = self.prop_cache[name]
        if source is None:
            return None
        holder = parent.attachNewNode(name)
        if "part" in spec:
            part = source.find("**/" + spec["part"])
            if part.isEmpty():
                holder.removeNode()
                return None
            node = part.copyTo(holder)
            node.setMat(part.getMat(source))
        else:
            node = source.copyTo(holder)
        anchor = spec.get("anchor")
        if anchor:
            lo, hi = node.getTightBounds(holder)
            mid = (lo + hi) * .5
            target = {"center": mid, "bottom": Point3(mid.x, mid.y, lo.z), "top": Point3(mid.x, mid.y, hi.z),
                      "back": Point3(mid.x, hi.y, mid.z)}[anchor]
            node.setPos(node.getPos() - target)
        scale = spec.get("scale", 1.0)
        if isinstance(scale, list):
            holder.setScale(*scale)
        else:
            holder.setScale(scale)
        if self.model_shader:
            holder.setShader(self.model_shader, 40)
        if "camera" not in spec:
            holder.setPos(*spec["pos"])
            holder.setHpr(*(spec.get("hpr") or (spec.get("h", 0), 0, 0)))
        return holder

    def build_door(self):
        """Рольставня в проёме караулки: опускается в «Последний час» (Q или E у двери)."""
        self.door_closed = False
        self.door_level = 0.0       # 0 — поднята, 1 — опущена
        self.door = None
        spec = {"model": "rollershutter_door", "part": "rollershutter_door", "anchor": "bottom",
                "pos": [-15.0, 2.0, 0.0], "scale": [2.13, 0.5, 1.2]}
        self.door = self.instance(spec, self.app.render)
        if self.door:
            self.door_root_z = 0.0
            self.door.setZ(2.9)

    def set_door(self, closed):
        self.door_closed = closed
        DYNAMIC_BLOCKERS.clear()
        if closed:
            DYNAMIC_BLOCKERS.append([-16.2, -13.8, 1.85, 2.15])
        self.app.audio.play_at("slam" if closed else "creak", Vec3(-15.0, 2.0, 1.5), .7 if closed else .9)

    def cable(self, top, ceiling):
        """Тонкий трос от подвесного светильника до потолка."""
        line = LineSegs()
        line.setThickness(1.6)
        line.setColor(.05, .05, .05, 1)
        line.moveTo(top.x, top.y, top.z)
        line.drawTo(top.x, top.y, ceiling)
        self.app.render.attachNewNode(line.create())

    def mount_camera(self, node, index):
        """Модель камеры наблюдения на месте камеры index, объективом к цели."""
        _, _, pos, target = SITE["cameras"][index]
        dx, dy, dz = (target[i] - pos[i] for i in range(3))
        heading = math.degrees(math.atan2(-dx, dy)) + 180    # у модели объектив смотрит в −Y
        pitch = -math.degrees(math.atan2(dz, math.hypot(dx, dy)))
        node.setHpr(heading, pitch, 0)
        back = Vec3(dx, dy, dz)  # корпус чуть позади точки камеры
        back.normalize()
        node.setPos(Vec3(*pos) - back * .22)
        node.hide(FEED_MASKS[index])

    def take_reference(self):
        """Эталонные кадры пустых помещений в 23:40 — для сравнения [R]."""
        self.seal.setText("Б-41")
        self.badge.setText("А. САРСЕН")
        self.app.graphicsEngine.renderFrame()
        self.app.graphicsEngine.renderFrame()
        self.reference = [buffer.getScreenshot() for buffer in self.buffers]

    def build_torch_shadow(self):
        """Тени от фонаря: отдельная камера в руке игрока рисует карту глубины."""
        app = self.app
        render = app.render
        dummy = Texture("no shadow")
        dummy.setup2dTexture(1, 1, Texture.TFloat, Texture.FDepthComponent)
        render.setShaderInput("torch_shadow", dummy)
        render.setShaderInput("torch_matrix", Mat4.identMat())
        render.setShaderInput("torch_shadow_on", 0.0)
        self.torch_buffer = None
        self.torch_cam = app.camera.attachNewNode("torch")
        self.torch_cam.setPos(*TORCH_OFFSET)
        if not self.shader_ok:
            return
        props = FrameBufferProperties()
        props.setDepthBits(24)
        props.setRgbColor(False)
        buffer = app.graphicsEngine.makeOutput(app.pipe, "torch shadow", -10, props, WindowProperties.size(1024, 1024),
                                               GraphicsPipe.BFRefuseWindow, app.win.getGsg(), app.win)
        if not buffer:
            return
        depth = Texture("torch depth")
        depth.setMinfilter(SamplerState.FT_shadow)
        depth.setMagfilter(SamplerState.FT_shadow)
        depth.setWrapU(SamplerState.WM_border_color)
        depth.setWrapV(SamplerState.WM_border_color)
        depth.setBorderColor((1, 1, 1, 1))
        buffer.addRenderTexture(depth, GraphicsOutput.RTMBindOrCopy, GraphicsOutput.RTPDepth)
        self.torch_lens = PerspectiveLens()
        self.torch_lens.setFov(52)
        self.torch_lens.setNearFar(.12, 24)
        cam = app.makeCamera(buffer, lens=self.torch_lens, camName="torch shadow")
        cam.reparentTo(self.torch_cam)
        cam.node().setCameraMask(PLAYER_MASK)
        depth_shader = Shader.load(Shader.SL_GLSL, filename(ROOT / "assets/depth.vert"), filename(ROOT / "assets/depth.frag"))
        cam.node().setInitialState(RenderState.make(ShaderAttrib.make(depth_shader),
                                                    ColorWriteAttrib.make(ColorWriteAttrib.COff), 1000))
        render.setShaderInput("torch_shadow", depth)
        self.torch_buffer = buffer
        self.torch_shadow_cam = cam
        self.bias = Mat4(.5, 0, 0, 0, 0, .5, 0, 0, 0, 0, .5, 0, .5, .5, .5, 1)

    def build_filter(self):
        """Финальная обработка кадра (FXAA, свечение, зерно, виньетка, страх)."""
        self.finish = None
        if not self.shader_ok:
            return
        app = self.app
        self.finish_filter = FilterManager(app.win, app.cam)
        scene_color = Texture("night exposure")
        scene_depth = Texture("night depth")
        # Сцена рисуется в буфер с 4-кратным сглаживанием (MSAA); если драйвер
        # не умеет — FilterManager откатится к обычному буферу.
        props = FrameBufferProperties()
        props.setMultisamples(4)
        props.setDepthBits(24)      # без этого глубина могла быть 16-битной: близкие слои мерцали (z-fighting)
        quad = self.finish_filter.renderSceneInto(colortex=scene_color, depthtex=scene_depth, fbprops=props)
        if not quad:
            quad = self.finish_filter.renderSceneInto(colortex=scene_color, depthtex=scene_depth)
        if quad:
            scene_color.setMinfilter(Texture.FTLinear)
            scene_color.setMagfilter(Texture.FTLinear)
            quad.setTexture(scene_color)
            quad.setShader(Shader.load(Shader.SL_GLSL, filename(ROOT / "assets/crt.vert"), filename(ROOT / "assets/finish.frag")))
            lens = app.camLens
            quad.setShaderInput("depth_map", scene_depth)
            quad.setShaderInput("clip_range", (lens.getNear(), lens.getFar()))
            quad.setShaderInput("ao_strength", 0.75)
            quad.setShaderInput("tick", 0.0)
            quad.setShaderInput("fear", 0.0)
            quad.setShaderInput("brightness", 1.0)
            self.finish = quad

    # --- поведение -----------------------------------------------------------------
    def apply_feed(self, node, i):
        node.setTexture(self.textures[i], 1)
        if self.crt:
            node.setShader(self.crt, 60)
        node.setShaderInput("tick", 0.)
        node.setShaderInput("damage", 0.)
        node.setShaderInput("jam", 0.)
        node.setPythonTag("channel", i)

    def ghost(self, channel=None, hunt=False):
        """Где показывать посетителя: на канале камеры или в погоне (видит и игрок)."""
        key = (channel, hunt)
        if self.ghost_id == key:
            return
        self.ghost_id = key
        self.visitor.hide()
        if hunt:
            self.visitor.show()
            for mask in [PLAYER_MASK] + FEED_MASKS:
                self.visitor.show(mask)
        elif channel is not None:
            self.visitor.setPos(*GHOST_SPOTS[channel])
            self.visitor.setH(180 if channel != 3 else 200)
            self.visitor.show()
            self.visitor.hide(PLAYER_MASK)
            for i, mask in enumerate(FEED_MASKS):
                if i == channel:
                    self.visitor.show(mask)
                else:
                    self.visitor.hide(mask)

    def sensor_alarm(self, seconds):
        self.sensor_until = self.clock + seconds

    def apply_changes(self, index):
        """Надписи и предметы, которые зависят от шага сюжета."""
        state = {}
        for change in self.app.events.changes:
            if index >= change["from"]:
                state.update({k: v for k, v in change.items() if k != "from"})
        self.seal.setText(state.get("seal", "Б-41"))
        self.badge.setText(state.get("badge", "А. САРСЕН"))
        for key, node in self.changes.items():
            # Ключ "coat+" — модели, которые появляются вместе с пальто.
            if state.get(key.rstrip("+")):
                node.show()
            else:
                node.hide()

    def update(self, app, dt):
        self.clock += dt
        render = app.render
        index = app.record.index
        if getattr(self, "_changes_at", None) != index:
            self._changes_at = index
            self.apply_changes(index)
        hunting = app.hunt.active and app.mode in ("walk", "hide", "caught")
        # Вентилятор останавливается, когда в подвале шаги (правило 8).
        if not app.hunt.active and app.mode not in ("pause", "settings"):
            self.fan.setR((self.fan.getR() + dt * 169.) % 360.)
        for pane in self.glass:
            pane.setShaderInput("tick", app.elapsed)
        channel = app.record.step.get("ghost")
        if not app.watch.active:
            self.ghost(channel, hunting)
        # Рольставня плавно опускается и поднимается.
        target = 1.0 if self.door_closed else 0.0
        self.door_level += (target - self.door_level) * min(1.0, dt * 3.5)
        if self.door:
            self.door.setZ(2.9 * (1.0 - self.door_level))
        self.phantom.update(app, dt)
        self.twitch(dt)
        if app.mode == "menu":
            self.menu_figure.show()
        else:
            self.menu_figure.hide()
        # Двойник игрока на канале 01 (шаг «Дежурная на записи»).
        if app.record.step.get("double") and app.mode == "cctv":
            self.double.setPos(app.x, app.y - .35, 0)
            self.double.setH(180)
            self.double.show()
            for mask in [PLAYER_MASK] + FEED_MASKS[1:]:
                self.double.hide(mask)
        else:
            self.double.hide()
        # Камеры рисуются только когда их видно: на пульте или в караулке.
        selected = app.channel
        in_guard_room = zone(app.x, app.y) == "G" and app.mode == "walk"
        live = app.mode == "cctv" and not app.reference_view
        # По очереди обновляется один монитор из трёх за кадр — дёшево и «асинхронно».
        self.slot = (getattr(self, "slot", 0) + 1) % 3
        for i, buffer in enumerate(self.buffers):
            on_desk = in_guard_room and i == self.slot
            buffer.setActive((i == selected and live and not app.frozen) or on_desk)
        # Свет: этап сюжета, фонарь, фигура, датчик.
        phase = app.events.phase(index)
        self.lights.update(dt, mains=phase.get("mains", 1.0), emergency=phase.get("emergency", False),
                           ambient=phase.get("ambient", .15))
        torch_on = app.torch_level if app.mode == "walk" else 0.0
        render.setShaderInput("torch_pos", self.torch_cam.getPos(render))
        render.setShaderInput("torch_dir", app.camera.getQuat(render).getForward())
        render.setShaderInput("torch_on", torch_on)
        for node, lamp in self.fixtures:
            node.setShaderInput("lamp_glow", self.lights.lamp_col[lamp][3])
        if self.torch_buffer:
            self.torch_buffer.setActive(torch_on > 0)
            render.setShaderInput("torch_shadow_on", 1.0 if torch_on > 0 else 0.0)
            render.setShaderInput("torch_matrix", render.getMat(self.torch_shadow_cam)
                                  * self.torch_lens.getProjectionMat() * self.bias)
        render.setShaderInput("tick", app.elapsed)
        if self.phantom.active:
            render.setShaderInput("visitor", Vec4(self.phantom.figure.getPos(render) + Vec3(0, 0, 1), .55))
        elif app.watch.active and self.visitor.getPos(render).y < 2.5 and self.visitor.getPos(render).x < 5:
            render.setShaderInput("visitor", Vec4(self.visitor.getPos(render) + Vec3(0, 0, 1), .35))
        elif hunting:
            aura = .1 if app.mode == "hide" or app.hunt.kind == "escape" else .3      # в погоне её должно быть видно
            render.setShaderInput("visitor", Vec4(self.visitor.getPos(render) + Vec3(0, 0, 1), aura))
        else:
            render.setShaderInput("visitor", Vec4(0, 0, -50, 0))
        alarm = 0.0
        if self.clock < self.sensor_until:
            alarm = 1.0 if (self.clock * 4) % 1 < .55 else .15
        render.setShaderInput("sensor", Vec4(*SENSOR_POS, alarm))
        for screen in self.screens:
            screen.setShaderInput("tick", app.elapsed)
            screen.setShaderInput("jam", float(app.watch.jammed(screen.getPythonTag("channel"))))
        if app.mode == "cctv" and app.video:
            app.video.setShaderInput("jam", float(app.watch.jammed(selected) and not app.reference_view))
            app.video.setShaderInput("tick", app.elapsed)
            app.video.setShaderInput("damage", float(channel == selected and not app.reference_view))
        if self.finish:
            self.finish.setShaderInput("tick", app.elapsed)
            self.finish.setShaderInput("fear", app.fear)
            self.finish.setShaderInput("brightness", app.settings.brightness)
