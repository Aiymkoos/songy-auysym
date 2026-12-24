"""Шаг 2 из 2: делает из ровной синтезированной речи живые каналы связи.

python tools/voices_fx.py [kk|ru [имена]]    # tools/voice_raw -> assets: ru — voice-*.wav, kk — *.kk.ogg (нужен ffmpeg)

dispatcher — служебное радио: узкая полоса, мягкая перегрузка, шум эфира, треск, «плывущая» высота;
phone      — телефонная линия: ещё уже по полосе, лёгкое эхо трубки, редкие щелчки;
aliya      — голос будто из стены: низкая полоса, густая реверберация, слабый шёпот-двойник;
echo       — то, что повторяет запись на катушке: длинный хвост и расстроенная копия;
narrator   — рассказчик вступления: голос со старой кассеты, почти без обработки.
"""
import subprocess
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


def narrator(x):
    x = drive(band(x, 110, 7200), 1.1)
    return room(x + pink(len(x), .006), .5, .10)


# Кто говорит строки "say-<ключ>" (остальные читает рассказчик): (чей голос, какой канал).
SAID = {"line_radio_first": ("dispatcher", "dispatcher"), "line_phone_name": ("phone", "phone"),
        "line_radio_aliya": ("aliya", "aliya"), "line_manifest_letter": ("aliya", "aliya"), "line_rules_eleven": ("aliya", "aliya"),
        **{f"where_{place}": ("phone", "phone") for place in ("T", "W", "E", "C", "door")},
        "scene_call": ("aliya", "phone"), "reply_bird": ("aliya", "phone"), "reply_echo": ("aliya", "echo"),
        "scene_radio": ("dispatcher", "dispatcher"), "end_breach_3": ("aliya", "echo")}
FX = {"dispatcher": dispatcher, "phone": phone, "aliya": aliya, "echo": echo, "narrator": narrator}


# --- казахская озвучка ----------------------------------------------------------------
def ogg(name, data, level=-18.5):
    """Ровняет громкость речи (дБА) и пишет assets/<name>.ogg."""
    from build_sound import loudness
    wide = np.interp(np.arange(0, len(data), .5), np.arange(len(data)), data)       # 44,1 кГц для измерения
    data = data * 10 ** ((level - loudness(wide)) / 20)
    data = np.where(np.abs(data) > .6, np.sign(data) * (.6 + .3 * np.tanh((np.abs(data) - .6) / .3)), data)
    pcm = (np.clip(data, -.98, .98) * 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "-", "-c:a", "libvorbis",
                    "-q:a", "5", "-map_metadata", "-1", str(OUT / (name + ".ogg"))], input=pcm, check=True)
    return data


def whisper(x):
    """Речь превращается в шёпот: шум с огибающими тех же полос, голосовых связок не слышно."""
    x = np.concatenate([x, np.zeros(int(RATE * .3))])
    out = np.zeros(len(x))
    edges = np.geomspace(320, 8500, 19)
    smooth = np.hanning(int(RATE * .018))
    for low, high in zip(edges[:-1], edges[1:]):
        shape = np.convolve(np.abs(band(x, low, high)), smooth / smooth.sum(), "same")
        out += band(rng.standard_normal(len(x)), low, high) * shape * (low / 900) ** .35
    return room(out, .9, .28)


def reel(phrase):
    """Катушка Алии: помехи и три удара — из исходной записи, фраза после склейки — казахская."""
    import json
    marks = json.loads((OUT / "reel.json").read_text("utf-8"))
    tape = read(OUT / "original-reel.wav")
    start = int(marks["voice"] * RATE)
    n = len(tape) - start
    t = np.arange(n) / RATE
    tape[start:] = .017 * rng.uniform(-1, 1, n) + .018 * np.sin(2 * np.pi * 51 * (t + marks["voice"]))
    phrase = phrase[:n]
    tape[start:start + len(phrase)] += phrase / np.abs(phrase).max() * .62
    tail = int(RATE * .12)
    tape[-tail:] *= np.linspace(1, 0, tail)
    return tape


def kazakh(jobs, only=()):
    def raw(name):
        data = read(RAW / (name + ".kk.wav"))
        loud = np.flatnonzero(np.abs(data) > .02)
        return data[max(0, loud[0] - int(RATE * .02)):loud[-1] + int(RATE * .12)]     # без тишины по краям
    for name, kind in jobs + [(p.name[:-7], SAID.get(p.name[4:-7], ("", "narrator"))[1]) for p in sorted(RAW.glob("say-*.kk.wav"))]:
        if only and name not in only:
            continue
        data = FX[kind](raw(name))
        data = np.concatenate([np.zeros(int(RATE * .25)), data, np.zeros(int(RATE * .35))])
        ogg(name + ".kk", data)
        print(f"{name:26} {kind:10} {len(data) / RATE:5.1f} с")
    if only:
        return
    ogg("original-reel.kk", reel(echo(raw("voice-echo"))), -20)
    ogg("whisper", whisper(raw("whisper")), -26)




def main():
    import json
    story = json.loads((ROOT / "data" / "night.json").read_text("utf-8"))
    jobs = [(s["voice"], s.get("speaker", "dispatcher")) for s in story["steps"] if s.get("voice")]
    jobs.append(("voice-echo", "echo"))
    if sys.argv[1:2] != ["ru"]:
        return kazakh(jobs, sys.argv[2:])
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
