"""Create an editable measured opening or a compact native runtime derivative."""
import argparse, json
from pathlib import Path
from .base import blender,invoke,write,ROOT
from .pointed_masonry import Opening,from_observations
from .base import read,digest

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--lod',choices=('master','runtime'),default='master')
    p.add_argument('--method',choices=('fitted','flush'),default='fitted')
    p.add_argument('--span',type=float,default=2.4);p.add_argument('--spring',type=float,default=2.1);p.add_argument('--rise',type=float,default=1.75)
    p.add_argument('--margin',type=float,default=1.6);p.add_argument('--depth',type=float,default=.86);p.add_argument('--seed',type=int,default=91)
    p.add_argument('--views',nargs='*',choices=('front','three-quarter','rear','side','rake','held'),default=[])
    p.add_argument('--landmarks',type=Path,help='registered Z-up studio3d.metric_landmarks.v1')
    p.add_argument('--base-z',type=float,help='independent floor Z in the packet world, required with landmarks')
    a=p.parse_args(argv)
    op=Opening(a.span,a.spring,a.rise,a.margin,a.depth)
    source={'type':'authored nominal dimensions'}
    if a.landmarks:
        if a.base_z is None:p.error('--base-z required with --landmarks; never infer floor from spring')
        op,frame=from_observations(read(a.landmarks),a.base_z,a.margin,a.depth)
        source=dict(type='observed landmark fit',sha256=digest(a.landmarks),frame=frame)
    elif a.base_z is not None:p.error('--base-z requires --landmarks')
    a.out.mkdir(parents=True,exist_ok=False)
    write(a.out/'request.json',dict(dimensions=vars(op),source=source,lod=a.lod,mode=a.method,seed=a.seed,views=a.views))
    log=invoke([blender(),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','3',
        '-P',ROOT/'adapters/pointed_masonry.py','--',a.out.resolve()],limit=540)
    (a.out/'blender.log').write_text(log,encoding='utf8')
    return read(a.out/'asset.json')
if __name__=='__main__':print(json.dumps(main()))
