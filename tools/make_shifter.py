"""«Ауысымшы» — фигура, которая принимает смену. Делается из той же модели Rocketbox (MIT).

    python tools/make_shifter.py

Человек в синем пальто не пугает: это просто прохожая. Здесь из неё делается
существо, которое издалека похоже на охранника, а вблизи — нет:
* руки длиннее на треть: кисти висят у колен;
* шея вытянута на 9 см, голова завалена набок на 34°;
* форма охраны: почти чёрная, без цвета; кожа пепельная;
* лица нет: голова — гладкая тёмная пустота, черты не читаются;
* волосы чёрные, «мокрые».
Результат: assets/models/shifter/shifter.bam (+ текстуры рядом).
"""
import math
import shutil
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps
from panda3d.core import Filename, GeomNode, GeomVertexFormat, GeomVertexRewriter, NodePath, TextureStage, TransparencyAttrib

import import_rocketbox as rb

ROOT = rb.ROOT
TARGET = ROOT / "assets" / "models" / "shifter"
NECK = 9.0          # см
TILT = 34.0         # градусов, голова на правое плечо
ARM_STRETCH = 1.32  # руки длиннее во столько раз (ниже плеча)
PIVOT_Z = 149.0     # основание черепа, см


def smooth(a, b, x):
    return rb.smoothstep(a, b, x)


def deform(vdata, part):
    """Руки, шея, наклон головы. Координаты исходника — сантиметры, Z вверх."""
    vertices = GeomVertexRewriter(vdata, "vertex")
    normals = GeomVertexRewriter(vdata, "normal")
    angle = math.radians(TILT)
    while not vertices.isAtEnd():
        x, y, z = vertices.getData3()
        nx, ny, nz = normals.getData3()
        if part == "body":
            # Те же веса, что у опускания рук в import_rocketbox: вне 24 см от оси — рука.
            w = 1.0 if abs(x) > 24.0 else rb.smoothstep(18.0, 24.0, abs(x)) * rb.smoothstep(110.0, 125.0, z)
            pz = rb.SHOULDER[1]
            if w > 0 and z < pz:
                z = pz - (pz - z) * (1 + (ARM_STRETCH - 1) * w)
            lift = NECK * smooth(136.0, 147.0, z)
            tilt_w = smooth(141.0, 149.0, z)
        else:
            lift, tilt_w = NECK, 1.0
        z += lift
        if tilt_w > 0:
            a = angle * tilt_w
            c, s = math.cos(a), math.sin(a)
            px, pz = 0.0, PIVOT_Z + NECK
            dx, dz = x - px, z - pz
            x, z = px + dx * c - dz * s, pz + dx * s + dz * c
            nx, nz = nx * c - nz * s, nx * s + nz * c
        vertices.setData3(x, y, z)
        normals.setData3(nx, ny, nz)


def uniform(image):
    """Одежда → выцветшая чёрная форма; кожа → пепельная, без румянца."""
    gray = ImageOps.grayscale(image)
    px_src, px_g = image.load(), gray.load()
    out = Image.new("RGB", image.size)
    px = out.load()
    width, height = image.size
    for j in range(height):
        for i in range(width):
            r, g, b = px_src[i, j][:3]
            v = px_g[i, j] / 255
            skin = r > 95 and r > g * 1.08 and g > b and v > .35
            if skin:
                k = .45 + v * .25
                px[i, j] = (int(150 * k), int(156 * k), int(160 * k))
            else:
                k = .035 + v * .10
                px[i, j] = (int(255 * k * .92), int(255 * k * .97), int(255 * k))
    return out


def faceless(image):
    """Вместо лица — гладкая тёмная пустота: черты размыты, почти чёрная кожа."""
    blurred = image.convert("RGB").filter(ImageFilter.GaussianBlur(22))
    gray = ImageOps.grayscale(blurred)
    return ImageOps.colorize(gray, black=(4, 4, 5), white=(44, 46, 48), mid=(16, 17, 19))


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    src = rb.SOURCE
    with Image.open(src / "f009_body_color.tga") as image:
        uniform(image.convert("RGB").resize((1024, 1024), Image.LANCZOS)).save(TARGET / "body_color.png", optimize=True)
    with Image.open(src / "f009_head_color.tga") as image:
        faceless(image.resize((1024, 1024), Image.LANCZOS)).save(TARGET / "head_color.png", optimize=True)
    with Image.open(src / "f009_opacity_color.tga") as image:
        hair = image.convert("RGBA").resize((1024, 1024), Image.LANCZOS)
        r, g, b, a = hair.split()
        dark = Image.merge("RGBA", [Image.new("L", hair.size, 10), Image.new("L", hair.size, 11), Image.new("L", hair.size, 13), a])
        dark.save(TARGET / "hair_color.png", optimize=True)
    with Image.open(src / "f009_body_normal.tga") as image:
        image.convert("RGB").resize((1024, 1024), Image.LANCZOS).save(TARGET / "body_normal.png", optimize=True)
    Image.new("RGB", (4, 4), (128, 128, 255)).save(TARGET / "head_normal.png")      # лицо без рельефа
    Image.new("RGB", (4, 4), (255, 235, 0)).save(TARGET / "arm.png")                # матовая ткань, без блеска

    base = rb.ShowBase()
    model = base.loader.loadModel(Filename.fromOsSpecific(str(src / "Female_Adult_09.fbx")))
    source = model.find("**/+GeomNode").node()
    arm = rb.texture(TARGET / "arm.png")
    stage_color = TextureStage("Base Color")
    stage_normal = TextureStage("Normal")
    stage_normal.setMode(TextureStage.MNormal)
    stage_arm = TextureStage("Metal Rough")
    stage_arm.setMode(TextureStage.MSelector)
    root = NodePath("shifter root")
    for index, (name, _, _) in enumerate(rb.PARTS):
        geom = source.getGeom(index).makeCopy()
        geom.setVertexData(geom.getVertexData().convertTo(GeomVertexFormat.getV3n3t2()))
        if name == "body":
            rb.lower_arms_with_normals(geom.modifyVertexData())
        deform(geom.modifyVertexData(), name)
        part = NodePath(GeomNode(name))
        part.node().addGeom(geom)
        part.setTexture(stage_color, rb.texture(TARGET / (name + "_color.png")))
        normal = TARGET / (name + "_normal.png")
        part.setTexture(stage_normal, rb.texture(normal) if normal.exists() else arm)
        part.setTexture(stage_arm, arm)
        if name == "hair":
            part.setTransparency(TransparencyAttrib.MBinary)
        part.reparentTo(root)
    root.setScale(.01)
    root.flattenStrong()
    root.writeBamFile(Filename.fromOsSpecific(str(TARGET / "shifter.bam")))
    lo, hi = root.getTightBounds()
    print("shifter.bam", lo, hi)
    shutil.copy(ROOT / "assets_src" / "rocketbox" / "LICENSE.txt", TARGET / "LICENSE-Rocketbox.txt")


if __name__ == "__main__":
    main()
