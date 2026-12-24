"""Живые сцены: несколько кадров поста, внизу одна короткая строка — вместо страниц текста.

* вступление перед сменой ("full", "short");
* сцены шагов: фигура на камерах, звонок, рация, катушка, архив;
* три финала ("end-last", "end-normal", "end-breach");
* взгляд игрока на предмет (look_at) — для шагов, у которых нет своей сцены.

Камера сама проходит по зданию, строку произносит голос. E, Enter или Esc пропускают
сцену. Если у сцены есть варианты ответа, последний кадр ждёт выбора.
Строки — ключи data/lang/ui.json, голоса — assets/say-<ключ>.kk.ogg, кадры — таблица SHOTS.
"""
from collections import namedtuple

from panda3d.core import Point3

from i18n import tr

FADE = .45              # затемнение в начале и в конце кадра, с
WALK_SPEED = .95        # с какой скоростью идёт фигура в кадре, м/с
YARD = (0, 60, 0)       # двор за воротами: отдельная площадка в стороне от здания (world.build_yard)
# line — ключ строки (None — кадр без слов); start, end — положение камеры; look — куда она смотрит;
# actor — кто стоит в кадре; torch — светит ли фонарь; picture — рисунок поверх кадра;
# sound — (имя, громкость); speaker — кто говорит; seconds — длина кадра без слов.
Shot = namedtuple("Shot", "line start end look actor torch picture sound speaker seconds",
                  defaults=(None, False, None, None, None, 0.0))
# who — "shifter" (Ауысымшы) или "stranger"; h — куда повёрнута; walks — идёт вперёд.
Actor = namedtuple("Actor", "who x y h walks", defaults=(False,))


def yard(x, y, z=0.0):
    return (YARD[0] + x, YARD[1] + y, YARD[2] + z)


CORRIDOR = dict(start=(-20.4, .55, 1.45), end=(-17.6, .3, 1.45), look=(10, -.2, 1.15))
CONSOLE = dict(start=(-12.6, 4.6, 1.62), end=(-13.4, 5.7, 1.5), look=(-15.5, 9.15, 1.1))
RADIO = dict(start=(-12.4, 6.1, 1.42), end=(-11.7, 5.55, 1.24), look=(-10.55, 4.8, .95), torch=True)
FIGURE = dict(start=(-11.6, .05, 1.5), end=(-8.6, .05, 1.5), look=(-2.6, .2, 1.3), actor=Actor("shifter", -2.6, .2, 90))
LINE = dict(start=(-15.6, -.5, 1.5), end=(-13.4, -.3, 1.5), look=(-2.6, .2, 1.3), actor=Actor("shifter", -4.6, .3, 90))
JOURNAL = dict(start=(-12.9, 7.75, 1.62), end=(-12.75, 8.1, 1.5), look=(-12.65, 9.05, .84), torch=True)
SHOTS = {
    "full": [
        Shot("intro_place", sound=("engine", .6), **CORRIDOR),
        Shot("intro_aliya", **CONSOLE),
        Shot("intro_figure", sound=("whisper", .35), **FIGURE),
        Shot("intro_name", sound=("static", .3), **RADIO),
    ],
    "short": [
        Shot("intro_short_place", **CORRIDOR),
        Shot("intro_short_aliya", **CONSOLE),
        Shot("intro_short_pocket", picture="pocket", **RADIO),
        Shot("intro_short_bird", picture="pocket", **RADIO),
        Shot("intro_short_figure", sound=("whisper", .35), **FIGURE),
        Shot("intro_name", sound=("static", .3), **RADIO),
    ],
    # --- шаги сюжета: сцена вместо окна с текстом
    "ghost": [
        Shot(None, (1.7, 5.4, 1.5), (1.55, 8.7, 1.56), (1.5, 10.3, 1.5), Actor("shifter", 1.5, 10.3, 180), True,
             sound=("whisper", .5), seconds=4.2),
    ],
    "ghost-relay": [
        Shot("line_feed_ghost_switchroom", (-1.2, -5.2, 1.55), (-2.4, -7.0, 1.5), (-3.5, -9.2, 1.45), Actor("shifter", -3.5, -8.7, 0), True,
             sound=("whisper", .5)),
    ],
    "ghost-self": [
        Shot("line_feed_ghost_self", (-12.0, 3.4, 2.2), (-12.6, 4.4, 2.0), (-15.4, 8.4, 1.1), Actor("stranger", -15.4, 8.1, 180), sound=("static", .4)),
        Shot("line_feed_ghost_self_2", (-15.5, 8.3, 1.55), (-15.4, 7.9, 1.55), (-14.8, 4.6, 1.4), Actor("shifter", -14.8, 4.6, 0), True,
             sound=("whisper", .5)),
    ],
    "reel": [Shot("line_seal_original", (4.2, 11.6, 1.6), (4.3, 12.2, 1.5), (4.5, 13.9, 1.15), picture="pocket", torch=True)],
    "call": [Shot("scene_call", speaker="aliya", **LINE)],
    "handover": [Shot("scene_radio", sound=("static", .3), speaker="dispatcher", **RADIO)],
    "archive": [Shot("scene_archive", picture="pocket", **JOURNAL)],
    # --- финалы
    "end-last": [
        Shot("end_last_1", yard(0, -4.6, 1.5), yard(0, -2.9, 1.5), yard(0, 4, 1.35), Actor("shifter", 0, YARD[1] + .4, 180),
             sound=("engine", .5)),
        Shot("end_last_2", yard(.3, -2.6, 1.5), yard(.2, -2.3, 1.5), yard(0, 4, 1.35), Actor("shifter", 0, YARD[1] + .4, 180),
             picture="pocket"),
        Shot("end_last_3", yard(-.9, -3.4, 1.5), yard(-.9, -.4, 1.5), yard(.6, 8, 1.3), Actor("shifter", .35, YARD[1] - .6, 0, True)),
    ],
    "end-normal": [
        Shot("end_normal_1", yard(-1.5, -5, 1.5), yard(.6, -3.2, 1.6), yard(1, 8, 1.9), sound=("engine", .7)),
        Shot("end_normal_2", sound=("contact", .7), **JOURNAL),
    ],
    "end-breach": [
        Shot("end_breach_1", (-20.9, .1, 1.5), (-18.3, .1, 1.5), (0, 0, 1.3), sound=("slam", .5)),
        Shot("end_breach_2", (-13.6, 5.2, 1.6), (-14.5, 6.0, 1.55), (-15.7, 8.35, 1.2), Actor("stranger", -15.95, 8.3, 200)),
        Shot("end_breach_3", sound=("static", .4), **RADIO),
    ],
}


def reading_time(text):
    """Сколько секунд держать строку: успеть прочитать, но не заскучать."""
    return max(3.4, 1.7 + .055 * len(text))


def look_at(eye, target, line, torch=False, speaker=None):
    """Один кадр от глаз игрока: взгляд приближается к предмету, пока звучит строка."""
    near = tuple(a + (b - a) * .3 for a, b in zip(eye, target))
    return [Shot(line, tuple(eye), near, tuple(target), torch=torch, speaker=speaker)]


class Intro:
    def __init__(self, app):
        self.app = app
        self.kind = None        # какая сцена идёт; None — никакая
        self.shots = []
        self.index = 0
        self.clock = 0.0
        self.done = None
        self.options = None     # варианты ответа на последнем кадре: [(подпись, действие), ...]

    @property
    def shot(self):
        """Текущий кадр; последний кадр финала остаётся фоном титра."""
        return self.shots[self.index] if self.kind and self.app.mode in ("intro", "ending") else None

    @property
    def figure(self):
        """Кто стоит в кадре: (кто, x, y, поворот, пройденный путь или None)."""
        shot = self.shot
        if not shot or not shot.actor:
            return None
        actor = shot.actor
        path = min(self.clock, self.length) * WALK_SPEED if actor.walks else None
        return actor.who, actor.x, actor.y + (path or 0.0), actor.h, path

    @property
    def torch(self):
        """Горит ли в кадре фонарь (в этих углах нет своей лампы)."""
        return bool(self.shot and self.shot.torch)

    def start(self, kind, done=None, options=None, shots=None):
        """done вызывается один раз, когда сцена досмотрена или пропущена; с options вместо него — выбор.

        shots — свои кадры вместо таблицы SHOTS (например, взгляд игрока на предмет: look_at)."""
        self.kind = kind
        self.shots = shots or SHOTS[kind]
        self.done = done
        self.options = options
        self.app.page("intro")
        self.show(0)

    @property
    def asking(self):
        """Последний кадр ждёт ответа игрока."""
        return bool(self.options) and self.index == len(self.shots) - 1

    def show(self, index):
        self.index = index
        self.clock = 0.0
        shot = self.shots[index]
        self.text = tr(shot.line) if shot.line else ""
        spoken = self.app.audio.voice("say-" + shot.line) if shot.line else 0.0     # запись есть только на казахском
        self.length = max(reading_time(self.text), spoken + .5) if shot.line else shot.seconds
        repeated = index and shot.picture and self.shots[index - 1].picture == shot.picture
        self.fade_in = 0.0 if repeated else FADE        # та же картинка — без моргания
        following = self.shots[index + 1] if index + 1 < len(self.shots) else None
        same = following and shot.picture and following.picture == shot.picture
        self.fade_out = 0.0 if same or self.asking else FADE
        speaker = tr("speaker_" + shot.speaker) if shot.speaker else ""
        options = [(label, lambda act=act: self.choose(act)) for label, act in self.options] if self.asking else None
        self.app.ui.intro(self.text, shot.picture, index, len(self.shots), speaker, options)
        if shot.sound:
            self.app.audio.play(*shot.sound)
        self.pose()

    def choose(self, act):
        self.close()
        act()

    def close(self):
        """Сцена закончилась: голос замолкает; финал остаётся на экране под титром."""
        self.app.audio.stop_voice()
        self.options = None
        if self.kind and not self.kind.startswith("end-"):
            self.kind = None

    def skip(self):
        if self.options:
            if not self.asking:
                self.show(len(self.shots) - 1)
            return
        done, self.done = self.done, None
        self.close()
        if done:
            done()

    def pose(self):
        shot = self.shots[self.index]
        part = min(1.0, self.clock / self.length)
        part = part * part * (3 - 2 * part)
        camera = self.app.camera
        camera.setPos(*(a + (b - a) * part for a, b in zip(shot.start, shot.end)))
        camera.lookAt(Point3(*shot.look))
        dark = 0.0
        if self.fade_in:
            dark = max(dark, 1 - self.clock / self.fade_in)
        if self.fade_out:
            dark = max(dark, 1 - (self.length - self.clock) / self.fade_out)
        self.app.ui.curtain(max(0.0, min(1.0, dark)))

    def update(self, dt):
        self.clock += dt
        if self.clock < self.length or self.asking:
            self.pose()
        elif self.index + 1 < len(self.shots):
            self.show(self.index + 1)
        else:
            self.skip()
