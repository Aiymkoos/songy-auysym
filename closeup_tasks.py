"""Задания крупным планом (см. closeup.py). Каждое — маленькая детальная сцена.

Координаты локальные, в метрах: x — вправо, y — вглубь (камера смотрит вдоль +y),
z — вверх. Все лицевые панели смотрят на камеру (−y).
"""
import math
import random

from panda3d.core import (
    BitMask32, Filename, LColorf, PNMBrush, PNMImage, PNMPainter, PNMTextMaker, Point3, PointLight, SamplerState,
    Texture, TextureStage, TransparencyAttrib, Vec3, Vec4,
)

from closeup import Mesh, Stage, bezier, box, cylinder, lathe, say, t, torus, tube

NO_SHADOW = BitMask32.bit(7)
INK = (.07, .06, .09, 1)
BLUE_INK = (.12, .14, .32, 1)
WHITE_PAINT = (.78, .78, .72, 1)


def wall(stage, root, col=(.42, .45, .42), y=.3, size=(2.4, 2.0), z=0):
    stage.part(root, "concrete", lambda m: box(m, (0, y, z), (size[0], .04, size[1]), col), uv=1.6)


def painted(image_size, draw):
    """Текстура, нарисованная кодом (бумага ленты, фото на пропуске)."""
    w, h = image_size
    image = PNMImage(w, h, 3)
    image.fill(1, 1, 1)
    draw(image, PNMPainter(image))
    tex = Texture("painted")
    tex.load(image)
    tex.setMinfilter(SamplerState.FT_linear_mipmap_linear)
    tex.setAnisotropicDegree(8)
    return tex


def pen(painter, col, radius=1, fuzzy=.6):
    painter.setPen(PNMBrush.makeSpot(LColorf(*col, 1), radius, True) if fuzzy else
                   PNMBrush.makePixel(LColorf(*col, 1)))


def textured_quad(stage, parent, tex, w, h, pos=(0, 0, 0), kind="paper", col=(1, 1, 1)):
    mesh = Mesh()
    ids = [mesh.v((x, 0, z), (0, -1, 0), (*col, 1), (u, v)) for (x, z, u, v) in
           ((-w / 2, -h / 2, 0, 0), (w / 2, -h / 2, 1, 0), (w / 2, h / 2, 1, 1), (-w / 2, h / 2, 0, 1))]
    mesh.tri(ids[0], ids[1], ids[2])
    mesh.tri(ids[0], ids[2], ids[3])
    node = mesh.node("quad")
    node.reparentTo(parent)
    node.setPos(*pos)
    stage.cu.materials.apply(node, kind)
    node.setTexture(TextureStage.getDefault(), tex, 2)
    return node


def wrap(angle):
    return (angle + 180) % 360 - 180


class Dial:
    """Вращение мышью «по кругу» вокруг центра в плоскости лицевой панели."""

    def __init__(self, stage, center):
        self.stage = stage
        self.center = Vec3(*center)
        self.last = None

    def angle(self):
        p = self.stage.cu.on_plane(self.center, (0, -1, 0))
        if p is None:
            return None
        d = p - self.center
        if d.length() < .004:
            return None
        return math.degrees(math.atan2(d.z, d.x))

    def begin(self):
        self.last = self.angle()

    def turn(self):
        """Поворот с прошлого кадра, градусы; по часовой стрелке — положительный."""
        a = self.angle()
        if a is None or self.last is None:
            self.last = a
            return 0.0
        delta = -wrap(a - self.last)
        self.last = a
        return delta


# =================================================================================================
# 1. Пломба через лупу
# =================================================================================================
say({
    "seal_title": ("Пломба · Б секциясы", "Пломба · секция Б"),
    "seal_goal": ("Пломбаны айналдырып, екі бетін де қараңыз. Сымды тартып көріңіз.",
                  "Поверните пломбу и осмотрите обе стороны. Проверьте проволоку."),
    "seal_hover": ("Пломба — тартып айналдыру, басу — қарау", "Пломба — тянуть, чтобы повернуть; нажать — рассмотреть"),
    "wire_hover": ("Сым — тартып көру", "Проволока — потянуть"),
    "tag_hover": ("Бирка", "Бирка"),
    "seal_small": ("Цифрлар тым ұсақ. Дөңгелекпен жақындатыңыз.", "Цифры слишком мелкие. Приблизьте колесом мыши."),
    "seal_edge": ("Пломба қырымен тұр. Айналдырыңыз.", "Пломба повёрнута ребром. Поверните её."),
    "seal_number": ("Нөмір: {n}", "Номер: {n}"),
    "seal_bird": ("Артында: құс, бір қанаты қысқа", "На обороте: птица, одно крыло короче"),
    "seal_wire": ("Сым тартулы, ілмек бүтін", "Проволока тугая, петля цела"),
    "seal_tag": ("Бирка: Б секциясы, 17-К", "Бирка: секция Б, 17-К"),
})


class Seal(Stage):
    fov = 34
    cam = ((-.035, -.34, .0), (-.066, -.016, -.055))
    key_light = ((.16, -.4, .22), (1.0, .88, .7), 2.1)
    zoom = (1.0, .32)

    def __init__(self, cu, step, number="Б-41", **kw):
        super().__init__(cu, step, **kw)
        self.number = number
        self.title, self.goal = t("seal_title"), t("seal_goal")
        self.need("number", "")
        self.need("bird", "")
        self.need("wire", "")
        self.heading = 128.0
        self.spin = 0.0
        self.tug = 0.0

    def build(self, root):
        rnd = random.Random(4)
        wall(self, root, (.34, .37, .36), y=.32)
        steel = (.2, .26, .29)
        # Стойка стеллажа с перфорацией и полка с коробками.
        post = root.attachNewNode("post")
        self.part(post, "metal", lambda m: box(m, (-.16, .03, 0), (.05, .04, .9), steel, .004), uv=8)
        for i in range(12):
            self.part(post, "rubber", lambda m, z=.4 - i * .07: box(m, (-.16, .0095, z), (.012, .001, .028), (.02, .02, .02)))
        self.part(root, "metal", lambda m: box(m, (.2, .1, .29), (.8, .3, .025), steel, .003), uv=8)
        for x in (-.05, .2, .42):
            self.part(root, "card", lambda m, x=x: box(m, (x, .12, .41), (.22, .2, .22), (.62, .5, .36), .004), uv=3)
        # Решётчатая дверь секции.
        door = root.attachNewNode("door")
        self.part(door, "metal", lambda m: box(m, (-.01, .0, -.02), (.028, .028, .85), steel, .003), uv=8)
        def mesh_grid(m):
            for i in range(9):
                tube(m, [(-.0, .0, -.42 + i * .1), (.5, .0, -.42 + i * .1)], .0018, (.3, .33, .34), 5)
            for i in range(6):
                tube(m, [(.04 + i * .09, 0, -.44), (.04 + i * .09, 0, .4)], .0018, (.3, .33, .34), 5)
        self.part(door, "steel", mesh_grid, uv=30)
        # Петли-проушины: одна на стойке, одна на двери.
        hasp = (.45, .47, .46)
        self.part(root, "steel", lambda m: box(m, (-.12, -.003, .02), (.07, .005, .045), hasp, .002), uv=20)
        self.part(root, "steel", lambda m: box(m, (-.035, -.016, .02), (.045, .005, .04), hasp, .002), uv=20)
        for x in (-.15, -.1, -.045, -.022):
            self.part(root, "steel", lambda m, x=x: cylinder(m, .0035, .004, (.5, .5, .48), (x, -.01, .03), "y", 10, .001))
        self.part(root, "steel", lambda m: torus(m, .009, .0022, (.5, .51, .5), (-.084, -.012, .02), "y", 24, 8))
        self.part(root, "steel", lambda m: torus(m, .009, .0022, (.5, .51, .5), (-.058, -.021, .02), "y", 24, 8))
        # Скрученная проволока до пломбы.
        def wire(m):
            top = Vec3(-.072, -.016, .012)
            bottom = Vec3(-.066, -.016, -.04)
            for strand in (0, 1):
                pts = []
                for i in range(30):
                    s = i / 29
                    a = s * 9 * math.pi + strand * math.pi
                    p = top * (1 - s) + bottom * s
                    pts.append(p + Vec3(math.cos(a) * .0013, math.sin(a) * .0013, 0))
                tube(m, pts, .00065, (.62, .6, .55), 5)
            tube(m, [(-.084, -.012, .011), (-.077, -.016, .006), (-.072, -.016, .012)], .0007, (.62, .6, .55), 5)
            tube(m, [(-.058, -.021, .011), (-.065, -.017, .006), (-.072, -.016, .012)], .0007, (.62, .6, .55), 5)
        self.wire = self.item(self.part(root, "steel", wire, uv=40), "wire")
        # Пломба: расплющенный свинцовый диск на оси проволоки.
        self.pivot = root.attachNewNode("seal pivot")
        self.pivot.setPos(-.066, -.016, -.04)
        seal = self.pivot.attachNewNode("seal")
        prof = [(0, -.0047), (.0135, -.0047), (.0165, -.0028), (.0172, 0), (.0166, .003), (.0132, .0046), (0, .0046)]
        self.part(seal, "lead", lambda m: lathe(m, prof, (.44, .45, .46), (0, 0, -.017), "y", 32, (1, 1.06)), uv=40)
        self.part(seal, "lead", lambda m: cylinder(m, .0022, .008, (.4, .41, .42), (0, -.004, -.0005), "y", 12), uv=40)
        self.label(seal, self.number, (0, -.0049, -.0195), .0072, (.62, .62, .6, 1), font="bold")
        self.label(seal, "17-К", (0, -.0049, -.0255), .0033, (.5, .5, .48, 1))
        # Нацарапанная птица на обороте: одно крыло короче.
        def bird(m):
            col = (.62, .62, .6)
            y = .0049
            tube(m, [(-.0075, y, -.014), (-.0035, y, -.0165), (0, y, -.0185)], .00028, col, 4)
            tube(m, [(0, y, -.0185), (.0025, y, -.0168)], .00028, col, 4)
            tube(m, [(-.002, y, -.0195), (0, y, -.0185), (.0015, y, -.0205)], .00028, col, 4)
        back = self.part(seal, "steel", bird, uv=40)
        back.setH(0)
        self.seal = self.item(seal, "seal")
        self.pivot.setH(self.heading)
        # Бирка на верёвочке.
        tag = root.attachNewNode("tag")
        tag.setPos(-.125, -.012, -.035)
        tag.setR(-8)
        self.part(tag, "card", lambda m: box(m, (0, 0, -.03), (.034, .0015, .05), (.74, .66, .5), .001), uv=20)
        self.part(root, "rubber", lambda m: tube(m, bezier((-.15, -.006, .02), (-.125, -.012, -.01), .01, 8), .0006,
                                                   (.55, .5, .4), 4))
        self.label(tag, "СЕКЦ. Б", (0, -.0009, -.022), .0058, BLUE_INK, font="hand")
        self.label(tag, "17-К", (0, -.0009, -.033), .0058, BLUE_INK, font="hand")
        self.item(tag, "tag")
        rnd.random()

    def hover(self, name):
        return {"seal": t("seal_hover"), "wire": t("wire_hover"), "tag": t("tag_hover")}.get(name)

    def grab(self, name, hit):
        if name == "wire":
            self.tug = 1.0
            self.app.audio.play("creak", .2)
            if self.fact("wire", t("seal_wire")):
                self.check()

    def click(self, name, hit):
        if name == "tag":
            self.say(t("seal_tag"))
        elif name == "seal":
            self.inspect()

    def inspect(self):
        facing = math.cos(math.radians(self.pivot.getH()))
        if abs(facing) < .75:
            self.say(t("seal_edge"))
        elif self.cu.distance > .62:
            self.say(t("seal_small"))
        elif facing > 0:
            if self.fact("number", t("seal_number", n=self.number)):
                self.check()
        elif self.fact("bird", t("seal_bird")):
            self.check()

    def drag(self, mouse, delta):
        if self.cu.held == "seal":
            self.heading += delta.x * 330
            self.spin = delta.x * 330 * 30

    def tick(self, dt):
        if self.cu.held != "seal":
            self.heading += self.spin * dt
            self.spin *= max(0, 1 - dt * 4)
        sway = math.sin(self.app.elapsed * 1.7) * 2.5
        self.pivot.setHpr(self.heading + sway, 0, math.sin(self.app.elapsed * 1.1) * 1.5)
        self.tug = max(0.0, self.tug - dt * 2.5)
        self.wire.setZ(-.002 * self.tug * math.sin(self.app.elapsed * 40))

    def check(self):
        if self.all_found():
            self.finished = True


# =================================================================================================
# 2. Самописец в щитовой
# =================================================================================================
say({
    "rec_title": ("Самописец Н-17 · щит бөлмесі", "Самописец Н-17 · щитовая"),
    "rec_goal_first": ("Әйнекті ашып, перо мен лентадағы уақытты оқыңыз. Сағатқа назар аударыңыз.",
                       "Откройте стекло, снимите показание пера и время на ленте. Осмотрите часы."),
    "rec_goal_shift": ("Лентаны тартып, перо нөлге түскен жерді табыңыз да, сол жерді басыңыз.",
                       "Протяните ленту назад, найдите место, где перо падало в ноль, и отметьте его."),
    "latch_hover": ("Ілгек — әйнекті ашу", "Защёлка — открыть стекло"),
    "paper_hover": ("Лента — тарту (жоғары/төмен), басу — белгілеу", "Лента — тянуть вверх/вниз, нажать — отметить"),
    "pen_hover": ("Перо", "Перо"),
    "clock_hover": ("Сағат механизмі", "Часовой механизм"),
    "rec_closed": ("Әйнек жабық.", "Стекло закрыто."),
    "rec_pen": ("Перо: 220 В", "Перо: 220 В"),
    "rec_time": ("Лентадағы уақыт: 23:48", "Время на ленте: 23:48"),
    "rec_clock": ("Сағатқа сым жалғанбаған", "К часам не подведён провод"),
    "rec_gap": ("01:15–01:17 — перо нөлде", "01:15–01:17 — перо в нуле"),
    "rec_flat": ("{time} — сызық 220-да, тегіс.", "{time} — линия ровная, 220."),
    "rec_blank": ("Бұл жерде лента әлі таза.", "Здесь лента ещё чистая."),
})

STRIP = 1.6          # длина ленты, м
MINUTE = .04         # протяжка: 4 см в минуту
PEN_Z = .06


class Recorder(Stage):
    fov = 40
    cam = ((.02, -.8, .0), (0, 0, -.03))
    key_light = ((.32, -.55, .4), (1.0, .9, .74), 2.0)
    zoom = (1.0, .45)

    def __init__(self, cu, step, mode="first", **kw):
        super().__init__(cu, step, **kw)
        self.mode = mode
        self.now = 23 * 60 + 48 if mode == "first" else 24 * 60 + 84
        self.title = t("rec_title")
        self.goal = t("rec_goal_" + mode)
        if mode == "first":
            self.need("pen", "")
            self.need("time", "")
            self.need("clock", "")
        else:
            self.need("gap", "")
        self.open = 0.0
        self.opening = False
        self.scroll = 0.0

    def value(self, minute):
        if self.mode == "shift" and 24 * 60 + 75 <= minute < 24 * 60 + 77:
            return 0.0
        return 220 + 2.2 * math.sin(minute * 1.7) + 1.3 * math.sin(minute * 5.3)

    def clock_text(self, minute):
        minute = int(round(minute)) % (24 * 60)
        return f"{minute // 60:02d}:{minute % 60:02d}"

    def paper_texture(self):
        W, H = 256, 1024

        def draw(image, painter):
            image.fill(.93, .91, .84)
            for v in range(0, 251, 10):
                x = v / 250 * (W - 1)
                c = (.72, .78, .86) if v % 50 else (.52, .6, .74)
                pen(painter, c, 0, False)
                painter.drawLine(x, 0, x, H - 1)
            for k in range(0, 41):
                y = (.17 - (PEN_Z - k * MINUTE)) / STRIP * H
                pen(painter, (.62, .7, .82) if k % 2 else (.45, .55, .72), 0, False)
                painter.drawLine(0, y, W - 1, y)
            pen(painter, (.32, .1, .38), 1)
            last = None
            for py in range(int((.17 - PEN_Z) / STRIP * H), H):
                z = .17 - py / H * STRIP
                minute = self.now - (PEN_Z - z) / MINUTE
                x = self.value(minute) / 250 * (W - 1)
                if last:
                    painter.drawLine(last[0], last[1], x, py)
                last = (x, py)
        return painted((W, H), draw)

    def build(self, root):
        wall(self, root, (.36, .39, .37), y=.14)
        green = (.12, .19, .16)
        case = root.attachNewNode("case")
        self.part(case, "metal", lambda m: box(m, (0, .075, 0), (.46, .012, .58), green, .004))
        for x in (-.224, .224):
            self.part(case, "metal", lambda m, x=x: box(m, (x, 0, 0), (.012, .16, .58), green, .004))
        for z in (-.284, .284):
            self.part(case, "metal", lambda m, z=z: box(m, (0, 0, z), (.46, .16, .012), green, .004))
        front = (lambda m: (box(m, (-.188, -.074, 0), (.072, .012, .58), green, .004),
                            box(m, (.188, -.074, 0), (.072, .012, .58), green, .004),
                            box(m, (0, -.074, .222), (.31, .012, .124), green, .004),
                            box(m, (0, -.074, -.204), (.31, .012, .16), green, .004)))
        self.part(case, "metal", front)
        for x in (-.2, .2):
            for z in (-.26, .26):
                self.part(case, "steel", lambda m, x=x, z=z: lathe(m, [(0, 0), (.007, 0), (.006, -.003), (0, -.004)],
                                                                     (.5, .5, .46), (x, -.08, z), "y", 14))
        self.label(case, "САМОПИСЕЦ  Н-17      220 В  ~  50 Гц", (0, -.0812, .245), .0105, (.72, .7, .6, 1), font="mono")
        self.label(case, "ЗАВОД «ЭЛЕКТРОПРИБОР»  1979", (0, -.0812, .225), .0068, (.55, .55, .48, 1), font="mono")
        # Лента, барабаны, шкала, каретка с пером.
        self.strip = root.attachNewNode("strip")
        quad = textured_quad(self, self.strip, self.paper_texture(), .24, STRIP, (0, -.012, .17 - STRIP / 2),
                             col=(.72, .7, .64))
        self.item(quad, "paper")
        for k in range(1, 40):
            minute = self.now - k
            if minute % 2 == 0:
                z = PEN_Z - k * MINUTE
                self.label(self.strip, self.clock_text(minute), (-.116, -.0135, z + .002), .0075, (.3, .12, .36, 1),
                           align=0)
        for z in (.172, -.128):
            self.part(root, "steel", lambda m, z=z: cylinder(m, .02, .25, (.55, .56, .54), (-.125, .012, z), "x", 24, .002))
        band = root.attachNewNode("scale")
        self.part(band, "plastic", lambda m: box(m, (0, -.038, .138), (.26, .004, .026), (.86, .84, .76), .001))
        for v in range(0, 251, 10):
            x = -.12 + .24 * v / 250
            h = .01 if v % 50 == 0 else .005
            self.part(band, "flat", lambda m, x=x, h=h: box(m, (x, -.0405, .128 + h / 2), (.0008, .0005, h), (.1, .1, .1)))
            if v % 50 == 0:
                self.label(band, str(v), (x, -.0407, .139), .0075, (.12, .1, .1, 1))
        self.part(root, "steel", lambda m: cylinder(m, .0035, .28, (.7, .7, .68), (-.14, -.045, .085), "x", 12))
        self.carriage = root.attachNewNode("carriage")
        self.part(self.carriage, "metal", lambda m: box(m, (0, -.045, .085), (.018, .014, .016), (.18, .2, .2), .002))
        self.part(self.carriage, "plastic", lambda m: tube(m, [(0, -.045, .08), (0, -.03, .07), (0, -.017, PEN_Z + .003)],
                                                            .0018, (.55, .08, .08), 6))
        self.part(self.carriage, "plastic", lambda m: lathe(m, [(0, 0), (.003, .004), (.003, .01), (0, .01)],
                                                             (.6, .1, .12), (0, -.015, PEN_Z - .001), "z", 10))
        self.item(self.carriage, "pen")
        self.carriage.setX(-.12 + .24 * self.value(self.now) / 250)
        # Стекло на петле и защёлка.
        self.door = root.attachNewNode("door")
        self.door.setPos(-.155, -.088, .018)
        frame = (lambda m: (box(m, (.155, 0, .15), (.32, .01, .014), green, .003),
                            box(m, (.155, 0, -.15), (.32, .01, .014), green, .003),
                            box(m, (.0, 0, 0), (.014, .01, .31), green, .003),
                            box(m, (.31, 0, 0), (.014, .01, .31), green, .003)))
        self.part(self.door, "metal", frame)
        glass = self.part(self.door, "glass", lambda m: box(m, (.155, 0, 0), (.3, .003, .29), (.62, .72, .76, .13)))
        glass.hide(NO_SHADOW)
        latch = self.door.attachNewNode("latch")
        self.part(latch, "brass", lambda m: (box(m, (.318, -.008, 0), (.012, .01, .04), (.62, .5, .3), .002),
                                             lathe(m, [(0, 0), (.006, 0), (.006, .008), (0, .011)], (.66, .54, .32),
                                                   (.318, -.013, 0), "y", 14)))
        self.item(latch, "latch")
        for z in (.12, -.12):
            self.part(root, "steel", lambda m, z=z: cylinder(m, .005, .04, (.5, .5, .46), (-.158, -.088, z - .02), "z", 10))
        # Часовой механизм без провода.
        clock = root.attachNewNode("clock")
        self.part(clock, "brass", lambda m: lathe(m, [(0, 0), (.04, 0), (.042, -.006), (.036, -.012), (0, -.012)],
                                                  (.5, .42, .26), (.16, -.08, -.215), "y", 32))
        self.part(clock, "paper", lambda m: cylinder(m, .033, .002, (.88, .86, .78), (.16, -.093, -.215), "y", 32))
        for k in range(12):
            a = math.radians(k * 30)
            self.part(clock, "flat", lambda m, a=a: box(m, (.16 + .028 * math.cos(a), -.0955, -.215 + .028 * math.sin(a)),
                                                        (.003, .0005, .003), (.05, .05, .05)))
        hands = clock.attachNewNode("hands")
        self.part(hands, "flat", lambda m: (box(m, (.16 + .009, -.096, -.215 + .004), (.02, .0005, .002), (.04, .04, .04)),
                                            box(m, (.16 - .002, -.0962, -.215 + .012), (.0018, .0005, .026), (.04, .04, .04))))
        self.part(clock, "rubber", lambda m: (tube(m, [(.16, -.08, -.255), (.165, -.085, -.29), (.17, -.1, -.33),
                                                       (.18, -.11, -.36)], .004, (.05, .05, .05), 8)))
        for k in range(3):
            self.part(clock, "brass", lambda m, k=k: tube(m, [(.18, -.11, -.36), (.176 + k * .004, -.113, -.372)],
                                                           .0008, (.75, .45, .25), 4))
        self.item(clock, "clock")
        self.lamp((0, -.06, .2), (.05, .04, .03), (1, 0, 40))

    def hover(self, name):
        return {"latch": t("latch_hover"), "paper": t("paper_hover"), "pen": t("pen_hover"),
                "clock": t("clock_hover")}.get(name)

    def click(self, name, hit):
        if name == "latch":
            self.opening = not self.opening
            self.app.audio.play("creak", .35)
            return
        if name == "clock":
            if self.mode == "first" and self.fact("clock", t("rec_clock")):
                self.check()
            return
        if name in ("paper", "pen") and self.open < .7:
            self.say(t("rec_closed"))
            return
        if name == "pen":
            if self.mode == "first" and self.fact("pen", t("rec_pen")):
                self.check()
            else:
                self.say(t("rec_pen"))
        elif name == "paper" and hit is not None:
            z = hit.z - self.strip.getZ()
            if z > PEN_Z + .002:
                self.say(t("rec_blank"))
                return
            minute = self.now - (PEN_Z - z) / MINUTE
            if self.mode == "first":
                if minute > self.now - 1.2 and self.fact("time", t("rec_time")):
                    self.check()
                else:
                    self.say(t("rec_flat", time=self.clock_text(minute)))
            elif 24 * 60 + 74.6 <= minute <= 24 * 60 + 77.4:
                if self.fact("gap", t("rec_gap")):
                    self.check()
            else:
                self.say(t("rec_flat", time=self.clock_text(minute)))

    def drag(self, mouse, delta):
        if self.cu.held == "paper" and self.open > .7:
            self.scroll = max(0.0, min(STRIP - .3, self.scroll + delta.y * .25))

    def tick(self, dt):
        target = 1.0 if self.opening else 0.0
        self.open += (target - self.open) * min(1, dt * 4)
        self.door.setH(-108 * self.open)
        self.strip.setZ(self.strip.getZ() + (self.scroll - self.strip.getZ()) * min(1, dt * 10))
        wobble = math.sin(self.app.elapsed * 13) * .0006
        self.carriage.setX(-.12 + .24 * self.value(self.now) / 250 + wobble)

    def check(self):
        if self.all_found():
            self.finished = True

    def solve(self):
        super().solve()
        self.opening = True


# =================================================================================================
# 3. Табель с пропусками
# =================================================================================================
say({
    "board_title": ("Табель · әкімшілік дәліз", "Табель · административный коридор"),
    "board_goal": ("Қалтадағы рұқсатнаманы алып, екі жағын да оқыңыз. Карточканы тышқанмен аударыңыз.",
                   "Достаньте пропуск из кармана и прочитайте обе стороны. Переворачивайте мышью."),
    "board_goal2": ("Алтыншы қалтада енді екі карточка. Екеуін де алып қараңыз.",
                    "В шестом кармане теперь две карточки. Рассмотрите обе."),
    "card_hover": ("Карточка — алу; тартып аудару, басу — оқу", "Карточка — взять; тянуть — перевернуть, нажать — прочитать"),
    "old_hover": ("Ескі карточка", "Старая карточка"),
    "old_card": ("Ескі карточка. 1993 жылғы, сия өшіп қалған.", "Старая карточка 1993 года. Чернила выцвели."),
    "board_pass": ("Рұқсатнама: Алия Сарсен, акустика зертханасы", "Пропуск: Алия Сарсен, лаборатория акустики"),
    "board_back": ("Артында: «Қоңырау шалсам, құс қайда деп сұра»", "На обороте: «Если позвоню, спроси, где птица»"),
    "board_a": ("Бірінші: пальтолы әйел, қабылдау — ертең", "Первая: женщина в пальто, приём — завтра"),
    "board_b": ("Екінші: сіздің бетіңіз, жоғарыдан түсірілген", "Вторая: ваше лицо, снято сверху"),
    "board_date": ("Екі карточкада да күн — ертеңгі", "На обеих карточках дата — завтра"),
    "card_name": ("САРСЕН  АЛИЯ", "САРСЕН  АЛИЯ"),
    "card_role": ("Акустика зертханасы", "Лаборатория акустики"),
    "card_me": ("АУЫСЫМ  №17", "СМЕНА  №17"),
    "card_me_role": ("Күзет қызметі · қабылдау: ертең", "Караульная служба · приём: завтра"),
    "card_back": ("Қоңырау шалсам,\nқұс қайда деп сұра.\n— А.", "Если позвоню,\nспроси, где птица.\n— А."),
    "card_date": ("Қабылданды:\nертең, 06:00", "Принят(а):\nзавтра, 06:00"),
})


def photo_woman(image, painter):
    image.fill(.42, .45, .47)
    for k in range(60):
        pen(painter, (.38 + k * .002, .41, .43), 0, False)
        painter.drawLine(0, k * 2, 127, k * 2)
    painter.setFill(PNMBrush.makePixel(LColorf(.13, .14, .17, 1)))
    painter.setPen(PNMBrush.makeTransparent())
    painter.drawRectangle(18, 96, 110, 160)
    painter.drawRectangle(34, 78, 94, 100)
    painter.setPen(PNMBrush.makeSpot(LColorf(.2, .17, .15, 1), 23, True))
    painter.drawPoint(64, 50)
    painter.setPen(PNMBrush.makeSpot(LColorf(.62, .54, .48, 1), 17, True))
    painter.drawPoint(64, 56)
    painter.setPen(PNMBrush.makeSpot(LColorf(.55, .5, .46, 1), 6, True))
    painter.drawLine(44, 84, 56, 100)
    painter.drawLine(84, 84, 72, 100)


def photo_above(image, painter):
    image.fill(.2, .22, .22)
    painter.setPen(PNMBrush.makeTransparent())
    painter.setFill(PNMBrush.makePixel(LColorf(.33, .3, .26, 1)))
    painter.drawRectangle(0, 92, 127, 160)
    painter.setFill(PNMBrush.makePixel(LColorf(.55, .7, .66, 1)))
    painter.drawRectangle(12, 100, 40, 118)
    painter.drawRectangle(52, 100, 80, 118)
    painter.setPen(PNMBrush.makeSpot(LColorf(.1, .1, .12, 1), 26, True))
    painter.drawPoint(70, 70)
    painter.setPen(PNMBrush.makeSpot(LColorf(.06, .05, .05, 1), 15, True))
    painter.drawPoint(72, 58)
    painter.setPen(PNMBrush.makeSpot(LColorf(.5, .44, .4, 1), 5, True))
    painter.drawPoint(64, 64)


class Board(Stage):
    fov = 40
    cam = ((0, -.7, .02), (0, 0, .02))
    key_light = ((-.25, -1.05, .6), (1.0, .9, .76), 1.9)
    zoom = (1.0, .55)
    READ = Point3(0, -.42, .02)

    def __init__(self, cu, step, variant="first", **kw):
        super().__init__(cu, step, **kw)
        self.variant = variant
        self.title = t("board_title")
        self.goal = t("board_goal" if variant == "first" else "board_goal2")
        if variant == "first":
            self.need("pass", "")
            self.need("back", "")
        else:
            self.need("a", "")
            self.need("b", "")
            self.need("date", "")
        self.cards = []
        self.reading = None

    def pocket(self, i):
        r, c = divmod(i, 5)
        return -.28 + .14 * c, .2 - .135 * r

    def card(self, root, i, front, back, photo, offset=0.0, old=False):
        x, z = self.pocket(i)
        node = root.attachNewNode(f"card{len(self.cards)}")
        home = Point3(x + offset, .004 - offset * .2, z - .005 + offset * .3)
        node.setPos(home)
        node.setR(offset * 40)
        tone = (.78, .72, .58) if old else (.9, .88, .8)
        self.part(node, "paper", lambda m: box(m, (0, 0, 0), (.088, .0022, .128), tone, .0008), uv=10)
        if old:
            self.label(node, front, (0, -.0013, .03), .0075, (.4, .36, .38, 1), font="hand", wrap=10)
        else:
            self.part(node, "flat", lambda m: box(m, (0, -.0012, .049), (.088, .0004, .012), (.45, .1, .08)))
            self.label(node, "ҚАРАУЫЛ · 17-К", (0, -.0016, .046), .0055, (.92, .9, .84, 1), font="bold")
            textured_quad(self, node, painted((128, 160), photo), .036, .045, (-.02, -.0014, .012))
            self.label(node, front[0], (.003, -.0014, .024), .0058, INK, font="bold", align=0)
            self.label(node, front[1], (.003, -.0014, .014), .0045, INK, align=0, wrap=9)
            self.label(node, "№ 0" + str(600 + i * 7 + len(self.cards)), (.003, -.0014, -.004), .005, BLUE_INK,
                       font="mono", align=0)
            self.part(node, "flat", lambda m: box(m, (.022, -.0012, -.04), (.035, .0004, .0006), (.2, .2, .3)))
            self.label(node, back, (0, .0016, .03), .0072, BLUE_INK, h=180, font="hand", wrap=11)
        self.item(node, f"card{len(self.cards)}" if not old else f"old{len(self.cards)}")
        self.cards.append({"node": node, "home": home, "heading": 0.0, "old": old, "r": offset * 40})
        return node

    def build(self, root):
        wall(self, root, (.5, .5, .44), y=.05, size=(2.2, 1.6))
        wood = (.38, .26, .16)
        self.part(root, "wood", lambda m: box(m, (0, .03, 0), (.76, .03, .62), wood, .008), uv=3)
        self.part(root, "wood", lambda m: (box(m, (0, .0, .3), (.78, .05, .03), (.3, .2, .12), .006),
                                           box(m, (0, .0, -.3), (.78, .05, .03), (.3, .2, .12), .006)), uv=3)
        self.part(root, "brass", lambda m: box(m, (0, -.003, .265), (.2, .004, .028), (.62, .5, .28), .002))
        self.label(root, "ТАБЕЛЬ  ·  ПОСТ 17", (0, -.0055, .261), .011, (.15, .12, .08, 1), font="bold")
        for i in range(20):
            x, z = self.pocket(i)
            self.part(root, "brass", lambda m, x=x, z=z: (box(m, (x, -.006, z - .045), (.112, .008, .05), (.48, .44, .36), .002),
                                                          box(m, (x - .056, .0, z - .045), (.004, .02, .05), (.4, .36, .3)),
                                                          box(m, (x + .056, .0, z - .045), (.004, .02, .05), (.4, .36, .3))))
            self.label(root, str(i + 1), (x, -.0106, z - .052), .014, (.14, .12, .1, 1), font="bold")
        if self.variant == "first":
            self.card(root, 5, (t("card_name"), t("card_role")), t("card_back"), photo_woman)
        else:
            self.card(root, 5, (t("card_name"), t("card_role")), t("card_date"), photo_woman, -.006)
            self.card(root, 5, (t("card_me"), t("card_me_role")), t("card_date"), photo_above, .008)
        for i, name in ((1, "Б. Омаров\n1993"), (8, "Т. Ли\n1992"), (13, "К. Жанова\n1993"), (17, "—\n1994")):
            self.card(root, i, name, "", None, 0.0, old=True)
        self.lamp((0, -.3, .45), (.05, .05, .045), (1, 0, 8))

    def hover(self, name):
        if name and name.startswith("old"):
            return t("old_hover")
        if name and name.startswith("card"):
            return t("card_hover")
        return None

    def card_of(self, name):
        if name and name.startswith("card"):
            index = int(name[4:])
            if index < len(self.cards) and not self.cards[index]["old"]:
                return index
        return None

    def click(self, name, hit):
        if name and name.startswith("old"):
            self.say(t("old_card"))
            return
        index = self.card_of(name)
        if index is None:
            if self.reading is not None:
                self.reading = None
                self.app.audio.play("contact", .25)
            return
        if self.reading != index:
            self.reading = index
            self.cards[index]["heading"] = 0.0
            self.app.audio.play("creak", .15)
            return
        card = self.cards[index]
        front = math.cos(math.radians(card["heading"])) > .6
        back = math.cos(math.radians(card["heading"])) < -.6
        if self.variant == "first":
            if front:
                self.fact("pass", t("board_pass"))
            elif back:
                self.fact("back", t("board_back"))
        else:
            if front:
                self.fact("a" if index == 0 else "b", t("board_a" if index == 0 else "board_b"))
            elif back:
                self.fact("date", t("board_date"))
        if self.all_found():
            self.finished = True

    def drag(self, mouse, delta):
        index = self.card_of(self.cu.held)
        if index is not None and index == self.reading:
            self.cards[index]["heading"] += delta.x * 300

    def tick(self, dt):
        k = min(1, dt * 7)
        for i, card in enumerate(self.cards):
            node = card["node"]
            if i == self.reading:
                target, scale, h, r = self.READ + Vec3(0, 0, 0), 1.0, card["heading"], 0
            else:
                target, scale, h, r = card["home"], 1.0, 0, card["r"]
                card["heading"] = 0.0
            node.setPos(node.getPos() + (Point3(target) - node.getPos()) * k)
            node.setH(node.getH() + (h - node.getH()) * k)
            node.setR(node.getR() + (r - node.getR()) * k)


# =================================================================================================
# 4. Оптический счётчик С-2
# =================================================================================================
say({
    "sensor_title": ("Оптикалық есептегіш С-2", "Оптический счётчик С-2"),
    "sensor_goal": ("Есептегішті оқыңыз. Қақпақтың бұрандаларын бұрап алып, перфолентаны тартып шығарыңыз.",
                    "Снимите показание. Выкрутите винты крышки и вытяните перфоленту."),
    "screw_hover": ("Бұранда — сағат тіліне қарсы бұрау", "Винт — крутить против часовой"),
    "cover_hover": ("Қақпақ", "Крышка"),
    "counter_hover": ("Есептегіш терезесі", "Окошко счётчика"),
    "tape_hover": ("Перфолента — төмен тарту", "Перфолента — тянуть вниз"),
    "screws_left": ("Қақпақ бұрандалармен бекітілген.", "Крышка прикручена винтами."),
    "sensor_counter": ("Есептегіш: 0000", "Счётчик: 0000"),
    "sensor_tape": ("Таспада бір де тесік жоқ", "В ленте нет ни одного отверстия"),
})


class Sensor(Stage):
    fov = 40
    cam = ((.02, -.74, -.02), (0, 0, -.06))
    key_light = ((.35, -.5, .45), (1.0, .9, .75), 2.0)
    zoom = (1.0, .5)

    def __init__(self, cu, step, **kw):
        super().__init__(cu, step, **kw)
        self.title, self.goal = t("sensor_title"), t("sensor_goal")
        self.need("counter", "")
        self.need("tape", "")
        self.screws = []
        self.cover_open = 0.0
        self.opening = False
        self.tape_len = .02

    def build(self, root):
        wall(self, root, (.44, .46, .42), y=.07, size=(2, 1.6))
        cream = (.6, .58, .5)
        self.part(root, "metal", lambda m: box(m, (0, 0, 0), (.25, .1, .32), cream, .01))
        self.part(root, "rubber", lambda m: lathe(m, [(0, 0), (.028, 0), (.03, -.01), (.03, -.05), (.024, -.052),
                                                      (.016, -.045), (0, -.045)], (.04, .04, .04), (-.06, -.05, .11), "y", 30))
        self.part(root, "glass", lambda m: cylinder(m, .017, .003, (.2, .3, .35, .6), (-.06, -.098, .11), "y", 24))
        lamp = self.part(root, "plastic", lambda m: lathe(m, [(0, 0), (.012, 0), (.012, -.006), (.009, -.014), (0, -.017)],
                                                          (.3, 1, .45), (.07, -.05, .115), "y", 20))
        self.glow(lamp, (.35, 1.2, .5))
        self.part(root, "steel", lambda m: torus(m, .013, .0025, (.6, .6, .56), (.07, -.052, .115), "y", 24, 8))
        self.lamp((.07, -.09, .115), (.02, .12, .04), (1, 0, 300))
        # Окошко с барабанами цифр.
        self.part(root, "rubber", lambda m: (box(m, (0, -.06, .03), (.14, .022, .006), (.05, .05, .05), .002),
                                             box(m, (0, -.06, -.002), (.14, .022, .006), (.05, .05, .05), .002),
                                             box(m, (-.067, -.06, .014), (.006, .022, .038), (.05, .05, .05), .002),
                                             box(m, (.067, -.06, .014), (.006, .022, .038), (.05, .05, .05), .002)))
        counter = root.attachNewNode("counter")
        for i in range(4):
            x = -.042 + .028 * i
            self.part(counter, "plastic", lambda m, x=x: cylinder(m, .015, .024, (.85, .84, .78), (x - .012, -.054, .014), "x", 24))
            self.label(counter, "0", (x, -.0695, .009), .017, (.05, .05, .05, 1), font="mono")
        self.part(root, "glass", lambda m: box(m, (0, -.072, .014), (.13, .002, .032), (.6, .7, .75, .12))).hide(NO_SHADOW)
        self.item(counter, "counter")
        self.label(root, "С-2      ЛИНИЯ ВХОДА", (0, -.0505, .07), .0085, (.18, .17, .14, 1), font="mono")
        # Крышка механизма на петле снизу и два винта.
        self.cover = root.attachNewNode("cover")
        self.cover.setPos(0, -.054, -.15)
        self.part(self.cover, "metal", lambda m: box(m, (0, 0, .062), (.21, .008, .12), (.5, .52, .5), .004))
        self.label(self.cover, "НЕ ВСКРЫВАТЬ", (0, -.0045, .09), .009, (.45, .1, .08, 1), font="bold")
        self.item(self.cover, "cover")
        for i, x in enumerate((-.085, .085)):
            screw = root.attachNewNode(f"screw{i}")
            screw.setPos(x, -.058, -.04)
            self.part(screw, "steel", lambda m: lathe(m, [(0, 0), (.0085, 0), (.0085, -.002), (.006, -.0045), (0, -.005)],
                                                      (.62, .62, .58), (0, 0, 0), "y", 24))
            self.part(screw, "rubber", lambda m: box(m, (0, -.0045, 0), (.013, .002, .0018), (.08, .08, .08)))
            self.item(screw, f"screw{i}")
            self.screws.append({"node": screw, "turned": 0.0, "out": False, "fall": 0.0, "x": x,
                                "dial": Dial(self, (x, -.058, -.04))})
        # Механизм внутри: катушка, перфоратор, лента.
        self.part(root, "rubber", lambda m: box(m, (0, -.02, -.09), (.2, .05, .11), (.08, .08, .08), .004))
        self.part(root, "paper", lambda m: cylinder(m, .026, .04, (.88, .86, .78), (-.02, -.035, -.075), "x", 28, .002))
        self.part(root, "steel", lambda m: box(m, (.05, -.04, -.08), (.03, .02, .03), (.4, .42, .42), .003))
        self.tape = root.attachNewNode("tape")
        self.tape.setPos(0, -.05, -.1)
        self.part(self.tape, "paper", lambda m: box(m, (0, 0, -.11), (.035, .0012, .22), (.86, .84, .76)), uv=20)
        for k in range(13):
            self.part(self.tape, "flat", lambda m, k=k: cylinder(m, .0012, .0014, (.05, .05, .05),
                                                                 (0, -.0013, -.006 - k * .016), "y", 8))
        self.item(self.tape, "tape")
        self.tape_clip = root.attachNewNode("tape clip")

    def hover(self, name):
        if name and name.startswith("screw"):
            return t("screw_hover")
        return {"cover": t("cover_hover"), "counter": t("counter_hover"), "tape": t("tape_hover")}.get(name)

    def grab(self, name, hit):
        if name and name.startswith("screw"):
            self.screws[int(name[5:])]["dial"].begin()
        elif name == "tape" and hit is not None:
            self.pull = (hit.z, self.tape_len)

    def click(self, name, hit):
        if name == "counter":
            if self.fact("counter", t("sensor_counter")):
                self.check()
        elif name == "cover":
            if any(not s["out"] for s in self.screws):
                self.say(t("screws_left"))
            elif not self.opening:
                self.opening = True
                self.app.audio.play("creak", .4)

    def drag(self, mouse, delta):
        held = self.cu.held
        if held and held.startswith("screw"):
            screw = self.screws[int(held[5:])]
            if screw["out"]:
                return
            screw["turned"] = max(0.0, screw["turned"] - screw["dial"].turn())
            if screw["turned"] > 720:
                screw["out"] = True
                self.app.audio.play("contact", .5)
        elif held == "tape" and self.cover_open > .8 and getattr(self, "pull", None):
            p = self.cu.on_plane((0, -.05, 0), (0, -1, 0))       # лента идёт за курсором
            if p is not None:
                self.tape_len = max(.02, min(.2, self.pull[1] + self.pull[0] - p.z))
            if self.tape_len > .1 and self.fact("tape", t("sensor_tape")):
                self.check()

    def tick(self, dt):
        for screw in self.screws:
            node = screw["node"]
            node.setR(-screw["turned"])
            if screw["out"]:
                screw["fall"] += dt
                node.setPos(screw["x"], -.058 - .02 - screw["fall"] * .05, -.04 - screw["fall"] ** 2 * 2.5)
                if screw["fall"] > .8:
                    node.hide()
            else:
                node.setY(-.058 - screw["turned"] / 720 * .006)
        target = 1.0 if self.opening else 0.0
        self.cover_open += (target - self.cover_open) * min(1, dt * 3)
        self.cover.setP(112 * self.cover_open)
        self.tape.setZ(.06 - self.tape_len)
        self.tape.setY(-.05 if self.cover_open > .5 else -.03)

    def check(self):
        if self.all_found():
            self.finished = True

    def solve(self):
        super().solve()
        for screw in self.screws:
            screw["out"] = True


# =================================================================================================
# 5. Рубильники щита Р-04
# =================================================================================================
say({
    "panel_title": ("Р-04 қалқаны · рубильниктер", "Щит Р-04 · рубильники"),
    "panel_goal": ("Сызбаға сүйеніп, тізбектерді бір-бірден ауыстырыңыз. Тұтқаны тышқанмен тартыңыз.",
                   "По схеме переключите цепи по одной. Тяните рукоятку мышью."),
    "panel_urgent": ("Рет: {order}. Асығыңыз: қуат азайып жатыр.", "Порядок: {order}. Скорее: резерв тает."),
    "lever_hover": ("{name} — тұтқа", "{name} — рукоятка"),
    "scheme_hover": ("Сызба", "Схема"),
    "panel_trip": ("Автомат түсті. Барлық тізбек бастапқы күйге қайтты.", "Сработал автомат. Цепи вернулись в исходное положение."),
    "panel_step": ("{n}. {name}", "{n}. {name}"),
})


class Panel(Stage):
    fov = 40
    cam = ((.0, -.86, .06), (0, 0, .03))
    key_light = ((.15, -1.0, .32), (.9, .92, 1.0), 2.6)
    zoom = (1.0, .55)

    def __init__(self, cu, step, **kw):
        super().__init__(cu, step, **kw)
        self.words = list(step.get("buttons") or ["СЕТЬ", "АРХИВ", "РЕЗЕРВ"])
        self.order = list(step.get("puzzle") or ["РЕЗЕРВ", "СЕТЬ", "АРХИВ"])
        self.title, self.goal = t("panel_title"), t("panel_goal")
        if kw.get("urgent"):                # «Последний час»: порядок игрок уже знает, напоминаем коротко
            self.goal = t("panel_urgent", order=", ".join(self.order))
        self.initial = [w != self.order[0] for w in self.words]       # вкл = True
        self.state = list(self.initial)
        self.angle = [0.0 if on else 110.0 for on in self.initial]
        self.done = []
        self.trip = 0.0
        for i in range(len(self.order)):
            self.need(f"s{i}", "")

    def build(self, root):
        wall(self, root, (.3, .32, .3), y=.09, size=(2, 1.6))
        grey = (.34, .37, .35)
        self.part(root, "metal", lambda m: box(m, (0, .06, 0), (.8, .02, .7), grey, .005))
        for x in (-.4, .4):
            self.part(root, "metal", lambda m, x=x: box(m, (x, 0, 0), (.02, .14, .7), grey, .004))
        self.part(root, "metal", lambda m: box(m, (0, 0, .35), (.8, .14, .02), grey, .004))
        self.part(root, "rubber", lambda m: [tube(m, bezier((-.38, .03, .3 - k * .012), (.38, .03, .28 - k * .01), .02),
                                                      .007, ((.1, .1, .1), (.4, .08, .06), (.1, .12, .3))[k % 3], 8)
                                                 for k in range(5)])
        self.levers = []
        for i, word in enumerate(self.words):
            x = -.2 + .2 * i
            self.part(root, "plastic", lambda m, x=x: box(m, (x, .035, -.01), (.13, .03, .32), (.2, .11, .07), .006))
            for z in (-.11, .11):
                self.part(root, "plastic", lambda m, x=x, z=z: lathe(m, [(0, 0), (.016, 0), (.016, -.02), (.012, -.024),
                                                                         (.014, -.028), (.012, -.032), (0, -.032)],
                                                                     (.82, .8, .74), (x, .02, z), "y", 20))
                for dx in (-.012, .012):
                    self.part(root, "brass", lambda m, x=x, z=z, dx=dx: box(m, (x + dx, -.022, z + (.012 if z > 0 else 0)),
                                                                             (.004, .03, .04), (.74, .5, .28), .001))
            pivot = root.attachNewNode(f"lever{i}")
            pivot.setPos(x, -.025, -.11)
            blade = pivot.attachNewNode("blade")
            self.part(blade, "steel", lambda m: (box(m, (-.009, 0, .11), (.005, .006, .23), (.62, .62, .6), .001),
                                                 box(m, (.009, 0, .11), (.005, .006, .23), (.62, .62, .6), .001),
                                                 box(m, (0, -.004, .2), (.03, .006, .014), (.55, .55, .52), .002)))
            self.part(blade, "rubber", lambda m: lathe(m, [(0, 0), (.011, 0), (.013, -.01), (.012, -.03), (.014, -.045),
                                                           (.012, -.06), (.008, -.068), (0, -.07)],
                                                       (.05, .05, .05), (0, -.006, .2), "y", 24))
            self.part(pivot, "steel", lambda m: cylinder(m, .006, .04, (.6, .6, .58), (-.02, 0, 0), "x", 12))
            self.item(pivot, f"lever{i}")
            pivot.setP(self.angle[i])
            self.levers.append(pivot)
            self.part(root, "plastic", lambda m, x=x: box(m, (x, -.003, .2), (.12, .006, .035), (.86, .85, .8), .003))
            self.label(root, word, (x, -.0065, .193), .014, (.55, .08, .06, 1), font="bold")
        # Вольтметр.
        self.part(root, "metal", lambda m: lathe(m, [(0, 0), (.055, 0), (.057, -.008), (.052, -.02), (0, -.02)],
                                                 (.1, .1, .1), (.29, .03, .16), "y", 32))
        self.part(root, "paper", lambda m: cylinder(m, .046, .002, (.9, .88, .8), (.29, .008, .16), "y", 32))
        for k in range(11):
            a = math.radians(210 - k * 24)
            self.part(root, "flat", lambda m, a=a: box(m, (.29 + .038 * math.cos(a), .0055, .16 + .038 * math.sin(a)),
                                                       (.0025, .0005, .0025), (.05, .05, .05)))
        self.label(root, "V", (.29, .0052, .135), .012, (.1, .1, .1, 1), font="bold")
        self.needle = root.attachNewNode("needle")
        self.needle.setPos(.29, .004, .16)
        self.part(self.needle, "flat", lambda m: box(m, (0, 0, .018), (.0018, .0006, .036), (.6, .05, .05)))
        self.part(root, "glass", lambda m: cylinder(m, .047, .002, (.7, .75, .8, .1), (.29, -.0, .16), "y", 32)).hide(NO_SHADOW)
        # Схема на двери (текст шага «Схема Р-04»).
        from night import NIGHT
        scheme = next((s["body"] for s in NIGHT if s["id"] == "plan-scheme"), "")
        sheet = root.attachNewNode("scheme")
        sheet.setPos(-.33, .0, .05)
        sheet.setR(2)
        self.part(sheet, "paper", lambda m: box(m, (0, 0, 0), (.1, .002, .2), (.86, .84, .74), .0005), uv=12)
        self.label(sheet, "Р-04", (0, -.0015, .08), .012, INK, font="bold")
        self.label(sheet, scheme, (-.044, -.0015, .062), .0052, BLUE_INK, align=0, wrap=16)
        for z in (-.095, .095):
            self.part(sheet, "plastic", lambda m, z=z: box(m, (0, -.0016, z), (.05, .0004, .016), (.75, .7, .5, .8)))
        self.item(sheet, "scheme")
        self.spark = self.lamp((0, -.1, .1), (0, 0, 0), (1, 0, 20))

    def hover(self, name):
        if name and name.startswith("lever"):
            return t("lever_hover", name=self.words[int(name[5:])])
        if name == "scheme":
            return t("scheme_hover")
        return None

    def click(self, name, hit):
        if name == "scheme":
            self.cu.distance = .6

    def drag(self, mouse, delta):
        held = self.cu.held
        if held and held.startswith("lever") and self.trip <= 0:
            i = int(held[5:])
            self.angle[i] = max(0.0, min(110.0, self.angle[i] - delta.y * 360))

    def let_go(self, name):
        if not (name and name.startswith("lever")) or self.trip > 0:
            return
        i = int(name[5:])
        on = self.angle[i] < 55
        self.angle[i] = 0.0 if on else 110.0
        if on == self.state[i]:
            return
        self.state[i] = on
        self.app.audio.play("slam", .35)
        word = self.words[i]
        if len(self.done) < len(self.order) and word == self.order[len(self.done)] and word not in self.done:
            self.done.append(word)
            self.fact(f"s{len(self.done) - 1}", t("panel_step", n=len(self.done), name=word))
            if len(self.done) == len(self.order):
                self.finished = True
        else:
            self.trip = 1.0
            self.app.audio.play("static", .55)
            self.say(t("panel_trip"))
            self.done = []
            for f in self.facts:
                f[2] = False
            self.cu.refresh()

    def tick(self, dt):
        if self.trip > 0:
            self.trip -= dt
            flash = max(0.0, self.trip - .7) * 3.3
            self.spark.node().setColor(Vec4(.8 * flash, .9 * flash, 1.4 * flash, 1))
            if self.trip <= 0:
                self.state = list(self.initial)
                self.angle = [0.0 if on else 110.0 for on in self.initial]
        for i, lever in enumerate(self.levers):
            lever.setP(lever.getP() + (self.angle[i] - lever.getP()) * min(1, dt * 14))
        live = any(self.state)
        target = 220 if live else 0
        shake = math.sin(self.app.elapsed * 23) * 2 if live else 0
        self.needle.setR(-120 + 240 * target / 250 + shake)

    def solve(self):
        super().solve()
        self.done = list(self.order)


# =================================================================================================
# 6. Коллектор: задвижка и табличка
# =================================================================================================
say({
    "valve_title": ("Коллектор · техникалық жертөле", "Коллектор · технический подвал"),
    "valve_goal": ("Қысым жасыл аймаққа келгенше маховикті сағат тіліне қарсы бұраңыз. Сосын тақтайшаны тазалаңыз.",
                   "Откройте задвижку против часовой, пока стрелка не встанет в зелёную зону. Потом очистите табличку."),
    "wheel_hover": ("Маховик — айналдыра тарту", "Маховик — крутить по кругу"),
    "plate_hover": ("Тақтайша — ысқылап тазалау", "Табличка — тереть, чтобы очистить"),
    "gauge_hover": ("Манометр", "Манометр"),
    "valve_over": ("Тым көп! Құбыр ысылдап тұр — сәл жабыңыз.", "Слишком много! Труба шипит — прикройте."),
    "valve_knocks": ("Құбырдан көше шуы. Сосын — үш соққы", "Из трубы шум улицы. Потом — три стука"),
    "valve_plate": ("Тақтайшада: регистратор жолдарының реті", "На табличке: порядок дорожек регистратора"),
})


def gauge_face(image, painter):
    image.fill(.9, .88, .8)
    cx = cy = 128
    for k in range(0, 41):
        a = math.radians(210 - k * 6)
        r0 = 100 if k % 5 else 88
        pen(painter, (.08, .08, .08), 1 if k % 5 else 2)
        painter.drawLine(cx + r0 * math.cos(a), cy - r0 * math.sin(a), cx + 112 * math.cos(a), cy - 112 * math.sin(a))
    for lo, hi, col in ((.58, .72, (.15, .55, .2)), (.9, 1.0, (.75, .1, .08))):
        for k in range(int(lo * 120), int(hi * 120)):
            a = math.radians(210 - k * 2)
            pen(painter, col, 2)
            painter.drawLine(cx + 74 * math.cos(a), cy - 74 * math.sin(a), cx + 84 * math.cos(a), cy - 84 * math.sin(a))


class Valve(Stage):
    fov = 42
    cam = ((.03, -.8, .14), (.02, 0, .03))
    key_light = ((-.4, -.45, .45), (1.0, .62, .38), 2.4)
    fill = (.05, .08, .1)
    zoom = (1.0, .55)

    def __init__(self, cu, step, **kw):
        super().__init__(cu, step, **kw)
        self.title, self.goal = t("valve_title"), t("valve_goal")
        self.need("knocks", "")
        self.need("plate", "")
        self.turned = 0.0
        self.pressure = 0.0
        self.hold = 0.0
        self.grime = 1.0
        self.hiss = 0.0
        self.dial = Dial(self, (0, -.075, 0))
        from night import NIGHT
        splice = next((s for s in NIGHT if s["id"] == "tape-splice"), {})
        self.tracks = list(splice.get("puzzle") or ["НАРУЖНЫЙ", "ВНУТРЕННИЙ", "ОБРАТНЫЙ"])

    def build(self, root):
        wall(self, root, (.26, .27, .25), y=.22, size=(2.4, 1.8))
        rust = (.42, .3, .22)
        self.part(root, "rust", lambda m: cylinder(m, .07, 1.6, rust, (-.8, .12, -.2), "x", 32, .004), uv=4)
        for x in (-.32, .36):
            self.part(root, "rust", lambda m, x=x: cylinder(m, .1, .03, (.34, .25, .19), (x, .12, -.2), "x", 32, .004), uv=4)
            for k in range(8):
                a = 2 * math.pi * k / 8
                self.part(root, "steel", lambda m, x=x, a=a: cylinder(m, .009, .05, (.36, .32, .28),
                                                                       (x - .01, .12 + .085 * math.cos(a), -.2 + .085 * math.sin(a)), "x", 8))
        self.part(root, "rust", lambda m: cylinder(m, .045, .16, rust, (0, .12, -.2), "z", 28), uv=4)
        self.part(root, "rust", lambda m: lathe(m, [(0, -.06), (.06, -.06), (.085, -.02), (.085, .03), (.05, .07), (0, .07)],
                                                (.3, .24, .2), (0, .1, 0), "y", 32), uv=4)
        self.part(root, "rust", lambda m: cylinder(m, .03, .1, (.32, .26, .2), (0, .02, 0), "y", 24, .004), uv=4)
        self.part(root, "steel", lambda m: cylinder(m, .009, .14, (.55, .52, .48), (0, -.09, 0), "y", 12))
        self.wheel = root.attachNewNode("wheel")
        self.wheel.setPos(0, -.075, 0)
        red = (.42, .07, .05)
        self.part(self.wheel, "metal", lambda m: torus(m, .095, .011, red, (0, 0, 0), "y", 48, 12))
        for k in range(5):
            a = 2 * math.pi * k / 5 + .3
            self.part(self.wheel, "metal", lambda m, a=a: tube(m, [(.02 * math.cos(a), 0, .02 * math.sin(a)),
                                                                   (.09 * math.cos(a), 0, .09 * math.sin(a))], .0065, red, 8))
        self.part(self.wheel, "metal", lambda m: lathe(m, [(0, -.012), (.024, -.012), (.026, 0), (.024, .012), (0, .012)],
                                                       red, (0, 0, 0), "y", 24))
        self.part(self.wheel, "steel", lambda m: lathe(m, [(0, 0), (.01, 0), (.01, -.006), (.006, -.01), (0, -.01)],
                                                       (.6, .58, .54), (0, -.012, 0), "y", 6))
        self.item(self.wheel, "wheel")
        # Манометр на отводе.
        self.part(root, "rust", lambda m: cylinder(m, .014, .36, rust, (.26, .1, -.2), "z", 16))
        self.part(root, "brass", lambda m: lathe(m, [(0, .03), (.062, .03), (.066, .02), (.066, -.01), (.06, -.016), (0, -.016)],
                                                 (.55, .42, .22), (.26, .07, .19), "y", 40))
        textured_quad(self, root, painted((256, 256), gauge_face), .11, .11, (.26, .052, .19))
        for k, v in enumerate(("0", "2", "4", "6", "8", "10")):
            a = math.radians(210 - k * 48)
            self.label(root, v, (.26 + .032 * math.cos(a), .0508, .19 + .032 * math.sin(a) - .003), .0075, (.08, .08, .08, 1))
        self.label(root, "кгс/см²", (.26, .0508, .165), .0055, (.1, .1, .1, 1))
        self.needle = root.attachNewNode("needle")
        self.needle.setPos(.26, .049, .19)
        self.part(self.needle, "flat", lambda m: (box(m, (0, 0, .02), (.0025, .0008, .045), (.08, .08, .08)),
                                                 cylinder(m, .004, .002, (.1, .1, .1), (0, -.001, 0), "y", 12)))
        self.part(root, "glass", lambda m: cylinder(m, .058, .002, (.7, .75, .8, .1), (.26, .046, .19), "y", 32)).hide(NO_SHADOW)
        self.item(self.needle, "gauge")
        # Латунная табличка со схемой дорожек под слоем копоти.
        plate = root.attachNewNode("plate")
        plate.setPos(-.25, .1, .1)
        self.part(plate, "brass", lambda m: box(m, (0, 0, 0), (.2, .006, .11), (.6, .48, .26), .002))
        for x in (-.09, .09):
            for z in (-.045, .045):
                self.part(plate, "steel", lambda m, x=x, z=z: lathe(m, [(0, 0), (.004, 0), (.003, -.002), (0, -.0025)],
                                                                     (.4, .36, .3), (x, -.003, z), "y", 10))
        self.label(plate, "СХЕМА ДОРОЖЕК  Р-17", (0, -.0034, .033), .0085, (.18, .12, .05, 1), font="bold")
        for k, word in enumerate(self.tracks):
            self.label(plate, f"{k + 1}  —  {word}", (-.07, -.0034, .01 - k * .019), .0095, (.18, .12, .05, 1), align=0)
        self.dirt = self.part(plate, "rust", lambda m: box(m, (0, -.0045, 0), (.19, .001, .1), (.09, .07, .05)), uv=10)
        self.dirt.setTransparency(TransparencyAttrib.MAlpha)
        self.dirt.hide(NO_SHADOW)
        self.item(plate, "plate")
        self.part(root, "steel", lambda m: (box(m, (-.25, .16, .1), (.02, .12, .02), (.3, .3, .28), .003)))
        self.lamp((-.1, -.2, .3), (.06, .04, .025), (1, 0, 10))

    def hover(self, name):
        return {"wheel": t("wheel_hover"), "plate": t("plate_hover"), "gauge": t("gauge_hover")}.get(name)

    def grab(self, name, hit):
        if name == "wheel":
            self.dial.begin()

    def drag(self, mouse, delta):
        if self.cu.held == "wheel":
            turn = self.dial.turn()
            self.turned = max(0.0, min(800.0, self.turned - turn))
        elif self.cu.held == "plate":
            self.grime = max(0.0, self.grime - delta.length() * .9)
            if self.grime < .12 and self.fact("plate", t("valve_plate")):
                self.check()

    def tick(self, dt):
        self.pressure += (self.turned / 640 - self.pressure) * min(1, dt * 2.5)
        self.wheel.setR(self.turned)
        p = min(1.04, self.pressure)
        shake = math.sin(self.app.elapsed * 31) * (2.5 if p > .9 else .4)
        self.needle.setR(-120 + 240 * p + shake)
        self.dirt.setAlphaScale(.15 + .85 * self.grime)
        if p > .9:
            self.hiss += dt
            if self.hiss > .5:
                self.hiss = -1.5
                self.say(t("valve_over"))
                self.app.audio.play("static", .3)
            self.hold = 0.0
        elif .58 <= p <= .72:
            self.hold += dt
            if self.hold > 1.4 and self.fact("knocks", t("valve_knocks")):
                self.app.audio.play("knocks", .6)
                self.say(t("valve_knocks"), 3.5)
                self.check()
        else:
            self.hold = max(0.0, self.hold - dt)

    def check(self):
        if self.all_found():
            self.finished = True


# =================================================================================================
# 7. Коммутация дорожек регистратора
# =================================================================================================
say({
    "splice_title": ("Регистратор · жолдарды жалғау", "Регистратор · коммутация дорожек"),
    "splice_goal": ("Үш штекерді 1-2-3 ұяларына дұрыс ретпен қойып, ПУСК басыңыз.",
                    "Вставьте три штекера в гнёзда 1-2-3 в верном порядке и нажмите ПУСК."),
    "plug_hover": ("Штекер «{name}» — алып апару", "Штекер «{name}» — перенести"),
    "play_hover": ("ПУСК", "ПУСК"),
    "splice_need": ("Үш ұяның бәрі толуы керек.", "Нужно занять все три гнезда."),
    "splice_wrong": ("Тек шу мен ысқырық. Рет дұрыс емес.", "Только шум и свист. Порядок неверный."),
})

SOCKETS = [Point3(-.11 + .11 * k, -.06, .082) for k in range(3)]


class Splice(Stage):
    fov = 42
    cam = ((0, -.46, .5), (-.08, .04, .04))
    key_light = ((.25, -.2, .6), (1.0, .85, .66), 3.4)      # дека тёмная: при обычном свете не видно гнёзд
    fill = (.17, .2, .22)
    zoom = (1.0, .55)

    def __init__(self, cu, step, **kw):
        super().__init__(cu, step, **kw)
        self.title, self.goal = t("splice_title"), t("splice_goal")
        self.words = list(step.get("buttons") or ["ОБРАТНЫЙ", "ВНУТРЕННИЙ", "НАРУЖНЫЙ"])
        self.order = list(step.get("puzzle") or ["НАРУЖНЫЙ", "ВНУТРЕННИЙ", "ОБРАТНЫЙ"])
        self.plugs = []
        self.spin = 0.0

    def build(self, root):
        wall(self, root, (.3, .3, .28), y=.45)
        self.part(root, "wood", lambda m: box(m, (0, .1, -.02), (1.4, 1.0, .04), (.3, .21, .14), .006), uv=2)
        deck = (.2, .23, .21)
        self.part(root, "metal", lambda m: box(m, (0, .14, .04), (.62, .44, .08), deck, .012))
        self.part(root, "metal", lambda m: box(m, (0, .14, .081), (.58, .4, .002), (.14, .16, .15)))
        self.reels = []
        for x in (-.15, .15):
            reel = root.attachNewNode("reel")
            reel.setPos(x, .23, .084)
            self.part(reel, "steel", lambda m: (cylinder(m, .09, .004, (.62, .63, .62), (0, 0, 0), "z", 48, .001),
                                                cylinder(m, .09, .004, (.62, .63, .62), (0, 0, .03), "z", 48, .001)))
            self.part(reel, "rubber", lambda m: cylinder(m, .066, .026, (.16, .1, .06), (0, 0, .004), "z", 48))
            self.part(reel, "steel", lambda m: cylinder(m, .014, .04, (.7, .7, .68), (0, 0, 0), "z", 16))
            for k in range(3):
                a = 2 * math.pi * k / 3
                self.part(reel, "rubber", lambda m, a=a: cylinder(m, .018, .0006, (.03, .03, .03),
                                                                 (.05 * math.cos(a), .05 * math.sin(a), .0342), "z", 16))
            self.reels.append(reel)
        self.part(root, "steel", lambda m: box(m, (0, .12, .1), (.08, .04, .04), (.5, .5, .48), .004))
        self.part(root, "rubber", lambda m: tube(m, [(-.15 + .066, .23, .1), (-.02, .13, .1), (.02, .13, .1),
                                                     (.15 - .066, .23, .1)], .0015, (.14, .09, .05), 4))
        vu = self.part(root, "plastic", lambda m: box(m, (.2, .0, .083), (.09, .045, .004), (.9, .65, .3)))
        self.glow(vu, (.55, .36, .14))
        self.lamp((.2, -.02, .12), (.06, .035, .01), (1, 0, 60))
        self.label(root, "ДОРОЖКА", (0, -.03, .0825), .012, WHITE_PAINT, font="mono", p=-90)
        for k, s in enumerate(SOCKETS):
            self.part(root, "brass", lambda m, s=s: lathe(m, [(0, 0), (.016, 0), (.016, .006), (.011, .006), (.011, .001), (0, .001)],
                                                          (.7, .55, .3), (s.x, s.y, s.z - .002), "z", 28))
            self.part(root, "rubber", lambda m, s=s: cylinder(m, .0105, .002, (.01, .01, .01), (s.x, s.y, s.z), "z", 20))
            self.label(root, str(k + 1), (s.x, s.y - .03, .0825), .018, WHITE_PAINT, font="bold", p=-90)
        play = root.attachNewNode("play")
        self.part(play, "steel", lambda m: box(m, (.23, -.05, .09), (.05, .03, .018), (.7, .7, .68), .005))
        self.label(play, "ПУСК", (.23, -.05, .0995), .009, (.1, .1, .1, 1), font="bold", p=-90)
        self.item(play, "play")
        self.lamp((-.12, -.36, .28), (.09, .075, .055), (1, 0, 12))
        self.anchor = Point3(-.31, .28, .05)
        for i, word in enumerate(self.words):
            plug = root.attachNewNode(f"plug{i}")
            self.part(plug, "plastic", lambda m: lathe(m, [(0, .0), (.0045, 0), (.0045, .03), (.008, .032), (.01, .05),
                                                           (.009, .085), (.005, .09), (0, .09)], (.05, .05, .05), (0, 0, 0), "z", 20))
            self.part(plug, "brass", lambda m: lathe(m, [(0, -.03), (.003, -.028), (.0035, 0), (0, .0)],
                                                     (.75, .58, .32), (0, 0, 0), "z", 14))
            tag = plug.attachNewNode("tag")
            tag.setPos(.022, 0, .06)
            self.part(tag, "paper", lambda m: box(m, (0, 0, 0), (.06, .0015, .022), (.88, .84, .7), .0005), uv=20)
            self.label(tag, word, (0, -.001, -.004), .0085, BLUE_INK, font="hand")
            self.item(plug, f"plug{i}")
            state = {"node": plug, "pos": Point3(-.26 + .09 * i, -.13 - .012 * i, .0), "socket": None, "cable": None,
                     "drawn": None, "word": word}
            self.plugs.append(state)
            self.place(state)

    def place(self, plug):
        node = plug["node"]
        if plug["socket"] is not None:
            s = SOCKETS[plug["socket"]]
            node.setPos(s.x, s.y, s.z + .02)
            node.setHpr(0, 0, 0)
        else:
            node.setPos(plug["pos"])
            lying = plug["pos"].z < .05 or not (-.31 < plug["pos"].x < .31 and -.08 < plug["pos"].y < .36)
            if self.cu.held == node.getName():
                node.setHpr(0, 0, 0)
            elif lying:
                node.setPos(plug["pos"].x, plug["pos"].y, .01)
                node.setHpr(30, -90, 0)
            else:
                node.setPos(plug["pos"].x, plug["pos"].y, .09)
                node.setHpr(30, -90, 0)
        self.cable(plug)

    def cable(self, plug):
        end = plug["node"].getPos(self.cu.root) + plug["node"].getQuat(self.cu.root).xform(Vec3(0, 0, .09))
        key = (round(end.x, 3), round(end.y, 3), round(end.z, 3))
        if plug["drawn"] == key:
            return
        plug["drawn"] = key
        if plug["cable"]:
            plug["cable"].removeNode()
        start = self.anchor + Vec3(0, 0, .0)
        pts = bezier(start, end, .08 + .1 * (end - start).length(), 22)
        pts = [Point3(p.x, p.y, max(p.z, .006)) for p in pts]
        plug["cable"] = self.part(self.cu.root, "rubber", lambda m: tube(m, pts, .004, (.05, .05, .05), 8))

    def hover(self, name):
        if name and name.startswith("plug"):
            return t("plug_hover", name=self.words[int(name[4:])])
        return t("play_hover") if name == "play" else None

    def grab(self, name, hit):
        if name and name.startswith("plug"):
            plug = self.plugs[int(name[4:])]
            plug["socket"] = None

    def drag(self, mouse, delta):
        held = self.cu.held
        if held and held.startswith("plug"):
            plug = self.plugs[int(held[4:])]
            p = self.cu.on_plane((0, 0, .12), (0, 0, 1))
            if p is not None:
                plug["pos"] = Point3(max(-.6, min(.6, p.x)), max(-.3, min(.5, p.y)), .12)
                self.place(plug)

    def let_go(self, name):
        if not (name and name.startswith("plug")):
            return
        plug = self.plugs[int(name[4:])]
        taken = {p["socket"] for p in self.plugs if p is not plug}
        best = min(range(3), key=lambda k: (SOCKETS[k].xy - plug["pos"].xy).length())
        if (SOCKETS[best].xy - plug["pos"].xy).length() < .04 and best not in taken:
            plug["socket"] = best
            self.app.audio.play("contact", .5)
        else:
            on_deck = -.31 < plug["pos"].x < .31 and -.08 < plug["pos"].y < .36
            plug["pos"] = Point3(plug["pos"].x, plug["pos"].y, .09 if on_deck else .0)
        self.place(plug)

    def click(self, name, hit):
        if name != "play":
            return
        self.app.audio.play("contact", .4)
        filled = {p["socket"]: p["word"] for p in self.plugs if p["socket"] is not None}
        if len(filled) < 3:
            self.say(t("splice_need"))
        elif [filled[k] for k in range(3)] == self.order:
            self.finished = True
            self.spin = 1.0
            self.app.audio.play("original-reel", .4)
        else:
            self.app.audio.play("static", .5)
            self.say(t("splice_wrong"))

    def tick(self, dt):
        for reel in self.reels:
            reel.setH(reel.getH() - self.spin * dt * 140)

    def solve(self):
        super().solve()
        for k, word in enumerate(self.order):
            next(p for p in self.plugs if p["word"] == word)["socket"] = k


# =================================================================================================
# 8. Рация: частота 17-К
# =================================================================================================
say({
    "radio_title": ("Рация · 17-К жиілігі", "Рация · частота 17-К"),
    "radio_goal": ("Баптау тұтқасын бұрап, шу басылатын жиілікті табыңыз. Сигнал тұрақтағанда микрофон батырмасын басып ұстаңыз.",
                   "Вращайте ручку настройки, пока шум не стихнет. Когда сигнал устойчив — зажмите кнопку микрофона."),
    "radio_urgent": ("17-жиілікті табыңыз да, микрофон батырмасын басып тұрыңыз.",
                     "Поймайте частоту 17 и зажмите кнопку микрофона."),
    "tune_hover": ("Баптау тұтқасы — айналдыру", "Ручка настройки — вращать"),
    "ptt_hover": ("Микрофон — басып ұстау", "Микрофон — нажать и держать"),
    "radio_noise": ("Тек шу. Алдымен жиілікті табыңыз.", "Один шум. Сначала поймайте частоту."),
    "radio_lock": ("Тұрақты сигнал: 17,0", "Устойчивый сигнал: 17,0"),
    "radio_talk": ("Эфирге шықтыңыз", "Вы вышли в эфир"),
})


class Radio(Stage):
    fov = 46
    cam = ((.07, -.62, .22), (.05, -.02, .06))
    key_light = ((.35, -.4, .55), (1.0, .86, .66), 2.0)
    zoom = (1.0, .5)

    def __init__(self, cu, step, **kw):
        super().__init__(cu, step, **kw)
        self.title, self.goal = t("radio_title"), t("radio_urgent" if kw.get("urgent") else "radio_goal")
        self.need("lock", "")
        self.need("talk", "")
        # В «Последний час» от рации отрывают: найденная частота остаётся, когда игрок вернётся.
        self.freq = self.app.watch.tuned if kw.get("urgent") else 12.6
        self.lock_time = 0.0
        self.talk_time = 0.0
        self.dial = Dial(self, (.16, -.07, .165))
        self.static = self.app.audio.sfx.get("static")
        if self.static:
            self.static.setLoop(True)
            self.static.setVolume(.3)
            self.static.play()

    def stop(self):
        if self.kw.get("urgent"):
            self.app.watch.tuned = self.freq
        if self.static:
            self.static.setLoop(False)
            self.static.stop()

    def build(self, root):
        wall(self, root, (.36, .34, .3), y=.3)
        self.part(root, "wood", lambda m: box(m, (0, .1, -.02), (1.3, .8, .04), (.32, .22, .15), .006), uv=2)
        olive = (.2, .23, .16)
        self.part(root, "metal", lambda m: box(m, (0, .1, .125), (.46, .26, .25), olive, .014))
        self.part(root, "metal", lambda m: box(m, (0, -.032, .125), (.44, .004, .23), (.17, .19, .14), .002))
        for x in (-.2, .2):
            for z in (.02, .23):
                self.part(root, "steel", lambda m, x=x, z=z: lathe(m, [(0, 0), (.006, 0), (.005, -.003), (0, -.004)],
                                                                     (.5, .5, .46), (x, -.034, z), "y", 12))
        self.part(root, "steel", lambda m: (box(m, (-.05, -.038, .2), (.29, .01, .006), (.55, .55, .52), .002),
                                            box(m, (-.05, -.038, .13), (.29, .01, .006), (.55, .55, .52), .002),
                                            box(m, (-.193, -.038, .165), (.006, .01, .074), (.55, .55, .52), .002),
                                            box(m, (.093, -.038, .165), (.006, .01, .074), (.55, .55, .52), .002)))
        scale = self.part(root, "paper", lambda m: box(m, (-.05, -.035, .165), (.28, .002, .064), (.85, .78, .55)))
        self.glow(scale, (.62, .5, .3))
        self.lamp((-.05, -.06, .17), (.07, .05, .02), (1, 0, 90))
        for f in range(10, 26):
            x = -.17 + (f - 10) / 15 * .24
            h = .012 if f % 2 == 0 else .006
            tick = self.part(root, "flat", lambda m, x=x, h=h: box(m, (x, -.0365, .19 - h / 2), (.001, .0005, h), (.1, .08, .05)))
            self.glow(tick, (.1, .08, .05))
            if f % 2 == 0:
                lab = self.label(root, str(f), (x, -.0368, .166), .009, (.1, .07, .04, 1), font="mono")
                self.glow(lab, (.1, .07, .04))
        band = self.label(root, "МГц  ·  ДИАПАЗОН  II", (-.05, -.0368, .142), .0065, (.25, .12, .06, 1), font="mono")
        self.glow(band, (.25, .12, .06))
        self.needle = root.attachNewNode("needle")
        needle = self.part(self.needle, "flat", lambda m: box(m, (0, -.0375, .165), (.0016, .0006, .058), (.8, .05, .03)))
        self.glow(needle, (.85, .08, .04))
        self.part(root, "glass", lambda m: box(m, (-.05, -.041, .165), (.28, .002, .066), (.7, .75, .8, .1))).hide(NO_SHADOW)
        # Ручка настройки с рифлением.
        self.knob = root.attachNewNode("knob")
        self.knob.setPos(.16, -.034, .165)
        self.part(self.knob, "rubber", lambda m: lathe(m, [(0, 0), (.03, 0), (.032, -.006), (.03, -.026), (.024, -.032), (0, -.033)],
                                                       (.05, .05, .05), (0, 0, 0), "y", 40))
        for k in range(24):
            a = 2 * math.pi * k / 24
            self.part(self.knob, "rubber", lambda m, a=a: box(m, (.0318 * math.cos(a), -.016, .0318 * math.sin(a)),
                                                               (.003, .02, .003), (.04, .04, .04)))
        self.part(self.knob, "steel", lambda m: box(m, (0, -.0335, .02), (.003, .001, .012), (.8, .8, .76)))
        self.item(self.knob, "tune")
        self.label(root, "НАСТРОЙКА", (.16, -.0345, .118), .0075, WHITE_PAINT, font="mono")
        # Громкость, тумблеры, сигнальная лампа, динамик.
        self.part(root, "rubber", lambda m: lathe(m, [(0, 0), (.017, 0), (.018, -.014), (0, -.016)],
                                                  (.05, .05, .05), (.16, -.034, .06), "y", 28))
        self.label(root, "ГРОМК.", (.16, -.0345, .032), .0065, WHITE_PAINT, font="mono")
        for k in range(3):
            x = -.02 + .04 * k
            self.part(root, "steel", lambda m, x=x: (lathe(m, [(0, 0), (.008, 0), (.008, -.004), (0, -.005)],
                                                           (.55, .55, .5), (x, -.034, .055), "y", 16),
                                                     tube(m, [(x, -.038, .055), (x, -.06, .07)], .0025, (.7, .7, .66), 8)))
        self.signal = self.part(root, "plastic", lambda m: lathe(m, [(0, 0), (.008, 0), (.008, -.004), (.005, -.008), (0, -.009)],
                                                                 (1, .6, .2), (.09, -.034, .06), "y", 16))
        self.glow(self.signal, (.2, .1, .02))
        for k in range(9):
            self.part(root, "rubber", lambda m, k=k: box(m, (-.13, -.035, .03 + k * .0085), (.11, .003, .004), (.03, .03, .03), .001))
        # Микрофон на витом шнуре.
        mic = root.attachNewNode("mic")
        mic.setPos(.31, -.14, .0)
        mic.setH(-20)
        self.part(mic, "plastic", lambda m: lathe(m, [(0, 0), (.022, 0), (.024, .02), (.024, .07), (.028, .09), (.026, .11), (0, .115)],
                                                  (.06, .06, .06), (0, 0, 0), "z", 28))
        self.part(mic, "steel", lambda m: lathe(m, [(0, .088), (.0265, .088), (.0265, .11), (0, .112)],
                                                (.5, .5, .48), (0, 0, 0), "z", 28))
        self.ptt = mic.attachNewNode("ptt")
        self.part(self.ptt, "steel", lambda m: box(m, (0, -.026, .055), (.016, .008, .035), (.62, .62, .6), .003))
        self.item(self.ptt, "ptt")
        pts = []
        for k in range(70):
            s = k / 69
            base = Point3(.31, -.12, .02) * (1 - s) + Point3(.23, .1, .04) * s
            a = s * 2 * math.pi * 14
            pts.append(base + Vec3(math.cos(a) * .008, 0, math.sin(a) * .008 + math.sin(s * math.pi) * .01))
        self.part(root, "rubber", lambda m: tube(m, pts, .0022, (.05, .05, .05), 6))

    def hover(self, name):
        return {"tune": t("tune_hover"), "ptt": t("ptt_hover")}.get(name)

    def grab(self, name, hit):
        if name == "tune":
            self.dial.begin()
        elif name == "ptt" and not self.facts[0][2]:
            self.say(t("radio_noise"))

    def drag(self, mouse, delta):
        if self.cu.held == "tune":
            self.freq = max(10.0, min(25.0, self.freq + self.dial.turn() / 360 * 1.6))

    def tick(self, dt):
        miss = abs(self.freq - 17.0)
        locked = self.facts[0][2]
        noise = .05 if locked else max(.06, min(1.0, miss / 1.1))
        if self.static:
            self.static.setVolume(.42 * noise)
        self.needle.setX(-.17 + (self.freq - 10) / 15 * .24)
        self.knob.setR(self.freq * 225)
        level = 1 - min(1.0, miss / 1.2)
        self.signal.setColorScale(.2 + .9 * level, .1 + .5 * level, .02 + .1 * level, 1)
        if not locked:
            if miss < .09:
                self.lock_time += dt
                if self.lock_time > 1.0:
                    self.freq = 17.0
                    self.fact("lock", t("radio_lock"))
            else:
                self.lock_time = 0.0
        elif self.cu.held == "ptt":
            self.ptt.setY(.004)
            self.talk_time += dt
            if self.talk_time > 1.0 and self.fact("talk", t("radio_talk")):
                self.finished = True
        else:
            self.ptt.setY(0)
            self.talk_time = 0.0


# =================================================================================================
# 9. Дисковый телефон
# =================================================================================================
say({
    "phone_title": ("Ішкі телефон · дәліз", "Внутренний телефон · коридор"),
    "phone_goal": ("Тұтқаны көтеріп, зертхананың ішкі нөмірін теріңіз. Дискіні саусақ тірегіне дейін бұраңыз.",
                   "Снимите трубку и наберите внутренний номер лаборатории. Доводите диск до упора."),
    "handset_hover": ("Тұтқа", "Трубка"),
    "dial_hover": ("Диск — тесіктен ұстап, сағат тілімен тіреуге дейін", "Диск — за отверстие, по часовой до упора"),
    "list_hover": ("Ішкі нөмірлер тізімі", "Список внутренних номеров"),
    "phone_lift": ("Алдымен тұтқаны көтеріңіз.", "Сначала снимите трубку."),
    "phone_busy": ("{n} — қысқа гудоктар. Басқа нөмір.", "{n} — короткие гудки. Не тот номер."),
    "phone_ok": ("Нөмір: 17 — зертхана жауап береді", "Номер 17 — лаборатория отвечает"),
    "phone_list": ("ІШКІ НӨМІРЛЕР\n11 — күзет бекеті\n14 — қойма\n15 — щит бөлмесі\n16 — диспетчер\n17 — акустика зерт.\n      (1994 жабылған)",
                   "ВНУТРЕННИЕ НОМЕРА\n11 — караулка\n14 — склад\n15 — щитовая\n16 — диспетчер\n17 — лаб. акустики\n      (закрыта в 1994)"),
})

STOP = -60.0                         # угол упора, градусы (против часовой от «3 часов»)
DIGITS = "1234567890"


class Phone(Stage):
    fov = 42
    cam = ((-.08, -.62, .1), (-.07, 0, .06))
    key_light = ((.3, -.45, .45), (1.0, .88, .7), 2.1)
    zoom = (1.0, .5)
    CENTER = Point3(0, -.052, .0)

    def __init__(self, cu, step, **kw):
        super().__init__(cu, step, **kw)
        self.title, self.goal = t("phone_title"), t("phone_goal")
        self.need("number", "")
        self.lifted = False
        self.lift = 0.0
        self.turn = 0.0
        self.hole = None
        self.number = ""
        self.clicks = 0
        self.next_click = 0.0
        self.dial = Dial(self, self.CENTER)
        self.ring_at = None

    def hole_angle(self, i):
        return STOP + 40 + 30 * i

    def build(self, root):
        wall(self, root, (.46, .44, .38), y=.07, size=(2, 1.6))
        black = (.035, .035, .035)
        self.part(root, "plastic", lambda m: box(m, (0, 0, .0), (.22, .1, .28), black, .03))
        self.part(root, "plastic", lambda m: box(m, (0, .01, .15), (.2, .08, .05), black, .02))
        # Табличка с цифрами и диск с отверстиями.
        plate = root.attachNewNode("number plate")
        self.part(plate, "paper", lambda m: cylinder(m, .062, .003, (.86, .83, .74), (0, -.05, 0), "y", 48), uv=20)
        self.item(plate, "dial")             # палец в отверстии касается таблички под диском
        for i, d in enumerate(DIGITS):
            a = math.radians(self.hole_angle(i))
            self.label(plate, d, (.044 * math.cos(a), -.0535, .044 * math.sin(a) - .004), .011, (.05, .05, .05, 1), font="bold")
        self.wheel = root.attachNewNode("dial")
        self.wheel.setPos(self.CENTER)
        chrome = (.7, .7, .68)
        self.part(self.wheel, "steel", lambda m: torus(m, .062, .0035, chrome, (0, 0, 0), "y", 56, 8))
        self.part(self.wheel, "steel", lambda m: lathe(m, [(0, 0), (.022, 0), (.024, -.004), (.02, -.008), (0, -.009)],
                                                       chrome, (0, 0, 0), "y", 36))
        self.part(self.wheel, "paper", lambda m: cylinder(m, .017, .001, (.9, .88, .8), (0, -.0092, 0), "y", 28))
        self.label(self.wheel, "17-К", (0, -.0104, -.004), .008, (.3, .05, .04, 1), font="bold")
        for i in range(10):
            a = math.radians(self.hole_angle(i))
            self.part(self.wheel, "steel", lambda m, a=a: torus(m, .0095, .002, chrome, (.044 * math.cos(a), 0, .044 * math.sin(a)),
                                                                 "y", 20, 6))
            mid = math.radians(self.hole_angle(i) + 15)
            if i < 9:
                self.part(self.wheel, "plastic", lambda m, mid=mid: box(m, (.044 * math.cos(mid), .001, .044 * math.sin(mid)),
                                                                         (.006, .002, .006), (.08, .08, .08)))
        self.item(self.wheel, "dial")
        a = math.radians(STOP)
        self.part(root, "steel", lambda m: tube(m, [(.054 * math.cos(a), -.05, .054 * math.sin(a)),
                                                    (.054 * math.cos(a), -.066, .054 * math.sin(a)),
                                                    (.046 * math.cos(a), -.066, .046 * math.sin(a))], .002, (.75, .75, .72), 6))
        # Трубка на рычагах.
        self.handset = root.attachNewNode("handset")
        self.handset.setPos(0, -.015, .2)
        self.part(self.handset, "plastic", lambda m: (box(m, (0, 0, 0), (.2, .035, .03), black, .014),
                                                      lathe(m, [(0, 0), (.03, 0), (.032, .02), (.022, .04), (0, .04)],
                                                            black, (-.1, 0, -.025), "z", 28),
                                                      lathe(m, [(0, 0), (.03, 0), (.032, .02), (.022, .04), (0, .04)],
                                                            black, (.1, 0, -.025), "z", 28)))
        self.item(self.handset, "handset")
        for x in (-.07, .07):
            self.part(root, "steel", lambda m, x=x: box(m, (x, -.0, .18), (.012, .03, .02), (.55, .55, .52), .003))
        pts = []
        for k in range(80):
            s = k / 79
            base = Point3(-.11, -.015, .18) * (1 - s) + Point3(-.11, -.02, -.12) * s + Vec3(-.05 * math.sin(s * math.pi), 0, 0)
            a = s * 2 * math.pi * 18
            pts.append(base + Vec3(math.cos(a) * .007, math.sin(a) * .007, 0))
        self.part(root, "rubber", lambda m: tube(m, pts, .002, (.04, .04, .04), 6))
        # Список номеров на стене.
        sheet = root.attachNewNode("list")
        sheet.setPos(-.25, .045, .04)
        sheet.setR(-3)
        self.part(sheet, "paper", lambda m: box(m, (0, 0, 0), (.13, .002, .17), (.86, .84, .74), .0005), uv=12)
        self.label(sheet, t("phone_list"), (-.056, -.0015, .066), .0085, INK, font="mono", align=0)
        self.part(sheet, "flat", lambda m: box(m, (-.0, -.0016, -.026), (.11, .0004, .0012), (.6, .1, .08)))
        self.part(sheet, "plastic", lambda m: box(m, (0, -.0016, .083), (.05, .0004, .015), (.75, .7, .5, .8)))
        self.item(sheet, "list")

    def hover(self, name):
        return {"handset": t("handset_hover"), "dial": t("dial_hover"), "list": t("list_hover")}.get(name)

    def click(self, name, hit):
        if name == "handset" and not self.lifted:
            self.lifted = True
            self.app.audio.play("contact", .4)
        elif name == "list":
            self.cu.distance = .6

    def grab(self, name, hit):
        if name != "dial" or hit is None or self.turn > 2:
            return
        if not self.lifted:
            self.say(t("phone_lift"))
            return
        d = hit - self.CENTER
        angle = math.degrees(math.atan2(d.z, d.x))
        best = min(range(10), key=lambda i: abs(wrap(angle - self.hole_angle(i))))
        if abs(wrap(angle - self.hole_angle(best))) < 13 and .03 < math.hypot(d.x, d.z) < .06:
            self.hole = best
            self.dial.begin()

    def drag(self, mouse, delta):
        if self.cu.held == "dial" and self.hole is not None:
            limit = self.hole_angle(self.hole) - STOP
            self.turn = max(0.0, min(limit, self.turn + self.dial.turn()))

    def let_go(self, name):
        if self.hole is None:
            return
        limit = self.hole_angle(self.hole) - STOP
        if self.turn >= limit - 6:
            self.number += DIGITS[self.hole]
            self.clicks = self.hole + 1
            if len(self.number) == 2:
                if self.number == "17":
                    self.ring_at = self.app.elapsed + 1.6
                else:
                    self.app.audio.play("beep", .5)
                    self.say(t("phone_busy", n=self.number))
                    self.number = ""
        self.hole = None

    def tick(self, dt):
        target = 1.0 if self.lifted else 0.0
        self.lift += (target - self.lift) * min(1, dt * 5)
        self.handset.setPos(.12 * self.lift, -.015 - .1 * self.lift, .2 + .16 * self.lift)
        self.handset.setHpr(-30 * self.lift, 0, 25 * self.lift)
        if self.cu.held != "dial" and self.turn > 0:
            self.turn = max(0.0, self.turn - dt * 260)
            if self.clicks and self.app.elapsed > self.next_click:
                self.app.audio.play("contact", .18, 1.6)
                self.clicks -= 1
                self.next_click = self.app.elapsed + .07
        self.wheel.setR(self.turn)
        if self.ring_at and self.app.elapsed > self.ring_at:
            self.ring_at = None
            self.app.audio.play("ring", .45)
            if self.fact("number", t("phone_ok")):
                self.finished = True

    def solve(self):
        super().solve()
        self.lifted = True


# =================================================================================================
# 10. Продавленная запись: заштриховать лист карандашом
# =================================================================================================
say({
    "rub_title": ("Басылған із", "Продавленный след"),
    "rub_goal": ("Қағазда із қалған. Қарындашпен ысқылаңыз, жазу шығады.",
                 "На бумаге остался след. Заштрихуйте лист карандашом, и он проступит."),
    "rub_hover": ("Қағаз — басып тұрып ысқылау", "Бумага — зажать и штриховать"),
    "rub_name": ("Кешегі қолтаңба: А. Сарсен", "Вчерашняя подпись: А. Сарсен"),
    "rub_bird": ("Бір қанаты қысқа құс", "Птица с коротким крылом"),
    "rub_rule": ("Он бірінші ереже", "Одиннадцатое правило"),
    "rub_rule_text": ("11.  Түпнұсқаны\nалып шығыңыз.\nҮшінші соққыда\nтоқтатыңыз.", "11.  Вынесите\nоригинал.\nОстановите запись\nна третьем ударе."),
})

SHEET = (.34, .25)                   # лист на столе, м
PIXELS = (680, 500)                  # его картинка, точек
BRUSH = 30                           # радиус грифеля, точек
CELLS = (10, 7)                      # сетка, по которой считается заштрихованная часть
ENOUGH = .62                         # такой части следа достаточно, чтобы прочитать


def draw_mark(image, kind, col, shift=0):
    """Продавленный рисунок: подпись, птица или строка правила."""
    from night import ROOT
    painter = PNMPainter(image)

    def stroke(points, radius):
        for _ in range(3):                  # углы скругляются: рука рисует плавно
            cut = [((xa * 3 + xb) / 4, (ya * 3 + yb) / 4, (xa + xb * 3) / 4, (ya + yb * 3) / 4)
                   for (xa, ya), (xb, yb) in zip(points, points[1:])]
            points = [points[0]] + [p for xa, ya, xb, yb in cut for p in ((xa, ya), (xb, yb))] + [points[-1]]
        painter.setPen(PNMBrush.makeSpot(LColorf(*col, 1), radius, True))
        for (xa, ya), (xb, yb) in zip(points, points[1:]):
            painter.drawLine(xa + shift, ya + shift, xb + shift, yb + shift)

    def write(text, size, x, y, font):
        maker = PNMTextMaker(Filename.fromOsSpecific(str(ROOT / "assets/fonts" / font)), 0)
        maker.setPixelSize(size)
        maker.setFg(LColorf(*col, 1))
        for k, row in enumerate(text.split("\n")):
            maker.generateInto(row, image, x + shift, y + shift + int(k * size * 1.28))
    if kind == "name":
        write("А. Сарсен", 116, 72, 270, "NotoSerif-Italic.ttf")
        stroke([(60, 330), (190, 308), (380, 318), (560, 292), (622, 306), (520, 334), (400, 340)], 3)
    elif kind == "bird":
        # Та же птица, что на пропуске (tools/make_rule_art.py): левое крыло короче.
        for line in (((-6, 0), (-22, -34), (-44, -26)), ((-44, -26), (-30, -14), (-8, 8)),
                     ((6, 0), (44, -70), (112, -58)), ((112, -58), (70, -26), (10, 10)),
                     ((-8, 4), (0, 60), (14, 74)), ((10, 4), (12, 40), (14, 74)),
                     ((14, 74), (2, 98)), ((14, 74), (30, 96)), ((-10, -19), (-26, -13), (-9, -9)),
                     tuple((1 + 12 * math.cos(k * .6283), -15 + 12 * math.sin(k * .6283)) for k in range(11))):
            stroke([(280 + x * 2.7, 216 + y * 2.5) for x, y in line], 4)
    else:
        write(t("rub_rule_text"), 62, 60, 130, "NotoSerif-Italic.ttf")


class Rub(Stage):
    fov = 40
    cam = ((0, -.3, .42), (0, .01, 0))
    key_light = ((-.34, .2, .4), (1.0, .84, .62), 2.6)
    zoom = (1.0, .6)

    def __init__(self, cu, step, mark="name", **kw):
        super().__init__(cu, step, **kw)
        self.title, self.goal, self.mark = t("rub_title"), t("rub_goal"), mark
        self.need("mark", "")
        self.last = None
        self.sound_at = 0.0

    def build(self, root):
        self.part(root, "wood", lambda m: box(m, (0, .1, -.03), (1.5, 1.1, .05), (.3, .2, .14), .004), uv=2)
        for k in range(3):                                  # стопка листов под верхним
            self.part(root, "paper", lambda m, k=k: box(m, (.004 * k, -.003 * k, -.0045 + k * .0012), (*SHEET, .001),
                                                        (.8, .77, .68), 0), uv=8)
        paper, grey = (.85, .82, .73), (.3, .29, .31)
        self.image = PNMImage(*PIXELS, 3)
        self.image.fill(*paper)
        for y in range(70, PIXELS[1], 58):                  # бледные линейки бланка
            for x in range(24, PIXELS[0] - 24):
                self.image.setXel(x, y, .66, .67, .72)
        draw_mark(self.image, self.mark, tuple(c * .93 for c in paper), 2)          # на просвет след едва заметен
        self.rubbed = PNMImage(*PIXELS, 3)
        rng = random.Random(17)
        self.rubbed.fill(*grey)
        for y in range(PIXELS[1]):                          # зерно бумаги под грифелем
            for x in range(0, PIXELS[0], 2):
                tone = .24 + .2 * rng.random() + .05 * math.sin((x + y * 1.7) * .19)
                self.rubbed.setXel(x, y, tone, tone, tone * 1.04)
                self.rubbed.setXel(x + 1, y, tone * .94, tone * .94, tone)
        draw_mark(self.rubbed, self.mark, (.9, .88, .8))
        self.goal_cells = self.cells_of_mark()
        self.done_cells = set()
        self.texture = Texture("rubbing")
        self.texture.load(self.image)
        self.texture.setMinfilter(SamplerState.FT_linear_mipmap_linear)
        self.texture.setAnisotropicDegree(8)
        mesh = Mesh()
        w, h = SHEET
        ids = [mesh.v((x, y, 0), (0, 0, 1), (1, 1, 1, 1), uv) for x, y, uv in
               ((-w / 2, -h / 2, (0, 0)), (w / 2, -h / 2, (1, 0)), (w / 2, h / 2, (1, 1)), (-w / 2, h / 2, (0, 1)))]
        mesh.tri(ids[0], ids[1], ids[2])
        mesh.tri(ids[0], ids[2], ids[3])
        sheet = mesh.node("sheet")
        sheet.reparentTo(root)
        self.cu.materials.apply(sheet, "paper")
        sheet.setTexture(TextureStage.getDefault(), self.texture, 2)
        self.item(sheet, "sheet")
        self.pencil = root.attachNewNode("pencil")          # карандаш следует за рукой
        self.part(self.pencil, "wood", lambda m: lathe(m, [(0, 0), (.0012, .003), (.0042, .016)], (.72, .56, .38), (0, 0, 0), "z", 12))
        self.part(self.pencil, "plastic", lambda m: lathe(m, [(.0042, .016), (.0042, .15), (0, .15)], (.42, .08, .07), (0, 0, 0), "z", 6))
        self.pencil.setHpr(0, 38, 24)
        self.pencil.setPos(.21, -.02, .004)
        for node in self.pencil.findAllMatches("**/+GeomNode"):
            node.hide(NO_SHADOW)
        self.lamp((-.2, .1, .22), (.07, .055, .035), (1, 0, 12))

    def cells_of_mark(self):
        """Клетки листа, в которых есть след: только их и нужно заштриховать."""
        cells, (w, h) = set(), PIXELS
        for y in range(0, h, 6):
            for x in range(0, w, 6):
                if self.rubbed.getRed(x, y) > .75:
                    cells.add((x * CELLS[0] // w, y * CELLS[1] // h))
        return cells

    def hover(self, name):
        return t("rub_hover") if name == "sheet" else None

    def grab(self, name, hit):
        self.last = None

    def spot(self):
        """Точка картинки под карандашом или None."""
        p = self.cu.on_plane((0, 0, 0), (0, 0, 1))
        if p is None:
            return None
        x, y = (p.x / SHEET[0] + .5) * PIXELS[0], (.5 - p.y / SHEET[1]) * PIXELS[1]
        return (x, y) if -20 < x < PIXELS[0] + 20 and -20 < y < PIXELS[1] + 20 else None

    def drag(self, mouse, delta):
        spot = self.spot() if self.cu.held == "sheet" else None
        if spot is None:
            self.last = None
            return
        start = self.last or spot
        steps = max(1, int(math.dist(start, spot) / (BRUSH * .6)))
        for k in range(steps):
            part = (k + 1) / steps
            self.dab(start[0] + (spot[0] - start[0]) * part, start[1] + (spot[1] - start[1]) * part)
        self.last = spot
        self.texture.load(self.image)
        if math.dist(start, spot) > 3 and self.app.elapsed > self.sound_at:
            self.sound_at = self.app.elapsed + .16
            self.app.audio.play("pencil", .5)
        if len(self.done_cells & self.goal_cells) >= ENOUGH * len(self.goal_cells):
            self.reveal()

    def dab(self, cx, cy):
        """Один мазок: кусок готовой штриховки переносится построчно, край рваный."""
        w, h = PIXELS
        for dy in range(-BRUSH, BRUSH + 1):
            y = int(cy) + dy
            if not 0 <= y < h:
                continue
            half = math.sqrt(BRUSH * BRUSH - dy * dy) * self.app.rng.uniform(.8, 1.06)
            left, right = max(0, int(cx - half)), min(w, int(cx + half))
            if right > left:
                self.image.copySubImage(self.rubbed, left, y, left, y, right - left, 1)
        for ox in (-BRUSH * .6, 0, BRUSH * .6):
            for oy in (-BRUSH * .6, 0, BRUSH * .6):
                self.done_cells.add((int((cx + ox) * CELLS[0] / w), int((cy + oy) * CELLS[1] / h)))

    def reveal(self):
        """Следа достаточно: остаток штриховки ложится сам."""
        if self.fact("mark", t("rub_" + self.mark)):
            for y in range(BRUSH, PIXELS[1], BRUSH):
                for x in range(BRUSH, PIXELS[0], BRUSH):
                    self.dab(x, y)
            self.texture.load(self.image)
            self.finished = True

    def tick(self, dt):
        p = self.cu.on_plane((0, 0, 0), (0, 0, 1))
        if p is not None and abs(p.x) < .3 and abs(p.y) < .22:
            lift = .001 if self.cu.held == "sheet" else .012
            self.pencil.setPos(p.x, p.y, lift)

    def solve(self):
        super().solve()
        self.reveal()


TASKS = {"rub": Rub, "seal": Seal, "recorder": Recorder, "board": Board, "sensor": Sensor, "panel": Panel,
         "valve": Valve, "splice": Splice, "radio": Radio, "phone": Phone}


def _seal_demo(stage):
    stage.heading = 8
    stage.cu.distance = .42
    stage.cu.dolly = 1.0
    stage.fact("number", t("seal_number", n=stage.number))


def _rec_demo(stage):
    stage.opening = True
    stage.scroll = .22


def _board_demo(stage):
    stage.reading = 0
    stage.cards[0]["heading"] = 160


def _sensor_demo(stage):
    for screw in stage.screws:
        screw["out"] = True
    stage.opening = True
    stage.tape_len = .15


def _panel_demo(stage):
    stage.angle[2] = 0.0
    stage.state[2] = True


def _valve_demo(stage):
    stage.turned = 420
    stage.grime = .3


def _splice_demo(stage):
    stage.plugs[0]["socket"] = 2
    stage.place(stage.plugs[0])
    stage.plugs[1]["pos"] = Point3(.0, .12, .12)
    stage.place(stage.plugs[1])


def _radio_demo(stage):
    stage.freq = 16.6


def _rub_demo(stage):
    for k in range(260):
        stage.dab(60 + k * 2.1, 250 + math.sin(k * .5) * 170)
    stage.texture.load(stage.image)


def _phone_demo(stage):
    stage.lifted = True
    stage.turn = 120


# Для tools/cu_shots.py: имя → (задание, параметры, действия для второго кадра).
DEMO = {
    "log-open": ("rub", {"mark": "name"}, _rub_demo),
    "manifest-letter": ("rub", {"mark": "bird"}, _rub_demo),
    "rules-eleven": ("rub", {"mark": "rule"}, _rub_demo),
    "seal-first": ("seal", {"number": "Б-41"}, _seal_demo),
    "meter-first": ("recorder", {"mode": "first"}, _rec_demo),
    "meter-shift": ("recorder", {"mode": "shift"}, _rec_demo),
    "board-first": ("board", {"variant": "first"}, _board_demo),
    "board-second": ("board", {"variant": "second"}, _board_demo),
    "sensor-zero": ("sensor", {}, _sensor_demo),
    "panel-reserve": ("panel", {}, _panel_demo),
    "valve-backdraft": ("valve", {}, _valve_demo),
    "tape-splice": ("splice", {}, _splice_demo),
    "radio-aliya": ("radio", {}, _radio_demo),
    "phone-bird": ("phone", {}, _phone_demo),
}
