"""Склеить PNG из папки в один лист: python tools/sheet.py ПАПКА ВЫХОД.jpg"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
files = sorted(Path(sys.argv[1]).glob("*.png"))
cols = 3
tw = 640
ims = [Image.open(f).convert("RGB") for f in files]
th = int(ims[0].height * tw / ims[0].width)
sheet = Image.new("RGB", (tw * cols, th * ((len(ims) + cols - 1) // cols)))
for i, (f, im) in enumerate(zip(files, ims)):
    t = im.resize((tw, th))
    ImageDraw.Draw(t).text((8, 6), f.stem, fill=(255, 255, 0))
    sheet.paste(t, ((i % cols) * tw, (i // cols) * th))
sheet.save(sys.argv[2], quality=72)
