"""Нарисованные клавиши: прямо в строках интерфейса и на экране управления.

В тексте клавиша записывается как [E] или [ SPACE ]. Функция keyed() заменяет такую
запись картинкой: Panda3D умеет вставлять готовый рисунок в строку (TextGraphic).
Цвет клавиши говорит, для чего она: ходьба, действие или пульт.
"""
import math
import re

from panda3d.core import (CardMaker, Filename, Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat,
                          GeomVertexWriter, NodePath, PNMImage, PNMTextMaker, SamplerState, TextGraphic,
                          TextPropertiesManager, Texture, TransparencyAttrib)

from night import ROOT

DARK = (.0745, .0784, .0863, 1)
CREAM = (.96, .94, .87, 1)
MOVE, ACT, POST, PLAIN = "move", "act", "post", "plain"
ROLES = {                       # цвет клавиши, цвет буквы
    MOVE: ((.914, .663, .294, 1), DARK),
    ACT: ((.875, .604, .545, 1), DARK),
    POST: ((.557, .180, .149, 1), CREAM),
    PLAIN: ((.125, .130, .145, 1), (.33, .34, .37, 1)),
}
ROLE = {key: role for role, keys in ((MOVE, "W A S D WASD SHIFT ← ↑ → ↓"),
                                     (ACT, "E F M J ESC ENTER MOUSE LMB WHEEL"),
                                     (POST, "1 2 3 4 1–4 Q R Z X SPACE")) for key in keys.split()}
TOKEN = re.compile(r"\[ ?(" + "|".join(sorted(map(re.escape, ROLE), key=len, reverse=True)) + r") ?\]")
SIZE = 64                       # высота картинки клавиши в пикселях
ROUND = 160                     # размер круга, из которого берутся скруглённые углы
_made = set()


def keyed(text):
    """Заменяет [E] на рисунок клавиши; остальной текст не меняется."""
    return TOKEN.sub(lambda m: "\5" + graphic(m[1]) + "\5", text) if "[" in text else text


def graphic(key):
    """Регистрирует рисунок клавиши при первом обращении и возвращает его имя."""
    name = "key-" + key
    if name not in _made:
        image = mouse_image(key) if key in ("MOUSE", "LMB", "WHEEL") else key_image(key)
        wide = 1.5 * image.getXSize() / SIZE
        maker = CardMaker(name)
        maker.setFrame(.04, wide - .04, -.43, .99)
        node = NodePath(maker.generate())
        node.setTexture(sheet(image, name))
        node.setTransparency(TransparencyAttrib.MAlpha)
        node.setColor(1, 1, 1, 1, 10)           # цвет строки не должен перекрашивать клавишу
        node.setColorScaleOff(10)
        TextPropertiesManager.getGlobalPtr().setGraphic(name, TextGraphic(node, 0, wide, 0, 1))
        _made.add(name)
    return name


def sheet(image, name):
    texture = Texture(name)
    texture.load(image)
    texture.setMinfilter(SamplerState.FT_linear_mipmap_linear)
    texture.setWrapU(SamplerState.WM_clamp)
    texture.setWrapV(SamplerState.WM_clamp)
    return texture


def rounded(image, x, y, w, h, r, color, alpha=1.0):
    """Закрашивает прямоугольник со скруглёнными углами и мягким краем."""
    for i in range(max(0, int(x)), min(image.getXSize(), int(x + w) + 1)):
        for j in range(max(0, int(y)), min(image.getYSize(), int(y + h) + 1)):
            dx = max(x + r - i - .5, i + .5 - (x + w - r), 0)
            dy = max(y + r - j - .5, j + .5 - (y + h - r), 0)
            cover = min(1.0, max(0.0, r + .5 - (dx * dx + dy * dy) ** .5)) * alpha
            if cover > 0:
                old = image.getAlpha(i, j)
                share = cover / (cover + old * (1 - cover))
                was = image.getXel(i, j)
                image.setXel(i, j, *(was[k] + (color[k] - was[k]) * share for k in range(3)))
                image.setAlpha(i, j, cover + old * (1 - cover))


def blank(w, h):
    image = PNMImage(w, h, 4)
    image.fill(0, 0, 0)
    image.alphaFill(0)
    return image


def key_image(key):
    face, ink = ROLES[ROLE[key]]
    maker = PNMTextMaker(Filename.fromOsSpecific(str(ROOT / "assets/fonts/LiberationMono-Bold.ttf")), 0)
    maker.setPixelSize(38 if len(key) == 1 else 27)
    maker.setAlign(PNMTextMaker.ACenter)
    maker.setFg(ink)
    wide = SIZE if len(key) == 1 else 30 + maker.calcWidth(key)
    image = blank(wide, SIZE)
    rounded(image, 1, 3, wide - 2, SIZE - 4, 11, [c * .62 for c in face[:3]])       # нижняя грань клавиши
    rounded(image, 1, 1, wide - 2, SIZE - 8, 11, face)
    maker.generateInto(key, image, wide // 2, 41 if len(key) == 1 else 37)
    return image


def mouse_image(key):
    """Маленькая мышь: подсвечена кнопка или колесо."""
    line, body, lit = ROLES[ACT][0], (.13, .135, .15), ROLES[MOVE][0]
    image = blank(48, SIZE)
    rounded(image, 1, 1, 46, SIZE - 2, 21, line)
    rounded(image, 4, 4, 40, SIZE - 8, 18, body)
    if key == "LMB":
        rounded(image, 5, 5, 17, 23, 9, lit)
    rounded(image, 4, 28, 40, 2.5, 1, line)
    rounded(image, 22.7, 4, 2.6, 25, 1, line)
    rounded(image, 19.5, 11, 9, 14, 4, lit if key == "WHEEL" else line)
    return image


# --- фигуры для экранов ---------------------------------------------------------------
_corner = []


def corner():
    """Круг с мягким краем: из его четвертей собираются скруглённые плашки."""
    if not _corner:
        image = blank(ROUND, ROUND)
        image.fill(1, 1, 1)
        middle = (ROUND - 1) / 2
        for i in range(ROUND):
            for j in range(ROUND):
                image.setAlpha(i, j, min(1.0, max(0.0, middle - math.hypot(i - middle, j - middle))))
        _corner.append(sheet(image, "round"))
    return _corner[0]


def mesh(parent, points, faces, uvs=None, name="shape"):
    data = GeomVertexData(name, GeomVertexFormat.getV3t2() if uvs else GeomVertexFormat.getV3(), Geom.UHStatic)
    vertex = GeomVertexWriter(data, "vertex")
    for x, z in points:
        vertex.addData3(x, 0, z)
    if uvs:
        texcoord = GeomVertexWriter(data, "texcoord")
        for u, v in uvs:
            texcoord.addData2(u, v)
    triangles = GeomTriangles(Geom.UHStatic)
    for face in faces:
        triangles.addVertices(*face)
    geom = Geom(data)
    geom.addPrimitive(triangles)
    node = GeomNode(name)
    node.addGeom(geom)
    path = parent.attachNewNode(node)
    path.setTwoSided(True)
    path.setTransparency(TransparencyAttrib.MAlpha)
    return path


def plate(parent, x, z, w, h, r, color, name="plate"):
    """Плашка со скруглёнными углами: x, z — левый верхний угол."""
    r = min(r, w / 2, h / 2)
    xs, us = (0, r, w - r, w), (0, .5, .5, 1)
    zs, vs = (0, -r, r - h, -h), (1, .5, .5, 0)
    points = [(a, b) for b in zs for a in xs]
    uvs = [(a, b) for b in vs for a in us]
    faces = [f for j in range(3) for i in range(3)
             for k in (j * 4 + i,) for f in ((k, k + 4, k + 5), (k, k + 5, k + 1))]
    path = mesh(parent, points, faces, uvs, name)
    path.setTexture(corner())
    path.setPos(x, 0, z)
    path.setColor(*color)
    return path


def disc(parent, x, z, r, color):
    path = plate(parent, -r, r, 2 * r, 2 * r, r, color, "disc")
    path.flattenLight()
    path.setPos(x, 0, z)
    return path


def fan(parent, points, color):
    """Выпуклая или звёздная фигура: первая точка — центр веера."""
    path = mesh(parent, points, [(0, i, i + 1) for i in range(1, len(points) - 1)])
    path.setColor(*color)
    return path


def ribbon(parent, points, width, color):
    """Линия заданной толщины через точки, углы закрыты кругами."""
    group = parent.attachNewNode("ribbon")
    for (ax, az), (bx, bz) in zip(points, points[1:]):
        length = max(1e-6, ((bx - ax) ** 2 + (bz - az) ** 2) ** .5)
        nx, nz = -(bz - az) / length * width / 2, (bx - ax) / length * width / 2
        strip = mesh(group, [(ax + nx, az + nz), (ax - nx, az - nz), (bx - nx, bz - nz), (bx + nx, bz + nz)],
                     [(0, 1, 2), (0, 2, 3)], [(.5, 1), (.5, 0), (.5, 0), (.5, 1)])
        strip.setTexture(corner())          # края круга мягкие — и у линии нет «лесенки»
        strip.setColor(*color)
    if color[3] >= 1:
        for x, z in points:
            disc(group, x, z, width / 2, color)
    return group
