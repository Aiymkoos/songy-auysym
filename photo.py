"""Фотоаппарат для расследований: навести рамку на улику, снять, получить карточку.

Камера стоит там же, где игрок, но смотрит чуть мимо: рамку нужно подвести мышью. Снимок —
настоящий кадр игры, он лежит на столе, когда игрок выбирает вывод (interface.verdict).
Снимки не сохраняются на диск: после загрузки смены вместо них пустые карточки с подписью.
"""
import math

from panda3d.core import PNMImage, Point3, Texture

from i18n import tr
from night import SITE

FOV = 52                    # объектив фотоаппарата
MISS = (10.0, 5.0)          # насколько рамка сбита в начале, градусы (поворот, наклон)
REACH = (17.0, 11.0)        # на сколько градусов мышь отводит рамку от центра
FRAMED = 3.6                # улика в рамке, если до её центра меньше стольких градусов
SIDE = 384                  # сторона снимка, точек
SHOW = 1.9                  # сколько секунд карточка остаётся перед глазами


class Photo:
    def __init__(self, app):
        self.app = app
        self.prints = {}            # (дело, точка) → снимок
        self.key = None
        self.done = None
        self.leave_at = None        # когда убрать готовую карточку

    def aim(self, key, done):
        """Поднимает фотоаппарат; done вызывается, когда снимок готов."""
        app = self.app
        self.key, self.done, self.leave_at = key, done, None
        self.case = app.record.case["id"]
        app.page("photo")
        self.old_fov = app.camLens.getFov()[0]
        app.camLens.setFov(FOV)
        app.camera.lookAt(Point3(*SITE["stations"][key][1:4]))
        self.base = app.camera.getH(), app.camera.getP()
        side = 1 if sum(map(ord, key)) % 2 else -1
        self.miss = MISS[0] * side, MISS[1]
        taken = len(app.record.stamps.get(self.case, []))
        app.ui.viewfinder(SITE["stations"][key][0], taken + 1, len(app.record.case["items"]))
        self.update(0)

    def offset(self):
        """На сколько градусов рамка сейчас мимо улики."""
        watcher = getattr(self.app, "mouseWatcherNode", None)
        mouse = watcher.getMouse() if watcher is not None and watcher.hasMouse() else (0, 0)
        t = self.app.elapsed
        return (self.miss[0] - mouse[0] * REACH[0] + math.sin(t * 1.1) * .35,
                self.miss[1] + mouse[1] * REACH[1] + math.sin(t * 1.7) * .25)

    def update(self, dt):
        if self.leave_at is not None:
            if self.app.elapsed >= self.leave_at:
                done, self.done = self.done, None
                done()
            return
        h, p = self.offset()
        self.framed = math.hypot(h, p) < FRAMED
        self.app.camera.setHpr(self.base[0] + h, self.base[1] + p, 0)
        self.app.ui.focus(self.framed)

    def shoot(self):
        """Нажат спуск: снимок получается, только когда улика в рамке."""
        app = self.app
        if self.leave_at is not None:
            self.leave_at = 0.0             # карточку уже рассмотрели
            return
        app.audio.play("contact", .8)
        if not self.framed:
            app.ui.focus(False, tr("photo_miss"))
            return
        self.prints[self.case, self.key] = texture = self.develop()
        app.ui.printed(texture, tr(f"note_{self.case}_{self.key}"))
        self.leave_at = app.elapsed + SHOW

    def develop(self):
        """Кадр без интерфейса: квадрат из середины, чуть светлее, как после вспышки."""
        app = self.app
        app.ui.root.hide()
        for _ in range(2):
            app.graphicsEngine.renderFrame()
        app.ui.root.show()
        frame = PNMImage()
        if not app.win.getScreenshot(frame):
            return None
        side = min(frame.getXSize(), frame.getYSize())
        square = PNMImage(side, side, 3)
        square.copySubImage(frame, 0, 0, (frame.getXSize() - side) // 2, (frame.getYSize() - side) // 2, side, side)
        small = PNMImage(SIDE, SIDE, 3)
        small.quickFilterFrom(square)
        small.gammaCorrect(1.0, 1.35)
        level = sum(small.getAverageXel()) / 3
        small *= max(1.0, min(2.6, .4 / max(level, .01)))          # вспышка: в тёмной комнате снимок ярче
        texture = Texture("photo")
        texture.load(small)
        return texture

    def solve(self):
        """Автоматическое прохождение: навести и снять (самопроверка игры)."""
        self.miss = 0.0, 0.0
        self.offset = lambda: (0.0, 0.0)
        self.update(0)
        del self.offset
        self.shoot()
        self.shoot()
        self.update(0)

    def close(self):
        """Фотоаппарат опущен: обычный обзор."""
        self.app.camLens.setFov(self.old_fov)
        self.key, self.done, self.leave_at = None, None, None
