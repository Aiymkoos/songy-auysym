"""Данные сюжета, состояние смены (сохранение) и карта проходимости.

* SITE  — помещения, точки осмотра и камеры (data/site.json);
* STORY — правила, шаги, главы и финалы (data/night.json);
* CASES — шесть расследований (data/cases.json);
* SET   — данные, которые строит tools/build_site.py: препятствия,
  надписи, лампы (assets/set.json).

Record — всё, что нужно сохранить о текущей смене. Сохранение — JSON
в %LOCALAPPDATA%\\SongyAuysym\\post17.json. Шаг сохраняется и номером,
и идентификатором, поэтому правка сюжета не «сдвигает» старые сохранения.
"""
import hashlib
import json
import math
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SAVE_VERSION = 2


def read(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


SITE = read("data/site.json")
STORY = read("data/night.json")
CASES = read("data/cases.json")
SET = read("assets/set.json")
PROPS = read("data/props.json")["props"]
# Мебель-модели (data/props.json) тоже мешают пройти.
SET["blockers"] = SET["blockers"] + [prop["block"] for prop in PROPS if "block" in prop]
NIGHT = STORY["steps"]
STEP_INDEX = {step["id"]: i for i, step in enumerate(NIGHT)}
# Дела привязаны к шагу по идентификатору; для быстрых проверок — номер шага.
for _case in CASES:
    _case["gate_index"] = STEP_INDEX[_case["gate"]] if isinstance(_case["gate"], str) else _case["gate"]
STORY_FINGERPRINT = hashlib.sha1("|".join(step["id"] for step in NIGHT).encode()).hexdigest()[:12]
START_POS = [-20.6, 0.15, -90.0, 0.0]   # у проходной, лицом в коридор
# Короткая версия на 4–6 минут: те же шаги сюжета, но только главные механики.
SHORT_ROUTE = [STEP_INDEX[key] for key in
               ("feed-ghost-warehouse", "phone-bird", "board-second", "last-hour", "radio-handover", "log-final", "exit")]
SHORT_FLAGS = ["original"]              # катушка с записью уже у игрока (об этом говорит брифинг)
# Ответы короткой версии, которые ведут к каждому финалу (экран «Концовки»).
ENDING_CHOICES = {"normal": {"phone-bird": 1, "radio-handover": 0, "log-final": 0},
                  "breach": {"radio-handover": 1},
                  "last": {"phone-bird": 0, "radio-handover": 0, "log-final": 1}}


def ending(flags):
    """Какой из трёх финалов получил игрок — по флагам его решений."""
    flags = set(flags)
    if "transfer" in flags or {"witness", "named"} <= flags or {"signed", "named"} <= flags:
        return "breach"      # «Хаттаманы бұзу» — нарушение протокола
    if {"bird", "original", "blank", "testimony"} <= flags:
        return "last"        # «Соңғы ауысым» — последняя смена Алии
    return "normal"          # «Қалыпты ауысым» — обычная смена


def step_index(step_id):
    return STEP_INDEX[step_id]


class Record:
    """Состояние одной смены."""
    route = None        # короткая версия: номера её шагов; в сохранение не входит

    def __init__(self):
        self.index = 0             # номер текущего шага сюжета
        self.flags = []            # решения игрока
        self.notes = []            # журнал: [[заголовок, текст], ...]
        self.stamps = {}           # дело -> собранные улики
        self.closed = []           # закрытые дела
        self.pos = list(START_POS)
        self.finished = False
        self.events = []           # сработавшие страшные события

    @classmethod
    def short(cls):
        """Смена короткой версии."""
        record = cls()
        record.route = SHORT_ROUTE
        record.index = SHORT_ROUTE[0]
        record.flags = list(SHORT_FLAGS)
        return record

    @classmethod
    def finale(cls, key):
        """Короткая смена, доведённая до финала key: концовку можно показать без прохождения."""
        record = cls.short()
        while not record.finished:
            record.advance(ENDING_CHOICES[key].get(record.step["id"], 0))
        return record

    def past(self):
        """Уже пройденные шаги."""
        return [NIGHT[i] for i in self.route or range(len(NIGHT)) if i < self.index]

    @property
    def step(self):
        return NIGHT[self.index]

    @property
    def chapter(self):
        return next(c for c in reversed(STORY["chapters"]) if self.index >= c[0])

    @property
    def case(self):
        """Открытое расследование на текущем шаге или None (в короткой версии дел нет)."""
        if self.route:
            return None
        return next((c for c in CASES if c["gate_index"] == self.index and c["id"] not in self.closed), None)

    def passed(self, step_id):
        if self.route and STEP_INDEX[step_id] not in self.route:
            return False
        return self.index > STEP_INDEX[step_id] or self.finished

    def tasks(self):
        """Куда нужно подойти сейчас (ключи точек осмотра)."""
        case = self.case
        if case:
            found = self.stamps.get(case["id"], [])
            return [item[0] for item in case["items"] if item[0] not in found] or ["log"]
        key = self.step["st"]
        return ["monitor" if key.startswith("feed") else key]

    def narration(self, step):
        for flag, body in step.get("variants", {}).items():
            if flag in self.flags:
                return body
        return step["body"]

    def collect(self, station):
        case = self.case
        seen = self.stamps.setdefault(case["id"], [])
        if station not in seen:
            row = next(i for i in case["items"] if i[0] == station)
            seen.append(station)
            self.notes.append([case["id"] + " / " + row[1], row[2]])

    def close_case(self, title):
        case = self.case
        self.closed.append(case["id"])
        self.notes.append([title, case["options"][case["correct"]]])

    def advance(self, choice=0, note=None, entry_text=None):
        """Завершает шаг: запоминает решение и пишет запись в журнал."""
        step = self.step
        flag = step["flags"][choice] if "flags" in step else None
        if flag:
            self.flags.append(flag)
        text = note if note is not None else self.narration(step)
        if step["opts"] and entry_text:
            text += "\n\n" + entry_text
        if "replies" in step:
            text += "\n" + step["replies"][choice]
        self.notes.append([self.chapter[1] + " / " + step["title"], text])
        if self.index == len(NIGHT) - 1:
            self.finished = True
        elif self.route:
            self.index = next(i for i in self.route if i > self.index)
        else:
            self.index += 1

    # --- сохранение -------------------------------------------------------------
    def save(self, path):
        """Атомарная запись. Возвращает False, если файл записать не удалось."""
        data = dict(version=SAVE_VERSION, story=STORY_FINGERPRINT, step_id=self.step["id"], **self.__dict__)
        tmp = path.with_suffix(".tmp")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, path)
            return True
        except OSError:
            try:
                tmp.unlink()
            except OSError:
                pass
            return False

    @classmethod
    def load(cls, path):
        """Читает сохранение. Любая ошибка — None (игра начнётся заново)."""
        try:
            data = json.loads(path.read_text("utf-8-sig"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict) or data.get("version") not in (1, SAVE_VERSION):
            return None
        record = cls()
        for key, default in vars(cls()).items():
            if key not in data:
                if key in ("events",):
                    continue           # нет в сохранениях версии 1
                return None
            value = data[key]
            if type(value) is not type(default) and not (isinstance(default, list) and isinstance(value, list)):
                return None
            setattr(record, key, value)
        if data.get("step_id") in STEP_INDEX:
            record.index = STEP_INDEX[data["step_id"]]
        if not 0 <= record.index < len(NIGHT):
            return None
        if not all(isinstance(n, list) and len(n) == 2 and all(isinstance(s, str) for s in n) for n in record.notes):
            return None
        if not all(isinstance(f, str) for f in record.flags + record.closed + record.events):
            return None
        pos = record.pos
        if (len(pos) != 4 or not all(isinstance(n, (int, float)) and math.isfinite(n) for n in pos)
                or not walkable(pos[0], pos[1])):
            record.pos = list(START_POS)
        return record


# --- карта проходимости ------------------------------------------------------------
PLAYER_RADIUS = 0.255
DOOR_HALF_WIDTH = 1.15


def zone(x, y):
    """Ключ помещения в точке: C — коридор, G/W/E/T — комнаты, None — стена."""
    if -22 < x < 23 and -2 <= y <= 2:
        return "C"
    for key, _, xa, xb, ya, yb, _, _ in SITE["rooms"]:
        if xa < x < xb and ya <= y <= yb:
            return key
    return None


def floor_z(x, y):
    """Высота пола: в подвал ведёт пандус до -2.7 м."""
    return -min(2.7, max(0, (y - 2) * .45)) if zone(x, y) == "T" else 0


DYNAMIC_BLOCKERS = []   # закрытая рольставня караулки и т.п. (меняется во время игры)
SHUTTER = (-16.2, -13.8, 1.85, 2.15)   # где опускается рольставня


def under_shutter(x, y):
    """Стоит ли игрок в проёме: рольставню на него опускать нельзя, он застрянет."""
    xa, xb, ya, yb = SHUTTER
    r = PLAYER_RADIUS
    return xa - r < x < xb + r and ya - r < y < yb + r


def walkable(x, y):
    """Можно ли встать в точку: квадрат игрока целиком в помещении и не в предмете."""
    r = PLAYER_RADIUS
    if any(xa - r < x < xb + r and ya - r < y < yb + r for xa, xb, ya, yb in DYNAMIC_BLOCKERS):
        return False
    for dx, dy in ((r, r), (r, -r), (-r, r), (-r, -r)):
        if zone(x + dx, y + dy) is None:
            return False
    for _, _, xa, xb, _, _, door, side in SITE["rooms"]:
        boundary = 2 if side == "north" else -2
        if abs(y - boundary) < r + .09 and xa - r < x < xb + r and abs(x - door) > DOOR_HALF_WIDTH - r:
            return False
    return not any(xa - r < x < xb + r and ya - r < y < yb + r for xa, xb, ya, yb in SET["blockers"])


def nearest_walkable(x, y):
    """Ближайшая свободная точка: в старом сохранении игрок мог стоять там, где теперь мебель."""
    if walkable(x, y):
        return x, y
    for ring in range(1, 40):
        spots = [(x + math.cos(a * math.pi / 8) * ring * .1, y + math.sin(a * math.pi / 8) * ring * .1) for a in range(16)]
        for spot in spots:
            if walkable(*spot):
                return spot
    return START_POS[0], START_POS[1]
