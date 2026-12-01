# PyInstaller: папка с LastShift.exe для Windows x64 (dist/LastShift).
# Сборка:  .venv\Scripts\python.exe -m PyInstaller --noconfirm LastShift.spec
from importlib.metadata import distribution
from pathlib import Path

import panda3d

root = Path(SPECPATH)
pkg = Path(panda3d.__file__).parent
datas = [
    (str(root / "assets"), "assets"),
    (str(root / "data"), "data"),
    (str(root / "CREDITS.txt"), "."),
    (str(root / "THIRD-PARTY.txt"), "."),
    (str(pkg / "etc"), "panda3d/etc"),
    (str(pkg / "models/gui"), "panda3d/models/gui"),
    (str(pkg / "models/maps"), "panda3d/models/maps"),
]
# Тексты лицензий библиотек, которые попадают в сборку.
for name in ("panda3d", "panda3d-gltf", "pyinstaller"):
    dist = distribution(name)
    for f in dist.files or []:
        if f.name.lower().startswith(("license", "copying")):
            datas.append((str(dist.locate_file(f)), "licenses/" + name))
binaries = [(str(pkg / name), "panda3d") for name in
            ("libpandagl.dll", "libp3openal_audio.dll", "libp3ptloader.dll", "libpandaegg.dll")]
a = Analysis(
    [str(root / "main.py")],
    pathex=[str(root)],
    datas=datas,
    binaries=binaries,
    hiddenimports=["direct.gui.DirectGuiGlobals", "direct.extensions_native.NodePath_extensions",
                   "direct.showbase.Audio3DManager", "direct.filter.FilterManager"],
    excludes=["tkinter", "numpy", "matplotlib", "scipy", "IPython", "pytest", "pandas", "PIL",
              "simplepbr", "panda3d.bullet", "panda3d.ode", "panda3d.physx", "panda3d.vision"],
    noarchive=False,
)
pyz = PYZ(a.pure)
# Папка (onedir): ~150 МБ моделей и текстур не распаковываются при каждом запуске,
# поэтому игра стартует быстрее; для раздачи папка упаковывается в zip.
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="LastShift",
          icon=str(root / "assets/post17.ico"), version=str(root / "tools/version_info.txt"),
          debug=False, strip=False, upx=False, console=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="LastShift")
