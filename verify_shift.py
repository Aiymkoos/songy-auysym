"""Автоматическое прохождение игры без окна (python main.py --verify qa).

Скрипт вызывает настоящие обработчики игры (осмотр, документы, камеры,
головоломки, неверные ответы, погони, шкаф, засов) и для каждой цели
ищет проходимый путь по карте коллизий. Проходятся все три финала;
после каждого шага проверяется, что сохранение читается обратно.
В папку пишутся скриншоты и verification.json.
"""
import json
import math
from collections import deque
from pathlib import Path

from panda3d.core import Filename, Vec3

import i18n
from night import ENDING_CHOICES, NIGHT, SITE, START_POS, STORY, Record, ending, walkable, zone
from watch import ROUTE

FAVOURITE = {
    "last": {"bird", "original", "blank", "testimony"},
    "normal": {"blank", "report", "sealed"},
    "breach": {"transfer", "witness", "named"},
}


def verify(a, destination):
    out = Path(destination).resolve()
    out.mkdir(parents=True, exist_ok=True)
    shots = []

    def snap(name, frames=5, dt=.03):
        for _ in range(frames):
            if a.mode == "closeup":
                a.elapsed += dt
                a.closeup.tick(dt)
            if a.mode == "intro":
                a.intro.update(dt)
            a.events.update(dt, False)
            a.audio.update(dt, {}, 1.0)
            a.site.update(a, dt)
            if a.mode == "walk":
                a.update_hud()
            a.graphicsEngine.renderFrame()
        assert a.win.saveScreenshot(Filename.fromOsSpecific(str(out / (name + ".png"))))
        shots.append(name)

    def look_from(x, y, heading, pitch=0):
        a.x, a.y, a.heading, a.pitch = x, y, heading, pitch
        a.repose()

    snap("01-menu")
    for name, show in (("20-controls", lambda: a.controls_page(a.menu)), ("21-map", a.tour_page),
                       ("22-settings", lambda: a.settings_page(a.menu))):
        show()
        a.elapsed += 3
        a.screens.held = {"W", "SHIFT"}
        a.screens.tick(.05)
        snap(name)
        a.screens.held = set()
        a.escape()
        assert a.mode == "menu"
    a.endings_page()                                            # каждая концовка открывается сразу из меню
    snap("23-endings")
    for i, route in enumerate(ENDING_CHOICES):
        a.number(i)
        assert a.mode == "intro" and a.intro.kind == "end-" + route and ending(a.record.flags) == route
        a.ui.quick()
        assert a.mode == "ending"
        a.escape()
        assert a.mode == "endings"
    a.escape()
    assert a.mode == "menu" and not a.record.finished
    grid = {(i, j) for i in range(-44, 47) for j in range(-28, 41) if walkable(i / 2, j / 2)}
    routed = 0

    def approach(key):
        """Поиск в ширину по сетке 0.5 м до точки, откуда цель в фокусе."""
        nonlocal routed
        _, x, y, z, room = SITE["stations"][key]
        start = min(grid, key=lambda p: math.hypot(p[0] / 2 - a.x, p[1] / 2 - a.y))
        queue = deque([start])
        seen = {start}
        while queue:
            i, j = queue.popleft()
            px, py = i / 2, j / 2
            if zone(px, py) == room and .55 < math.hypot(x - px, y - py) < 2.55:
                a.x, a.y = px, py
                a.repose()
                a.camera.lookAt(x, y, z)
                a.heading, a.pitch = a.camera.getH(), a.camera.getP()
                if a.focus_station() == key:
                    routed += 1
                    return
            for nb in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if nb in grid and nb not in seen and walkable((i + nb[0]) / 4, (j + nb[1]) / 4):
                    queue.append(nb)
                    seen.add(nb)
        raise AssertionError(f"Unreachable {key}: из ({a.x:.1f}, {a.y:.1f}), просмотрено клеток {len(seen)}")

    def run_hunt(limit=4000, dt=.05):
        for _ in range(limit):
            if a.mode not in ("walk", "hide"):
                return
            if a.hunt.kind == "escape":
                # Как игрок: приём засова — взгляд назад — следующий приём.
                hunt = a.hunt
                close = abs(a.x - hunt.pos[0]) < 12 and hunt.clock > hunt.params["delay"]
                between = hunt.bolt * hunt.params["parts"] % 1 < .05
                a.heading = -90.0 if close and between and hunt.still < hunt.params["hold"] else 90.0
            a.hunt.update(dt)
            a.site.update(a, dt)
        raise AssertionError("hunt did not finish in mode " + a.mode)

    # Задания крупным планом: снимок (на основном маршруте) и автопрохождение.
    original_use = a.use
    route = None

    def use():
        original_use()
        if a.mode == "closeup":
            if route == "last":
                snap("cu-" + a.record.step["id"], frames=30)
            a.closeup.wheel(1)                 # колёсико приближает сцену
            a.closeup.solve()
            closeups.append(a.record.step["id"] if a.record.step else "")
    a.use = use
    closeups = []

    for route in ("last", "normal", "breach"):
        a.new()
        assert a.mode == "intro"
        if route == "last":
            a.intro.update(1.5)
            snap("00-intro")
            while a.mode == "intro":       # вступление досматривается само
                a.intro.update(.5)
        else:
            a.ui.quick()                   # или пропускается клавишей E
        assert a.mode == "walk" and zone(a.x, a.y) == "C"
        a.pause()
        a.controls_page(a.pause)
        a.escape()
        assert a.mode == "pause"
        a.escape()
        assert a.mode == "walk"
        a.toggle_map()
        if route == "last":
            snap("02-plan")
        a.toggle_map()
        while not a.record.finished:
            r = a.record
            idx = r.index
            step = r.step
            case = r.case
            choice = 0
            if case:
                for station in list(r.tasks()):
                    if station == "log":
                        break
                    approach(station)
                    a.use()
                    assert a.mode == "photo", a.mode
                    a.photo.update(0)
                    a.use()                                    # рамка сбита: снимка нет
                    assert a.photo.key == station and (case["id"], station) not in a.photo.prints
                    if route == "last" and case["id"] == "01" and station == "meter":
                        snap("17-viewfinder", frames=2)
                    a.photo.solve()
                    assert a.mode == "walk" and a.photo.prints[case["id"], station]
                approach("log")
                a.use()
                a.number((case["correct"] + 1) % 3)            # неверный вывод
                assert r.case is case and a.mode == "dialog"
                if route == "last" and case["id"] == "01":
                    snap("18-evidence")
                a.number(case["correct"])
                if step["st"] != "log":
                    assert a.mode == "walk" and r.index == idx
                    approach(step["st"])
                    a.use()
            else:
                key = r.tasks()[0]
                if route == "last" and idx == 1:
                    look_from(*START_POS)
                    a.update_hud()
                    snap("03-arrival")
                    look_from(-12.1, 4.15, 26., .5)
                    snap("03-office")
                if route == "last" and idx == 10:
                    look_from(-12.0, 0.0, -90.0, 2.0)
                    a.site.phantom.appear(Vec3(-1.0, 0, 0), None, "seconds", 6)
                    snap("08-phantom", frames=8)
                    a.site.phantom.vanish(quietly=True)
                if route == "last" and idx == 18:
                    look_from(-6.0, -.6, -90.0, 4.0)
                    snap("09-emergency", frames=70)
                approach(key)
                if "hide" in step:
                    assert a.hunt.active and a.hunt.kind == "basement"
                    if route == "last":
                        # Пойман: фигура рядом с игроком, затем повтор с контрольной точки.
                        a.hunt.clock = 10
                        a.hunt.pos = [a.x + .3, a.y]
                        a.hunt.update(.01)
                        assert a.mode == "caught"
                        a.retry()
                        assert a.mode == "walk" and a.hunt.active
                        approach(key)
                    if route == "normal":
                        # Убежать вверх по пандусу.
                        look_from(19, 2.45, 180, 0)
                        a.hold("w", True)
                        for _ in range(40):
                            a.motion(.05)
                            if a.mode == "walk":
                                a.hunt.update(.05)
                            if a.mode != "walk":
                                break
                        a.hold("w", False)
                        assert r.index == idx + 1 and zone(a.x, a.y) == "C", a.mode
                    else:
                        a.use()
                        assert a.mode == "hide"
                        for _ in range(4000):
                            a.hunt.update(.05)
                            if a.hunt.hide_phase == "wait" and route == "last" and "10-locker" not in shots:
                                snap("10-locker", frames=3)
                            if a.mode != "hide":
                                break
                        assert a.mode == "walk" and r.index == idx + 1, a.mode
                elif "watch" in step:
                    a.use()                                       # час начинается сразу за пультом
                    watch = a.watch
                    assert watch.active and a.mode == "cctv"
                    a.walk()
                    # Рация: верный ответ — номер поста.
                    watch.clock = watch.calls[0] + .01
                    watch.update(.01)
                    assert watch.prompt is not None
                    # За пультом цифры переключают каналы и не отвечают по рации.
                    a.select_feed(0)
                    a.number(1)
                    assert a.channel == 1 and watch.prompt is not None
                    a.walk()
                    a.radio_answer(0)
                    assert watch.prompt is None
                    # Она у двери, рольставня опущена — стучит и уходит.
                    watch.node = ROUTE.index("door")
                    watch.place()
                    a.toggle_door()
                    assert a.site.door_closed and not walkable(-15.0, 2.0)
                    watch.door_wait = 0.0
                    watch.update(3.2)
                    assert ROUTE[watch.node] in ("W", "E"), ROUTE[watch.node]
                    a.toggle_door()
                    if route == "last":
                        watch.node = ROUTE.index("door")
                        watch.place()
                        look_from(-15.2, 7.0, 180, 4.0)
                        snap("15-last-hour", frames=12)
                        watch.node = ROUTE.index("W")
                        watch.place()
                    if route == "breach":
                        # Дверь открыта, когда она подошла, — повтор часа.
                        watch.node = ROUTE.index("door")
                        watch.place()
                        watch.door_wait = 0.0
                        watch.update(watch.params["door_grace"] + .1)
                        assert a.mode == "caught", a.mode
                        a.retry()
                        assert a.mode == "walk" and watch.active and watch.power == 100.0
                    # Поломки: у каждого прибора своя, её чинят руками.
                    while watch.jobs or watch.broken:
                        watch.node, watch.wait = ROUTE.index("T"), 99.0
                        if not watch.broken:
                            watch.clock = max(watch.clock, watch.jobs[0][0])
                            watch.update(.01)
                        job = watch.job
                        approach(job)
                        a.use()
                        assert job not in watch.broken and a.mode == "walk", job
                    assert watch.fixed == 3
                    watch.clock = watch.params["duration"] - .01
                    watch.update(.05)
                    assert a.mode == "walk" and not watch.active and r.index == idx + 1
                elif "escape" in step:
                    a.hunt.check_start()
                    assert a.hunt.active and a.hunt.kind == "escape"
                    if route == "breach":
                        a.hunt.clock = 50
                        a.hunt.pos = [a.x + .3, a.y]
                        a.hunt.update(.01)
                        assert a.mode == "caught"
                        a.retry()
                        assert a.mode == "walk" and zone(a.x, a.y) == "G" and not a.hunt.active
                        approach(key)
                        a.hunt.check_start()
                        assert a.hunt.active
                    if route == "last":
                        a.hunt.update(2.5)
                        heading = a.heading
                        look_from(a.x, a.y, -90.0, 1.0)
                        snap("11-escape", frames=40, dt=.1)
                        where, a.hunt.pos = a.hunt.pos, [a.x + 2.6, 0.0]
                        a.hunt.place_figure(face=(a.x, a.y))
                        look_from(a.x, a.y, -90.0, 0.0)
                        snap("16-face", frames=20)
                        a.hunt.pos = where
                        a.hunt.place_figure()
                        look_from(a.x, a.y, heading, a.pitch)
                    a.use()
                    assert a.hunt.unbolting
                    start = (route, (a.x, a.y), list(a.hunt.pos), a.hunt.clock)
                    run_hunt()
                    assert r.finished, (a.mode, start, list(a.hunt.pos), (a.x, a.y))
                else:
                    a.use()
                if step["st"].startswith("feed"):
                    a.select_feed(int(step["st"][-1]))
                    if route == "last" and idx == 8:
                        snap("04-feed")
                        a.still()
                        a.compare_feed()
                        assert a.reference_view and a.frozen
                        assert a.video.getTexture() == a.site.reference[a.channel]
                        snap("04-reference")
                        a.inspect_feed()
                        assert a.mode == "cctv" and not a.reference_view and a.record.index == idx
                        a.use()                                     # прицел в углу — промах
                        assert a.feed_notice and a.frozen
                        a.still()
                    if step.get("ghost") == a.channel:
                        a.scan_x, a.scan_z = a.figure_on_screen()[:2]
                    if route == "last" and step.get("double"):
                        snap("12-double", frames=6)
                    a.use()
            if step.get("rules"):
                if route == "last":
                    snap("05-rules")
                a.use()
            elif "puzzle" in step and r.index == idx:
                a.number(step["buttons"].index(step["puzzle"][1]))      # ошибка → сброс
                for word in step["puzzle"]:
                    a.number(step["buttons"].index(word))
            elif step.get("reel"):
                assert a.mode == "reel" and a.reel_playing
                a.reel_head = .5
                a.use()
                assert r.index == idx and not a.reel_playing
                a.reel_head = a.reel["duration"]
                a.use()
                assert r.index == idx
                a.seek_reel(sum(a.reel["cut"]) / 2)
                a.reel_tick(0)
                if route == "last":
                    snap("07-reel")
                a.use()
            elif a.mode == "intro" and not r.finished:
                if step["opts"]:
                    while not a.intro.asking:
                        a.intro.skip()
                    flags = step.get("flags", [])
                    choice = step.get("correct", next((i for i, f in enumerate(flags) if f in FAVOURITE[route]), 0))
                    if "correct" in step:                       # неверный ответ: сцена спрашивает ещё раз
                        a.number((choice + 1) % len(step["opts"]))
                        assert a.intro.asking and r.index == idx
                    if route == "last" and step["id"] == "log-act":
                        snap("19-choice", frames=20)
                    a.number(choice)
                else:
                    a.ui.quick()
            assert r.finished or r.index == idx + 1, (route, idx, a.mode)
            recovered = Record.load(a.slot)
            assert recovered and recovered.notes == r.notes and recovered.index == r.index
            if "replies" in step:
                assert step["replies"][choice] in r.notes[-1][1]
            if idx == 23 and route == "normal":
                assert "пандуса" in r.notes[-1][1]
            for key, message in step.get("variants", {}).items():
                if key in r.flags:
                    assert message in r.notes[-1][1]
        assert ending(r.flags) == route, (route, r.flags)
        assert a.mode == "intro" and a.intro.kind == "end-" + route
        if route == "last":
            snap("06-yard", frames=20)
        a.ui.quick()
        assert a.mode == "ending"
        a.number(1)                                             # «Прочитать целиком» и обратно
        assert a.ui.body.getText() == STORY["endings"][route][2]
        a.ui.quick()
        assert a.mode == "ending"
        if route == "last":
            snap("06-ending")
        a.menu()

    # Казахский язык: меню и документ на казахском, сюжет подменился переводом.
    russian_title = NIGHT[0]["title"]
    a.toggle_language()
    assert i18n.current == "kk" and NIGHT[0]["title"] != russian_title
    snap("13-kk-menu")
    a.new()
    a.intro.update(1.5)
    snap("13-kk-intro")
    a.ui.quick()
    a.rules_page(0, a.walk)
    snap("14-kk-rules")
    a.menu()
    a.toggle_language()
    assert i18n.current == "ru" and NIGHT[0]["title"] == russian_title

    result = json.dumps({"endings": 3, "casesPerRoute": 6, "stepsPerRoute": len(NIGHT),
                         "reachableInteractions": routed, "languages": ["ru", "kk"],
                         "scriptedEvents": len(a.events.events), "closeups": len(closeups),
                         "screenshots": shots}, indent=2)
    (out / "verification.json").write_text(result, "utf-8")
    print(result)


def window_smoke(a, out):
    """Проверка настоящего окна: рендер, звуковое устройство, ходьба."""
    out.mkdir(parents=True, exist_ok=True)
    counters = {"frames": 0}

    def sample(task):
        counters["frames"] += 1
        n = counters["frames"]
        if n == 10:
            a.new()
            a.ui.quick()                       # пропустить вступление, иначе ходьба не включится
            counters["initial_x"] = a.x
            a.keys["w"] = True
            a.audio.play("bell", .12)
        if n == 70:
            audio = a.sfxManagerList[0]
            result = {"frames": n, "moved": abs(a.x - counters["initial_x"]) > .05, "audio": str(audio),
                      "voiceSeconds": a.audio.sfx["voice-1"].length(),
                      "reelSeconds": a.audio.sfx["original-reel"].length(),
                      "renderer": a.win.getGsg().getDriverRenderer(),
                      "glsl": [a.win.getGsg().getDriverShaderVersionMajor(), a.win.getGsg().getDriverShaderVersionMinor()],
                      "shaders": a.site.shader_ok}
            (out / "window.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), "utf-8")
            a.userExit()
        return task.cont
    a.taskMgr.add(sample, "window smoke", sort=42)
