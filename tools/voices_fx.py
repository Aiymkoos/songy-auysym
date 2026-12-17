"""Шаг 2 из 2: делает из ровной синтезированной речи живые каналы связи.

python tools/voices_fx.py            # tools/voice_raw/*.wav -> assets/voice-*.wav

dispatcher — служебное радио: узкая полоса, мягкая перегрузка, шум эфира, треск, «плывущая» высота;
phone      — телефонная линия: ещё уже по полосе, лёгкое эхо трубки, редкие щелчки;
aliya      — голос будто из стены: низкая полоса, густая реверберация, слабый шёпот-двойник;
echo       — то, что повторяет запись на катушке: длинный хвост и расстроенная копия.
"""
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "tools" / "voice_raw"
OUT = ROOT / "assets"
RATE = 22050
rng = np.random.default_rng(1994)


def read(path):
    with wave.open(str(path)) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
        if w.getnchannels() > 1:
            data = data.reshape(-1, w.getnchannels()).mean(1)
        rate = w.getframerate()
    if rate != RATE:
        x = np.arange(0, len(data), rate / RATE)
        data = np.interp(x, np.arange(len(data)), data)
    return data


def write(path, data):
    data = data / max(.0001, np.abs(data).max()) * .88
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((data * 32767).astype(np.int16).tobytes())


def band(x, low, high):
    spectrum = np.fft.rfft(x)
    freq = np.fft.rfftfreq(len(x), 1 / RATE)
    gain = np.ones_like(freq)
    gain[freq < low] = (freq[freq < low] / low) ** 2
    cut = freq > high
    gain[cut] = (high / freq[cut]) ** 4
    return np.fft.irfft(spectrum * gain, len(x))


def pink(n, level):
    spectrum = np.fft.rfft(rng.standard_normal(n))
    freq = np.maximum(1, np.fft.rfftfreq(n, 1 / RATE))
    noise = np.fft.irfft(spectrum / np.sqrt(freq), n)
    return noise / np.abs(noise).max() * level


def wobble(x, depth, hz):
    """Плавающая скорость, как у плохого канала: речь чуть «дышит»."""
    t = np.arange(len(x)) / RATE
    pos = np.arange(len(x)) + depth * RATE * np.sin(2 * np.pi * hz * t) / (2 * np.pi * hz)
    return np.interp(pos, np.arange(len(x)), x)


def room(x, seconds, wet, damp=4.0):
    n = int(RATE * seconds)
    t = np.arange(n) / RATE
    impulse = rng.standard_normal(n) * np.exp(-t * damp / seconds * 1.5)
    impulse[0] = 0
    size = 1 << int(np.ceil(np.log2(len(x) + n)))
    kernel = impulse / np.abs(impulse).sum() * 9
    tail = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(kernel, size), size)[:len(x)]
    return x * (1 - wet) + tail * wet


def crackle(n, rate, level):
    out = np.zeros(n)
    for i in rng.integers(0, n, int(n / RATE * rate)):
        size = int(rng.integers(8, 60))
        out[i:i + size] += rng.standard_normal(min(size, n - i)) * level * rng.random()
    return out


def drive(x, amount):
    return np.tanh(x * amount) / np.tanh(amount)


def dispatcher(x):
    x = drive(band(x, 220, 4800), 1.25)
    n = len(x)
    x = x + pink(n, .018) + crackle(n, 2, .03)
    return room(x, .18, .12)


def phone(x):
    x = drive(band(x, 300, 3600), 1.4)
    n = len(x)
    hum = .014 * np.sin(2 * np.pi * 50 * np.arange(n) / RATE)
    x = x + pink(n, .015) + hum + crackle(n, 1, .05)
    delay = int(RATE * .045)
    x[delay:] += .16 * x[:-delay]
    return x


def aliya(x):
    body = band(x, 140, 3600)
    whisper = band(np.roll(x, int(RATE * .09)) * rng.standard_normal(len(x)), 1800, 5200) * 1.6
    x = body * .9 + whisper * .3
    x = room(x, 1.5, .5, damp=3.0)
    return drive(x, 1.2) + pink(len(x), .012)


def echo(x):
    low = np.interp(np.arange(0, len(x), 1.12), np.arange(len(x)), x)       # копия ниже и медленнее
    mix = np.zeros(len(low) + int(RATE * .4))
    mix[:len(x)] += x * .7
    mix[int(RATE * .4):int(RATE * .4) + len(low)] += low * .55
    mix = band(mix, 200, 3000)
    return room(mix, 1.8, .55, damp=2.6) + pink(len(mix), .015)


FX = {"dispatcher": dispatcher, "phone": phone, "aliya": aliya, "echo": echo}


def main():
    import json
    story = json.loads((ROOT / "data" / "night.json").read_text("utf-8"))
    jobs = [(s["voice"], s.get("speaker", "dispatcher")) for s in story["steps"] if s.get("voice")]
    jobs.append(("voice-echo", "echo"))
    for name, kind in jobs:
        source = RAW / (name + ".wav")
        if not source.exists():
            print("нет сырой записи:", name)
            continue
        data = FX[kind](read(source))
        data = np.concatenate([np.zeros(int(RATE * .25)), data, np.zeros(int(RATE * .35))])
        write(OUT / (name + ".wav"), data)
        print(f"{name:12} {kind:10} {len(data) / RATE:5.1f} с")


if __name__ == "__main__":
    sys.exit(main())
