"""Draw the plant's original printed signs, time clock and reel labels."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import math, os, random

out=Path(__file__).resolve().parents[1]/"assets"
fonts=Path(os.environ["WINDIR"])/"Fonts"

def font(n,b=False):return ImageFont.truetype(str(fonts/("segoeuib.ttf" if b else "consola.ttf")),n)
rng=random.Random(17)
paper="#c6b997"; ink="#263f3d"; orange="#b64e26"
def finish(im,name):
    noise=Image.new("RGBA",im.size,(0,0,0,0));dr=ImageDraw.Draw(noise)
    for _ in range(im.width*im.height//17):
        x=rng.randrange(im.width);y=rng.randrange(im.height);dr.point((x,y),fill=(0,0,0,rng.randrange(10,47)))
    Image.alpha_composite(im.convert("RGBA"),noise).save(out/(name+".png"))
for theme,title,sub,footer in [("relay","АБАЙЛАҢЫЗ","ВЫСОКОЕ НАПРЯЖЕНИЕ","ЭЛЕКТРОЦЕХ     /     Р-04"),("ears","ТЫҢДАҢЫЗ","СЛУШАЙТЕ СИГНАЛ","АКУСТИКА     /     17-К"),("shift","ҚАУІПСІЗДІК","ПРОВЕРЬ ПРОПУСК","ПРОХОДНАЯ     /     № 17")]:
    im=Image.new("RGB",(384,512),paper);d=ImageDraw.Draw(im)
    d.rectangle((11,11,372,500),outline=ink,width=3)
    d.text((23,22),"ӨНДІРІС  /  17",font=font(19),fill=ink)
    d.line((24,62,360,62),fill=ink,width=3)
    if theme=="relay":
        d.polygon([(192,86),(336,314),(48,314)],fill=orange)
        d.polygon([(195,131),(159,219),(189,219),(171,283),(234,192),(204,192),(229,131)],fill=paper)
    elif theme=="ears":
        for i in range(6):d.arc((43+i*19,98+i*12,323-i*12,326-i*12),-105,105,fill=ink,width=7)
        for i in range(12):
            h=14+60*abs(math.sin(i*.72))
            d.line((46+i*11,211-h,46+i*11,211+h),fill=orange,width=6)
    else:
        d.rectangle((49,115,332,302),outline=ink,width=13)
        d.ellipse((90,145,151,206),fill=orange);d.pieslice((71,215,172,305),180,360,fill=orange)
        for j in range(4):d.rectangle((190,161+22*j,293,170+22*j),fill=ink)
    d.text((24,340),title,font=font(41,True),fill=ink)
    d.text((24,404),sub,font=font(24),fill=orange)
    d.line((24,450,360,450),fill=ink,width=2)
    d.text((24,466),footer,font=font(17),fill=ink)
    finish(im,theme)
im=Image.new("RGB",(256,256),ink);d=ImageDraw.Draw(im)
d.ellipse((6,6,250,250),fill=paper,outline="#666456",width=7)
for i in range(60):
    a=math.tau*i/60; radius=98 if i%5==0 else 105
    d.line((128+math.sin(a)*radius,128-math.cos(a)*radius,128+math.sin(a)*111,128-math.cos(a)*111),fill=ink,width=4 if i%5==0 else 2)
for x,y,v in [(123,42,"12"),(204,126,"3"),(126,205,"6"),(48,126,"9")]:d.text((x,y),v,font=font(19,True),fill=ink,anchor="mm")
d.line((128,128,103,77),fill=ink,width=9);d.line((128,128,58,154),fill=orange,width=5)
d.ellipse((122,122,134,134),fill=ink);finish(im,"clock")
im=Image.new("RGB",(256,256),ink);d=ImageDraw.Draw(im);d.rounded_rectangle((14,14,242,242),radius=32,outline=paper,width=9)
for i in range(3):
    step=i*35
    d.arc((56-step//2,65-step//2,201+step//2,197+step//2),-78,78,fill=paper,width=7)
d.ellipse((65,108,99,142),fill=orange)
im.save(out/"post17.ico",sizes=[(16,16),(32,32),(48,48),(256,256)])

# Three tileable scales of wear for painted plaster, concrete, enamel and wood.
def periodic_noise(w,h):
    grid=Image.frombytes("L",(w,h),rng.randbytes(w*h))
    mosaic=Image.new("L",(3*w,3*h))
    for y in range(3):
        for x in range(3):mosaic.paste(grid,(x*w,y*h))
    return mosaic.resize((1536,1536),Image.Resampling.BICUBIC).crop((512,512,1024,1024))
patina=Image.blend(periodic_noise(8,12),periodic_noise(37,43),.32)
aggregate=Image.blend(periodic_noise(116,93),periodic_noise(512,512),.62)
striations=Image.blend(periodic_noise(18,215),periodic_noise(42,321),.44)
Image.merge("RGB",(patina,aggregate,striations)).save(out/"patina.png")

