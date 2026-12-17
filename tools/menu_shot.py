"""Снимок главного экрана и диалогов: python tools/menu_shot.py OUT [kk|ru]"""
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import main  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
main.configure(SimpleNamespace(size="1280x720", verify=str(out)))
from game import LastShift  # noqa: E402
from panda3d.core import Filename  # noqa: E402

a = LastShift(out / "profile", language=sys.argv[2] if len(sys.argv) > 2 else "kk")


def frames(n, dt=1 / 30):
    for _ in range(n):
        a.elapsed += dt
        a.tick(type("T", (), {"cont": 0})()) if False else None
        a.menu_scene(dt) if a.mode == "menu" else None
        a.site.update(a, dt)
        a.ui.reveal(dt)
        a.graphicsEngine.renderFrame()


def shot(name):
    a.win.saveScreenshot(Filename.fromOsSpecific(str(out / (name + ".png"))))


a.elapsed = 5
frames(60)
shot("menu")
a.new()
frames(10)
shot("brief")
a.ui.quick()
frames(10)
a.rules_page(0, a.walk)
frames(10)
shot("rules")
a.settings_page(back=a.walk)
frames(5)
shot("settings")
