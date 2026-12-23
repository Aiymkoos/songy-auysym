"""Проверки логики и данных без окна и видеокарты (запуск: python -m pytest).

Сквозное прохождение с рендером — отдельно: python main.py --verify qa.
"""
import json
import math
import sys
from collections import deque
from pathlib import Path
from types import SimpleNamespace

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


# --- погоня, «Последний час» и задания крупным планом: ошибки, которые уже случались -----------
class FakeApp:
    """Игра без окна: ровно то, что трогают Hunt и LastHour."""

    def __init__(self, step, x=0.0, y=0.0):
        nothing = lambda *args, **kw: None  # noqa: E731
        self.x, self.y, self.mode, self.elapsed, self.caption_until = x, y, "walk", 0.0, 99.0
        self.heading, self.story_dialog = 0.0, lambda: setattr(self, "mode", "dialog")
        self.record = SimpleNamespace(step=NIGHT[STEP_INDEX[step]], index=STEP_INDEX[step], case=None)
        self.audio = SimpleNamespace(play=nothing, play_at=nothing)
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
    app.ask = lambda *args: setattr(app, "won", True)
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


def test_last_hour_cannot_be_won_by_doing_one_thing():
    def stare(hour, waited):
        hour.app.mode, hour.app.channel = "cctv", 3
    assert not play_hour(hour_app(), lambda hour, waited: None)
    assert not play_hour(hour_app(), stare)
    assert not play_hour(hour_app(), lambda hour, waited: hour.dark or hour.app.site.set_door(True))
    assert not play_hour(hour_app(), close_when_she_knocks)


def test_last_hour_is_fair_to_attentive_players_and_gets_easier():
    app = hour_app()
    assert play_hour(app, follow_on_cameras)
    assert play_hour(hour_app(), close_when_she_knocks, tries=3)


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
