"""«Ауысымшы»: пальто, волосы, сапоги и позы ходьбы. Запускается в Blender:

    blender -b --factory-startup -P tools/blender/shifter.py

Основа — модель Microsoft Rocketbox (MIT) из assets_src/rocketbox. От неё остаются
голова, рукава, кисти и голени; скрипт строит поверх них:
* длинное закрытое пальто с воротником, поясом и пуговицами — по лучам к телу;
* сапоги и мокрые волосы полосами, которые свисают на лицо и грудь;
* позы: 0 — стоит, 1…12 — цикл ходьбы (руки висят, голова завалена набок).
Скелет считается здесь же (numpy), в игру попадают готовые позы: кадр выбирается
по пройденному пути, поэтому ноги не скользят. Результат: assets_src/blender/shifter.npz,
дальше — python tools/make_shifter.py (текстуры и .bam).
"""
import math
import random
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "assets_src" / "rocketbox" / "Female_Adult_09" / "Female_Adult_09.fbx"
OUT = ROOT / "assets_src" / "blender" / "shifter.npz"
WALK = 12                       # кадров в цикле ходьбы
rng = random.Random(17)


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# --- исходник -------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.fbx_import(filepath=str(SOURCE))
body = next(o for o in bpy.data.objects if o.type == "MESH")
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
bpy.context.view_layer.update()
mesh = body.data
mesh.calc_loop_triangles()
BONES = [b.name.replace("Bip01 ", "") for b in rig.data.bones]
INDEX = {n: i for i, n in enumerate(BONES)}
PARENT = [INDEX[b.parent.name.replace("Bip01 ", "")] if b.parent else -1 for b in rig.data.bones]
JOINT = np.array([rig.matrix_world @ b.head_local for b in rig.data.bones])
REST = np.array([body.matrix_world @ v.co for v in mesh.vertices])
turn = body.matrix_world.to_3x3().inverted().transposed()
WEIGHT = np.zeros((len(REST), len(BONES)))
names = {g.index: g.name.replace("Bip01 ", "") for g in body.vertex_groups}
for v in mesh.vertices:
    for g in v.groups:
        if names[g.group] in INDEX:
            WEIGHT[v.index, INDEX[names[g.group]]] += g.weight
WEIGHT /= np.maximum(WEIGHT.sum(1, keepdims=True), 1e-6)
ARM = [i for i, n in enumerate(BONES) if any(k in n for k in ("UpperArm", "Forearm", "Hand", "Finger"))]
SPINE = [INDEX[n] for n in ("Pelvis", "Spine", "Spine1", "Spine2", "Neck")]
arm_weight = WEIGHT[:, ARM].sum(1)
TRIS = [(tuple(t.vertices), tuple(t.loops), t.material_index) for t in mesh.loop_triangles]


def tree(select):
    tris = [t[0] for t in TRIS if select(t)]
    return BVHTree.FromPolygons([Vector(p) for p in REST], tris), tris


torso_tree, torso_tris = tree(lambda t: t[2] == 0 and max(arm_weight[list(t[0])]) < .3)
leg_tree = {s: tree(lambda t, s=s: t[2] == 0 and REST[t[0][0]][0] * s > 0 and REST[t[0][0]][2] < .7)[0] for s in (1, -1)}
head_tree, head_tris = tree(lambda t: t[2] == 1)


def radius(bvh, cx, cy, z, dx, dy, far=.7):
    """Расстояние от оси до поверхности в направлении (dx, dy) и номер треугольника."""
    hit = bvh.ray_cast(Vector((cx + dx * far, cy + dy * far, z)), Vector((-dx, -dy, 0)), far)
    return (far - hit[3], hit[2]) if hit[0] is not None else (None, None)


# --- части: вершины, нормали, касательные, uv, веса, треугольники --------------------
PARTS = {}


def add(name, points, normals, uvs, weights, tris):
    part = PARTS.setdefault(name, {"p": [], "n": [], "uv": [], "w": [], "t": [], "count": 0})
    base = part["count"]
    part["p"].append(np.asarray(points, float))
    part["n"].append(np.asarray(normals, float))
    part["uv"].append(np.asarray(uvs, float))
    part["w"].append(np.asarray(weights, float))
    part["t"].append(np.asarray(tris, int) + base)
    part["count"] += len(points)


def keep(name, select):
    """Часть исходной модели без изменений."""
    layer = mesh.uv_layers[0].data
    seen, points, normals, uvs, weights, tris = {}, [], [], [], [], []
    for verts, loops, material in TRIS:
        if not select(verts, material):
            continue
        tri = []
        for v, l in zip(verts, loops):
            n = turn @ Vector(mesh.corner_normals[l].vector)
            n.normalize()
            uv = layer[l].uv
            key = (v, round(uv[0], 5), round(uv[1], 5), round(n[0], 2), round(n[1], 2), round(n[2], 2))
            if key not in seen:
                seen[key] = len(points)
                points.append(REST[v]); normals.append(n); uvs.append(uv); weights.append(WEIGHT[v])
            tri.append(seen[key])
        tris.append(tri)
    add(name, points, normals, uvs, weights, tris)


def grid_normals(P, closed):
    """Нормали сетки P[строка, столбец] по соседям (наружу)."""
    du = np.roll(P, -1, 1) - np.roll(P, 1, 1)
    if not closed:
        du[:, 0], du[:, -1] = P[:, 1] - P[:, 0], P[:, -1] - P[:, -2]
    dv = np.gradient(P, axis=0)
    n = np.cross(du, dv)
    return n / np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)


def sheet(name, P, uv, W, closed=False, flip=False):
    """Поверхность из сетки точек; closed — столбцы замкнуты (последний повторяет первый)."""
    rows, cols = P.shape[:2]
    if closed:
        n = grid_normals(P[:, :-1], True)
        n = np.concatenate([n, n[:, :1]], 1)
    else:
        n = grid_normals(P, False)
    if flip:
        n = -n
    tris = []
    for j in range(rows - 1):
        for i in range(cols - 1):
            a, b, c, d = j * cols + i, j * cols + i + 1, (j + 1) * cols + i + 1, (j + 1) * cols + i
            tris += [(a, c, b), (a, d, c)] if flip else [(a, b, c), (a, c, d)]
    add(name, P.reshape(-1, 3), n.reshape(-1, 3), uv.reshape(-1, 2), W.reshape(-1, len(BONES)), tris)


def bone_weights(**share):
    w = np.zeros(len(BONES))
    for name, value in share.items():
        w[INDEX[name.replace("_", " ")]] += value
    return w / w.sum()


# --- пальто ------------------------------------------------------------------------
HEM, WAIST, TOP = .43, 1.055, 1.455
SEG, ROWS = 72, 52
zs = np.linspace(HEM, TOP, ROWS)
angle = [math.tau * i / SEG for i in range(SEG)]        # 0 — спереди (−Y), растёт к левой руке (+X)
dirs = [(math.sin(a), -math.cos(a)) for a in angle]


def axis_y(z):
    return float(np.interp(z, [.9, 1.05, 1.29, 1.45], [.022, .022, .03, .06]))


R = np.zeros((ROWS, SEG))
near = np.zeros((ROWS, SEG), int)
for j, z in enumerate(zs):
    for i, (dx, dy) in enumerate(dirs):
        r, tri = radius(torso_tree, 0, axis_y(z), max(z, .90), dx, dy)
        R[j, i] = min(r if r else .1, .19 / max(abs(dx), .35))      # у плеч лист не шире корпуса
        near[j, i] = torso_tris[tri][0] if tri is not None else 0
body_r = R.copy()
for _ in range(5):
    R = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4
    R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
R = np.maximum(R, body_r) + .014
hip = R[int(np.argmin(abs(zs - .92)))].copy()
for j, z in enumerate(zs):
    if z < .92:                                                     # полы: расширяются книзу и идут складками
        k = (.92 - z) / (.92 - HEM)
        for i, a in enumerate(angle):
            fold = math.sin(7 * a + .6) * .6 + math.sin(11 * a + 2.1) * .4
            R[j, i] = max(hip[i], .150) * (1 + .20 * k) + fold * .014 * k ** 1.2
    R[j] -= .010 * math.exp(-((z - WAIST) / .03) ** 2)               # пояс стягивает талию
for i, a in enumerate(angle):                                       # правая пола лежит поверх левой
    side = (a + math.pi) % math.tau - math.pi
    if -.62 < side < .16:
        R[:, i] += .008 * smooth(-.62, -.50, side)

W = np.zeros((ROWS, SEG, len(BONES)))
for j, z in enumerate(zs):
    for i, (dx, dy) in enumerate(dirs):
        w = np.zeros(len(BONES))
        w[SPINE] = WEIGHT[near[j, i]][SPINE]
        if w.sum() < .2:
            w[INDEX["Spine2"]] = 1
        w /= w.sum()
        t = 1 - smooth(.55, .99, z)
        left = smooth(-.12, .12, dx * R[j, i])
        legs = np.zeros(len(BONES))
        legs[INDEX["L Thigh"]], legs[INDEX["R Thigh"]] = left, 1 - left
        W[j, i] = w * (1 - .86 * t) + legs * .86 * t
P = np.array([[(dx * R[j, i], axis_y(z) + dy * R[j, i], z) for i, (dx, dy) in enumerate(dirs)] for j, z in enumerate(zs)])
wrap = lambda A: np.concatenate([A, A[:, :1]], 1)                   # noqa: E731
uv = np.array([[(i / SEG, (z - HEM) / (TOP - HEM)) for i in range(SEG + 1)] for z in zs])
sheet("coat", wrap(P), uv, wrap(W), closed=True)
inner = P.copy()
inner[:, :, :2] *= .965
sheet("coat", wrap(inner)[:14], uv[:14] * .5, wrap(W)[:14], closed=True, flip=True)     # изнанка полы


def on_coat(a, z, lift):
    j = float(np.interp(z, zs, range(ROWS)))
    i = a / math.tau * SEG
    j0, i0 = min(int(j), ROWS - 2), int(math.floor(i))
    fj, fi = j - j0, i - i0
    r = sum(R[j0 + dj, (i0 + di) % SEG] * wj * wi for dj, wj in ((0, 1 - fj), (1, fj)) for di, wi in ((0, 1 - fi), (1, fi)))
    w = W[j0 + (fj > .5), (i0 + (fi > .5)) % SEG]
    r += lift
    return (math.sin(a) * r, axis_y(z) - math.cos(a) * r, z), w


def band(points_of, us, vs, closed=False, name="coat", uv_box=(0, 1, 0, 1), flip=False):
    """Накладная деталь: points_of(u, v) → (точка, веса)."""
    data = [[points_of(u, v) for u in us] for v in vs]
    p = np.array([[d[0] for d in row] for row in data])
    w = np.array([[d[1] for d in row] for row in data])
    x0, x1, y0, y1 = uv_box
    t = np.array([[(x0 + (x1 - x0) * i / (len(us) - 1), y0 + (y1 - y0) * j / (len(vs) - 1)) for i in range(len(us))] for j in range(len(vs))])
    sheet(name, p, t, w, closed=closed, flip=flip)


# Пояс: выпуклая лента вокруг талии и свисающий конец.
profile = [(-.024, -.004), (-.022, .007), (0, .010), (.022, .007), (.024, -.004)]
band(lambda a, k: on_coat(a, WAIST + profile[k][0], profile[k][1]), [math.tau * i / 48 for i in range(49)], range(5),
     closed=True, uv_box=(0, 1, .02, .10))
for shift, length in ((-.10, .30), (-.03, .22)):
    band(lambda a, k, s=shift, n=length: on_coat(a + s + .05 * k, WAIST + .01 - n * k, .016 + .006 * math.sin(k * 3)),
         [-.06, -.03, 0, .03, .06], [1 - i / 8 for i in range(9)], uv_box=(.1, .2, .02, .2))
# Пуговицы.
for z in (1.33, 1.22, .93, .80, .67):
    c, w = on_coat(.055, z, .004)
    rim = [math.tau * i / 14 for i in range(15)]
    band(lambda a, k, c=c, w=w: ((c[0] + math.cos(a) * (0.0001, .010, .013, .013)[3 - k], c[1] - (.0, .006, .007, .005)[k],
                                  c[2] + math.sin(a) * (0.0001, .010, .013, .013)[3 - k]), w), rim, range(4),
         closed=True, name="boots")
# Воротник: стойка вокруг шеи, отогнутая наружу и вниз; спереди разрез, концы углом.
collar = [(.066, 1.445), (.070, 1.490), (.078, 1.520), (.094, 1.522), (.116, 1.495), (.140, 1.452), (.156, 1.425)]
neck_w, chest_w = bone_weights(Neck=.6, Spine2=.4), bone_weights(Spine2=1)


def collar_point(a, k):
    r, z = collar[k]
    front = 1 - smooth(.35, 1.5, min(a, math.tau - a))               # у горла концы ниже и острее
    side = abs(math.sin(a))
    r *= 1 + .10 * side + .05 * front
    z -= front * (.030 + .055 * smooth(2, 6, k)) + .012 * side * smooth(3, 6, k)
    y = .058 - .010 * front - (.035 * front * smooth(3, 6, k))
    return (math.sin(a) * r, y - math.cos(a) * r, z), neck_w * (1 - k / 6) + chest_w * k / 6


arc = [.20 + (math.tau - .40) * i / 40 for i in range(41)]
band(collar_point, arc, range(7), uv_box=(.05, .95, .80, .86))
band(lambda a, k: ((lambda q: ((q[0][0] * .985, q[0][1], q[0][2] - .004), q[1]))(collar_point(a, k))), arc, range(7),
     uv_box=(.05, .95, .80, .86), flip=True)

# Тёмный свитер под горло: закрывает разрез воротника.
band(lambda a, k: ((math.sin(a) * (.062 + .020 * (1 - k) ** 2), .062 - .030 * (1 - k) - math.cos(a) * (.064 + .020 * (1 - k) ** 2), 1.385 + .105 * k),
                   neck_w * k + chest_w * (1 - k)), [math.tau * i / 24 for i in range(25)], [i / 6 for i in range(7)],
     closed=True, name="body", uv_box=(.04, .16, .16, .34))

# --- сапоги -------------------------------------------------------------------------
for s, side in ((1, "L"), (-1, "R")):
    calf, foot = JOINT[INDEX[side + " Calf"]], JOINT[INDEX[side + " Foot"]]

    def shaft(a, k, s=s, side=side, calf=calf, foot=foot):
        z = .075 + .275 * k
        t = (z - foot[2]) / (calf[2] - foot[2])
        cx, cy = foot[0] + (calf[0] - foot[0]) * t, foot[1] + (calf[1] - foot[1]) * t
        r = radius(leg_tree[s], cx, cy, max(z, .10), math.sin(a), -math.cos(a), .16)[0] or .05
        r = max(.047 + .012 * k, min(r, .085)) + .006 + (.005 if k > .97 else 0)
        w = bone_weights(**{side + "_Calf": .25 + k, side + "_Foot": max(0, .55 - 2 * k)})
        return (cx + math.sin(a) * r, cy - math.cos(a) * r, z), w
    band(shaft, [math.tau * i / 20 for i in range(21)], [i / 9 for i in range(10)], closed=True, name="boots")


# --- исходные части ------------------------------------------------------------------
def body_part(verts, material):
    if material != 0:
        return False
    z = REST[list(verts)][:, 2]
    if max(arm_weight[list(verts)]) > .12:
        return True
    return min(z) > 1.36 or max(z) < .70


keep("body", body_part)
keep("head", lambda verts, material: material == 1)

# --- волосы --------------------------------------------------------------------------
coat_points = np.concatenate(PARTS["coat"]["p"])
coat_tris = np.concatenate(PARTS["coat"]["t"])
coat_tree = BVHTree.FromPolygons([Vector(p) for p in coat_points], [tuple(int(i) for i in t) for t in coat_tris])
CENTRE = Vector((0, .035, 1.615))
head_w, back_w = bone_weights(Head=1), bone_weights(Spine2=.7, Neck=.3)


def strand(a, end, width, lift, shift=0.0, variant=0):
    """Прядь: от макушки по черепу до уровня уха, затем вниз — по плечам и груди."""
    path = []
    for i in range(9):
        polar = math.radians(6 + 92 * i / 8)
        aa = a + shift * (i / 8 - 1)
        d = Vector((math.sin(aa) * math.sin(polar), -math.cos(aa) * math.sin(polar), math.cos(polar)))
        hit = head_tree.ray_cast(CENTRE + d * .4, -d, .4)
        r = .4 - hit[3] if hit[0] is not None else .1
        path.append(CENTRE + d * (r + lift))
    x, y, z = path[-1]
    r = math.hypot(x, y - CENTRE.y)
    dx, dy = x / r, (y - CENTRE.y) / r
    steps = 11
    for i in range(1, steps + 1):
        zz = z + (end - z) * i / steps
        r *= .985 if zz > 1.5 else 1.0
        need = 0.0
        for bvh in (head_tree, coat_tree):
            hit, _ = radius(bvh, 0, CENTRE.y, zz, dx, dy, .4)
            need = max(need, hit or 0)
        r = max(r + (need + lift + .010 - r) * (1 if need + lift + .010 > r else .12), .06)
        wave = .006 * math.sin(i * 1.1 + a * 5)
        path.append(Vector((dx * r - dy * wave, CENTRE.y + dy * r + dx * wave, zz)))
    pts, nrm, uvs, wts, tris = [], [], [], [], []
    for i, p in enumerate(path):
        ahead = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        out = (p - Vector((0, CENTRE.y, min(p.z, 1.62)))).normalized()
        across = ahead.cross(out).normalized()
        out = across.cross(ahead).normalized()
        t = i / (len(path) - 1)
        half = width * (.55 + .45 * smooth(0, .3, t)) * (1 - .55 * smooth(.75, 1, t)) / 2
        hang = 1 - smooth(1.36, 1.56, p.z)
        for k in (-1, 0, 1):
            pts.append(p + across * half * k - out * .004 * abs(k))
            nrm.append((out + across * .45 * k).normalized())
            uvs.append(((variant + .5 + .46 * k) / 8, 1 - t))
            wts.append(head_w * (1 - .8 * hang) + back_w * .8 * hang)
        if i:
            b = i * 3
            for k in (0, 1):
                tris += [(b + k, b + k + 1, b + k - 2), (b + k, b + k - 2, b + k - 3)]
    add("hair", pts, nrm, uvs, wts, tris)


for layer, count in ((.003, 34), (.009, 30)):
    for i in range(count):
        a = math.radians(44 + 272 * (i + rng.random() * .6) / count)
        strand(a, rng.uniform(1.15, 1.32), rng.uniform(.030, .046), layer + rng.random() * .003, rng.uniform(-.25, .25), rng.randrange(8))
# Спереди пряди редкие: правый глаз закрыт, левый виден в просвет.
for deg, end, width in ((-42, 1.22, .030), (-36, 1.25, .028), (-29, 1.28, .024), (-22, 1.33, .020), (-12, 1.42, .011),
                        (42, 1.22, .030), (38, 1.27, .018)):
    strand(math.radians(deg), end, width, .008 + rng.random() * .004, rng.uniform(-.2, .2), rng.randrange(8))


# --- скелет и позы ----------------------------------------------------------------------
def rot(axis, degrees):
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    m = {"x": [[1, 0, 0], [0, c, -s], [0, s, c]], "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}
    return np.array(m[axis])


STRETCH = {"L Forearm": 1.13, "R Forearm": 1.13, "Neck": 1.18}       # чуть длиннее, чем у человека
for hand in ("L", "R"):
    for f in "1234":
        STRETCH[f"{hand} Finger{f}"] = STRETCH[f"{hand} Finger{f}1"] = 1.18


def posed(rotation):
    """Матрицы костей: rotation — имя кости → поворот 3×3 в мировых осях вокруг её сустава."""
    child = {PARENT[i]: i for i in range(len(BONES) - 1, -1, -1) if PARENT[i] >= 0}
    turn_, origin, skin = [None] * len(BONES), [None] * len(BONES), []
    scale = [np.eye(3)] * len(BONES)
    for i, name in enumerate(BONES):
        p = PARENT[i]
        own = rotation.get(name, np.eye(3))
        if p < 0:
            turn_[i], origin[i] = own, JOINT[i]
        else:
            turn_[i] = turn_[p] @ own
            origin[i] = origin[p] + turn_[p] @ scale[p] @ (JOINT[i] - JOINT[p])
        if name in STRETCH and i in child:
            along = JOINT[child[i]] - JOINT[i]
            along = along / np.linalg.norm(along)
            scale[i] = np.eye(3) + (STRETCH[name] - 1) * np.outer(along, along)
        skin.append((turn_[i] @ scale[i], origin[i] - turn_[i] @ scale[i] @ JOINT[i], turn_[i]))
    return skin


def pose(phase):
    """phase None — стоит; 0…1 — фаза шага."""
    r = {}
    for s, side in ((1, "L"), (-1, "R")):
        r[f"{side} UpperArm"] = rot("y", s * 36) @ rot("x", 3)
        r[f"{side} Forearm"] = rot("x", 9) @ rot("y", s * 4)
        r[f"{side} Hand"] = rot("x", -6)
        for f in "1234":
            r[f"{side} Finger{f}"] = rot("x", 6 + 3 * int(f))
    lean, roll, twist = 4, 0, 0
    if phase is not None:
        lean = 9
        for side, shift, swing in (("L", 0, 25), ("R", .5, 21)):       # правую ногу подволакивает
            f = math.tau * (phase + shift)
            thigh = -(swing * math.cos(f) + 3)
            knee = 7 + (40 if side == "L" else 27) * max(0, -math.sin(f + .25)) ** 1.2
            r[f"{side} Thigh"] = rot("x", thigh)
            r[f"{side} Calf"] = rot("x", knee)
            r[f"{side} Foot"] = rot("x", -(thigh + knee) * .72)
        roll = 3.5 * math.sin(math.tau * phase + .6)
        twist = 5 * math.cos(math.tau * phase)
        for s, side in ((1, "L"), (-1, "R")):                          # руки почти не качаются, висят
            r[f"{side} UpperArm"] = rot("x", 7 + 3 * s * math.cos(math.tau * phase)) @ r[f"{side} UpperArm"]
    r["Spine"] = rot("x", lean) @ rot("y", roll) @ rot("z", twist * .4)
    r["Spine2"] = rot("x", 5)
    r["Neck"] = rot("x", 8) @ rot("y", 7)
    r["Head"] = rot("y", 13 - roll) @ rot("x", 2) @ rot("z", -4)
    return r


# В исходнике ноги висят на «Spine», а ключицы на «Neck»: наклон корпуса и шеи им не нужен.
for i, name in enumerate(BONES):
    if name in ("L Thigh", "R Thigh"):
        PARENT[i] = INDEX["Pelvis"]
    if name.endswith("Clavicle"):
        PARENT[i] = INDEX["Spine2"]

data = {"parts": np.array(sorted(PARTS)), "walk": WALK}
flat = {}
for name, part in PARTS.items():
    p, n, t2, w, t = (np.concatenate(part[k]) for k in ("p", "n", "uv", "w", "t"))
    # Касательные (вдоль u) для карты рельефа.
    e1, e2 = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
    d1, d2 = t2[t[:, 1]] - t2[t[:, 0]], t2[t[:, 2]] - t2[t[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    det = np.where(abs(det) < 1e-12, 1e-12, det)
    tan = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det[:, None]
    bit = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det[:, None]
    ta, bi = np.zeros_like(p), np.zeros_like(p)
    for k in range(3):
        np.add.at(ta, t[:, k], tan / np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9))
        np.add.at(bi, t[:, k], bit / np.maximum(np.linalg.norm(bit, axis=1, keepdims=True), 1e-9))
    ta -= n * (ta * n).sum(1, keepdims=True)
    ta /= np.maximum(np.linalg.norm(ta, axis=1, keepdims=True), 1e-9)
    hand = np.where((np.cross(n, ta) * bi).sum(1) < 0, -1.0, 1.0)
    flat[name] = (p, n, ta, w)
    data[name + "_uv"], data[name + "_tri"], data[name + "_hand"] = t2.astype("f4"), t.astype("u2"), hand.astype("f4")

cycle = 0.0
previous = None
for k in range(WALK + 1):
    skin = posed(pose(None if k == 0 else (k - 1) / WALK))
    M = np.array([m[0] for m in skin])
    T = np.array([m[1] for m in skin])
    N = np.array([m[2] for m in skin])
    result = {}
    for name, (p, n, ta, w) in flat.items():
        q = np.einsum("vb,bij,vj->vi", w, M, p) + w @ T
        nn = np.einsum("vb,bij,vj->vi", w, N, n)
        tt = np.einsum("vb,bij,vj->vi", w, N, ta)
        result[name] = [q, nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9), tt]
    feet = result["body"][0]
    low = feet[:, 2].min()
    for name, (q, nn, tt) in result.items():
        q[:, 2] -= low                                          # опорная стопа на полу
        data[f"{name}_{k}"] = np.concatenate([q, nn, tt], 1).astype("f4")
    # Путь за цикл: насколько опорная стопа уезжает назад между кадрами.
    left = M[INDEX["L Foot"]] @ JOINT[INDEX["L Toe0"]] + T[INDEX["L Foot"]]
    right = M[INDEX["R Foot"]] @ JOINT[INDEX["R Toe0"]] + T[INDEX["R Foot"]]
    if k > 1:
        cycle += max(left[1] - previous[0][1], right[1] - previous[1][1], 0)
    previous = (left, right)
data["cycle"] = cycle * WALK / (WALK - 1)
OUT.parent.mkdir(parents=True, exist_ok=True)
np.savez_compressed(OUT, **data)
print("SHIFTER", {n: (len(f[0]), len(data[n + "_tri"])) for n, f in flat.items()}, "cycle", round(float(data["cycle"]), 3))
