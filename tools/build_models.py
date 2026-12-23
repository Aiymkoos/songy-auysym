"""Сборка игровых моделей из экспорта Blender: python tools/build_models.py [--only имя,имя] [папка_экспорта]

Берёт то, что сделал tools/blender/export_models.py (assets_src/blender/ИМЯ/), и делает в assets/models/ИМЯ/
то же, что делал tools/import_polyhaven.py для моделей Poly Haven:
* diff.png → цвет, ao/rough/metal → «ARM» (R — затенение, G — шероховатость, B — металл),
  плоская карта нормалей, свечение — у светильников;
* геометрия glTF получает материал с этими текстурами и конвертируется в .bam.
Старые файлы модели в assets/models/ИМЯ/ заменяются (они остаются в истории git).
"""
import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
argv = sys.argv[1:]
ONLY = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
positional = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] != "--only")]
SOURCE = Path(positional[0]).resolve() if positional else ROOT / "assets_src" / "blender"
MODELS = ROOT / "assets" / "models"
GLTF2BAM = Path(sys.executable).with_name("gltf2bam.exe")
if not GLTF2BAM.exists():
    GLTF2BAM = "gltf2bam"


def grey(path):
    return Image.open(path).convert("L")


def build(folder):
    name = folder.name
    info = json.loads((folder / "info.json").read_text("utf-8"))
    work = MODELS / name
    if work.exists():
        shutil.rmtree(work)
    (work / "textures").mkdir(parents=True)
    (work / "BLENDER").write_text("модель нарисована в Blender: tools/blender -> tools/build_models.py\n", "utf-8")
    tex = work / "textures"
    Image.open(folder / "diff.png").convert("RGB").save(tex / f"{name}_diff.jpg", quality=90, optimize=True)
    ao, rough, metal = (grey(folder / f"{k}.png") for k in ("ao", "rough", "metal"))
    ao = ao.resize(rough.size, Image.BICUBIC)
    Image.merge("RGB", (ao, rough, metal)).save(tex / f"{name}_arm.jpg", quality=88, optimize=True)
    if (folder / "nor.png").exists():
        Image.open(folder / "nor.png").convert("RGB").save(tex / f"{name}_nor.jpg", quality=92, subsampling=0, optimize=True)
    else:
        Image.new("RGB", (4, 4), (128, 128, 255)).save(tex / f"{name}_nor.jpg")
    uris = [f"textures/{name}_diff.jpg", f"textures/{name}_arm.jpg", f"textures/{name}_nor.jpg"]
    if info.get("emissive"):
        Image.open(folder / "emit.png").convert("RGB").save(tex / f"{name}_emit.png", optimize=True)
        uris.append(f"textures/{name}_emit.png")
    gltf = json.loads((folder / f"{name}.gltf").read_text("utf-8"))
    gltf["images"] = [{"uri": u} for u in uris]
    gltf["samplers"] = [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]
    gltf["textures"] = [{"source": i, "sampler": 0} for i in range(len(uris))]
    material = {"name": name, "doubleSided": False,
                "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicRoughnessTexture": {"index": 1},
                                         "metallicFactor": 1.0, "roughnessFactor": 1.0},
                "normalTexture": {"index": 2}}
    if info.get("emissive"):
        material["emissiveTexture"] = {"index": 3}
        material["emissiveFactor"] = [1.0, 1.0, 1.0]
    gltf["materials"] = [material]
    for mesh in gltf["meshes"]:
        for primitive in mesh["primitives"]:
            primitive["material"] = 0
    (work / f"{name}.gltf").write_text(json.dumps(gltf), "utf-8")
    shutil.copy(folder / f"{name}.bin", work / f"{name}.bin")
    subprocess.run([str(GLTF2BAM), "--textures", "ref", str(work / f"{name}.gltf"), str(work / f"{name}.bam")], check=True,
                   stdout=subprocess.DEVNULL)
    (work / f"{name}.gltf").unlink()
    (work / f"{name}.bin").unlink()
    print("built", name)


if __name__ == "__main__":
    folders = [f for f in sorted(SOURCE.iterdir())
               if f.is_dir() and (f / "info.json").exists() and (not ONLY or f.name in ONLY)]
    with ThreadPoolExecutor(4) as pool:     # каждая модель пишет только в свою папку
        list(pool.map(build, folders))
