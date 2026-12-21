"""Compose paired contact sheets from delivered renders. Pillow only, original PNGs untouched."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def board(folder):
    rows=[("Housing - Hero","housing-A-Hero","housing-B-Hero"),
          ("Housing - Grazing close","housing-A-GrazingClose","housing-B-GrazingClose"),
          ("Collector dish - Transfer","transfer-A-Transfer","transfer-B-Transfer")]
    txt=("A / Native procedural control","B / Causal copper stack")
    sz=(610,467);pad=16
    sheet=Image.new("RGB",(sz[0]*2+pad*3,len(rows)*(sz[1]+31)+82),(25,30,34))
    d=ImageDraw.Draw(sheet)
    label=ImageFont.load_default(size=19);head=ImageFont.load_default(size=29)
    d.text((pad,12),"Material craft | weathered copper",font=head,fill=(239,240,240))
    for j,t in enumerate(txt):
        d.text((pad+j*(sz[0]+pad),48),t,font=label,fill=(194,203,208))
    y=77
    for name,a,b in rows:
        d.text((pad,y),name,font=label,fill=(224,225,232))
        y+=25
        for j,k in enumerate([a,b]):
            im=Image.open(folder/(k+".png")).convert("RGB").resize(sz,Image.Resampling.LANCZOS)
            sheet.paste(im,(pad+j*(sz[0]+pad),y))
        y+=sz[1]+6
    sheet.save(folder/"materials-comparison.jpg",quality=94,subsampling=0)
if __name__=="__main__":board(Path(sys.argv[1]))