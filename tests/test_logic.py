"""Проверки логики и данных без окна и видеокарты (запуск: python -m pytest).

Сквозное прохождение с рендером — отдельно: python main.py --verify qa.
"""
import json
import math
import re
import sys
from collections import deque
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import i18n  # noqa: E402
from audio import MUSIC, SPATIAL, VARIANT, sound_files  # noqa: E402
from night import (CASES, NIGHT, SET, SHORT_ROUTE, SITE, START_POS, STEP_INDEX, STORY, Record, ending,  # noqa: E402
                   nearest_walkable, walkable, zone)
from i18n import tr  # noqa: E402
from keycaps import ROLE, TOKEN  # noqa: E402
from settings import Settings  # noqa: E402
from story_flow import StoryFlow  # noqa: E402

SOUNDS = sound_files()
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
            assert step["voice"] in SOUNDS and step["voice"] + ".kk" in SOUNDS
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


# --- короткая версия --------------------------------------------------------------------
@pytest.mark.parametrize("choices, expected", [
    ({"phone-bird": 0, "radio-handover": 0, "log-final": 1}, "last"),
    ({"phone-bird": 1, "radio-handover": 0, "log-final": 0}, "normal"),
    ({"radio-handover": 1}, "breach"),
])
def test_short_version_reaches_every_ending(choices, expected):
    record, seen = Record.short(), []
    while not record.finished:
        assert record.case is None
        seen.append(record.step["id"])
        record.narration(record.step)
        record.advance(choices.get(record.step["id"], 0))
    assert seen == [NIGHT[i]["id"] for i in SHORT_ROUTE] and seen[-1] == NIGHT[-1]["id"]
    assert ending(record.flags) == expected


def test_short_version_knows_only_its_own_steps():
    record = Record.short()
    assert record.past() == [] and not record.passed("rules")
    record.advance()
    assert [step["id"] for step in record.past()] == ["feed-ghost-warehouse"] and not record.passed("rules-eleven")
    assert "route" not in vars(Record())            # формат сохранения полной смены прежний


# --- вступление и подсказки ----------------------------------------------------------------
def test_intro_lines_are_short_and_exist_in_both_languages():
    from intro import SHOTS
    texts = json.loads((ROOT / "data/lang/ui.json").read_text("utf-8"))
    for shots in SHOTS.values():
        for shot in shots:
            for language in ("ru", "kk"):
                assert (shot.seconds if shot.line is None else 0 < len(texts[language][shot.line].split()) <= 10), shot.line
                assert not shot.speaker or texts[language]["speaker_" + shot.speaker]
            assert not shot.picture or (ROOT / "assets" / (shot.picture + ".png")).exists()
            for x, y, _ in (shot.start, shot.end):
                assert walkable(x, y) or y > 40, (shot.line, x, y)        # y > 40 — двор, он стоит отдельно


def test_intro_starts_the_shift_exactly_once():
    from intro import SHOTS, Intro
    calls = []
    node = SimpleNamespace(setPos=lambda *a: None, lookAt=lambda *a: None)
    ui = SimpleNamespace(intro=lambda *a: None, curtain=lambda dark: None)
    app = SimpleNamespace(mode="", ui=ui, camera=node, audio=SimpleNamespace(play=lambda *a: None, voice=lambda *a: 0.0, stop_voice=lambda: None))
    app.page = lambda mode: setattr(app, "mode", mode)
    intro = Intro(app)
    intro.start("short", lambda: calls.append(1))
    seen = {0}
    for _ in range(2000):
        if calls:
            break
        intro.update(.05)
        seen.add(intro.index)
    intro.skip()
    assert calls == [1] and seen == set(range(len(SHOTS["short"])))


def test_rules_fit_on_one_sheet():
    kazakh = json.loads((ROOT / "data/lang/kk.json").read_text("utf-8"))["rules"]
    russian = json.loads((ROOT / "data/night.json").read_text("utf-8"))["rules"]
    assert all(len(line) <= 60 for line in kazakh + russian)
    assert (ROOT / "assets/rules.png").exists()


def test_key_hint_names_the_key_that_is_needed_now():
    from watch import ROUTE, LastHour
    app = SimpleNamespace(site=SimpleNamespace(door_closed=False))
    hour = LastHour(app)
    assert hour.key_hint() == ""
    hour.active, hour.node = True, ROUTE.index("W")
    assert hour.key_hint() == ""
    app.site.door_closed = True
    assert "Q" in hour.key_hint()                       # она далеко, а дверь тратит резерв
    hour.node = ROUTE.index("door")
    assert hour.key_hint() == ""                        # дверь уже закрыта — ждать
    app.site.door_closed = False
    assert "Q" in hour.key_hint()
    hour.node, hour.prompt = 0, 1.0
    assert "Z" in hour.key_hint() and "X" in hour.key_hint()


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
    sounds = {VARIANT.sub("", name) for name in SOUNDS}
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


# --- интерфейс -----------------------------------------------------------------------------
def test_caption_plate_returns_after_an_empty_line():
    from panda3d.core import TextNode
    from interface import PLATE, PLATE_MARGIN, Display
    node = TextNode("caption")
    node.setCardAsMargin(*PLATE_MARGIN)
    node.setCardColor(*PLATE)
    for value, plate in (("[ E ]", True), ("", False), ("[ Q ]", True)):
        Display.put(node, value)
        assert node.hasCard() is plate


# --- звук ----------------------------------------------------------------------------------
def test_every_sound_in_code_exists():
    known = {VARIANT.sub("", name.split(".")[0]) for name in SOUNDS}
    call = re.compile(r"""audio\.(?:play|play_at|loop|local)\(\s*"([\w-]+)\"""")
    used = {name for path in ROOT.glob("*.py") for name in call.findall(path.read_text("utf-8"))}
    assert len(used) > 12 and not used - known
    assert set(MUSIC) <= known and set(SPATIAL) <= known
    assert {"end-" + key for key in STORY["endings"]} <= set(MUSIC)


def test_new_recordings_win_and_variants_replace_the_single_file():
    assert SOUNDS["contact"].suffix == ".ogg"
    assert "step" not in SOUNDS and len([n for n in SOUNDS if VARIANT.sub("", n) == "step"]) == 5


def test_positional_sounds_are_mono():
    """Стерео OpenAL в пространстве не размещает: такой звук был бы слышен отовсюду одинаково."""
    for name, path in SOUNDS.items():
        if path.suffix == ".ogg" and VARIANT.sub("", name) in SPATIAL:
            head = path.read_bytes()[:64]
            assert head[head.index(b"\x01vorbis") + 11] == 1, name


def test_intro_lines_have_kazakh_voice():
    from intro import SHOTS
    for shot in (shot for shots in SHOTS.values() for shot in shots if shot.line):
        assert "say-" + shot.line + ".kk" in SOUNDS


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


# --- погоня, «Последний час» и задания крупным планом: ошибки, которые уже случались -----------
class FakeApp:
    """Игра без окна: ровно то, что трогают Hunt и LastHour."""

    def __init__(self, step, x=0.0, y=0.0):
        nothing = lambda *args, **kw: None  # noqa: E731
        self.x, self.y, self.mode, self.elapsed, self.caption_until = x, y, "walk", 0.0, 99.0
        self.heading, self.story_dialog = 0.0, lambda: setattr(self, "mode", "dialog")
        self.record = SimpleNamespace(step=NIGHT[STEP_INDEX[step]], index=STEP_INDEX[step], case=None, route=None)
        self.audio = SimpleNamespace(play=nothing, play_at=nothing, loop=nothing, stop_loop=nothing, voice=lambda *a: 1.0)
        self.closeup = SimpleNamespace(available=False, message=nothing, abort=lambda: setattr(self, "mode", "walk"))
        figure = SimpleNamespace(setPos=nothing, lookAt=nothing, hide=nothing, show=nothing)
        lights = SimpleNamespace(restore=nothing, flicker=nothing, dark=False, clock=0.0, pending_off=[],
                                 lamps=[(x, 0) for x in range(-20, 24, 6)], select=lambda room: range(8))
        lights.blackout = lambda seconds: setattr(lights, "dark", True)
        lights.end_blackout = lambda: setattr(lights, "dark", False)
        self.site = SimpleNamespace(visitor=figure, lights=lights, set_door=nothing, door_closed=False, ghost_id=None, pose=nothing)
        self.tell = self.scare = self.subtitle = self.ask = self.advance = nothing

    def caught(self, message):
        self.mode = "caught"

    def survive(self, escaped):
        self.mode = "survive"


def basement_points():
    return [(i / 2, j / 2) for i in range(31, 46) for j in range(5, 34)
            if walkable(i / 2, j / 2) and zone(i / 2, j / 2) == "T"]


def test_hunter_appears_inside_the_basement_and_not_next_to_the_player():
    from threat import Hunt
    for x, y in basement_points():
        hunt = Hunt(FakeApp("locker-hide", x, y))
        hunt.check_start()
        assert zone(*hunt.pos) == "T" and walkable(*hunt.pos), hunt.pos
        assert math.hypot(hunt.pos[0] - x, hunt.pos[1] - y) > 2.0, (x, y)


@pytest.mark.parametrize("spot", [(20.7, 12.6), (21.0, 13.0), (19.0, 4.0), (17.0, 8.0), (21.0, 16.0)])
def test_hunter_reaches_a_player_who_stands_still(spot):
    from threat import Hunt
    assert walkable(*spot)
    app = FakeApp("locker-hide", *spot)
    hunt = Hunt(app)
    hunt.check_start()
    for _ in range(600):
        if app.mode != "walk":
            break
        hunt.update(.05)
    assert app.mode == "caught", hunt.pos


def test_hunter_walks_to_the_locker_and_leaves():
    from threat import FROM_LOCKER, TO_LOCKER, Hunt
    app = FakeApp("locker-hide", 20.7, 12.6)
    hunt = Hunt(app)
    hunt.check_start()
    for route in (TO_LOCKER, FROM_LOCKER):
        hunt.route, hunt.waypoint = list(route), None
        assert any(hunt.follow_route(.05, .05) for _ in range(400)), hunt.pos


def test_light_returns_after_the_last_hour_even_with_empty_reserve():
    from watch import LastHour
    app = FakeApp("last-hour")
    hour = LastHour(app)
    hour.start()
    hour.power, hour.prompt = .001, 1e9
    hour.update(.05)
    assert hour.dark and app.site.lights.dark
    hour.stop()
    assert not app.site.lights.dark and not hour.dark
    assert hour.prompt is None and app.caption_until == 0


def test_closeup_state_is_ready_before_the_scene_is_built():
    """Сцена склейки спрашивает cu.held ещё во время сборки: после загрузки сохранения игра падала."""
    from closeup import Closeup
    app = SimpleNamespace(site=SimpleNamespace(shader_ok=True), camLens=SimpleNamespace(getFov=lambda: (78, 50)))
    app.render = app.win = app.loader = None
    try:
        cu = Closeup(app)
    except AttributeError as error:
        pytest.skip(f"нужны материалы с видеокартой: {error}")
    assert cu.held is None and cu.hand is None
    cu.teardown()                       # сцены не было — закрывать нечего, и это не ошибка


def hour_app(x=-15.5, y=8.0):
    """Игрок в караулке; walk/ask/set_door работают по-настоящему, остальное — заглушки FakeApp."""
    app = FakeApp("last-hour", x, y)
    app.channel, app.reference_view, app.frozen, app.won = 0, False, False, False
    app.walk = lambda: setattr(app, "mode", "walk")
    app.advance = lambda: setattr(app, "won", True)         # после часа обход продолжается без окна
    app.site.set_door = lambda closed: setattr(app.site, "door_closed", closed)
    return app


def play_hour(app, act, tries=0):
    """Проигрывает час; act(hour, waited) — действия игрока, waited — сколько секунд она уже на месте."""
    from watch import LastHour
    hour = LastHour(app)
    hour.start(tries)
    node, waited = 0, 0.0
    while hour.active:
        waited = waited + .05 if hour.node == node else 0.0
        node = hour.node
        if hour.prompt is not None:
            hour.answer(0)
        act(hour, waited)
        hour.update(.05)
    return app.won


def close_when_she_knocks(hour, waited):
    from watch import ROUTE
    at_door, site = ROUTE[hour.node] == "door", hour.app.site
    if not hour.dark and site.door_closed != at_door and waited > 1.2:
        site.set_door(at_door)


def follow_on_cameras(hour, waited):
    from watch import ROUTE, SPOTS
    close_when_she_knocks(hour, waited)
    channel = SPOTS[ROUTE[hour.node]][2]
    if not hour.dark:
        hour.app.mode = "cctv" if channel is not None else "walk"
        if channel is not None and waited > 2.0:            # нашла её за две секунды
            hour.app.channel = channel


# Поломка → (дорога туда в секундах, сколько чинить, где стоит игрок, где он по дороге).
ERRANDS = {"phone": (4, 1, (-18.4, -.6), (-15.6, 1.0)), "panel": (8, 9, (-3.7, -8.4), (-9.0, -1.2)),
           "radio": (2, 8, (-11.8, 5.2), (-13.5, 6.5))}


def worker(then):
    """Игрок, который бросает камеры и чинит каждую поломку, а потом возвращается; then — что он делает в караулке."""
    state = {"job": None, "clock": 0.0}

    def act(hour, waited):
        app = hour.app
        if state["job"] is None and hour.job and not app.site.door_closed:
            state.update(job=hour.job, clock=0.0)
        if state["job"] is None:
            app.x, app.y = -15.5, 8.0
            then(hour, waited)
            return
        road, work, place, way = ERRANDS[state["job"]]
        app.mode = "walk"
        if state["job"] == "radio":                     # рация в караулке: от неё отходят закрыть дверь
            close_when_she_knocks(hour, waited)
        if not app.site.door_closed:
            state["clock"] += .05
        app.x, app.y = place if road <= state["clock"] <= road + work else way
        if state["clock"] >= road + work and state["job"] in hour.broken:
            hour.repair(state["job"])
        if state["clock"] >= road * 2 + work:
            state["job"] = None
    return act


def test_last_hour_cannot_be_won_by_doing_one_thing():
    def stare(hour, waited):
        hour.app.mode, hour.app.channel = "cctv", 3
    assert not play_hour(hour_app(), lambda hour, waited: None)
    assert not play_hour(hour_app(), stare)
    assert not play_hour(hour_app(), lambda hour, waited: hour.dark or hour.app.site.set_door(True))
    assert not play_hour(hour_app(), close_when_she_knocks)
    assert not play_hour(hour_app(), follow_on_cameras)                 # одних камер мало: поломки надо чинить


def test_last_hour_is_fair_to_attentive_players_and_gets_easier():
    app = hour_app()
    assert play_hour(app, worker(follow_on_cameras))
    assert play_hour(hour_app(), worker(close_when_she_knocks), tries=3)


def test_repairs_undo_what_the_breakdown_does():
    from watch import ROUTE, LastHour
    app = hour_app()
    hour = LastHour(app)
    hour.start()
    for (at, job), place in zip(hour.params["jobs"], ("phone", "panel", "radio")):
        hour.clock, hour.node, app.mode = at, 0, "walk"
        hour.update(.05)
        assert hour.job == job == place and hour.jammed(1) == (job == "radio")
        power = hour.power
        for _ in range(40):
            hour.wait = 9.0
            hour.update(.05)
        lost = power - hour.power
        assert (lost > 1.5) == (job == "panel")                         # выбитый щит тратит резерв, остальное — нет
        hour.repair(job)
        assert hour.job is None and not hour.jammed(1)
        assert (hour.power > power) == (job == "panel" and power < 100)
    assert hour.fixed == 3
    # Пустой пост: игрок в щитовой, она у двери — резерв убывает, но игрок не пойман.
    app.x, app.y, hour.node, hour.door_wait, power = -3.7, -8.4, ROUTE.index("door"), 0.0, hour.power
    hour.update(hour.params["door_grace"] + .1)
    assert app.mode == "walk" and ROUTE[hour.node] == "W" and hour.power < power - hour.params["empty_post"] + 1
    hour.node, hour.wait = ROUTE.index("W"), 0.0                        # и в комнату к игроку она не заходит
    app.heading = 90.0
    hour.update(.05)
    assert ROUTE[hour.node] == "C1"




def test_camera_holds_her_only_while_the_signal_lasts():
    from watch import LastHour
    app = hour_app()
    hour = LastHour(app)
    hour.start()
    app.mode, app.channel, app.frozen = "cctv", 3, True
    assert not hour.watched()                               # стоп-кадр её не держит
    app.frozen = False
    for _ in range(int(hour.params["hold"] / .05) + 2):
        assert hour.node == 0
        hour.update(.05)
    assert hour.jammed(3) and not hour.jammed(1) and not hour.watched()
    for _ in range(int(hour.params["static"] / .05) + 2):
        hour.update(.05)
    assert hour.node > 0 and not hour.jammed(3)


def test_she_cannot_be_walked_through_in_the_corridor():
    from watch import ROUTE, SPOTS, LastHour
    x, y, _ = SPOTS["C2"]
    app = hour_app(x + .3, y)
    hour = LastHour(app)
    hour.start()
    hour.node = ROUTE.index("C2")
    hour.update(.05)
    assert app.mode == "caught" and not hour.active


def escape_at_the_door(act, tries=0):
    """Игрок уже у наружной двери; act(hunt, время) решает, куда он смотрит. Возвращает режим игры в конце."""
    from threat import Hunt
    app = FakeApp("exit", -15.0, 1.75)
    hunt = Hunt(app)
    hunt.tries = tries
    hunt.check_start()
    assert hunt.active and hunt.kind == "escape"
    app.x, app.y, app.heading = -19.6, 0.0, 90.0
    clock = 0.0
    while app.mode == "walk" and clock < 60:
        act(hunt, clock)
        if app.heading == 90.0 and hunt.clock > 2.0:        # раньше от караулки до двери не добежать
            hunt.start_unbolt()
        hunt.update(.05)
        clock += .05
    return app.mode


def glance_between_pulls(hunt, clock):
    """Между приёмами засова оглядывается, если она близко и вот-вот пойдёт."""
    app = hunt.app
    between = hunt.bolt * hunt.params["parts"] % 1 < .05
    near = math.hypot(app.x - hunt.pos[0], app.y - hunt.pos[1]) < 12
    app.heading = -90.0 if between and near and hunt.still < hunt.params["hold"] else 90.0


def test_escape_needs_both_the_bolt_and_a_look_back():
    assert escape_at_the_door(lambda hunt, clock: None) == "caught"                                      # только засов
    assert escape_at_the_door(lambda hunt, clock: setattr(hunt.app, "heading", -90.0)) == "caught"       # только смотрит
    assert escape_at_the_door(glance_between_pulls) == "dialog"
    assert escape_at_the_door(lambda hunt, clock: None, tries=3) == "dialog"                             # повтор легче


def test_a_look_holds_her_and_every_next_one_holds_less():
    from threat import Hunt
    app = FakeApp("exit", -19.6, 0.0)
    hunt = Hunt(app)
    hunt.check_start()
    hunt.clock, hunt.pos = 9.0, [-10.0, 0.0]

    def stands_after_a_look():
        app.heading = -90.0
        hunt.update(.05)
        x, clock = hunt.pos[0], 0.0
        app.heading = 90.0
        while hunt.pos[0] == x:
            hunt.update(.05)
            clock += .05
        return clock
    first, second = stands_after_a_look(), stands_after_a_look()
    assert hunt.params["hold"] < second < first             # одного взгляда хватает на приём засова


def test_finished_pull_of_the_bolt_is_kept_and_started_one_is_lost():
    from threat import Hunt
    app = FakeApp("exit", -19.6, 0.0)
    hunt = Hunt(app)
    hunt.check_start()
    app.heading = 90.0
    hunt.start_unbolt()
    for _ in range(int(hunt.params["hold"] * 1.5 / .05)):
        hunt.update_bolt(.05)
    assert hunt.bolt > 1 / hunt.params["parts"]
    app.heading = -90.0
    hunt.update_bolt(.05)
    assert hunt.bolt == pytest.approx(1 / hunt.params["parts"]) and hunt.unbolting


def test_shifter_model_has_a_standing_pose_and_a_walk_cycle():
    from panda3d.core import Filename, Loader, NodePath
    path = Path(__file__).resolve().parents[1] / "assets" / "models" / "shifter" / "shifter.bam"
    model = NodePath("scene")
    model.attachNewNode(Loader.getGlobalPtr().loadSync(Filename.fromOsSpecific(str(path))))
    switch = model.find("**/walk")
    assert switch.getNumChildren() == int(model.find("**/=cycle").getTag("walk")) + 1
    assert .8 < float(model.find("**/=cycle").getTag("cycle")) < 2.0
    for pose in switch.getChildren():
        low, high = pose.getTightBounds()
        assert abs(low.z) < .01 and 1.6 < high.z < 1.8      # подошвы на полу, рост человека


def test_mouse_wheel_only_zooms_even_if_the_scene_has_a_part_named_wheel():
    """У телефона и задвижки есть деталь self.wheel: раньше колёсико мыши вызывало её как функцию и игра падала."""
    from closeup import Closeup
    cu = SimpleNamespace(stage=SimpleNamespace(zoom=(1.0, .45), wheel=object()), distance=1.0)
    Closeup.wheel(cu, 1)
    assert cu.distance == pytest.approx(.91)
    for _ in range(20):
        Closeup.wheel(cu, 1)
    assert cu.distance == pytest.approx(.45)


def door_app(x, y):
    from game import LastShift
    app = hour_app(x, y)
    app.watch, app.said = SimpleNamespace(active=False, dark=False), []
    app.tell = lambda text, seconds: app.said.append(text)
    app.press_q = lambda: LastShift.toggle_door(app)
    return app


def test_shutter_does_not_close_on_a_player_in_the_doorway():
    from i18n import tr
    for y in (1.7, 2.0, 2.3):
        app = door_app(-15.0, y)
        app.press_q()
        assert not app.site.door_closed and app.said == [tr("door_blocked")]
    app.site.door_closed = True             # поднять её из проёма можно всегда
    app.press_q()
    assert not app.site.door_closed


def test_accidental_q_says_how_to_open_the_shutter():
    from i18n import tr
    app = door_app(-15.0, .5)
    app.press_q()
    assert app.site.door_closed and app.said == [tr("door_shut")]


def test_player_cannot_walk_through_furniture():
    """Ни одна вершина уровня на высоте груди не стоит там, куда игрок может дойти."""
    import struct
    from world import floor_z
    step = .12
    start = (round(START_POS[0] / step), round(START_POS[1] / step))
    reach, queue = {start}, deque([start])
    while queue:
        x, y = queue.popleft()
        for cell in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if cell not in reach and walkable(cell[0] * step, cell[1] * step):
                reach.add(cell)
                queue.append(cell)
    raw = (ROOT / "assets/site17.glb").read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    model = json.loads(raw[20:20 + size])
    view = model["bufferViews"][model["accessors"][0]["bufferView"]]
    begin = 28 + size + view["byteOffset"]
    inside = set()
    for x, z, back in struct.iter_unpack("<3f", raw[begin:begin + view["byteLength"]]):
        y = -back
        if .5 < z - floor_z(x, y) < 1.4 and (round(x / step), round(y / step)) in reach and walkable(x, y):
            inside.add((round(x, 1), round(y, 1)))
    assert not inside


def test_old_save_inside_new_furniture_moves_to_free_floor():
    table = (-17.55, 5.9)
    assert not walkable(*table)
    spot = nearest_walkable(*table)
    assert walkable(*spot) and math.dist(table, spot) < 1.5
    assert nearest_walkable(-15.0, 0.0) == (-15.0, 0.0)


def test_endings_screen_opens_every_ending_at_once():
    from night import ENDING_CHOICES
    assert set(ENDING_CHOICES) == set(STORY["endings"])
    steps = {step["id"]: step for step in NIGHT}
    for key, choices in ENDING_CHOICES.items():
        record = Record.finale(key)
        assert record.finished and record.route and ending(record.flags) == key
        assert all(steps[step]["opts"][choice] for step, choice in choices.items())     # подпись на карточке
        assert (ROOT / f"assets/ending-{key}.jpg").stat().st_size > 20_000


def test_ending_opened_from_menu_returns_to_the_choice():
    app = scene_app(Record())
    app.audio.stop_all_loops = app.site.lights.reset = lambda *a: None
    app.screens = SimpleNamespace(endings=lambda back, play: app.log.append("choice"))
    app.play_ending("breach")
    assert app.mode == "intro" and app.intro.kind == "end-breach"
    app.intro.skip()
    assert app.mode == "ending"
    app.leave_ending()
    assert app.mode == "endings" and app.log[-1] == "choice"


def camera_console(mouse):
    """Пульт на складе: фигура в центре кадра, мышь — в точке mouse."""
    from console import Console

    class App(Console):
        def figure_on_screen(self):
            return 0.0, 0.0, -.2, .2

        def pointer(self):
            return self.spot
    app, nothing = App(), lambda *a, **k: None
    app.spot, app.elapsed, app.keys, app.channel = mouse, 0.0, {}, 1
    app.reference_view, app.record = False, Record.short()
    app.scan_x, app.scan_z, app.scan_mouse, app.scan_seen = -1.45, .48, None, None
    app.audio, app.ui, app.marked = SimpleNamespace(play=nothing), SimpleNamespace(scan_hint=None), []
    app.mode, app.story_dialog = "cctv", lambda: app.marked.append(1)
    return app


def test_camera_frame_follows_the_mouse():
    app = camera_console((-1.2, .4))
    app.scan_tick(.03)
    app.inspect_feed()
    assert not app.marked and app.feed_notice           # мимо фигуры
    app.spot = (.02, .05)
    app.scan_tick(.03)
    app.inspect_feed()                                  # навели и нажали E
    assert app.marked == [1]


def test_figure_can_be_marked_with_the_button_beside_the_picture():
    app = camera_console((.02, .05))
    app.scan_tick(.03)
    for app.spot in ((.5, -.1), (.8, -.3), (1.2, -.35)):        # мышь уходит из кадра к кнопке
        app.elapsed += .4
        app.scan_tick(.03)
    app.inspect_feed()
    assert app.marked == [1]
    app.elapsed += 10                                   # давно не наводили
    app.inspect_feed()
    assert app.marked == [1]


# --- сцены вместо окон с текстом ------------------------------------------------------------
def scene_app(record):
    """Игра без окна: сцены, выбор, снимки и финал идут по-настоящему, окон с текстом быть не должно."""
    from intro import Intro

    class App(StoryFlow):
        def ask(self, *a, **k):
            raise AssertionError("окно с текстом")


    nothing = lambda *a, **k: None  # noqa: E731
    app = App()
    app.log, app.elapsed, app.channel, app.mode = [], 0.0, 1, "walk"
    app.ui = SimpleNamespace(intro=lambda *a: app.log.append(a[0]), curtain=nothing, dialog=app.ask, buttons=[],
                             ending=lambda *a: app.log.append(a[0]), rules=lambda lines, option: option[1](),
                             verdict=lambda *a: setattr(app.ui, "buttons", [act for _, act in a[3]]))
    app.camera = SimpleNamespace(setPos=nothing, lookAt=nothing, getPos=lambda: (0.0, 0.0, 1.5))
    app.audio = SimpleNamespace(play=nothing, voice=lambda *a: 0.0, stop_voice=nothing, stop_all_loops=nothing, stop_station=nothing)
    app.site = SimpleNamespace(lights=SimpleNamespace(flicker=nothing))
    app.closeup = SimpleNamespace(available=True, open=lambda kind, done, step, **kw: (app.log.append(kind), done()))
    app.photo = SimpleNamespace(prints={}, aim=lambda key, done: (app.log.append("photo"), done()))
    app.watch = SimpleNamespace(start=lambda: app.log.append("hour"), active=False)
    app.hunt = SimpleNamespace(active=False)
    app.player = SimpleNamespace(shake=nothing)
    app.open_reel = lambda: app.log.append("reel") or app.advance(app.record.step["correct"])
    app.page = lambda mode: setattr(app, "mode", mode)
    app.walk = lambda: app.page("walk")
    app.select_feed = lambda channel: app.page("cctv")
    app.save = app.show_chapter = app.menu = app.scare = nothing
    app.tell = lambda text, seconds=4: app.log.append(text)
    app.torch, app.record, app.intro = True, record, Intro(app)
    return app


@pytest.mark.parametrize("choices, expected", [((0, 0, 1), "last"), ((1, 0, 0), "normal"), ((0, 1, 0), "breach")])
def test_short_version_plays_scenes_instead_of_text_windows(choices, expected):
    app, choices, asked = scene_app(Record.short()), list(choices), 0
    for _ in range(4000):
        if app.mode == "ending":
            break
        if app.mode == "intro" and app.intro.asking:
            app.intro.skip()                        # выбор нельзя пропустить клавишей E
            assert app.intro.asking and len(app.intro.options) == 2
            app.intro.choose(app.intro.options[choices[asked]][1])
            asked += 1
        elif app.mode == "intro":
            app.intro.update(.25)
        elif app.mode == "cctv":
            app.advance()                           # час выдержан (watch.survived)
        else:
            app.story_dialog()
    assert app.mode == "ending" and asked == 3 and ending(app.record.flags) == expected
    assert "hour" in app.log and app.log[-1] == STORY["endings"][expected][0]
    assert app.intro.kind == "end-" + expected


@pytest.mark.parametrize("wanted, expected", [({"bird", "original", "blank", "testimony"}, "last"), ({"transfer"}, "breach")])
def test_full_version_has_no_text_windows(wanted, expected):
    """Вся смена: каждый шаг — задание, снимок, сцена или голос. Окно с текстом роняет тест (App.ask)."""
    app = scene_app(Record())
    for _ in range(9000):
        step, case = app.record.step, app.record.case
        if app.mode == "ending":
            break
        if app.mode == "intro" and app.intro.asking:
            flags = step.get("flags", [])
            choice = step.get("correct", next((i for i, flag in enumerate(flags) if flag in wanted), 0))
            if "correct" in step and app.intro.text != tr("wrong_answer"):
                app.intro.choose(app.intro.options[choice - 1][1])      # неверный ответ: сцена спрашивает ещё раз
                assert app.record.step is step and app.intro.asking and app.intro.text == tr("wrong_answer")
            app.intro.choose(app.intro.options[choice][1])
        elif app.mode == "intro":
            app.intro.update(.25)
        elif app.mode == "dialog":
            app.ui.buttons[case["correct"]]()
        elif "hide" in step:
            app.survive(True)
        elif app.mode == "cctv" and step.get("watch"):
            app.advance()
        elif case:
            app.interact(app.record.tasks()[0])
        else:
            app.story_dialog()
    assert app.mode == "ending" and ending(app.record.flags) == expected
    assert app.log.count("photo") == 3 * len(CASES) and app.log.count("rub") == 3
    shown = " ".join(app.log)
    assert "line_" not in shown             # на экран не попал ключ строки вместо самой строки
    for step in NIGHT:                      # строка шага прозвучала: в сцене или поверх обхода
        key = StoryFlow.line(step)
        assert tr(key) == key or step["id"] in ("phone-bird", "radio-handover", "log-final") or tr(key) in shown, step["id"]


def test_every_step_has_a_short_line_a_scene_or_a_game():
    from story_flow import SCENES
    texts = json.loads((ROOT / "data/lang/ui.json").read_text("utf-8"))
    for step in NIGHT:
        key = StoryFlow.line(step)
        special = step["id"] in SCENES or any(k in step for k in ("rules", "watch", "reel", "escape"))
        assert special or key in texts["kk"], step["id"]
    for key in (key for key in texts["kk"] if key.startswith("line_")):
        assert "say-" + key + ".kk" in SOUNDS and max(len(texts[code][key].split()) for code in ("kk", "ru")) <= 10, key


def test_evidence_photos_have_short_captions():
    texts = json.loads((ROOT / "data/lang/ui.json").read_text("utf-8"))
    for case in CASES:
        assert len(case["items"]) == 3
        for item in case["items"]:
            for code in ("kk", "ru"):
                assert len(texts[code][f"note_{case['id']}_{item[0]}"].split()) <= 5


def test_short_hour_is_faster_but_still_needs_attention():
    step = NIGHT[STEP_INDEX["last-hour"]]["watch"]
    short = step["short"]
    assert short["duration"] == 100 and all(call + 8 < short["duration"] for call in short["calls"])
    assert set(short["power_drain"]) == set(step["power_drain"])
    for variant in (step, short):
        assert [job for _, job in variant["jobs"]] == ["phone", "panel", "radio"]
        assert variant["jobs"][-1][0] + 20 < variant["duration"]

    def play(act):
        app = hour_app()
        app.record.route = SHORT_ROUTE
        return play_hour(app, act)

    def stare(hour, waited):
        hour.app.mode, hour.app.channel = "cctv", 3
    assert play(worker(follow_on_cameras))
    assert not play(lambda hour, waited: None) and not play(stare) and not play(follow_on_cameras)
    assert not play(lambda hour, waited: hour.dark or hour.app.site.set_door(True))


def test_story_text_has_no_missing_glyphs():
    """Основной шрифт не знает стрелок: на экране вместо них был пустой квадрат."""
    for lang, strings in i18n._UI.items():          # стрелки-клавиши [←] становятся рисунками, их не считаем
        bad = [k for k, v in strings.items() if any(c in TOKEN.sub("", str(v)) for c in "→←↑↓")]
        assert not bad, (lang, bad)
    source = (ROOT / "closeup_tasks.py").read_text("utf-8")
    assert '" → "' not in source


# --- экраны управления, карты и настроек ----------------------------------------------
def test_every_key_in_hints_has_a_picture():
    """[E], [SHIFT] в строках становятся рисунками: неизвестная клавиша осталась бы текстом в скобках."""
    for lang, strings in i18n._UI.items():
        for key, value in strings.items():
            for token in re.findall(r"\[ ?([A-Z0-9–←→↑↓]+) ?\]", str(value)):
                assert token in ROLE or token in ("LMB", "WHEEL", "MOUSE"), (lang, key, token)


def test_controls_screen_explains_every_coloured_key():
    from screens import KEYBOARD, LEGEND, MEANING
    names = [name for _, row in KEYBOARD for name in row.split()] + ["SPACE", "↑", "←", "↓", "→"]
    coloured = {name for name in names if name in ROLE}
    assert coloured <= set(MEANING), coloured - set(MEANING)
    for role, title, items in LEGEND:
        for keys, text in items:
            assert tr(text) != text
            assert all(ROLE[key] == role for key in keys.split()), keys


def test_map_route_is_straight_and_does_not_cross_walls():
    from screens import straighten
    from threat import clear_line, detour
    start, goal = (-15.0, 5.0), (18.5, 11.0)
    path = straighten([start, *detour(start, goal, 30000), goal], clear_line)
    assert path[0] == start and path[-1] == goal
    assert 3 <= len(path) <= 16
    assert all(clear_line(*a, *b) for a, b in zip(path, path[1:]))


def test_map_picture_covers_every_room():
    from screens import MAP_BOX
    x0, x1, y0, y1 = MAP_BOX
    for _, _, xa, xb, ya, yb, _, _ in SITE["rooms"]:
        assert x0 < xa < xb < x1 and y0 < ya < yb < y1
    assert (ROOT / "assets/map.jpg").stat().st_size > 50_000


def test_settings_rows_have_names_explanations_and_steps():
    from screens import steps_of
    for step, steps in steps_of(Settings()).values():
        assert 0 <= step < steps
    for key in ("language", "volume", "sensitivity", "fov", "brightness", "screen", "smooth", "subtitles", "marker"):
        for prefix in ("set_", "about_"):
            assert tr(prefix + key) != prefix + key
