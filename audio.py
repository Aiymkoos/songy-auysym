"""Звук: фоновые петли, позиционные (3D) звуки, голос рации и субтитры.

* Обычные звуки (интерфейс, шаги игрока) проигрываются как 2D.
* Звуки окружения (стуки, хлопки, звонок телефона, шёпот) загружаются
  второй копией через Audio3DManager и звучат из точки в пространстве:
  громкость зависит от расстояния, а стерео — от поворота головы.
* Голосовые реплики сопровождаются субтитрами: текст делится на фразы,
  и время каждой фразы пропорционально её длине.
"""
import re

from direct.showbase.Audio3DManager import Audio3DManager

from night import ROOT
from world import filename

# Звуки, у которых есть 3D-копия.
SPATIAL = ("knocks", "slam", "step", "step-metal", "whisper", "ring", "buzz",
           "creak", "beep", "static", "rain", "stinger")
# Фоновые петли и их громкость управляются из главного цикла.
AMBIENT = ("plant", "drain", "pursuit", "hum", "heart", "breath")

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


class Audio:
    def __init__(self, app):
        self.app = app
        self.master = 0.75
        self.sfx = {}
        for path in sorted((ROOT / "assets").glob("*.wav")):
            self.sfx[path.stem] = app.loader.loadSfx(filename(path))
        self.space = Audio3DManager(app.sfxManagerList[0], app.camera)
        self.space.setDistanceFactor(1.0)
        self.space.setDropOffFactor(0.42)
        self.spatial = {}
        self.anchors = {}
        for name in SPATIAL:
            if name in self.sfx:
                sound = self.space.loadSfx(filename(ROOT / "assets" / (name + ".wav")))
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
        self.voice_speaker = ""

    # --- одиночные звуки ------------------------------------------------------
    def play(self, name, volume=1.0, rate=1.0):
        sound = self.sfx.get(name)
        if sound:
            sound.setPlayRate(rate)
            sound.setVolume(volume * self.master)
            sound.play()

    def play_at(self, name, position, volume=1.0, rate=1.0):
        """Звук из точки пространства (если 3D-копии нет — обычный)."""
        sound = self.spatial.get(name)
        if not sound:
            self.play(name, volume, rate)
            return
        self.anchors[name].setPos(position)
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
    def voice(self, name, text, speaker=""):
        self.stop_voice()
        sound = self.sfx.get(name)
        if not sound:
            return
        sound.setVolume(0.95 * self.master)
        sound.play()
        self.voice_sound = sound
        self.voice_clock = 0.0
        self.voice_speaker = speaker
        self.voice_lines = split_caption(text, max(1.0, sound.length() - 0.4))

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

    # --- кадр ------------------------------------------------------------------
    def update(self, dt, ambient_levels, focus):
        """ambient_levels — громкости фоновых петель, focus — множитель (пауза/меню тише)."""
        if self.voice_sound:
            self.voice_clock += dt
            if self.voice_clock > (self.voice_lines[-1][1] + 0.6 if self.voice_lines else 0):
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
