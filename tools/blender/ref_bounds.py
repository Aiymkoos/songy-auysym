"""Размеры исходных моделей Poly Haven: python tools/blender/ref_bounds.py [файл.json]

Записывает в tools/blender/ref_bounds.json габариты каждой модели из assets/models (и её деталей),
чтобы модели из Blender вставали в игру на те же места и в тех же размерах.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from panda3d.core import Filename, loadPrcFileData  # noqa: E402

loadPrcFileData("", "window-type none\naudio-library-name null")
from direct.showbase.ShowBase import ShowBase  # noqa: E402

base = ShowBase()
out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tools" / "blender" / "ref_bounds.json"
KITS = {"modular_pipes", "modular_electric_cables", "modular_airduct_rectangular_01", "rollershutter_door",
        "modular_industrial_pipes_01"}


def box(node, rel):
    lo, hi = node.getTightBounds(rel)
    return {"lo": [round(v, 4) for v in lo], "hi": [round(v, 4) for v in hi]}


result = {}
for folder in sorted((ROOT / "assets" / "models").iterdir()):
    bam = folder / (folder.name + ".bam")
    if not bam.exists() or folder.name in ("stranger", "shifter"):
        continue
    node = base.loader.loadModel(Filename.fromOsSpecific(str(bam)))
    entry = box(node, node)
    if folder.name in KITS:
        entry["parts"] = {child.getName(): box(child, node) for child in node.findAllMatches("**/+GeomNode")}
    result[folder.name] = entry
out.write_text(json.dumps(result, indent=1, ensure_ascii=False), "utf-8")
print("models", len(result))
