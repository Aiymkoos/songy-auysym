"""Процедурная low-poly модель объекта 17 → assets/site17.glb.

Версия 2.0: в цветах вершин хранится чистый цвет материала (albedo),
а освещение считает шейдер assets/scene.frag по списку ламп, который этот
скрипт записывает в assets/set.json. Номер материала закодирован в целой
части UV.x (64 * номер):
  0 — обычная поверхность, 1 — стена, 2 — пол, 3 — металл, 4 — картон,
  5 — светящаяся трубка/индикатор, 6 — линза аварийной лампы,
  7 — индикатор датчика С-2.
Запуск: python tools/build_site.py (нужны Pillow и numpy).
"""
import io
import json
import math
import random
import struct
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets"
OUT.mkdir(exist_ok=True)
layout = json.loads((ROOT / "data/site.json").read_text("utf-8"))
rng = random.Random(1704)
positions, normals, colors, uvs = [], [], [], []
blockers, labels, lights = [], [], []
shadow_boxes=[]
emergency=[]
GLOW, EMERGENCY_LENS, SENSOR_LED = 5, 6, 7
task_lights=[(-19.36,11.25,1.47,(.85,.46,.16)),(-15.55,10.9,1.62,(.08,.49,.43)),
             (20.9,16.2,-.87,(.72,.31,.11))]
steel = (0.28, .34, .34)
cream = (.72, .70, .57)
mint = (.33, .52, .47)
rust = (.62, .30, .14)
black = (.09, .12, .13)
yellow = (.94, .62, .16)
paper = (.91, .86, .69)
red = (.73, .18, .10)
white = (.85, .99, .94)


def floor(x, y):
    return -min(2.7, max(0, (y-2)*.45)) if 15 <= x <= 23 and y > 2 else 0


def albedo(color):
    """Цвет материала без освещения: свет добавит шейдер."""
    return tuple(max(0, min(1, c)) for c in color)


def face(a,b,c,d, col, glow=False, surface=0):
    ux,uy,uz = (b[i]-a[i] for i in range(3))
    vx,vy,vz = (d[i]-a[i] for i in range(3))
    n = (uy*vz-uz*vy, uz*vx-ux*vz, ux*vy-uy*vx)
    length = math.hypot(*n)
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
        face(*quad,col,glow,surface or (3 if col in (steel,mint,rust) else 0))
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


for x in (-18,-10,-2,6,14,21): lamp(x,0,3.7,(.42,.75,.72))
for x,y,z,t in [(-16,10,3.6,(1.1,.83,.48)),(-12,5,3.6,(.36,.65,.68)),(-3,12,4,(.4,.74,.87)),(8,15,4,(1,.69,.25)),(3,5,4,(.62,.78,.66)),(-3,-10,3.7,(1,.56,.28)),(2,-5,3.7,(.35,.68,.7)),(20,14,.8,(.90,.39,.22)),(19,5,3,(.29,.63,.70))]: lamp(x,y,z,t)

# Floors are slab tiles so the sloping maintenance access and seams are visible.
def slab(x0,x1,y0,y1,zone):
    nx,ny=math.ceil((x1-x0)/1.65),math.ceil((y1-y0)/1.65)
    for i in range(nx):
        for j in range(ny):
            xa=x0+i*(x1-x0)/nx; xb=x0+(i+1)*(x1-x0)/nx
            ya=y0+j*(y1-y0)/ny; yb=y0+(j+1)*(y1-y0)/ny
            a,b=(floor((xa+xb)/2,ya),floor((xa+xb)/2,yb)) if zone=="T" else (0,0)
            face((xa,ya,a),(xb,ya,a),(xb,yb,b),(xa,yb,b),tuple(v*rng.uniform(.94,1.05) for v in (.35,.38,.36)),surface=2)
    if zone!="T": box((x0+x1)/2,(y0+y1)/2,4.12,x1-x0,y1-y0,.15,(.26,.29,.29))


def wall(x0,x1,y0,y1,z=0):
    x,y=(x0+x1)/2,(y0+y1)/2
    w,d=max(.17,x1-x0),max(.17,y1-y0)
    box(x,y,z,w,d,4.28-z,cream,surface=1)
    box(x,y,z,w+.035,d+.035,1.12,mint,surface=1)
    box(x,y,z+1.12,w+.05,d+.05,.065,rust)
    box(x,y,z,w+.065,d+.065,.13,black)


slab(-22,23,-2,2,"C")
wall(-22,-22,-2,2); wall(23,23,-2,2)
for y,openings in [(2,[-15,3,19]),(-2,[-2])]:
    left=-22
    for door in openings:
        wall(left,door-1.15,y,y)
        for x in [door-1.22,door+1.22]: box(x,y,0,.16,.36,3,mint)
        box(door,y,2.87,2.55,.36,1.3,steel)
        left=door+1.15
    wall(left,23,y,y)
for key,title,x0,x1,y0,y1,door,side in layout["rooms"]:
    slab(x0,x1,y0,y1,key)
    z=-2.7 if key=="T" else 0
    wall(x0,x0,y0,y1,z);wall(x1,x1,y0,y1,z)
    far=y1 if side=="north" else y0
    wall(x0,x1,far,far,z)
    if key=="T":
        box(19,11,3.85,8,18,.25,steel)
        for y in range(3,9):
            z0=floor(19,y)+.023
            box(19,y,z0,2.8,.065,.035,yellow)
    boundary=2 if side=="north" else -2
    sign(key+"   /   "+title.upper(),door,boundary+(-.21 if side=="north" else .21),3.07,.23,0 if side=="north" else 180)
for x,y,z,_ in lights: fixture(x,y,z)
for y,z,r in [(-1.52,3.34,.13),(-1.25,3.52,.085),(1.58,3.6,.10)]:
    barrel(-21.92,y,z,r,44.8,steel,"x")
    for x in range(-21,23,3): barrel(x,y,z,r+.024,.09,rust,"x")
for x in range(-20,22,3):
    box(x,0,4.0,.16,3.95,.12,steel)
    for side in (-1,1): box(x,side*1.55,.012,2.85,.047,.012,yellow)

def desk(x,y,w,d,z=0):
    box(x,y,z+.90,w,d,.13,cream,True)
    for a in (-1,1):
        for b in (-1,1): box(x+a*(w/2-.13),y+b*(d/2-.12),z,.10,.10,.91,steel)

def cabinet(x,y,z,w=1.35,h=2.45):
    box(x,y,z,w,.73,h,steel,True)
    for a in (-.24,.24):
        box(x+a*w,y-.385,z+.09,w*.46,.04,h-.17,mint)
        box(x+a*w+.12,y-.425,z+1,.055,.07,.23,cream)
        for j in range(4): box(x+a*w,y-.42,z+h-.29-j*.08,w*.26,.024,.035,black)

def sheet(x,y,z):
    box(x,y,z,.67,.50,.025,paper)
    for i in range(6): box(x,y-.16+i*.063,z+.026,.49 if i else .32,.012,.005,steel)

desk(-15.6,11.14,8.5,1.4)
for monitor_id,x in enumerate([-17.3,-15.5,-13.8],1):
    box(x,11.3,1.03,.68,.47,.07,black);box(x,11.34,1.1,.17,.19,.25,steel)
    box(x,11.42,1.32,1.55,.47,1.0,black)
    box(x,11.17,1.39,1.38,.035,.84,(.06,.23,.21),glow=True)
    box(x+.63,11.155,1.365,.045,.018,.02,yellow,glow=True)
    box(x,11.76,1.38,1.36,.43,.82,(.11,.15,.15))
    box(x,12.01,1.49,.98,.18,.61,black)
    for j in range(11):
        box(x-.59+j*.11,11.76,2.207,.062,.32,.014,black)
    sign("ЛИНИЯ   0"+str(monitor_id),x-.18,11.163,1.331,.047)
    if monitor_id==2:
        box(x,10.69,1.04,1.15,.34,.04,black)
        for j in range(4):
            for i in range(14):box(x-.51+i*.078,10.59+j*.059,1.08,.067,.046,.012,cream)
sheet(-19,10.7,1.04);sheet(-12.65,10.6,1.04)
desk(-10.55,6.8,1.5,.86)
box(-10.55,6.8,1.03,.7,.43,.34,black)
barrel(-10.26,6.86,1.36,.025,.5,steel)
for i in range(7):box(-10.83+i*.062,6.57,1.11,.028,.025,.19,steel)
for x in [-20,-18.5]:cabinet(x,12.4,0)
for x in [-18.4,-14.6]:
    box(x,8.95,.48,.65,.61,.13,(.23,.29,.28),True)
    box(x,8.69,.76,.63,.13,.39,(.23,.29,.28))
    for side in (-1,1):
        box(x+side*.19,8.68,.52,.043,.049,.38,steel)
        box(x+side*.22,8.621,.83,.06,.014,.034,black)
    for dx,dy in ((-.32,0),(.32,0),(0,-.32),(0,.32)):
        barrel(x+dx-.03,8.95+dy,.062,.061,.066,black,"x")
    barrel(x,8.95,.05,.08,.45,black)
    box(x,8.95,.05,.68,.11,.08,steel);box(x,8.95,.05,.11,.68,.08,steel)
sign("ДЕЖУРНАЯ ЧАСТЬ",-15.6,12.78,3.82,.16)
# Section B has banded packages and stencilled aisle numbers.
for x in (-2.8,7.7):
    for y in (7.3,15.9):
        for u in (-1.75,1.75):
            for v in (-.68,.68):box(x+u,y+v,0,.10,.11,3.4,rust)
        for level in (.17,1.34,2.50):
            box(x,y,level,3.68,1.48,.10,steel,True)
            for j in range(3):
                cx=x-1.13+j*1.12;h=rng.uniform(.53,.91)
                col=rng.choice([(.56,.44,.29),(.63,.53,.37),(.43,.51,.46)])
                box(cx,y,level+.10,.94,1.07,h,col,surface=4)
                box(cx,y-.544,level+.10,.10,.018,h,paper)
                box(cx+.28,y-.548,level+.35,.20,.02,.13,paper)
        sign("Б  /  04" if x>0 else "А  /  02",x,y-.76,2.52,.12)
desk(-3.7,12.2,1.86,1);sheet(-3.7,12.2,1.03)
box(-.5,3.55,0,.38,.35,1.64,steel,True);box(-.5,3.36,1.34,.25,.03,.14,red,surface=SENSOR_LED)
sign("04",9.6,18.84,1.9,1.3)
sign("СЕКЦИЯ  Б",2.7,18.74,3.77,.19)
for x in [-5.45,11.38]:
    for y in (4,10,17.5):
        box(x,y,0,.44,.55,4.03,steel,True)
        for j in range(4):box(x,y,.19+j*.27,.46,.57,.12,yellow)
for y in (4.8,11.1,17.7):
    box(3,y,3.86,17.6,.19,.24,steel)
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
    box(x,-11.70,.32,1.08,.06,2.13,(.28,.4,.37))
    for j in range(3):
        box(x-.25+j*.25,-11.65,1.43,.14,.08,.32,black)
        box(x-.25+j*.25,-11.58,1.52,.10,.09,.13,yellow)
    sign("Р-04",x,-11.63,2.15,.18,180)
desk(2.5,-8.1,2,1);box(2.5,-8.1,1.03,.95,.5,.43,steel)
box(-6.55,-6.1,0,.84,.37,1.68,steel,True);sheet(-6.55,-6.1,1.69)
for x in (-6.7,-6.25): barrel(x,-13.4,2.9,.17,10.8,rust,"y")
for x in (16.35,17,17.65):
    barrel(x,13.5,-2.7,.46,2.3,mint)
    barrel(x,13.5,-.4,.26,.38,steel)
    barrel(x,12.4,-1.16,.13,1.12,rust,"y")
    barrel(x,12.35,-1.16,.33,.09,red,"y")
cabinet(21.85,10.85,-2.7,1.6,2.32)
desk(20.9,16.4,2.1,1.0,-2.7)
box(20.9,16.4,-1.67,1.42,.66,.19,black)
for x in [20.54,21.25]:
    barrel(x,16.4,-1.48,.25,.04,steel); barrel(x,16.4,-1.44,.07,.025,paper)
for x in (16,22.55):barrel(x,9,-.12,.17,10.5,steel,"y")
box(9.6,-1.82,.94,2.45,.15,1.48,black)
for i in range(6):
    box(8.68+i*.36,-1.723,1.45,.27,.035,.63,paper)
sign("ТАБЕЛЬ   /   17",9.6,-1.70,2.11,.16,180)
box(-18.6,-1.81,1.19,.56,.2,.67,steel)
box(-18.6,-1.65,1.42,.63,.14,.16,black)
box(-21.83,0,.02,.19,2.35,2.83,steel)
box(-21.66,0,1.12,.11,1.8,.12,yellow)
sign("ВЫХОД",-21.68,0,3,.30,90)
# Pressed steel window casements. Glass and the distant yard are drawn at runtime.
for wx,wy,wz,width,height,panes in [(-15.6,12.76,2.65,5.1,1.62,4),(3.0,18.77,2.41,6.9,2.15,5)]:
    for edge in (-1,1):
        box(wx,wy,wz+edge*height/2-.056,width+.18,.17,.112,steel)
    for j in range(panes+1):
        box(wx-width/2+j*width/panes,wy,wz-height/2,.073,.17,height,black)
    box(wx,wy,wz+.12,width,.16,.055,black)
    box(wx,wy-.08,wz-height/2-.12,width+.27,.39,.12,steel)
# Keepsakes and equipment on the night desk.
def reading_lamp(x,y):
    barrel(x,y,1.03,.21,.065,black)
    barrel(x,y,1.095,.027,.52,steel)
    barrel(x,y-.31,1.59,.035,.33,steel,"y")
    barrel(x,y-.31,1.48,.146,.14,(.32,.28,.17))
    barrel(x,y-.31,1.47,.128,.02,(.99,.79,.45))
reading_lamp(-19.36,11.56)
for x in (-18.63,-12.13):
    barrel(x,11.07,1.03,.084,.16,cream)
    barrel(x,11.07,1.19,.072,.004,(.12,.085,.05))
    box(x+.094,11.07,1.065,.04,.034,.081,cream)
for j,col in enumerate((mint,rust,black)):
    box(-11.95,11.45,1.031+.055*j,.73,.55,.052,col)
    box(-11.95,11.161,1.04+.055*j,.64,.019,.027,paper)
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
        barrel(x,13.5,z,.493,.077,rust)
for x in (-5,-3.7,-2.4,-1.1):
    for j,col in enumerate((red,yellow,mint)):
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
    emergency_lamp(door_x, wall_y, 3.62, facing)
emergency_lamp(-21.84, 0, 3.55, (1, 0))      # над выходом
emergency_lamp(-5.84, 12, 3.45, (1, 0))      # склад, западная стена
emergency_lamp(4.84, -8, 3.3, (-1, 0))       # щитовая, восточная стена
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
                box(x, y + offset, z + .04, dd * .8, .07, tall, col, surface=4)
    blockers.append([x - ww / 2, x + ww / 2, y - dd / 2, y + dd / 2])
    shadow_boxes.append((x - ww / 2, x + ww / 2, y - dd / 2, y + dd / 2, 0, h))


# Караулка: задняя половина комнаты (у двери) была пустой.
shelf_unit(-19.6, 2.36, 1.8, .42)
box(-20.6, 4.2, 0, .36, .36, 1.0, cream, True)                     # кулер
barrel(-20.6, 4.2, 1.0, .15, .42, (.42, .62, .72))
box(-20.6, 4.015, .78, .05, .03, .05, red, glow=True)
barrel(-20.55, 6.0, 0, .03, 1.82, black)                              # вешалка
barrel(-20.55, 6.0, 0, .22, .03, black)
for angle in range(0, 360, 90):
    a = math.radians(angle)
    box(-20.55 + .1 * math.cos(a), 6.0 + .1 * math.sin(a), 1.72, .05, .05, .06, steel)
box(-20.55, 6.13, .95, .42, .12, .78, (.16, .2, .17))                 # рабочая куртка
blockers.append([-20.8, -20.3, 5.75, 6.25])
desk(-11.6, 2.5, 1.3, .62)                                            # чайный столик
barrel(-11.95, 2.5, 1.03, .11, .2, steel)                             # чайник
box(-11.8, 2.5, 1.12, .07, .03, .1, black)
for i, col in enumerate((cream, red, mint)):
    barrel(-11.45 + i * .17, 2.42 + (i % 2) * .1, 1.03, .045, .09, col)
for j in range(3):                                                    # картотека
    box(-9.32, 3.7 + j * .58, 0, .52, .55, 1.32, steel, True)
    for k in range(3):
        box(-9.59, 3.7 + j * .58, .25 + k * .4, .02, .4, .03, black)
box(-20.93, 8.6, 1.25, .04, 1.3, .85, (.45, .33, .2))                 # доска объявлений
for i in range(4):
    box(-20.9, 8.15 + i * .3, 1.38 + (i % 2) * .3, .02, .21, .29, paper)

# Щитовая: трансформатор, кабельные лотки, щитки, огнетушитель.
box(3.4, -12.6, 0, 1.6, 1.1, 1.5, (.30, .36, .30), True)
for i in range(7):
    box(2.7 + i * .233, -12.0, .2, .05, .1, 1.1, steel)
for i in range(3):
    barrel(2.9 + i * .5, -12.6, 1.5, .07, .32, cream)
sign("ОПАСНО   /   380 В", 3.4, -12.04, 1.32, .1, 180, (.93, .55, .2))
box(-1.5, -3.25, 3.35, 12.5, .5, .06, steel)                          # кабельный лоток
for k in range(4):
    barrel(-7.7, -3.38 + k * .09, 3.44, .035, 12.4, (.08, .09, .09), "x")
box(4.74, -5.0, .95, .16, 1.7, 1.15, (.25, .33, .32))                 # щиток на стене
for i in range(5):
    for k, col in enumerate((mint, yellow, red)):
        box(4.65, -5.6 + i * .3, 1.55 + k * .14, .03, .05, .05, col, glow=True)
barrel(-7.62, -2.7, 0, .1, .56, red)                                  # огнетушитель
barrel(-7.62, -2.7, .56, .04, .1, black)
blockers.append([-7.8, -7.42, -2.9, -2.5])
box(-3.05, -10.95, .004, 5.3, 1.0, .012, (.05, .06, .06))             # диэлектрический коврик

# Склад: поддоны, бочки, тележка.
def pallet(x, y, crates):
    box(x, y, 0, 1.2, 1.0, .14, (.42, .31, .19), True, surface=4)
    for i in range(crates):
        size = prng.uniform(.42, .55)
        box(x + prng.uniform(-.28, .28), y + prng.uniform(-.2, .2), .14 + i * .5, size, size, .5,
            prng.choice([(.56, .44, .29), (.63, .53, .37), (.43, .51, .46)]), surface=4)


pallet(10.2, 3.5, 3)
pallet(10.4, 18.0, 2)
pallet(8.9, 18.1, 1)
for x, y in ((-4.2, 18.2), (-3.55, 18.4), (-3.9, 17.55)):
    barrel(x, y, 0, .3, .9, prng.choice([(.18, .3, .42), (.5, .2, .12)]), n=14)
    barrel(x, y, .9, .27, .02, black, n=14)
    blockers.append([x - .3, x + .3, y - .3, y + .3])
box(6.5, 11.6, .1, .55, 1.15, .06, (.75, .55, .12))                   # гидравлическая тележка
barrel(6.5, 12.2, .1, .1, 1.0, black)
blockers.append([6.2, 6.8, 11.0, 12.3])

# Коридор: пожарный шкаф, скамья, урна.
box(-6.0, 1.86, .9, .7, .14, .8, red)
sign("01", -6.0, 1.78, 1.18, .12, 0, paper)
box(13.0, -1.74, .42, 1.6, .4, .06, steel, True)
for a in (-.7, .7):
    box(13.0 + a, -1.74, 0, .06, .34, .42, black)
barrel(-9.0, -1.72, 0, .17, .55, steel)
blockers.append([-9.2, -8.8, -1.92, -1.52])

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

