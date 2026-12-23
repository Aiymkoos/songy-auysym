"""Импорт моделей и текстур Poly Haven (CC0) для «Соңғы ауысым».

    python tools/import_polyhaven.py download   скачать исходники в assets_src/polyhaven
    python tools/import_polyhaven.py build      подготовить их для игры в assets/

Источник: https://polyhaven.com (лицензия CC0 — можно использовать без
ограничений). Список ассетов — в data/polyhaven.json. При подготовке:
* текстуры уменьшаются (большие предметы до 1024 px, мелкие до 512 px)
  и сохраняются в JPEG;
* модели glTF конвертируются в .bam (родной формат Panda3D, грузится
  в разы быстрее);
* фототекстуры поверхностей кладутся в assets/materials.
Нужны: requests не нужен (urllib), Pillow, panda3d-gltf.
"""
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets_src" / "polyhaven"
MODELS = ROOT / "assets" / "models"
MATERIALS = ROOT / "assets" / "materials"
API = "https://api.polyhaven.com/files/"
AGENT = {"User-Agent": "songy-auysym-asset-import"}
TEXTURE_MAPS = {"Diffuse": "diff", "nor_gl": "nor", "Rough": "rough"}


def fetch(url, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        return
    request = urllib.request.Request(url, headers=AGENT)
    with urllib.request.urlopen(request, timeout=120) as response, open(target, "wb") as out:
        shutil.copyfileobj(response, out)


def api(asset):
    request = urllib.request.Request(API + asset, headers=AGENT)
    return json.load(urllib.request.urlopen(request, timeout=60))


def download(config):
    for asset in config["models"]:
        files = api(asset["id"])["gltf"][asset.get("res", "1k")]["gltf"]
        folder = SOURCE / asset["id"]
        fetch(files["url"], folder / Path(files["url"]).name)
        for relative, item in files.get("include", {}).items():
            fetch(item["url"], folder / relative)
        print("model", asset["id"])
    for texture in config["materials"]:
        files = api(texture["id"])
        resolution = texture.get("resolution", "1k")
        for key, short in TEXTURE_MAPS.items():
            item = files[key][resolution]["jpg"]
            fetch(item["url"], SOURCE / "materials" / texture["id"] / resolution / f"{short}.jpg")
        print("texture", texture["id"])


def shrink_images(folder, limit):
    for path in folder.rglob("*"):
        if path.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        with Image.open(path) as image:
            if max(image.size) > limit:
                image = image.resize((min(limit, image.width), min(limit, image.height)), Image.LANCZOS)
                if path.suffix.lower() == ".png" and image.mode in ("RGBA", "LA"):
                    image.save(path, optimize=True)
                else:
                    image.convert("RGB").save(path, quality=86, optimize=True)


def build(config):
    gltf2bam = Path(sys.executable).with_name("gltf2bam.exe")
    if not gltf2bam.exists():
        gltf2bam = "gltf2bam"
    MODELS.mkdir(parents=True, exist_ok=True)
    for asset in config["models"]:
        source = SOURCE / asset["id"]
        work = MODELS / asset["id"]
        if (work / "BLENDER").exists():
            print("пропуск (модель из Blender)", asset["id"])
            continue
        if work.exists():
            shutil.rmtree(work)
        shutil.copytree(source, work)
        shrink_images(work, asset.get("texture", 512))
        gltf = next(work.glob("*.gltf"))
        bam = work / (asset["id"] + ".bam")
        subprocess.run([str(gltf2bam), "--textures", "ref", str(gltf), str(bam)], check=True)
        for leftover in work.glob("*.gltf"):
            leftover.unlink()
        for leftover in work.glob("*.bin"):
            leftover.unlink()
        print("built", asset["id"])
    for texture in config["materials"]:
        # Цвет — JPEG 1024 px; рельеф (RGB) и шероховатость (A) — один PNG 512 px,
        # чтобы шейдеру здания хватило 16 текстурных слотов видеокарты.
        source = SOURCE / "materials" / texture["id"] / texture.get("resolution", "1k")
        target = MATERIALS / texture["name"]
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)
        size = texture.get("size", 1024)
        with Image.open(source / "diff.jpg") as image:
            image.convert("RGB").resize((size, size), Image.LANCZOS).save(target / "diff.jpg", quality=88, optimize=True)
        with Image.open(source / "nor.jpg") as normal, Image.open(source / "rough.jpg") as rough:
            detail = 1024 if size > 1024 else 512
            packed = normal.convert("RGB").resize((detail, detail), Image.LANCZOS)
            packed.putalpha(rough.convert("L").resize((detail, detail), Image.LANCZOS))
            packed.save(target / "nr.png", optimize=True)
        print("material", texture["name"])


if __name__ == "__main__":
    settings = json.loads((ROOT / "data" / "polyhaven.json").read_text("utf-8"))
    command = sys.argv[1] if len(sys.argv) > 1 else "build"
    if command == "download":
        download(settings)
    else:
        build(settings)
