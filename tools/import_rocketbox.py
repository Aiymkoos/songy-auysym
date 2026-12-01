"""Фигура «Сменщицы» из Microsoft Rocketbox (лицензия MIT).

    python tools/import_rocketbox.py

Исходник: assets_src/rocketbox/Female_Adult_09 (FBX и текстуры TGA из
https://github.com/microsoft/Microsoft-Rocketbox). Скрипт:
* загружает FBX встроенным в Panda3D загрузчиком Assimp;
* опускает руки из «A-позы» вдоль тела (поворот вершин вокруг плеч);
* превращает модель в статичную (без скелета) и переводит сантиметры в метры;
* перекрашивает пальто и брюки в тёмно-синий (как в сюжете);
* уменьшает текстуры до 1024 px и сохраняет assets/models/stranger/stranger.bam.
"""
import colorsys
import math
import shutil
from pathlib import Path

from PIL import Image
from panda3d.core import (
    Filename, GeomNode, GeomVertexFormat, GeomVertexRewriter, NodePath, SamplerState, Texture,
    TextureStage, TransparencyAttrib, loadPrcFileData,
)

loadPrcFileData("", "window-type none\naudio-library-name null\nnotify-level fatal\nload-file-type p3assimp")
from direct.showbase.ShowBase import ShowBase  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets_src" / "rocketbox" / "Female_Adult_09"
TARGET = ROOT / "assets" / "models" / "stranger"
SHOULDER = (18.5, 134.0)     # x, z плечевого сустава (см)
ARM_DROP = 44.0              # на сколько градусов опустить руки (из A-позы вдоль тела)
PARTS = [("body", "f009_body_color", "f009_body_normal"),
         ("head", "f009_head_color", "f009_head_normal"),
         ("hair", "f009_opacity_color", None)]


def smoothstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def lower_arms_with_normals(vdata):
    """То же, но нормали поворачиваются на тот же угол, что и их вершины."""
    vertices = GeomVertexRewriter(vdata, "vertex")
    normals = GeomVertexRewriter(vdata, "normal")
    while not vertices.isAtEnd():
        x, y, z = vertices.getData3()
        nx, ny, nz = normals.getData3()
        side = 1.0 if x >= 0 else -1.0
        # Чистая рука — дальше 24 см от оси; у плеча поворот плавно гаснет, полы пальто не трогаем.
        w = 1.0 if abs(x) > 24.0 else smoothstep(18.0, 24.0, abs(x)) * smoothstep(110.0, 125.0, z)
        angle = math.radians(-side * ARM_DROP * w)
        c, s = math.cos(angle), math.sin(angle)
        px, pz = side * SHOULDER[0], SHOULDER[1]
        dx, dz = x - px, z - pz
        vertices.setData3(px + dx * c - dz * s + side * 2.5 * w, y, pz + dx * s + dz * c)
        normals.setData3(nx * c - nz * s, ny, nx * s + nz * c)


def recolor_coat(image):
    """Тёмная одежда → тёмно-синее пальто; кожа и светлые детали не меняются."""
    pixels = image.load()
    width, height = image.size
    for j in range(height):
        for i in range(width):
            r, g, b, *a = pixels[i, j]
            h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
            skin = r > 95 and r > g * 1.08 and g > b and l > .35
            if not skin and l < .55:
                nr, ng, nb = colorsys.hls_to_rgb(.62, min(.5, l * 1.05), min(.75, .35 + s))
                pixels[i, j] = (int(nr * 255), int(ng * 255), int(nb * 255), *a)
    return image


def texture(path, alpha=False):
    tex = Texture(path.stem)
    tex.read(Filename.fromOsSpecific(str(path)))
    tex.setMinfilter(SamplerState.FT_linear_mipmap_linear)
    tex.setMagfilter(SamplerState.FT_linear)
    return tex


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    # Текстуры: 1024 px, цвет тела перекрашен.
    for name, color, normal in PARTS:
        with Image.open(SOURCE / (color + ".tga")) as image:
            image = image.convert("RGBA" if name == "hair" else "RGB").resize((1024, 1024), Image.LANCZOS)
            if name == "body":
                image = recolor_coat(image)
            image.save(TARGET / (name + "_color.png"), optimize=True)
        if normal:
            with Image.open(SOURCE / (normal + ".tga")) as image:
                image.convert("RGB").resize((1024, 1024), Image.LANCZOS).save(TARGET / (name + "_normal.png"), optimize=True)
    Image.new("RGB", (4, 4), (255, 215, 0)).save(TARGET / "arm.png")   # AO=1, шероховатость 0.85, не металл

    base = ShowBase()
    model = base.loader.loadModel(Filename.fromOsSpecific(str(SOURCE / "Female_Adult_09.fbx")))
    source = model.find("**/+GeomNode").node()
    result = GeomNode("stranger")
    arm = texture(TARGET / "arm.png")
    stage_color = TextureStage("Base Color")
    stage_normal = TextureStage("Normal")
    stage_normal.setMode(TextureStage.MNormal)
    stage_arm = TextureStage("Metal Rough")
    stage_arm.setMode(TextureStage.MSelector)
    root = NodePath("stranger root")
    for index, (name, _, normal) in enumerate(PARTS):
        geom = source.getGeom(index).makeCopy()
        geom.setVertexData(geom.getVertexData().convertTo(GeomVertexFormat.getV3n3t2()))
        if name == "body":
            lower_arms_with_normals(geom.modifyVertexData())
        part = NodePath(GeomNode(name))
        part.node().addGeom(geom)
        part.setTexture(stage_color, texture(TARGET / (name + "_color.png")))
        part.setTexture(stage_normal, texture(TARGET / (name + "_normal.png")) if normal else texture(TARGET / "arm.png"))
        part.setTexture(stage_arm, arm)
        if name == "hair":
            part.setTransparency(TransparencyAttrib.MBinary)
        part.reparentTo(root)
    root.setScale(.01)          # сантиметры → метры
    root.flattenStrong()
    root.writeBamFile(Filename.fromOsSpecific(str(TARGET / "stranger.bam")))
    lo, hi = root.getTightBounds()
    print("stranger.bam", lo, hi)
    shutil.copy(ROOT / "assets_src" / "rocketbox" / "LICENSE.txt", TARGET / "LICENSE-Rocketbox.txt")


if __name__ == "__main__":
    main()
