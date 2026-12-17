"""Проверки логики и данных без окна и видеокарты (запуск: python -m pytest).

Сквозное прохождение с рендером — отдельно: python main.py --verify qa.
"""
import json
import math
import sys
from collections import deque
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import i18n  # noqa: E402
from night import (CASES, NIGHT, SET, SITE, START_POS, STEP_INDEX, STORY, Record, ending,  # noqa: E402
                   walkable, zone)
from settings import Settings  # noqa: E402

ACTIONS = {"sound", "loop", "flicker", "lamps_off", "lamps_on", "blackout", "phantom",
           "subtitle", "shake", "fear", "sensor"}


# --- данные сюжета ------------------------------------------------------------------
def test_step_ids_are_unique_and_cases_resolve():
    assert len(STEP_INDEX) == len(NIGHT) == 37
    for case in CASES:
        assert case["gate"] in STEP_INDEX
        assert case["gate_index"] == STEP_INDEX[case["gate"]]
        assert 0 <= case["correct"] < len(case["options"])
        for station, _, _ in case["items"]:
            assert station in SITE["stations"]


def test_steps_reference_existing_stations_cameras_and_voices():
    for step in NIGHT:
        station = step["st"]
        if station.startswith("feed"):
            assert 0 <= int(station[-1]) < len(SITE["cameras"])
        else:
            assert station in SITE["stations"], station
        if "voice" in step:
            assert (ROOT / "assets" / (step["voice"] + ".wav")).exists()
        if "flags" in step:
            assert len(step["flags"]) == len(step["opts"])
        if "replies" in step:
            assert len(step["replies"]) == len(step["opts"])
        if "puzzle" in step:
            assert set(step["puzzle"]) <= set(step["buttons"])
        if "correct" in step and not step.get("reel"):
            assert 0 <= step["correct"] < len(step["opts"])


def test_ten_rules_eleventh_rule_and_three_endings():
    assert len(STORY["rules"]) == 10
    assert sum(1 for step in NIGHT if step.get("eleventh")) == 1
    titles = {key: value[0] for key, value in STORY["endings"].items()}
    assert titles == {"normal": "Қалыпты ауысым", "breach": "Хаттаманы бұзу", "last": "Соңғы ауысым"}


@pytest.mark.parametrize("flags, expected", [
    (["bird", "original", "blank", "testimony"], "last"),
    (["blank", "report", "sealed"], "normal"),
    (["transfer"], "breach"),
    (["witness", "named"], "breach"),
    (["signed", "named"], "breach"),
    (["bird", "original", "blank", "report"], "normal"),
])
def test_endings(flags, expected):
    assert ending(flags) == expected


# --- сохранения -----------------------------------------------------------------------
def test_save_roundtrip(tmp_path):
    record = Record()
    record.advance(0)
    record.flags.append("bird")
    record.events.append("arrival")
    path = tmp_path / "post17.json"
    assert record.save(path)
    loaded = Record.load(path)
    assert loaded and loaded.index == 1 and loaded.flags == ["bird"] and loaded.events == ["arrival"]


@pytest.mark.parametrize("content", ["", "{", "[]", "null", '{"version": 9}', '{"version": 2, "index": 999}'])
def test_broken_saves_are_ignored(tmp_path, content):
    path = tmp_path / "post17.json"
    path.write_text(content, "utf-8")
    assert Record.load(path) is None


def test_save_with_bom_nan_position_and_old_version(tmp_path):
    data = vars(Record()).copy()
    data.pop("events")
    data.update(version=1, pos=[float("nan"), 0, 0, 0])
    path = tmp_path / "post17.json"
    path.write_text("﻿" + json.dumps(data), "utf-8")
    loaded = Record.load(path)
    assert loaded is not None and loaded.pos == START_POS and loaded.events == []


def test_step_id_wins_over_index(tmp_path):
    record = Record()
    record.index = 5
    path = tmp_path / "post17.json"
    record.save(path)
    data = json.loads(path.read_text("utf-8"))
    data["index"] = 4
    path.write_text(json.dumps(data), "utf-8")
    assert Record.load(path).index == 5


def test_unwritable_save_does_not_crash(tmp_path):
    folder = tmp_path / "file-not-folder"
    folder.write_text("x", "utf-8")
    assert Record().save(folder / "post17.json") is False


def test_broken_journal_is_rejected(tmp_path):
    data = vars(Record()).copy()
    data.update(version=2, notes=[[1, 2, 3]])
    path = tmp_path / "post17.json"
    path.write_text(json.dumps(data), "utf-8")
    assert Record.load(path) is None


# --- карта ----------------------------------------------------------------------------
def test_start_is_walkable_and_every_station_is_reachable():
    assert walkable(START_POS[0], START_POS[1]) and zone(START_POS[0], START_POS[1]) == "C"
    grid = {(i, j) for i in range(-44, 47) for j in range(-28, 41) if walkable(i / 2, j / 2)}
    start = min(grid, key=lambda p: math.hypot(p[0] / 2 - START_POS[0], p[1] / 2 - START_POS[1]))
    seen = {start}
    queue = deque([start])
    while queue:
        i, j = queue.popleft()
        for nb in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if nb in grid and nb not in seen and walkable((i + nb[0]) / 4, (j + nb[1]) / 4):
                seen.add(nb)
                queue.append(nb)
    for key, (_, x, y, _, room) in SITE["stations"].items():
        assert any(zone(i / 2, j / 2) == room and math.hypot(x - i / 2, y - j / 2) < 2.55 for i, j in seen), key


def test_level_data_has_lamps_and_emergency_lights():
    assert len(SET["lamps"]) >= 15 and len(SET["emergency"]) == 8
    zones = {"C"} | {room[0] for room in SITE["rooms"]}
    assert all(lamp[6] in zones for lamp in SET["lamps"])


# --- языки ----------------------------------------------------------------------------
def test_kazakh_overlay_matches_story_structure():
    data = json.loads((ROOT / "data/lang/kk.json").read_text("utf-8"))
    assert set(data["steps"]) == {step["id"] for step in NIGHT} and len(data["rules"]) == 10
    assert len(data["chapters"]) == len(data["chapter_summaries"]) == len(STORY["chapters"])
    for step in STORY["steps"]:
        text = data["steps"][step["id"]]
        for key in i18n.STEP_TEXT_KEYS:
            if key in text:
                assert key in step
                if isinstance(step[key], list):
                    assert len(step[key]) == len(text[key])
        if "puzzle" in text:
            assert set(text["puzzle"]) <= set(text["buttons"])
    assert set(data["cases"]) == {case["id"] for case in CASES}


def test_language_switch_roundtrip():
    russian = NIGHT[0]["title"], STORY["rules"][0], SITE["stations"]["exit"][0]
    assert i18n.set_language("kk") == "kk"
    assert NIGHT[0]["title"] != russian[0] and STORY["endings"]["last"][0] == "Соңғы ауысым"
    assert i18n.tr("start") != "Начать смену"
    i18n.set_language("ru")
    assert (NIGHT[0]["title"], STORY["rules"][0], SITE["stations"]["exit"][0]) == russian


def test_ui_strings_exist_in_both_languages():
    ui = json.loads((ROOT / "data/lang/ui.json").read_text("utf-8"))
    plain = lambda table: {k for k in table if not k.startswith("sign:")}  # noqa: E731
    assert plain(ui["ru"]) == plain(ui["kk"])


# --- события ---------------------------------------------------------------------------
def test_scripted_events_are_valid():
    script = json.loads((ROOT / "data/events.json").read_text("utf-8"))
    sounds = {path.stem for path in (ROOT / "assets").glob("*.wav")}
    ids = set()
    for event in script["events"]:
        assert event["id"] not in ids
        ids.add(event["id"])
        first, last = event["steps"]
        assert 0 <= first <= last < len(NIGHT)
        times = [action.get("t", 0) for action in event["actions"]]
        assert times == sorted(times), event["id"]
        for action in event["actions"]:
            assert action["do"] in ACTIONS
            if action["do"] in ("sound", "loop"):
                assert action["name"] in sounds, action["name"]
            if action["do"] == "subtitle":
                assert set(action["text"]) == {"ru", "kk"}
    for phase in script["phases"]:
        assert 0 <= phase["steps"][0] <= phase["steps"][1] < len(NIGHT)


# --- настройки -------------------------------------------------------------------------
def test_settings_are_sanitised(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"language": "xx", "volume": 7, "fov": 500, "fullscreen": "yes", "revision": 3}), "utf-8")
    settings = Settings.load(path)
    assert settings.language == "kk" and settings.volume == 1.0 and settings.fov == 100
    assert settings.fullscreen is False
    settings.save(path)
    assert Settings.load(path).fov == 100


def test_old_settings_get_new_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"volume": 1.0, "sensitivity": 0.13, "smooth_mouse": True}), "utf-8")
    settings = Settings.load(path)
    assert settings.volume == Settings().volume and settings.sensitivity == Settings().sensitivity
    assert settings.smooth_mouse is False


def test_last_hour_step_and_props():
    from night import PROPS
    step = NIGHT[STEP_INDEX["last-hour"]]
    assert step["watch"]["duration"] > 0 and step["st"] == "monitor"
    models = {p.name for p in (ROOT / "assets/models").iterdir() if p.is_dir()}
    for prop in PROPS:
        assert prop["model"] in models, prop["model"]


def test_closeup_steps_use_known_tasks_with_both_languages():
    import inspect

    import closeup
    from closeup_tasks import TASKS
    used = [step for step in NIGHT if "closeup" in step]
    assert len(used) >= 10
    for step in used:
        spec = dict(step["closeup"])
        kind = spec.pop("kind")
        assert kind in TASKS, step["id"]
        accepted = inspect.signature(TASKS[kind].__init__).parameters
        assert all(name in accepted for name in spec), (step["id"], spec)
        if kind in ("panel", "splice"):
            assert sorted(step["buttons"]) == sorted(step["puzzle"])
    for key, (kk, ru) in closeup.TEXT.items():
        assert kk and ru and kk.count("{") == ru.count("{"), key
