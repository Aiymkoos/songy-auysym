"""План объекта: вид сверху на настоящую 3D-сцену без потолков.

    python tools/make_map.py        → assets/map.jpg

Сцена та же, что в игре. В шейдеры на время съёмки добавляется срез по высоте
(потолки и верх стен не рисуются), дымка выключается. Границы кадра — MAP_BOX в screens.py.
"""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import main  # noqa: E402

main.configure(SimpleNamespace(size="1280x720", verify="x"))
from panda3d.core import (Filename, FrameBufferProperties, GraphicsOutput, GraphicsPipe, OrthographicLens,  # noqa: E402
                          PNMImage, Shader, Texture, Vec4, WindowProperties, loadPrcFileData)

loadPrcFileData("", "jpeg-quality 90")
import world  # noqa: E402
from screens import BACK, MAP_BOX  # noqa: E402

CUT = 2.05                      # выше этой высоты ничего не рисуется
STAIRS = "world.x > 14.7 && world.y > 2.2 ? min(2.7, (world.y - 2.) * .45) : 0."      # подвал ниже коридора
WIDTH = 1600


def cut_shaders():
    """Копии шейдеров, в которых всё выше среза отбрасывается."""
    folder = Path(tempfile.mkdtemp())
    light = (ROOT / "assets/lighting.glsl").read_text("utf-8")
    real = Shader

    class Cut:
        SL_GLSL = real.SL_GLSL

        @staticmethod
        def load(lang, vert, frag):
            name = Filename(frag).getBasename()
            if name in ("scene.frag", "model.frag", "prop.frag"):
                text = (ROOT / "assets" / name).read_text("utf-8").replace('#pragma include "lighting.glsl"', light)
                text = text.replace("void main(){", f"void main(){{\n    if(world.z > {CUT} - ({STAIRS})) discard;", 1)
                (folder / name).write_text(text, "utf-8")
                frag = Filename.fromOsSpecific(str(folder / name))
            return real.load(lang, vert, frag)
    world.Shader = Cut


def shoot():
    cut_shaders()
    from game import LastShift
    from night import CASES, STEP_INDEX, Record
    app = LastShift(Path(tempfile.mkdtemp()), language="kk")
    app.record = Record()
    app.record.index = STEP_INDEX["radio-first"]            # обычный свет начала смены
    app.record.closed = [c["id"] for c in CASES]
    app.restore()
    app.torch = False
    for beam in app.render.findAllMatches("**/shafts"):
        beam.hide()
    app.render.setShaderInput("haze", Vec4(0, 0, 0, 0))
    x0, x1, y0, y1 = MAP_BOX
    height = round(WIDTH * (y1 - y0) / (x1 - x0))
    lens = OrthographicLens()
    lens.setFilmSize(x1 - x0, y1 - y0)
    lens.setNearFar(1, 200)
    fb = FrameBufferProperties()
    fb.setRgbaBits(8, 8, 8, 8)
    fb.setDepthBits(24)
    view = app.graphicsEngine.makeOutput(app.pipe, "map", -50, fb, WindowProperties.size(WIDTH * 2, height * 2),
                                         GraphicsPipe.BFRefuseWindow, app.win.getGsg(), app.win)
    texture = Texture()
    view.addRenderTexture(texture, GraphicsOutput.RTMCopyRam)
    view.setClearColor(Vec4(*BACK))
    view.setClearColorActive(True)
    eye = app.makeCamera(view, lens=lens, scene=app.render)
    eye.reparentTo(app.render)
    eye.setPosHpr((x0 + x1) / 2, (y0 + y1) / 2, 60, 0, -90, 0)
    for _ in range(12):
        app.elapsed += .03
        app.site.update(app, .03)
        app.render.setShaderInput("haze", Vec4(0, 0, 0, 0))
        app.graphicsEngine.renderFrame()
    big = PNMImage()
    texture.store(big)
    big.removeAlpha()
    small = PNMImage(WIDTH, height)
    small.boxFilterFrom(0.5, big)
    out = ROOT / "assets/map.jpg"
    small.write(Filename.fromOsSpecific(str(out)))
    print(out.name, small.getXSize(), small.getYSize(), out.stat().st_size // 1024, "КБ")


if __name__ == "__main__":
    shoot()
