"""Заранее запланированные страшные события (scripted scares).

Все события описаны в data/events.json. Каждое событие состоит из условия
запуска и короткой «партитуры» действий с задержками:

    {
      "id": "corridor-figure",
      "steps": [10, 12],            # диапазон шагов сюжета (включительно)
      "zone": "C",                  # помещение, где должен быть игрок
      "near": [x, y, radius],       # игрок ближе radius к точке
      "far": [x, y, radius],        # игрок дальше radius от точки
      "look": [x, y, z],            # игрок смотрит в сторону точки
      "no_case": true,              # только когда не идёт расследование
      "delay": 1.5,                 # сколько секунд условие должно держаться
      "until_step": true,           # петля звука длится, пока шаг не сменится
      "actions": [
        {"t": 0.0, "do": "flicker", "lamps": "C", "seconds": 1.2},
        {"t": 0.3, "do": "sound", "name": "knocks", "at": [x, y, z]},
        {"t": 0.8, "do": "phantom", "at": [x, y, z], "vanish": "torch"},
        {"t": 1.0, "do": "subtitle", "text": {"ru": "...", "kk": "..."}}
      ]
    }

В том же файле:
* "phases" — уровень сети и аварийный свет на отрезках сюжета;
* "changes" — что меняется в обстановке начиная с шага (пломба, пальто, следы).

Сработавшие события записываются в сохранение, поэтому после загрузки
они не повторяются. Проверка условий идёт только во время обхода (walk).
"""
import json
import math

from panda3d.core import Vec3

import i18n
from night import ROOT, zone


def load_script():
    try:
        return json.loads((ROOT / "data" / "events.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


class ScriptedEvents:
    """Проверяет условия событий и проигрывает их действия по времени."""

    def __init__(self, app):
        self.app = app
        script = load_script()
        self.events = script.get("events", [])
        self.phases = script.get("phases", [])
        self.changes = script.get("changes", [])
        self.timers = {}     # id -> сколько секунд условие уже выполняется
        self.running = []    # [событие, время с запуска, номер следующего действия]

    def reset(self):
        self.timers.clear()
        self.running.clear()

    def phase(self, index):
        """Состояние сети для шага сюжета: {"mains", "emergency", "ambient"}."""
        for phase in self.phases:
            first, last = phase["steps"]
            if first <= index <= last:
                return phase
        return {}

    # --- условия -------------------------------------------------------
    def matches(self, event):
        app = self.app
        record = app.record
        first, last = event.get("steps", [0, 999])
        if not first <= record.index <= last:
            return False
        if event.get("no_case") and record.case:
            return False
        if "zone" in event and zone(app.x, app.y) != event["zone"]:
            return False
        if "near" in event:
            x, y, radius = event["near"]
            if math.hypot(app.x - x, app.y - y) > radius:
                return False
        if "far" in event:
            x, y, radius = event["far"]
            if math.hypot(app.x - x, app.y - y) < radius:
                return False
        if "look" in event:
            target = Vec3(*event["look"]) - app.camera.getPos(app.render)
            target.normalize()
            forward = app.camera.getQuat(app.render).getForward()
            if target.dot(forward) < event.get("look_cos", 0.9):
                return False
        return True

    # --- главный цикл ----------------------------------------------------
    def update(self, dt, walking):
        record = self.app.record
        if walking:
            for event in self.events:
                key = event["id"]
                if key in record.events:
                    continue
                if self.matches(event):
                    self.timers[key] = self.timers.get(key, 0.0) + dt
                    if self.timers[key] >= event.get("delay", 0.0):
                        record.events.append(key)
                        self.running.append([event, 0.0, 0])
                else:
                    self.timers.pop(key, None)
        for entry in list(self.running):
            event, clock, cursor = entry
            clock += dt
            actions = event["actions"]
            while cursor < len(actions) and actions[cursor].get("t", 0.0) <= clock:
                self.perform(actions[cursor], event)
                cursor += 1
            entry[1], entry[2] = clock, cursor
            if cursor >= len(actions):
                self.running.remove(entry)

    # --- действия ---------------------------------------------------------
    def perform(self, action, event):
        app = self.app
        site = app.site
        kind = action["do"]
        if kind == "sound":
            volume = action.get("volume", 1.0)
            if "at" in action:
                app.audio.play_at(action["name"], Vec3(*action["at"]), volume)
            elif "behind" in action:
                app.audio.play_at(action["name"], app.behind(action["behind"]), volume)
            else:
                app.audio.play(action["name"], volume)
        elif kind == "loop":
            app.audio.loop(action["name"], action.get("volume", 0.6), action.get("at"),
                           until_step=app.record.index if event.get("until_step") else None,
                           station=action.get("station"))
        elif kind == "flicker":
            site.lights.flicker(action.get("lamps"), action.get("seconds", 1.0), action.get("depth", 0.85))
        elif kind == "lamps_off":
            site.lights.chase_off(action["lamps"], action.get("interval", 0.6))
        elif kind == "lamps_on":
            site.lights.restore(action.get("lamps"))
        elif kind == "blackout":
            site.lights.blackout(action.get("seconds", 2.0))
        elif kind == "phantom":
            if "ahead" in action:
                # Перед игроком на заданном расстоянии, по центру коридора.
                forward = app.camera.getQuat(app.render).getForward()
                forward.z = 0
                forward.normalize()
                spot = Vec3(app.x, app.y, 0) + forward * action["ahead"]
                if zone(app.x, app.y) == "C":
                    spot.y = max(-1.2, min(1.2, spot.y))
                    spot.x = max(-21.0, min(22.0, spot.x))
            else:
                spot = Vec3(*action["at"])
            site.phantom.appear(spot, action.get("heading"), action.get("vanish", "seconds"),
                                action.get("seconds", 2.5))
        elif kind == "subtitle":
            text = action["text"]
            if isinstance(text, dict):
                text = text.get(i18n.current) or text.get("ru", "")
            app.subtitle(text, action.get("seconds", 4.0))
        elif kind == "shake":
            app.player.shake(action.get("amount", 0.5))
        elif kind == "fear":
            app.scare(action.get("amount", 0.6))
        elif kind == "sensor":
            site.sensor_alarm(action.get("seconds", 3.0))
