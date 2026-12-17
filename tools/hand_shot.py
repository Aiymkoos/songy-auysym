"""Рука в заданиях: python tools/hand_shot.py OUT [kind ...] — курсор ставится на центр кадра."""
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
from panda3d.core import Filename, Point2  # noqa: E402
from closeup_tasks import TASKS, DEMO  # noqa: E402

a = LastShift(out / "profile", language="kk")
a.new()
a.ui.quick()
cu = a.closeup
spot = [Point2(-.1, -.05)]
cu.mouse_pos = lambda: Point2(spot[0])
kinds = [k for k in sys.argv[2:] if k in TASKS or k in DEMO] or list(DEMO)[:6]
for name in kinds:
    kind, kw, steps = DEMO[name]
    cu.open(kind, lambda: a.walk(), {"id": name, "buttons": ["СЕТЬ", "АРХИВ", "РЕЗЕРВ"], "puzzle": ["РЕЗЕРВ", "СЕТЬ", "АРХИВ"]}, **kw)
    for _ in range(50):
        a.elapsed += 1 / 30
        cu.tick(1 / 30)
        a.graphicsEngine.renderFrame()
    a.win.saveScreenshot(Filename.fromOsSpecific(str(out / f"{name}.png")))
    print("saved", name)
    cu.teardown()
    a.walk()
