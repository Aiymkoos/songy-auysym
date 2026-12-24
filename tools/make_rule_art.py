"""Рисунки для листа правил и вступления: assets/rules.png и assets/pocket.png.

python tools/make_rule_art.py <папка с вырезанными рендерами моделей (PNG с альфой)>

Картинки сделаны как плохая копия на старом аппарате: одна краска, растр, грязь по краю.
Предметы — рендеры моделей проекта; пломба, шкаф, пропуск и подпись нарисованы здесь.
"""
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
W, H = 320, 240                 # клетка листа: 5 x 2
INK = (58, 30, 26)
rng = random.Random(17)


def blank():
    image = Image.new("L", (W * 2, H * 2), 255)
    return image, ImageDraw.Draw(image)


def model(folder, name, tilt=0):
    """Рендер модели → серая картинка на белом."""
    source = Image.open(folder / (name + ".png")).convert("RGBA").rotate(tilt, expand=True, resample=Image.BICUBIC)
    source = source.crop(source.getchannel("A").getbbox())
    k = min(W * 1.84 / source.width, H * 1.84 / source.height)
    source = source.resize((int(source.width * k), int(source.height * k)), Image.LANCZOS)
    alpha = source.getchannel("A")
    grey = ImageOps.autocontrast(source.convert("L"), cutoff=2, mask=alpha.point(lambda a: 255 if a > 128 else 0))
    grey = grey.point(lambda v: int(40 + 200 * (v / 255) ** .62))
    image, draw = blank()
    at = (W - source.width // 2, H - source.height // 2)
    edge = ImageChops.subtract(alpha.filter(ImageFilter.MaxFilter(7)), alpha.filter(ImageFilter.MinFilter(3)))
    image.paste(grey, at, alpha)
    image.paste(20, at, edge)
    return image


def seal():
    image, d = blank()
    d.arc((210, 20, 430, 250), 150, 395, fill=30, width=9)
    d.arc((228, 34, 446, 262), 160, 385, fill=70, width=5)
    d.ellipse((190, 190, 450, 450), fill=150, outline=20, width=10)
    d.ellipse((222, 222, 418, 418), outline=60, width=5)
    d.text((320, 322), "Б-41", font=face(72), fill=20, anchor="mm")
    return image


def locker():
    image, d = blank()
    d.rectangle((205, 20, 435, 450), fill=165, outline=20, width=10)
    d.line((320, 20, 320, 450), fill=20, width=7)
    for x in (232, 347):
        for i in range(5):
            d.line((x, 70 + i * 20, x + 60, 70 + i * 20), fill=30, width=8)
    d.rectangle((296, 230, 308, 285), fill=20)
    d.rectangle((332, 230, 344, 285), fill=20)
    d.rectangle((225, 450, 250, 468), fill=20)
    d.rectangle((390, 450, 415, 468), fill=20)
    return image


def badge():
    image, d = blank()
    d.line((320, 0, 290, 70), fill=40, width=12)
    d.line((320, 0, 350, 70), fill=40, width=12)
    d.rounded_rectangle((120, 70, 520, 420), 24, fill=225, outline=20, width=10)
    d.rectangle((155, 130, 300, 330), fill=175, outline=40, width=5)
    d.ellipse((197, 155, 258, 232), fill=50)
    d.pieslice((170, 235, 285, 420), 180, 360, fill=50)
    d.rectangle((160, 328, 296, 420 - 12), fill=225)
    d.text((410, 160), "17", font=face(76), fill=30, anchor="mm")
    for i, w in enumerate((160, 160, 110)):
        d.line((330, 235 + i * 42, 330 + w, 235 + i * 42), fill=60, width=9)
    return image


def empty_line():
    image, d = blank()
    d.polygon([(110, 60), (500, 40), (530, 430), (130, 445)], fill=235, outline=20, width=8)
    for i in range(3):
        y = 120 + i * 62
        d.line((165, y, 470, y - 14), fill=80, width=6)
        points = [(175 + t * 9, y - 22 - 13 * math.sin(t * 1.3 + i) - t * .4) for t in range(24)]
        d.line(points, fill=30, width=6, joint="curve")
    d.line((172, 362, 482, 346), fill=20, width=10)
    d.line((560, 170, 430, 330), fill=40, width=20)
    d.polygon([(436, 318), (420, 342), (450, 332)], fill=20)
    return image


def face(size):
    return ImageFont.truetype("C:/Windows/Fonts/timesbd.ttf", size)


def copy_machine(image):
    """Серая картинка → одна краска с растром; возвращает RGBA с прозрачным фоном."""
    w, h = image.size
    screen = Image.new("L", (w, h))
    pixels = screen.load()
    for y in range(h):
        for x in range(w):
            u, v = (x + y) * .5, (x - y) * .5
            pixels[x, y] = int(127 + 62 * (math.sin(u * 1.25) + math.sin(v * 1.25)))
    dots = ImageChops.subtract(screen, image, scale=1, offset=0).point(lambda v: 255 if v > 0 else 0)
    dark = image.point(lambda v: 255 if v < 62 else 0)
    ink = ImageChops.lighter(dots, dark)
    d = ImageDraw.Draw(ink)
    for _ in range(26):
        x, y, r = rng.randrange(w), rng.randrange(h), rng.choice((1, 1, 2, 3))
        d.ellipse((x - r, y - r, x + r, y + r), fill=rng.choice((0, 255)))
    ink = ink.resize((w // 2, h // 2), Image.LANCZOS)
    out = Image.new("RGBA", ink.size, INK + (0,))
    out.putalpha(ink)
    return out


def bird(d, x, y, k, colour, width):
    """Птица с пропуска: левое крыло (для зрителя тоже левое) короче правого."""
    def line(points):
        d.line([(x + a * k, y + b * k) for a, b in points], fill=colour, width=width, joint="curve")

    def curve(p0, p1, p2, n=18):
        return [((1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * p1[0] + t * t * p2[0],
                 (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * p1[1] + t * t * p2[1]) for t in (i / n for i in range(n + 1))]
    line(curve((-6, 0), (-22, -34), (-44, -26)))            # короткое левое
    line(curve((-44, -26), (-30, -14), (-8, 8)))
    line(curve((6, 0), (44, -70), (112, -58)))              # длинное правое
    line(curve((112, -58), (70, -26), (10, 10)))
    line(curve((-8, 4), (0, 60), (14, 74)))                 # тело и хвост
    line(curve((10, 4), (12, 40), (14, 74)))
    line([(14, 74), (2, 98)])
    line([(14, 74), (30, 96)])
    d.ellipse((x - 11 * k, y - 27 * k, x + 13 * k, y - 3 * k), outline=colour, width=width)     # голова и клюв
    line([(-10, -19), (-26, -13), (-9, -9)])


def pocket():
    """Катушка и пропуск Алии: то, что лежит в кармане в начале короткой версии."""
    size = (1400, 800)
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse((85, 165, 625, 705), fill=(0, 0, 0, 190))
    reel = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(reel)
    d.ellipse((70, 130, 610, 670), fill=(122, 120, 116, 255), outline=(52, 50, 48, 255), width=6)
    d.ellipse((92, 152, 588, 648), outline=(168, 165, 158, 255), width=4)
    d.ellipse((150, 210, 530, 590), fill=(58, 36, 30, 255))
    for r in range(192, 100, -5):
        d.ellipse((340 - r, 400 - r, 340 + r, 400 + r), outline=(76, 48, 40, 255) if r % 2 else (46, 28, 24, 255), width=2)
    d.ellipse((235, 295, 445, 505), fill=(142, 139, 133, 255), outline=(60, 58, 55, 255), width=5)
    for i in range(3):
        a = math.radians(i * 120 - 90)
        x, y = 340 + 235 * math.cos(a), 400 + 235 * math.sin(a)
        d.ellipse((x - 24, y - 24, x + 24, y + 24), fill=(30, 29, 29, 255))
        x, y = 340 + 62 * math.cos(a), 400 + 62 * math.sin(a)
        d.ellipse((x - 13, y - 13, x + 13, y + 13), fill=(34, 33, 32, 255))
    d.ellipse((316, 376, 364, 424), fill=(30, 29, 29, 255))
    d.polygon([(258, 158), (420, 150), (424, 196), (262, 204)], fill=(222, 212, 184, 255))
    d.text((341, 177), "17.11", font=face(38), fill=(96, 30, 24, 255), anchor="mm")
    card = Image.new("RGBA", (640, 420), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((4, 4, 636, 416), 26, fill=(219, 209, 181, 255), outline=(120, 108, 88, 255), width=4)
    d.rounded_rectangle((270, 22, 370, 44), 11, fill=(40, 38, 37, 255))
    bird(d, 290, 210, 1.55, (44, 60, 116, 255), 7)
    d.text((600, 384), "№ 17", font=face(34), fill=(112, 40, 32, 255), anchor="rm")
    card = card.rotate(-7, expand=True, resample=Image.BICUBIC)
    under = Image.new("RGBA", card.size, (0, 0, 0, 0))
    under.paste((0, 0, 0, 180), (0, 0), card.getchannel("A"))
    shadow.alpha_composite(under, (672, 186))
    image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(16)))
    image.alpha_composite(reel)
    image.alpha_composite(card, (655, 165))
    noise = Image.effect_noise(size, 26).convert("RGB")
    rgb = ImageChops.multiply(image.convert("RGB"), noise.point(lambda v: min(255, v + 118)))
    rgb.putalpha(image.getchannel("A"))
    return rgb.resize((1050, 600), Image.LANCZOS)


def main():
    folder = Path(sys.argv[1])
    cells = [model(folder, "wall_clock"), seal(), model(folder, "security_camera_01"), model(folder, "industrial_wall_lamp"),
             model(folder, "vintage_radio_transceiver"), model(folder, "power_box_01"), model(folder, "clipboard"), locker(),
             badge(), empty_line()]
    sheet = Image.new("RGBA", (W * 5, H * 2), INK + (0,))
    for i, cell in enumerate(cells):
        sheet.paste(copy_machine(cell), (i % 5 * W, i // 5 * H))
    sheet.save(ROOT / "assets" / "rules.png", optimize=True)
    pocket().save(ROOT / "assets" / "pocket.png", optimize=True)


if __name__ == "__main__":
    main()
