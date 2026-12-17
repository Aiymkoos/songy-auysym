"""Эпизоды, где игрок прячется или убегает (боевой системы нет).

1. Подвал (шаг locker-hide). Вентилятор встаёт, сзади шаги. Можно:
   * добежать по пандусу наверх в коридор;
   * спрятаться в шкафу (E): камера уходит внутрь, видны прорези дверцы.
     Фигура подходит, ждёт и уходит. Выйти раньше — значит выдать себя.
2. Финал (шаг exit). Когда игрок выходит в коридор, лампы гаснут одна за
   другой с восточного конца, оттуда идёт фигура. Засов наружной двери
   поддаётся за несколько секунд — нельзя мешкать.

Параметры эпизодов (скорость, задержка, время засова) лежат в шагах
data/night.json в полях "hide" и "escape".
"""
import math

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
        self.unbolting = False

    # --- запуск ---------------------------------------------------------------
    def check_start(self):
        """Вызывается в режиме обхода: не пора ли начать эпизод текущего шага?"""
        app = self.app
        step = app.record.step
        if self.active or self.done_step == app.record.index or app.record.case:
            return
        if "hide" in step:
            self.start("basement", step["hide"], step["hide"]["hunter_start"])
            app.audio.play("knocks")
            app.tell(tr("hunt_warning"), 5)
        elif "escape" in step and zone(app.x, app.y) == "C":
            params = step["escape"]
            self.start("escape", params, [params["start_x"], 0.0])
            self.schedule_lamps(params)
            app.audio.play("stinger", .7)
            app.scare(.6)
            app.tell(tr("escape_warning"), 6)

    def start(self, kind, params, position):
        self.active = True
        self.kind = kind
        self.params = params
        self.clock = 0.0
        self.pos = list(position)
        self.bolt = 0.0
        self.unbolting = False
        self.place_figure()

    def schedule_lamps(self, params):
        """Лампы коридора гаснут сразу после того, как фигура прошла под ними:
        пока лампа горит, фигура видна силуэтом на её фоне."""
        lights = self.app.site.lights
        for i in lights.select("C"):
            x = lights.lamps[i][0]
            when = params["delay"] + (max(0.0, params["start_x"] - x) + 1.6) / params["speed"]
            lights.pending_off.append((lights.clock + max(.2, when), i))

    def stop(self, done=True):
        if done:
            self.done_step = self.app.record.index
        self.active = False
        self.kind = None
        self.hide_phase = None
        self.unbolting = False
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
        self.step_towards(app.x, app.y, self.params["speed"] * dt)
        distance = math.hypot(app.x - self.pos[0], app.y - self.pos[1])
        app.scare(max(0.0, .85 - distance / 9.0))
        if distance < CATCH_DISTANCE:
            app.caught(tr("caught_exit") if self.kind == "escape" else tr("caught_body"))

    def step_towards(self, x, y, length):
        """Шаг фигуры к цели с обходом препятствий по осям (как у игрока)."""
        dx, dy = x - self.pos[0], y - self.pos[1]
        distance = math.hypot(dx, dy)
        if distance < 1e-3:
            return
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
        self.place_figure(face=(x, y))

    def place_figure(self, face=None):
        figure = self.app.site.visitor
        x, y = self.pos
        figure.setPos(x, y, floor_z(x, y))
        if face:
            figure.lookAt(Point3(face[0], face[1], floor_z(x, y)))

    # --- засов наружной двери ---------------------------------------------------
    def start_unbolt(self):
        self.unbolting = True
        self.app.audio.play("creak", .8)

    def update_bolt(self, dt):
        app = self.app
        _, ex, ey, _, _ = SITE["stations"]["exit"]
        near = math.hypot(app.x - ex, app.y - ey) < 3.3     # как дальность осмотра (E)
        if not self.unbolting:
            return
        if not near:
            self.unbolting = False
            self.bolt = 0.0
            return
        self.bolt = min(1.0, self.bolt + dt / self.params["hold"])
        app.tell(tr("unbolting", percent=int(self.bolt * 100)), .3)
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
        app.audio.play("creak", .9)
        app.camera.setPos(*LOCKER_EYE)
        app.camera.setHpr(180, -4, 0)

    def update_hiding(self, dt):
        app = self.app
        self.hide_clock += dt
        speed = self.params["speed"] * .7
        app.camera.setHpr(180 + 3 * math.sin(self.hide_clock * .7), -4 + math.sin(self.hide_clock * 1.6), 0)
        if self.hide_phase == "approach":
            if self.follow_route(speed * dt) or self.hide_clock > 14:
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
        elif self.hide_phase == "leave":
            self.follow_route(speed * dt)
            if self.hide_clock > 3.2:
                self.app.site.visitor.hide()
                self.stop()
                app.survive(escaped=False)

    def follow_route(self, length):
        """Идёт по точкам маршрута. True — дошла до последней."""
        while self.route:
            tx, ty = self.route[0]
            if math.hypot(tx - self.pos[0], ty - self.pos[1]) < .2:
                self.route.pop(0)
                continue
            self.step_towards(tx, ty, length)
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
