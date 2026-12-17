"""Пользовательские настройки игры.

Настройки хранятся отдельно от сохранения смены, в файле settings.json
в профиле игрока (%LOCALAPPDATA%\\SongyAuysym). Повреждённый или устаревший
файл не ломает запуск: неизвестные поля пропускаются, неверные значения
заменяются значениями по умолчанию.
"""
from dataclasses import asdict, dataclass, fields
import json
import os
from pathlib import Path

LANGUAGES = ("kk", "ru")
REVISION = 3   # при изменении значений по умолчанию старые настройки обновляются

# Допустимые значения для переключателей в меню настроек.
VOLUME_STEPS = (0.0, 0.25, 0.4, 0.55, 0.7, 0.85, 1.0)
SENSITIVITY_STEPS = (0.1, 0.15, 0.2, 0.28, 0.38)
FOV_STEPS = (70, 78, 86, 94)
BRIGHTNESS_STEPS = (0.85, 1.0, 1.15, 1.3)


@dataclass
class Settings:
    language: str = "kk"
    volume: float = 0.55
    sensitivity: float = 0.2
    fov: int = 78
    brightness: float = 1.0
    fullscreen: bool = False
    smooth_mouse: bool = False
    subtitles: bool = True
    objective_marker: bool = False     # без метров на экране — страшнее; включается в настройках
    revision: int = REVISION

    def save(self, path: Path) -> None:
        """Атомарно записывает настройки (через временный файл)."""
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, path)
        except OSError:
            # Папка профиля недоступна для записи: игра продолжает работать
            # с настройками в памяти.
            pass

    @classmethod
    def load(cls, path: Path) -> "Settings":
        result = cls()
        try:
            data = json.loads(path.read_text("utf-8"))
        except (OSError, ValueError):
            return result
        if not isinstance(data, dict):
            return result
        for field in fields(cls):
            value = data.get(field.name)
            default = getattr(result, field.name)
            # bool является подклассом int, поэтому типы сравниваются строго.
            if type(value) is type(default) or (isinstance(default, float) and type(value) is int):
                setattr(result, field.name, type(default)(value))
        if data.get("revision", 1) < REVISION:
            # Новые значения по умолчанию: тише звук, отзывчивее мышь.
            fresh = cls()
            result.volume, result.sensitivity = fresh.volume, fresh.sensitivity
            result.smooth_mouse = fresh.smooth_mouse
            result.revision = REVISION
        if result.language not in LANGUAGES:
            result.language = "kk"
        result.volume = min(1.0, max(0.0, result.volume))
        result.sensitivity = min(0.5, max(0.03, result.sensitivity))
        result.fov = int(min(100, max(60, result.fov)))
        result.brightness = min(1.5, max(0.6, result.brightness))
        return result


def next_value(steps, current):
    """Следующее значение из списка (по кругу) — для кнопок-переключателей."""
    for value in steps:
        if value > current + 1e-3:
            return value
    return steps[0]
