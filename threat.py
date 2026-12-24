"""Эпизоды, где игрок прячется или убегает (боевой системы нет).

1. Подвал (шаг locker-hide). Вентилятор встаёт, сзади шаги. Можно:
   * добежать по пандусу наверх в коридор;
   * спрятаться в шкафу (E): камера уходит внутрь, видны прорези дверцы.
     Фигура подходит, ждёт и уходит. Выйти раньше — значит выдать себя.
2. Финал (шаг exit). Когда игрок выходит в коридор, за спиной появляется
   фигура, и лампы гаснут там, где она прошла. Правило то же, что у камер:
   * под взглядом она замирает и стоит ещё немного после того, как игрок
     отвернулся, но с каждым разом всё меньше;
   * долго смотреть нельзя: через несколько секунд взгляд перестаёт её держать;
   * засов поддаётся в несколько приёмов и только если стоять к двери лицом.
     Законченный приём не пропадает, начатый — срывается.
   Поэтому нужно чередовать: приём — оглянуться — приём. Её шаги слышно,
   тишина значит, что она стоит. После провала попытка чуть легче.

Параметры эпизодов (скорость, задержка, время засова) лежат в шагах
data/night.json в полях "hide" и "escape".
"""
import math
from heapq import heappop, heappush

from panda3d.core import Point3, Vec3

from i18n import tr
from night import SITE, floor_z, walkable, zone
from squeeze import sq

LOCKER_EYE = (21.85, 10.40, -1.1)     # глаза у прорезей дверцы шкафа
LOCKER_FRONT = (21.35, 8.95)          # где фигура останавливается перед дверцей
# Маршруты фигуры в подвале: в обход стола с регистратором.
TO_LOCKER = [sq(18.6, 14.6), sq(19.6, 10.6), LOCKER_FRONT]
FROM_LOCKER = [sq(20.2, 12.4), sq(18.6, 14.6), sq(18.8, 19.2)]
CATCH_DISTANCE = .62
SPARE_STARTS = ((18.3, 16.2), (21.8, 14.9), (21.5, 17.0))     # дальние углы: если игрок оказался у обычной точки появления
MIN_START = 3.0                                 # ближе этого к игроку фигура не появляется
LOOK_DOT = .80                                  # косинус угла, в котором фигура считается увиденной
STRIDE = .72                                    # метров между её слышными шагами
CELL = .25                                      # шаг сетки для поиска обхода


def clear_line(ax, ay, bx, by):
    """Можно ли пройти от точки к точке по прямой."""
    n = max(1, int(math.hypot(bx - ax, by - ay) / .15))
    return all(walkable(ax + (bx - ax) * i / n, ay + (by - ay) * i / n) for i in range(1, n))


def detour(start, goal, limit=4000):
    """Обход препятствий: точки пути по сетке (поиск A*); пустой список — пути нет."""
    first = (round(start[0] / CELL), round(start[1] / CELL))
    last = (round(goal[0] / CELL), round(goal[1] / CELL))

    def left(cell):
        return abs(cell[0] - last[0]) + abs(cell[1] - last[1])

    came = {first: None}
    queue = [(left(first), 0, first)]
    while queue and len(came) < limit:
        _, steps, cell = heappop(queue)
        if max(abs(cell[0] - last[0]), abs(cell[1] - last[1])) <= 1:
            path = []
            while cell is not None:
                path.append((cell[0] * CELL, cell[1] * CELL))
                cell = came[cell]
            return path[::-1]
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            near = (cell[0] + dx, cell[1] + dy)
            if near not in came and walkable(near[0] * CELL, near[1] * CELL):
                came[near] = cell
                heappush(queue, (steps + 1 + left(near), steps + 1, near))
    return []


class Hunt:
    def __init__(self, app):
        self.app = app
        self.active = False
        self.kind = None            # "basement" или "escape"
        self.params = {}
        self.clock = 0.0
        self.pos = None             # [x, y] фигуры
        self.done_step = None       # эпизод этого шага уже пройден
        self.hide_clock = 0.0
        self.hide_phase = None      # approach / wait / leave
        self.bolt = 0.0             # прогресс засова 0..1
        self.tries = 0              # сколько раз погоня уже провалена
        self.unbolting = False

    # --- запуск ---------------------------------------------------------------
    def check_start(self):
        """Вызывается в режиме обхода: не пора ли начать эпизод текущего шага?"""
        app = self.app
        step = app.record.step
        if self.active or self.done_step == app.record.index or app.record.case:
            return
        if "hide" in step:
            place = sq(*step["hide"]["hunter_start"])       # в данных — координаты до сжатия комнат
            if math.hypot(app.x - place[0], app.y - place[1]) < MIN_START:
                place = max((place, *SPARE_STARTS), key=lambda p: math.hypot(app.x - p[0], app.y - p[1]))
            self.start("basement", step["hide"], place)
            app.audio.play("knocks")
            app.tell(tr("hunt_warning"), 5)
        elif "escape" in step and zone(app.x, app.y) == "C":
            params = step["escape"]
            self.start("escape", params, [params["start_x"], 0.0])
            self.lamps_behind(.12)
            app.audio.play("stinger", .7)
            app.scare(.6)
            app.tell(tr("escape_warning"), 6)

    def start(self, kind, params, position):
        self.active = True
        self.kind = kind
        self.params = params
        self.clock = 0.0
        self.pos = list(position)
        self.waypoint = None
        self.look_again = 0.0
        self.bolt = 0.0
        self.unbolting = False
        self.path = 0.0             # пройденный фигурой путь: по нему выбирается кадр шага
        self.heard = 0.0            # путь, на котором слышен следующий шаг
        self.still = 0.0            # сколько секунд она ещё стоит
        self.gaze = params.get("gaze", 0.0)     # сколько секунд взгляд ещё может её держать
        self.looks = 0              # сколько раз на неё оглядывались
        self.looking = False
        self.passed = set()         # лампы, под которыми она прошла
        self.ease = 1 + params.get("ease", 0.0) * min(3, self.tries)
        self.place_figure()

    def lamps_behind(self, interval=0.0):
        """Гасит лампы коридора там, где фигура уже прошла: пока лампа горит,
        фигура видна под ней, а за её спиной остаётся темнота."""
        lights = self.app.site.lights
        gone = [i for i in lights.select("C") if i not in self.passed and lights.lamps[i][0] > self.pos[0] + 1.6]
        for n, i in enumerate(sorted(gone, key=lambda i: -lights.lamps[i][0])):
            self.passed.add(i)
            lights.pending_off.append((lights.clock + n * interval, i))

    def stop(self, done=True):
        if done:
            self.done_step = self.app.record.index
            self.tries = 0
        elif self.kind == "escape":
            self.tries += 1
        self.active = False
        self.kind = None
        self.hide_phase = None
        self.unbolting = False
        self.app.site.pose(self.app.site.visitor)
        self.app.site.lights.restore()

    # --- кадр -----------------------------------------------------------------
    def update(self, dt):
        app = self.app
        if not self.active:
            return
        if app.mode == "hide":
            self.update_hiding(dt)
            return
        if app.mode != "walk":
            return
        self.clock += dt
        if self.kind == "basement" and zone(app.x, app.y) != "T":
            self.stop()
            app.survive(escaped=True)
            return
        if self.kind == "escape":
            self.update_bolt(dt)
            if not self.active:
                return
        if self.clock < self.params["delay"]:
            return
        if self.kind == "escape":
            if not self.held_by_look(dt):
                self.head_for(app.x, app.y, self.params["speed"] / self.ease * dt, dt)
                self.lamps_behind()
        else:
            self.head_for(app.x, app.y, self.params["speed"] * dt, dt)
        distance = math.hypot(app.x - self.pos[0], app.y - self.pos[1])
        app.scare(max(0.0, .85 - distance / 9.0))
        if distance < CATCH_DISTANCE:
            app.caught(tr("caught_exit") if self.kind == "escape" else tr("caught_body"))

    def seen(self):
        """Смотрит ли игрок на фигуру (не дальше params["sight"], без стены между ними)."""
        app = self.app
        dx, dy = self.pos[0] - app.x, self.pos[1] - app.y
        distance = math.hypot(dx, dy)
        if distance > self.params["sight"] or distance < 1e-3:
            return False
        angle = math.radians(app.heading)
        facing = (-math.sin(angle) * dx + math.cos(angle) * dy) / distance
        return facing > LOOK_DOT and clear_line(app.x, app.y, *self.pos)

    def held_by_look(self, dt):
        """Стоит ли фигура: под взглядом и ещё немного после него."""
        looking = self.seen()
        if looking and self.gaze > 0:
            self.gaze -= dt
            if not self.looking:
                self.looks += 1
                if self.looks == 1:
                    self.app.subtitle(tr("escape_still"), 3)
            # Каждый следующий взгляд держит её меньше.
            self.still = self.params["still"] * self.params["still_fade"] ** (self.looks - 1) * self.ease
            if self.gaze <= 0:
                self.still = 0.0
                self.app.subtitle(tr("escape_gaze_lost"), 3)
                self.app.site.lights.flicker("C", .5, .9)
        elif not looking:
            self.gaze = min(self.params["gaze"], max(self.gaze, 0.0) + dt * .5)
            self.still = max(0.0, self.still - dt)
        self.looking = looking
        return self.still > 0

    def head_for(self, x, y, length, dt):
        """Идёт к цели: по прямой, а если на пути стол или ящики — в обход."""
        self.look_again -= dt
        if self.look_again <= 0 or self.waypoint is None:
            near = math.hypot(x - self.pos[0], y - self.pos[1]) < 2.5
            self.look_again = .05 if near else .25
            self.waypoint = (x, y)
            if not clear_line(*self.pos, x, y):
                # Самая дальняя точка обхода, до которой можно дойти по прямой.
                path = detour(self.pos, (x, y))[:24]
                if path:
                    self.waypoint = path[0]
                else:
                    self.look_again = 1.0           # пути нет: не искать его каждый миг
                for point in path[1:]:
                    if not clear_line(*self.pos, *point):
                        break
                    self.waypoint = point
        self.step_towards(*self.waypoint, length)

    def step_towards(self, x, y, length):
        """Шаг фигуры к цели с обходом препятствий по осям (как у игрока)."""
        dx, dy = x - self.pos[0], y - self.pos[1]
        distance = math.hypot(dx, dy)
        if distance < 1e-3:
            return
        old = tuple(self.pos)
        sx, sy = dx / distance * length, dy / distance * length
        moved = False
        if walkable(self.pos[0] + sx, self.pos[1]):
            self.pos[0] += sx
            moved = True
        if walkable(self.pos[0], self.pos[1] + sy):
            self.pos[1] += sy
            moved = True
        if not moved:
            # Упёрлась в препятствие: шаг вбок, чтобы обойти его.
            side = (-dy / distance * length, dx / distance * length)
            if walkable(self.pos[0] + side[0], self.pos[1] + side[1]):
                self.pos[0] += side[0]
                self.pos[1] += side[1]
        self.path += math.dist(old, self.pos)
        self.place_figure(face=(x, y))
        self.app.site.pose(self.app.site.visitor, self.path)
        if self.path >= self.heard:
            self.heard = self.path + STRIDE
            self.app.audio.play_at("step", Point3(*self.pos, floor_z(*self.pos)), 1.0)

    def place_figure(self, face=None):
        figure = self.app.site.visitor
        x, y = self.pos
        figure.setPos(x, y, floor_z(x, y))
        if face:
            figure.lookAt(Point3(face[0], face[1], floor_z(x, y)))

    # --- засов наружной двери ---------------------------------------------------
    def start_unbolt(self):
        if not self.unbolting:
            self.unbolting = True
            self.app.audio.play("creak", .8)

    def update_bolt(self, dt):
        """Засов идёт приёмами. Отвернулся или отошёл — начатый приём срывается, готовые остаются."""
        app = self.app
        _, ex, ey, _, _ = SITE["stations"]["exit"]
        near = math.hypot(app.x - ex, app.y - ey) < 3.3     # как дальность осмотра (E)
        if not self.unbolting:
            return
        parts = self.params["parts"]
        done = int(self.bolt * parts + 1e-6)
        angle = math.radians(app.heading)
        facing = -math.sin(angle) * (ex - app.x) + math.cos(angle) * (ey - app.y) > 0
        if not near or not facing:
            self.unbolting = near           # рядом с дверью продолжит сам, когда повернётся обратно
            self.bolt = done / parts
            return
        self.bolt = min(1.0, self.bolt + dt / (self.params["hold"] * parts))
        if int(self.bolt * parts + 1e-6) > done and self.bolt < 1.0:
            app.audio.play("contact", .9)
        app.tell(tr("unbolting", done=int(self.bolt * parts + 1e-6), parts=parts), .3)
        if self.bolt >= 1.0:
            self.stop()
            app.audio.play("slam", .6)
            app.tell(tr("door_opens"), 3)
            app.story_dialog()

    # --- шкаф ----------------------------------------------------------------------
    def enter_locker(self):
        app = self.app
        app.page("hide")
        app.ui.slats()
        self.hide_clock = 0.0
        self.hide_phase = "approach"
        self.route = list(TO_LOCKER)
        self.waypoint = None
        app.audio.play("creak", .9)
        app.camera.setPos(*LOCKER_EYE)
        app.camera.setHpr(180, -4, 0)

    def update_hiding(self, dt):
        app = self.app
        self.hide_clock += dt
        speed = self.params["speed"] * .7
        app.camera.setHpr(180 + 3 * math.sin(self.hide_clock * .7), -4 + math.sin(self.hide_clock * 1.6), 0)
        if self.hide_phase == "approach":
            if self.follow_route(speed * dt, dt) or self.hide_clock > 14:
                self.pos = list(LOCKER_FRONT)
                self.hide_phase = "wait"
                self.hide_clock = 0.0
                app.audio.play_at("knocks", Vec3(21.85, 10.4, -1.3), .9)
                app.scare(1.0)
        elif self.hide_phase == "wait":
            self.place_figure(face=(LOCKER_EYE[0], LOCKER_EYE[1]))
            app.scare(.9)
            if self.hide_clock > self.params["wait"]:
                self.hide_phase = "leave"
                self.hide_clock = 0.0
                self.route = list(FROM_LOCKER)
                self.waypoint = None
        elif self.hide_phase == "leave":
            self.follow_route(speed * dt, dt)
            if self.hide_clock > 3.2:
                self.app.site.visitor.hide()
                self.stop()
                app.survive(escaped=False)

    def follow_route(self, length, dt):
        """Идёт по точкам маршрута. True — дошла до последней."""
        while self.route:
            tx, ty = self.route[0]
            if math.hypot(tx - self.pos[0], ty - self.pos[1]) < .2:
                self.route.pop(0)
                self.waypoint = None
                continue
            self.head_for(tx, ty, length, dt)
            return False
        return True

    def leave_locker(self):
        """Игрок выходит из шкафа: если фигура ещё рядом — пойман."""
        if self.hide_phase in ("approach", "wait"):
            self.app.caught(tr("left_too_early") + "\n\n" + tr("caught_body"))
        elif self.hide_phase == "leave":
            self.app.site.visitor.hide()
            self.stop()
            self.app.survive(escaped=False)

    def behind_player(self, distance):
        app = self.app
        angle = math.radians(app.heading)
        return Vec3(app.x + math.sin(angle) * distance, app.y - math.cos(angle) * distance, floor_z(app.x, app.y) + .1)
