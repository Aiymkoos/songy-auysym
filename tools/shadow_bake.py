"""Bake floor visibility from the luminaires and the actual prop bounds."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

def hull(points):
    pts=sorted(set(points))
    def turn(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def half(seq):
        row=[]
        for pt in seq:
            while len(row)>1 and turn(row[-2],row[-1],pt)<=0:row.pop()
            row.append(pt)
        return row
    return half(pts)[:-1]+half(reversed(pts))[:-1]

def bake(out,lamps,props,rooms):
    size=(1200,950)
    yy,xx=np.ogrid[:size[1],:size[0]]
    x=xx/25.-24.;y=22.-yy/25.
    total=np.full((size[1],size[0]),.085,dtype=np.float32)
    lit=total.copy()
    for lx,ly,lz,rgb in lamps:
        room=next((r for r in rooms if r[2]<=lx<=r[3] and r[4]<=ly<=r[5]),None)
        xa,xb,ya,yb=room[2:6] if room else (-22,23,-2,2)
        ground=-2.7 if room and room[0]=="T" and ly>8 else 0.
        mask=Image.new("L",size,255)
        pen=ImageDraw.Draw(mask)
        for x0,x1,y0,y1,z0,z1 in props:
            if not (xa<=(x0+x1)/2<=xb and ya<=(y0+y1)/2<=yb):continue
            if z0>=lz or z1<ground+.035:continue
            points=[]
            for z in (max(ground,z0),min(lz-.15,z1)):
                ratio=(lz-ground)/max(.15,lz-z)
                for sx in (x0,x1):
                    for sy in (y0,y1):
                        points.append((int(25*(24+lx+(sx-lx)*ratio)),
                                       int(25*(22-ly-(sy-ly)*ratio))))
            poly=hull(points)
            if len(poly)>2:pen.polygon(poly,fill=0)
        atten=sum(rgb)/3./(1.+.14*((x-lx)**2+(y-ly)**2))
        atten=atten*((x>=xa)&(x<=xb)&(y>=ya)&(y<=yb))
        visibility=np.asarray(mask.filter(ImageFilter.GaussianBlur(2.6)),dtype=np.float32)/255.
        lit+=atten*visibility;total+=atten
    Image.fromarray(np.uint8(255*np.clip(lit/total,0.,1.))).save(out/"floor-light.png")

