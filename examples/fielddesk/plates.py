"""Original pixel artwork for two flat printed surfaces. No downloaded maps."""
import math
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

out=Path(sys.argv[1])
out.mkdir(parents=True)
def font(size,face='georgia'):
    return ImageFont.truetype(face+'.ttf',size)

cream='#ead8ab'
gold='#c9a563'
dark='#101f29'
sea='#31484a'
im=Image.new('RGB',(1536,1536),dark)
pen=ImageDraw.Draw(im)
def pt(a,r):
    return (768+math.sin(math.radians(a))*r,768-math.cos(math.radians(a))*r)

for radius,w in [(755,6),(712,2),(631,5),(610,2),(461,2),(384,3),(377,1),(82,6)]:
    pen.ellipse((768-radius,768-radius,768+radius,768+radius),outline=gold,width=w)
for a in range(360):
    pen.line((pt(a,710),pt(a,635 if a%10==0 else 660 if a%5==0 else 683)),fill=cream,width=5 if a%5==0 else 2)
    if a%15==0:
        pen.text(pt(a,575),str(a),font=font(34,'consola'),fill=gold,anchor='mm')
    if a%45==0:
        pen.text(pt(a,486 if a%90==0 else 505),['N','NE','E','SE','S','SW','W','NW'][a//45],
                 font=font(104 if a%90==0 else 47),fill='#ef6b42' if a==0 else cream,anchor='mm')
for i in [1,0]:
    for a in range(45*i,360,90):
        for j in (-1,1):
            pen.polygon([pt(a,0),pt(a,305 if i else 424),pt(a+45*j,85)],
                        fill=[sea,gold if i else cream][int(j>0)],outline=gold,width=2)
pen.text((768,325),'▲',font=font(26,'arial'),anchor='mm',fill=gold)
for y,t in [(957,'F I E L D     /     0 7'),(1000,'NORTH SOUND')]:
    pen.text((768,y),t,font=font(24,'consola'),anchor='mm',fill=cream)
im.save(out/'dial.png')

w,h=2400,1800
y,x=np.mgrid[:h,:w].astype('float32')
u=x+28*np.sin(.016*y+.004*x)+9*np.cos(.034*y+.01*x)
v=y+19*np.cos(.015*x+.003*y)+7*np.sin(.039*x-.013*y)
z=(np.sin(u*.004+v*.006)+.7*np.cos(.009*u-.006*v)+.32*np.sin(.018*v+.004*u)
   +.11*np.cos(.033*u-.022*v)+.045*np.sin(.052*v+.031*u))
paper=np.zeros((h,w,3),dtype='float32')+[220,199,155]
paper[z<-.58]=[131,162,155]
paper[z<-.94]=[118,151,150]
paper[z>1.15]=[192,181,137]
paper[np.abs(z+.58)<.027]=[58,89,86]
p=np.floor(z*9)
for spacing,ink in [(1,[167,130,90]),(5,[128,91,59])]:
    level=np.floor(p/spacing)
    lines=(np.diff(level,axis=1,prepend=level[:,:1])!=0)|(np.diff(level,axis=0,prepend=level[:1])!=0)
    paper[lines & (z>-.58)]=ink
paper+=np.random.default_rng(582).normal(0,3,(h,w,1))
im=Image.fromarray(np.uint8(paper.clip(0,255)))
d=ImageDraw.Draw(im,'RGBA')
for i in range(60,w,180):
    d.line((i,24,i,h-24),(25,75,85,95),2)
for i in range(90,h,180):
    d.line((24,i,w-24,i),(25,75,85,95),2)
    for j in range(60,w,180):
        d.text((j+4,i+4),str(430+j//180+i//180),font=font(12,'consola'),fill=(33,51,50,185))
for cx,cy,t in [(452,925,'GULL POINT'),(960,1460,'WAKE ISLAND'),(1660,493,'EASTERN RIDGE'),(610,305,'FIRTH OF GREY'),(1550,1220,'SOUNDINGS')]:
    d.ellipse((cx-6,cy-6,cx+6,cy+6),fill=dark)
    d.text((cx+14,cy-13),t,font=font(19,'georgiai'),fill='#303a3d')
for i in range(320,1690,19):
    y=1042+136*math.sin(i*.007)+47*math.cos(i*.015)
    d.ellipse((i,y,i+6,y+6),fill='#993f26')
for pad,width in [(20,4),(29,1)]:
    d.rectangle((pad,pad,w-pad,h-pad),outline='#544b36',width=width)
d.rectangle((42,h-286,798,h-42),fill='#e4d4b3',outline=dark,width=4)
d.text((77,h-260),'NORTH SOUND',font=font(73),fill=dark)
d.text((80,h-158),'C O A S T A L    S U R V E Y    /    S H E E T    0 7',font=font(20,'consola'),fill=dark)
for i in range(12):
    d.rectangle((81+i*44,h-95,125+i*44,h-79),fill=cream if i%2 else dark,outline=dark)
im.save(out/'chart.png')
