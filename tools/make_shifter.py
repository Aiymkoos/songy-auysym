"""«Ауысымшы» — фигура, которая принимает смену: текстуры и сборка модели.

    blender -b --factory-startup -P tools/blender/shifter.py     # форма и позы
    python tools/make_shifter.py                                 # этот скрипт

Голова, рукава и кисти — от модели Microsoft Rocketbox (MIT), пальто, сапоги и
волосы построены в tools/blender/shifter.py. Здесь:
* синее шерстяное пальто: ткань, швы, мокрый тёмный подол, следы воды на плечах;
* кожа пепельная, глаза мутные, губы бескровные — лицо человека, а не маска;
* мокрые чёрные волосы полосами (прозрачность по прядям);
* все позы складываются в SwitchNode «walk»: 0 — стоит, 1…12 — цикл ходьбы.
Результат: assets/models/shifter/shifter.bam (+ текстуры рядом). Нужен numpy.
"""
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from panda3d.core import (
    Filename, Geom, GeomNode, GeomTriangles, GeomVertexArrayFormat, GeomVertexData, GeomVertexFormat, InternalName,
    NodePath, SamplerState, SwitchNode, Texture, TextureStage, TransparencyAttrib,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets_src" / "rocketbox"
SHAPE = ROOT / "assets_src" / "blender" / "shifter.npz"
TARGET = ROOT / "assets" / "models" / "shifter"
COAT = np.array([46, 63, 101]) / 255            # синее пальто из звонка (шаг 13)
rng = np.random.default_rng(17)


def noise(h, w, cells, stretch=1.0):
    """Плавный шум 0…1: cells — пятен по ширине, повторяется по горизонтали."""
    small = rng.random((max(2, int(cells * h / w / stretch)), cells))
    small[:, -1] = small[:, 0]
    image = Image.fromarray((small * 255).astype("u1")).resize((w, h), Image.BICUBIC)
    return np.asarray(image, float) / 255


def save(name, rgb, size=None, **options):
    image = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype("u1"))
    if size:
        image = image.resize((size, size), Image.LANCZOS)
    path = TARGET / name
    image.save(path, **({"quality": 90, "optimize": True} if path.suffix == ".jpg" else {"optimize": True}) | options)


def relief(height, strength):
    """Карта нормалей из карты высот."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, 1, 0) - np.roll(height, -1, 0)) * strength
    n = np.dstack([-dx, -dy, np.ones_like(height)])
    return n / np.linalg.norm(n, axis=2, keepdims=True) * .5 + .5


def load(name):
    with Image.open(SOURCE / "Female_Adult_09" / name) as image:
        return np.asarray(image.convert("RGB").resize((1024, 1024), Image.LANCZOS), float) / 255


def blur(a, radius):
    return np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype("u1")).filter(ImageFilter.GaussianBlur(radius)), float) / 255


def ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def coat():
    h = w = 1024
    v = 1 - (np.arange(h)[:, None] + .5) / h                    # 0 — подол, 1 — ворот
    u = np.broadcast_to((np.arange(w)[None, :] + .5) / w, (h, w))
    fibre = noise(h, w, 340) * .5 + noise(h, w, 170, .5) * .3 + noise(h, w, 60) * .2
    cloud = noise(h, w, 9) * .6 + noise(h, w, 22) * .4
    streak = noise(h, w, 90, .08)
    wet = 1 - ramp(.06, .30, v + (cloud - .5) * .16 + (streak - .5) * .08)
    wet = np.maximum(wet, .7 * ramp(.86, .97, v + (cloud - .5) * .16))         # вода с волос на плечах
    shade = (.80 + .40 * fibre) * (.88 + .24 * cloud) * (1 - .50 * wet)
    height = fibre * .5
    # Борт, строчка, карманы и спинной шов: тёмная линия и ступенька.
    dark = np.zeros((h, w))
    seam = lambda x, width: np.exp(-((u - x) / width) ** 2)                      # noqa: E731
    dark += .55 * seam(.022, .0022) + .22 * seam(.010, .0012) + .30 * seam(.5, .0016)
    dark += .20 * seam(.25, .0014) + .20 * seam(.75, .0014)
    for x in (.115, .885):
        inside = (abs(u - x) < .052) & (abs(v - .43) < .022)
        edge = (abs(u - x) < .055) & (abs(v - .43) < .026) & ~inside
        dark += .5 * edge
        height += .5 * inside
    rgb = COAT[None, None] * (shade * (1 - np.clip(dark, 0, .75)))[..., None]
    mud = np.clip(1 - v / .05, 0, 1) * cloud
    rgb = rgb * (1 - .6 * mud[..., None]) + np.array([.16, .13, .10]) * .6 * mud[..., None]
    save("coat_color.jpg", rgb)
    save("coat_normal.jpg", relief(blur(height - dark * .6, .8), 1.3), subsampling=0, quality=92)
    save("coat_arm.jpg", np.dstack([1 - .55 * np.clip(dark, 0, 1), .92 - .34 * wet, np.zeros((h, w))]), 512)


def body():
    src = load("f009_body_color.tga")
    r, g, b = src[..., 0], src[..., 1], src[..., 2]
    light = src.mean(2)
    y, x = np.mgrid[0:1024, 0:1024] / 1024
    hands = (y < .275) & ((x < .215) | (x > .785)) & (r > g * 1.08) & (light > .28)
    hands = blur(hands.astype(float), 2)
    feet = (y < .30) & (abs(x - .5) > .12) & (abs(x - .5) < .40)
    trousers = (y > .52) & (abs(x - .5) > .19)
    sleeve = ~feet & ~trousers
    detail = light / np.maximum(blur(light, 14), .05)
    rgb = np.where(sleeve[..., None], COAT * (.92 * detail * (.88 + .24 * noise(1024, 1024, 300)))[..., None], 0)
    rgb = np.where(trousers[..., None], np.array([.055, .060, .070]) * detail[..., None], rgb)
    rgb = np.where(feet[..., None], np.array([.070, .062, .056]) * (.7 + .6 * light)[..., None], rgb)
    # Кисти: серая кожа, к пальцам синее.
    skin = light[..., None] * np.array([.66, .69, .675]) * (.90 + .20 * noise(1024, 1024, 40))[..., None]
    rgb = rgb * (1 - hands[..., None]) + skin * hands[..., None]
    save("body_color.jpg", rgb)
    save("body_normal.jpg", load("f009_body_normal.tga"), subsampling=0, quality=92)
    save("body_arm.jpg", np.dstack([np.ones((1024, 1024)), np.where(feet, .32, np.where(hands > .5, .55, .88)), np.zeros((1024, 1024))]), 512)


def head():
    src = load("f009_head_color.tga")
    r, g = src[..., 0], src[..., 1]
    light = src.mean(2)
    y, x = np.mgrid[0:1024, 0:1024] / 1024
    skin = blur(((r > g * 1.10) & (light > .40)).astype(float), 3)
    spot = lambda cx, cy, rx, ry: np.exp(-(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2))      # noqa: E731
    veins = noise(1024, 1024, 26) * noise(1024, 1024, 70)
    tone = np.array([.86, .90, .885]) * (light ** 1.05)[..., None]                          # пепельная
    tone = tone * .80 + src * np.array([.86, .88, .92]) * .20
    tone *= (1 - .14 * veins)[..., None]
    for eye in (.430, .567):                                                                 # запавшие глаза
        shadow = np.clip(.72 * spot(eye, .286, .044, .034) + .35 * spot(eye, .315, .050, .026), 0, .85)
        tone = tone * (1 - shadow[..., None]) + np.array([.10, .085, .105]) * shadow[..., None]
    mouth = np.clip(.62 * spot(.5, .404, .056, .011) + .75 * spot(.5, .4035, .066, .0032), 0, .92)
    tone = tone * (1 - mouth[..., None]) + np.array([.115, .10, .115]) * mouth[..., None]
    cheek = .30 * (spot(.40, .375, .030, .050) + spot(.60, .375, .030, .050))
    tone *= (1 - np.clip(cheek, 0, .5))[..., None]
    drip = noise(1024, 1024, 120, .04) > .80
    tone *= (1 - .10 * drip * skin)[..., None]
    hair = np.array([.060, .060, .070]) * (.35 + 2.2 * light)[..., None]
    rgb = tone * skin[..., None] + hair * (1 - skin[..., None])
    inner = (y > .58) & (x < .20)                                                            # рот изнутри
    rgb[inner] = src[inner] * .15
    ball = np.hypot((x - .2635) / 1.0, (y - .9335) / 1.0)                                    # глазное яблоко
    eye = (x > .195) & (x < .36) & (y > .83)
    white = np.array([.52, .54, .50])
    iris = np.array([.40, .44, .43])
    pupil = np.array([.05, .05, .06])
    k1, k2 = ramp(.021, .017, ball)[..., None], ramp(.0065, .0045, ball)[..., None]
    veil = (white * (1 - .35 * ramp(.03, .075, ball))[..., None]) * (1 - k1) + iris * k1
    rgb = np.where(eye[..., None], veil * (1 - k2) + pupil * k2, rgb)
    save("head_color.jpg", rgb, quality=93)
    save("head_normal.jpg", load("f009_head_normal.tga"), subsampling=0, quality=92)
    save("head_arm.jpg", np.dstack([np.ones((1024, 1024)), np.where(eye, .18, .62 - .22 * drip * skin - .16 * (1 - skin)), np.zeros((1024, 1024))]), 512)


def hair():
    """Восемь вариантов пряди в ряд: слипшиеся волосы, просветы и рваные концы."""
    h, w = 1024, 1024
    cell = w // 8
    alpha, tone = np.zeros((h, w)), np.zeros((h, w))
    t = np.arange(h) / h                                        # 0 — корни (верх картинки)
    for n in range(8):
        for _ in range(46):
            lock = rng.choice([.22, .40, .58, .76]) + rng.normal(0, .045)
            start = rng.uniform(.06, .94)
            gather = ramp(.10, .85, t)
            centre = (start * (1 - gather) + lock * gather + .02 * np.sin(t * rng.uniform(4, 11) + rng.uniform(0, 6))) * cell
            end = rng.uniform(.72, 1.0)
            half = rng.uniform(1.3, 4.2) * (1 - ramp(end - .25, end, t))
            shade = rng.uniform(.35, 1.0)
            for j in range(h):
                if half[j] < .35:
                    continue
                a, b = int(max(1, centre[j] - half[j])), int(min(cell - 1, centre[j] + half[j] + 1))
                alpha[j, n * cell + a:n * cell + b] = 1
                tone[j, n * cell + a:n * cell + b] = shade
    gloss = tone * (.75 + .5 * noise(h, w, 200, .02))
    rgb = np.array([.030, .031, .037]) + np.array([.115, .118, .132]) * gloss[..., None]
    rgba = np.dstack([rgb, blur(alpha, .7)])
    image = Image.fromarray((np.clip(rgba, 0, 1) * 255).astype("u1"), "RGBA")
    image.save(TARGET / "hair_color.png", optimize=True)
    save("hair_normal.jpg", relief(blur(tone, 1), 1.0), 512, subsampling=0)


# --- модель ----------------------------------------------------------------------
def texture(name):
    tex = Texture(Path(name).stem)
    tex.read(Filename.fromOsSpecific(str(TARGET / name)))
    tex.setMinfilter(SamplerState.FT_linear_mipmap_linear)
    tex.setMagfilter(SamplerState.FT_linear)
    tex.setAnisotropicDegree(4)
    return tex


def vertex_format():
    array = GeomVertexArrayFormat()
    array.addColumn(InternalName.getVertex(), 3, Geom.NTFloat32, Geom.CPoint)
    array.addColumn(InternalName.getNormal(), 3, Geom.NTFloat32, Geom.CNormal)
    array.addColumn(InternalName.getTangent(), 4, Geom.NTFloat32, Geom.CVector)
    array.addColumn(InternalName.getTexcoord(), 2, Geom.NTFloat32, Geom.CTexcoord)
    return GeomVertexFormat.registerFormat(GeomVertexFormat(array))


def build():
    shape = np.load(SHAPE)
    form = vertex_format()
    stages = TextureStage("Base Color"), TextureStage("Normal"), TextureStage("Metal Rough")
    stages[1].setMode(TextureStage.MNormal)
    stages[2].setMode(TextureStage.MSelector)
    files = {"coat": ("coat_color.jpg", "coat_normal.jpg", "coat_arm.jpg"),
             "body": ("body_color.jpg", "body_normal.jpg", "body_arm.jpg"),
             "head": ("head_color.jpg", "head_normal.jpg", "head_arm.jpg"),
             "hair": ("hair_color.png", "hair_normal.jpg", "hair_arm.png"),
             "boots": ("boots_color.png", "flat_normal.png", "boots_arm.png")}
    loaded = {name: [texture(f) for f in group] for name, group in files.items()}
    root = NodePath("shifter root")
    switch = SwitchNode("walk")
    root.attachNewNode(switch)
    for k in range(int(shape["walk"]) + 1):
        frame = NodePath(f"pose{k}")
        for name in files:
            pose = shape[f"{name}_{k}"]
            table = np.concatenate([pose, shape[f"{name}_hand"][:, None], shape[f"{name}_uv"]], 1).astype("<f4")
            data = GeomVertexData(name, form, Geom.UHStatic)
            data.uncleanSetNumRows(len(table))
            data.modifyArrayHandle(0).copyDataFrom(table.tobytes())
            tris = GeomTriangles(Geom.UHStatic)
            tris.setIndexType(Geom.NTUint16)
            index = tris.modifyVertices()
            index.uncleanSetNumRows(shape[f"{name}_tri"].size)
            index.modifyHandle().copyDataFrom(shape[f"{name}_tri"].astype("<u2").tobytes())
            geom = Geom(data)
            geom.addPrimitive(tris)
            node = GeomNode(name)
            node.addGeom(geom)
            part = frame.attachNewNode(node)
            for stage, tex in zip(stages, loaded[name]):
                part.setTexture(stage, tex)
            if name == "hair":
                part.setTransparency(TransparencyAttrib.MBinary)
                part.setTwoSided(True)
        frame.reparentTo(root.getChild(0))
    root.setTag("cycle", f"{float(shape['cycle']):.4f}")
    root.setTag("walk", str(int(shape["walk"])))
    root.writeBamFile(Filename.fromOsSpecific(str(TARGET / "shifter.bam")))
    switch.setVisibleChild(0)
    print("shifter.bam", root.getTightBounds(), "цикл", root.getTag("cycle"),
          round((TARGET / "shifter.bam").stat().st_size / 1e6, 1), "МБ")


def main():
    if "--shape" not in sys.argv:                               # --shape: только геометрия, текстуры прежние
        TARGET.mkdir(parents=True, exist_ok=True)
        for old in TARGET.glob("*.*g"):
            old.unlink()
        for step in (coat, body, head, hair):
            step()
        for name, color in (("boots_color", (17, 15, 14)), ("boots_arm", (255, 80, 0)), ("hair_arm", (255, 95, 0)), ("flat_normal", (128, 128, 255))):
            Image.new("RGB", (4, 4), color).save(TARGET / f"{name}.png")
        shutil.copy(SOURCE / "LICENSE.txt", TARGET / "LICENSE-Rocketbox.txt")
    build()


if __name__ == "__main__":
    main()
