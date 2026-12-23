"""Партия A: светильники и мебель."""
import math

from kit import (arc, bar, begin, box, cyl, danger, label, lathe, pipe, plane, polygon, rbar, sphere, text, torus,
                 wire, wrap)

R = math.radians


# ------------------------------------------------------------------ светильники
def mounted_fluorescent_lights():
    r = begin("mounted_fluorescent_lights")
    box((.91, .65, .03), (0, 0, -.015), "plastic_white", .006, 2, name="tray")
    box((.88, .62, .004), (0, 0, -.032), "enamel_white", .002, 1, name="reflector")
    for y in (-.17, .17):
        cyl(.0125, .84, (0, y, -.0275), "lamp_white", 20, (0, R(90), 0), name="tube")
        for x in (-.44, .44):
            box((.035, .05, .014), (x, y, -.033), "plastic_white", .002, 1, name="holder")
    box((.9, .08, .012), (0, 0, -.034), "steel", .002, 1, name="strip")
    return r


def hanging_industrial_lamp():
    """Цеховой «колокол»: кабель, литой корпус, эмалированный отражатель, решётка."""
    r = begin("hanging_industrial_lamp")
    cyl(.007, .96, (0, 0, -.46), "black", 8, name="cable")
    lathe([(0, .02), (.05, .02), (.05, 0), (.012, -.03), (0, -.03)][::-1], (0, 0, 0), "dark_steel", 20, "rose")
    torus(.022, .005, (0, 0, -.955), "steel", (R(90), 0, 0), 16, 6, "hook")
    lathe([(0, -1.17), (.095, -1.17), (.105, -1.15), (.105, -1.09), (.085, -1.07), (.08, -1.03), (.045, -.99), (.03, -.97), (0, -.97)],
          (0, 0, 0), "paint_olive", 28, "housing")
    for i in range(8):
        a = R(i * 45)
        box((.006, .03, .07), (.1 * math.cos(a), .1 * math.sin(a), -1.12), "paint_olive", .001, 1, (0, 0, a + R(90)), "fin")
    lathe([(.262, -1.30), (.268, -1.305), (.266, -1.29), (.235, -1.245), (.17, -1.2), (.1, -1.165)], (0, 0, 0), "paint_olive", 40, "shade out")
    lathe([(.098, -1.17), (.165, -1.206), (.23, -1.25), (.26, -1.298)], (0, 0, 0), "enamel_white", 40, "shade in")
    sphere(.062, (0, 0, -1.235), "lamp_warm", (1, 1, 1.2), 20, "bulb")
    for i in range(6):
        a = R(i * 60)
        wire([(.255 * math.cos(a), .255 * math.sin(a), -1.3), (.17 * math.cos(a), .17 * math.sin(a), -1.328), (0, 0, -1.34)], .0035, "steel", name="cage")
    for q, z in ((.17, -1.328), (.085, -1.336)):
        torus(q, .0035, (0, 0, z), "steel", seg=28, minor=5, name="cage ring")
    return r


def caged_hanging_light():
    """Подвал: корыто с двумя трубками на цепях, снизу решётка."""
    r = begin("caged_hanging_light")
    for s in (-1, 1):
        for i in range(17):
            torus(.014, .0035, (s * .42, 0, -.018 - i * .032), "steel", (R(90), 0, R(90) * (i % 2)), 10, 5, "chain")
        box((.07, .07, .008), (s * .42, 0, -.004), "dark_steel", .002, 1, name="rose")
        box((.03, .3, .13), (s * .565, 0, -.65), "paint_olive", .006, 2, name="end cap")
    box((1.12, .12, .05), (0, 0, -.585), "paint_olive", .008, 2, name="ballast")
    for s in (-1, 1):
        box((1.12, .15, .006), (0, s * .1, -.633), "paint_olive", .002, 1, (R(s * -24), 0, 0), "reflector out")
        box((1.10, .145, .004), (0, s * .1, -.639), "enamel_white", .001, 1, (R(s * -24), 0, 0), "reflector in")
        cyl(.019, 1.06, (0, s * .055, -.675), "lamp_white", 14, (0, R(90), 0), name="tube")
        for q in (-1, 1):
            cyl(.021, .03, (q * .535, s * .055, -.675), "steel", 14, (0, R(90), 0), name="socket")
    for i in range(9):
        x = -.5 + i * .125
        wire([(x, -.15, -.665), (x, -.13, -.725), (x, 0, -.745), (x, .13, -.725), (x, .15, -.665)], .0035, "steel", name="cage")
    for y, z in ((-.13, -.725), (0, -.745), (.13, -.725)):
        bar((-.55, y, z), (.55, y, z), .0035, "steel", 6, name="cage long")
    return r


def industrial_wall_lamp():
    """Настенный плафон под решёткой: 0.27 × 0.14 × 0.43, спина у y = 0, свет к −Y."""
    r = begin("industrial_wall_lamp")
    for k_, (w, h, y) in enumerate(((.13, .205, -.012), (.118, .19, -.034))):
        polygon([(p[0], p[2]) for p in arc((0, 0, 0), w, 0, 350, "xz", 27, ry=h)], (0, y - .012, 0), "dark_steel", (R(90), 0, 0), "base")
        wire(arc((0, y, 0), w, 0, 350, "xz", 27, ry=h), .012, "dark_steel", True, "base rim")
    sphere(.098, (0, -.05, 0), "lamp_warm", (1, .66, 1.72), 24, "glass bowl")
    for x in (-.05, .05):
        wire([(x, -.05 - .078 * math.cos(R(a)), .18 * math.sin(R(a))) for a in range(-90, 91, 15)], .0055, "dark_steel", name="guard v")
    for z in (-.09, 0, .09):
        q = .112 * math.sqrt(1 - (z / .2) ** 2)
        wire([(q * math.sin(R(a)), -.045 - .085 * math.sqrt(1 - (z / .22) ** 2) * math.cos(R(a)), z) for a in range(-90, 91, 15)], .0055, "dark_steel", name="guard h")
    for z in (-.205, .205):
        cyl(.016, .02, (0, -.02, z), "steel", 6, (R(90), 0, 0), name="bolt")
    cyl(.014, .04, (0, -.022, .195), "black", 12, name="gland")
    return r


def desk_lamp_arm_01():
    r = begin("desk_lamp_arm_01")
    cyl(.09, .03, (0, .22, .015), "paint_black", 32, bev=.006, name="base")
    cyl(.03, .05, (0, .22, .05), "paint_black", 16, name="post")
    a, b, c = (0, .22, .07), (0, .05, .46), (0, -.2, .72)
    for dx in (-.012, .012):
        bar((dx, *a[1:]), (dx, *b[1:]), .0065, "steel", 8, name="arm low")
        bar((dx, *b[1:]), (dx, *c[1:]), .0065, "steel", 8, name="arm up")
    for p in (a, b, c):
        cyl(.022, .045, p, "paint_black", 16, (0, R(90), 0), name="joint")
    wire(arc((0, .13, .3), .07, 200, 330, "yz", 10), .0025, "steel", name="spring")
    cyl(.013, .05, (0, -.2, .735), "paint_black", 12, name="neck")
    pipe(.09, .12, .004, (0, -.25, .68), "paint_black", 28, (R(25), 0, 0), r2=.03, name="shade")
    sphere(.032, (0, -.245, .665), "lamp_warm", name="bulb")
    cyl(.014, .05, (0, .22, .018), "chrome", 12, name="switch")
    return r


def vintage_flashlight():
    r = begin("vintage_flashlight")
    cyl(.028, .17, (0, .03, .06), "paint_olive", 24, (R(90), 0, 0), .003, name="body")
    cyl(.06, .08, (0, -.11, .06), "brass", 28, (R(90), 0, 0), .004, r2=.032, name="head")
    cyl(.052, .008, (0, -.153, .06), "glass", 28, (R(90), 0, 0), name="lens")
    cyl(.05, .012, (0, -.145, .06), "chrome", 28, (R(90), 0, 0), name="bezel")
    cyl(.03, .02, (0, .125, .06), "steel", 20, (R(90), 0, 0), .004, name="cap")
    box((.022, .03, .016), (0, .0, .092), "black", .003, 2, name="switch")
    wire(arc((0, .15, .06), .03, 90, 450, "xz", 16), .004, "steel", name="ring")
    return r


# ------------------------------------------------------------------ мебель
def metal_office_desk():
    r = begin("metal_office_desk")
    box((2.0, .95, .04), (0, 0, .77), "wood_dark", .006, 2, name="top")
    box((1.98, .93, .012), (0, 0, .745), "paint_green", .003, 1, name="apron")
    for s in (-1, 1):
        x = s * .72
        box((.5, .85, .72), (x, 0, .36), "paint_green", .006, 2, name="pedestal")
        for i in range(3):
            z = .13 + i * .22
            box((.44, .014, .19), (x, -.43, z + .01), "paint_green", .004, 2, name="drawer")
            box((.12, .02, .016), (x, -.447, z + .06), "chrome", .003, 1, name="handle")
            box((.03, .004, .03), (x + .14, -.44, z - .02), "black", .001, 1, name="lock")
        box((.52, .87, .03), (x, 0, .015), "paint_black", .004, 1, name="plinth")
    box((.9, .02, .5), (0, .4, .5), "paint_green", .004, 1, name="modesty")
    box((.9, .4, .035), (0, -.28, .715), "paint_black", .004, 1, name="tray")
    return r


def modern_arm_chair_01():
    r = begin("modern_arm_chair_01")
    box((.56, .56, .13), (0, -.02, .42), "fabric_green", .045, 4, name="seat")
    box((.6, .13, .55), (0, .35, .66), "fabric_green", .05, 4, (R(-10), 0, 0), name="back")
    for s in (-1, 1):
        box((.13, .62, .27), (s * .345, 0, .56), "fabric_green", .04, 4, name="arm")
        box((.14, .5, .025), (s * .345, -.02, .705), "wood_dark", .006, 2, name="arm top")
        for sy in (-1, 1):
            bar((s * .3, sy * .26, .0), (s * .34, sy * .3, .36), .02, "wood_dark", 12, name="leg")
    box((.6, .6, .03), (0, -.02, .35), "wood_dark", .004, 1, name="frame")
    return r


def SchoolChair_01():
    r = begin("SchoolChair_01")
    for s in (-1, 1):
        bar((s * .26, -.22, 0), (s * .26, -.22, .44), .011, "dark_steel", 10, name="front leg")
        bar((s * .26, .26, 0), (s * .26, .26, .44), .011, "dark_steel", 10, name="rear leg")
        bar((s * .26, .26, .44), (s * .26, .32, 1.0), .011, "dark_steel", 10, name="rear post")
        bar((s * .26, -.22, .44), (s * .26, .26, .44), .011, "dark_steel", 10, name="seat rail")
    bar((-.26, -.22, .2), (.26, -.22, .2), .009, "dark_steel", 8, name="stretcher f")
    bar((-.26, .26, .2), (.26, .26, .2), .009, "dark_steel", 8, name="stretcher r")
    box((.54, .54, .022), (0, .02, .455), "plywood", .008, 2, name="seat")
    box((.5, .018, .22), (0, .31, .75), "plywood", .008, 2, (R(-8), 0, 0), name="back")
    return r


def SchoolDesk_01():
    r = begin("SchoolDesk_01")
    box((.7, .5, .025), (0, 0, .75), "plywood", .008, 2, (R(5), 0, 0), name="top")
    for s in (-1, 1):
        bar((s * .3, -.2, 0), (s * .3, -.2, .73), .012, "dark_steel", 10, name="leg")
        bar((s * .3, .2, 0), (s * .3, .2, .73), .012, "dark_steel", 10, name="leg")
        bar((s * .3, -.2, .3), (s * .3, .2, .3), .01, "dark_steel", 8, name="rail")
    box((.62, .36, .02), (0, 0, .3), "plywood", .006, 1, name="shelf")
    box((.7, .03, .04), (0, -.24, .79), "plywood", .004, 1, name="lip")
    return r


def metal_stool_01():
    r = begin("metal_stool_01")
    cyl(.175, .035, (0, 0, .85), "paint_black", 32, bev=.008, name="seat")
    for i in range(3):
        a = R(i * 120 + 90)
        bar((.12 * math.cos(a), .12 * math.sin(a), .84), (.17 * math.cos(a), .17 * math.sin(a), 0), .013, "dark_steel", 10, name="leg")
        cyl(.02, .015, (.17 * math.cos(a), .17 * math.sin(a), .008), "rubber", 12, name="foot")
    torus(.14, .008, (0, 0, .36), "dark_steel", seg=32, minor=6, name="ring")
    return r


def painted_wooden_bench():
    r = begin("painted_wooden_bench")
    for i in range(3):
        box((1.16, .13, .03), (0, -.15 + i * .14, .46), "wood_paint", .006, 2, name="seat plank")
    for i in range(3):
        box((1.12, .02, .12), (0, .2, .6 + i * .13), "wood_paint", .005, 2, (R(-8), 0, 0), name="back plank")
    for s in (-1, 1):
        box((.05, .45, .045), (s * .54, 0, .42), "wood_paint", .005, 2, name="side rail")
        box((.05, .05, .46), (s * .54, -.19, .23), "wood_paint", .005, 2, name="front leg")
        box((.05, .05, .88), (s * .54, .21, .44), "wood_paint", .005, 2, (R(-4), 0, 0), name="rear leg")
    return r


def Rockingchair_01():
    r = begin("Rockingchair_01")
    for s in (-1, 1):
        wire(arc((s * .3, 0, .62), .72, 238, 302, "yz", 20, ry=.72), .02, "wood_dark", name="rocker")
        bar((s * .3, -.28, .17), (s * .3, -.2, .46), .022, "wood_dark", 10, name="front leg")
        bar((s * .3, .3, .15), (s * .3, .28, .44), .022, "wood_dark", 10, name="rear leg")
        bar((s * .3, .28, .44), (s * .3, .34, .98), .022, "wood_dark", 10, name="post")
        bar((s * .3, -.2, .46), (s * .3, -.18, .64), .018, "wood_dark", 10, name="arm post")
        bar((s * .3, -.2, .66), (s * .3, .28, .62), .022, "wood_dark", 10, name="arm")
    box((.6, .5, .04), (0, .02, .46), "wood_dark", .008, 2, name="seat")
    for i in range(5):
        box((.05, .015, .42), (-.24 + i * .12, .32, .76), "wood_dark", .004, 1, (R(-8), 0, 0), name="slat")
    box((.64, .03, .06), (0, .33, .98), "wood_dark", .005, 1, name="top rail")
    return r


def wheelchair_01():
    r = begin("wheelchair_01")
    for s in (-1, 1):
        x, f = s * .34, s * .24
        torus(.3, .016, (x, .15, .31), "rubber", (0, R(90), 0), 44, 8, "tyre")
        torus(.285, .008, (x, .15, .31), "chrome", (0, R(90), 0), 40, 6, "wheel rim")
        torus(.255, .007, (x + s * .045, .15, .31), "chrome", (0, R(90), 0), 36, 6, "push rim")
        cyl(.035, .07, (x, .15, .31), "chrome", 16, (0, R(90), 0), .004, "hub")
        for i in range(14):
            a = R(i * 360 / 14)
            bar((x + (.02 if i % 2 else -.02), .15 + .03 * math.cos(a), .31 + .03 * math.sin(a)), (x, .15 + .285 * math.cos(a), .31 + .285 * math.sin(a)), .003, "steel", 5, name="spoke")
        for p, q in (((f, -.26, .5), (f, .36, .5)), ((f, -.26, .24), (f, .36, .24)), ((f, .36, .1), (f, .36, .98)), ((f, -.26, .16), (f, -.26, .5)),
                     ((f, -.26, .5), (f, -.4, .3)), ((f, -.4, .3), (f, -.52, .1)), ((f, -.22, .5), (f, -.22, .7)), ((f, -.22, .7), (f, .34, .7)), ((f, .36, .98), (f, .48, 1.0))):
            bar(p, q, .013, "chrome", 10, name="frame")
        bar((f, .4, .988), (f, .49, 1.003), .018, "rubber", 12, name="handle")
        box((.05, .34, .03), (f, .06, .725), "rubber", .01, 2, name="armrest")
        box((.012, .4, .16), (f, .08, .61), "fabric_blue", .003, 1, name="side panel")
        box((.17, .15, .014), (s * .145, -.54, .09), "dark_steel", .004, 1, (R(-14), 0, 0), "footplate")
        torus(.07, .016, (f, -.26, .086), "rubber", (0, R(90), 0), 22, 7, "caster")
        cyl(.05, .014, (f, -.26, .086), "plastic_gray", 16, (0, R(90), 0), name="caster disc")
        for q in (-1, 1):
            box((.004, .03, .12), (f + q * .024, -.26, .13), "chrome", .001, 1, name="fork")
        bar((-f, .05 + s * .012, .245), (f, .05 + s * .012, .48), .012, "chrome", 10, name="x brace")
    box((.45, .5, .03), (0, .06, .515), "fabric_blue", .012, 3, name="seat")
    box((.45, .026, .42), (0, .372, .76), "fabric_blue", .012, 3, (R(-3), 0, 0), "back")
    for z in (.64, .88):
        box((.452, .03, .012), (0, .37, z), "black", .003, 1, (R(-3), 0, 0), "seam")
    return r


MODELS = [(n, f) for n, f in list(globals().items()) if callable(f) and n[0] != "_" and f.__module__ == __name__
          and n not in ("arc", "bar", "begin", "box", "cyl", "pipe", "plane", "rbar", "sphere", "torus", "wire", "M")]
