"""Шаг 1 (нейросетевой вариант): сырая речь голосом Piper (ru_RU-irina, MIT/CC0, модель с Hugging Face rhasspy/piper-voices).

python tools/voices_piper.py <папка с ru_RU-irina-medium.onnx>     # запускать Python, где стоит piper-tts
Затем: python tools/voices_fx.py
"""
import json
import sys
import wave
from pathlib import Path

from piper import PiperVoice, SynthesisConfig

ROOT = Path(__file__).resolve().parents[1]
model = Path(sys.argv[1]) / "ru_RU-irina-medium.onnx"
voice = PiperVoice.load(str(model))
raw = ROOT / "tools" / "voice_raw"
raw.mkdir(exist_ok=True)
story = json.load(open(ROOT / "data" / "night.json", encoding="utf-8"))
# length_scale > 1 — медленнее; noise_scale/noise_w — живость интонации
STYLE = {
    "dispatcher": SynthesisConfig(length_scale=1.08, noise_scale=.75, noise_w_scale=.9),
    "phone": SynthesisConfig(length_scale=1.02, noise_scale=.8, noise_w_scale=.9),
    "aliya": SynthesisConfig(length_scale=1.3, noise_scale=.6, noise_w_scale=.6),
    "echo": SynthesisConfig(length_scale=1.45, noise_scale=.6, noise_w_scale=.6),
}


def speak(name, text, kind):
    with wave.open(str(raw / (name + ".wav")), "wb") as w:
        voice.synthesize_wav(text, w, syn_config=STYLE[kind])
    print("ok", name)


for step in story["steps"]:
    if step.get("voice"):
        speak(step["voice"], step["body"], step.get("speaker", "dispatcher"))
speak("voice-echo", story["reelPhrase"], "echo")
