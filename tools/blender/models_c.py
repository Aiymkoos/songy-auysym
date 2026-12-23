"""Партия C: электроника, канцелярия, мелкие предметы."""
import math

from kit import (arc, bar, begin, box, cyl, danger, label, lathe, loft, pipe, plane, polygon, rbar, sphere, text, torus,
                 wire, wrap)

R = math.radians


def _face(x, y, z):
    """Ставит тело вращения «лицом» к −Y в точку (x, y, z)."""
    from mathutils import Matrix
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(R(90), 4, "X")


def Television_01():
    """Экран стоит там, где его ждёт игра (world.TV_SCREEN): центр (-.072, лицо, .238), рамка .364 × .296."""
    r = begin("Television_01")
    box((.6, .3, .445), (0, -.085, .2375), "plastic_beige", .022, 4, name="case")
    box((.43, .002, .35), (-.072, -.2355, .238), "black", 0, 1, name="bezel")
    box((.364, .0025, .296), (-.072, -.2357, .238), "screen", 0, 1, name="screen")
    for s in (-1, 1):                           # выпуклая рамка вокруг экрана
        box((.024, .012, .354), (-.072 + s * .198, -.2385, .238), "paint_black", .005, 3, name="frame")
        box((.42, .012, .024), (-.072, -.2385, .238 + s * .165), "paint_black", .005, 3, name="frame")
    box((.115, .003, .37), (.224, -.236, .235), "plastic_gray", .001, 1, name="control panel")
    for i, z in enumerate((.375, .305)):
        cyl(.027, .004, (.224, -.2385, z), "alu", 28, (R(90), 0, 0), name="knob ring")
        cyl(.02, .011, (.224, -.2425, z), "black", 24, (R(90), 0, 0), .002, "knob")
        box((.003, .001, .014), (.224, -.2482, z + .008), "stencil", 0, 1, name="knob mark")
    for i in range(3):
        cyl(.0075, .01, (.194 + i * .03, -.242, .25), "alu", 14, (R(90), 0, 0), .001, "small knob")
    for i in range(9):
        box((.088, .003, .0045), (.224, -.2385, .085 + i * .015), "black", 0, 1, name="speaker slot")
    text("РЕКОРД", .017, (.224, -.238, .43 - .007), "stencil")
    for s in (-1, 1):
        for y in (-.18, .01):
            cyl(.018, .016, (s * .24, y, .008), "rubber", 14, name="foot")
        for i in range(7):
            box((.004, .15, .006), (s * .2995, -.07, .3 + i * .014), "black", 0, 1, name="side vent")
    for i in range(9):
        box((.3, .007, .003), (0, -.16 + i * .018, .4598), "black", 0, 1, name="top vent")
    # кожух кинескопа и задняя стенка
    box((.5, .1, .38), (0, .1, .24), "plastic_gray", .03, 3, name="back cover")
    box((.34, .07, .27), (0, .17, .25), "plastic_gray", .03, 3, name="tube cover")
    box((.16, .035, .13), (0, .2175, .25), "plastic_gray", .02, 3, name="tube neck")
    for s in (-1, 1):
        for i in range(8):
            box((.05, .004, .006), (s * .2, .15, .16 + i * .02), "black", 0, 1, name="back vent")
    box((.1, .003, .04), (-.1, .1515, .085), "paper", 0, 1, name="plate")
    return r


def vintage_radio_transceiver():
    """Рация поста (как на крупном плане): шкала слева, ручка настройки справа, микрофон на подставке."""
    r = begin("vintage_radio_transceiver")
    box((.44, .3, .24), (-.1, -.02, .135), "paint_olive", .012, 3, name="case")
    box((.42, .01, .22), (-.1, -.172, .135), "dark_steel", .004, 2, name="front")
    box((.27, .012, .085), (-.155, -.178, .195), "black", .004, 1, name="dial frame")
    box((.25, .004, .066), (-.155, -.1845, .195), "dial", 0, 1, name="dial")
    for i in range(15):
        box((.0016, .001, .02 if i % 2 == 0 else .011), (-.265 + i * .0157, -.187, .212), "ink", 0, 1, name="tick")
    box((.003, .002, .06), (-.2, -.188, .195), "plastic_red", 0, 1, name="needle")
    cyl(.036, .028, (.05, -.19, .195), "black", 28, (R(90), 0, 0), .004, "tuning knob")
    cyl(.041, .006, (.05, -.18, .195), "alu", 28, (R(90), 0, 0), name="knob ring")
    box((.003, .002, .022), (.05, -.2055, .212), "stencil", 0, 1, name="knob mark")
    for i in range(4):
        cyl(.012, .024, (-.115 + i * .038, -.188, .085), "black", 16, (R(90), 0, 0), .002, "small knob")
    cyl(.018, .024, (.05, -.188, .085), "black", 18, (R(90), 0, 0), .003, "volume")
    for i in range(7):
        box((.09, .004, .004), (-.235, -.178, .05 + i * .011), "black", 0, 1, name="grille")
    text("17-К", .022, (-.1, -.1782, .128), "stencil")
    for s in (-1, 1):
        wire([(-.1 + s * .2, -.18, .06), (-.1 + s * .2, -.215, .075), (-.1 + s * .2, -.215, .2), (-.1 + s * .2, -.18, .215)], .006, "steel", name="guard")
        for y in (-.13, .1):
            cyl(.014, .016, (-.1 + s * .18, y, .008), "rubber", 12, name="foot")
        for i in range(6):
            box((.004, .16, .006), (-.1 + s * .2215, -.02, .09 + i * .018), "black", 0, 1, name="side vent")
    wire([(-.2, -.02, .255), (-.19, -.02, .285), (0, -.02, .285), (.01, -.02, .255)], .007, "black", name="handle")
    cyl(.012, .03, (-.29, .08, .265), "black", 12, name="antenna base")
    bar((-.29, .08, .26), (-.29, .08, .43), .004, "chrome", 8, name="antenna")
    # микрофон на подставке
    cyl(.05, .016, (.19, -.12, .008), "dark_steel", 28, bev=.004, name="mic base")
    bar((.19, -.12, .01), (.19, -.12, .2), .007, "chrome", 10, name="mic stem")
    cyl(.034, .03, (.19, -.13, .225), "black", 24, (R(90), 0, 0), .006, "mic body")
    cyl(.028, .006, (.19, -.147, .225), "steel", 24, (R(90), 0, 0), name="mic grille")
    for i in range(4):
        box((.05, .002, .002), (.19, -.151, .212 + i * .009), "black", 0, 1, name="mic slot")
    wire([(.15 - i * .006, -.09 + .011 * math.cos(i * 1.7), .02 + .011 * math.sin(i * 1.7)) for i in range(20)], .003, "rubber", name="coil cord")
    return r


def vintage_electric_kettle():
    r = begin("vintage_electric_kettle")
    cyl(.115, .22, (0, 0, .13), "chrome", 32, r2=.085, name="body")
    cyl(.09, .03, (0, 0, .255), "chrome", 32, r2=.055, name="shoulder")
    sphere(.025, (0, 0, .285), "black", name="knob")
    pipe(.035, .1, .008, (-.14, 0, .2), "chrome", 16, (0, R(60), 0), r2=.02, name="spout")
    wire(arc((.115, 0, .17), .09, -70, 70, "xz", 12, ry=.1), .012, "black", name="handle")
    cyl(.14, .03, (0, 0, .015), "black", 32, bev=.005, name="base")
    return r


def plastic_thermos():
    r = begin("plastic_thermos")
    cyl(.055, .28, (0, 0, .15), "plastic_green" if False else "paint_green", 28, bev=.004, name="body")
    cyl(.058, .06, (0, 0, .3), "black", 28, name="cap")
    sphere(.058, (0, 0, .3), "black", (1, 1, .35), 28, "cap dome")
    wire([(.055, 0, .26), (.09, 0, .22), (.09, 0, .14), (.055, 0, .1)], .008, "black", name="handle")
    return r


def clipboard():
    r = begin("clipboard")
    box((.23, .34, .012), (0, 0, .006), "wood_pine", .003, 1, name="board")
    box((.2, .3, .002), (0, -.005, .014), "paper", 0, 1, name="sheet")
    box((.12, .03, .014), (0, .155, .019), "chrome", .003, 1, name="clip")
    for i in range(6):
        box((.15, .003, .0015), (0, .1 - i * .035, .0155), "black", 0, 1, name="line")
    return r


def binder_notebook():
    r = begin("binder_notebook")
    box((.29, .2, .03), (-.15, 0, .015), "paint_blue", .006, 2, name="left cover")
    box((.29, .2, .03), (.15, 0, .015), "paint_blue", .006, 2, name="right cover")
    box((.03, .2, .03), (0, 0, .015), "paint_black", .004, 1, name="spine")
    for s in (-1, 1):
        box((.27, .185, .02), (s * .15, 0, .012), "paper", .001, 1, name="pages")
    for i in range(3):
        cyl(.01, .21, (0, .0, .031), "chrome", 8, (R(90), 0, 0), name="ring") if False else None
    return r


def office_notepads():
    r = begin("office_notepads")
    box((1.1, .66, .018), (0, 0, .009), "paper", .002, 1, name="pad")
    box((1.1, .66, .004), (0, 0, .02), "paper", .001, 1, name="top sheet")
    box((1.1, .05, .02), (0, .31, .01), "paint_red", .002, 1, name="binding")
    for i in range(8):
        box((1.0, .004, .001), (0, .24 - i * .065, .0225), "plastic_blue", 0, 1, name="ruled")
    return r


def alarm_clock_01():
    r = begin("alarm_clock_01")
    cyl(.06, .05, (0, 0, .085), "chrome", 32, (R(90), 0, 0), name="body")
    cyl(.052, .012, (0, -.028, .085), "paper", 32, (R(90), 0, 0), name="face")
    cyl(.056, .006, (0, -.034, .085), "glass", 32, (R(90), 0, 0), name="glass")
    box((.003, .004, .04), (0, -.037, .105), "black", 0, 1, name="hour hand", rot=(0, 0, 0))
    box((.002, .004, .05), (.02, -.037, .09), "black", 0, 1, rot=(0, R(60), 0), name="minute hand")
    for i, s in enumerate((-1, 1)):
        sphere(.02, (s * .04, 0, .14), "chrome", (1, .7, .7), 16, "bell")
        bar((s * .045, .0, .11), (s * .06, 0, .0), .004, "chrome", 8, name="leg")
    sphere(.012, (0, .03, .15), "chrome", name="winder")
    return r


def stationery_supplies():
    r = begin("stationery_supplies")
    cyl(.04, .12, (-.08, 0, .06), "metal" if False else "dark_steel", 24, name="pen cup")
    for i, (dx, dy, tilt, col) in enumerate(((-.085, 0, 8, "plastic_red"), (-.07, .01, -10, "plastic_blue"), (-.09, -.01, 4, "black"))):
        bar((-.08 + dx * .2, dy * .2, .09), (-.08 + dx * .2 + math.sin(R(tilt)) * .1, dy * .2, .09 + math.cos(R(tilt)) * .1), .004, col, 8, name="pen")
    box((.1, .06, .022), (.08, 0, .011), "paint_yellow", .003, 1, name="stapler base")
    box((.1, .035, .02), (.08, .0, .03), "paint_black", .005, 1, name="stapler top")
    box((.06, .05, .03), (.17, -.02, .015), "plastic_beige", .005, 1, name="tape")
    return r


def cigarette_pack():
    r = begin("cigarette_pack")
    box((.06, .03, .1), (0, 0, .05), "paint_cream", .002, 1, name="pack")
    box((.06, .0305, .03), (0, 0, .085), "paint_red", .001, 1, name="band")
    box((.05, .031, .002), (0, 0, .072), "chrome", 0, 1, name="foil")
    return r


def cassette_player():
    """Плоский магнитофон на стене: кассета за окном, клавиши, динамик."""
    r = begin("cassette_player")
    box((.13, .04, .232), (0, 0, .118), "plastic_gray", .009, 3, name="body")
    box((.118, .004, .216), (0, -.02, .118), "paint_black", .003, 2, name="face")
    box((.104, .006, .072), (0, -.022, .165), "alu", .003, 2, name="door")
    box((.09, .003, .056), (0, -.0255, .166), "black", .002, 1, name="window")
    box((.078, .002, .042), (0, -.0272, .166), "paper", .001, 1, name="cassette")
    box((.05, .001, .016), (0, -.0285, .163), "ink", 0, 1, name="cassette window")
    for s in (-1, 1):
        cyl(.0075, .002, (s * .019, -.0288, .163), "plastic_white", 12, (R(90), 0, 0), name="reel")
    text("17-К", .011, (0, -.0286, .1785), "ink")
    for i in range(5):
        box((.0185, .014, .02), (-.043 + i * .0215, -.024, .107), "plastic_red" if i == 0 else "alu", .003, 2, name="key")
    for j in range(5):
        for i in range(9 - (j % 2)):
            cyl(.0032, .002, (-.04 + (j % 2) * .005 + i * .01, -.0222, .04 + j * .0095), "black", 6, (R(90), 0, 0), name="speaker hole")
    cyl(.009, .01, (.045, -.024, .217), "alu", 16, (R(90), 0, 0), .001, "volume")
    sphere(.0035, (-.045, -.023, .217), "plastic_red", (1, 1, 1), 10, "record lamp")
    return r


def wall_clock():
    r = begin("wall_clock")
    cyl(.16, .05, (0, 0, 0), "paint_black", 40, (R(90), 0, 0), .005, name="case")
    cyl(.14, .008, (0, -.026, 0), "paper", 40, (R(90), 0, 0), name="face")
    cyl(.15, .006, (0, -.034, 0), "glass", 40, (R(90), 0, 0), name="glass")
    for i in range(12):
        a = R(i * 30)
        box((.006, .002, .02 if i % 3 else .03), (.115 * math.sin(a), -.029, .115 * math.cos(a)), "black", 0, 1, (0, -a, 0), name="tick")
    box((.008, .003, .07), (0, -.031, .035), "black", .001, 1, name="hour hand")
    box((.006, .003, .105), (.04, -.032, .04), "black", .001, 1, (0, R(-35), 0), name="minute hand")
    cyl(.01, .005, (0, -.033, 0), "paint_red", 12, (R(90), 0, 0), name="pin")
    return r


def old_gas_mask():
    """Противогаз на крючке: резиновая маска, очки, гофрированный шланг, коробка фильтра."""
    r = begin("old_gas_mask")
    bar((0, .1, -.05), (0, .0, -.05), .006, "dark_steel", 8, name="hook")
    sphere(.1, (0, .005, -.29), "rubber_olive", (.98, .82, 1.32), 32, "face")
    sphere(.052, (0, -.062, -.372), "rubber_olive", (1.05, 1, .95), 24, "snout")
    box((.026, .03, .09), (0, -.078, -.295), "rubber_olive", .011, 3, (R(-8), 0, 0), "nose")
    for s in (-1, 1):
        rot = (R(90), 0, R(s * 17))
        x, y = s * .042, -.079
        cyl(.034, .016, (x, y + .006, -.262), "dark_steel", 28, rot, .003, "eye frame")
        cyl(.027, .003, (x + s * .001, y - .003, -.262), "paint_black", 28, rot, name="lens")
        torus(.031, .0045, (x, y - .001, -.262), "alu", rot, 28, 6, "eye ring")
        wire([(s * .088, .01, -.25), (s * .075, .05, -.16), (s * .03, .06, -.09), (0, .03, -.046)], .006, "rubber", name="strap")
        wire([(s * .07, .02, -.36), (s * .1, .055, -.27), (s * .06, .07, -.15), (0, .04, -.05)], .005, "rubber", name="strap")
    cyl(.034, .034, (0, -.105, -.398), "dark_steel", 24, (R(52), 0, 0), .003, "outlet")
    n, m, rings = 16, 86, []
    for i in range(m):                          # гофра: радиус чередуется
        t = i / (m - 1)
        x, y, z = .055 * t * t * (3 - 2 * t), -.118 + .05 * t, -.405 - .5 * t
        q = .025 if i % 2 else .019
        rings.append([(x + q * math.cos(2 * math.pi * k / n), y + q * math.sin(2 * math.pi * k / n), z) for k in range(n)])
    loft(rings, "rubber", "hose")
    lathe([(0, -.17), (.05, -.17), (.054, -.165), (.054, -.155), (.05, -.15), (.05, -.03), (.054, -.025), (.054, -.015), (.045, 0), (.026, .008), (.024, .03), (0, .03)],
          (.055, -.066, -.93), "paint_olive", 32, "canister")
    box((.05, .002, .04), (.055, -.1165, -1.02), "paper", 0, 1, name="tag")
    text("ГП-5", .018, (.055, -.118, -1.02), "ink")
    return r


def rubber_boots():
    """Две пары резиновых сапог стоят рядом: 0.89 × 0.26 × 0.37, носками к −Y."""
    r = begin("rubber_boots")
    for i, x in enumerate((-.385, -.255, .255, .385)):
        s = 1 if i % 2 else -1
        top = .365 - .012 * (i % 3)
        lathe([(.044, .07), (.046, .12), (.05, .2), (.058, .3), (.06, top - .012), (.063, top - .01), (.063, top), (.056, top), (.052, top - .06), (0, top - .07)],
              (x, .062, 0), "rubber_olive", 24, "shaft")
        cyl(.05, .003, (x, .062, top - .055), "black", 20, name="dark inside")
        sphere(.052, (x, .062, .075), "rubber_olive", (.98, 1.15, 1.1), 22, "heel")
        sphere(.05, (x + s * .004, -.066, .055), "rubber_olive", (1.02, 1.22, .86), 22, "toe")
        box((.088, .15, .075), (x, 0, .06), "rubber_olive", .03, 4, name="instep")
        box((.094, .235, .018), (x, -.006, .012), "rubber", .008, 3, name="sole")
        box((.084, .06, .02), (x, .078, .01), "rubber", .005, 2, name="heel block")
    return r


def _section(w, d, x, y, z, n=72, fold=0., flat=.55):
    """Горизонтальное сечение ткани: сплюснутый овал w × d (полуразмеры); fold — глубина складок со стороны +Y."""
    ring = []
    for i in range(n):
        a = math.tau * i / n
        c, s = math.cos(a), math.sin(a)
        px, py = w * math.copysign(abs(c) ** flat, c), d * math.copysign(abs(s) ** flat, s)
        if s > 0:
            t = px / w
            py += fold * s * (math.sin(t * 9.4 + 1.) * .6 + math.sin(t * 16.3 + z * 2.) * .4)
        ring.append((x + px, y + py, z))
    return ring


def blue_coat():
    """Синее пальто на спинке кресла modern_arm_chair_01: начало координат и поворот — как у кресла.
    Спина пальто смотрит в +Y, подол почти до пола, из левого кармана выглядывает детская варежка."""
    r = begin("blue_coat")
    body = []
    for z, w, lo, hi, fold in ((.15, .375, .445, .497, .034), (.153, .385, .44, .5, .034), (.24, .375, .443, .498, .03),
                               (.36, .36, .446, .495, .022), (.47, .345, .44, .492, .014), (.52, .34, .3, .492, .011),
                               (.56, .338, .2, .492, .009), (.68, .34, .215, .496, .006), (.8, .346, .235, .5, .005),
                               (.88, .345, .255, .5, .004), (.925, .325, .275, .49, .003), (.955, .27, .3, .478, .001),
                               (.975, .19, .32, .465, 0.), (.985, .11, .345, .45, 0.)):
        body.append(_section(w, (hi - lo) / 2, 0, (lo + hi) / 2, z, fold=fold))
    loft(body, "wool_blue", "body")
    # рукава висят вдоль спинки, внизу отвороты
    for s in (-1, 1):
        path = ((.33, .4, .1, .925, .2), (.375, .415, .078, .885, .6), (.4, .425, .07, .78, .9), (.408, .43, .064, .64, 1.),
                (.402, .435, .06, .5, 1.), (.392, .44, .06, .4, 1.))
        rings = [_section(w, w * (.55 + .1 * k), s * x, y, z, 28, .004, .8) for x, y, w, z, k in path]
        loft(rings[::-1], "wool_blue", "sleeve")
        cuff = [_section(.069 - .004 * (i in (0, 3)), .049 - .003 * (i in (0, 3)), s * (.391 + .002 * i), .44, z, 28, 0., .8)
                for i, z in enumerate((.385, .39, .465, .47))]
        loft(cuff, "wool_blue", "cuff")
        cyl(.04, .002, (s * .391, .44, .3845), "black", 24, name="sleeve inside").scale = (1.2, .8, 1)
        for k in range(2):
            cyl(.009, .006, (s * (.391 + .066), .44 + .03 * k, .43), "black", 14, (0, R(90), 0), .002, "cuff button")
    # воротник: отложной, внутри темно
    neck = ((.2, .1, .958), (.196, .1, .968), (.142, .078, 1.035), (.128, .066, 1.052), (.114, .055, 1.044), (.104, .046, .985))
    loft([_section(w, d, 0, .395, z, 48, 0., .8) for w, d, z in neck], "wool_blue", "collar")
    cyl(.1, .002, (0, .395, .987), "black", 32, name="neck inside").scale = (1, .44, 1)
    box((.045, .006, .02), (0, .345, 1.03), "paper", .001, 1, name="label")
    # хлястик на спине с двумя пуговицами, шов
    box((.34, .012, .05), (0, .505, .66), "wool_blue", .005, 2, name="half belt")
    for s in (-1, 1):
        cyl(.014, .008, (s * .14, .514, .66), "black", 18, (R(90), 0, 0), .003, "button")
    # левый карман и варежка в нём
    box((.15, .016, .055), (.25, .507, .5), "wool_blue", .006, 2, (0, 0, R(-6)), name="pocket flap")
    sphere(.03, (.245, .52, .545), "knit_cream", (1., .42, 1.25), 18, "mitten")
    sphere(.013, (.213, .521, .54), "knit_cream", (.9, .7, 1.5), 12, "mitten thumb")
    box((.052, .024, .02), (.246, .52, .511), "knit_cream", .006, 2, name="mitten cuff")
    return r


def boombox():
    r = begin("boombox")
    box((.7, .15, .34), (0, 0, .175), "plastic_gray", .018, 3, name="body")
    box((.68, .01, .32), (0, -.076, .175), "paint_black", .006, 2, name="front")
    for s in (-1, 1):
        x = s * .235
        lathe([(.122, 0), (.118, .022), (.107, .022), (.104, .012)], (0, 0, 0), "plastic_gray", 36, "ring").matrix_basis = _face(x, -.081, .15)
        lathe([(.108, .017), (.09, .019), (.084, .014), (.035, .002), (.0, .002)], (0, 0, 0), "black", 32, "cone").matrix_basis = _face(x, -.081, .15)
        sphere(.034, (x, -.083, .15), "dark_steel", (1, .5, 1), 18, "dust cap")
        cyl(.03, .012, (x + s * .055, -.083, .305), "dark_steel", 20, (R(90), 0, 0), .002, "tweeter")
    box((.19, .012, .115), (0, -.083, .165), "dark_steel", .005, 2, name="cassette door")
    box((.15, .004, .06), (0, -.0905, .175), "black", .002, 1, name="window")
    for s in (-1, 1):
        cyl(.014, .004, (s * .035, -.093, .175), "plastic_gray", 12, (R(90), 0, 0), name="reel")
    for i in range(6):
        box((.028, .02, .022), (-.0775 + i * .031, -.085, .075), "alu", .003, 1, name="key")
    box((.3, .006, .045), (-.03, -.083, .29), "dial", .001, 1, name="tuner")
    for i in range(16):
        box((.0015, .001, .012 if i % 5 else .024), (-.165 + i * .018, -.0868, .29), "ink", 0, 1, name="tick")
    box((.003, .002, .04), (.02, -.0875, .29), "plastic_red", 0, 1, name="needle")
    for i in range(3):
        cyl(.013, .02, (.15 + i * .036, -.09, .24), "alu", 16, (R(90), 0, 0), .002, "knob")
    # задняя стенка: батарейный отсек, решётки, провод — её видно с дивана
    box((.3, .006, .13), (0, .077, .1), "plastic_gray", .003, 1, name="battery door")
    for s in (-1, 1):
        for i in range(9):
            box((.13, .004, .006), (s * .24, .0762, .09 + i * .02), "black", 0, 1, name="back vent")
    box((.2, .003, .05), (0, .0765, .245), "alu", .001, 1, name="plate")
    wire([(-.31, 0, .3), (-.32, 0, .4), (-.27, 0, .43), (.27, 0, .43), (.32, 0, .4), (.31, 0, .3)], .012, "dark_steel", name="handle")
    bar((.3, .05, .35), (.2, .05, .47), .004, "chrome", 8, name="antenna")
    return r


def korean_public_payphone_01():
    """Таксофон: трубка слева на рычаге, бронированный шнур, клавиши, щель для монет."""
    r = begin("korean_public_payphone_01")
    box((.28, .22, .74), (0, 0, .37), "paint_blue", .018, 3, name="body")
    box((.25, .012, .3), (0, -.113, .53), "alu", .006, 2, name="face plate")
    box((.17, .006, .05), (-.02, -.121, .63), "black", .003, 1, name="display frame")
    box((.15, .003, .034), (-.02, -.1245, .63), "lcd", 0, 1, name="display")
    for i in range(12):
        x, z = -.045 + (i % 3) * .042, .56 - (i // 3) * .04
        box((.03, .012, .027), (x, -.122, z), "steel", .004, 2, name="key")
        text("123456789*0#"[i], .017, (x, -.1285, z), "ink")
    box((.05, .012, .012), (.085, -.12, .56), "black", .002, 1, name="coin slot")
    box((.03, .016, .05), (.085, -.122, .49), "chrome", .004, 1, name="return lever")
    box((.2, .004, .07), (0, -.112, .31), "paper", 0, 1, name="instructions")
    for i in range(4):
        box((.16 - (i % 2) * .04, .001, .005), (-.01, -.1145, .332 - i * .014), "ink", 0, 1, name="print")
    box((.12, .02, .09), (.03, -.112, .18), "dark_steel", .006, 1, name="return cup")
    box((.09, .01, .06), (.03, -.121, .18), "black", .004, 1, name="cup hole")
    cyl(.016, .012, (.1, -.115, .08), "chrome", 16, (R(90), 0, 0), .002, "lock")
    # трубка на рычаге у левого бока
    x = -.19
    box((.05, .05, .03), (-.155, -.06, .56), "chrome", .004, 1, name="hook")
    box((.034, .032, .2), (x, -.09, .5), "black", .012, 3, name="grip")
    for z in (.395, .605):
        cyl(.032, .045, (x, -.105, z), "black", 24, (R(90), 0, 0), .008, "cup")
        cyl(.024, .004, (x, -.129, z), "dark_steel", 20, (R(90), 0, 0), name="cup face")
    wire([(x, -.09, .375), (x - .012, -.09, .28), (x - .02, -.085, .19), (x + .0, -.075, .12), (x + .05, -.06, .1), (-.135, -.05, .14)], .008, "steel", name="cord")
    return r


def WetFloorSign_01():
    r = begin("WetFloorSign_01")
    t = R(14)
    for s in (-1, 1):
        def on(x, z, out=.0):                   # точка на щите: z — вдоль щита от пола
            return (x, s * (.165 - z * math.sin(t) + out * math.cos(t)), z * math.cos(t) + out * math.sin(t))
        tilt = (R(90) - t, 0, 0 if s < 0 else R(180))
        lean = (s * t, 0, 0)
        box((.3, .014, .5), on(0, .37), "plastic_yellow", .006, 2, lean, "panel")
        for x in (-.115, .115):
            box((.07, .014, .13), on(x, .065), "plastic_yellow", .006, 2, lean, "leg")
        box((.09, .016, .026), on(0, .585), "black", .003, 1, lean, "grip hole")
        for k_, (q, mat) in enumerate(((.1, "ink"), (.078, "plastic_yellow"))):
            polygon([(-q, -q * .8), (q, -q * .8), (0, q * .95)], on(0, .4, .0085 + k_ * .001), mat, tilt, "triangle")
        polygon([(-.009, .035), (.009, .035), (.005, -.015), (-.005, -.015)], on(0, .4, .0105), "ink", tilt, "mark")
        polygon([(-.008, -.042), (.008, -.042), (.008, -.027), (-.008, -.027)], on(0, .4, .0105), "ink", tilt, "mark dot")
        text("ОСТОРОЖНО", .036, on(0, .535, .009), "ink", tilt)
        text("СКОЛЬЗКО", .042, on(0, .26, .009), "ink", tilt)
    return r


def drawer_cabinet():
    r = begin("drawer_cabinet")
    box((1.14, .49, 1.88), (0, 0, .94), "paint_gray", .012, 2, name="body")
    for i in range(6):
        z = .2 + i * .3
        box((1.08, .014, .26), (0, -.25, z + .1), "paint_gray", .006, 2, name="drawer")
        box((.22, .02, .02), (0, -.268, z + .2), "chrome", .004, 1, name="handle")
        box((.05, .006, .035), (0, -.262, z + .03), "paper", .001, 1, name="tag")
    return r


def vintage_cabinet_01():
    r = begin("vintage_cabinet_01")
    box((2.02, .67, 2.24), (0, 0, 1.12), "wood_dark", .02, 3, name="body")
    box((2.1, .72, .08), (0, 0, 2.27), "wood_dark", .012, 2, name="cornice")
    box((2.1, .72, .12), (0, 0, .06), "wood_dark", .012, 2, name="plinth")
    for s in (-1, 1):
        box((.94, .02, 1.5), (s * .5, -.345, 1.25), "wood_paint", .01, 2, name="door panel")
        box((.8, .012, 1.36), (s * .5, -.356, 1.25), "glass", .006, 1, name="door glass")
        box((.03, .03, .22), (s * .06, -.36, 1.2), "brass", .005, 1, name="handle")
    for i in range(2):
        box((.9, .02, .36), (-.5 + i * 1.0, -.345, .35), "wood_paint", .01, 2, name="lower panel")
    for i in range(3):
        box((1.9, .5, .025), (0, 0, .85 + i * .42), "wood_pine", .003, 1, name="shelf")
    return r


def metal_trash_can():
    r = begin("metal_trash_can")
    for i, x in enumerate((-.6, 0, .6)):
        cyl(.27, .8, (x, 0, .45), "dark_steel", 28, r2=.255, name="bin")
        cyl(.25, .8, (x, 0, .46), "black", 28, r2=.24, name="inside")
        cyl(.27, .8, (x, 0, .45), "dark_steel", 28, r2=.255, name="bin")
        torus(.27, .012, (x, 0, .85), "steel", seg=28, minor=6, name="rim")
        for z in (.2, .55):
            torus(.263, .007, (x, 0, z), "steel", seg=28, minor=6, name="band")
        wire(arc((x, 0, .8), .1, 20, 160, "xz", 8), .008, "steel", name="handle") if False else None
        cyl(.275, .1, (x + .02, .0, .905), "dark_steel", 28, (R(25), 0, 0), name="lid") if False else None
    return r


def coat_stand():
    """Вешалка-стойка с рабочей курткой: складки к подолу, рукава, воротник, кепка на крючке."""
    r = begin("coat_stand")
    lathe([(0, 0), (.2, 0), (.205, .012), (.19, .022), (.05, .034), (.026, .06), (0, .06)], (0, 0, 0), "dark_steel", 32, "base")
    cyl(.017, 1.74, (0, 0, .9), "dark_steel", 16, name="pole")
    sphere(.028, (0, 0, 1.785), "wood_dark", (1, 1, 1.1), 18, "knob")
    for i in range(6):
        a = R(i * 60 + 15)
        c, s = math.cos(a), math.sin(a)
        wire([(q * c, q * s, z) for q, z in ((.015, 1.66), (.07, 1.67), (.115, 1.7), (.13, 1.745), (.115, 1.765))], .008, "dark_steel", name="hook")
    n, rings = 40, []
    for i in range(23):                         # полы, талия, грудь, плечи, ворот
        t = i / 22
        z = .86 + .76 * t
        w = [.215, .205, .2, .205, .215, .222, .2, .085, .06]
        d = [.085, .08, .075, .078, .082, .08, .07, .062, .052]
        q = t * 8
        j = min(7, int(q))
        ww, dd = (v[j] + (v[j + 1] - v[j]) * (q - j) for v in (w, d))
        fold = .16 * (1 - t) ** 1.3
        ring = []
        for k_ in range(n):
            a = 2 * math.pi * k_ / n
            m = 1 + fold * math.sin(7 * a + 2.2 * t + .8 * math.sin(3 * a)) * (.4 + .6 * abs(math.sin(a)))
            ring.append((ww * m * math.cos(a), -.045 + dd * m * math.sin(a), z + .012 * math.sin(2 * a) * (1 - t)))
        rings.append(ring)
    loft(rings, "fabric_work", "jacket")
    for s in (-1, 1):                           # рукава висят, чуть согнуты
        rings = []
        for i in range(19):
            t = i / 18
            x, y, z = s * (.262 - .072 * t ** 2.2), -.045 - .05 * math.sin((1 - t) * 1.6), .90 + .6 * t
            q = (.046 + .02 * t) * (1 + .07 * math.sin(t * 34 + s))
            rings.append([(x + q * math.cos(2 * math.pi * k_ / 18), y + q * 1.05 * math.sin(2 * math.pi * k_ / 18), z) for k_ in range(18)])
        loft(rings, "fabric_work", "sleeve")
        torus(.05, .009, (s * .262, -.095, .905), "fabric_work", seg=20, minor=6, name="cuff")
        box((.085, .006, .1), (s * .1, -.128, 1.04), "fabric_work", .006, 2, (R(-3), 0, 0), "pocket")
        box((.09, .008, .03), (s * .1, -.131, 1.095), "fabric_work", .004, 2, name="pocket flap")
        rbar((s * .012, -.112, 1.585), (s * .085, -.105, 1.5), .06, .012, "fabric_work", .005, "collar")
    box((.075, .004, .035), (-.1, -.129, 1.37), "stencil", .001, 1, name="badge")
    text("17-К", .024, (-.1, -.1318, 1.37), "ink")
    for i in range(5):
        cyl(.008, .005, (.004, -.128 + .003 * i, .98 + i * .11), "black", 12, (R(90), 0, 0), name="button")
    # кепка на соседнем крючке
    sphere(.095, (.1, .1, 1.76), "fabric_gray", (1, 1.1, .55), 24, "cap")
    box((.12, .09, .008), (.135, .185, 1.735), "fabric_gray", .003, 2, (R(-18), 0, R(-25)), "peak")
    return r


def side_table_01():
    r = begin("side_table_01")
    box((.55, .45, .035), (0, 0, .52), "wood_dark", .01, 2, name="top")
    box((.5, .4, .06), (0, 0, .47), "wood_dark", .006, 1, name="apron")
    for sx in (-1, 1):
        for sy in (-1, 1):
            bar((sx * .2, sy * .16, 0), (sx * .24, sy * .2, .5), .02, "wood_dark", 12, name="leg")
    box((.42, .34, .02), (0, 0, .15), "wood_dark", .004, 1, name="shelf")
    return r


def mantel_clock_01():
    r = begin("mantel_clock_01")
    box((.34, .12, .035), (0, 0, .0175), "wood_dark", .006, 2, name="base")
    box((.28, .1, .1), (0, 0, .085), "wood_dark", .012, 3, name="case")
    cyl(.062, .1, (0, 0, .13), "wood_dark", 28, (R(90), 0, 0), name="arch")
    cyl(.055, .008, (0, -.052, .12), "paper", 28, (R(90), 0, 0), name="face")
    cyl(.058, .006, (0, -.058, .12), "glass", 28, (R(90), 0, 0), name="glass")
    box((.004, .003, .035), (0, -.058, .135), "black", 0, 1, name="hand")
    box((.003, .003, .045), (.018, -.059, .125), "black", 0, 1, (0, R(-50), 0), name="hand 2")
    box((.1, .004, .04), (0, -.054, .05), "brass", .001, 1, name="plate")
    return r


def Megaphone_01():
    r = begin("Megaphone_01")
    pipe(.15, .22, .006, (0, -.04, 0), "paint_red", 32, (R(90), 0, 0), r2=.06, name="horn")
    cyl(.06, .08, (0, .1, 0), "paint_red", 24, (R(90), 0, 0), name="mouth")
    cyl(.05, .1, (0, .18, -.02), "black", 20, (R(90), 0, 0), name="grip") if False else None
    box((.04, .06, .12), (0, .06, -.1), "black", .008, 2, name="handle")
    cyl(.07, .02, (0, .15, 0), "black", 24, (R(90), 0, 0), name="mouthpiece")
    torus(.15, .008, (0, -.15, 0), "chrome", (R(90), 0, 0), 32, 6, name="rim")
    return r


def old_tyre():
    r = begin("old_tyre")
    torus(.25, .08, (0, 0, 0), "rubber", (R(90), 0, 0), 40, 10, name="tyre")
    pipe(.17, .12, .01, (0, 0, 0), "dark_steel", 28, (R(90), 0, 0), name="rim") if False else None
    cyl(.17, .1, (0, 0, 0), "dark_steel", 28, (R(90), 0, 0), name="rim disc")
    return r


def rollershutter_door():
    """Деталь рольставни как в старой модели: 1.08 × 0.3 × 2.4, лицо к −Y, спина у плоскости y = 0."""
    r = begin("rollershutter_door")
    for i in range(24):
        box((1.0, .03, .095), (0, -.04, .05 + i * .095), "paint_gray", .003, 1, name="slat")
    box((1.08, .3, .14), (0, -.15, 2.33), "dark_steel", .01, 2, name="box")
    for s_ in (-1, 1):
        box((.09, .2, 2.4), (s_ * .495, -.1, 1.2), "dark_steel", .008, 2, name="guide")
    box((.28, .04, .05), (0, -.075, .1), "black", .006, 1, name="handle")
    return r


MODELS = [(n, f) for n, f in list(globals().items()) if callable(f) and n[0] != "_" and getattr(f, "__module__", "") == __name__]

BATCHES = {
    "extra": (["drawer_cabinet", "vintage_cabinet_01", "metal_trash_can", "rollershutter_door"], 4),
    "extra2": (["side_table_01", "mantel_clock_01", "Megaphone_01", "old_tyre"], 4),
    "tech": (["Television_01", "vintage_radio_transceiver", "boombox", "cassette_player", "korean_public_payphone_01",
              "alarm_clock_01", "wall_clock", "vintage_electric_kettle"], 4),
    "small": (["plastic_thermos", "clipboard", "binder_notebook", "office_notepads", "stationery_supplies", "cigarette_pack",
               "old_gas_mask", "rubber_boots", "WetFloorSign_01"], 3),
    "coat": (["blue_coat"], 1),
}
