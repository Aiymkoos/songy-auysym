"""Картинки для экрана «Концовки»: кадр из сцены каждого финала.

    python tools/make_endings.py        → assets/ending-normal.jpg, ending-breach.jpg, ending-last.jpg

Сцены берутся из таблицы SHOTS (intro.py); FRAMES — какой кадр сцены и на какой его доле снимать.
"""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import main  # noqa: E402

main.configure(SimpleNamespace(size="1280x720", verify="x"))
from panda3d.core import Filename, PNMImage, loadPrcFileData  # noqa: E402

loadPrcFileData("", "jpeg-quality 90")
FRAMES = {"normal": (0, .8), "breach": (1, .8), "last": (2, .4)}
SIZE = (640, 360)                      # ровно половина кадра 1280×720


def shoot(folder=ROOT / "assets", frames=None):
    from game import LastShift
    from night import Record
    app = LastShift(Path(tempfile.mkdtemp()), language="kk")
    for name, (index, part) in (frames or FRAMES).items():
        key = name.split("-")[0]
        app.record = Record.finale(key)
        app.site.lights.reset()
        app.intro.start("end-" + key, lambda: None)
        app.intro.show(index)
        app.intro.clock = app.intro.length * part
        app.ui.clear()
        app.ui.curtain = lambda dark: None
        for _ in range(40):                     # свет и поза успевают установиться
            app.elapsed += .03
            app.intro.pose()
            app.site.update(app, .03)
            app.graphicsEngine.renderFrame()
        big, small = PNMImage(), PNMImage(*SIZE)
        assert app.win.getScreenshot(big)
        big.removeAlpha()
        small.boxFilterFrom(0.5, big)
        out = Path(folder) / f"ending-{name}.jpg"
        small.write(Filename.fromOsSpecific(str(out)))
        print(out.name, out.stat().st_size // 1024, "КБ")


if __name__ == "__main__":
    shoot()
