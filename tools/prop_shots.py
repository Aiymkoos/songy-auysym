"""Кадр на каждую модель предмета: python tools/prop_shots.py ПАПКА [ширина высота] [имя,имя].

Камера ставится перед первой расстановкой модели (спереди по её повороту) и смотрит на центр.
PROP_DIST=1.4 — отойти дальше. Нужен, чтобы быстро проверить после замены моделей: размер, поворот, лицевая сторона, положение.
"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from panda3d.core import Filename, Vec3, loadPrcFileData  # noqa: E402

import main  # noqa: E402

out = Path(sys.argv[1] if len(sys.argv) > 1 else "qa/props").resolve()
w, h = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (640, 360)
only = set(sys.argv[4].split(",")) if len(sys.argv) > 4 else None
K = float(os.environ.get("PROP_DIST", "1"))  # множитель расстояния до модели
out.mkdir(parents=True, exist_ok=True)
main.configure(SimpleNamespace(size=f"{w}x{h}", verify=str(out)))
loadPrcFileData("", f"win-size {w} {h}")

from game import LastShift  # noqa: E402


def frames(a, n=6, dt=.03):
    for _ in range(n):
        a.events.update(dt, False)
        a.site.update(a, dt)
        a.graphicsEngine.renderFrame()


with tempfile.TemporaryDirectory() as folder:
    a = LastShift(Path(folder), language="kk")
    a.new()
    a.ui.quick()
    a.camLens.setFov(60)
    seen = set()
    for node in a.site.props:
        name = node.getName()
        if name in seen or (only and name not in only):
            continue
        seen.add(name)
        lo, hi = node.getTightBounds(a.render)
        centre = (lo + hi) * .5
        size = hi - lo
        span = max(size.x, size.y, size.z)
        front = a.render.getRelativeVector(node, Vec3(0, -1, 0))
        front.setZ(0)
        front.normalize()
        eye = centre + front * (span * 1.5 * K + .45) + Vec3(0, 0, min(.5, span * .25))
        a.camera.setPos(a.render, eye)
        a.camera.lookAt(a.render, centre)
        frames(a)
        a.win.saveScreenshot(Filename.fromOsSpecific(str(out / f"{name}.png")))
        print("saved", name)
    a.destroy()
