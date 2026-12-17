"""Скриншоты комнат без окна: python tools/shots.py ПАПКА [ширина высота].

Нужен для работы над обстановкой: точки съёмки считаются по data/site.json,
поэтому после изменения планировки скрипт править не нужно.
Для каждой комнаты два кадра: от двери внутрь и из дальнего угла к двери.
Плюс коридор в обе стороны и крупный план «Ауысымшы».
"""
import math
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from panda3d.core import Filename, loadPrcFileData  # noqa: E402

import main  # noqa: E402

out = Path(sys.argv[1] if len(sys.argv) > 1 else "qa/shots").resolve()
w, h = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (1280, 720)
out.mkdir(parents=True, exist_ok=True)
main.configure(SimpleNamespace(size=f"{w}x{h}", verify=str(out)))
loadPrcFileData("", f"win-size {w} {h}")

from game import LastShift  # noqa: E402
from night import SITE, floor_z  # noqa: E402


def frames(a, n=8, dt=.03):
    for _ in range(n):
        a.events.update(dt, False)
        a.site.update(a, dt)
        a.graphicsEngine.renderFrame()


def snap(a, name, x, y, heading, pitch=-4.0):
    a.x, a.y, a.heading, a.pitch = x, y, heading, pitch
    a.repose()
    frames(a)
    a.win.saveScreenshot(Filename.fromOsSpecific(str(out / f"{name}.png")))
    print("saved", name)


def heading_to(x0, y0, x1, y1):
    return math.degrees(math.atan2(-(x1 - x0), y1 - y0))


with tempfile.TemporaryDirectory() as folder:
    a = LastShift(Path(folder), language="kk")
    a.new()
    a.ui.quick()
    for key, title, x0, x1, y0, y1, door, side in SITE["rooms"]:
        inward = 1 if side == "north" else -1
        edge = 2 if side == "north" else -2
        dx, dy = door, edge + inward * .9
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        snap(a, f"{key}-1-door", dx, dy, heading_to(dx, dy, cx, cy))
        far = (x0 + .9 if door > cx else x1 - .9, (y1 - .9) if side == "north" else (y0 + .9))
        snap(a, f"{key}-2-corner", far[0], far[1], heading_to(*far, dx, dy))
    xs = [r[2] for r in SITE["rooms"]] + [r[3] for r in SITE["rooms"]]
    west, east = min(xs) + 1.5, max(xs) - 1.5
    snap(a, "C-1-west", west, 0, -90)
    snap(a, "C-2-east", east, 0, 90)
    # Фигура в коридоре, в 3 м перед игроком.
    a.site.visitor.show()
    a.site.visitor.setPos(west + 3.2, 0, floor_z(west + 3.2, 0))
    a.site.visitor.lookAt(west, 0, floor_z(west + 3.2, 0))
    snap(a, "F-figure", west, 0, -90, 2)
    a.destroy()
