"""Скриншоты заданий крупным планом: python tools/cu_shots.py OUT [kind ...]

Для каждого задания: кадр сразу после открытия, кадр после автопрохождения
части действий (stage.demo, если есть) и проверка solve()."""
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
from closeup_tasks import TASKS, DEMO  # noqa: E402

a = LastShift(out / "profile", language=sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] in ("kk", "ru") else "kk")
a.new()
a.ui.quick()
kinds = [k for k in sys.argv[2:] if k in TASKS] or list(DEMO)


def frames(n=30, dt=1 / 30):
    for _ in range(n):
        a.elapsed += dt
        a.closeup.tick(dt) if a.mode == "closeup" else None
        a.site.update(a, dt)
        a.graphicsEngine.renderFrame()


for name in kinds:
    kind, kw, steps = DEMO[name]
    done = []
    a.closeup.open(kind, lambda: (done.append(1), a.walk()), {"id": name, "buttons": ["СЕТЬ", "АРХИВ", "РЕЗЕРВ"],
                                                   "puzzle": ["РЕЗЕРВ", "СЕТЬ", "АРХИВ"]}, **kw)
    frames(40)
    a.win.saveScreenshot(Filename.fromOsSpecific(str(out / f"{name}-1.png")))
    if steps:
        steps(a.closeup.stage)
        frames(40)
        a.win.saveScreenshot(Filename.fromOsSpecific(str(out / f"{name}-2.png")))
    a.closeup.solve()
    assert done and a.mode != "closeup", name
    print("ok", name)
