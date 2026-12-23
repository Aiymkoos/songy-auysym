"""Партия B: ящики, стеллажи, тара, трубы, щитки."""
import math

from kit import (arc, bar, begin, box, cyl, danger, label, lathe, pipe, plane, polygon, rbar, sphere, text, torus,
                 wire, wrap)

R = math.radians


def cardboard_box_01():
    r = begin("cardboard_box_01")
    box((.39, .52, .335), (0, 0, .1675), "cardboard", .007, 2, name="body")
    for s in (-1, 1):
        box((.386, .256, .005), (0, s * .131, .339), "cardboard", .002, 1, (R(-s * 1.6), 0, R(s * .6)), "flap")
        box((.056, .0012, .1), (.004 * s, s * .2606, .285), "tape", 0, 1, (0, R(s * 2), 0), "tape side")
    box((.056, .524, .0015), (0, 0, .3445), "tape", 0, 1, (0, 0, R(.6)), "tape top")
    label(.13, .085, (-.09, -.2612, .2), "#b9b4a2", (R(90), 0, R(0)), "label")
    for i, w in enumerate((.1, .07, .09, .05)):
        box((w, .0008, .005), (-.14 + w / 2, -.2618, .228 - i * .017), "ink", 0, 1, name="print")
    for x in (.07, .125):                       # «верх»: две стрелки
        polygon([(-.018, .012), (.018, .012), (0, .042)], (x, -.2614, .075), "ink", (R(90), 0, 0), "arrow")
        box((.012, .0008, .04), (x, -.2612, .068), "ink", 0, 1, name="arrow stem")
    box((.09, .0008, .004), (.0975, -.2612, .04), "ink", 0, 1, name="arrow base")
    text("17-К", .05, (-.1, -.2614, .08), "ink")
    for s in (-1, 1):                           # ручки-прорези на торцах
        box((.0012, .1, .032), (s * .1956, 0, .235), "black", 0, 1, name="hand hole")
    return r


def wooden_crate_01():
    r = begin("wooden_crate_01")
    for i, z in enumerate((.058, .165, .272)):
        for s in (-1, 1):
            box((.8, .02, .1), (0, s * .187, z), "wood_dark", .004, 2, (0, R((i - 1) * .25 * s), 0), "plank")
            box((.02, .35, .1), (s * .39, 0, z), "wood_dark", .004, 2, name="end plank")
    box((.78, .36, .02), (0, 0, .012), "wood_dark", .003, 1, name="floor")
    for i in range(4):
        box((.815, .099, .018), (0, -.1545 + i * .103, .332), "wood_dark", .004, 2, name="lid plank")
    for sx in (-1, 1):
        for sy in (-1, 1):
            box((.065, .014, .32), (sx * .35, sy * .204, .165), "wood_pine", .003, 1, name="post")
            for z in (.058, .165, .272):
                cyl(.005, .004, (sx * .35 - .015, sy * .2115, z + .02), "steel", 8, (R(90), 0, 0), name="nail")
                cyl(.005, .004, (sx * .35 + .015, sy * .2115, z - .02), "steel", 8, (R(90), 0, 0), name="nail")
        wire(arc((sx * .405, 0, .24), .07, 200, 340, "yz", 8), .009, "rubber", name="rope handle")
    box((.07, .01, .1), (0, -.2, .295), "dark_steel", .003, 1, name="latch plate")
    torus(.018, .004, (0, -.21, .27), "steel", (R(90), 0, 0), 16, 6, "latch ring")
    text("17-К  АРХИВ", .06, (0, -.1985, .165), "stencil")
    return r


def plastic_crate_01():
    """Ящик из-под бутылок: открытый сверху, стенки решёткой."""
    r = begin("plastic_crate_01")
    m = "plastic_red"
    box((.29, .4, .01), (0, 0, .008), m, .002, 1, name="bottom")
    for z, h in ((.02, .04), (.246, .032)):
        for s in (-1, 1):
            box((.298, .012, h), (0, s * .198, z), m, .003, 2, name="belt")
            box((.012, .408, h), (s * .143, 0, z), m, .003, 2, name="belt")
    box((.298, .408, .001), (0, 0, .0145), "black", 0, 1, name="shade")
    for sx in (-1, 1):
        for sy in (-1, 1):
            box((.03, .03, .26), (sx * .134, sy * .189, .13), m, .006, 2, name="corner")
    for s in (-1, 1):
        for i in range(-3, 4):                  # косая решётка торцов и боков
            for q in (-1, 1):
                if abs(i) < 3:
                    rbar((i * .042 - q * .045, s * .199, .035), (i * .042 + q * .045, s * .199, .235), .009, .007, m, .001, "lattice")
                rbar((s * .144, i * .05 - q * .045, .035), (s * .144, i * .05 + q * .045, .165), .009, .007, m, .001, "lattice")
        box((.01, .37, .012), (s * .144, 0, .168), m, .002, 1, name="hand rail")
        box((.008, .15, .05), (s * .146, 0, .115), m, .003, 1, name="plate")
        text("АРХИВ", .034, (s * .1508, 0, .115), "stencil", (R(90), 0, R(90) * s))
    return r


def metal_tool_chest():
    r = begin("metal_tool_chest")
    box((.68, .39, .4), (0, 0, .215), "paint_red", .012, 3, name="body")
    box((.692, .402, .13), (0, 0, .5), "paint_red", .022, 3, name="lid")
    box((.66, .37, .03), (0, 0, .425), "black", 0, 1, name="gap")
    for i, (z, h) in enumerate(((.352, .085), (.254, .085), (.125, .145))):
        for x, w in (((-.165, .31), (.165, .31)) if i == 0 else ((0, .64),)):
            box((w, .014, h), (x, -.198, z), "paint_red", .005, 2, name="drawer")
            box((w * .8, .02, .012), (x, -.212, z + h * .28), "chrome", .004, 2, name="pull")
    for x in (-.2, .2):
        box((.045, .012, .075), (x, -.205, .44), "chrome", .003, 2, name="latch")
        cyl(.008, .012, (x, -.213, .46), "dark_steel", 10, (R(90), 0, 0), name="latch pin")
    box((.12, .004, .035), (0, -.2025, .505), "alu", .001, 1, name="badge")
    text("ЦЕХ 2", .024, (0, -.2055, .505), "ink")
    for s in (-1, 1):
        box((.012, .16, .05), (s * .344, 0, .3), "dark_steel", .003, 1, name="side plate")
        wire(arc((s * .355, 0, .3), .06, 180, 360, "yz", 10), .008, "chrome", name="side handle")
        for y in (-.15, .15):
            box((.05, .05, .02), (s * .3, y, .01), "rubber", .004, 1, name="foot")
    wire([(-.16, 0, .56), (-.15, 0, .605), (-.11, 0, .625), (.11, 0, .625), (.15, 0, .605), (.16, 0, .56)], .011, "chrome", name="top handle")
    return r


def tool_cart():
    r = begin("tool_cart")
    box((1.27, .75, .05), (0, 0, .93), "paint_gray", .008, 2, name="top")
    box((1.2, .68, .04), (0, 0, .2), "paint_gray", .006, 2, name="shelf")
    box((.8, .64, .58), (-.2, 0, .55), "paint_green", .008, 2, name="cabinet")
    for i in range(4):
        box((.74, .012, .12), (-.2, -.325, .3 + i * .14), "paint_green", .004, 1, name="drawer")
        box((.2, .02, .015), (-.2, -.34, .34 + i * .14), "chrome", .003, 1, name="handle")
    for sx in (-1, 1):
        for sy in (-1, 1):
            bar((sx * .58, sy * .3, .1), (sx * .58, sy * .3, .9), .016, "dark_steel", 10, name="post")
            cyl(.07, .04, (sx * .55, sy * .3, .075), "rubber", 20, (0, R(90), 0), name="wheel")
    for s in (-1, 1):
        wire([(s * .6, .38, .93), (s * .6, .48, .95), (s * .6, .48, .75)], .012, "chrome", name="handle")
    return r


def _shelf(name, w, d, h, levels, post, board, brace=True, wear=None):
    r = begin(name)
    for sx in (-1, 1):
        for sy in (-1, 1):
            rbar((sx * (w / 2 - .02), sy * (d / 2 - .02), 0), (sx * (w / 2 - .02), sy * (d / 2 - .02), h), .04, .04, post, .002, name="post")
    for i in range(levels):
        z = .1 + i * (h - .15) / (levels - 1)
        box((w, d, .025), (0, 0, z), board, .003, 1, name="shelf")
    if brace:
        for sy in (-1, 1):
            bar((-w / 2 + .03, sy * (d / 2 - .02), .12), (w / 2 - .03, sy * (d / 2 - .02), h - .1), .008, post, 6, name="brace")
    return r


def worn_metal_rack():
    return _shelf("worn_metal_rack", .92, .6, 1.9, 5, "rust", "dark_steel")


def steel_frame_shelves_01():
    return _shelf("steel_frame_shelves_01", 1.1, .5, 2.14, 5, "paint_blue", "plywood")


def steel_frame_shelves_02():
    return _shelf("steel_frame_shelves_02", .59, .5, 2.14, 5, "paint_gray", "plywood", False)


def hand_truck():
    r = begin("hand_truck")
    for s in (-1, 1):
        bar((s * .22, .45, .0), (s * .22, .42, 1.4), .014, "paint_red", 10, name="rail")
    for z in (.4, .7, 1.0):
        bar((-.22, .43, z), (.22, .43, z), .01, "paint_red", 8, name="crossbar")
    wire([(-.22, .42, 1.4), (-.22, .48, 1.42), (.22, .48, 1.42), (.22, .42, 1.4)], .014, "rubber", name="handle")
    box((.5, .26, .012), (0, .3, .02), "dark_steel", .004, 1, (R(8), 0, 0), name="nose plate")
    for s in (-1, 1):
        cyl(.13, .05, (s * .29, .62, .13), "rubber", 28, (0, R(90), 0), name="wheel")
        cyl(.06, .06, (s * .29, .62, .13), "chrome", 16, (0, R(90), 0), name="hub")
        bar((s * .22, .5, .12), (s * .29, .62, .13), .01, "steel", 8, name="axle")
    return r


def ladder_sectioned_01():
    r = begin("ladder_sectioned_01")
    for i, (w, off) in enumerate(((.6, 0), (.54, .0), (.48, .0))):
        y = i * .06
        z0, z1 = i * .55, i * .55 + 1.0
        for s_ in (-1, 1):
            box((.035, .04, z1 - z0), (s_ * w / 2, y, (z0 + z1) / 2), "alu", .004, 1, name="rail")
        for k in range(4):
            bar((-w / 2, y, z0 + .12 + k * .26), (w / 2, y, z0 + .12 + k * .26), .013, "steel", 8, name="rung")
    return r


def wooden_broom():
    r = begin("wooden_broom")
    bar((0, 0, .12), (0, 0, 1.45), .014, "wood_pine", 10, name="handle")
    box((.28, .05, .1), (0, 0, .1), "wood_pine", .006, 2, name="block")
    box((.46, .06, .18), (0, 0, .0), "plastic_yellow", .01, 2, name="bristles")
    for i in range(7):
        box((.012, .05, .12), (-.2 + i * .066, 0, -.08), "plastic_yellow", .002, 1, name="tips")
    return r


def wooden_bucket_01():
    """Ведро из клёпок: чёрное внутри, два обруча, дужка."""
    r = begin("wooden_bucket_01")
    n = 14
    for i in range(n):
        a = R(i * 360 / n)
        q = .152
        box((2 * q * math.tan(math.pi / n) * 1.06, .016, .36), (q * math.cos(a), q * math.sin(a), .185), "wood_dark", .004, 2, (R(5), 0, a + R(90)), "stave")
    cyl(.135, .02, (0, 0, .03), "wood_dark", 20, name="bottom")
    cyl(.146, .004, (0, 0, .25), "black", 20, name="dark inside")
    for z, q in ((.08, .155), (.29, .1735)):
        pipe(q, .028, .004, (0, 0, z), "dark_steel", 28, name="hoop")
    for s in (-1, 1):
        box((.02, .05, .06), (s * .168, 0, .355), "dark_steel", .003, 1, name="ear")
    wire(arc((0, 0, .36), .168, 0, 180, "xz", 16, ry=.185), .006, "dark_steel", name="handle")
    return r


def metal_jerrycan():
    """Канистра: штампованный крест на боках, тройная ручка, откидная крышка."""
    r = begin("metal_jerrycan")
    box((.345, .15, .37), (0, 0, .187), "paint_red", .035, 4, name="body")
    box((.35, .012, .33), (0, 0, .187), "paint_red", .004, 2, name="weld seam")
    for s in (-1, 1):
        y = s * .0765
        box((.12, .012, .12), (0, y, .187), "paint_red", .005, 2, name="stamp")
        for a, b in (((-.055, .245), (-.12, .315)), ((.055, .245), (.12, .315)), ((-.055, .13), (-.12, .06)), ((.055, .13), (.12, .06))):
            rbar((a[0], y, a[1]), (b[0], y, b[1]), .014, .012, "paint_red", .004, "stamp rib")
        text("20 л", .05, (0, s * .0835, .187), "stencil", (R(90), 0, 0 if s < 0 else R(180)))
    for y in (-.05, 0, .05):                    # тройная ручка
        wire([(-.12, y, .36), (-.115, y, .405), (-.1, y, .42), (.03, y, .42), (.045, y, .405), (.05, y, .36)], .009, "paint_red", name="handle")
    cyl(.03, .05, (.125, 0, .385), "paint_red", 20, (0, R(18), 0), .003, "neck")
    cyl(.038, .022, (.135, 0, .418), "dark_steel", 22, (0, R(18), 0), .004, "cap")
    box((.02, .03, .05), (.165, 0, .395), "dark_steel", .003, 1, (0, R(18), 0), "cap clamp")
    bar((.115, -.045, .4), (.115, .045, .4), .005, "steel", 8, name="cap pin")
    return r


def propane_tank():
    r = begin("propane_tank")
    cyl(.17, .38, (0, 0, .27), "paint_red", 32, name="body")
    for z, s in ((.46, 1), (.08, -1)):
        sphere(.17, (0, 0, z), "paint_red", (1, 1, .55), 32, "dome")
    torus(.12, .012, (0, 0, .5), "paint_red", seg=32, minor=6, name="collar")
    for a in range(4):
        ang = R(a * 90 + 45)
        box((.025, .025, .13), (.14 * math.cos(ang), .14 * math.sin(ang), .06), "paint_red", .003, 1, name="foot")
    torus(.14, .012, (0, 0, .015), "paint_red", seg=32, minor=6, name="foot ring")
    cyl(.035, .06, (0, 0, .545), "brass", 16, name="valve")
    cyl(.05, .012, (0, 0, .58), "paint_yellow", 16, name="wheel")
    label(.1, .06, (0, -.171, .27), "#2a6fb0", (R(90), 0, 0), "sticker")
    return r


def _drum(name, mat, size=(.28, .88), hoops=(.33, .66), fine=0):
    """Бочка: тело вращения с обручами, завальцованными краями и утопленной крышкой."""
    r = begin(name)
    q, h = size
    ribs = [(h * f, .011, .02) for f in hoops]
    if fine:                                    # мелкий гофр между обручами
        zs = [h * (.08 + .84 * i / (fine - 1)) for i in range(fine)]
        ribs += [(z, .004, .011) for z in zs if all(abs(z - h * f) > .04 for f in hoops)]
    prof = [(0, .016), (q - .02, .016), (q - .016, .0), (q, .0), (q + .003, .009), (q, .02)]
    for z, d, w in sorted(ribs):
        prof += [(q, z - w), (q + d, z - w * .35), (q + d, z + w * .35), (q, z + w)]
    prof += [(q, h - .02), (q + .003, h - .009), (q, h), (q - .016, h), (q - .02, h - .016), (0, h - .016)]
    lathe(prof, (0, 0, 0), mat, 44, "body")
    for x, y, rad in ((q * .5, q * .3, .034), (-q * .45, -q * .5, .022)):
        cyl(rad, .014, (x, y, h - .01), "steel", 8, bev=.002, name="bung")
    return r


def Barrel_01():
    r = _drum("Barrel_01", "drum_red", (.272, .87), fine=11)
    for k_, (w, mat) in enumerate(((.25, "ink"), (.2, "plastic_yellow"))):
        wrap(.277, w, lambda t, w=w: w * .87 * (1 - abs(t)), .455 + k_ * .0145, mat, .001 + k_ * .0015, name="hazard")
    polygon([(-.022, -.03), (.022, -.03), (.03, -.005), (.012, .022), (.008, .004), (-.004, .042), (-.012, .008), (-.026, .012), (-.03, -.008)],
            (0, -.2815, .528), "ink", (R(90), 0, 0), "flame")
    wrap(.273, .3, lambda t: .05, .1, "stencil", .001, name="stripe")
    return r


def Barrel_02():
    r = _drum("Barrel_02", "drum_blue", (.236, .88))
    wrap(.237, .26, lambda t: .15, .4, "stencil", .001, name="label")
    for i, w in enumerate((.2, .15, .18, .1)):
        wrap(.239, w, lambda t: .012, .515 - i * .028, "ink", .001, name="print")
    return r


def barrel_03():
    r = _drum("barrel_03", "drum_gray", (.305, .93), (.3, .68))
    wrap(.306, .5, lambda t: .07, .43, "plastic_yellow", .001, name="band")
    return r


def barrel_stove():
    r = _drum("barrel_stove", "drum_gray", (.295, .86))
    box((.2, .02, .24), (0, -.298, .48), "dark_steel", .006, 2, name="door")
    box((.05, .01, .025), (.06, -.312, .48), "chrome", .003, 1, name="latch")
    for s in (-1, 1):
        bar((s * .2, -.15, .0), (s * .2, -.15, .1), .02, "dark_steel", 8, name="leg")
    return r


def portable_generator():
    """Бензогенератор: трубчатая рама, бак сверху, двигатель с рёбрами, щиток с розетками, глушитель."""
    r = begin("portable_generator")
    for s in (-1, 1):
        y = s * .26
        wire([(-.38, y, .06), (-.395, y, .1), (-.395, y, .5), (-.37, y, .545), (.37, y, .545), (.395, y, .5), (.395, y, .1), (.38, y, .06), (-.38, y, .06)], .014, "dark_steel", name="frame")
    for x, z in ((-.395, .3), (.395, .3), (-.3, .055), (.3, .055), (-.37, .545), (.37, .545)):
        bar((x, -.26, z), (x, .26, z), .013, "dark_steel", 10, name="cross")
    for x in (-.28, .28):
        for y in (-.2, .2):
            cyl(.028, .05, (x, y, .025), "rubber", 16, bev=.004, name="foot")
    box((.62, .42, .13), (-.02, 0, .475), "paint_yellow", .035, 4, name="tank")
    box((.63, .43, .01), (-.02, 0, .455), "paint_yellow", .003, 1, name="tank seam")
    cyl(.04, .03, (-.16, 0, .55), "black", 22, bev=.006, name="fuel cap")
    text("АБ-2", .075, (.13, -.2115, .485), "ink")
    # двигатель слева, альтернатор справа
    box((.24, .26, .25), (-.17, 0, .22), "dark_steel", .012, 2, name="engine")
    for i in range(8):
        box((.17, .3, .006), (-.17, 0, .16 + i * .022), "alu", .001, 1, name="fin")
    cyl(.095, .03, (-.17, -.16, .22), "paint_yellow", 28, (R(90), 0, 0), .008, "starter")
    for i in range(10):
        a = R(i * 36)
        box((.007, .004, .035), (-.17 + .06 * math.cos(a), -.1765, .22 + .06 * math.sin(a)), "black", 0, 1, (0, -a + R(90), 0), "starter slot")
    box((.06, .018, .02), (-.17, -.185, .3), "black", .005, 2, name="pull grip")
    cyl(.115, .24, (.1, 0, .2), "alu", 32, (0, R(90), 0), .012, "alternator")
    for i in range(9):
        torus(.116, .004, (.01 + i * .022, 0, .2), "alu", (0, R(90), 0), 28, 5, "alternator rib")
    cyl(.06, .26, (.31, .05, .2), "rust", 22, (R(90), 0, 0), .012, "muffler")
    bar((.31, -.08, .2), (.31, -.13, .16), .016, "rust", 12, name="exhaust")
    box((.3, .03, .1), (.18, -.215, .36), "black", .006, 2, name="panel")
    for x in (.09, .17):
        cyl(.026, .01, (x, -.234, .365), "plastic_white", 22, (R(90), 0, 0), .002, "socket")
        for q in (-1, 1):
            cyl(.004, .002, (x + q * .009, -.24, .365), "ink", 8, (R(90), 0, 0), name="socket hole")
    cyl(.022, .008, (.245, -.234, .37), "stencil", 22, (R(90), 0, 0), .001, "voltmeter")
    box((.002, .001, .016), (.248, -.2385, .376), "plastic_red", 0, 1, (0, R(25), 0), "needle")
    box((.022, .014, .03), (.3, -.236, .365), "plastic_red", .003, 1, name="switch")
    return r


def power_box_01():
    """Щиток с распахнутой дверцей: внутри три ряда автоматов."""
    r = begin("power_box_01")
    for x in (-.146, .166):
        box((.008, .125, .5), (x, -.0125, 0), "paint_gray", .002, 1, name="side")
    for z in (-.246, .246):
        box((.32, .125, .008), (.01, -.0125, z), "paint_gray", .002, 1, name="top")
    box((.31, .008, .49), (.01, .046, 0), "paint_gray", 0, 1, name="back")
    box((.29, .006, .46), (.01, -.005, 0), "enamel_white", .002, 1, name="panel")
    for j, z in enumerate((.135, .0, -.135)):
        box((.262, .004, .075), (.01, -.009, z), "black", .001, 1, name="slot")
        for i in range(9):
            red = j == 2 and i > 5
            box((.025, .03, .066), (-.102 + i * .028, -.024, z), "plastic_white", .002, 1, name="breaker")
            box((.012, .018, .018), (-.102 + i * .028, -.044, z + (.008 if (i * 7 + j * 3) % 5 else -.012)), "plastic_red" if red else "black", .002, 1, name="lever")
        box((.262, .001, .014), (.01, -.0085, z - .052), "paper", 0, 1, name="names")
    # дверца открыта влево: петли у левой стенки
    a = R(63.4)
    ux, uy = -math.cos(a), -math.sin(a)
    mx, my = -.15 + ux * .155, -.075 + uy * .155
    box((.31, .01, .49), (mx, my, 0), "paint_gray", .003, 2, (0, 0, a), "door")
    box((.02, .02, .06), (-.15 + ux * .29 + uy * .012, -.075 + uy * .29 - ux * .012, 0), "black", .003, 1, (0, 0, a), "door lock")
    for z in (-.17, .17):
        cyl(.007, .05, (-.151, -.078, z), "steel", 10, name="hinge")
    for x in (-.08, .0, .08):
        cyl(.011, .05, (x + .01, .0, .262), "black", 10, name="cable")
    return r


def _cabinet(name, w, mat, doors, title):
    """Напольный электрощит: двери на петлях, заклёпки, жалюзи, замок, знак напряжения."""
    r = begin(name)
    box((w, .41, 1.0), (0, .005, .6), mat, .01, 2, name="cabinet")
    box((w + .012, .43, .025), (0, 0, 1.108), mat, .006, 2, name="roof")
    box((w - .03, .37, .1), (0, .01, .05), "dark_steel", .004, 1, name="plinth")
    dw = (w - .03) / doors
    for i in range(doors):
        x = -w / 2 + .015 + dw * (i + .5)
        s = 1 if i < doors / 2 else -1
        box((dw - .008, .014, .93), (x, -.206, .61), mat, .006, 2, name="door")
        for z in (.22, .6, 1.0):
            cyl(.009, .07, (x - s * (dw / 2 - .006), -.214, z), "steel", 10, name="hinge")
        for z in [.18 + .107 * q for q in range(9)]:
            for q in (-1, 1):
                sphere(.0065, (x + q * (dw / 2 - .024), -.2135, z), mat, (1, .6, 1), 8, "rivet")
        for q in range(6):
            box((dw * .55, .01, .011), (x, -.214, .21 + q * .024), mat, .002, 1, (R(-28), 0, 0), "louvre")
        danger(.11, (x, -.2145, .93))
        hx = x + s * (dw / 2 - .045)
        box((.026, .008, .12), (hx, -.216, .6), "steel", .003, 1, name="lock plate")
        box((.014, .03, .075), (hx, -.232, .6), "black", .004, 2, name="lock handle")
    text(title, .06, (0, -.2142 if doors == 1 else -.2142, .76), "stencil")
    return r


def utility_box_01():
    return _cabinet("utility_box_01", .52, "paint_blue", 1, "ЩС-1")


def utility_box_02():
    r = _cabinet("utility_box_02", .92, "paint_green", 2, "")
    text("ЩР", .06, (-.225, -.2142, .76), "stencil")
    text("380 В", .05, (.225, -.2142, .76), "stencil")
    return r


def fire_alarm():
    r = begin("fire_alarm")
    box((.1, .03, .14), (0, 0, 0), "plastic_red", .006, 2, name="box")
    box((.05, .012, .06), (0, -.018, .01), "plastic_white", .003, 1, name="plate")
    box((.012, .012, .05), (0, -.026, -.02), "plastic_white", .002, 1, name="lever")
    cyl(.01, .01, (0, -.02, .05), "chrome", 12, (R(90), 0, 0), name="key")
    return r


def korean_fire_extinguisher_01():
    r = begin("korean_fire_extinguisher_01")
    cyl(.085, .38, (0, 0, .27), "paint_red", 28, bev=.004, name="tank")
    sphere(.085, (0, 0, .46), "paint_red", (1, 1, .5), 28, "shoulder")
    sphere(.085, (0, 0, .08), "paint_red", (1, 1, .4), 28, "base")
    cyl(.04, .06, (0, 0, .53), "chrome", 16, name="valve")
    box((.04, .2, .02), (0, -.07, .6), "paint_red", .004, 1, name="handle")
    box((.02, .14, .015), (0, .04, .62), "paint_red", .004, 1, name="lever")
    cyl(.028, .012, (0, .095, .53), "chrome", 16, (R(90), 0, 0), name="gauge")
    wire([(.05, 0.0, .53), (.12, -.06, .42), (.13, -.12, .3), (.12, -.18, .14)], .012, "rubber", name="hose")
    cyl(.018, .05, (.12, -.18, .12), "black", 12, name="nozzle")
    label(.07, .12, (0, -.0855, .3), "#e8e4d0", (R(90), 0, 0), "label")
    return r


def security_camera_01():
    r = begin("security_camera_01")
    cyl(.06, .34, (0, -.07, .12), "paint_gray", 24, (R(90), 0, 0), .005, name="housing")
    box((.14, .27, .01), (0, -.09, .19), "paint_gray", .003, 1, name="visor")
    cyl(.052, .012, (0, -.245, .12), "black", 24, (R(90), 0, 0), name="lens ring")
    cyl(.034, .012, (0, -.253, .12), "dark_steel", 20, (R(90), 0, 0), name="lens")
    bar((0, .1, .12), (0, .2, .03), .02, "paint_gray", 10, name="arm")
    box((.17, .025, .22), (0, .29, .06), "paint_gray", .005, 1, name="wall plate")
    cyl(.028, .05, (0, .09, .08), "paint_gray", 14, name="joint")
    return r


def modular_pipes():
    r = begin("modular_pipes")
    cyl(.05, 2.0, (0, 0, 1.0), "steel", 20, name="pipe_200cm_metal")
    for z in (.02, 1.0, 1.98):
        torus(.052, .008, (0, 0, z), "dark_steel", seg=20, minor=6, name="pipe_200cm_metal flange")
    cyl(.03, 2.0, (.3, 0, 2.3), "dark_steel", 16, (0, R(90), 0), name="pipe_thin_200cm_metal")
    for x in (-.4, .4):
        torus(.032, .006, (.3 + x, 0, 2.3), "steel", (0, R(90), 0), 16, 6, name="pipe_thin_200cm_metal flange")
    return r


def modular_electric_cables():
    r = begin("modular_electric_cables")
    wire([(0, 0, 0), (0, 0, .5), (.015, 0, .55), (.015, 0, .61)], .008, "black", name="cable_straight_long")
    for z in (.08, .3, .52):
        box((.03, .02, .03), (0, .01, z), "plastic_gray", .003, 1, name="cable_mount")
    box((.07, .02, .14), (-.2, 0, .07), "plastic_white", .004, 1, name="cable_lightswitch")
    box((.03, .008, .05), (-.2, -.012, .08), "plastic_gray", .002, 1, name="cable_lightswitch key")
    return r


def modular_airduct_rectangular_01():
    """Секция оцинкованного короба 0.66 × 1.8 × 0.51: фланцы, зиги, заклёпки, подвес."""
    r = begin("modular_airduct_rectangular_01")
    box((.64, 1.8, .49), (0, 0, .255), "zinc", .006, 2, name="modular_airduct_rectangular_01_tripple_01")
    for y in (-.885, -.015, .015, .885):
        box((.69, .012, .54), (0, y, .255), "zinc", .003, 1, name="duct flange")
    for y in (-.45, .45):                       # зиги крестом: жёсткость листа
        for q in (-1, 1):
            rbar((-.3, y - q * .4, .0095), (.3, y + q * .4, .0095), .012, .006, "zinc", .002, "duct crease")
            for s in (-1, 1):
                rbar((s * .3205, y - .4, .255 - q * .21), (s * .3205, y + .4, .255 + q * .21), .006, .012, "zinc", .002, "duct crease")
    for y in (-.885, 0, .885):
        for x in (-.28, -.14, 0, .14, .28):
            cyl(.009, .045, (x, y, -.004), "steel", 6, (R(90), 0, 0), name="duct bolt")
    box((.74, .035, .012), (0, .45, -.004), "dark_steel", .002, 1, name="duct hanger")
    return r


def _flange(p, rad, axis="z"):
    """Фланец с болтами в точке p поперёк оси трубы."""
    rot = {"z": (0, 0, 0), "x": (0, R(90), 0)}[axis]
    x, y, z = p
    for q in (-.012, .012):
        o = (x, y, z + q) if axis == "z" else (x + q, y, z)
        cyl(rad + .035, .02, o, "dark_steel", 28, rot, .003, "flange")
    for i in range(6):
        a = R(i * 60 + 30)
        u, v = (rad + .021) * math.cos(a), (rad + .021) * math.sin(a)
        o = (x + u, y + v, z) if axis == "z" else (x, y + u, z + v)
        cyl(.008, .062, o, "steel", 6, rot, name="flange bolt")


def modular_industrial_pipes_01():
    """Узел труб у стены: стояк, отвод с вентилем, колена, второй стояк с манометром."""
    r = begin("modular_industrial_pipes_01")
    y = .015
    cyl(.068, 1.95, (-.56, y, -.02), "drum_gray", 28, name="riser")
    cyl(.052, 1.95, (.56, y, -.02), "rust", 24, name="riser 2")
    path = [(-.5, y, .42), (-.02, y, .42)] + [(-.02 + .13 * math.sin(R(a)), y, .29 + .13 * math.cos(R(a))) for a in range(15, 91, 15)]
    path += [(.11, y, -.32)] + [(.24 - .13 * math.cos(R(a)), y, -.32 - .13 * math.sin(R(a))) for a in range(15, 91, 15)] + [(.54, y, -.45)]
    wire(path, .05, "drum_gray", name="branch")
    for z in (-.86, .42 + .16, -.2):
        _flange((-.56, y, z), .068)
    for z in (-.7, .0, .7):
        _flange((.56, y, z), .052)
    _flange((-.4, y, .42), .05, "x")
    _flange((.11, y, .1), .05)
    _flange((.36, y, -.45), .05, "x")
    # вентиль на отводе
    sphere(.08, (-.21, y, .42), "drum_green", (1.15, 1, 1), 22, "valve body")
    for q in (-1, 1):
        cyl(.075, .022, (-.21 + q * .09, y, .42), "drum_green", 22, (0, R(90), 0), .003, "valve collar")
    cyl(.034, .07, (-.21, y - .09, .42), "drum_green", 18, (R(90), 0, 0), .004, "bonnet")
    cyl(.01, .06, (-.21, y - .15, .42), "chrome", 12, (R(90), 0, 0), name="stem")
    torus(.1, .011, (-.21, y - .165, .42), "paint_red", (R(90), 0, 0), 32, 8, "wheel")
    for i in range(5):
        a = R(i * 72 + 18)
        bar((-.21, y - .165, .42), (-.21 + .1 * math.cos(a), y - .165, .42 + .1 * math.sin(a)), .008, "paint_red", 8, name="wheel spoke")
    cyl(.02, .024, (-.21, y - .167, .42), "paint_red", 16, (R(90), 0, 0), .003, "wheel hub")
    # манометр
    bar((.56, y, .32), (.56, y - .1, .32), .011, "brass", 10, name="gauge pipe")
    cyl(.05, .03, (.56, y - .115, .32), "dark_steel", 28, (R(90), 0, 0), .004, "gauge")
    cyl(.043, .002, (.56, y - .1315, .32), "paper", 28, (R(90), 0, 0), name="gauge face")
    for i in range(9):
        a = R(-120 + i * 30)
        box((.0018, .001, .009), (.56 + .034 * math.sin(a), y - .133, .32 + .034 * math.cos(a)), "ink", 0, 1, (0, a, 0), "gauge tick")
    box((.0022, .001, .034), (.548, y - .1335, .33), "plastic_red", 0, 1, (0, R(-50), 0), "gauge needle")
    for x, q in ((-.56, .068), (.56, .052)):    # хомуты к стене
        for z in (-.55, .82):
            torus(q + .004, .009, (x, y, z), "dark_steel", seg=26, minor=6, name="clamp")
            box((.04, .13 - q - y + .06, .03), (x, (y + q + .13) / 2, z), "dark_steel", .003, 1, name="bracket")
    return r


MODELS = [(n, f) for n, f in list(globals().items()) if callable(f) and n[0] != "_" and getattr(f, "__module__", "") == __name__]

BATCHES = {
    "boxes": (["cardboard_box_01", "wooden_crate_01", "plastic_crate_01", "metal_tool_chest", "tool_cart", "hand_truck"], 3),
    "racks": (["worn_metal_rack", "steel_frame_shelves_01", "steel_frame_shelves_02", "ladder_sectioned_01", "wooden_broom"], 5),
    "tanks": (["wooden_bucket_01", "metal_jerrycan", "propane_tank", "Barrel_01", "Barrel_02", "barrel_03", "barrel_stove",
               "portable_generator"], 4),
    "boxes2": (["power_box_01", "utility_box_01", "utility_box_02", "fire_alarm", "korean_fire_extinguisher_01",
                "security_camera_01"], 3),
    "modular": (["modular_pipes", "modular_electric_cables", "modular_airduct_rectangular_01", "modular_industrial_pipes_01"], 2),
}
