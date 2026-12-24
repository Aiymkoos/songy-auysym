"""Звук: музыка, фоновые петли, позиционные (3D) звуки, голос рации и субтитры.

* Обычные звуки (интерфейс, шаги игрока) проигрываются как 2D.
* Звуки окружения (стуки, хлопки, звонок телефона, шёпот) загружаются
  второй копией через Audio3DManager и звучат из точки в пространстве:
  громкость зависит от расстояния, а стерео — от поворота головы.
* Файлы step_1, step_2 … — варианты одного звука: они чередуются и не повторяются подряд.
* Музыка меняется плавно: какая тема нужна сейчас, решает Game.music().
* Файл с кодом языка (voice-1.kk) заменяет общий, когда игра идёт на этом языке.
* Голосовые реплики сопровождаются субтитрами: текст делится на фразы,
  и время каждой фразы пропорционально её длине.
"""
import random
import re

from direct.showbase.Audio3DManager import Audio3DManager

import i18n
from night import ROOT
from world import filename

# Звуки, у которых есть 3D-копия.
SPATIAL = ("knocks", "slam", "step", "step-metal", "whisper", "ring", "buzz",
           "creak", "beep", "static", "rain", "stinger")
# До скольких метров звук не слабеет: телефон и стук должны доставать через весь коридор.
REACH = {"ring": 6.0, "slam": 3.0, "knocks": 2.5, "beep": 2.5}
# Фоновые петли и их громкость управляются из главного цикла.
AMBIENT = ("plant", "drain", "hum", "heart", "breath")
# Музыка: тема -> (повторять ли, секунд на нарастание, секунд на затихание).
MUSIC = {
    "music-menu": (True, 2.5, 2.5), "music-night": (True, 6.0, 5.0), "music-hour": (True, 3.0, 2.0),
    "music-chase": (True, .5, 2.5), "end-normal": (False, .1, 2.0), "end-breach": (False, .1, 2.0),
    "end-last": (False, .1, 2.0),
}
UNDER_VOICE = .3        # во сколько раз музыка тише, пока говорят
VARIANT = re.compile(r"_\d+$")

SENTENCE = re.compile(r"(?<=[.!?…»])\s+")


def split_caption(text, duration):
    """Делит реплику на фразы с временем начала и конца."""
    parts = [p.strip() for p in SENTENCE.split(text) if p.strip()]
    total = sum(len(p) for p in parts) or 1
    lines, clock = [], 0.0
    for part in parts:
        length = duration * len(part) / total
        lines.append((clock, clock + length, part))
        clock += length
    return lines


def sound_files():
    """Имя звука -> файл. Новые записи (.ogg) важнее старых (.wav); варианты step_1… заменяют одиночный step."""
    folder = ROOT / "assets"
    files = {path.stem: path for kind in ("*.wav", "*.ogg") for path in sorted(folder.glob(kind))}
    for name in [VARIANT.sub("", n) for n in files if VARIANT.search(n)]:
        files.pop(name, None)
    return files


class Audio:
    def __init__(self, app):
        self.app = app
        self.master = 0.75
        self.sfx = {}
        self.variants = {}       # "step" -> ["step_1", "step_2", ...]
        self.last = {}           # какой вариант звучал в прошлый раз
        self.rng = random.Random()
        files = sound_files()
        for name, path in files.items():
            self.sfx[name] = app.loader.loadSfx(filename(path))
            if VARIANT.search(name):
                self.variants.setdefault(VARIANT.sub("", name), []).append(name)
        self.space = Audio3DManager(app.sfxManagerList[0], app.camera)
        self.space.setDistanceFactor(1.0)
        self.space.setDropOffFactor(0.42)
        self.spatial = {}
        self.anchors = {}
        for name, path in files.items():
            group = VARIANT.sub("", name.split(".")[0])
            if group in SPATIAL:
                sound = self.space.loadSfx(filename(path))
                self.space.setSoundMinDistance(sound, REACH.get(group, 1.0))
                anchor = app.render.attachNewNode("sound " + name)
                self.space.attachSoundToObject(sound, anchor)
                self.spatial[name] = sound
                self.anchors[name] = anchor
        for name in AMBIENT:
            sound = self.sfx.get(name)
            if sound:
                sound.setLoop(True)
                sound.setVolume(0)
                sound.play()
        self.loops = {}          # name -> {"volume", "until_step", "station"}
        self.voice_sound = None
        self.voice_lines = []
        self.voice_clock = 0.0
        self.voice_end = 0.0
        self.voice_speaker = ""
        self.music = {name: 0.0 for name in MUSIC if name in self.sfx}      # тема -> громкость сейчас
        self.music_started = set()
        for name in self.music:
            self.sfx[name].setLoop(MUSIC[name][0])

    # --- выбор файла ------------------------------------------------------------
    def pick(self, name):
        """Имя файла: версия для текущего языка или следующий вариант звука."""
        local = f"{name}.{i18n.current}"
        if local in self.sfx:
            return local
        names = self.variants.get(name)
        if not names:
            return name
        choice = self.rng.choice([n for n in names if n != self.last.get(name)] or names)
        self.last[name] = choice
        return choice

    def local(self, name):
        """Звук на языке игры (например, катушка с казахской фразой)."""
        return self.sfx.get(self.pick(name))

    # --- одиночные звуки ------------------------------------------------------
    def play(self, name, volume=1.0, rate=1.0):
        sound = self.sfx.get(self.pick(name))
        if sound:
            sound.setPlayRate(rate)
            sound.setVolume(volume * self.master)
            sound.play()

    def play_at(self, name, position, volume=1.0, rate=1.0):
        """Звук из точки пространства (если 3D-копии нет — обычный)."""
        copy = self.pick(name)
        sound = self.spatial.get(copy)
        if not sound:
            self.play(name, volume, rate)
            return
        self.anchors[copy].setPos(position)
        sound.setPlayRate(rate)
        sound.setVolume(volume * self.master)
        sound.play()

    # --- петли событий ----------------------------------------------------------
    def loop(self, name, volume=0.6, position=None, until_step=None, station=None):
        sound = self.spatial.get(name) if position is not None else self.sfx.get(name)
        if not sound:
            return
        if position is not None:
            self.anchors[name].setPos(*position)
        sound.setLoop(True)
        sound.setVolume(volume * self.master)
        sound.play()
        self.loops[name] = {"sound": sound, "volume": volume, "until_step": until_step, "station": station}

    def stop_loop(self, name):
        entry = self.loops.pop(name, None)
        if entry:
            entry["sound"].stop()
            entry["sound"].setLoop(False)

    def stop_station(self, station):
        """Игрок подошёл к источнику (например, снял трубку) — звук смолкает."""
        for name, entry in list(self.loops.items()):
            if entry["station"] == station:
                self.stop_loop(name)

    def stop_all_loops(self):
        for name in list(self.loops):
            self.stop_loop(name)

    # --- голос и субтитры ---------------------------------------------------------
    def voice(self, name, text="", speaker=""):
        """Говорит реплику; возвращает её длину (0, если записи на этом языке нет)."""
        self.stop_voice()
        sound = self.local(name)
        if not sound:
            return 0.0
        sound.setVolume(0.95 * self.master)
        sound.play()
        self.voice_sound = sound
        self.voice_clock = 0.0
        self.voice_speaker = speaker
        self.voice_lines = split_caption(text, max(1.0, sound.length() - 0.4))
        self.voice_end = sound.length() + .2
        return sound.length()

    def stop_voice(self):
        if self.voice_sound:
            self.voice_sound.stop()
        self.voice_sound = None
        self.voice_lines = []

    def caption(self):
        """Текущая строка субтитров голоса или пустая строка."""
        for start, end, text in self.voice_lines:
            if start <= self.voice_clock < end:
                return (self.voice_speaker + ":  " if self.voice_speaker else "") + text
        return ""

    # --- музыка -----------------------------------------------------------------
    def update_music(self, dt, theme, level):
        """Плавно ведёт к нужной теме; закончившие темы останавливаются и начнутся с начала."""
        if self.voice_sound:
            level *= UNDER_VOICE
        for name, now in self.music.items():
            repeat, rise, fall = MUSIC[name]
            goal = level if name == theme else 0.0
            step = dt / (rise if goal > now else fall)
            now = min(goal, now + step) if goal > now else max(goal, now - step)
            self.music[name] = now
            sound = self.sfx[name]
            if now > 0:
                sound.setVolume(now * self.master)
                if name not in self.music_started:
                    self.music_started.add(name)
                    sound.play()
            elif name in self.music_started and name != theme:
                self.music_started.discard(name)
                sound.stop()

    # --- кадр ------------------------------------------------------------------
    def update(self, dt, ambient_levels, focus, music=(None, 0.0)):
        """ambient_levels — громкости фоновых петель, focus — множитель (пауза/меню тише), music — (тема, громкость)."""
        self.update_music(dt, *music)
        if self.voice_sound:
            self.voice_clock += dt
            if self.voice_clock > self.voice_end:
                self.voice_sound = None
                self.voice_lines = []
        for name in AMBIENT:
            sound = self.sfx.get(name)
            if sound:
                sound.setVolume(ambient_levels.get(name, 0.0) * self.master * focus)
        index = self.app.record.index
        for name, entry in list(self.loops.items()):
            if entry["until_step"] is not None and entry["until_step"] != index:
                self.stop_loop(name)
            else:
                entry["sound"].setVolume(entry["volume"] * self.master * focus)
