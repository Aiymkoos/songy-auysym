# PyInstaller single-file Windows release, built from the project venv.
from importlib.metadata import distribution
from pathlib import Path
import panda3d
root = Path(SPECPATH)
pkg = Path(panda3d.__file__).parent
datas = [(str(root/"assets"),"assets"),(str(root/"data"),"data"),
         (str(root/"CREDITS.txt"),"."),(str(pkg/"etc"),"panda3d/etc"),
         (str(pkg/"models/gui"),"panda3d/models/gui"),
         (str(pkg/"models/maps"),"panda3d/models/maps")]
for name in ("panda3d","panda3d-gltf","pyinstaller"):
    dist = distribution(name)
    for f in dist.files or []:
        if f.name.lower().startswith(("license","copying")):
            datas.append((str(dist.locate_file(f)),"licenses/"+name))
bins=[(str(pkg/name),"panda3d") for name in ("libpandagl.dll","libp3openal_audio.dll","libp3ptloader.dll","libpandaegg.dll")]
a=Analysis([str(root/"main.py")],pathex=[str(root)],datas=datas,binaries=bins,hiddenimports=["direct.gui.DirectGuiGlobals","direct.extensions_native.NodePath_extensions"],excludes=["tkinter","numpy","matplotlib","scipy","IPython","pytest","pandas","PIL","simplepbr","panda3d.bullet","panda3d.ode","panda3d.physx","panda3d.vision"],noarchive=False)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,a.binaries,a.datas,[],name="LastShift",icon=str(root/"assets/post17.ico"),debug=False,strip=False,upx=False,console=False)

