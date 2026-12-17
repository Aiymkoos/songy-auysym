"""Движение от первого лица: ходьба, бег, обзор мышью, покачивание камеры.

Координаты игрока (x, y), направление взгляда (heading, pitch) хранятся
в главном классе игры, чтобы их было легко сохранить. Здесь находится
только «ощущение» движения:

* плавный разгон и торможение вместо мгновенной скорости;
* сглаживание рывков мыши;
* покачивание головы при шаге, лёгкое дыхание на месте, тряска при испуге;
* выносливость: бег ограничен, после долгого бега слышно дыхание;
* звук шагов по бетону или по металлической решётке в подвале.
"""
import math
import random

from night import floor_z, walkable, zone

WALK_SPEED = 2.15      # м/с
RUN_SPEED = 3.7        # м/с
ACCELERATION = 9.0     # насколько быстро скорость догоняет желаемую
EYE_HEIGHT = 1.62      # м
STEP_WALK = 0.78       # длина шага при ходьбе, м
STEP_RUN = 0.94
MAX_PITCH = 76
KEY_TURN = 90          # град/с при повороте стрелками


class Player:
    def __init__(self, app):
        self.app = app
        self.vx = self.vy = 0.0
        self.smooth_dx = self.smooth_dy = 0.0
        self.stride = 0.0          # фаза шага для покачивания
        self.bob = 0.0             # амплитуда покачивания (0 — стоит на месте)
        self.until_step = STEP_WALK
        self.shake_amount = 0.0
        self.clock = 0.0
        self.stamina = 1.0
        self.winded = False        # запыхался — бег недоступен, пока не отдышится
        self.speed = 0.0
        self.ignore_mouse = 2
        self.body = None
        self.body_h = 0.0
        self.rng = random.Random(7)

    def reset(self):
        self.vx = self.vy = 0.0
        self.smooth_dx = self.smooth_dy = 0.0
        self.bob = 0.0
        self.shake_amount = 0.0
        self.stamina = 1.0
        self.winded = False

    def shake(self, amount):
        self.shake_amount = max(self.shake_amount, amount)

    # --- обзор --------------------------------------------------------------
    def read_mouse(self):
        """Смещение мыши от центра окна за кадр (курсор возвращается в центр)."""
        app = self.app
        if not (hasattr(app.win, "getPointer") and app.mouseWatcherNode):
            return 0.0, 0.0
        cx, cy = app.win.getXSize() // 2, app.win.getYSize() // 2
        pointer = app.win.getPointer(0)
        dx = dy = 0.0
        if self.ignore_mouse:
            self.ignore_mouse -= 1
        elif pointer.getInWindow():
            dx, dy = pointer.getX() - cx, pointer.getY() - cy
        app.win.movePointer(0, cx, cy)
        return dx, dy

    def look(self, dt):
        app = self.app
        dx, dy = self.read_mouse()
        if app.settings.smooth_mouse:
            # Экспоненциальное сглаживание: убирает дрожание, почти не добавляя задержки.
            blend = min(1.0, dt * 30.0)
            self.smooth_dx += (dx - self.smooth_dx) * blend
            self.smooth_dy += (dy - self.smooth_dy) * blend
            dx, dy = self.smooth_dx, self.smooth_dy
        keys = app.keys
        turn = int(keys.get("arrow_left", False)) - int(keys.get("arrow_right", False))
        tilt = int(keys.get("arrow_up", False)) - int(keys.get("arrow_down", False))
        sensitivity = app.settings.sensitivity
        app.heading += -dx * sensitivity + KEY_TURN * dt * turn
        app.pitch = max(-MAX_PITCH, min(MAX_PITCH, app.pitch - dy * sensitivity + 75 * dt * tilt))

    # --- движение ---------------------------------------------------------------
    def move(self, dt):
        app = self.app
        keys = app.keys
        forward = int(keys.get("w", False)) - int(keys.get("s", False))
        side = int(keys.get("d", False)) - int(keys.get("a", False))
        wants_run = bool(keys.get("shift")) and forward > 0
        running = wants_run and not self.winded
        # Выносливость: ~7 секунд бега, восстановление медленнее.
        if running and (forward or side):
            self.stamina = max(0.0, self.stamina - dt / 7.0)
            if self.stamina == 0.0:
                self.winded = True
        else:
            self.stamina = min(1.0, self.stamina + dt / 9.0)
            if self.winded and self.stamina > 0.45:
                self.winded = False
        speed = RUN_SPEED if running else WALK_SPEED
        angle = math.radians(app.heading)
        length = math.hypot(forward, side) or 1.0
        target_x = (side * math.cos(angle) - forward * math.sin(angle)) * speed / length
        target_y = (forward * math.cos(angle) + side * math.sin(angle)) * speed / length
        blend = min(1.0, dt * ACCELERATION)
        self.vx += (target_x - self.vx) * blend
        self.vy += (target_y - self.vy) * blend
        if abs(self.vx) < 0.01 and not side and not forward:
            self.vx = 0.0
        if abs(self.vy) < 0.01 and not side and not forward:
            self.vy = 0.0
        # Перемещение по осям отдельно: у стены игрок скользит вдоль неё.
        old_x, old_y = app.x, app.y
        step_x, step_y = self.vx * dt, self.vy * dt
        if walkable(app.x + step_x, app.y):
            app.x += step_x
        else:
            self.vx = 0.0
        if walkable(app.x, app.y + step_y):
            app.y += step_y
        else:
            self.vy = 0.0
        distance = math.dist((old_x, old_y), (app.x, app.y))
        self.speed = distance / dt if dt > 0 else 0.0
        self.bob += ((1.0 if distance > 1e-4 else 0.0) - self.bob) * min(1.0, dt * 8.0)
        if distance:
            self.stride += distance * 4.7
            self.until_step -= distance
            if self.until_step <= 0:
                self.footstep(running)
                self.until_step = STEP_RUN if running else STEP_WALK
        return running

    def footstep(self, running):
        app = self.app
        metal = zone(app.x, app.y) == "T"
        volume = (0.72 if running else 0.48) * self.rng.uniform(0.85, 1.05)
        app.audio.play("step-metal" if metal else "step", volume, self.rng.uniform(0.9, 1.1))

    # --- тело ---------------------------------------------------------------------
    def pose_body(self, dt, angle):
        """Тело героини: если посмотреть вниз, видны грудь, руки и ноги; при повороте корпус догоняет голову."""
        app = self.app
        if self.body is None:
            from world import FEED_MASKS
            self.body = app.site.figure(kind="stranger", tint=(.2, .22, .27, 1))
            for mask in FEED_MASKS:
                self.body.hide(mask)         # на камерах наблюдения героини нет
            self.body_h = app.heading
        if app.mode != "walk":
            self.body.hide()
            self.body_h = app.heading
            return
        self.body.show()
        for mask in __import__("world").FEED_MASKS:
            self.body.hide(mask)
        if dt == 0.0:
            self.body_h = app.heading      # телепорт или загрузка: тело сразу по взгляду
        diff = (app.heading - self.body_h + 180) % 360 - 180
        if abs(diff) > 38 or self.bob > .2:
            self.body_h += diff * min(1.0, dt * (5.0 if abs(diff) > 38 else 2.5))
        sway = math.sin(self.stride * .5) * .02 * self.bob
        back = .36 + .1 * max(0.0, -app.pitch) / 60.0
        body_angle = math.radians(self.body_h)
        self.body.setPos(app.x + math.sin(body_angle) * back + math.cos(body_angle) * sway,
                         app.y - math.cos(body_angle) * back + math.sin(body_angle) * sway,
                         floor_z(app.x, app.y))
        self.body.setH(self.body_h)

    # --- камера ---------------------------------------------------------------------
    def pose(self, dt=0.0):
        """Ставит камеру в глаза игрока с учётом покачивания и тряски."""
        app = self.app
        self.clock += dt
        self.shake_amount = max(0.0, self.shake_amount - dt * 1.6)
        bob_z = 0.035 * math.sin(self.stride) * self.bob
        bob_x = 0.022 * math.sin(self.stride * 0.5) * self.bob
        breathe = 0.006 * math.sin(self.clock * 1.6) * (1 - self.bob)
        shake = self.shake_amount
        jitter = (self.rng.uniform(-1, 1) * shake * 0.04, self.rng.uniform(-1, 1) * shake * 0.03)
        angle = math.radians(app.heading)
        app.camera.setPos(app.x + bob_x * math.cos(angle) + jitter[0],
                          app.y + bob_x * math.sin(angle),
                          floor_z(app.x, app.y) + EYE_HEIGHT + bob_z + breathe + jitter[1])
        roll = 0.6 * math.sin(self.stride * 0.5) * self.bob + shake * self.rng.uniform(-1.5, 1.5)
        app.camera.setHpr(app.heading, app.pitch, roll)
        self.pose_body(dt, angle)
