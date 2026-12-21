"""Rasterize projected annuli for the field desk study."""
import json
import sys
from pathlib import Path
from PIL import Image,ImageDraw

folder=Path(sys.argv[1])
for p in folder.glob('box-*.json'):
    m=Image.new('L',(480,320))
    for ring,color in zip(json.loads(p.read_text()),[255,255,0],strict=True):
        ImageDraw.Draw(m).polygon([tuple(v) for v in ring],fill=color)
    m.save(folder/(p.stem.replace('box','mask')+'.png'))
