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
    a.mode = "walk"
    for i, (x, h) in enumerate(((-18, -90), (-9, -90), (-3, -90), (3, -90), (9, -90), (16, -90), (21, 90), (8, 90))):
        snap(a, f"K-{i}", x, 0, h - 180 if h == -90 else h)
    a.destroy()
