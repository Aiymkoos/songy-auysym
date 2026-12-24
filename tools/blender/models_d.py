"""Двор за проходной (финальные сцены): автобус, фонарь, секция забора, створка ворот. Соглашения — см. kit.py."""
import math

from kit import bar, begin, box, cyl, emission, label, loft, pipe, rbar, surface, text, torus

R = math.radians


def _own():
    """Материалы двора: старый бетон, краска автобуса, свет салона."""
    surface("concrete", "#77787a", .92, 0., .3, 60., .35, "#4a4744", dents=.12)
    surface("bus_light", "#a8a59c", .42, 0., .06, 300., .22, "#5a3a28", dents=.10, chips=.6)
    surface("bus_dark", "#5e211d", .42, 0., .06, 300., .25, "#3a2018", dents=.10, chips=.6)
    emission("saloon", "#c98c4c", 3.)
    emission("saloon_dim", "#7a522c", 2.)
    emission("headlight", "#fff0cf", 9.)


def _section(y, half, z0, z1, shrink=1., n=7):
    """Поперечное сечение кузова: прямые борта, крыша скруглена сильно, низ — чуть-чуть."""
    half, mid = half * shrink, (z0 + z1) / 2
    z0, z1 = mid + (z0 - mid) * shrink, mid + (z1 - mid) * shrink
    points = []
    for cx, cz, r, a0 in ((half - .08, z0 + .08, .08, -90), (half - .42, z1 - .42, .42, 0),
                          (-half + .42, z1 - .42, .42, 90), (-half + .08, z0 + .08, .08, 180)):
        for i in range(n):
            a = R(a0 + 90 * i / (n - 1))
            points.append((cx + r * math.cos(a), y, cz + r * math.sin(a)))
    return points


def old_bus():
    """Пригородный автобус 1980-х: длина 7,1 м, перёд к −Y, дверь на стороне −X, в салоне горит свет."""
    _own()
    r = begin("old_bus")
    ends = ((0, .86), (.05, .93), (.14, .975), (.3, 1.))
    ys = [(-3.55 + d, s) for d, s in ends] + [(3.55 - d, s) for d, s in reversed(ends)]
    loft([_section(y, 1.2, .42, 2.95, s) for y, s in ys][::-1], "bus_light", "body")
    for s in (-1, 1):                                   # борт: тёмный низ и молдинги
        box((.03, 6.5, .72), (s * 1.195, 0, .84), "bus_dark", .012, 2, name="skirt")
        for z in (1.21, .5):
            box((.02, 6.52, .035), (s * 1.215, 0, z), "alu", .004, 1, name="trim")
    box((2.1, .03, .5), (0, -3.5, .86), "bus_dark", .012, 2, name="nose")
    box((2.1, .03, .6), (0, 3.5, .86), "bus_dark", .012, 2, name="tail")
    # Окна: светящийся салон, силуэты спинок и рама снаружи.
    door = (-2.55, -1.72)
    for s in (-1, 1):
        x = s * 1.205
        for i in range(6):
            y0, y1 = -2.55 + i * .95, -1.72 + i * .95
            if s < 0 and i == 0:
                continue
            mid, wide = (y0 + y1) / 2, y1 - y0
            box((.012, wide, .78), (x, mid, 1.78), "saloon", 0, 1, name="saloon")
            box((.016, wide, .16), (x, mid, 2.09), "saloon_dim", 0, 1, name="ceiling")
            for shift in (-.2, .22):
                box((.02, .3, .2), (x, mid + shift, 1.46), "black", .004, 1, name="seat")
                cyl(.15, .02, (x, mid + shift, 1.56), "black", 24, (0, R(90), 0), name="seat top")
            for dy in (-wide / 2, wide / 2):
                box((.045, .05, .86), (x + s * .006, mid + dy, 1.78), "bus_light", .008, 1, name="frame")
            for z in (1.37, 2.19):
                box((.045, wide + .05, .05), (x + s * .006, mid, z), "bus_light", .008, 1, name="frame")
            box((.04, wide, .022), (x + s * .006, mid, 1.98), "alu", .003, 1, name="vent")
        for y in (-2.02, 1.98):                         # колёса и арки
            cyl(.47, .03, (s * 1.205, y, .52), "black", 32, (0, R(90), 0), name="arch")
            torus(.35, .115, (s * 1.17, y, .47), "rubber", (0, R(90), 0), 36, 10, name="tyre")
            cyl(.25, .1, (s * 1.21, y, .47), "steel", 24, (0, R(90), 0), .01, name="rim")
            cyl(.09, .16, (s * 1.225, y, .47), "dark_steel", 16, (0, R(90), 0), .01, name="hub")
    # Открытая дверь: светлый проём, ступени, сложенные створки.
    mid, wide = sum(door) / 2, door[1] - door[0]
    box((.02, wide, 1.72), (-1.215, mid, 1.38), "saloon", 0, 1, name="doorway")
    for i, z in enumerate((.56, .86)):
        box((.05, wide, .3), (-1.222, mid, z), "dark_steel" if i else "black", .006, 1, name="step")
    bar((-1.24, mid + .12, .95), (-1.24, mid + .12, 2.15), .014, "chrome", 10, name="rail")
    for y in (door[0] - .02, door[1] + .02):
        box((.36, .035, 1.78), (-1.38, y, 1.36), "bus_dark", .008, 1, name="leaf")
        box((.26, .042, .8), (-1.38, y, 1.75), "black", .004, 1, name="leaf glass")
    # Лоб: два стекла, решётка, фары, бампер, табличка маршрута.
    for s in (-1, 1):
        box((.94, .02, .82), (s * .5, -3.505, 1.82), "saloon_dim", .02, 2, name="windshield")
        box((.5, .03, .3), (s * .5, -3.512, 1.56), "black", .05, 3, name="dash")
        cyl(.13, .05, (s * .78, -3.53, .95), "headlight", 28, (R(90), 0, 0), .01, name="lamp")
        torus(.135, .018, (s * .78, -3.55, .95), "chrome", (R(90), 0, 0), 28, 8, name="lamp ring")
        box((.12, .03, .07), (s * .98, -3.52, 1.18), "plastic_yellow", .01, 2, name="turn")
        box((.1, .03, .2), (s * .95, 3.53, 1.0), "plastic_red", .01, 2, name="tail lamp")
        bar((s * 1.1, -3.4, 2.2), (s * 1.36, -3.62, 2.12), .012, "dark_steel", 8, name="mirror arm")
        box((.05, .1, .26), (s * 1.38, -3.64, 1.98), "black", .012, 2, name="mirror")
        bar((s * .18, -3.53, 1.44), (s * .62, -3.53, 1.86), .008, "black", 8, name="wiper")
    box((.04, .04, .88), (0, -3.51, 1.82), "bus_light", .006, 1, name="post")
    for i in range(6):
        box((.78, .03, .022), (0, -3.525, .78 + i * .055), "alu", .003, 1, name="grille")
    for y in (-3.62, 3.62):
        box((2.3, .1, .16), (0, y, .52), "paint_gray", .03, 3, name="bumper")
    label(.46, .16, (.5, -3.535, 1.34), "#d8d2bc", (R(90), 0, 0), name="route")
    text("17", .13, (.5, -3.54, 1.34), "ink", name="route number")
    label(.5, .12, (0, -3.68, .52), "#d8d2bc", (R(90), 0, 0), name="plate")
    text("KZ 0617", .075, (0, -3.684, .52), "ink", name="plate number")
    for y in (-1.4, .9):
        box((.7, .7, .07), (0, y, 2.98), "bus_light", .02, 2, name="hatch")
    return r


def street_lamp():
    """Бетонная опора с консолью; плафон светит вниз. Вынос лампы — к −Y."""
    _own()
    r = begin("street_lamp")
    cyl(.15, 5.6, (0, 0, 2.8), "concrete", 12, r2=.095, name="post")
    box((.42, .42, .3), (0, 0, .13), "concrete", .03, 2, name="foot")
    for z in (4.9, 5.35):
        torus(.115, .016, (0, 0, z), "dark_steel", (0, 0, 0), 20, 6, name="clamp")
    bar((0, 0, 4.9), (0, -.7, 5.75), .032, "dark_steel", 12, name="arm")
    bar((0, -.7, 5.75), (0, -1.25, 5.85), .032, "dark_steel", 12, name="arm")
    box((.26, .62, .13), (0, -1.5, 5.87), "paint_gray", .045, 3, (R(-6), 0, 0), name="shade")
    box((.19, .5, .04), (0, -1.5, 5.795), "lamp_warm", .015, 2, (R(-6), 0, 0), name="bulb")
    box((.2, .13, .34), (0, -.17, 1.5), "paint_gray", .01, 2, name="box")
    return r


def fence_panel():
    """Бетонная секция забора с ромбами, 3 × 2,5 м, сверху проволока. Лицо к −Y."""
    _own()
    r = begin("fence_panel")
    box((2.94, .1, 2.3), (0, 0, 1.2), "concrete", .015, 2, name="slab")
    for i in range(6):                                  # ромбы — выпуклые четырёхгранники
        for j in range(4):
            cyl(.31, .06, (-1.2 + i * .48, -.075, .42 + j * .5), "concrete", 4, (R(90), 0, 0), .004, name="rhomb", r2=.05)
    box((.2, .24, 2.6), (-1.5, 0, 1.3), "concrete", .02, 2, name="post")
    box((.55, .5, .22), (-1.5, 0, .1), "concrete", .04, 2, name="shoe")
    rbar((-1.5, 0, 2.55), (-1.5, -.28, 2.92), .04, .04, "rust", name="bracket")
    for k in range(3):
        y, z = -.08 - k * .1, 2.64 + k * .13
        bar((-1.5, y, z), (1.5, y, z - .02), .006, "rust", 6, name="wire")
        for i in range(11):
            x = -1.35 + i * .27
            bar((x - .03, y, z - .03), (x + .03, y, z + .03), .004, "rust", 4, name="barb")
    return r


def yard_gate():
    """Створка ворот 2,4 × 2,3 м: рама, раскос, прутья. Петли у x = 0, лицо к −Y."""
    _own()
    r = begin("yard_gate")
    for z in (.18, 1.2, 2.3):
        rbar((0, 0, z), (2.4, 0, z), .06, .06, "paint_gray", name="rail")
    for x in (0, 2.4):
        rbar((x, 0, .15), (x, 0, 2.33), .06, .06, "paint_gray", name="side")
    rbar((.05, 0, .2), (2.35, 0, 1.17), .05, .04, "paint_gray", name="brace")
    for i in range(1, 16):
        bar((i * .15, 0, .2), (i * .15, 0, 2.42), .011, "dark_steel", 8, name="rod")
    box((1.9, .012, .5), (1.2, -.036, .7), "paint_gray", .004, 1, name="sheet")
    label(.5, .5, (1.2, -.05, 1.62), "#8f8a7c", (R(90), 0, 0), name="sign")
    text("17", .3, (1.2, -.056, 1.62), "ink", name="number")
    return r


MODELS = [(f.__name__, f) for f in (old_bus, street_lamp, fence_panel, yard_gate)]
BATCHES = {"yard": (["old_bus", "street_lamp", "fence_panel", "yard_gate"], 2)}
