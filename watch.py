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

Чтобы час не сводился к камерам, по расписанию (params["jobs"]) случаются поломки. Каждая
мешает по-своему, пока её не исправят руками:
* phone — в коридоре звонит телефон, она идёт на звук быстрее; в трубке подскажут, где она;
* panel — в щитовой выбило реле, резерв утекает; переключённый щит возвращает заряд;
* radio — помехи в эфире, все камеры слепнут, пока рация не настроена.
Пока игрок занят делом, время идёт. В комнату, где он работает, она не входит, но может ждать
в коридоре; пустой пост она находит и гасит часть резерва.

После провала следующая попытка чуть легче (params["ease"]), чтобы сюжет не застревал.

Параметры — поле "watch" шага last-hour в data/night.json.
"""
import math
import random

from panda3d.core import Point3, Vec3

from i18n import tr
from night import NIGHT, SITE, STEP_INDEX, floor_z, zone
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
SIGHT = 14.0                # с какого расстояния её видно глазами
SPACE = 3.0                 # ближе она в коридоре не появляется
# Поломка → (задание крупным планом или None, шаг сюжета с его данными).
JOBS = {"phone": (None, None), "panel": ("panel", "panel-reserve"), "radio": ("radio", "radio-aliya")}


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
        self.taught = set()         # подсказки, которые игрок уже видел
        self.broken = []            # что сломано сейчас: "phone", "panel", "radio"
        self.fixed = 0              # сколько уже исправлено
        self.tuned = 12.6           # частота, на которой осталась рация

    # --- запуск и конец -------------------------------------------------------------
    def start(self, tries=0):
        app = self.app
        self.tries = tries
        self.params = dict(app.record.step["watch"])
        if app.record.route:                # короткая версия: час быстрее, резерв расходуется живее
            self.params.update(self.params["short"])
        self.ease = 1 + self.params["ease"] * min(3, tries)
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
        self.jobs = [tuple(item) for item in self.params["jobs"]]
        self.broken, self.fixed, self.tuned = [], 0, 12.6
        self.prompt = None
        self.dark = False
        app.site.set_door(False)
        self.place()
        app.audio.play("bell")
        app.tell(tr("hour_start"), 6)

    def stop(self):
        self.active = False
        self.jam = {}
        if "phone" in self.broken:
            self.app.audio.stop_loop("ring")
        self.broken = []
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

    @property
    def job(self):
        """Самая срочная поломка: выбитый щит съедает резерв, он важнее остального."""
        return "panel" if "panel" in self.broken else self.broken[0] if self.broken else None

    def time_text(self):
        minute = min(59, int(self.clock / self.params["duration"] * 60))
        return f"05:{minute:02d}"

    def status(self):
        door = tr("door_closed") if self.app.site.door_closed else tr("door_open")
        text = tr("hour_status", time=self.time_text(), power=int(self.power), door=door)
        # Вторая строка одна: самое срочное из того, что происходит.
        if self.alarm():
            text += "\n" + tr("at_door_now")
        elif self.prompt is not None:
            text += "\n" + tr("radio_waits")
        elif self.job:
            text += "\n" + tr("job_short_" + self.job)
        elif self.watched():
            text += "\n" + tr("signal_left", n=max(1, math.ceil(self.params["hold"] - self.held)))
        return text

    def key_hint(self):
        """Клавиша, которая нужна прямо сейчас, — крупно в центре экрана."""
        if not self.active or self.dark:
            return tr("key_radio") if self.active and self.prompt is not None else ""
        if self.alarm():
            return tr("key_door_down")
        if self.prompt is not None:
            return tr("key_radio")
        if self.app.site.door_closed and ROUTE[self.node] != "door":
            return tr("key_door_up")
        return ""

    def teach(self, key, seconds=5):
        """Подсказка по ходу игры: каждая звучит один раз, в тот момент, когда она нужна."""
        if key not in self.taught:
            self.taught.add(key)
            self.app.tell(tr(key), seconds)

    def alarm(self):
        """Она у открытой двери — счёт идёт на секунды."""
        return self.active and ROUTE[self.node] == "door" and not self.app.site.door_closed and not self.dark

    def jammed(self, channel):
        """Забит ли канал помехами (для картинки на пульте и телевизоров в караулке)."""
        return self.active and ("radio" in self.broken or self.clock < self.jam.get(channel, 0.0))

    def watched(self):
        """Видит ли её сейчас игрок: на пульте (стоп-кадр, эталон и помехи не считаются) или глазами."""
        app = self.app
        x, y, channel = SPOTS[ROUTE[self.node]]
        if app.mode == "walk":
            distance = math.hypot(x - app.x, y - app.y)
            turn = math.degrees(math.atan2(-(x - app.x), y - app.y)) - app.heading
            return zone(app.x, app.y) == zone(x, y) and distance < SIGHT and abs((turn + 180) % 360 - 180) < 38
        return (app.mode == "cctv" and channel is not None and app.channel == channel
                and not app.reference_view and not app.frozen and not self.jammed(channel))

    # --- кадр ---------------------------------------------------------------------------
    def update(self, dt):
        app = self.app
        if not self.active or app.mode not in ("walk", "cctv", "closeup"):
            return
        self.clock += dt
        self.trouble(dt)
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
            if app.mode == "closeup":
                app.closeup.abort()
            self.survived()
            return
        self.radio(dt)
        if self.power < 40:
            self.teach("teach_power", 6)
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
                if zone(app.x, app.y) != "G" and not self.dark:     # пост пуст: игрок чинит поломку
                    self.power = max(0.0, self.power - self.params["empty_post"])
                    app.audio.play_at("contact", Vec3(GUARD_DOOR[0], GUARD_DOOR[1], 1.5), 1.0)
                    app.tell(tr("post_empty", n=self.params["empty_post"]), 6)
                    self.retreat()
                    return
                self.active = False
                app.caught(tr("hour_caught"))
            elif app.mode == "closeup" and zone(app.x, app.y) == "G":
                app.closeup.message(tr("at_door_now") + "     [ ESC ]", .5)
            return
        if self.watched():
            app.scare(.25)
            self.teach("teach_pass" if app.mode == "walk" else "teach_look")
            self.unseen = 0
            self.held += dt
            if self.held >= self.params["hold"] and app.mode == "walk":
                app.site.lights.blackout(.5)                # свет моргнул — и её там уже нет
                self.advance()
            elif self.held >= self.params["hold"]:
                self.held = 0.0
                self.jam[channel] = self.clock + self.params["static"]
                app.audio.play("static", .7)
                app.subtitle(tr("signal_lost_sub"), 2)
                self.teach("teach_static", 7)
            return
        self.wait -= dt * (self.params["ring_pull"] if "phone" in self.broken else 1.0)
        if self.wait <= 0:
            self.advance()

    # --- поломки ------------------------------------------------------------------------
    def trouble(self, dt):
        """Следующая поломка по расписанию; пока щит выбит, резерв утекает."""
        app = self.app
        if self.jobs and self.clock >= self.jobs[0][0]:
            job = self.jobs.pop(0)[1]
            self.broken.append(job)
            if job == "phone":
                app.audio.loop("ring", .8, SITE["stations"]["phone"][1:4], station="phone")
            elif job == "panel":
                app.site.lights.flicker(None, 1.4, .95)
                app.audio.play("slam", .5)
            else:
                app.audio.play("static", .8)
            app.tell(tr("job_" + job), 7)
        if "panel" in self.broken:
            self.power -= self.params["leak"] / self.ease * dt

    def repair(self, job):
        """Игрок нажал E у сломанного прибора."""
        app = self.app
        kind, step_id = JOBS[job]
        if kind is None or not app.closeup.available:
            self.repaired(job)
            return
        step = NIGHT[STEP_INDEX[step_id]]
        app.closeup.open(kind, lambda: (app.walk(), self.repaired(job)), step, urgent=True)

    def repaired(self, job):
        app = self.app
        self.broken.remove(job)
        self.fixed += 1
        app.audio.play("contact", .7)
        if job == "phone":                  # чужой голос в трубке не врёт: он говорит, где она
            app.audio.stop_loop("ring")
            here = ROUTE[self.node]
            key = "where_" + ("C" if here in ("C1", "C2") else here)
            if not app.audio.voice("say-" + key, tr(key), tr("speaker_phone")):
                app.tell(tr(key), 5)
            return
        if job == "panel":
            self.power = min(100.0, self.power + self.params["refill"])
        app.tell(tr("job_done_" + job, n=self.params["refill"]), 5)

    # --- её путь ------------------------------------------------------------------------
    def advance(self, steps=1):
        app = self.app
        node = min(len(ROUTE) - 1, self.node + steps)
        if ROUTE[node] == zone(app.x, app.y):               # в комнату, где игрок работает, не входит
            node += 1
        x, y, _ = SPOTS[ROUTE[node]]
        if ROUTE[node] in ("C1", "C2") and math.hypot(app.x - x, app.y - y) < SPACE:
            self.wait = 1.0                                 # не появляется вплотную к игроку
            return
        self.node = node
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
        if self.unseen == 2:
            self.teach("teach_search")
        if here in ("C1", "C2"):
            app.site.lights.flicker("C", 1.0, .9)
            app.subtitle(tr("steps_corridor"), 3)
        if here == "door":
            app.scare(.8)
            app.subtitle(tr("at_door"), 3)

    def retreat(self):
        self.node = ROUTE.index(self.rng.choice([room for room in ("W", "E") if room != zone(self.app.x, self.app.y)]))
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
        figure.show(PLAYER_MASK)                # глазами её видно везде, где она стоит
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
        app.site.lights.flicker("C", 1.6, .9)
        app.advance()
        app.subtitle(tr("hour_done_short"), 5)

    def retry(self):
        """Повтор часа с начала (после провала): каждая попытка немного легче."""
        self.stop()
        self.app.x, self.app.y = sq(-15.5, 9.6)
        self.app.heading, self.app.pitch = 0.0, -5.0
        self.app.walk()
        self.start(self.tries + 1)
