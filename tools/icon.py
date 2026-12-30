"""The small application mark uses the same outline as the in-app SVG."""
from PIL import Image, ImageDraw
from pathlib import Path
s=16
im=Image.new('RGBA',(64*s,64*s))
d=ImageDraw.Draw(im)
d.rounded_rectangle((s,s,63*s,63*s),radius=10*s,fill='#0B0D12',outline='#2E3545',width=round(1.5*s))
def stroke(points,w,ink):
    xy=[(x*s,y*s) for x,y in points]
    d.line(xy,width=round(w*s),joint='curve',fill=ink)
    for x,y in xy:
        r=w*s/2
        d.ellipse((x-r,y-r,x+r,y+r),fill=ink)
stroke([(10,23),(32,10),(54,23)],2.4,'#DFC286')
stroke([(10,41),(32,54),(54,41)],2.4,'#9A8458')
stroke([(7,32),(17,32),(22,25),(28,42),(35,19),(40,39),(45,32),(57,32)],3.4,'#F5E2B4')
im.save(Path(__file__).resolve().parents[1]/'native'/'icon.ico',sizes=[(k,k) for k in (16,20,24,32,40,48,64,96,128,256)])
