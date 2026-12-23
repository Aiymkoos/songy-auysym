"""Текстуры для катушечного магнитофона (запуск обычным Python с Pillow):
    python tools/blender/reel_textures.py qa/blender/tex
Рисует надписи верхней панели и шкалы стрелочных индикаторов."""
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "qa/blender/tex")
OUT.mkdir(parents=True, exist_ok=True)
ARIAL, ARIAL_B = "C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"
INK = (236, 233, 222, 255)
RED = (214, 52, 40, 255)

# ---------- верхняя панель: 0.40 × 0.32 м, 5000 пикс/м ----------
PPM, W, H = 5000, 2000, 1600
img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(img)


def px(x, y):
    return ((x + .2) * PPM, (.16 - y) * PPM)


def font(size_m, bold=False):
    return ImageFont.truetype(ARIAL_B if bold else ARIAL, max(8, int(size_m * PPM)))


def text(x, y, s, size=.0045, bold=False, color=INK, anchor="mm"):
    d.text(px(x, y), s, font=font(size, bold), fill=color, anchor=anchor)


# рамка панели
d.rounded_rectangle([*px(-.192, .152), *px(.192, -.152)], radius=24, outline=INK, width=4)
# фирменная надпись
text(0, .138, "КАТУШКА-17", .0095, True)
text(0, .122, "МАГНИТОФОН  ·  ПОСТ 17", .0042)
d.line([*px(-.05, .130), *px(.05, .130)], fill=INK, width=2)
# надписи у катушек
text(-.105, .150, "ПОДАЧА", .0036)
text(.105, .150, "ПРИЁМ", .0036)
for cx in (-.105, .105):
    for k in range(3):                      # стрелки направления
        a = math.radians(90 + k * 120 + 30)
        x0, y0 = cx + .0925 * math.cos(a), .068 + .0925 * math.sin(a)
        d.regular_polygon((*px(x0, y0), 9), 3, rotation=math.degrees(a) + (0 if cx < 0 else 180), fill=INK)
# головки
text(-.032, -.0155, "СТИР.", .0030)
text(0, -.0155, "ЗАП.", .0030)
text(.032, -.0155, "ВОСП.", .0030)
# ручки: шкалы и подписи
KNOBS = [(-.15, "ГРОМКОСТЬ"), (-.095, "УРОВЕНЬ ЗАП."), (.105, "ТОН"), (.15, "СКОРОСТЬ")]
for kx, label in KNOBS:
    ky = -.128
    for i in range(11):
        a = math.radians(225 - i * 27)
        long = i % 5 == 0
        r0, r1 = .0235, .0275 if long else .0262
        d.line([*px(kx + r0 * math.cos(a), ky + r0 * math.sin(a)), *px(kx + r1 * math.cos(a), ky + r1 * math.sin(a))],
               fill=RED if i >= 9 else INK, width=4 if long else 2)
        if long:
            text(kx + .0325 * math.cos(a), ky + .0325 * math.sin(a), str(i), .0034)
    text(kx, ky - .037, label, .0032, True)
# клавиши: символы над ними
KEYS = [-.035, -.012, .011, .034, .057]
syms = ["rew", "play", "stop", "rec", "ff"]
for kx, s in zip(KEYS, syms):
    x, y = px(kx, -.1045)
    u = .0042 * PPM
    col = RED if s == "rec" else INK
    if s == "rew":
        d.polygon([(x + u, y - u), (x + u, y + u), (x - 0, y)], fill=col); d.polygon([(x, y - u), (x, y + u), (x - u, y)], fill=col)
    elif s == "ff":
        d.polygon([(x - u, y - u), (x - u, y + u), (x, y)], fill=col); d.polygon([(x, y - u), (x, y + u), (x + u, y)], fill=col)
    elif s == "play":
        d.polygon([(x - u * .8, y - u), (x - u * .8, y + u), (x + u, y)], fill=col)
    elif s == "stop":
        d.rectangle([x - u * .8, y - u * .8, x + u * .8, y + u * .8], fill=col)
    else:
        d.ellipse([x - u * .9, y - u * .9, x + u * .9, y + u * .9], fill=col)
text(-.065, -.1045, "ВКЛ.", .0030)
# тонкие линии-«рельсы» ленты
for xa, xb in ((-.095, -.06), (-.06, .052), (.052, .095)):
    pass
# лёгкий износ надписей
rng = random.Random(7)
wear = Image.new("L", (W, H), 255)
wd = ImageDraw.Draw(wear)
for _ in range(900):
    x, y = rng.randrange(W), rng.randrange(H)
    wd.ellipse([x, y, x + rng.randint(2, 9), y + rng.randint(2, 6)], fill=rng.randint(120, 200))
wear = wear.filter(ImageFilter.GaussianBlur(1.1))
a = img.getchannel("A")
a = Image.composite(a, Image.new("L", (W, H), 0), wear.point(lambda v: 255 if v > 160 else 150))
img.putalpha(a)
img.save(OUT / "plate_legend.png")

# ---------- шкала индикатора уровня ----------
MW, MH = 1080, 760
for name, side in (("meter_l", "Л"), ("meter_r", "П")):
    m = Image.new("RGB", (MW, MH), (233, 223, 192))
    md = ImageDraw.Draw(m)
    # старение: желтизна к краям
    vign = Image.radial_gradient("L").resize((MW, MH))
    m = Image.composite(m, Image.new("RGB", (MW, MH), (190, 168, 112)), vign.point(lambda v: 255 - int(v * .55)))
    md = ImageDraw.Draw(m)
    pivot = (MW / 2, MH * 1.22)
    rad = MH * .93
    for i in range(0, 61):
        ang = math.radians(90 - 40 + i * 80 / 60)
        major = i % 10 == 0
        red = i >= 44
        r0 = rad - (46 if major else 26)
        col = (190, 30, 24) if red else (28, 26, 24)
        md.line([(pivot[0] - r0 * math.cos(ang), pivot[1] - r0 * math.sin(ang)),
                 (pivot[0] - rad * math.cos(ang), pivot[1] - rad * math.sin(ang))], fill=col, width=7 if major else 3)
    md.arc([pivot[0] - rad, pivot[1] - rad, pivot[0] + rad, pivot[1] + rad], 90 - 40 + 180, 90 + 40 + 180, fill=(28, 26, 24), width=4)
    md.arc([pivot[0] - rad, pivot[1] - rad, pivot[0] + rad, pivot[1] + rad], 180 + 90 - 40 + 80 * .73, 180 + 90 + 40, fill=(190, 30, 24), width=10)
    fb = ImageFont.truetype(ARIAL_B, 54)
    fs = ImageFont.truetype(ARIAL, 36)
    for i, lab in enumerate(["-20", "-10", "-7", "-5", "-3", "0", "+3"]):
        t = (0, 10 / 60 * 0 + 14 / 60, 24 / 60, 31 / 60, 40 / 60, 47 / 60, 60 / 60)[i]
        ang = math.radians(90 - 40 + t * 80)
        rr = rad - 86
        md.text((pivot[0] - rr * math.cos(ang), pivot[1] - rr * math.sin(ang)), lab, font=fs,
                fill=(190, 30, 24) if lab in ("0", "+3") else (28, 26, 24), anchor="mm")
    md.text((MW / 2, MH * .60), "VU", font=ImageFont.truetype(ARIAL_B, 120), fill=(28, 26, 24), anchor="mm")
    md.text((MW / 2, MH * .82), "УРОВЕНЬ  " + side, font=fb, fill=(28, 26, 24), anchor="mm")
    md.line([(70, MH - 42), (MW - 70, MH - 42)], fill=(28, 26, 24), width=3)
    # царапины и пыль
    sc = ImageDraw.Draw(m)
    r2 = random.Random(len(side) + 3)
    for _ in range(40):
        x, y = r2.randrange(MW), r2.randrange(MH)
        sc.line([(x, y), (x + r2.randint(-70, 70), y + r2.randint(-30, 30))], fill=(200, 190, 160), width=1)
    m = m.filter(ImageFilter.GaussianBlur(.7))
    m.save(OUT / f"{name}.png")
print("textures ->", OUT)
