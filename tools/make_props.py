"""Собирает data/props.json: все модели предметов и их расстановку по объекту."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import squeeze as SQ

root = Path(sys.argv[1])
props = []


SQUEEZE = [True]      # выключается для светильников: их координаты уже взяты из сжатого set.json


def add(model, pos=None, h=0, **extra):
    item = {"model": model}
    if SQUEEZE[0]:
        if pos is not None:
            if SQ.in_strip(pos[0], pos[1], .3):
                return
            pos = (*SQ.sq(pos[0], pos[1], .3), *pos[2:])
        if "block" in extra:
            moved = SQ.sq_rect(*extra["block"])
            if moved is None:
                return
            extra["block"] = [round(v, 3) for v in moved]
        if "run" in extra:
            (xa, ya, za), (xb, yb, zb), seg = extra["run"]
            xa, ya = SQ.sq(xa, ya, .3)
            xb, yb = SQ.sq(xb, yb, .3)
            extra["run"] = [[xa, ya, za], [xb, yb, zb], seg]
    if pos is not None:
        item["pos"] = [round(v, 3) for v in pos]
    if h:
        item["h"] = h
    item.update(extra)
    props.append(item)


# --- Светильники: по одному корпусу над каждой потолочной лампой ---------------
lamps = json.loads((root / "assets/set.json").read_text("utf-8"))["lamps"]
SQUEEZE[0] = False
for i, (x, y, z, *_rest, zone, fixture) in enumerate(lamps):
    if not fixture:
        continue
    if zone == "T":
        continue
    top = {"C": 2.995, "G": 2.995, "E": 2.995, "W": 3.595}.get(zone, 2.995)   # потолок по помещениям
    add("mounted_fluorescent_lights", (x, y, top), 0 if zone == "C" else 90, lamp=i)
# Подвал: подвесная промышленная лампа над регистратором и лампа в клетке у пандуса.
add("hanging_industrial_lamp", (20.0, 14.0, -.15), lamp=13, hang=.4)
add("caged_hanging_light", (19.0, 5.0, 1.68), 90, lamp=14)
add("industrial_wall_lamp", (15.16, 11.0, -0.9), 90, lamp=13, anchor="back")
add("industrial_wall_lamp", (22.84, 6.5, 0.2), -90, lamp=14, anchor="back")

SQUEEZE[0] = True
# --- Караулка -----------------------------------------------------------------
for x in (-18.6, -16.6, -14.6, -12.6):
    add("metal_office_desk", (x, 11.3, 0))
props[-1]["block"] = [round(v, 3) for v in SQ.sq_rect(-19.6, -11.6, 10.83, 11.77)]
for x, feed in ((-17.3, 0), (-15.5, 1), (-13.8, 2)):
    add("Television_01", (x, 11.45, 0.79), scale=1.5, feed=feed)
add("Television_01", (-15.5, 11.55, 1.48), scale=1.3, feed=3)
add("modern_arm_chair_01", (-17.6, 10.2, 0), 180, block=[-18.01, -17.19, 9.7, 10.7])
add("modern_arm_chair_01", (-13.9, 10.2, 0), 180, block=[-14.31, -13.49, 9.7, 10.7])
add("desk_lamp_arm_01", (-19.15, 11.55, 0.79), 180)
add("clipboard", (-19.0, 10.98, 0.79), scale=1.2)
add("binder_notebook", (-12.65, 11.05, 0.79))
add("vintage_flashlight", (-18.1, 11.0, 0.79), 60)
add("plastic_thermos", (-16.95, 11.6, 0.79))
add("office_notepads", (-16.15, 10.98, 0.79), 5, scale=0.42)
add("alarm_clock_01", (-14.35, 11.05, 0.79), 20)
add("stationery_supplies", (-13.3, 11.45, 0.79), 10)
add("cigarette_pack", (-12.05, 11.15, 0.79), 30)
add("cassette_player", (-11.95, 11.55, 0.9), -20, anchor="bottom")
add("wall_clock", (-11.3, 12.91, 2.55), scale=1.4)
add("metal_office_desk", (-10.55, 6.8, 0), scale=[0.75, 0.9, 1.0], block=[-11.3, -9.8, 6.37, 7.23])
add("vintage_radio_transceiver", (-10.55, 6.85, 0.79), -90)
add("SchoolChair_01", (-11.85, 6.8, 0), 90, block=[-12.19, -11.51, 6.52, 7.08])
add("drawer_cabinet", (-9.35, 4.6, 0), -90, block=[-9.6, -9.1, 4.03, 5.17])
add("metal_office_desk", (-11.6, 2.45, 0), scale=[0.62, 0.62, 1.0], block=[-12.22, -10.98, 2.15, 2.75])
add("vintage_electric_kettle", (-11.95, 2.5, 0.79))
add("old_gas_mask", (-20.88, 9.7, 2.05), 90, anchor="top")
add("rubber_boots", (-13.1, 9.25, 0), 20, change="coat")
add("blue_coat", (-13.9, 10.2, 0), 180, change="coat")      # на спинке правого кресла
add("coat_stand", (-20.6, 6.62, 0), 90, block=[-20.85, -20.35, 6.41, 6.86])   # у дивана

# --- Камеры наблюдения ----------------------------------------------------------
for i in range(4):
    add("security_camera_01", camera=i)

# --- Коридор ----------------------------------------------------------------------
add("korean_public_payphone_01", (-18.6, -1.805, 1.0), 180)
add("painted_wooden_bench", (13.0, -1.66, 0), 180, block=[12.42, 13.58, -1.92, -1.4])
add("WetFloorSign_01", (2.0, 0.9, 0), 30, block=[1.83, 2.17, 0.72, 1.08])
add("wheelchair_01", (17.3, -1.2, 0), 200, block=[16.85, 17.75, -1.75, -0.65])
add("fire_alarm", (-8.4, 1.913, 1.55))
add("fire_alarm", (10.5, -1.913, 1.55), 180)
add("korean_fire_extinguisher_01", (-7.1, 1.78, 0), block=[-7.26, -6.94, 1.55, 1.95])
# Трубы под потолком коридора (вместо условных цилиндров).
add("modular_pipes", part="pipe_200cm_metal", anchor="center", hpr=[0, 0, 90], run=[[-21.9, -1.25, 2.6], [22.9, -1.25, 2.6], 2.0])
add("modular_pipes", part="pipe_200cm_metal", anchor="center", hpr=[0, 0, 90], run=[[-21.9, 1.58, 2.68], [22.9, 1.58, 2.68], 2.0])
add("modular_pipes", part="pipe_thin_200cm_metal", anchor="center", run=[[-21.9, -1.52, 2.42], [22.9, -1.52, 2.42], 2.0])
# Выключатели и кабели у дверей.
for x, y, h in ((-13.5, 2.085, 180), (4.6, 2.085, 180), (-0.6, -2.085, 0)):
    add("modular_electric_cables", (x, y, 1.3), h, part="cable_lightswitch", anchor="back")

# --- Склад ------------------------------------------------------------------------
add("metal_office_desk", (-3.7, 12.2, 0), scale=[0.93, 1.0, 1.0], block=[-4.63, -2.77, 11.73, 12.67])
add("office_notepads", (-3.95, 12.15, 0.79), 8, scale=0.45)
add("clipboard", (-3.15, 12.0, 0.79), -20)
add("modular_airduct_rectangular_01", part="modular_airduct_rectangular_01_tripple_01", anchor="center",
    run=[[-1.1, 2.4, 3.2], [-1.1, 18.9, 3.2], 1.8])       # подальше от камеры 02 (x = 1.0)
add("Barrel_01", (-4.2, 18.2, 0), 10, block=[-4.5, -3.9, 17.9, 18.5])
add("Barrel_01", (-3.55, 18.45, 0), 75, block=[-3.85, -3.25, 18.15, 18.75])
add("Barrel_01", (-3.9, 17.6, 0), 140, block=[-4.2, -3.6, 17.3, 17.9])
add("Barrel_02", (-2.9, 18.55, 0), 20, block=[-3.15, -2.65, 18.3, 18.8])
add("hand_truck", (6.5, 11.6, 0), 30, block=[6.1, 6.9, 11.2, 12.0])
for pos, h in (((10.0, 3.35, 0.14), 5), ((10.45, 3.7, 0.14), 98), ((10.2, 3.45, 0.48), 40),
               ((10.25, 17.9, 0.14), 0), ((10.6, 18.15, 0.14), 90), ((8.9, 18.1, 0.14), 15)):
    add("cardboard_box_01", pos, h)
add("cardboard_box_01", (-4.85, 8.3, 0), 30, block=[-5.15, -4.55, 8.0, 8.6])
add("steel_frame_shelves_01", (-5.665, 6.6, 0), 90, block=[-5.92, -5.41, 6.05, 7.15])
add("steel_frame_shelves_01", (-5.665, 13.6, 0), 90, block=[-5.92, -5.41, 13.05, 14.15])
add("steel_frame_shelves_02", (-5.665, 16.0, 0), 90, block=[-5.92, -5.41, 15.7, 16.3])
add("worn_metal_rack", (11.615, 7.0, 0), -90, block=[11.31, 11.92, 6.54, 7.46])
add("worn_metal_rack", (11.615, 13.6, 0), -90, block=[11.31, 11.92, 13.14, 14.06])
add("tool_cart", (9.7, 9.4, 0), 90, block=[9.32, 10.08, 8.77, 10.03])
add("metal_tool_chest", (9.7, 9.4, 0.96), 90)
add("wooden_crate_01", (-4.9, 9.4, 0), 90, block=[-5.11, -4.69, 8.99, 9.81])
add("plastic_crate_01", (7.8, 3.0, 0), block=[7.6, 8.0, 2.75, 3.25])
add("plastic_crate_01", (7.8, 3.0, 0.265), 15)
add("ladder_sectioned_01", (10.6, 18.86, 0))
add("wooden_broom", (-5.75, 2.6, 0.12), 90)

# --- Щитовая ------------------------------------------------------------------------
add("korean_fire_extinguisher_01", (-7.6, -2.75, 0), 90, block=[-7.8, -7.4, -2.92, -2.58])
add("power_box_01", (-7.865, -10.5, 1.5), 90)
add("power_box_01", (-7.865, -11.15, 1.5), 90)
add("utility_box_01", (4.7, -10.45, 0), -90, block=[4.47, 4.92, -10.72, -10.18])
add("utility_box_01", (4.7, -11.0, 0), -90, block=[4.47, 4.92, -11.27, -10.73])
add("utility_box_02", (4.705, -7.0, 0), -90, block=[4.48, 4.92, -7.46, -6.54])
add("metal_office_desk", (2.5, -8.1, 0), block=[1.5, 3.5, -8.58, -7.62])
add("metal_stool_01", (2.5, -8.95, 0), block=[2.32, 2.68, -9.13, -8.77])
add("metal_tool_chest", (-7.2, -13.2, 0), 90, block=[-7.41, -6.99, -13.57, -12.83])
add("modular_electric_cables", h=90, part="cable_straight_long", anchor="back", run=[[-7.915, -10.8, 1.8], [-7.915, -10.8, 3.0], 0.61])

# --- Подвал ---------------------------------------------------------------------------
add("metal_office_desk", (20.9, 16.4, -2.7), scale=[1.05, 1.0, 1.0], block=[19.85, 21.95, 15.92, 16.88])
add("portable_generator", (16.6, 18.6, -2.7), block=[16.18, 17.02, 18.3, 18.9])
add("metal_jerrycan", (17.45, 18.95, -2.7), 15, block=[17.25, 17.65, 18.82, 19.08])
add("modular_industrial_pipes_01", (15.215, 16.5, -1.75), 90, block=[15.0, 15.4, 15.8, 17.2])
add("propane_tank", (15.6, 19.45, -2.7), block=[15.42, 15.78, 19.27, 19.63])
add("propane_tank", (16.05, 19.5, -2.7), 40, block=[15.87, 16.23, 19.32, 19.68])
add("Barrel_02", (22.35, 19.3, -2.7), block=[22.1, 22.6, 19.05, 19.55])
add("modular_pipes", part="pipe_200cm_metal", anchor="bottom", run=[[22.8, 18.2, -2.7], [22.8, 18.2, .4], 2.0])

# --- Поверх: моделей дверей нет, окна — части здания --------------------------------
# --- Уплотнение комнат: модели, выбранные в tools/build_site.py (координаты исходные, сжатие применяет add) ---
SQUEEZE[0] = True
dress = root / "tools/site_dress.json"
if dress.exists():
    for item in json.loads(dress.read_text("utf-8")):
        add(item["model"], tuple(item["pos"]), item["h"])

data = {
    "note": "Расстановка моделей предметов, собирается скриптом tools/make_props.py. "
            "pos — x, y, z (м); h/hpr — поворот; block — [xmin, xmax, ymin, ymax] для коллизий; "
            "part/anchor/run — детали наборов (трубы, кабели, короба); lamp — светильник лампы N; "
            "feed — экран камеры N; camera — корпус камеры N; change — появляется по сюжету.",
    "props": props,
}
(root / "data/props.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf-8")
print(len(props), "entries")
