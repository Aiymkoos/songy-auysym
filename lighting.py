"""Управление светом станции: потолочные лампы, аварийные лампы, мерцание.

Модель здания хранит только цвета материалов, а освещение считает шейдер
(assets/lighting.glsl) по таблице ламп из assets/set.json:
* потолочные и настольные лампы — у каждой своя яркость 0..1, поэтому
  любую можно погасить или заставить мерцать;
* аварийные лампы над дверями — красный свет, когда сеть обесточена;
* рассеянный свет (ambient) — общий уровень темноты.

Все значения передаются шейдеру массивами PTA: изменение элемента массива
сразу видно на экране без повторного setShaderInput.
"""
import math
import random

from panda3d.core import LVecBase4f, PTA_LVecBase4f

from night import SITE

MAX_LAMPS = 24
MAX_EMERGENCY = 8
EMERGENCY_COLOR = (1.0, 0.13, 0.07)
CORRIDOR = (-22.0, 23.0, -2.0, 2.0)
WALL_MARGIN = 0.05   # свет не проходит сквозь стены толщиной 0.17 м


def zone_box(zone_key):
    """Прямоугольник помещения, который освещает лампа (xmin, xmax, ymin, ymax)."""
    if zone_key == "C":
        xa, xb, ya, yb = CORRIDOR
    else:
        room = next(r for r in SITE["rooms"] if r[0] == zone_key)
        xa, xb, ya, yb = room[2:6]
    return LVecBase4f(xa - WALL_MARGIN, xb + WALL_MARGIN, ya - WALL_MARGIN, yb + WALL_MARGIN)


class Lights:
    """Состояние всех ламп и передача его в шейдер."""

    def __init__(self, render, lamps, emergency):
        self.lamps = lamps[:MAX_LAMPS]
        self.spots = emergency[:MAX_EMERGENCY]
        self.lamp_pos = PTA_LVecBase4f.emptyArray(MAX_LAMPS)
        self.lamp_col = PTA_LVecBase4f.emptyArray(MAX_LAMPS)
        self.lamp_box = PTA_LVecBase4f.emptyArray(MAX_LAMPS)
        self.emer_pos = PTA_LVecBase4f.emptyArray(MAX_EMERGENCY)
        for i, (x, y, z, r, g, b, zone_key, _fixture) in enumerate(self.lamps):
            self.lamp_pos[i] = LVecBase4f(x, y, z, 1.0)
            self.lamp_col[i] = LVecBase4f(r, g, b, 1.0)
            self.lamp_box[i] = zone_box(zone_key)
        for i, (x, y, z) in enumerate(self.spots):
            self.emer_pos[i] = LVecBase4f(x, y, z, 0.0)
        render.setShaderInput("lamp_pos", self.lamp_pos)
        render.setShaderInput("lamp_col", self.lamp_col)
        render.setShaderInput("lamp_box", self.lamp_box)
        render.setShaderInput("lamp_count", float(len(self.lamps)))
        render.setShaderInput("emer_pos", self.emer_pos)
        render.setShaderInput("emer_count", float(len(self.spots)))
        render.setShaderInput("emer_color", EMERGENCY_COLOR)
        render.setShaderInput("ambient", 0.13)
        self.render = render
        count = len(self.lamps)
        self.switched = [1.0] * count       # 1 — лампа включена, 0 — выключена
        self.flicker_until = [0.0] * count
        self.flicker_depth = [0.0] * count
        self.pending_off = []               # [(время, номер лампы)]
        self.mains = 1.0                    # общий уровень сети
        self.emergency = 0.0                # яркость аварийных ламп 0..1
        self.blackout_until = 0.0
        self.clock = 0.0
        self.rng = random.Random(17)

    # --- команды для сценария ----------------------------------------------
    def select(self, lamps):
        """Номера ламп: None — все, "C"/"G"/... — все лампы помещения, список — как есть."""
        if lamps is None:
            return list(range(len(self.lamps)))
        if isinstance(lamps, str):
            return [i for i, lamp in enumerate(self.lamps) if lamp[6] == lamps]
        return [i for i in lamps if 0 <= i < len(self.lamps)]

    def flicker(self, lamps=None, seconds=1.0, depth=0.85):
        for i in self.select(lamps):
            self.flicker_until[i] = max(self.flicker_until[i], self.clock + seconds)
            self.flicker_depth[i] = depth

    def chase_off(self, lamps, interval=0.6):
        """Гасит лампы по очереди — свет «уходит» по коридору."""
        for n, i in enumerate(self.select(lamps)):
            self.pending_off.append((self.clock + n * interval, i))
            self.flicker([i], seconds=n * interval + 0.4, depth=0.6)

    def restore(self, lamps=None):
        chosen = set(self.select(lamps))
        self.pending_off = [p for p in self.pending_off if p[1] not in chosen]
        for i in chosen:
            self.switched[i] = 1.0

    def blackout(self, seconds=2.0):
        self.blackout_until = max(self.blackout_until, self.clock + seconds)

    def reset(self):
        count = len(self.lamps)
        self.switched = [1.0] * count
        self.flicker_until = [0.0] * count
        self.pending_off.clear()
        self.blackout_until = 0.0

    # --- кадр -----------------------------------------------------------------
    def update(self, dt, mains=1.0, emergency=False, ambient=0.13):
        """mains — уровень сети по сюжету, emergency — включены ли аварийные лампы."""
        self.clock += dt
        for when, i in list(self.pending_off):
            if when <= self.clock:
                self.switched[i] = 0.0
                self.pending_off.remove((when, i))
        dark = self.clock < self.blackout_until
        target = 0.0 if dark else mains
        self.mains += (target - self.mains) * min(1.0, dt * 7.0)
        wanted = 1.0 if emergency and not dark else 0.0
        self.emergency += (wanted - self.emergency) * min(1.0, dt * 3.0)
        for i in range(len(self.lamps)):
            level = self.switched[i] * self.mains
            if self.clock < self.flicker_until[i]:
                # Неровное мерцание: лампа то почти гаснет, то вспыхивает.
                noise = self.rng.random()
                if noise < 0.35:
                    level *= 1.0 - self.flicker_depth[i]
                elif noise < 0.5:
                    level *= 0.55
            color = self.lamp_col[i]
            self.lamp_col[i] = LVecBase4f(color[0], color[1], color[2], level)
        # Аварийные лампы медленно «дышат», как проблесковый маячок.
        pulse = 0.72 + 0.28 * math.sin(self.clock * 3.1)
        for i in range(len(self.spots)):
            spot = self.emer_pos[i]
            self.emer_pos[i] = LVecBase4f(spot[0], spot[1], spot[2], self.emergency * pulse)
        self.render.setShaderInput("ambient", ambient * (0.35 if dark else 1.0))

    def level_near(self, x, y):
        """Яркость самой яркой лампы в радиусе 6 м (для подсказок и звука)."""
        best = 0.0
        for i, lamp in enumerate(self.lamps):
            if math.hypot(lamp[0] - x, lamp[1] - y) < 6.0:
                best = max(best, self.lamp_col[i][3])
        return best
