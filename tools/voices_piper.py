"""Шаг 1 из 2: сырая речь нейросетевым голосом Piper → tools/voice_raw.

python tools/voices_piper.py <папка с моделями> [kk|ru [имена]]     # запускать Python, где стоит piper-tts
Затем: python tools/voices_fx.py [kk|ru]

Модели с Hugging Face, rhasspy/piper-voices:
* kk — kk_KZ-issai-high (данные ISSAI KazakhTTS, CC BY 4.0: автора нужно указывать);
* ru — ru_RU-irina-medium.
"""
import json
import re
import sys
import wave
from pathlib import Path

from piper import PiperVoice, SynthesisConfig

sys.path.insert(0, str(Path(__file__).resolve().parent))
from voices_fx import SAID  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "tools" / "voice_raw"
MODEL = {"kk": "kk_KZ-issai-high.onnx", "ru": "ru_RU-irina-medium.onnx"}
# Чей голос (номер в казахской модели), темп (больше 1 — медленнее), живость интонации.
STYLE = {
    "dispatcher": (5, 1.10, .60, .75),
    "phone": (2, 1.08, .65, .80),
    "aliya": (3, 1.28, .55, .60),
    "echo": (3, 1.25, .50, .60),
    "narrator": (1, 1.05, .50, .70),
}
# Числа для диктора словами: модель читает цифры неровно. Ключ — строка из data/lang/ui.json.
SPOKEN = {
    "intro_place": "Жиырма үш сағат қырық минут. Он жетінші нысан. Алғашқы түнгі ауысым.",
    "intro_short_place": "Нөл сағат отыз алты минут. Сіз — он жетінші посттың түнгі күзетшісісіз.",
    "line_seal_first": "Бэ қырық бір. Артында тырнап салынған қисық құс.",
    "line_meter_first": "Жиырма үш сағат қырық сегіз минут. Қалам түзу сызық жүргізіп тұр.",
    "line_sensor_zero": "Санауышта төрт нөл. Қоймаға ешкім кірмеген.",
    "line_seal_swap": "Енді бэ он төрт. Сым бүтін, ал нөмір басқа.",
    "line_manifest_source": "Бэ он төрт пломбасын дыбыс жазу үшін Алия алған.",
    "line_feed_switchroom": "Реле жанып тұр, бірақ қырық сегізінші минут қатып қалған.",
    "line_feed_last_minute": "Бес сағат елу тоғыз минут. Тіркелмеген бір минут қалды.",
}
INTRO = ("intro_place", "intro_aliya", "intro_figure", "intro_name", "intro_short_place", "intro_short_aliya",
         "intro_short_pocket", "intro_short_bird", "intro_short_figure")
SCENES = ("scene_call", "scene_radio", "scene_archive", "end_last_1", "end_last_2", "end_last_3",
          "end_normal_1", "end_normal_2", "end_breach_1", "end_breach_2", "end_breach_3")
# Шёпот в рации собирается из этой фразы: слов почти не разобрать, но слышно, что это речь.
WHISPER = "Атың кім? Атыңды айтшы. Атыңды айт."


def lines(language):
    """(имя файла, текст, чей голос) для всех реплик игры."""
    story = json.loads((ROOT / "data" / "night.json").read_text("utf-8"))
    local = json.loads((ROOT / "data" / "lang" / "kk.json").read_text("utf-8")) if language == "kk" else {}
    for step in story["steps"]:
        if step.get("voice"):
            text = local["steps"][step["id"]]["body"] if local else step["body"]
            yield step["voice"], text, step.get("speaker", "dispatcher")
    yield "voice-echo", (local or story)["reelPhrase"], "echo"
    if language == "kk":
        texts = json.loads((ROOT / "data" / "lang" / "ui.json").read_text("utf-8"))["kk"]
        for key in INTRO + SCENES + tuple(key for key in texts if key.startswith(("line_", "where_"))):
            yield "say-" + key, SPOKEN.get(key, texts[key]), SAID.get(key, ("narrator",))[0]
        for key, reply in zip(("reply_bird", "reply_echo"), local["steps"]["phone-bird"]["replies"]):
            yield "say-" + key, re.search("«(.+?)»", reply)[1], SAID[key][0]      # только слова из кавычек
        yield "whisper", WHISPER, "aliya"


def main():
    language = sys.argv[2] if len(sys.argv) > 2 else "kk"
    voice = PiperVoice.load(str(Path(sys.argv[1]) / MODEL[language]))
    RAW.mkdir(exist_ok=True)
    only = sys.argv[3:]                 # можно записать только выбранные реплики
    for name, text, kind in lines(language):
        if only and name not in only:
            continue
        speaker, slow, noise, rhythm = STYLE[kind]
        config = SynthesisConfig(speaker_id=speaker if language == "kk" else None, length_scale=slow,
                                 noise_scale=noise, noise_w_scale=rhythm)
        with wave.open(str(RAW / (name + (".kk" if language == "kk" else "") + ".wav")), "wb") as w:
            voice.synthesize_wav(text, w, syn_config=config)
        print("ok", name, flush=True)


if __name__ == "__main__":
    main()
