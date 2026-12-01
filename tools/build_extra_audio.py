"""Дополнительные звуки версии 2.0: синтез без внешних сэмплов.

Запуск: python tools/build_extra_audio.py
Скрипт создаёт только новые файлы и не трогает голосовые записи
(tools/build_audio.py при повторном запуске повторно фильтрует голос,
поэтому новые звуки вынесены сюда).
"""
import array
import math
import random
import wave
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "assets"
RATE = 22050
rng = random.Random(2026)


def write(name, seconds, fn, fade_in=90, fade_out=60):
    """Синтезирует моно-WAV 16 бит: fn(t, белый_шум, розовый_шум) -> [-1..1]."""
    samples = array.array("h")
    low = 0.0
    lower = 0.0
    for n in range(int(RATE * seconds)):
        t = n / RATE
        noise = rng.uniform(-1, 1)
        low = 0.94 * low + 0.06 * noise
        lower = 0.995 * lower + 0.005 * noise
        value = fn(t, noise, low, lower)
        edge = min(1.0, t * fade_in, (seconds - t) * fade_out)
        samples.append(int(32767 * max(-0.96, min(0.96, value)) * edge))
    with wave.open(str(OUT / (name + ".wav")), "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        f.writeframes(samples.tobytes())


def sin(hz, t):
    return math.sin(2 * math.pi * hz * t)


def env(t, start, attack, decay):
    """Огибающая удара: резкая атака и экспоненциальный спад."""
    if t < start:
        return 0.0
    u = t - start
    return min(1.0, u / attack) * math.exp(-decay * u)


# Тяжёлая стальная дверь: глухой удар, дребезг и долгий металлический хвост.
write("slam", 1.6, lambda t, n, l, ll:
      1.6 * ll * env(t, 0.0, 0.002, 7) + 0.55 * sin(52, t) * env(t, 0, 0.003, 6)
      + 0.32 * n * env(t, 0, 0.001, 30)
      + 0.12 * (sin(311, t) + sin(467, t) + sin(733, t)) * env(t, 0.01, 0.01, 3.2))

# Оптический датчик С-2: три коротких сигнала.
write("beep", 1.3, lambda t, n, l, ll:
      0.32 * (1 if (t % 0.36) < 0.16 else 0) * (1 if t < 1.05 else 0)
      * (sin(1760, t) + 0.35 * sin(3520, t)) * (1 - 0.3 * (t % 0.36) / 0.16))

# Внутренний телефон: две трели 425/475 Гц с модуляцией 25 Гц, затем пауза.
def ring(t, n, l, ll):
    phase = t % 3.0
    on = phase < 0.4 or 0.6 < phase < 1.0
    return 0.24 * on * (sin(425, t) + sin(475, t)) * (0.6 + 0.4 * (sin(25, t) > 0))
write("ring", 3.0, ring)

# Сердцебиение для моментов страха (зацикливается).
write("heart", 1.6, lambda t, n, l, ll:
      1.2 * ll * (env(t, 0.05, 0.01, 18) + 0.7 * env(t, 0.33, 0.01, 20))
      + 0.4 * sin(48, t) * (env(t, 0.05, 0.01, 16) + 0.7 * env(t, 0.33, 0.01, 18)),
      fade_in=400, fade_out=400)

# Тяжёлое дыхание: вдох и выдох фильтрованным шумом.
def breath(t, n, l, ll):
    cycle = t % 2.4
    inhale = math.sin(math.pi * min(1, cycle / 0.9)) if cycle < 0.9 else 0
    exhale = math.sin(math.pi * min(1, (cycle - 1.05) / 1.1)) if 1.05 < cycle < 2.15 else 0
    return 0.42 * l * inhale ** 1.5 + 0.55 * l * exhale ** 1.3 + 0.05 * n * exhale
write("breath", 4.8, breath)

# Треск и гул люминесцентной лампы при мерцании.
def buzz(t, n, l, ll):
    crackle = 0.5 * n if rng.random() < 0.004 else 0
    return (0.16 * sin(100, t) + 0.09 * sin(200, t) + 0.05 * sin(300, t)) * (0.5 + 0.5 * abs(sin(7, t))) + crackle
write("buzz", 1.4, buzz)

# Резкий «удар» для появления фигуры: низкий удар и диссонансный кластер.
write("stinger", 2.6, lambda t, n, l, ll:
      1.3 * ll * env(t, 0, 0.004, 3) + 0.45 * sin(41, t) * env(t, 0, 0.01, 1.6)
      + 0.09 * (sin(622, t) + sin(659, t) + sin(698, t) + sin(1244, t)) * env(t, 0.02, 0.05, 1.4)
      + 0.2 * n * env(t, 0, 0.002, 12))

# Автобус, который привёз охранницу и уезжает (фаза прибытия).
def engine(t, n, l, ll):
    away = max(0.0, 1 - t / 7.5)
    rpm = 31 + 9 * min(1, t / 2.5)
    return away * (0.32 * sin(rpm, t) + 0.18 * sin(rpm * 2, t) + 0.9 * ll + 0.12 * l * (0.5 + 0.5 * sin(rpm / 2, t)))
write("engine", 7.5, engine)

# Дождь и ветер за наружной дверью.
write("rain", 6.0, lambda t, n, l, ll:
      0.25 * l + 0.06 * n * (rng.random() < 0.6) + 0.5 * ll * (0.6 + 0.4 * sin(0.33, t)),
      fade_in=600, fade_out=600)

# Скрип дверцы шкафа.
def creak(t, n, l, ll):
    f = 180 + 120 * math.sin(2 * math.pi * 1.3 * t) + 40 * l
    stick = 1 if (t * 37) % 1 < 0.6 else 0.3
    return 0.28 * math.sin(2 * math.pi * f * t + 3 * l) * stick * min(1, t * 8) * math.exp(-1.2 * t)
write("creak", 1.1, creak)

# Шёпот в рации: шум с «слоговой» огибающей и полосовой окраской.
def whisper(t, n, l, ll):
    syllable = max(0.0, math.sin(2 * math.pi * 3.7 * t)) ** 2 * (0.6 + 0.4 * math.sin(2 * math.pi * 0.9 * t))
    return 0.55 * (n - l) * syllable * (1 if t < 2.3 else 0) + 0.04 * n
write("whisper", 2.6, whisper)

# Шаг по металлической решётке в подвале.
write("step-metal", 0.42, lambda t, n, l, ll:
      (0.7 * l + 0.2 * sin(90 - 60 * t, t)) * math.exp(-14 * t)
      + 0.14 * (sin(1290, t) + sin(1830, t)) * math.exp(-9 * t), fade_in=900)

# Глухой низкий гул аварийного режима (зацикливается).
write("hum", 4.0, lambda t, n, l, ll:
      0.18 * sin(55, t) + 0.1 * sin(110.4, t) * (0.7 + 0.3 * sin(0.5, t)) + 0.25 * ll,
      fade_in=300, fade_out=300)

print("extra sounds written to", OUT)
