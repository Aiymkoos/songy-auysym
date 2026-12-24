"""Процедурная low-poly модель объекта 17 → assets/site17.glb.

Версия 2.0: в цветах вершин хранится чистый цвет материала (albedo),
а освещение считает шейдер assets/scene.frag по списку ламп, который этот
скрипт записывает в assets/set.json. Номер материала закодирован в целой
части UV.x (64 * номер):
  0 — обычная поверхность, 1 — стена, 2 — пол, 3 — металл, 4 — картон,
  5 — светящаяся трубка/индикатор, 6 — линза аварийной лампы,
  7 — индикатор датчика С-2, 8 — потолок.
Мебель и техника (стол, мониторы, стулья, рация, лампа и т.д.) — модели
Poly Haven, их расставляет world.py по data/props.json.
Запуск: python tools/build_site.py (нужны Pillow и numpy).
"""
import io
import sys
import json
import math
import random
import struct
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT))
import squeeze as SQ
# Исходная планировка (tools/site_src.json). data/site.json получается из неё после сжатия комнат (squeeze.py).
layout = json.loads((ROOT / "tools/site_src.json").read_text("utf-8"))
rng = random.Random(1704)
positions, normals, colors, uvs = [], [], [], []
blockers, labels, lights = [], [], []
# Преграды, которых не хватало: сквозь эти предметы игрок проходил. Добавляются после расстановки,
# чтобы не сдвинуть случайную раскладку мелочей (координаты исходные, до сжатия комнат).
EXTRA = []
shadow_boxes=[]
emergency=[]
GLOW, EMERGENCY_LENS, SENSOR_LED, CEILING = 5, 6, 7, 8
task_lights=[(-19.15,11.0,1.3,(.85,.46,.16)),(-15.55,10.9,1.62,(.22,.27,.29)),
             (20.9,16.2,-.87,(.72,.31,.11))]
steel = (.29, .32, .34)
cream = (.61, .61, .58)      # верх стен: нейтральный серый
maroon = (.30, .12, .10)     # низ стен и дверные рамы: тёмный бордовый
leaf = (.33, .42, .38)       # мелочи: кнопки, кружка, изолента
locker = (.30, .32, .33)     # дверцы шкафов и баллоны: серая сталь
rust = (.62, .30, .14)
black = (.09, .12, .13)
yellow = (.94, .62, .16)
paper = (.91, .86, .69)
red = (.73, .18, .10)
white = (1., .96, .90)


def floor(x, y):
    return -min(2.7, max(0, (y-2)*.45)) if 15 <= x <= 23 and y > 2 else 0


# Высота потолка по помещениям. Раньше везде было 4,12 м: залы казались огромными.
CEIL = {"C": 3.0, "G": 3.0, "E": 3.0, "W": 3.6}
TOP = [3.0]           # высота стен текущего помещения
T_HEAD = 3.1          # высота подвала над полом (потолок идёт вдоль пандуса)


def albedo(color):
    """Цвет материала без освещения: свет добавит шейдер."""
    return tuple(max(0, min(1, c)) for c in color)


def face(a,b,c,d, col, glow=False, surface=0):
    a,b,c,d = SQ.sq_face([a,b,c,d])
    ux,uy,uz = (b[i]-a[i] for i in range(3))
    vx,vy,vz = (d[i]-a[i] for i in range(3))
    n = (uy*vz-uz*vy, uz*vx-ux*vz, ux*vy-uy*vx)
    length = math.hypot(*n)
    if length < 1e-9:      # грань схлопнулась внутри вырезанной полосы
        return
    normal = tuple(v/length for v in n)
    w,h = math.hypot(ux,uy,uz), math.hypot(vx,vy,vz)
    if glow and surface == 0:
        surface = GLOW
    # Длинные поверхности режутся на куски по 4 м (меньше вершин, свет попиксельный).
    nw,nh = max(1,math.ceil(w/4)),max(1,math.ceil(h/4))
    for j in range(nh):
        for i in range(nw):
            for s,t in ((i,j),(i+1,j),(i+1,j+1),(i,j),(i+1,j+1),(i,j+1)):
                s,t = s/nw,t/nh
                p = (a[0]+ux*s+vx*t,a[1]+uy*s+vy*t,a[2]+uz*s+vz*t)
                positions.append((p[0],p[2],-p[1]))
                normals.append((normal[0],normal[2],-normal[1]))
                colors.append(albedo(col))
                uvs.append((64*surface+s*w*.52,t*h*.52))


def box(x,y,z,w,d,h,col,solid=False,glow=False,surface=0):
    """Base at z, horizontal center x,y."""
    x0,x1,y0,y1,z1 = x-w/2,x+w/2,y-d/2,y+d/2,z+h
    a,b,c,d0 = (x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)
    e,f,g,k = (x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)
    for quad in ((a,b,f,e),(b,c,g,f),(c,d0,k,g),(d0,a,e,k),(e,f,g,k),(d0,c,b,a)):
        face(*quad,col,glow,surface or (3 if col in (steel,maroon,locker,rust) else 0))
    if solid:
        blockers.append([x0,x1,y0,y1])
    if max(w,d)<9 and z<2.95 and z1>floor(x,y)+.08 and (solid or (w*d>.21 and h>.12)):
        shadow_boxes.append((x0,x1,y0,y1,z,z1))


def barrel(x,y,z,r,h,col,axis="z",n=12):
    def point(angle,level,radius):
        u,v = math.cos(angle)*radius,math.sin(angle)*radius
        if axis=="x": return (x+level,y+u,z+v)
        if axis=="y": return (x+v,y+level,z+u)
        return (x+u,y+v,z+level)
    for k in range(n):
        t,u = math.tau*k/n,math.tau*(k+1)/n
        face(point(t,0,r),point(u,0,r),point(u,h,r),point(t,h,r),col)
    # The cap is a thin slab of the same polygon, triangulated about its center.
    for level,rev in ((0,True),(h,False)):
        for k in range(n):
            t,u=math.tau*k/n,math.tau*(k+1)/n
            a,b=point(t,level,r),point(u,level,r)
            if rev: a,b=b,a
            center=point(t,level,0)
            center,a,b = SQ.sq_face([center,a,b])
            axis_normal={"x":(1,0,0),"y":(0,1,0),"z":(0,0,1)}[axis]
            normal=tuple(-v if rev else v for v in axis_normal)
            for p,uv in zip((center,a,b),((.5,.5),(0,0),(1,0))):
                positions.append((p[0],p[2],-p[1]))
                normals.append((normal[0],normal[2],-normal[1]))
                colors.append(albedo(col))
                uvs.append(uv)


def sign(s,x,y,z,size=.15,heading=0,col=paper):
    labels.append([s,x,y,z,size,heading,col])


def lamp(x,y,z,tint):
    lights.append((x,y,z,tint))


def fixture(x,y,z):
    box(x,y,z-.13,2,.48,.13,black)
    for offset in (-.12,.12):
        box(x,y+offset,z-.17,1.78,.075,.06,white,glow=True)


# Лампы коридора горят неровно: одна почти умерла, одна тусклая — между ними тёмные провалы.
for x,k in ((-18,1),(-10,.65),(-2,1),(6,.18),(14,.8),(21,.45)): lamp(x,0,2.72,(.56*k,.545*k,.505*k))
for x,y,z,t in [(-16,10,2.85,(.90,.66,.40)),(-12,5,2.85,(.43,.45,.48)),(-3,12,3.3,(.40,.465,.575)),(8,15,3.3,(.88,.62,.27)),(3,5,3.3,(.575,.545,.48)),(-3,-10,2.72,(1,.56,.28)),(2,-5,2.72,(.43,.44,.465)),(20,14,-.2,(.90,.39,.22)),(19,5,1.45,(.385,.415,.48))]: lamp(x,y,z,t)

# Floors are slab tiles so the sloping maintenance access and seams are visible.
def slab(x0,x1,y0,y1,zone):
    nx,ny=math.ceil((x1-x0)/1.65),math.ceil((y1-y0)/1.65)
    for i in range(nx):
        for j in range(ny):
            xa=x0+i*(x1-x0)/nx; xb=x0+(i+1)*(x1-x0)/nx
            ya=y0+j*(y1-y0)/ny; yb=y0+(j+1)*(y1-y0)/ny
            a,b=(floor((xa+xb)/2,ya),floor((xa+xb)/2,yb)) if zone=="T" else (0,0)
            face((xa,ya,a),(xb,ya,a),(xb,yb,b),(xa,yb,b),tuple(v*rng.uniform(.94,1.05) for v in (.36,.37,.37)),surface=2)
    if zone!="T": box((x0+x1)/2,(y0+y1)/2,CEIL[zone],x1-x0,y1-y0,.15,(.52,.53,.5),surface=CEILING)


def wall(x0,x1,y0,y1,z=0):
    x,y=(x0+x1)/2,(y0+y1)/2
    w,d=max(.17,x1-x0),max(.17,y1-y0)
    box(x,y,z,w,d,TOP[0]-z+.1,cream,surface=1)
    box(x,y,z,w+.035,d+.035,1.12,maroon,surface=1)
    box(x,y,z+1.12,w+.05,d+.05,.065,rust)
    box(x,y,z,w+.065,d+.065,.13,black)


slab(-22,23,-2,2,"C")
wall(-22,-22,-2,2); wall(23,23,-2,2)
for y,openings in [(2,[-15,3,19]),(-2,[-2])]:
    left=-22
    for door in openings:
        wall(left,door-1.15,y,y)
        for x in [door-1.22,door+1.22]: box(x,y,0,.16,.36,2.4,maroon)
        box(door,y,2.35,2.55,.36,.65,steel)
        left=door+1.15
    wall(left,23,y,y)
for key,title,x0,x1,y0,y1,door,side in layout["rooms"]:
    slab(x0,x1,y0,y1,key)
    TOP[0] = 3.1 if key == "T" else CEIL[key]
    z=-2.7 if key=="T" else 0
    wall(x0,x0,y0,y1,z);wall(x1,x1,y0,y1,z)
    far=y1 if side=="north" else y0
    wall(x0,x1,far,far,z)
    if key=="T":
        for y in range(2,20):          # потолок подвала идёт вдоль пандуса, а не висит на 6 м
            za, zb = floor(19, y) + T_HEAD, floor(19, y + 1) + T_HEAD
            pts = [(15, y, za), (23, y, za), (23, y + 1, zb), (15, y + 1, zb)]
            face(*pts, (.36, .37, .35), surface=CEILING)
            face(*pts[::-1], (.36, .37, .35), surface=CEILING)
        for y in range(3,9):
            z0=floor(19,y)+.023
            box(19,y,z0,2.8,.065,.035,yellow)
    boundary=2 if side=="north" else -2
    sign(key+"   /   "+title.upper(),door,boundary+(-.21 if side=="north" else .21),2.5,.2,0 if side=="north" else 180)
box(3,2,3.0,18.2,.17,.7,cream,surface=1)    # стена склада выше коридорного потолка

# Корпуса светильников — модели Poly Haven (data/props.json).
for y,z,r in [(-1.52,3.34,.13),(-1.25,3.52,.085),(1.58,3.6,.10)]:
    pass   # трубы коридора — модели (data/props.json)
for x in range(-20,22,3):
    box(x,0,2.87,.16,3.95,.12,steel)
    for side in (-1,1): box(x,side*1.55,.012,2.85,.047,.012,yellow)

def desk(x,y,w,d,z=0):
    box(x,y,z+.90,w,d,.13,cream,True)
    for a in (-1,1):
        for b in (-1,1): box(x+a*(w/2-.13),y+b*(d/2-.12),z,.10,.10,.91,steel)

def cabinet(x,y,z,w=1.35,h=2.45):
    box(x,y,z,w,.73,h,steel,True)
    for a in (-.24,.24):
        box(x+a*w,y-.385,z+.09,w*.46,.04,h-.17,locker)
        box(x+a*w+.12,y-.425,z+1,.055,.07,.23,cream)
        for j in range(4): box(x+a*w,y-.42,z+h-.29-j*.08,w*.26,.024,.035,black)

def sheet(x,y,z):
    box(x,y,z,.67,.50,.025,paper)
    for i in range(6): box(x,y-.16+i*.063,z+.026,.49 if i else .32,.012,.005,steel)

# Стол охраны, мониторы, стулья, рация — модели (data/props.json); здесь только столик рации.
for x in [-20,-18.5]:cabinet(x,12.4,0)
sign("ДЕЖУРНАЯ ЧАСТЬ",-15.6,12.78,2.83,.13)
# Section B has banded packages and stencilled aisle numbers.
for x in (-2.8,7.7):
    for y in (7.3,15.9):
        for u in (-1.75,1.75):
            for v in (-.68,.68):box(x+u,y+v,0,.10,.11,3.4,rust)
        for level in (.17,1.34,2.50):
            box(x,y,level,3.68,1.48,.10,steel,True)
            for j in range(3):
                cx=x-1.13+j*1.12;h=rng.uniform(.53,.91)
                col=rng.choice([(.56,.44,.29),(.63,.53,.37),(.47,.48,.47)])
                box(cx,y,level+.10,.94,1.07,h,col,surface=4)
                box(cx,y-.544,level+.10,.10,.018,h,paper)
                box(cx+.28,y-.548,level+.35,.20,.02,.13,paper)
        sign("Б  /  04" if x>0 else "А  /  02",x,y-.76,2.52,.12)
box(-.5,3.55,0,.38,.35,1.64,steel,True);box(-.5,3.36,1.34,.25,.03,.14,red,surface=SENSOR_LED)
sign("04",9.6,18.84,1.9,1.3)
sign("СЕКЦИЯ  Б",2.7,18.74,3.12,.17)
for x in [-5.45,11.38]:
    for y in (4,10,17.5):
        box(x,y,0,.44,.55,3.5,steel,True)
        for j in range(4):box(x,y,.19+j*.27,.46,.57,.12,yellow)
for y in (4.8,11.1,17.7):
    box(3,y,3.32,17.6,.19,.2,steel)
for x in (1.64,4.36):
    box(x,10.45,.012,.08,15.6,.015,yellow)
for y in (4.5,10.7,17.6):
    for i in range(5):box(2.11+.44*i,y,.018,.25,.13,.017,yellow)
for z in (2.65,2.99):
    barrel(-5.68,18.62,z,.095,17.2,steel,"x")
    for x in (-4,0,4,8):barrel(x,18.62,z,.13,.09,rust,"x")
for x in [-5.0,-3.7,-2.4,-1.1]:
    cabinet(x,-12.1,0,1.21,2.6)
    # Relay front faces north (toward access).
    box(x,-11.70,.32,1.08,.06,2.13,(.30,.32,.34))
    for j in range(3):
        box(x-.25+j*.25,-11.65,1.43,.14,.08,.32,black)
        box(x-.25+j*.25,-11.58,1.52,.10,.09,.13,yellow)
    sign("Р-04",x,-11.63,2.15,.18,180)
box(2.5,-8.1,.79,.95,.5,.43,steel)   # самописец на столе-модели
box(-6.55,-6.1,0,.84,.37,1.68,steel,True);sheet(-6.55,-6.1,1.69)
for x in (-6.7,-6.25): barrel(x,-13.4,2.62,.17,10.8,rust,"y")
TANK_Y = 16.08      # сразу за вырезаемой полосой: после сжатия баллоны стоят вплотную к трубам вентилей
EXTRA.append([15.88, 18.14, 12.02, 16.56])
for x in (16.35,17,17.65):
    barrel(x,TANK_Y,-2.7,.46,2.3,locker)
    barrel(x,TANK_Y,-.4,.26,.38,steel)
    barrel(x,12.4,-1.16,.13,1.12,rust,"y")
    barrel(x,12.35,-1.16,.33,.09,red,"y")
cabinet(21.85,10.85,-2.7,1.6,2.32)
box(20.9,16.4,-1.91,1.42,.66,.19,black)   # регистратор на столе-модели
for x in [20.54,21.25]:
    barrel(x,16.4,-1.72,.25,.04,steel); barrel(x,16.4,-1.68,.07,.025,paper)
for x in (16,22.55):barrel(x,9,-.12,.17,10.5,steel,"y")
box(9.6,-1.82,.94,2.45,.15,1.48,black)
for i in range(6):
    box(8.68+i*.36,-1.723,1.45,.27,.035,.63,paper)
sign("ТАБЕЛЬ   /   17",9.6,-1.70,2.11,.16,180)
box(-21.83,0,.02,.19,2.35,2.83,steel)
box(-21.66,0,1.12,.11,1.8,.12,yellow)
sign("ВЫХОД",-21.68,0,2.5,.26,90)
# Pressed steel window casements. Glass and the distant yard are drawn at runtime.
for wx,wy,wz,width,height,panes in [(-15.6,12.76,2.05,5.1,1.3,4),(3.0,18.77,2.41,6.9,2.15,5)]:
    for edge in (-1,1):
        box(wx,wy,wz+edge*height/2-.056,width+.18,.17,.112,steel)
    for j in range(panes+1):
        box(wx-width/2+j*width/panes,wy,wz-height/2,.073,.17,height,black)
    box(wx,wy,wz+.12,width,.16,.055,black)
    box(wx,wy-.08,wz-height/2-.12,width+.27,.39,.12,steel)
for i in range(4):
    box(-16.7+i*.46,12.37,.21,.18,.32,1.12,steel)
barrel(-17.0,12.34,.29,.055,2.06,steel,"x")
# Wound cable reels, transport pallets, riveted service trunks.
for x,y in ((10.4,11.6),(-4.65,4.5)):
    for off in (-.42,.42):
        barrel(x+off,y,.59,.57,.095,(.49,.32,.17),"x",18)
    barrel(x-.35,y,.59,.355,.77,black,"x",20)
    for j in range(13):
        barrel(x-.34+j*.058,y,.59,.377,.031,steel,"x",16)
    blockers.append([x-.47,x+.52,y-.54,y+.54])
for x in (6.85,8.65):
    for y in (6.75,15.35):
        for j in range(4):box(x-.65+j*.42,y,.046,.29,1.26,.082,(.37,.27,.16),surface=4)
# Damp concrete and metalwork in the generator pit.
for y in (10.4,15.2,18.5):
    box(19.55,y,-2.685,1.55,.52,.017,black)
    for j in range(19):box(18.84+j*.079,y,-2.665,.038,.50,.021,steel)
for x in (16.35,17.0,17.65):
    for z in (-2.35,-1.04,-.59):
        barrel(x,TANK_Y,z,.493,.077,rust)
for x in (-5,-3.7,-2.4,-1.1):
    for j,col in enumerate((red,yellow,leaf)):
        barrel(x-.29+j*.26,-11.685,1.98,.058,.07,col,"y")
        box(x-.29+j*.26,-11.62,1.81,.17,.02,.051,paper)
# --- Версия 2.0: аварийный свет и обстановка пустых зон -----------------------
# Отдельный генератор случайных чисел, чтобы не менять уже существующие предметы.
prng = random.Random(2026)


def emergency_lamp(x, y, z, facing):
    """Аварийный светильник на стене. facing — направление в помещение (dx, dy).

    Корпус тёмный, линза — материал 6: шейдер подсвечивает её красным,
    когда сеть обесточена. Точка света вынесена на 0.3 м от стены.
    """
    along_x = facing[1] != 0
    w, d = (.38, .13) if along_x else (.13, .38)
    box(x, y, z - .1, w, d, .2, black)
    lw, ld = (.3, .15) if along_x else (.15, .3)
    box(x, y, z - .075, lw, ld, .13, (.95, .24, .15), surface=EMERGENCY_LENS)
    emergency.append([round(x + facing[0] * .3, 3), round(y + facing[1] * .3, 3), z])


for door_x, wall_y, facing in ((-15, 1.76, (0, -1)), (3, 1.76, (0, -1)), (19, 1.76, (0, -1)), (-2, -1.76, (0, 1))):
    emergency_lamp(door_x, wall_y, 2.78, facing)
emergency_lamp(-21.84, 0, 2.78, (1, 0))      # над выходом
emergency_lamp(-5.84, 12, 3.1, (1, 0))      # склад, западная стена
emergency_lamp(4.84, -8, 2.7, (-1, 0))       # щитовая, восточная стена
emergency_lamp(22.84, 14, .7, (-1, 0))       # подвал


def shelf_unit(x, y, w, d, h=1.9, along_x=True, rows=4):
    """Металлический стеллаж с папками и коробками."""
    ww, dd = (w, d) if along_x else (d, w)
    for a in (-1, 1):
        for b in (-1, 1):
            box(x + a * (ww / 2 - .03), y + b * (dd / 2 - .03), 0, .05, .05, h, steel)
    for k in range(rows):
        z = .12 + k * (h - .15) / (rows - 1)
        box(x, y, z, ww, dd, .04, steel)
        if k == rows - 1:
            continue
        count = int((w - .1) / .09)
        for i in range(count):
            if prng.random() < .2:
                continue
            offset = -w / 2 + .08 + i * .09
            tall = prng.uniform(.24, .34)
            col = prng.choice([(.20, .28, .42), (.45, .16, .12), (.55, .50, .30), (.25, .35, .30)])
            if along_x:
                box(x + offset, y, z + .04, .07, dd * .8, tall, col, surface=4)
            else:
                box(x, y + offset, z + .04, ww * .8, .07, tall, col, surface=4)
    blockers.append([x - ww / 2, x + ww / 2, y - dd / 2, y + dd / 2])
    shadow_boxes.append((x - ww / 2, x + ww / 2, y - dd / 2, y + dd / 2, 0, h))


# Караулка: задняя половина комнаты (у двери) была пустой.
shelf_unit(-19.6, 2.36, 1.8, .42)
blockers.append([-20.8, -20.3, 5.75, 6.25])
for i, col in enumerate((cream, red, leaf)):
    barrel(-11.45 + i * .17, 2.42 + (i % 2) * .1, .79, .045, .09, col)
box(-20.93, 8.6, 1.25, .04, 1.3, .85, (.45, .33, .2))                 # доска объявлений
for i in range(4):
    box(-20.9, 8.15 + i * .3, 1.38 + (i % 2) * .3, .02, .21, .29, paper)

# Щитовая: трансформатор, кабельные лотки, щитки, огнетушитель.
box(3.4, -12.6, 0, 1.6, 1.1, 1.5, (.32, .33, .33), True)
for i in range(7):
    box(2.7 + i * .233, -12.0, .2, .05, .1, 1.1, steel)
for i in range(3):
    barrel(2.9 + i * .5, -12.6, 1.5, .07, .32, cream)
sign("ОПАСНО   /   380 В", 3.4, -12.04, 1.32, .1, 180, (.93, .55, .2))
box(-1.5, -3.25, 2.75, 12.5, .5, .06, steel)                          # кабельный лоток
for k in range(4):
    barrel(-7.7, -3.38 + k * .09, 2.84, .035, 12.4, (.08, .09, .09), "x")
box(4.74, -5.0, .95, .16, 1.7, 1.15, (.28, .29, .31))                 # щиток на стене
for i in range(5):
    for k, col in enumerate((leaf, yellow, red)):
        box(4.65, -5.6 + i * .3, 1.55 + k * .14, .03, .05, .05, col, glow=True)
box(-3.05, -10.95, .004, 5.3, 1.0, .012, (.05, .06, .06))             # диэлектрический коврик

# Склад: поддоны, бочки, тележка.
def pallet(x, y, crates):
    box(x, y, 0, 1.2, 1.0, .14, (.42, .31, .19), True, surface=4)
    for i in range(crates):
        size = prng.uniform(.42, .55)
        box(x + prng.uniform(-.28, .28), y + prng.uniform(-.2, .2), .14 + i * .5, size, size, .5,
            prng.choice([(.56, .44, .29), (.63, .53, .37), (.47, .48, .47)]), surface=4)


pallet(10.2, 3.5, 0)
pallet(10.4, 18.0, 0)
pallet(8.9, 18.1, 0)

# Коридор: пожарный шкаф, скамья, урна.
box(-6.0, 1.86, .9, .7, .14, .8, red)
sign("01", -6.0, 1.78, 1.18, .12, 0, paper)
for a in (-.7, .7):
    pass
barrel(-9.0, -1.72, 0, .17, .55, steel)
blockers.append([-9.2, -8.8, -1.92, -1.52])

# --- Версия 3.0: тесные, обжитые помещения ------------------------------------
# Комнаты не двигаются (на координатах держатся камеры, сюжет и погони), но
# становятся меньше на глаз: подвесной потолок в караулке, пожарные перегородки
# в коридоре, клетка в щитовой, ряды стеллажей на складе, хлам и трубы.
# Каждый предмет проверяется: он не должен перекрыть точку осмотра, маршрут
# фигуры или уже стоящую мебель (иначе пропускается и печатается в консоль).
drng = random.Random(3003)
_props = json.loads((ROOT / "data/props.json").read_text("utf-8"))["props"]
_taken = [list(p["block"]) for p in _props if "block" in p]
_keep_clear = [(v[1], v[2], .95) for v in layout["stations"].values()]
_keep_clear += [(-15.6, 8.45, .8), (4.5, 10.3, .9), (-3.5, -9.6, .8), (18.5, 11, .8)]   # фигура на камерах
_keep_clear += [(18.6, 14.6, .7), (19.6, 10.6, .7), (21.35, 8.95, .7), (20.2, 12.4, .7), (18.8, 19.2, .7)]
_keep_clear += [(-20.6, .15, 1.0)]                                                     # старт
skipped = []


def free(x0, x1, y0, y1, name=""):
    """Можно ли занять прямоугольник: не задевает мебель, точки осмотра и маршруты."""
    for xa, xb, ya, yb in blockers + _taken:
        if x0 < xb and xa < x1 and y0 < yb and ya < y1:
            skipped.append((name, "мебель"))
            return False
    for cx, cy, r in _keep_clear:
        if x0 - r < cx < x1 + r and y0 - r < cy < y1 + r:
            skipped.append((name, "точка"))
            return False
    return True


def solid(x0, x1, y0, y1):
    blockers.append([x0, x1, y0, y1])
    shadow_boxes.append((x0, x1, y0, y1, 0, 1.2))


def ceiling_tiles(x0, x1, y0, y1, z, missing=.05, hanging=()):
    """Подвесной потолок «Армстронг» 0,6 м: плитки, профили, выпавшие плитки."""
    nx, ny = int((x1 - x0) / .6), int((y1 - y0) / .6)
    sx, sy = (x1 - x0) / nx, (y1 - y0) / ny
    tone = (.60, .60, .56)
    for i in range(nx):
        for j in range(ny):
            cx, cy = x0 + (i + .5) * sx, y0 + (j + .5) * sy
            if (i, j) in hanging:
                continue
            if drng.random() < missing:
                continue
            stain = drng.random()
            col = tuple(v * (.72 if stain < .08 else drng.uniform(.93, 1.02)) for v in tone)
            box(cx, cy, z, sx - .025, sy - .025, .03, col, surface=CEILING)
    for i in range(nx + 1):
        box(x0 + i * sx, (y0 + y1) / 2, z - .012, .028, y1 - y0, .02, (.75, .75, .72))
    for j in range(ny + 1):
        box((x0 + x1) / 2, y0 + j * sy, z - .012, x1 - x0, .028, .02, (.75, .75, .72))
    for (i, j) in hanging:        # плитка висит на одном углу
        cx, cy = x0 + (i + .5) * sx, y0 + (j + .5) * sy
        a = (cx - sx / 2, cy - sy / 2, z)
        b = (cx + sx / 2, cy - sy / 2, z - .42)
        c = (cx + sx / 2, cy + sy / 2, z - .55)
        d = (cx - sx / 2, cy + sy / 2, z - .1)
        face(a, b, c, d, (.5, .5, .46), surface=CEILING)
        face(d, c, b, a, (.5, .5, .46), surface=CEILING)


def papers(x0, x1, y0, y1, n, z=.006):
    """Листы, конверты и бланки на полу."""
    for _ in range(n):
        x, y = drng.uniform(x0, x1), drng.uniform(y0, y1)
        w, d = drng.choice([(.21, .3), (.3, .21), (.16, .23), (.25, .35)])
        box(x, y, z, w, d, .003, tuple(v * drng.uniform(.75, 1) for v in paper))


def skip(*_, **__):
    """Вместо box(): предмет не рисуется, но случайные числа расходуются как раньше."""


def crate_stack(x, y, n, name="ящики"):
    w = .62
    if not free(x - w / 2, x + w / 2, y - w / 2, y + w / 2, name):
        return
    z = 0
    flat = SQ.sq_rect(x - w / 2, x + w / 2, y - w / 2, y + w / 2) is None      # стопка целиком в вырезаемой полосе
    for k in range(n):
        size = drng.uniform(.48, .6)
        h = drng.uniform(.34, .5)
        (skip if flat else box)(x + drng.uniform(-.05, .05), y + drng.uniform(-.05, .05), floor(x, y) + z, size, size * drng.uniform(.8, 1), h,
            drng.choice([(.56, .44, .29), (.63, .53, .37), (.48, .40, .27)]), surface=4)
        (skip if flat else box)(x, y - size * .45, floor(x, y) + z + h * .35, .22, .01, .12, paper)
        z += h
    solid(x - w / 2, x + w / 2, y - w / 2, y + w / 2)


def simple_chair(x, y, heading, col=(.18, .22, .2), stack=1):
    c, s = math.cos(math.radians(heading)), math.sin(math.radians(heading))
    for k in range(stack):
        z = k * .1
        box(x, y, .44 + z, .44, .42, .04, col)
        bx, by = x - s * .2, y - c * .2
        box(bx, by, .46 + z, .44 if abs(c) > .5 else .04, .04 if abs(c) > .5 else .44, .42, col)
        if k == 0:
            for a in (-1, 1):
                for b in (-1, 1):
                    barrel(x + a * .19, y + b * .18, 0, .014, .44, steel, n=6)


def radiator(x, y, length, along_x=True):
    for i in range(int(length / .08)):
        o = -length / 2 + i * .08
        if along_x:
            box(x + o, y, .18, .05, .09, .58, (.70, .70, .64))
        else:
            box(x, y + o, .18, .09, .05, .58, (.70, .70, .64))


def pipe_run(x0, y0, x1, y1, z, r, col):
    if y0 == y1:
        barrel(min(x0, x1), y0, z, r, abs(x1 - x0), col, "x", 10)
    else:
        barrel(x0, min(y0, y1), z, r, abs(y1 - y0), col, "y", 10)


def fence(x0, y0, x1, y1, h=2.35, gap=None):
    """Сетчатая перегородка: стойки, рейки и частые прутья. gap — проход (a, b) вдоль отрезка."""
    along_x = y0 == y1
    length = abs(x1 - x0) if along_x else abs(y1 - y0)
    start = min(x0, x1) if along_x else min(y0, y1)
    t = 0.0
    while t <= length + 1e-6:
        if not (gap and gap[0] < t < gap[1]):
            px, py = (start + t, y0) if along_x else (x0, start + t)
            thick = (t % 1.2) < .07
            box(px, py, 0, .05 if thick else .012, .05 if thick else .012, h, steel if thick else (.42, .46, .45))
        t += .1
    for z in (.06, 1.15, h - .04):
        for a, b in ([(0, gap[0]), (gap[1], length)] if gap else [(0, length)]):
            if along_x:
                box(start + (a + b) / 2, y0, z, b - a, .04, .04, steel)
            else:
                box(x0, start + (a + b) / 2, z, .04, b - a, .04, steel)
    for a, b in ([(0, gap[0]), (gap[1], length)] if gap else [(0, length)]):
        if along_x:
            solid(start + a, start + b, y0 - .06, y0 + .06)
        else:
            solid(x0 - .06, x0 + .06, start + a, start + b)


def fire_portal(x, leaf_side):
    """Противопожарный проём поперёк коридора: стенки по 0,45 м, низкая притолока, створка открыта к стене."""
    for side in (-1, 1):
        y = side * 1.78
        box(x, y, 0, .32, .45, 3.0, cream, surface=1)
        box(x, y, 0, .34, .47, 1.12, maroon, surface=1)
        box(x, y, 1.12, .36, .49, .065, rust)
        solid(x - .16, x + .16, y - .225, y + .225)
    box(x, 0, 2.15, .32, 3.1, .85, cream, surface=1)
    box(x, 0, 2.1, .36, 3.12, .07, steel)
    sign("ӨРТКЕ ҚАРСЫ ЕСІК", x - .17, 0, 2.55, .1, 90)
    y = leaf_side * 1.47
    box(x + .62, y, .02, 1.08, .06, 2.45, (.40, .22, .14))
    box(x + .62, y - leaf_side * .04, 1.1, .5, .02, .5, (.18, .2, .2))       # окошко с сеткой
    box(x + .2, y - leaf_side * .06, 1.0, .03, .05, .14, steel)                # ручка
    solid(x + .08, x + 1.16, y - .05, y + .05)


# Караулка: подвесной потолок на 3 м, лампы опущены, комната сразу становится ниже и теснее.
ceiling_tiles(-21, -9, 2, 13, 3.0, missing=.04, hanging={(5, 10), (14, 4)})
# Уголок отдыха у западной стены: старый диван, журнальный столик, чайные кружки.
if free(-20.98, -20.1, 7.05, 9.25, "диван"):
    box(-20.52, 8.15, 0, .86, 2.1, .42, (.27, .18, .13))
    box(-20.86, 8.15, .42, .2, 2.1, .52, (.25, .17, .12))
    for yy in (7.12, 9.18):
        box(-20.52, yy, 0, .86, .16, .62, (.23, .15, .11))
    box(-20.4, 7.75, .42, .6, .62, .1, (.33, .22, .15))                       # продавленная подушка
    solid(-20.98, -20.08, 7.04, 9.26)
if free(-19.75, -19.05, 7.8, 8.6, "столик"):
    box(-19.4, 8.2, .44, .7, .8, .04, (.36, .27, .18))
    for a in (-1, 1):
        for b in (-1, 1):
            box(-19.4 + a * .3, 8.2 + b * .35, 0, .04, .04, .44, (.2, .15, .1))
    for k, (dx, dy) in enumerate(((-.15, .1), (.12, -.2), (.2, .22))):
        barrel(-19.4 + dx, 8.2 + dy, .48, .045, .095, (cream, red, leaf)[k])
    box(-19.45, 8.0, .485, .32, .45, .01, paper)                               # газета
    solid(-19.75, -19.05, 7.8, 8.6)
# Рабочий стол с архивными коробками: слева от прохода к пульту.
if free(-16.7, -14.3, 5.05, 6.15, "архивный стол"):
    blockers.append([-16.7, -14.3, 5.05, 6.15])          # прежнее место: от него зависит раскладка остальных мелочей
    tx, ty = -17.55, 7.9
    box(tx, ty, .86, 1.9, .9, .05, (.30, .25, .19))                           # старый стол, тёмный шпон
    for a in (-1, 1):
        for b in (-1, 1):
            box(tx + a * .87, ty + b * .38, 0, .06, .06, .86, steel)
    for k in range(5):
        box(tx - .74 + k * .37, ty + .22, .91, .32, .28, drng.uniform(.08, .3), drng.choice([(.56, .44, .29), (.2, .28, .42), (.45, .16, .12)]), surface=4)
    sheet(tx + .45, ty - .18, .915)
    sheet(tx - .35, ty - .2, .916)
    simple_chair(tx - .3, ty - .85, 180)
    simple_chair(tx + .5, ty + .8, 20)
    EXTRA.append([tx - .95, tx + .95, ty - .45, ty + .45])
    EXTRA.append([tx - .52, tx - .08, ty - 1.08, ty - .4])
    EXTRA.append([tx + .28, tx + .72, ty + .4, ty + 1.03])
# Картотека у восточной стены и коробки у двери.
for k, y in enumerate((9.2, 9.75, 10.3)):
    if free(-9.6, -9.05, y - .27, y + .27, "картотека"):
        box(-9.33, y, 0, .5, .52, 1.32, (.35, .36, .37), surface=3)
        for j in range(4):
            box(-9.6, y, .18 + j * .3, .02, .3, .04, (.6, .6, .55))
        solid(-9.6, -9.05, y - .27, y + .27)
crate_stack(-12.6, 3.15, 3)
crate_stack(-20.35, 4.0, 2)
radiator(-20.92, 10.5, 1.4, along_x=False)
papers(-20.5, -10, 3, 10, 26)
# Нормальные «бытовые» мелочи на стене: календарь 1994 года, график дежурств.
box(-9.08, 6.0, 1.35, .02, .5, .7, paper)
box(-9.08, 4.9, 1.45, .02, .42, .3, (.86, .82, .7))
sign("ЖЕЛТОҚСАН  1994", -9.11, 6.0, 1.9, .07, -90, (.2, .2, .2))

# Коридор: два противопожарных проёма делят прямую трубу на отсеки.
fire_portal(-6.6, -1)
fire_portal(11.6, 1)
for x in (-12.2, 7.0):
    if free(x - .25, x + .25, 1.45, 1.95, "стулья"):
        simple_chair(x, 1.7, 180, stack=4)
        solid(x - .25, x + .25, 1.45, 1.95)
crate_stack(5.8, 1.62, 2)
crate_stack(14.8, -1.62, 3)
for x in (15.6, 16.05, 16.5):                                                   # ряд шкафчиков
    if free(x - .22, x + .22, -1.98, -1.58, "шкафчики"):
        box(x, -1.78, 0, .43, .38, 1.85, (.32, .34, .35), surface=3)
        for j in range(3):
            box(x, -1.585, 1.55 + j * .05, .26, .01, .02, black)
        solid(x - .22, x + .22, -1.98, -1.58)
pipe_run(-22, 1.86, 23, 1.86, 2.5, .09, steel)
pipe_run(-22, 1.72, 23, 1.72, 2.65, .05, rust)
pipe_run(-22, -1.84, 23, -1.84, 2.55, .07, (.18, .2, .2))
for x in range(-20, 22, 4):                                                     # хомуты
    box(x, 1.84, 2.38, .06, .14, .32, steel)
papers(-21, 22, -1.4, 1.4, 22)

# Склад: ещё ряды стеллажей — узкие проходы, за полками не видно, кто стоит.
for x, y, length in ((-1.1, 8.6, 3.0), (-1.1, 15.0, 3.0), (9.95, 6.9, 2.4)):
    if free(x - .3, x + .3, y - length / 2, y + length / 2, "стеллаж"):
        shelf_unit(x, y, length, .5, 2.3, along_x=False, rows=5)
for x, y in ((-4.9, 14.6), (-4.9, 15.3), (10.9, 4.0), (5.4, 18.2), (0.6, 18.3), (-2.0, 5.2)):
    crate_stack(x, y, drng.randint(2, 4))
papers(-5.5, 11.5, 3, 18.5, 18)

# Щитовая: сетчатая клетка вокруг трансформатора, стеллаж запчастей, кабели под потолком.
fence(1.55, -14, 1.55, -10.3, gap=None)
fence(1.55, -10.3, 5, -10.3, gap=(.9, 2.0))
if free(-7.95, -7.4, -11.6, -8.4, "запчасти"):
    shelf_unit(-7.65, -10.0, 3.0, .45, 2.1, along_x=False)
for y in (-4.6, -7.4, -9.9):
    box(-1.5, y, 2.6, 13, .32, .05, steel)                                       # кабельные лотки
    for k in range(3):
        barrel(-7.9, y - .09 + k * .09, 2.65, .03, 12.9, (.08, .09, .09), "x", 6)
crate_stack(-5.6, -3.0, 2)
crate_stack(4.3, -3.1, 3)
papers(-7.5, 4.5, -13.5, -2.5, 12)

# Подвал: дверь Камеры-0 в северной стене, обитая акустическими клиньями; трубы, хлам.
z0 = -2.7
box(17.3, 19.86, z0, 1.7, .22, 2.6, black)                                     # коробка двери
box(17.3, 19.72, z0 + .05, 1.4, .08, 2.42, (.22, .2, .18))
for i in range(6):
    for j in range(9):
        h = .05 if (i + j) % 2 else .11
        box(16.72 + i * .23, 19.66 - h / 2, z0 + .2 + j * .25, .2, h, .22, (.16, .15, .14))
box(17.95, 19.6, z0 + 1.15, .06, .12, .3, steel)                               # рычаг затвора
sign("КАМЕРА-0", 17.3, 19.66, z0 + 2.75, .16, 0, (.9, .3, .2))
box(17.98, 19.6, z0 + 1.05, .12, .02, .07, red)                                # пломба
for x, y in ((15.6, 17.4), (15.6, 18.1), (22.4, 18.6), (15.55, 9.5)):
    crate_stack(x, y, drng.randint(1, 3), "подвал")
pipe_run(15.2, 8, 15.2, 20, -.55, .14, rust)
pipe_run(22.8, 8, 22.8, 20, -.3, .11, steel)
pipe_run(15.2, 19.8, 23, 19.8, .15, .09, rust)
papers(15.6, 22.4, 9, 19.5, 10, z0 + .008)

# Щитовая: ряд старых релейных шкафов поперёк комнаты — она делится на два тесных отсека.
for x in (-5.0, -4.25, -3.5):
    if free(x - .37, x + .37, -7.55, -6.85, "релейный ряд"):
        box(x, -7.2, 0, .72, .66, 2.3, (.29, .30, .32), surface=3)
        box(x, -6.86, .3, .6, .03, 1.6, (.24, .25, .27))
        for j in range(4):
            barrel(x - .18 + j * .12, -6.84, 1.7, .03, .03, (red, yellow, leaf, yellow)[j], "y", 6)
        solid(x - .37, x + .37, -7.55, -6.85)
crate_stack(-1.2, -12.9, 3)
crate_stack(-6.9, -3.0, 2)
# Склад: поддоны с коробками перед стеллажами.
for x, y, n in ((0.4, 5.6, 3), (6.3, 4.4, 2), (-3.6, 4.6, 2), (-4.9, 9.8, 3), (10.8, 14.2, 2)):
    crate_stack(x, y, n, "склад")
for name, why in skipped:
    print("пропущено:", name, "—", why)

# --- Коридор не должен быть одним и тем же на всех 45 метрах: у каждого участка свой вид ---------
crng = random.Random(77)
GAPS = {1: [(-16.35, -13.65), (1.65, 4.35), (17.65, 20.35), (-6.9, -5.1), (11.3, 13.1)],
        -1: [(-3.35, -.65), (-6.9, -5.1), (11.3, 13.1)]}


def lining(x0, x1, side, z0, z1, col, surface=1):
    """Облицовка внутренней стороны стены коридора, с пропусками у дверей и противопожарных проёмов."""
    cuts = sorted(GAPS[side])
    a = x0
    for g0, g1 in cuts + [(x1 + 1, x1 + 2)]:
        b = min(x1, g0)
        if b - a > .2:
            box((a + b) / 2, side * 1.885, z0, b - a, .06, z1 - z0, col, surface=surface)
        a = max(a, g1)


def locker_row(x0, x1, side, tone):
    x = x0
    while x + .55 <= x1:
        y = side * 1.62
        box(x + .275, y, 0, .5, .56, 1.92, tone, True, surface=3)
        box(x + .275, y - side * .29, .1, .44, .02, 1.7, tuple(v * .86 for v in tone))
        for k in range(3):
            box(x + .275, y - side * .3, 1.62 + k * .06, .26, .015, .02, black)          # прорези вентиляции
        box(x + .42, y - side * .3, 1.0, .03, .025, .12, steel)                             # ручка
        x += .56
    solid(x0, x, side * 1.62 - .28, side * 1.62 + .28)


# Участок А (от входа до первого проёма): добротный, светлый. Доска объявлений и скамья.
box(-9.0, 1.9, 1.15, 1.2, .04, .8, (.45, .33, .2))
for k in range(5):
    box(-9.45 + k * .22, 1.87, 1.25 + crng.uniform(0, .35), .16, .01, .2, tuple(v * crng.uniform(.8, 1) for v in paper))
# Участок Б1 (-6,6 … 2): белая кафельная облицовка, как в медпункте; грязные разводы.
lining(-5.0, 2.0, 1, 0, 1.9, (.66, .68, .63))
lining(-5.0, 2.0, -1, 0, 1.9, (.66, .68, .63))
for side in (-1, 1):
    lining(-5.0, 2.0, side, 1.9, 1.98, (.24, .10, .09))
    for k in range(7):
        lining(-4.6 + k * 1.0, -4.5 + k * 1.0, side, 0, 1.9, (.42, .44, .4))                 # швы
# Участок Б2 (2 … 11): голый бетон, толстые трубы и кабельный лоток вдоль стен.
for side in (-1, 1):
    lining(4.5, 11.0, side, 0, 3.0, (.34, .35, .33))
    barrel(4.5, side * 1.78, 2.3, .09, 6.5, (.5, .52, .5), "x", 12)
    barrel(4.5, side * 1.66, 2.55, .055, 6.5, rust, "x", 10)
    box(7.75, side * 1.74, 2.05, 6.5, .22, .03, steel)
    for k in range(6):
        box(5.0 + k * 1.2, side * 1.74, 2.0, .06, .22, .5, steel)
locker_row(5.2, 9.2, -1, (.33, .34, .36))
# Участок В (после второго проёма): тёмно-серая старая краска, шкафы с одной стороны, решётка в полу.
for side in (-1, 1):
    lining(14.0, 22.9, side, 0, 1.55, (.17, .165, .175))
    lining(14.0, 22.9, side, 1.55, 1.6, (.58, .575, .55))
locker_row(14.4, 17.2, 1, (.26, .27, .29))
for k in range(5):
    box(20.2 + k * .26, 0, .004, .2, 1.6, .012, (.06, .07, .07), surface=2)                    # сливная решётка
box(20.8, 0, .002, 1.5, 1.7, .006, (.03, .035, .04), surface=2)

# --- Перегородки: большие помещения режутся на закутки, видно не дальше угла -----------
def partition(x0, x1, y0, y1, name, top=None, tint=(.55, .56, .5), glass_from=None):
    """Тонкая стена до потолка помещения (или низкая стенка). Не ставится, если мешает мебели и маршрутам."""
    if not free(x0 - .15, x1 + .15, y0 - .15, y1 + .15, name):
        return False
    h = top or 2.4
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w, d = max(.1, x1 - x0), max(.1, y1 - y0)
    box(cx, cy, 0, w, d, h, tint, surface=1)
    box(cx, cy, 0, w + .03, d + .03, .14, black)
    box(cx, cy, 1.0, w + .02, d + .02, .06, rust)
    solid(x0 - .02, x1 + .02, y0 - .02, y1 + .02)
    return True


# Караулка (12 x 11 м): угол с диваном отгорожен, у двери получается тамбур.
partition(-19.3, -19.2, 6.6, 9.6, "караулка: стенка дивана")
# Склад (18 x 17 м): продольные сетчатые перегородки делят его на проходы.
for y0, y1 in ((6.1, 9.4), (15.2, 16.5)):
    partition(-1.0, -.9, y0, y1, "склад: перегородка")
partition(9.6, 12.0, 12.4, 12.5, "склад: перегородка у ведомости")
# Щитовая (13 x 12 м): шкафы ограждены, виден только узкий проход.
partition(-1.5, -1.4, -12.6, -9.6, "щитовая: ограда")
partition(-1.4, 1.2, -9.7, -9.6, "щитовая: ограда, торец")

# --- Уплотнение: пустые пятна пола заполняются по теме помещения ----------------------------
frng = random.Random(1995)
WOOD = (.42, .31, .19)
SHADE = (.25, .26, .28)


def near_strip(x, y, margin):
    key = SQ.room_of(x, y, .3)
    for axis, a, b in SQ.STRIPS.get(key, ()):
        v = x if axis == "x" else y
        if a - margin < v < b + margin:
            return True
    return False


DRESS = []          # настоящие модели (Poly Haven): раскладываются tools/make_props.py


def put(model, x, y, h=0.0, z=None, **extra):
    DRESS.append({"model": model, "pos": [round(x, 3), round(y, 3), round(floor(x, y) if z is None else z, 3)],
                  "h": round(h, 1), **extra})


def drum_cluster(x, y):
    n = frng.choice((1, 2, 3))
    spots = [(0, 0), (.58, .12), (.25, .55)]
    cx, cy = .29 * (n > 1), (0, .06, .275)[n - 1]          # середина группы: по ней ставится преграда
    for k in range(n):
        dx, dy = spots[k][0] - cx, spots[k][1] - cy
        put(frng.choice(("Barrel_01", "barrel_03", "Barrel_02")), x + dx, y + dy, frng.uniform(0, 360))
    return (.6 + .58 * (n > 1), .6 + .55 * (n > 2))


def bin_(x, y):
    put("wooden_bucket_01", x, y, frng.uniform(0, 360))
    return (.4, .4)


def stove(x, y):
    put("barrel_stove", x, y, frng.uniform(0, 360))
    return (.6, .6)


def floor_crate(x, y):
    """Ящик с папками у рабочего стола (вешалка с курткой — у дивана, tools/make_props.py)."""
    put("plastic_crate_01", x, y, 14.0)
    return (.5, .5)


def cable_drum(x, y):
    z = floor(x, y)
    barrel(x - .2, y, z + .46, .46, .05, WOOD, "x", 16)
    barrel(x + .2, y, z + .46, .46, .05, WOOD, "x", 16)
    barrel(x - .16, y, z + .46, .2, .36, (.07, .08, .08), "x", 12)
    return (.6, .95)


def toolbox(x, y):
    put("metal_tool_chest", x, y, frng.choice((0, 90, 180, 270)) + frng.uniform(-12, 12))
    return (.75, .5)


def gas_pair(x, y):
    put("propane_tank", x - .14, y, frng.uniform(0, 360))
    put("propane_tank", x + .14, y + .02, frng.uniform(0, 360))
    return (.5, .4)


def stool_table(x, y):
    put("side_table_01", x, y, frng.uniform(-15, 15))
    put("mantel_clock_01", x, y, frng.uniform(150, 210), z=floor(x, y) + .55)
    return (.7, .6)


def school_corner(x, y):
    put("SchoolDesk_01", x, y, frng.choice((0, 90, 180, 270)))
    put("boombox", x - .02, y, 0, z=floor(x, y) + .88)
    put("metal_stool_01", x + .55, y - .2, frng.uniform(0, 360))
    return (1.2, .8)


def rocker(x, y):
    put("Rockingchair_01", x, y, frng.uniform(0, 360))
    return (.8, .95)


def file_boxes(x, y):
    for i in range(3):
        for j in range(2):
            put("cardboard_box_01", x + i * .42 - .42, y + frng.uniform(-.03, .03), frng.choice((0, 180)) + frng.uniform(-6, 6),
                z=floor(x, y) + j * .34)
    return (1.3, .6)


def pipe_stack(x, y):
    z = floor(x, y)
    for k in range(3):
        barrel(x - .3 + k * .26, y - .75, z + .08, .08, 1.5, steel, "y", 8)
    barrel(x - .17, y - .75, z + .22, .08, 1.5, rust, "y", 8)
    barrel(x + .09, y - .75, z + .22, .08, 1.5, steel, "y", 8)
    return (.9, 1.5)


def mop_bucket(x, y):
    z = floor(x, y)
    barrel(x, y, z, .17, .3, yellow, n=10)
    barrel(x + .05, y + .05, z, .012, 1.3, WOOD, n=5)
    box(x + .05, y + .05, z + 1.25, .12, .12, .1, (.8, .8, .7))
    return (.4, .4)


MAKERS = {
    "G": [(bin_, 2), (floor_crate, 1), (stool_table, 1), (file_boxes, 2), (mop_bucket, 1), (stove, 1), (school_corner, 1), (rocker, 1)],
    "W": [(drum_cluster, 3), (bin_, 1), (cable_drum, 1), (toolbox, 1), (gas_pair, 1), (pipe_stack, 1), (file_boxes, 2), (stove, 1)],
    "E": [(cable_drum, 2), (toolbox, 3), (gas_pair, 2), (bin_, 2), (stool_table, 1), (file_boxes, 1), (pipe_stack, 1), (school_corner, 1)],
    "T": [(drum_cluster, 4), (pipe_stack, 1), (gas_pair, 2), (toolbox, 1), (bin_, 1), (stove, 1)],
}
TARGET = {"G": 9, "W": 16, "E": 11, "T": 8}


LANE = {"E": (3.4, 6.4)}      # у двери щитовой нужен широкий проход к шкафам
PROBE = {"G": .72, "W": 1.0, "E": .78, "T": 1.0}


def place_hand(x, y, maker, probe=1.0):
    """Один предмет: ставится, только если вокруг остаётся проход."""
    if not free(x - probe, x + probe, y - probe, y + probe, "уплотнение"):
        return False
    if near_strip(x, y, 1.2):
        return False
    w, d = maker(x, y)
    solid(x - w / 2, x + w / 2, y - d / 2, y + d / 2)
    return True


def fill(key):
    x0, x1, y0, y1, side = SQ.ROOMS[key]
    door = next(r[6] for r in layout["rooms"] if r[0] == key)
    cells = []
    gx = x0 + .6
    while gx < x1 - .5:
        gy = y0 + .6 if side == "north" else y0 + .5
        while gy < (y1 - .5 if side == "north" else y1 - .6):
            lane_w, lane_d = LANE.get(key, (1.9, 2.4))
            near_door = abs(gx - door) < lane_w and abs(gy - (2 if side == "north" else -2)) < lane_d
            if not near_door:
                wall_gap = min(gx - x0, x1 - gx, abs(gy - y0), abs(gy - y1))
                cells.append((wall_gap + frng.uniform(0, .9), gx, gy))
            gy += .8
        gx += .8
    cells.sort()
    pool = [m for m, n in MAKERS[key] for _ in range(n)]
    frng.shuffle(pool)
    placed = 0
    for _, x, y in cells:
        if placed >= TARGET[key] or not pool:
            break
        if place_hand(x, y, pool[placed % len(pool)], PROBE[key]):
            placed += 1
    print("уплотнение:", key, placed, "из", TARGET[key])


for room in ("G", "W", "E", "T"):
    fill(room)
json.dump(DRESS, open(ROOT / "tools/site_dress.json", "w", encoding="utf-8"), ensure_ascii=False)

# Save one GLB with a repeating original surface grain.
img=Image.new("RGB",(128,128))
pix=img.load()
for y in range(128):
    for x in range(128):
        v=int(max(0,min(255,rng.gauss(236,5)- (8 if x%64==0 else 0))))
        pix[x,y]=(v,v,v)
png=io.BytesIO();img.save(png,format="PNG")
data=bytearray(); views=[]; access=[]
def buffer(raw):
    while len(data)%4:data.append(0)
    views.append(dict(buffer=0,byteOffset=len(data),byteLength=len(raw)))
    data.extend(raw);return len(views)-1
for values,kind in [(positions,"VEC3"),(normals,"VEC3"),(colors,"VEC3"),(uvs,"VEC2")]:
    fmt=struct.Struct("<"+"f"*len(values[0]))
    acc=dict(bufferView=buffer(b"".join(fmt.pack(*v) for v in values)),componentType=5126,count=len(values),type=kind)
    if values is positions: acc.update(min=list(map(min,zip(*values))),max=list(map(max,zip(*values))))
    access.append(acc)
imageview=buffer(png.getvalue())
while len(data)%4:data.append(0)
g=dict(asset=dict(version="2.0",generator="Last Shift / Site 17"),scene=0,scenes=[dict(nodes=[0])],nodes=[dict(mesh=0)],meshes=[dict(primitives=[dict(attributes=dict(POSITION=0,NORMAL=1,COLOR_0=2,TEXCOORD_0=3),material=0)])],materials=[dict(pbrMetallicRoughness=dict(baseColorTexture=dict(index=0),metallicFactor=0,roughnessFactor=1))],textures=[dict(source=0)],images=[dict(bufferView=imageview,mimeType="image/png")],buffers=[dict(byteLength=len(data))],bufferViews=views,accessors=access)
js=json.dumps(g,separators=(",",":")).encode()
js+=b" "*(-len(js)%4)
(OUT/"site17.glb").write_bytes(struct.pack("<4sII",b"glTF",2,len(js)+len(data)+28)+struct.pack("<I4s",len(js),b"JSON")+js+struct.pack("<I4s",len(data),b"BIN\0")+data)
def zone_of(x, y):
    if -22 < x < 23 and -2 <= y <= 2:
        return "C"
    for key, _, xa, xb, ya, yb, _, _ in layout["rooms"]:
        if xa < x < xb and ya <= y <= yb:
            return key
    return "C"


# --- сжатие комнат: переносим всё, что не прошло через face() ---------------------------
new_rooms = []
for r in layout["rooms"]:
    nb = SQ.bounds(r[0])
    new_rooms.append([r[0], r[1], round(nb[0], 3), round(nb[1], 3), round(nb[2], 3), round(nb[3], 3), r[6], r[7]])


def moved(x, y, pad=.3):
    nx, ny = SQ.sq(x, y, pad)
    return round(nx, 3), round(ny, 3)


EXTRA += [
    [-18.3, -12.9, 12.45, 13.0], [-17.05, -15.1, 12.2, 13.0],     # караулка: подоконник и батарея под окном
    [-.6, 6.6, 18.45, 19.0],                                      # склад: подоконник
    [4.6, 5.0, -6.4, -3.45], [-8.0, -7.5, -11.5, -10.15],          # щитовая: щитки на стенах
    [16.42, 18.18, 19.4, 20.0],                                   # подвал: дверь Камеры-0
    [8.35, 10.85, -2.0, -1.68], [-18.9, -18.3, -2.0, -1.6],       # коридор: табель и телефон
    [-22.0, -21.6, -1.2, 1.2],                                    # коридор: наружная дверь
]
blockers += EXTRA
lights = [(*moved(x, y), z, t) for x, y, z, t in lights]
task_lights = [(*moved(x, y), z, t) for x, y, z, t in task_lights]
labels[:] = [[l[0], *moved(l[1], l[2]), *l[3:]] for l in labels]
emergency[:] = [[*moved(x, y), z] for x, y, z in emergency]
if "--dump" in sys.argv:        # исходные (до сжатия) блокеры и точки: для подбора полос
    (ROOT / "tools/_orig_blockers.json").write_text(json.dumps(blockers))
if "--report" in sys.argv:      # какие предметы режутся границами полос
    for b in blockers:
        key = SQ.room_of((b[0] + b[1]) / 2, (b[2] + b[3]) / 2, 0)
        for axis, lo, hi in SQ.STRIPS.get(key, ()):
            i = 0 if axis == "x" else 2
            if b[i] < hi and b[i + 1] > lo and not (lo <= b[i] and b[i + 1] <= hi):
                print("РЕЖЕТСЯ", key, axis, lo, hi, [round(v, 2) for v in b])
blockers[:] = [r for r in (SQ.sq_rect(*b) for b in blockers) if r]
shadow_boxes[:] = [(*r, z0, z1) for r, z0, z1 in ((SQ.sq_rect(*b[:4]), b[4], b[5]) for b in shadow_boxes) if r]
layout_new = dict(layout)
layout_new["rooms"] = new_rooms
layout_new["stations"] = {k: [v[0], *moved(v[1], v[2]), v[3], v[4]] for k, v in layout["stations"].items()}
layout_new["cameras"] = [[c[0], c[1], [*moved(c[2][0], c[2][1]), c[2][2]], [*moved(c[3][0], c[3][1]), c[3][2]]]
                         for c in layout["cameras"]]
(ROOT / "data/site.json").write_text(json.dumps(layout_new, ensure_ascii=False, indent=2) + chr(10), "utf-8")
layout = layout_new


def zone_of(x, y):
    if -22 < x < 23 and -2 <= y <= 2:
        return "C"
    for key, _, xa, xb, ya, yb, _, _ in layout["rooms"]:
        if xa < x < xb and ya <= y <= yb:
            return key
    return "C"


lamp_table = [[x, y, z, *tint, zone_of(x, y), True] for x, y, z, tint in lights]
lamp_table += [[x, y, z, *tint, zone_of(x, y), False] for x, y, z, tint in task_lights]
unique_blockers = []
for item in blockers:
    rounded = [round(v, 4) for v in item]
    if rounded not in unique_blockers:
        unique_blockers.append(rounded)
(OUT/"set.json").write_text(json.dumps(dict(blockers=unique_blockers, labels=labels, lamps=lamp_table,
                                            emergency=emergency), ensure_ascii=False), "utf-8")
print("Built",len(positions)//3,"triangles")
from shadow_bake import bake
bake(OUT,lights+task_lights,shadow_boxes,layout["rooms"])

