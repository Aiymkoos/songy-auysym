"""Музыка и звуки игры: синтез без чужих записей (numpy, scipy, ffmpeg).

python tools/build_sound.py [имя ...]        # без имён — всё; результат — assets/*.ogg

Правила, по которым всё собрано:
* у каждого звука есть середина 200–3000 Гц: один только бас динамики ноутбука не играют;
* петли считаются на окружности (фильтры и эхо — круговая свёртка), поэтому шва нет;
* громкость приводится к LEVEL (дБА), чтобы щелчок не перекрикивал стук в дверь;
* звуки с номером (step_1, step_2 …) — варианты одного звука, игра берёт их по очереди.
"""
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.signal import lfilter

OUT = Path(__file__).resolve().parents[1] / "assets"
SR = 44100
TAU = 2 * np.pi
BUILD = {}


# --- инструменты --------------------------------------------------------------------
def sound(level, quality=4, copies=1):
    """Регистрирует звук: level — громкость в дБА, copies — сколько сделать вариантов."""
    def wrap(fn):
        BUILD[fn.__name__.replace("_", "-")] = (fn, level, quality, copies)
        return fn
    return wrap


def times(seconds):
    return np.arange(int(SR * seconds)) / SR


def spectrum(x, gain):
    """Круговой фильтр: gain(f) — усиление на частоте f."""
    f = np.fft.rfftfreq(x.shape[-1], 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) * gain(np.maximum(f, 1e-3)), x.shape[-1])


def band(x, low, high, order=2):
    return spectrum(x, lambda f: 1 / np.sqrt((1 + (low / f) ** (2 * order)) * (1 + (f / high) ** (2 * order))))


def peak(x, hz, q):
    """Узкий резонанс — «тело» предмета."""
    return spectrum(x, lambda f: 1 / np.sqrt(1 + q * q * (f / hz - hz / f) ** 2))


def hit(t, start, attack, decay):
    u = t - start
    return np.where(u < 0, 0, np.minimum(1, np.maximum(u, 0) / attack) * np.exp(-np.maximum(u, 0) * decay))


def bump(t, start, length, power=1.0):
    u = np.clip((t - start) / length, 0, 1)
    return np.sin(np.pi * u) ** power


def impulse(rng, seconds, bright=5200, dark=1.7):
    """Отклик помещения: шум, у которого верха гаснут раньше низов. Два канала."""
    t = times(seconds)
    out = np.zeros((2, len(t)))
    for low, high, speed in ((90, 400, .8), (400, 1500, 1.0), (1500, bright, dark)):
        out += band(rng.standard_normal((2, len(t))), low, high) * np.exp(-6.9 * speed * t / seconds)
    out[:, :int(.004 * SR)] = 0
    return out / np.sqrt((out ** 2).sum(1, keepdims=True))


def room(rng, x, seconds, wet, loop=False, bright=5200):
    """Эхо помещения; loop — хвост заворачивается в начало. Возвращает стерео."""
    x = np.atleast_2d(x)
    ir = impulse(rng, seconds, bright)
    n = x.shape[-1]
    size = n if loop else n + ir.shape[-1]
    if loop and ir.shape[-1] > n:
        ir = ir[:, :n]
    tail = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[:, :n]
    return x * (1 - wet) + tail * wet


def drive(x, amount):
    return np.tanh(x * amount) / np.tanh(amount)


def loudness(x):
    """Громкость звучащей части в дБА — как её слышит человек."""
    mono = np.atleast_2d(x).mean(0)
    power = np.abs(np.fft.rfft(mono)) ** 2
    f2 = np.maximum(np.fft.rfftfreq(len(mono), 1 / SR), 1) ** 2
    a = 1.2589 * (12194 ** 2 * f2 ** 2) / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2))
    block = int(SR * .05)
    frames = mono[:len(mono) // block * block].reshape(-1, block)
    level = np.sqrt((frames ** 2).mean(1)) if len(frames) else np.ones(1)
    active = max(.05, (level > level.max() * .1).mean())
    return 10 * np.log10(2 * (power * a ** 2).sum() / len(mono) ** 2 / active + 1e-12)


# --- музыкальные инструменты ----------------------------------------------------------
def hz(note):
    """'D3', 'Bb2', 'C#4' → частота."""
    name, octave = note[:-1], int(note[-1])
    step = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[name[0]]
    return 440 * 2 ** ((step + name.count("#") - name.count("b") + 12 * (octave - 4) - 9) / 12)


class Score:
    """Стерео-лента: ноты кладутся на время, в петле хвост переходит в начало."""

    def __init__(self, seconds, seed, loop=True):
        self.n = int(SR * seconds)
        self.seconds = seconds
        self.loop = loop
        self.rng = np.random.default_rng(seed)
        self.tape = np.zeros((2, self.n))

    def put(self, at, x, gain=1.0, pan=0.0):
        """pan: −1 слева, 1 справа."""
        x = np.atleast_2d(x) * gain
        sides = np.array([[np.cos((pan + 1) * np.pi / 4)], [np.sin((pan + 1) * np.pi / 4)]]) * 2 ** .5
        x = np.broadcast_to(x, (2, x.shape[-1])) * sides
        start = int(at * SR)
        if self.loop:
            where = np.arange(start, start + x.shape[-1]) % self.n
            np.add.at(self.tape, (slice(None), where), x)
        else:
            stop = min(self.n, start + x.shape[-1])
            if stop > start:
                self.tape[:, start:stop] += x[:, :stop - start]

    def noise(self, low, high, order=2):
        x = band(self.rng.standard_normal((2, self.n)), low, high, order)
        return x / x.std()

    def slow(self, cycles, phase=0.0):
        """Медленная волна 0..1 с целым числом периодов на петлю."""
        return .5 + .5 * np.sin(TAU * (cycles * np.arange(self.n) / self.n + phase))

    def room(self, seconds, wet, bright=5200):
        self.tape = room(self.rng, self.tape, seconds, wet, self.loop, bright)

    def wow(self, depth=.0011, cycles=23):
        """Плёнка чуть плывёт."""
        t = np.arange(self.n)
        shift = depth * SR * (np.sin(TAU * cycles * t / self.n) + .5 * np.sin(TAU * (cycles * 2 + 1) * t / self.n))
        self.tape = np.stack([np.interp(t + shift, t, side, period=self.n) for side in self.tape])


def pad(rng, freq, seconds, cutoff=900, rise=3.0, fall=4.5, voices=5, spread=.006):
    """Мягкий хор расстроенных пил — «струнные» вдалеке."""
    t = times(seconds)
    out = np.zeros((2, len(t)))
    for i in range(voices):
        f = freq * (1 + spread * (i / max(1, voices - 1) - .5) * 2 + rng.normal(0, .0006))
        vibrato = .0016 * np.sin(TAU * rng.uniform(4.2, 5.4) * t + rng.uniform(0, 6))
        phase = f * (t + np.cumsum(vibrato) / SR) + rng.random()
        wave = np.zeros(len(t))
        for k in range(1, 40):
            if f * k > min(cutoff * 4, 12000):
                break
            wave += np.sin(TAU * k * phase) / k / (1 + (f * k / cutoff) ** 2)
        side = i / max(1, voices - 1)
        out += wave * np.array([[1 - side * .7], [.3 + side * .7]])
    shape = np.minimum(1, t / rise) * np.minimum(1, (seconds - t) / fall)
    return out / voices * np.sin(np.clip(shape, 0, 1) * np.pi / 2) ** 2


def pluck(rng, freq, seconds=2.6, bright=.5, sustain=.994):
    """Щипок струны (Карплус — Стронг) с деревянным корпусом: звучит близко к домбре."""
    period = SR / freq
    n = int(SR * seconds)
    burst = int(period)
    x = np.zeros(n)
    x[:burst] = lfilter([bright], [1, bright - 1], rng.uniform(-1, 1, burst))
    x[:burst] -= x[:burst].mean()
    comb = max(1, int(period * .21))                    # место щипка
    x[comb:] -= .7 * x[:-comb].copy()
    whole, part = int(period - .5), (period - .5) % 1
    a = np.zeros(whole + 3)
    a[0] = 1
    a[whole] -= sustain * .5 * (1 - part)
    a[whole + 1] -= sustain * .5
    a[whole + 2] -= sustain * .5 * part
    y = lfilter([1], a, x)
    body = y + .9 * peak(y, 240, 5) + .6 * peak(y, 510, 6) + .3 * peak(y, 980, 6)
    t = times(seconds)
    knock = band(rng.standard_normal(n), 500, 2600) * np.exp(-t * 90) * .5
    body = (body / (np.abs(body).max() + 1e-9) + knock) * np.minimum(1, (seconds - t) * 6)
    return body


def bow(rng, freq, seconds, cutoff=1400, grit=.12):
    """Одиночная смычковая нота с шорохом канифоли."""
    t = times(seconds)
    vibrato = .003 * np.sin(TAU * 5.1 * t + rng.uniform(0, 6)) * np.minimum(1, t * 1.5)
    phase = np.cumsum(freq * (1 + vibrato + .002 * band(rng.standard_normal(len(t)), .3, 6))) / SR
    wave = sum(np.sin(TAU * k * phase) / k / (1 + (freq * k / cutoff) ** 2) for k in range(1, 32) if freq * k < 9000)
    wave = wave + .7 * peak(wave, 420, 4) + .4 * peak(wave, 1050, 5)
    wave += grit * band(rng.standard_normal(len(t)), 700, 3800) * 3
    return wave


def drum(rng, freq, seconds=.9, skin=.6):
    """Большой барабан: удар слышен и без сабвуфера — за счёт кожи и палки."""
    t = times(seconds)
    phase = np.cumsum(freq * (1 + 1.3 * np.exp(-t * 34))) / SR
    x = np.sin(TAU * phase) * np.exp(-t * 6.5) + .55 * np.sin(TAU * phase * 1.59) * np.exp(-t * 11)
    x += .4 * np.sin(TAU * phase * 2.92) * np.exp(-t * 16)
    x += skin * band(rng.standard_normal(len(t)), 220, 1900) * np.exp(-t * 28) * 1.5
    return x * np.minimum(1, t * 700)


def metal(rng, base, seconds, partials=9, rise=0.0, decay=1.0):
    """Негармоничный металл: смычок по листу или дальний удар."""
    t = times(seconds)
    out = np.zeros((2, len(t)))
    for i in range(partials):
        f = base * (1 + i * .62 + rng.uniform(-.09, .09))
        beat = np.sin(TAU * f * t + rng.uniform(0, 6)) + np.sin(TAU * f * 1.0031 * t + rng.uniform(0, 6))
        out += beat * np.exp(-t * decay * (.5 + i * .22)) / (1 + i * .55) * rng.uniform(.3, 1, (2, 1))
    if rise:
        out *= np.sin(np.clip(t / rise, 0, 1) * np.pi / 2) ** 2 * np.minimum(1, (seconds - t) / (seconds * .4))
    return out


# --- музыка ----------------------------------------------------------------------------
MOTIF = [(0, "D4", .9), (1.1, "E4", .6), (1.65, "F4", .9), (3.3, "E4", .7), (4.4, "D4", .8), (5.5, "A3", 1.0)]
ANSWER = [(0, "G4", .8), (1.1, "F4", .6), (1.65, "E4", .9), (3.3, "D4", .7), (4.4, "C4", .6), (5.5, "D4", 1.0)]


def strum(score, at, note, gain, pan=0.0, drone=None):
    """Домбра: мелодическая струна и открытая вторая чуть раньше неё."""
    if drone:
        score.put(at - .018 if at > .02 else at, pluck(score.rng, hz(drone), 3.0, .34), gain * .42, pan)
    score.put(at, pluck(score.rng, hz(note), 3.0, .46), gain, pan)


@sound(-29)
def music_menu():
    """Главный экран и вступление: дальние струнные и одинокая домбра."""
    s = Score(56, 101)
    chords = [("D2", "A2", "D3", "F3", "E4"), ("Bb1", "F2", "D3", "F3", "A3"),
              ("G2", "D3", "Bb3", "D4", "E4"), ("A1", "E3", "G3", "Bb3", "D4")]
    for i, chord in enumerate(chords):
        for j, note in enumerate(chord):
            s.put(i * 14, pad(s.rng, hz(note), 18.5, 640 + 90 * j, 4.5, 6), .30 / (1 + j * .12), (j - 2) * .3)
    for at, line in ((7.5, MOTIF), (35.5, ANSWER)):
        for t, note, gain in line:
            strum(s, at + t, note, .42 * gain, -.15, "D3" if t in (0, 3.3, 5.5) else None)
    for at, note in ((21.6, "A3"), (24.9, "D4"), (49.4, "Bb3"), (52.7, "A3")):
        strum(s, at, note, .24, .3)
    s.put(27, metal(s.rng, 310, 9, 8, 4.5, .1), .035, .5)
    s.tape += s.noise(180, 700) * (.010 + .016 * s.slow(3)) + s.noise(2000, 6000) * .0028
    s.room(4.2, .42)
    s.wow()
    return s.tape


@sound(-34)
def music_night():
    """Обход: почти тишина, гул и редкие далёкие ноты."""
    s = Score(72, 202)
    for at, note, cut in ((0, "D2", 420), (18, "Eb2", 460), (36, "D2", 420), (54, "C2", 480)):
        s.put(at, pad(s.rng, hz(note), 24, cut, 7, 8), .50)
        s.put(at + 2, pad(s.rng, hz(note) * 3, 22, 620, 8, 9), .16, .3)
    for at, note, pan in ((5, "A4", -.6), (13.4, "Bb4", .5), (29, "E4", -.4), (31.2, "F4", -.3),
                          (47, "A4", .6), (61, "Eb4", -.5), (63.6, "D4", -.4)):
        t = times(5.5)
        f = hz(note)
        tone = np.sin(TAU * f * t + 1.3 * np.exp(-t * 3) * np.sin(TAU * f * 2.003 * t)) * np.exp(-t * 1.1)
        s.put(at, tone * np.minimum(1, t * 220) * np.minimum(1, (5.5 - t) * 3), .10, pan)
    for at, base, pan in ((9, 190, .7), (25, 260, -.7), (42, 170, .3), (66, 230, -.2)):
        s.put(at, metal(s.rng, base, 10, 9, 5, .08), .06, pan)
    s.tape += s.noise(150, 520) * (.012 + .018 * s.slow(4) * s.slow(3, .3))
    s.room(5.0, .55)
    s.wow(.0014, 31)
    return s.tape


@sound(-29)
def music_hour():
    """«Последний час»: часы, низкий пульс и две соседние ноты, которые не дают покоя."""
    beat = .8
    s = Score(beat * 60, 303)
    for i in range(60):
        t = times(.12)
        tick = band(s.rng.standard_normal(len(t)), 1700 if i % 2 else 2300, 5200) * np.exp(-t * 85)
        tick += .5 * np.sin(TAU * (1150 if i % 2 else 1480) * t) * np.exp(-t * 60)
        s.put(i * beat, tick, .055, .35 if i % 2 else -.35)
        if i % 4 == 0:
            s.put(i * beat, drum(s.rng, 58, 1.1, .35), .34)
            s.put(i * beat + .24, drum(s.rng, 52, .9, .22), .20)
    for bar in range(15):
        note = ("D3", "Eb3", "D3", "Eb3", "D3", "F3", "E3", "Eb3")[bar % 8]
        t = times(beat * 4 + .5)
        shape = np.sin(np.clip(t / (beat * 3), 0, 1) * np.pi / 2) ** 2 * np.minimum(1, (t[-1] - t) / .7)
        s.put(bar * beat * 4, bow(s.rng, hz(note), beat * 4 + .5, 1100) * shape, .075 + .035 * (bar % 5) / 4, -.25)
        s.put(bar * beat * 4, bow(s.rng, hz(note) / 2, beat * 4 + .5, 700) * shape, .10, .1)
    for at in (9.6, 28.8, 40.0):
        t = times(7)
        tremolo = .55 + .45 * np.sin(TAU * 11.5 * t)
        high = pad(s.rng, hz("A5"), 7, 2600, 4.5, 1.2) + pad(s.rng, hz("Bb5"), 7, 2600, 4.5, 1.2)
        s.put(at, high * tremolo, .16, .2)
    s.tape += s.noise(160, 600) * (.008 + .010 * s.slow(5))
    s.room(2.4, .28)
    return s.tape


@sound(-24)
def music_chase():
    """Погоня: барабаны и струнные шестнадцатыми."""
    beat = 60 / 138
    s = Score(beat * 32, 404)
    for i in range(128):
        note = ("D3", "D3", "Eb3", "D3", "F3", "D3", "Eb3", "C#3")[i % 8]
        if i // 32 == 3:
            note = {"D3": "F3", "Eb3": "Gb3", "F3": "Ab3", "C#3": "E3"}[note]
        t = times(.16)
        shape = np.minimum(1, t * 160) * np.exp(-t * 15) * np.minimum(1, (.16 - t) * 60)
        accent = 1.35 if i % 4 == 0 else .85
        s.put(i * beat / 4, bow(s.rng, hz(note), .16, 2300, .2) * shape, .20 * accent, -.35 if i % 2 else .1)
    for bar in range(8):
        for step, gain, freq in ((0, 1, 62), (.75, .55, 74), (1.5, .8, 62), (2.5, .6, 74), (3, .9, 62), (3.5, .5, 84)):
            s.put((bar * 4 + step) * beat, drum(s.rng, freq, .8, .8), .62 * gain, .1 if step % 1 else -.1)
        t = times(.3)
        s.put((bar * 4 + 2) * beat, band(s.rng.standard_normal(len(t)), 900, 6000) * np.exp(-t * 22), .16, .4)
        if bar % 2 == 1:
            t = times(beat * 4)
            swell = (t / t[-1]) ** 2.2 * np.minimum(1, (t[-1] - t) * 40)
            cluster = sum(bow(s.rng, hz(n), beat * 4, 2600, .1) for n in ("A4", "Bb4", "E5"))
            s.put(bar * 4 * beat, cluster * swell, .075, .3)
    s.put(0, metal(s.rng, 420, 3.5, 10, 0, 1.6), .10, -.5)
    s.room(1.3, .20)
    return drive(s.tape * .8, 1.3)


@sound(-28)
def end_normal():
    """«Обычная смена»: утро как утро, мелодия обрывается на вопросе."""
    s = Score(24, 505, loop=False)
    for at, chord in ((0, ("D2", "A2", "F3", "C4")), (6, ("Bb1", "F2", "D3", "A3")), (12, ("C2", "G2", "E3", "G3")),
                      (17, ("D2", "A2", "E3", "G3"))):
        for j, note in enumerate(chord):
            s.put(at, pad(s.rng, hz(note), 8.4, 800, 2, 3.4), .32 / (1 + .12 * j), (j - 1.5) * .3)
    for t, note, gain in MOTIF[:5]:
        strum(s, 3 + t, note, .40 * gain, -.1, "D3" if t == 0 else None)
    for t, note, gain in ANSWER[:3]:
        strum(s, 12.5 + t, note, .34 * gain, .1)
    s.room(3.6, .40)
    return s.tape * np.minimum(1, (24 - times(24)) / 4)


@sound(-27)
def end_breach():
    """«Нарушение протокола»: та же мелодия задом наперёд, поверх — помехи."""
    s = Score(20, 606, loop=False)
    for note, pan in (("D2", 0), ("Eb2", .2), ("A2", -.3), ("Ab3", .4), ("D4", -.4)):
        s.put(0, pad(s.rng, hz(note), 19, 760, 6, 1.2, spread=.012), .26, pan)
    back = Score(8, 607, loop=False)
    for t, note, gain in MOTIF:
        strum(back, .4 + t, note, .5 * gain, 0, "D3")
    back.room(3, .45)
    s.put(3, back.tape[:, ::-1], .8)
    s.put(10.5, back.tape[:, ::-1], .55)
    s.room(2.6, .30)
    t = times(20)
    s.tape += s.noise(900, 4800) * (.010 + .055 * np.clip((t - 12) / 6, 0, 1) ** 2)
    return s.tape * np.where(t < 18.6, 1, np.maximum(0, 1 - (t - 18.6) * 30))


@sound(-27)
def end_last():
    """«Последняя смена»: мелодия наконец разрешается, светает."""
    s = Score(30, 707, loop=False)
    for at, chord in ((0, ("F2", "C3", "A3", "C4")), (6.5, ("Bb1", "F2", "D3", "F3", "A3")), (13, ("C2", "G2", "E3", "Bb3")),
                      (19.5, ("F2", "C3", "F3", "A3", "C4"))):
        for j, note in enumerate(chord):
            s.put(at, pad(s.rng, hz(note), 10.4, 1000, 2.2, 3.8), .30 / (1 + .1 * j), (j - 2) * .28)
    for t, note, gain in MOTIF:
        strum(s, 2.6 + t, note, .42 * gain, -.12, "D3" if t == 0 else None)
    for t, note, gain in ((0, "G4", .8), (1.1, "A4", .8), (1.65, "G4", .7), (3.3, "F4", .8), (4.4, "G4", .7), (5.5, "A4", .7),
                          (6.6, "F4", 1.0)):
        strum(s, 13 + t, note, .42 * gain, -.12, "C4" if t in (0, 3.3) else None)
    for at in (17.5, 19.1, 22.4, 23.0, 25.7, 26.2):                     # птицы за окном
        for k in range(int(s.rng.integers(2, 5))):
            t = times(.09)
            f = 3300 + 500 * s.rng.random() + 900 * np.sin(np.pi * t / .09)
            s.put(at + k * .13, np.sin(TAU * np.cumsum(f) / SR) * bump(t, 0, .09, 2), .020, .6 - .2 * k)
    s.room(3.8, .40)
    return s.tape * np.minimum(1, (30 - times(30)) / 5)


# --- фон помещений ------------------------------------------------------------------------
@sound(-35)
def plant():
    """Вентиляция поста: ровный поток воздуха и далёкий мотор."""
    s = Score(14, 11)
    t = np.arange(s.n) / SR
    air = s.noise(140, 900, 1) * (.8 + .2 * s.slow(3)) + .35 * s.noise(900, 3200) * (.6 + .4 * s.slow(5, .2))
    motor = sum(np.sin(TAU * round(f * 14) / 14 * t + i) * g for i, (f, g) in enumerate(((49, .9), (98, .8), (147, .5), (196, .42), (294, .2))))
    return .16 * air + .10 * motor * (.8 + .2 * s.slow(7))


@sound(-35)
def drain():
    """Подвал: гул пустоты и капли, которые падают не по часам."""
    s = Score(17, 12)
    for at in (.7, 2.9, 3.6, 6.8, 9.1, 11.7, 12.2, 15.1):
        t = times(.22)
        f = s.rng.uniform(620, 1250)
        sweep = f * (1 + .9 * np.clip(t * 9, 0, 1))
        drop = np.sin(TAU * np.cumsum(sweep) / SR) * np.exp(-t * 34) * np.minimum(1, t * 900)
        s.put(at, drop, s.rng.uniform(.16, .42), s.rng.uniform(-.8, .8))
    s.room(3.2, .55)
    s.tape += s.noise(90, 420, 1) * (.05 + .03 * s.slow(3)) + s.noise(500, 1600) * .009
    return s.tape


@sound(-37)
def hum():
    """Аварийный режим: трансформатор гудит на сотне герц и её обертонах."""
    s = Score(8, 13)
    t = np.arange(s.n) / SR
    tone = sum(np.sin(TAU * f * t + i * 1.7) * g for i, (f, g) in enumerate(((50, .5), (100, 1), (200, .7), (300, .42), (400, .3), (600, .16), (800, .08))))
    return .12 * tone * (.86 + .14 * s.slow(4)) + s.noise(200, 900) * .012


@sound(-28)
def rain():
    """Дождь за наружной дверью: шелест и отдельные капли по железу."""
    s = Score(12, 14)
    s.tape = s.noise(500, 5200, 1) * .05 * (.8 + .2 * s.slow(2)) + s.noise(160, 520) * .02
    for _ in range(420):
        t = times(.03)
        s.put(s.rng.random() * 12, band(s.rng.standard_normal(len(t)), 900, 6500) * np.exp(-t * 260), s.rng.uniform(.05, .32))
    return s.tape.mean(0)


@sound(-27)
def heart():
    """Сердце: два толчка с призвуком в груди, который слышно и на маленьких динамиках."""
    t = np.arange(int(SR * 1.0)) / SR
    x = np.zeros(len(t))
    rng = np.random.default_rng(15)
    for at, gain in ((.03, 1), (.30, .72)):
        u = np.maximum(0, t - at)
        body = np.sin(TAU * np.cumsum(62 + 70 * np.exp(-u * 40)) / SR) + .5 * np.sin(TAU * 176 * u) + .22 * np.sin(TAU * 262 * u)
        x += body * hit(t, at, .008, 21) * gain
        x += band(rng.standard_normal(len(t)), 160, 620) * hit(t, at, .004, 42) * gain * .7
    return x


@sound(-31)
def breath():
    """Дыхание: вдох выше и короче, выдох ниже и длиннее."""
    t = np.arange(int(SR * 5.2)) / SR
    rng = np.random.default_rng(16)
    x = np.zeros(len(t))
    noise = rng.standard_normal(len(t))
    inhale = peak(noise, 1500, 2.2) + .7 * peak(noise, 2900, 3)
    exhale = peak(noise, 620, 1.8) + .8 * peak(noise, 1180, 3) + .25 * peak(noise, 2500, 4)
    for at in (.05, 2.65):
        x += inhale * bump(t, at, .95, 1.6) * .8 + exhale * bump(t, at + 1.12, 1.30, 1.3)
    return x


# --- шаги и предметы ---------------------------------------------------------------------------
@sound(-29, copies=5)
def step(k=0):
    """Подошва по бетону: пятка, носок, песок."""
    rng = np.random.default_rng(100 + k)
    t = times(.42)
    x = np.zeros(len(t))
    noise = rng.standard_normal(len(t))
    toe = rng.uniform(.075, .11)
    for at, gain in ((.004, 1), (toe, .5)):
        f = rng.uniform(105, 135)
        u = np.maximum(0, t - at)
        x += np.sin(TAU * f * u * (1 - .8 * u)) * hit(t, at, .003, 46) * gain * .9
        x += band(noise, 240, 1300) * hit(t, at, .002, 58) * gain * 1.5
        x += band(noise, 1800, 6200) * hit(t, at, .001, 95) * gain * .55
    x += band(noise, 2600, 7500) * bump(t, toe, rng.uniform(.07, .13), 1.5) * rng.uniform(.05, .13)
    return room(rng, x, .7, .22).mean(0)


@sound(-27, copies=4)
def step_metal(k=0):
    """Шаг по решётке подвала: звон на разных прутьях."""
    rng = np.random.default_rng(200 + k)
    t = times(.62)
    noise = rng.standard_normal(len(t))
    x = band(noise, 260, 1500) * hit(t, .003, .002, 48) * 1.3
    for _ in range(7):
        f = rng.uniform(380, 2700)
        x += np.sin(TAU * f * t + rng.uniform(0, 6)) * hit(t, .003, .002, rng.uniform(9, 20)) * .16
    x += band(noise, 300, 1700) * hit(t, rng.uniform(.08, .11), .002, 60) * .5
    return room(rng, x, 1.4, .30).mean(0)


@sound(-21)
def knocks():
    """Три удара кулаком в железную рольставню."""
    rng = np.random.default_rng(17)
    t = times(2.9)
    x = np.zeros(len(t))
    for i, at in enumerate((.02, .74, 1.42)):
        u = np.maximum(0, t - at)
        noise = rng.standard_normal(len(t))
        x += np.sin(TAU * 92 * u * (1 - .3 * u)) * hit(t, at, .003, 17) * .9
        for f, g, d in ((187, .55, 13), (311, .45, 11), (468, .34, 13), (742, .22, 17), (1130, .12, 22)):
            x += np.sin(TAU * f * rng.uniform(.985, 1.015) * u) * hit(t, at, .002, d) * g
        x += band(noise, 300, 2400) * hit(t, at, .001, 42) * 1.1
        for r in range(4):                              # ламели дребезжат после удара
            x += band(noise, 1200, 4800) * hit(t, at + .05 + r * .034, .001, 110) * .16
    return room(rng, x, 1.7, .32).mean(0)


@sound(-20)
def slam():
    """Рольставня падает в пол."""
    rng = np.random.default_rng(18)
    t = times(2.3)
    noise = rng.standard_normal(len(t))
    x = np.sin(TAU * 70 * t * (1 - .15 * t)) * hit(t, .02, .003, 8) * .9 + band(noise, 180, 2200) * hit(t, .02, .001, 19) * 1.8
    for f, g, d in ((143, .5, 6), (236, .45, 5), (389, .3, 5.5), (617, .2, 7), (988, .12, 9), (1540, .07, 12)):
        x += np.sin(TAU * f * t) * hit(t, .02, .002, d) * g
    for r in range(9):
        x += band(noise, 900, 5200) * hit(t, .06 + r * .041, .001, 80) * .34 * .8 ** r
    return room(rng, x, 2.0, .34).mean(0)


@sound(-28, copies=3)
def creak(k=0):
    """Скрип петли: металл цепляется и срывается, высота гуляет."""
    rng = np.random.default_rng(300 + k)
    seconds = (1.2, .95, 1.4)[k]
    t = times(seconds)
    wander = np.interp(t, np.linspace(0, seconds, 9), rng.uniform(-1, 1, 9))
    rate = (62, 85, 48)[k] * (1 + .55 * np.sin(np.pi * t / seconds) + .22 * wander)
    phase = np.cumsum(rate) / SR
    pulses = np.diff(np.floor(phase), prepend=0) * rng.uniform(.5, 1, len(t))
    x = sum(g * peak(pulses, f * (1 + .04 * k), q) for f, g, q in ((510, 1, 14), (870, .9, 18), (1420, .7, 20), (2350, .45, 22), (3300, .22, 20)))
    x += band(rng.standard_normal(len(t)), 700, 3200) * .002
    return room(rng, x * bump(t, 0, seconds, .5), 1.1, .30).mean(0)


@sound(-29)
def contact():
    """Щелчок тумблера: пружина и упор."""
    rng = np.random.default_rng(19)
    t = times(.22)
    noise = rng.standard_normal(len(t))
    x = band(noise, 900, 5200) * hit(t, .002, .0006, 210) + .8 * band(noise, 350, 2400) * hit(t, .034, .0006, 120)
    x += .25 * np.sin(TAU * 1730 * t) * hit(t, .034, .001, 70) + .3 * np.sin(TAU * 310 * t) * hit(t, .034, .001, 60)
    return x


@sound(-34)
def pencil():
    """Штрих карандаша: сухой шорох грифеля по бумаге."""
    rng = np.random.default_rng(27)
    t = times(.26)
    noise = rng.standard_normal(len(t))
    grain = np.interp(t, np.linspace(0, .26, 60), rng.uniform(.3, 1, 60))
    return (band(noise, 1800, 6500) + .5 * band(noise, 500, 1500)) * grain * bump(t, 0, .26, .6)


@sound(-25)
def buzz():
    """Лампа дневного света: гул дросселя и треск стартёра."""
    rng = np.random.default_rng(20)
    t = times(1.6)
    x = sum(np.sin(TAU * 100 * k * t + k) * g for k, g in ((1, .5), (2, .8), (3, .5), (4, .45), (6, .3), (8, .2), (12, .1)))
    gate = np.interp(t, np.linspace(0, 1.6, 40), (rng.random(40) > .38) * rng.uniform(.5, 1, 40))
    x *= gate * .3
    for at in rng.uniform(0, 1.5, 22):
        x += band(rng.standard_normal(len(t)), 1500, 8000) * hit(t, at, .0005, 170) * rng.uniform(.2, .9)
    return x * np.minimum(1, (1.6 - t) * 12)


@sound(-24)
def beep():
    """Датчик С-2: три коротких сигнала старого пьезоизлучателя."""
    t = times(1.25)
    gate = sum(np.clip(np.minimum((t - a) * 160, (a + .15 - t) * 160), 0, 1) for a in (.02, .38, .74))
    tone = np.sin(TAU * 1320 * t) + .30 * np.sin(TAU * 2640 * t) + .16 * np.sin(TAU * 3960 * t)
    return room(np.random.default_rng(21), tone * gate, .9, .18).mean(0)


@sound(-24)
def bell():
    """Сигнал на пульте: один удар в маленький колокол и отзвук."""
    rng = np.random.default_rng(22)
    t = times(2.8)
    x = np.zeros(len(t))
    for at, gain in ((.01, 1), (.42, .62)):
        for f, g, d in ((612, 1, 2.6), (1224 * 1.004, .55, 3.4), (1652, .42, 4.2), (2390, .26, 6), (3480, .14, 9)):
            x += np.sin(TAU * f * np.maximum(0, t - at)) * hit(t, at, .002, d) * g * gain
        x += band(rng.standard_normal(len(t)), 2000, 6000) * hit(t, at, .0005, 200) * .3
    return room(rng, x, 1.6, .28).mean(0)


@sound(-18)
def ring():
    """Внутренний телефон: молоточек бьёт по двум чашкам, пауза."""
    rng = np.random.default_rng(23)
    t = times(4.0)
    x = np.zeros(len(t))
    period = 1 / 23
    for i in range(int(1.55 / period)):
        at = .02 + i * period + rng.uniform(-.0012, .0012)
        cup = ((1046, 1), (2510, .5), (4120, .22)) if i % 2 else ((1174, 1), (2820, .5), (4600, .2))
        size = int(SR * .9)
        start = int(at * SR)
        u = np.arange(min(size, len(t) - start)) / SR
        for f, g in cup:
            x[start:start + len(u)] += np.sin(TAU * f * u) * np.exp(-u * (7 + f / 420)) * np.minimum(1, u * 1500) * g * .22
    return room(rng, x, 1.0, .20).mean(0) * np.minimum(1, (4 - t) * 4)


@sound(-26)
def static():
    """Рация: щелчок тангенты, шум эфира, обрыв несущей."""
    rng = np.random.default_rng(24)
    t = times(1.25)
    noise = rng.standard_normal(len(t))
    flutter = np.interp(t, np.linspace(0, 1.25, 30), rng.uniform(.45, 1, 30))
    x = band(noise, 420, 3400) * flutter * np.clip(t * 60, 0, 1) * np.clip((1.12 - t) * 18, 0, 1)
    whistle = np.sin(TAU * np.cumsum(1900 - 1100 * np.clip(t / .5, 0, 1)) / SR)
    x += .5 * whistle * bump(t, .06, .5) + band(noise, 800, 5000) * (hit(t, .001, .0005, 180) + hit(t, 1.13, .0005, 150)) * 2.2
    return drive(x * .5, 1.6)


@sound(-21)
def stinger():
    """Появление фигуры: удар, смычковый скрежет и расстроенные струнные."""
    rng = np.random.default_rng(25)
    t = times(3.2)
    x = drum(rng, 55, 3.2, .7) * 1.0
    for note, g in (("Eb4", .30), ("E4", .30), ("A4", .24), ("Bb4", .26), ("E5", .16)):
        f = hz(note)
        wave = sum(np.sin(TAU * k * f * (t + .0009 * np.sin(TAU * 6.1 * t + k)) + rng.uniform(0, 6)) / k for k in range(1, 9))
        x += wave * hit(t, .01, .02, 1.9) * g * .55
    x += peak(rng.standard_normal(len(t)), 1900, 5) * hit(t, .0, .01, 4.5) * 1.1
    return room(rng, x, 2.4, .34).mean(0)


@sound(-27)
def engine():
    """Автобус отъезжает: дизель, шипение дверей, затихает за поворотом."""
    rng = np.random.default_rng(26)
    seconds = 8.0
    t = times(seconds)
    turn = np.interp(t, (0, 1.2, 2.6, 2.9, 5.2, 8), (13, 13, 27, 19, 32, 30))
    phase = np.cumsum(turn) / SR
    x = sum(np.sin(TAU * k * phase + k * k) * g for k, g in ((1, .5), (2, .9), (3, .6), (4, .8), (6, .55), (8, .45), (12, .3), (16, .18)))
    noise = rng.standard_normal(len(t))
    x = drive(x * .5, 1.5) + band(noise, 180, 1100) * (.35 + .35 * np.sin(TAU * phase * 2) ** 2)
    away = np.interp(t, (0, .4, 2.5, 8), (0, 1, .9, 0)) ** 1.4
    far = np.clip((t - 2) / 5, 0, 1)
    x = x * (1 - far) + band(x, 60, 480) * far * 1.2
    doors = band(noise, 1500, 7000) * bump(t, .05, .85, .7) * .5
    return room(rng, x * away + doors, 1.5, .18).mean(0)


# --- запись -------------------------------------------------------------------------------------
def save(name, x, level, quality=4):
    """Приводит громкость к level дБА и пишет ogg; пик не выше −1 дБ."""
    x = np.atleast_2d(np.asarray(x, float))
    x = x - x.mean(1, keepdims=True)
    x = x * 10 ** ((level - loudness(x)) / 20)
    top = np.abs(x).max()
    if top > .89:                                       # редкие пики мягко прижимаются
        x = np.where(np.abs(x) > .6, np.sign(x) * (.6 + .29 * np.tanh((np.abs(x) - .6) / .29)), x)
    pcm = (np.clip(x.T, -.98, .98) * 32767).astype("<i2")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", str(x.shape[0]), "-i", "-",
                    "-c:a", "libvorbis", "-q:a", str(quality), "-map_metadata", "-1", str(OUT / (name + ".ogg"))],
                   input=pcm.tobytes(), check=True)
    return x


def make(name):
    fn, level, quality, copies = BUILD[name]
    for k in range(copies):
        np.random.seed(zlib.crc32(name.encode()))
        x = fn(k) if copies > 1 else fn()
        loop = name.startswith("music-") or name in ("plant", "drain", "hum", "rain")
        if not loop:                                    # края одиночных звуков сходятся в ноль
            n = np.shape(x)[-1]
            x = x * np.minimum(1, np.minimum(np.arange(n) / 20, (n - 1 - np.arange(n)) / (SR * .03)))
        save(f"{name}_{k + 1}" if copies > 1 else name, x, level, quality)
    return name


if __name__ == "__main__":
    for item in sys.argv[1:] or BUILD:
        make(item)
        print("ok", item, flush=True)
