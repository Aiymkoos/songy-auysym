"""Соңғы ауысым / Последняя смена — точка входа.

    python main.py                     обычный запуск
    python main.py --lang ru           язык интерфейса (kk или ru)
    python main.py --fullscreen        полноэкранный режим
    python main.py --size 1600x900     размер окна
    python main.py --verify qa         автоматическое прохождение всех трёх финалов
                                       (без окна; скриншоты и verification.json в папке qa)
    python main.py --test-window qa    короткая проверка настоящего окна и звука

Если игра падает, трейсбек записывается в %LOCALAPPDATA%\\SongyAuysym\\crash.log,
а в собранной версии (без консоли) показывается окно с сообщением.
"""
import argparse
import os
import sys
import tempfile
import traceback
from pathlib import Path

from panda3d.core import loadPrcFileData


def parse_args():
    parser = argparse.ArgumentParser(description="Соңғы ауысым — 3D психологический хоррор (Panda3D)")
    parser.add_argument("--verify", metavar="DIR", help="автоматическое прохождение без окна")
    parser.add_argument("--test-window", metavar="DIR", help="проверка окна, звука и движения")
    parser.add_argument("--lang", choices=("kk", "ru"), help="язык интерфейса")
    parser.add_argument("--fullscreen", action="store_true", help="полный экран")
    parser.add_argument("--size", metavar="WxH", help="размер окна, например 1600x900")
    return parser.parse_args()


def configure(args):
    """Настройки движка (PRC) — до создания ShowBase."""
    width, height = 1280, 720
    if args.size and "x" in args.size:
        try:
            width, height = (int(v) for v in args.size.lower().split("x", 1))
        except ValueError:
            pass
    loadPrcFileData("", f"""
window-title Songy Auysym | Post 17
win-size {width} {height}
win-fixed-size false
framebuffer-srgb false
sync-video true
textures-power-2 none
texture-minfilter linear-mipmap-linear
audio-library-name p3openal_audio
model-cache-dir
notify-level warning
""")
    if getattr(sys, "frozen", False):
        log = profile_folder() / "panda3d.log"
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            loadPrcFileData("", f"notify-output {log.as_posix()}")
        except OSError:
            pass
    if args.verify:
        loadPrcFileData("", "window-type offscreen\naudio-library-name null\nwin-size 1280 720")


def profile_folder():
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "SongyAuysym"


def report_crash():
    """Пишет трейсбек в crash.log и показывает сообщение (в сборке без консоли)."""
    text = traceback.format_exc()
    log = profile_folder() / "crash.log"
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(text, "utf-8")
    except OSError:
        pass
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        import ctypes
        message = ("Игра завершилась с ошибкой. / Ойын қатемен тоқтады.\n\n"
                   f"{text.strip().splitlines()[-1]}\n\nПодробности / Толығырақ:\n{log}")
        ctypes.windll.user32.MessageBoxW(None, message, "Соңғы ауысым", 0x10)
    else:
        sys.stderr.write(text)


def main():
    args = parse_args()
    configure(args)
    from game import LastShift
    if args.verify:
        from verify_shift import verify
        destination = Path(args.verify).resolve()
        destination.mkdir(parents=True, exist_ok=True)
        try:
            with tempfile.TemporaryDirectory() as folder:
                app = LastShift(Path(folder), language=args.lang or "ru")
                verify(app, destination)
                app.destroy()
        except Exception:
            (destination / "error.txt").write_text(traceback.format_exc(), "utf-8")
            sys.exit(1)
        return
    if args.test_window:
        from verify_shift import window_smoke
        with tempfile.TemporaryDirectory() as folder:
            app = LastShift(Path(folder), language=args.lang)
            window_smoke(app, Path(args.test_window))
            app.run()
        return
    try:
        app = LastShift(language=args.lang)
        if args.fullscreen and not app.settings.fullscreen:
            app.settings.fullscreen = True
            app.apply_screen()
        app.run()
    except SystemExit:
        raise
    except Exception:
        report_crash()
        sys.exit(1)


if __name__ == "__main__":
    main()
