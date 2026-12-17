"""Проверка заданий крупным планом «мышью»: python tools/cu_play.py OUT

Курсор подменяется точками, спроецированными из 3D-деталей на экран, и
задания проходятся настоящими нажатиями, перетаскиваниями и выбором
лучом — как это делал бы игрок (без вызова solve())."""
import math
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import main  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
main.configure(SimpleNamespace(size="1280x720", verify=str(out)))
from game import LastShift  # noqa: E402
from panda3d.core import Point2, Point3  # noqa: E402

a = LastShift(out / "profile", language="ru")
a.new()
a.ui.quick()
cu = a.closeup
cursor = [None]
cu.mouse_pos = lambda: Point2(cursor[0]) if cursor[0] is not None else None


def frames(n=1, dt=1 / 30):
    for _ in range(n):
        a.elapsed += dt
        if a.mode == "closeup":
            cu.tick(dt)
        a.graphicsEngine.renderFrame()


def screen(p):
    """Точка сцены (координаты задания) → координаты мыши -1..1."""
    local = a.camera.getRelativePoint(cu.root, Point3(*p))
    flat = Point2()
    assert a.camLens.project(local, flat), p
    return flat


def move(p, n=1):
    cursor[0] = screen(p) if not isinstance(p, Point2) else p
    frames(n)


LOG = []


def click(p):
    move(p)
    cu.down()
    LOG.append(("click", p, cu.held))
    frames(1)
    cu.up()
    frames(2)


def drag(points, settle=2):
    move(points[0])
    cu.down()
    LOG.append(("drag", points[0], cu.held))
    for p in points[1:]:
        move(p)
    cu.up()
    frames(settle)


def circle(center, radius, start, end, steps=40):
    """Точки по дуге в плоскости xz (градусы, против часовой — положительно)."""
    cx, cy, cz = center
    return [(cx + radius * math.cos(math.radians(start + (end - start) * k / steps)), cy,
             cz + radius * math.sin(math.radians(start + (end - start) * k / steps))) for k in range(steps + 1)]


done = []


def run(kind, step, play, **kw):
    done.clear()
    cu.open(kind, lambda: (done.append(1), a.walk()), step, **kw)
    frames(30)
    stage = cu.stage
    play(stage)
    for _ in range(90):
        if done:
            break
        frames(1)
    facts = [f[1] for f in stage.facts]
    print(("OK  " if done else "FAIL"), kind, kw or "", facts)
    if not done:
        for entry in LOG:
            print("     ", entry)
    LOG.clear()
    if not done:
        a.win.saveScreenshot(main.Filename.fromOsSpecific(str(out / f"fail-{kind}.png"))) if hasattr(main, "Filename") else None
        cu.abort()


def seal(s):
    piv = s.pivot.getPos(cu.root)
    centre = (piv.x, piv.y - .01, piv.z - .017)
    drag([(centre[0] - .01, centre[1], centre[2]), (centre[0] + .03, centre[1], centre[2])])
    for _ in range(8):
        cu.wheel(1)
    frames(20)
    for target in (0, 180):
        s.heading = target
        s.spin = 0
        frames(10)
        click(centre)
    for _ in range(8):
        cu.wheel(-1)
    frames(30)
    click((-.069, -.016, -.02))


def recorder_first(s):
    click((.163, -.1, .018))                    # защёлка стекла
    frames(30)
    click((-.12 + .24 * s.value(s.now) / 250, -.017, .062))   # перо
    click((0, -.013, .055))                     # лента у пера
    click((.16, -.096, -.215))                  # часы


def recorder_shift(s):
    click((.163, -.1, .018))
    frames(30)
    drag([(0, -.013, -.05), (0, -.013, .04), (0, -.013, .13)], settle=20)
    z_gap = .06 - 8 * .04 + s.strip.getZ()      # 01:16 — середина провала
    for _ in range(6):
        if s.all_found():
            break
        drag([(0, -.013, -.05), (0, -.013, .1)], settle=15)
        z_gap = .06 - 8 * .04 + s.strip.getZ()
        if -.11 < z_gap < .15:
            click((-.05, -.013, z_gap))


def board(s):
    card = s.cards[0]["node"].getPos(cu.root)
    click((card.x, card.y - .002, card.z + .03))
    frames(20)
    p = s.READ
    click((p.x, p.y - .002, p.z))
    drag([(p.x - .03, p.y - .002, p.z), (p.x + .03, p.y - .002, p.z)], settle=20)
    s.cards[0]["heading"] = 180
    frames(15)
    click((p.x, p.y - .002, p.z + .02))


def sensor(s):
    move((0, -.07, .014))
    cu.pick()
    for i in range(cu.queue.getNumEntries()):
        e = cu.queue.getEntry(i)
        print("   entry", e.getIntoNodePath().findNetTag("cu").getTag("cu"), e.getSurfacePoint(cu.root))
    for g in cu.root.findAllMatches("**/=cu=counter/**/+GeomNode"):
        print("   geom", g.getName(), g.node().getIntoCollideMask(), g.getBounds(), g.getPos(cu.root))
    click((.014, -.07, .014))                   # счётчик
    for screw in s.screws:
        c = (screw["x"], -.064, -.04)
        drag(circle(c, .006, 0, 800, 120))
        frames(30)
    print("   screws", [(round(x["turned"]), x["out"]) for x in s.screws])
    click((0, -.06, -.1))                       # крышка
    frames(40)
    print("   cover", s.cover_open)
    tape = s.tape.getPos(cu.root)
    drag([(0, -.052, tape.z - .17), (0, -.052, tape.z - .22), (0, -.052, tape.z - .26)], settle=10)


def panel(s):
    for word in s.order:
        i = s.words.index(word)
        lever = s.levers[i]
        x = lever.getX()
        tip = cu.root.getRelativePoint(lever, Point3(0, -.04, .2))
        if s.state[i]:
            drag([tip, (x, tip.y, tip.z - .05), (x, tip.y - .03, tip.z - .12)], settle=15)
        else:
            drag([tip, (x, tip.y, tip.z + .05), (x, tip.y + .05, tip.z + .2)], settle=15)


def valve(s):
    drag(circle((0, -.08, 0), .095, -30, 380, 120), settle=10)
    for _ in range(80):
        frames(1)
    plate = (-.25, .093, .1)
    drag([(plate[0] - .08, plate[1], plate[2]), (plate[0] + .08, plate[1], plate[2] + .02),
          (plate[0] - .08, plate[1], plate[2] - .02), (plate[0] + .08, plate[1], plate[2])] * 3)


def splice(s):
    from closeup_tasks import SOCKETS
    for k, word in enumerate(s.order):
        plug = next(p for p in s.plugs if p["word"] == word)
        start = plug["node"].getPos(cu.root)
        target = SOCKETS[k]
        drag([start + (0, 0, .004), (target.x, target.y, .12), (target.x, target.y, .12)], settle=5)
    click((.23, -.05, .1))


def radio(s):
    for _ in range(12):
        miss = 17.0 - s.freq
        if abs(miss) < .05:
            break
        turn = miss / 1.6 * 360           # по часовой — частота растёт
        drag(circle((.16, -.07, .165), .028, 90, 90 - turn, 60), settle=2)
    frames(45)
    move(cu.root.getRelativePoint(s.ptt, Point3(0, -.032, .055)))
    cu.down()
    frames(45)
    cu.up()


def phone(s):
    click((0, -.04, .2))                        # трубка
    frames(20)
    from closeup_tasks import STOP
    for digit in "17":
        i = "1234567890".index(digit)
        a0 = s.hole_angle(i)
        drag([(.044 * math.cos(math.radians(ang)), -.06, .044 * math.sin(math.radians(ang)))
              for ang in [a0 - k * (a0 - STOP + 4) / 30 for k in range(31)]], settle=40)
    frames(60)


PUZZLE = {"buttons": ["СЕТЬ", "АРХИВ", "РЕЗЕРВ"], "puzzle": ["РЕЗЕРВ", "СЕТЬ", "АРХИВ"]}
ONLY = sys.argv[2:]
_run = run


def run(kind, *args, **kw):
    if not ONLY or kind in ONLY:
        _run(kind, *args, **kw)


run("seal", {}, seal, number="Б-41")
run("recorder", {}, recorder_first, mode="first")
run("recorder", {}, recorder_shift, mode="shift")
run("board", {}, board, variant="first")
run("sensor", {}, sensor)
run("panel", PUZZLE, panel)
run("valve", {}, valve)
run("splice", {"buttons": ["ОБРАТНЫЙ", "ВНУТРЕННИЙ", "НАРУЖНЫЙ"], "puzzle": ["НАРУЖНЫЙ", "ВНУТРЕННИЙ", "ОБРАТНЫЙ"]}, splice)
run("radio", {}, radio)
run("phone", {}, phone)
