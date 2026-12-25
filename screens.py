"""Наглядные экраны: управление, карта объекта, концовки и настройки.

- управление — клавиатура и мышь; нажатая клавиша загорается и подписывается;
- карта — вид сверху на настоящую сцену (assets/map.jpg, tools/make_map.py):
  из меню это обзор объекта, во время смены — план с маршрутом к цели;
- концовки — три финала, каждый можно посмотреть сразу;
- настройки — слева живая картинка игры, на которой сразу видно, что меняет параметр.

Координаты записаны в точках кадра 1920×1080, q() переводит их в координаты интерфейса.
"""
import math

from direct.showbase.DirectObject import DirectObject
from panda3d.core import KeyboardButton, MouseButton, TextNode, Texture

import i18n
from i18n import tr
from keycaps import ACT, CREAM, DARK, MOVE, PLAIN, POST, ROLE, ROLES, disc, fan, mesh, plate, ribbon
from night import ENDING_CHOICES, NIGHT, ROOT, SITE, STORY, zone
from settings import BRIGHTNESS_STEPS, FOV_STEPS, SENSITIVITY_STEPS, VOLUME_STEPS

MAP_BOX = (-22.6, 23.6, -12.6, 18.2)            # xmin, xmax, ymin, ymax сцены на assets/map.jpg
BACK = (.0745, .0784, .0863, 1)                 # фон экранов и поле вокруг карты
PANEL = (.047, .051, .059, 1)
ROW = (.125, .130, .145, 1)
SOFT = (.72, .71, .68, 1)
MOVE_INK, ACT_INK, WINE = ROLES[MOVE][0], ROLES[ACT][0], ROLES[POST][0]
RED = (.88, .22, .17, 1)
PREVIEW = (128, 236, 860, 600)                  # окно с живой картинкой в настройках

KEYBOARD = [                                    # ряды: ширина первой клавиши и сами клавиши
    (78, "ESC 1 2 3 4 5 6 7 8 9 0"), (112, "TAB Q W E R T Y U I O P"),
    (134, "CAPS A S D F G H J K L"), (176, "SHIFT Z X C V B N M")]
LEGEND = [
    (MOVE, "keys_move", [("W", "key_w"), ("S", "key_s"), ("A", "key_a"), ("D", "key_d"),
                         ("SHIFT", "key_shift"), ("← →", "key_look")]),
    (ACT, "keys_act", [("E", "key_e"), ("F", "key_f"), ("M", "key_m"), ("J", "key_j"), ("ESC", "key_esc")]),
    (POST, "keys_post", [("1–4", "key_cams"), ("R", "key_r"), ("SPACE", "key_space"),
                         ("Q", "key_q"), ("Z", "key_z"), ("X", "key_x")])]
SPECIAL = {"ESC": KeyboardButton.escape(), "SPACE": KeyboardButton.space(), "SHIFT": KeyboardButton.shift(),
           "TAB": KeyboardButton.tab(), "CAPS": KeyboardButton.capsLock(), "←": KeyboardButton.left(),
           "→": KeyboardButton.right(), "↑": KeyboardButton.up(), "↓": KeyboardButton.down()}
MEANING = {key: text for _, _, items in LEGEND for keys, text in items for key in keys.split()}
MEANING.update({str(n): "key_cams" for n in range(1, 5)}, **{"↑": "key_look", "↓": "key_look"})
SENSES = 7.5                                    # насколько далеко рисуется сектор камеры, м


def q(x, y):
    return (x - 960) / 540, (540 - y) / 540


def code(key):
    return SPECIAL.get(key) or KeyboardButton.asciiKey(key.lower().encode())


def straighten(path, clear):
    """Убирает лишние углы из пути по клеткам: оставляет только нужные повороты."""
    if len(path) < 3:
        return path
    result, here = [path[0]], 0
    while here < len(path) - 1:
        there = len(path) - 1
        while there > here + 1 and not clear(*path[here], *path[there]):
            there -= 1
        result.append(path[there])
        here = there
    return result


class Screens(DirectObject):
    def __init__(self, app):
        self.app = app
        self.keys = {}
        self.walkers = []               # точки, бегущие по маршрутам карты: (узел, путь, длина, скорость)
        self.held = set()               # для проверки без окна: какие клавиши считать нажатыми
        self.wheel = 0.0
        self.shift_path = None
        self.accept("wheel_up", self.rolled)
        self.accept("wheel_down", self.rolled)

    def rolled(self):
        self.wheel = .35

    def reset(self):
        self.keys, self.walkers = {}, []
        self.live = self.look = self.sample = self.note = None

    # --- общее --------------------------------------------------------------------------
    def label(self, s, x, y, size, color=CREAM, bold=False, align=TextNode.ALeft, **kw):
        return self.app.ui.text(s, *q(x, y), size, color, bold, align=align, **kw)

    def box(self, x, y, w, h, color, r=8, parent=None):
        return plate(parent or self.app.ui.layer, *q(x, y), w / 540, h / 540, r / 540, color)

    def head(self, tag, title, back):
        """Шапка экрана: метка, название и выход внизу."""
        self.label(tr(tag), 128, 74, .04, ACT_INK, mono=True)
        self.label(tr(title), 126, 164, .11, CREAM, True)
        self.app.ui.link("[ESC]  " + tr("back"), *q(128, 1042), .046, back, hot=False, w=.7)

    # --- управление -----------------------------------------------------------------------
    def controls(self, back):
        ui = self.app.ui
        ui.rect(-4, 2.5, 8, 5, BACK)
        self.reset()
        self.head("controls_tag", "controls_title", back)
        self.box(104, 236, 1042, 474, PANEL, 14)
        for row, (first, names) in enumerate(KEYBOARD):
            x = 128
            for n, name in enumerate(names.split()):
                wide = 78 if n else first
                self.key(name, x, 256 + row * 86, wide)
                x += wide + 8
        self.key("SPACE", 390, 600, 430)
        for name, x, y in (("↑", 956, 514), ("←", 870, 600), ("↓", 956, 600), ("→", 1042, 600)):
            self.key(name, x, y, 78)
        # Мышь: корпус, кнопки, колесо.
        self.box(1328, 238, 284, 456, SOFT, 142)
        self.box(1331, 241, 278, 450, ROW, 139)
        arc = [math.radians(90 + k * 6) for k in range(16)]
        button = [q(1450, 400), q(1467, 416)] + [q(1470 + 134 * math.cos(a) - 3, 380 - 134 * math.sin(a)) for a in arc]
        self.mouse = {"LMB": fan(ui.layer, button + [q(1333, 416), q(1467, 416)], ROW),
                      "WHEEL": self.box(1448, 292, 44, 88, WINE, 22)}
        for x, y, w, h in ((1469, 241, 3, 51), (1469, 380, 3, 38), (1331, 418, 278, 3)):
            ui.rect(*q(x, y), w / 540, h / 540, SOFT)
        self.look = self.label(tr("mouse_look"), 1470, 566, .056, MOVE_INK, True, TextNode.ACenter)
        self.label(tr("mouse_click"), 1310, 330, .04, CREAM, align=TextNode.ARight, wrap=.3)
        self.label(tr("mouse_wheel"), 1632, 330, .04, CREAM, wrap=.36)
        # Что делает нажатая клавиша.
        self.box(1174, 96, 618, 92, PANEL, 14)
        self.live = self.label(tr("controls_try"), 1483, 153, .046, SOFT, align=TextNode.ACenter)
        for column, (role, title, items) in enumerate(LEGEND):
            x = 128 + column * 556
            self.label(tr(title), x, 772, .054, WINE_INK if role == POST else ROLES[role][0], True)
            for i, (key, text) in enumerate(items):
                left, top = x + i % 2 * 276, 796 + i // 2 * 64
                for part in key.split():
                    wide = 54 if len(part) == 1 else 30 + 16 * len(part)
                    self.key(part, left, top, wide, 52, "legend " + part)
                    left += wide + 6
                self.label(tr(text), left + 8, top + 36, .043)

    def key(self, name, x, y, w, h=78, slot=None):
        """Клавиша: нижняя грань, крышка и буква; цвет зависит от назначения."""
        role = ROLE.get(name, PLAIN)
        face, ink = ROLES[role]
        side = tuple(c * .6 for c in face[:3]) + (1,)
        node = self.app.ui.layer.attachNewNode("key " + name)
        node.setPos(*q(x, y)[:1], 0, q(x, y)[1])
        plate(node, 0, 0, w / 540, h / 540, 12 / 540, side)
        cap = node.attachNewNode("cap")
        top = plate(cap, 0, 0, w / 540, (h - 7) / 540, 12 / 540, face)
        text = TextNode("letter")
        text.setFont(self.app.font_mb)
        text.setText(name)
        text.setAlign(TextNode.ACenter)
        text.setTextColor(*ink)
        size = (.062 if len(name) == 1 else .036) * (h / 78 if len(name) == 1 else 1)
        letter = cap.attachNewNode(text)
        letter.setScale(size)
        letter.setPos(w / 1080, -.01, -(h - 7) / 1080 - size * .32)
        self.keys[slot or name] = (cap, top, text, face, ink)

    def pressed(self, name):
        if name in self.held:
            return True
        watcher = getattr(self.app, "mouseWatcherNode", None)
        if watcher is None:
            return False
        return watcher.isButtonDown(MouseButton.one() if name == "LMB" else code(name))

    def tick(self, dt):
        """Живая часть экранов: нажатые клавиши и точки на маршрутах."""
        self.wheel = max(0.0, self.wheel - dt)
        if self.keys:
            shown = None
            for slot, (cap, top, text, face, ink) in self.keys.items():
                name = slot.split()[-1]
                down = any(map(self.pressed, "1234")) if name == "1–4" else self.pressed(name)
                cap.setZ(-7 / 540 if down else 0)
                top.setColor(*(CREAM if down else face))
                text.setTextColor(*(DARK if down else ink))
                if down and name in MEANING:
                    shown = f"[{name if not name.isdigit() else '1–4'}]   " + tr(MEANING[name])
            click, roll = self.pressed("LMB"), self.wheel > 0 or "WHEEL" in self.held
            self.mouse["LMB"].setColor(*(MOVE_INK if click else ROW))
            self.mouse["WHEEL"].setColor(*(MOVE_INK if roll else WINE))
            if click or roll:
                shown = "[LMB]   " + tr("mouse_click") if click else "[WHEEL]   " + tr("mouse_wheel")
            self.app.ui.put(self.live, (shown or tr("controls_try")).replace("\n", " "))
            self.live.clearCard()
            self.live.setTextColor(*(CREAM if shown else SOFT))
        for walker in self.walkers:
            node, path, total, speed = walker
            self.follow(node, path, (self.app.elapsed * speed) % (total + 1.2))

    # --- карта -------------------------------------------------------------------------------
    def on_map(self, x, y):
        """Точка сцены (м) → координаты на экране карты."""
        x0, x1, y0, y1 = MAP_BOX
        left, top, wide, high = self.sheet
        return left + (x - x0) / (x1 - x0) * wide, top - (y1 - y) / (y1 - y0) * high

    def plan(self, back, tour=False):
        app, ui = self.app, self.app.ui
        ui.rect(-4, 2.5, 8, 5, BACK)
        self.reset()
        self.head("map_tag", "map_title", back)
        wide = 1160
        high = wide * (MAP_BOX[3] - MAP_BOX[2]) / (MAP_BOX[1] - MAP_BOX[0])
        self.sheet = (*q(104, 196), wide / 540, high / 540)
        left, top, w, h = self.sheet
        picture = mesh(ui.layer, [(left, top), (left, top - h), (left + w, top - h), (left + w, top)],
                       [(0, 1, 2), (0, 2, 3)], [(0, 1), (0, 0), (1, 0), (1, 1)], "map picture")
        texture = app.loader.loadTexture(filename_of("map.jpg"))
        texture.setMinfilter(Texture.FTLinearMipmapLinear)
        texture.setAnisotropicDegree(4)
        picture.setTexture(texture)
        self.cameras()
        (self.tour if tour else self.round)()
        for number, (key, name, xa, xb, ya, yb) in enumerate(self.rooms(), 1):
            x, z = self.on_map((xa + xb) / 2, yb)
            node = ui.plated((f"{number}  " if tour else "") + name.upper(), x, z - .062, .034, CREAM,
                             align=TextNode.ACenter, mono=True)
            node.setCardColor(*BACK[:3], .82)
        self.tick(0)                                # точки сразу на своих местах

    @staticmethod
    def rooms():
        names = {"T": tr("map_basement")}
        found = [(key, names.get(key, name), xa, xb, ya, yb) for key, name, xa, xb, ya, yb, _, _ in SITE["rooms"]]
        return found + [("C", i18n.corridor_name(), 8.0, 14.0, -2, .5)]

    def cameras(self):
        """Камеры и то, что они видят: веер упирается в стены своей комнаты."""
        for _, _, (x, y, _), (tx, ty, _) in SITE["cameras"]:
            room, middle, points = zone(x, y), math.atan2(ty - y, tx - x), [(x, y)]
            for i in range(-12, 13):
                a, far = middle + math.radians(i * 3), 0
                while far < SENSES and zone(x + math.cos(a) * (far + .2), y + math.sin(a) * (far + .2)) == room:
                    far += .2
                points.append((x + math.cos(a) * far, y + math.sin(a) * far))
            fan(self.app.ui.layer, [self.on_map(*p) for p in points], (*ACT_INK[:3], .2))
            disc(self.app.ui.layer, *self.on_map(x, y), .021, DARK)
            disc(self.app.ui.layer, *self.on_map(x, y), .015, ACT_INK)

    def route(self, start, goal):
        """Путь тем же поиском, которым ходит Сменщица, без лишних поворотов."""
        from threat import clear_line, detour
        if clear_line(*start, *goal):
            return [start, goal]
        return straighten([start, *detour(start, goal, 30000), goal], clear_line)

    def follow(self, node, path, far):
        """Ставит точку на расстояние far от начала пути."""
        for (ax, ay), (bx, by) in zip(path, path[1:]):
            step = math.hypot(bx - ax, by - ay)
            if far <= step:
                k = far / step if step else 0
                x, z = self.on_map(ax + (bx - ax) * k, ay + (by - ay) * k)
                node.setPos(x, 0, z)
                return
            far -= step
        x, z = self.on_map(*path[-1])
        node.setPos(x, 0, z)

    def trail(self, path, color, speed):
        """Светящаяся линия пути и точка, которая бежит по ней."""
        points = [self.on_map(*p) for p in path]
        ribbon(self.app.ui.layer, points, .036, (*color[:3], .25))
        ribbon(self.app.ui.layer, points, .011, color)
        dot = self.app.ui.layer.attachNewNode("walker")
        disc(dot, 0, 0, .026, DARK)
        disc(dot, 0, 0, .019, CREAM if color == MOVE_INK else RED)
        self.walkers.append((dot, path, sum(math.dist(a, b) for a, b in zip(path, path[1:])), speed))

    def tour(self):
        """Из меню: что где находится и как идёт Сменщица."""
        if self.shift_path is None:
            from watch import ROUTE, SPOTS
            stops = [SPOTS[key][:2] for key in ROUTE if key not in ("C1", "C2")]        # коридор — по дороге
            self.shift_path = [stops[0]]
            for a, b in zip(stops, stops[1:]):
                self.shift_path += self.route(a, b)[1:]
        self.trail(self.shift_path, RED, 5.0)
        for number, (key, name, *_) in enumerate(self.rooms(), 1):
            y = 236 + (number - 1) * 118
            self.box(1316, y, 52, 52, MOVE_INK, 10)
            self.label(str(number), 1342, y + 38, .052, DARK, True, TextNode.ACenter)
            self.label(name, 1390, y + 24, .046, CREAM, True)
            self.label(tr("room_" + key), 1390, y + 60, .036, SOFT, wrap=.8)
        self.legend(((RED, "map_shifter"), (ACT_INK, "map_camera")))

    def round(self):
        """Во время смены: где игрок, куда идти и по какому пути."""
        app, ui = self.app, self.app.ui
        names = {key: name for key, name, *_ in self.rooms()}
        tasks = app.record.tasks()
        if app.watch.active:
            tasks = [app.watch.job] if app.watch.job else ["monitor"]
        here = (app.x, app.y)
        goals = [(SITE["stations"][key][1:3], key) for key in tasks]
        near = min(goals, key=lambda goal: math.dist(here, goal[0]))
        from night import nearest_walkable
        foot = nearest_walkable(*near[0])
        if foot and math.dist(here, foot) > 1.2:
            self.trail(self.route(here, tuple(foot)), MOVE_INK, 6.0)
        self.label(tr("map_points"), 1316, 262, .04, ACT_INK, mono=True)
        for number, (spot, key) in enumerate(goals, 1):
            x, z = self.on_map(*spot)
            disc(ui.layer, x, z, .040, DARK)
            disc(ui.layer, x, z, .034, MOVE_INK)
            ui.text(str(number), x, z - .016, .046, DARK, True, align=TextNode.ACenter)
            y = 300 + (number - 1) * 118
            self.box(1316, y, 52, 52, MOVE_INK, 10)
            self.label(str(number), 1342, y + 38, .052, DARK, True, TextNode.ACenter)
            self.label(SITE["stations"][key][0], 1390, y + 24, .044, CREAM, True, wrap=.8)
            lines = 2 if len(SITE["stations"][key][0]) > 24 else 1
            self.label(names.get(SITE["stations"][key][4], ""), 1390, y + 24 + lines * 34, .036, SOFT)
        self.player(*here)
        self.legend(((CREAM, "map_you"), (MOVE_INK, "map_route"), (ACT_INK, "map_camera")))

    def player(self, x, y):
        """Стрелка: где стоит игрок и куда смотрит."""
        h = math.radians(self.app.heading)
        ahead, side = (-math.sin(h), math.cos(h)), (math.cos(h), math.sin(h))
        cx, cz = self.on_map(x, y)
        for grow, color in ((1.45, DARK), (1.0, CREAM)):
            points = [(cx + (ahead[0] * f + side[0] * s) * grow, cz + (ahead[1] * f + side[1] * s) * grow)
                      for f, s in ((.052, 0), (-.034, -.032), (-.016, 0), (-.034, .032))]
            fan(self.app.ui.layer, points, color)
            ribbon(self.app.ui.layer, points + points[:1], .006, color)

    def legend(self, items):
        for i, (color, text) in enumerate(items):
            y = 868 + i * 48
            disc(self.app.ui.layer, *q(1342, y), .017, color)
            self.label(tr(text), 1390, y + 9, .036, SOFT, wrap=.8)

    # --- концовки ---------------------------------------------------------------------------------
    def endings(self, back, play):
        """Три карточки: кадр финала, название и ответы, которые к нему ведут."""
        ui = self.app.ui
        ui.rect(-4, 2.5, 8, 5, BACK)
        self.reset()
        self.head("endings_tag", "endings_title", back)
        self.label(tr("endings_hint"), 1792, 164, .042, SOFT, align=TextNode.ARight)
        steps = {step["id"]: step for step in NIGHT}
        for i, (key, choices) in enumerate(ENDING_CHOICES.items()):
            x, y, w, high = 128 + i * 568, 236, 528, 297
            button = ui.btn("", *q(x, y), w / 540, lambda key=key: play(key), h=720 / 540)
            button["frameColor"] = (ROW, WINE, (.2, .13, .13, 1), ROW)
            left, top = q(x, y)
            right, low = left + w / 540, top - high / 540
            picture = mesh(ui.layer, [(left, top), (left, low), (right, low), (right, top)],
                           [(0, 1, 2), (0, 2, 3)], [(0, 1), (0, 0), (1, 0), (1, 1)], "ending picture")
            texture = self.app.loader.loadTexture(filename_of(f"ending-{key}.jpg"))
            texture.setMinfilter(Texture.FTLinearMipmapLinear)
            picture.setTexture(texture)
            title, subtitle, _ = STORY["endings"][key]
            self.key(str(i + 1), x + 24, y + high + 28, 60, 64)
            self.label(title, x + 104, y + high + 56, .064, CREAM, True)
            self.label(subtitle, x + 104, y + high + 94, .042, ACT_INK)
            self.label(tr("endings_how"), x + 24, y + high + 160, .036, SOFT, mono=True)
            line = y + high + 206
            for step, choice in choices.items():
                text = self.label("–  " + steps[step]["opts"][choice].rstrip("."), x + 24, line, .043, CREAM, wrap=(w - 48) / 540)
                line += text.getNumRows() * 32 + 16

    # --- настройки ------------------------------------------------------------------------------
    def settings(self, rows, back):
        """rows: (ключ, значение, номер шага, сколько шагов, действие)."""
        ui, s = self.app.ui, self.app.settings
        self.reset()
        x, y, w, h = PREVIEW
        left, top = q(x, y)
        ui.rect(-4, 2.5, 8, 2.5 - top, BACK)                                    # рамка вокруг живой картинки
        ui.rect(-4, top - h / 540, 8, 4, BACK)
        ui.rect(-4, top + .01, 4 + left, h / 540 + .02, BACK)
        ui.rect(left + w / 540, top + .01, 5, h / 540 + .02, BACK)
        self.head("settings_tag", "settings", back)
        self.label(tr("settings_preview"), x + w, 222, .036, SOFT, align=TextNode.ARight)
        if s.objective_marker:
            mark = ui.text("•\n12 м", *q(x + 430, y + 150), .05, MOVE_INK, align=TextNode.ACenter, mono=True)
            mark.setShadow(.05, .05)
            mark.setShadowColor(0, 0, 0, .8)
        if s.subtitles:
            ui.put(ui.plated("", *q(x + w / 2, y + h - 40), .044, CREAM, align=TextNode.ACenter), tr("settings_sample"))
        self.note = self.label(tr("settings_hint"), x, 900, .046, SOFT, wrap=w / 540)
        for i, (key, value, step, steps, act) in enumerate(rows):
            self.row(key, value, step, steps, act, 1020, 236 + i * 86)

    def row(self, key, value, step, steps, act, x, y):
        from direct.gui import DirectGuiGlobals as DGG
        ui = self.app.ui
        button = ui.btn("", *q(x, y), 772 / 540, act, h=76 / 540)
        button["frameColor"] = (ROW, WINE, (.2, .13, .13, 1), ROW)
        button.bind(DGG.ENTER, lambda _: self.hint(key))
        button.bind(DGG.EXIT, lambda _: self.hint(None))
        self.label(tr("set_" + key), x + 24, y + 48, .046, CREAM, True)
        self.label(value, x + 748, y + (42 if steps > 2 else 48), .046, MOVE_INK, True, TextNode.ARight)
        wide = 124 / steps
        for i in range(steps if steps > 2 else 0):
            self.box(x + 624 + i * wide, y + 56, wide - 5, 7, MOVE_INK if i <= step else (.27, .27, .29, 1), 3)

    def hint(self, key):
        """Под картинкой: что меняет строка, на которую навели мышь."""
        if self.note:
            self.note.setText(tr("about_" + key) if key else tr("settings_hint"))
            self.note.setTextColor(*(CREAM if key else SOFT))


WINE_INK = (.80, .36, .30, 1)                   # бордовый посветлее: читается буквами на тёмном


def filename_of(name):
    from world import filename
    return filename(ROOT / "assets" / name)


def steps_of(settings):
    """Числовые параметры и их ступени — для полосок в строках настроек."""
    def nearest(steps, value):
        return min(range(len(steps)), key=lambda i: abs(steps[i] - value))
    return {"volume": (nearest(VOLUME_STEPS, settings.volume), len(VOLUME_STEPS)),
            "sensitivity": (nearest(SENSITIVITY_STEPS, settings.sensitivity), len(SENSITIVITY_STEPS)),
            "fov": (nearest(FOV_STEPS, settings.fov), len(FOV_STEPS)),
            "brightness": (nearest(BRIGHTNESS_STEPS, settings.brightness), len(BRIGHTNESS_STEPS))}
