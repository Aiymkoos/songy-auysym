"""Сжатие комнат: из помещений вырезаются пустые полосы, стены сдвигаются внутрь.

Уровень по-прежнему проектируется в «исходных» координатах (tools/site_src.json,
tools/build_site.py, tools/make_props.py), а здесь описано, какие полосы убрать.
Всё, что лежит за полосой, сдвигается к двери; то, что внутри полосы, схлопывается
в её край (мелкая мебель в ней просто пропадает). Коридор не трогаем никогда.

sq(x, y)          — новая точка для исходной точки (станции, камеры, точки на карте)
sq_rect(...)      — новый прямоугольник (блокеры, тени); None, если он схлопнулся
room_of(x, y)     — ключ помещения в исходных координатах (None — коридор/снаружи)
bounds(key)       — новые границы комнаты
"""

# Исходные границы: x0, x1, y0, y1, сторона двери (север — комната выше коридора).
ROOMS = {
    "G": (-21.0, -9.0, 2.0, 13.0, "north"),
    "W": (-6.0, 12.0, 2.0, 19.0, "north"),
    "E": (-8.0, 5.0, -14.0, -2.0, "south"),
    "T": (15.0, 23.0, 2.0, 20.0, "north"),
}
# Полосы: (ось, от, до). Уезжает сторона, дальняя от двери по оси y; по оси x — правая.
STRIPS = {
    "G": [("y", 4.4, 6.4)],
    "W": [("x", 1.0, 4.0), ("y", 13.0, 15.0)],
    "E": [("x", -0.4, 1.5), ("y", -5.7, -3.7)],
    "T": [("y", 13.0, 15.6)],
}
DOOR_SIDE_MARGIN = 2.2      # |y| меньше этого — коридор, его стены, плинтус и дверные косяки (они выступают до 2,18)


def room_of(x, y, pad=0.0):
    for key, (x0, x1, y0, y1, side) in ROOMS.items():
        if not (x0 - pad <= x <= x1 + pad):
            continue
        if side == "north" and DOOR_SIDE_MARGIN < y <= y1 + pad:
            return key
        if side == "south" and y0 - pad <= y < -DOOR_SIDE_MARGIN:
            return key
    return None


def _axis(v, a, b, shift_low):
    width = b - a
    if shift_low:                       # дальняя сторона — меньшие значения (комната южнее коридора)
        if v >= b:
            return v
        return b if v > a else v + width
    if v <= a:
        return v
    return a if v < b else v - width


def _map(key, x, y):
    side = ROOMS[key][4]
    for axis, a, b in STRIPS.get(key, ()):
        if axis == "x":
            x = _axis(x, a, b, False)
        else:
            y = _axis(y, a, b, side == "south")
    return x, y


def sq(x, y, pad=0.0):
    key = room_of(x, y, pad)
    return (x, y) if key is None else _map(key, x, y)


def sq_point(p, pad=0.0):
    """Точка (x, y, z) -> (x', y', z)."""
    x, y = sq(p[0], p[1], pad)
    return (x, y) + tuple(p[2:])


def sq_face(points, pad=0.25):
    """Все вершины одной грани едут вместе: помещение определяется по её центру."""
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    key = room_of(cx, cy, pad)
    if key is None:
        return points
    return [(_map(key, p[0], p[1]) + (p[2],)) for p in points]


def sq_rect(xa, xb, ya, yb, pad=0.0):
    """Прямоугольник по центру определяет помещение; концы переносятся по отдельности."""
    key = room_of((xa + xb) / 2, (ya + yb) / 2, pad)
    if key is None:
        return [xa, xb, ya, yb]
    x0, y0 = _map(key, xa, ya)
    x1, y1 = _map(key, xb, yb)
    lo_x, hi_x = sorted((x0, x1))
    lo_y, hi_y = sorted((y0, y1))
    if (xb - xa) > .3 and hi_x - lo_x < .3 * (xb - xa):
        return None
    if (yb - ya) > .3 and hi_y - lo_y < .3 * (yb - ya):
        return None
    return [lo_x, hi_x, lo_y, hi_y]


def in_strip(x, y, pad=0.0):
    """Точка строго внутри вырезаемой полосы: такая мелочь исчезает вместе с полосой."""
    key = room_of(x, y, pad)
    if key is None:
        return False
    for axis, a, b in STRIPS.get(key, ()):
        v = x if axis == "x" else y
        if a + .12 < v < b - .12:
            return True
    return False


def bounds(key):
    x0, x1, y0, y1, side = ROOMS[key]
    nx0, ny0 = _map(key, x0, y0)
    nx1, ny1 = _map(key, x1, y1)
    return sorted((nx0, nx1)) + sorted((ny0, ny1))
