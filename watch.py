"""«Последний час» (05:00–05:59): удержать пост в караулке.

Сменщица идёт к караулке по маршруту подвал → склад → щитовая → коридор →
дверь караулки. Механика похожа на игры про ночную охрану с камерами,
но со своими правилами:

* пока камера показывает её помещение, она стоит на месте, но сигнал держится
  недолго: через params["hold"] секунд канал на время забивают помехи;
* если её давно не видно ни на одной камере, она идёт всё быстрее;
* у двери караулки: если дверь закрыта — стучит и уходит обратно,
  если открыта дольше пары секунд — смена провалена (повтор часа);
* резерв питания тратится на пульт (камеры), закрытую дверь и каждый её спуск;
  когда резерв кончается, дверь открывается сама и гаснет свет;
* в коридоре к ней нельзя подходить вплотную;
* по рации её голос просит назваться: верный ответ (номер поста, правило 5)
  отталкивает её, имя — подпускает к двери.

После провала следующая попытка чуть легче (params["ease"]), чтобы сюжет не застревал.

Параметры — поле "watch" шага last-hour в data/night.json.
"""
import math
import random

from panda3d.core import Point3, Vec3

from i18n import tr
from night import floor_z, zone
from squeeze import sq
from world import FEED_MASKS, PLAYER_MASK

ROUTE = ["T", "W", "E", "C1", "C2", "door"]
SPOTS = {               # x, y, канал камеры (None — камеры нет)
    "T": (18.5, 11.0, 3),
    "W": (4.5, 10.3, 1),
    "E": (-3.5, -9.6, 2),
    "C1": (3.0, 0.2, None),
    "C2": (-8.0, -0.2, None),
    "door": (-15.0, 1.25, None),
}
SPOTS = {k: (*sq(v[0], v[1]), v[2]) for k, v in SPOTS.items()}
GUARD_DOOR = (-15.0, 2.0)


class LastHour:
    def __init__(self, app):
        self.app = app
        self.active = False
        self.rng = random.Random(1717)
        self.prompt = None          # время, до которого ждём ответа по рации
        self.dark = False           # резерв кончился, свет погас до конца часа
        self.jam = {}               # канал → время, когда помехи закончатся
        self.clock = 0.0
        self.tries = 0              # сколько раз час уже провален

    # --- запуск и конец -------------------------------------------------------------
    def start(self, tries=0):
        app = self.app
        self.tries = tries
        self.ease = 1 + app.record.step["watch"]["ease"] * min(3, tries)
        self.params = app.record.step["watch"]
        self.active = True
        self.clock = 0.0
        self.power = 100.0
        self.node = 0
        self.door_wait = 0.0
        self.wait = self.params["move_every"] * self.ease
        self.held = 0.0             # сколько секунд камера уже держит её в этом помещении
        self.unseen = 0             # переходов подряд, которых игрок не видел
        self.door_was = False
        self.jam = {}
        self.calls = list(self.params["calls"])
        self.prompt = None
        self.dark = False
        app.site.set_door(False)
        self.place()
        app.audio.play("bell")
        app.tell(tr("hour_start"), 6)

    def stop(self):
        self.active = False
        self.jam = {}
        if self.prompt is not None:         # вопрос по рации не должен висеть после конца часа
            self.prompt = None
            self.app.caption_until = 0
        site = self.app.site
        site.visitor.hide()
        site.ghost_id = None
        site.set_door(False)
        site.lights.restore()
        if self.dark:
            self.dark = False
            site.lights.end_blackout()

    def time_text(self):
        minute = min(59, int(self.clock / self.params["duration"] * 60))
        return f"05:{minute:02d}"

    def status(self):
        door = tr("door_closed") if self.app.site.door_closed else tr("door_open")
        text = tr("hour_status", time=self.time_text(), power=int(self.power), door=door)
        # Вторая строка одна: самое срочное из того, что происходит.
        if self.alarm():
            text += "\n" + tr("alarm_door")
        elif self.prompt is not None:
            text += "\n" + tr("radio_keys")
        elif self.watched():
            text += "\n" + tr("signal_left", n=max(1, math.ceil(self.params["hold"] - self.held)))
        return text

    def alarm(self):
        """Она у открытой двери — счёт идёт на секунды."""
        return self.active and ROUTE[self.node] == "door" and not self.app.site.door_closed and not self.dark

    def jammed(self, channel):
        """Забит ли канал помехами (для картинки на пульте и телевизоров в караулке)."""
        return self.active and self.clock < self.jam.get(channel, 0.0)

    def watched(self):
        """Видит ли её сейчас игрок на пульте. Стоп-кадр, эталон и помехи не считаются."""
        app = self.app
        channel = SPOTS[ROUTE[self.node]][2]
        return (app.mode == "cctv" and channel is not None and app.channel == channel
                and not app.reference_view and not app.frozen and not self.jammed(channel))

    # --- кадр ---------------------------------------------------------------------------
    def update(self, dt):
        app = self.app
        if not self.active or app.mode not in ("walk", "cctv"):
            return
        self.clock += dt
        drain = self.params["power_drain"]
        cost = drain["base"] + (drain["cameras"] if app.mode == "cctv" else 0) + (drain["door"] if app.site.door_closed else 0)
        if app.site.door_closed and not self.door_was:
            self.power -= drain["door_move"] / self.ease        # мотор рольставни
        self.door_was = app.site.door_closed
        self.power = max(0.0, self.power - cost / self.ease * dt)
        if self.power <= 0 and not self.dark:
            self.dark = True
            app.site.set_door(False)
            app.site.lights.blackout(999)
            app.audio.play("slam", .5)
            app.tell(tr("power_out"), 6)
            if app.mode == "cctv":
                app.walk()
        if self.clock >= self.params["duration"]:
            self.survived()
            return
        self.radio(dt)
        here = ROUTE[self.node]
        x, y, channel = SPOTS[here]
        if channel is None and zone(app.x, app.y) == "C" and math.hypot(app.x - x, app.y - y) < self.params["touch"]:
            self.active = False
            app.caught(tr("hour_touch"))
            return
        if here == "door":
            self.door_wait += dt
            if app.site.door_closed:
                if self.door_wait > 3.0:
                    app.audio.play_at("knocks", Vec3(GUARD_DOOR[0], GUARD_DOOR[1] - .4, 1.5), 1.0)
                    app.subtitle(tr("knock_subtitle"), 3)
                    self.retreat()
            elif self.door_wait > self.params["door_grace"]:
                self.active = False
                app.caught(tr("hour_caught"))
            return
        if self.watched():
            app.scare(.25)
            self.unseen = 0
            self.held += dt
            if self.held >= self.params["hold"]:
                self.held = 0.0
                self.jam[channel] = self.clock + self.params["static"]
                app.audio.play("static", .7)
                app.subtitle(tr("signal_lost_sub"), 3)
            return
        self.wait -= dt
        if self.wait <= 0:
            self.advance()

    def advance(self, steps=1):
        app = self.app
        self.node = min(len(ROUTE) - 1, self.node + steps)
        progress = self.clock / self.params["duration"]
        self.wait = self.params["move_every"] + (self.params["move_every_end"] - self.params["move_every"]) * progress
        self.unseen += 1
        hurry = max(self.params["hurry_min"], self.params["hurry"] ** max(0, self.unseen - 1))
        self.wait *= self.rng.uniform(.8, 1.2) * hurry * self.ease
        self.door_wait = self.held = 0.0
        self.place()
        here = ROUTE[self.node]
        x, y, _ = SPOTS[here]
        app.audio.play_at("step", Vec3(x, y, 1.0), 1.0)
        if here in ("C1", "C2"):
            app.site.lights.flicker("C", 1.0, .9)
            app.subtitle(tr("steps_corridor"), 3)
        if here == "door":
            app.scare(.8)
            app.subtitle(tr("at_door"), 3)

    def retreat(self):
        self.node = ROUTE.index(self.rng.choice(("W", "E")))
        self.wait = self.params["move_every"] * self.ease * max(self.params["hurry_min"], self.params["hurry"] ** self.unseen)
        self.door_wait = self.held = 0.0
        self.place()

    def place(self):
        """Ставит фигуру: на канале камеры её помещения, в коридоре — видна и глазами."""
        site = self.app.site
        figure = site.visitor
        here = ROUTE[self.node]
        x, y, channel = SPOTS[here]
        figure.setPos(x, y, floor_z(x, y))
        figure.lookAt(Point3(GUARD_DOOR[0], GUARD_DOOR[1] + 3, floor_z(x, y)))
        figure.show()
        for i, mask in enumerate(FEED_MASKS):
            if i == channel or (channel is None and i == 0 and here == "door"):
                figure.show(mask)
            else:
                figure.hide(mask)
        if here in ("C1", "C2", "door"):
            figure.show(PLAYER_MASK)
        else:
            figure.hide(PLAYER_MASK)
        site.ghost_id = "watch"

    # --- рация --------------------------------------------------------------------------
    def radio(self, dt):
        app = self.app
        if self.prompt is None and self.calls and self.clock >= self.calls[0]:
            self.calls.pop(0)
            self.prompt = self.clock + 8.0
            app.audio.play("static", .6)
            app.audio.play("whisper", .5)
            app.subtitle(tr("radio_prompt"), 8)
        elif self.prompt is not None and self.clock > self.prompt:
            self.prompt = None
            app.tell(tr("radio_silence"), 4)
            self.advance()

    def answer(self, choice):
        """0 — номер поста (по правилу 5), 1 — назвать имя."""
        app = self.app
        if self.prompt is None:
            return False
        self.prompt = None
        app.caption_until = 0
        if choice == 0:
            app.tell(tr("radio_ok"), 5)
            if ROUTE[self.node] != "T":
                self.node = max(0, self.node - 1)
                self.place()
        else:
            app.tell(tr("radio_bad"), 5)
            app.audio.play("stinger", .6)
            app.scare(.9)
            self.node = ROUTE.index("C2")
            self.place()
        return True

    # --- итог ---------------------------------------------------------------------------
    def survived(self):
        app = self.app
        self.stop()
        app.audio.play("bell")
        app.ask(tr("hour_kind"), tr("hour_done_title"), tr("hour_done_body"), [(tr("catch_breath"), app.advance)])

    def retry(self):
        """Повтор часа с начала (после провала): каждая попытка немного легче."""
        self.stop()
        self.app.x, self.app.y = sq(-15.5, 9.6)
        self.app.heading, self.app.pitch = 0.0, -5.0
        self.app.walk()
        self.start(self.tries + 1)
