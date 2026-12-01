"""Локализация: қазақ тілі / русский язык.

Базовые данные сюжета (data/night.json, data/cases.json, data/site.json)
написаны на русском. Казахский перевод лежит в data/lang/kk.json и содержит
только текстовые поля — логика (флаги, правильные ответы, координаты)
остаётся в одном месте.

При смене языка тексты подставляются прямо в загруженные словари STORY,
NIGHT, CASES и SITE, поэтому остальной код читает их как обычно.
Строки интерфейса хранятся в data/lang/ui.json и запрашиваются через tr().
"""
import copy
import json

from night import CASES, NIGHT, ROOT, SITE, STORY

LANGUAGE_NAMES = {"kk": "Қазақша", "ru": "Русский"}
STEP_TEXT_KEYS = ("title", "obj", "body", "opts", "hint", "replies", "variants", "buttons", "puzzle")
CASE_TEXT_KEYS = ("title", "intro", "question", "options", "hint")

# Нетронутая русская версия, чтобы можно было вернуться к ней после перевода.
_BASE_STORY = copy.deepcopy(STORY)
_BASE_CASES = copy.deepcopy(CASES)
_BASE_SITE = copy.deepcopy(SITE)


def _read(name):
    path = ROOT / "data" / "lang" / name
    try:
        return json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return None


_UI = _read("ui.json") or {"ru": {}, "kk": {}}
_OVERLAYS = {"kk": _read("kk.json")}

current = "ru"


def available():
    """Языки, для которых есть все данные."""
    return [code for code in ("kk", "ru") if code == "ru" or _OVERLAYS.get(code)]


def tr(key, **values):
    """Строка интерфейса на текущем языке (с запасным вариантом на русском)."""
    text = _UI.get(current, {}).get(key)
    if text is None:
        text = _UI.get("ru", {}).get(key, key)
    return text.format(**values) if values else text


def _restore_base():
    """Возвращает все тексты к русскому оригиналу (на месте, без замены объектов)."""
    STORY["rules"][:] = copy.deepcopy(_BASE_STORY["rules"])
    STORY["reelPhrase"] = _BASE_STORY["reelPhrase"]
    for chapter, base in zip(STORY["chapters"], _BASE_STORY["chapters"]):
        chapter[2:] = base[2:]
    for key, base in _BASE_STORY["endings"].items():
        STORY["endings"][key][:] = base
    for step, base in zip(NIGHT, _BASE_STORY["steps"]):
        for key in STEP_TEXT_KEYS:
            if key in base:
                step[key] = copy.deepcopy(base[key])
    for case, base in zip(CASES, _BASE_CASES):
        for key in CASE_TEXT_KEYS:
            case[key] = copy.deepcopy(base[key])
        case["items"] = copy.deepcopy(base["items"])
    for room, base in zip(SITE["rooms"], _BASE_SITE["rooms"]):
        room[1] = base[1]
    for key, base in _BASE_SITE["stations"].items():
        SITE["stations"][key][0] = base[0]
    for camera, base in zip(SITE["cameras"], _BASE_SITE["cameras"]):
        camera[1] = base[1]


def _apply_overlay(data):
    """Подставляет перевод поверх оригинала. Отсутствующие поля остаются русскими."""
    if data.get("rules") and len(data["rules"]) == len(STORY["rules"]):
        STORY["rules"][:] = data["rules"]
    STORY["reelPhrase"] = data.get("reelPhrase", STORY["reelPhrase"])
    for chapter, name in zip(STORY["chapters"], data.get("chapters", [])):
        chapter[2] = name
    for chapter, summary in zip(STORY["chapters"], data.get("chapter_summaries", [])):
        if len(chapter) > 3:
            chapter[3] = summary
    for key, value in data.get("endings", {}).items():
        if key in STORY["endings"] and len(value) == 3:
            STORY["endings"][key][:] = value
    steps = data.get("steps", {})
    for step in NIGHT:
        # Перевод шагов хранится по id шага (а не по порядку).
        text = steps.get(step["id"]) if isinstance(steps, dict) else None
        if not text:
            continue
        for key in STEP_TEXT_KEYS:
            if key in step and key in text:
                step[key] = copy.deepcopy(text[key])
    for case in CASES:
        text = data.get("cases", {}).get(case["id"])
        if not text:
            continue
        for key in CASE_TEXT_KEYS:
            if key in text:
                case[key] = copy.deepcopy(text[key])
        for item in case["items"]:
            translated = text.get("items", {}).get(item[0])
            if translated:
                item[1], item[2] = translated
    for room in SITE["rooms"]:
        room[1] = data.get("rooms", {}).get(room[0], room[1])
    for key, station in SITE["stations"].items():
        station[0] = data.get("stations", {}).get(key, station[0])
    for camera, name in zip(SITE["cameras"], data.get("cameras", [])):
        camera[1] = name


def set_language(code):
    """Переключает язык всей игры. Возвращает фактически выбранный код."""
    global current
    if code not in available():
        code = "ru"
    _restore_base()
    if code != "ru":
        _apply_overlay(_OVERLAYS[code])
    current = code
    return code


def sign(text):
    """Надпись на стене на текущем языке (ключи вида "sign:ВЫХОД" в ui.json)."""
    return _UI.get(current, {}).get("sign:" + text, text)


def corridor_name():
    overlay = _OVERLAYS.get(current) if current != "ru" else None
    return (overlay or {}).get("corridor") or tr("corridor")
