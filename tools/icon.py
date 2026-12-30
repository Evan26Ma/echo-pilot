"""The small application mark uses the same outline as the in-app SVG."""
from PIL import Image, ImageDraw
from pathlib import Path
s=16
im=Image.new('RGBA',(64*s,64*s))
d=ImageDraw.Draw(im)
d.rounded_rectangle((s,s,63*s,63*s),radius=14*s,fill='#111b29',outline='#414e60',width=s)
def stroke(points,w,ink):
    xy=[(x*s,y*s) for x,y in points]
    d.line(xy,width=round(w*s),joint='curve',fill=ink)
    for x,y in xy:
        r=w*s/2
        d.ellipse((x-r,y-r,x+r,y+r),fill=ink)
stroke([(10,24),(32,10),(54,24)],2.6,'#ffdfa1')
stroke([(10,40),(32,54),(54,40)],2.6,'#d9b777')
stroke([(7,32),(17,32),(22,25),(28,42),(35,19),(40,39),(45,32),(57,32)],3.6,'#ffe5ad')
im.save(Path(__file__).resolve().parents[1]/'native'/'icon.ico',sizes=[(k,k) for k in (16,20,24,32,40,48,64,96,128,256)])

