"""Controlled English for metric tabletop scenes. All relationships are relative."""
import math
import re
from .base import require

# Allocated metres, default surface. Include projecting handles and foliage.
CATALOG={
    'lamp':(.24,.24,.395,'brass'), 'book':(.196,.146,.032,'wine'),
    'cup':(.14,.104,.096,'jade'), 'tray':(.256,.194,.022,'walnut'),
    'plant':(.225,.225,.28,'clay'), 'bottle':(.088,.088,.245,'jade'),
    'orange':(.08,.08,.082,'citrus'), 'pencil':(.18,.009,.009,'ochre'),
    'jar':(.108,.108,.14,'ivory'), 'card':(.158,.104,.001,'paper')
}
COLORS='brass walnut jade clay ivory wine navy ochre citrus paper sage'.split()
DIRECTIONS={'left':(-1,0),'right':(1,0),'behind':(0,1),'front':(0,-1),
            'back-left':(-1,1),'back-right':(1,1),'front-left':(-1,-1),'front-right':(1,-1)}


def plan(text):
    require(len(text)<4096,'Use a short UTF-8 brief under 4096 characters.')
    lines=[s.lower().split() for s in text.splitlines() if s.strip()]
    require(2<=len(lines)<=17 and len(lines[0])==7 and lines[0][3::2]==['focus','seed'],
            'First line: study dusk low focus tea seed 17. Then 1..16 object lines.')
    setting,mood,view,_,focus,_,seed=lines[0]
    require(setting in ('study','kitchen','studio') and mood in ('dusk','morning','overcast')
            and view in ('low','high','overhead') and re.fullmatch('[0-9]{1,6}',seed),
            'Choose study/kitchen/studio, dusk/morning/overcast, low/high/overhead, seed 0..999999.')
    items={}
    for i,row in enumerate(lines[1:],2):
        require(3<=len(row)<=8,f'Line {i}: name type center OR name type relation parent [material scale gap_cm angle_deg]')
        name,kind,rel=row[:3]
        require(re.fullmatch('[a-z][a-z0-9_-]{0,20}',name) and name not in items and name not in ('room','arc','bounce','window','witness'),f'Line {i}: unique short name required')
        require(kind in CATALOG,f'Unknown {kind}. Choose '+', '.join(CATALOG))
        w,d,h,mat=CATALOG[kind]
        center=rel=='center'
        require(center== (i==2) and (center or rel in (*DIRECTIONS,'on','in')),
                'Only first item is center. Then use on, in or '+', '.join(DIRECTIONS))
        parent=None if center else items.get(row[3] if len(row)>3 else '')
        require(center or parent is not None,f'{name} needs an earlier parent')
        args=row[3 if center else 4:]
        require(len(args)<=4,'Too many overrides')
        mat=args[0] if args else mat
        require(mat in COLORS,'Surface must be one of '+', '.join(COLORS))
        try:
            scale=float(args[1]) if len(args)>1 else 1
            gap=float(args[2])/100 if len(args)>2 else (.025 if rel in DIRECTIONS else 0)
            deg=float(args[3]) if len(args)>3 else 0
        except ValueError:
            raise ValueError('Use numeric scale, gap in cm and rotation in degrees') from None
        require(.6<=scale<=1.5 and 0<=gap<=.25 and -180<=deg<=180 and (rel in DIRECTIONS or gap==0),
                'Scale .6..1.5, gap 0..25 cm for directional placement only, angle -180..180')
        angle=math.radians(deg)
        c,s=abs(math.cos(angle)),abs(math.sin(angle))
        circular=kind in ('bottle','lamp','orange','plant','jar')
        size=[scale*n for n in (w,d,h)]
        box=size if circular else [scale*(w*c+d*s),scale*(w*s+d*c),scale*h]
        x=y=z=0
        if parent:
            px,py,pz=parent['base']
            pw,pd,ph=parent['box']
            if rel in ('on','in'):
                require(parent['kind'] in (('tray',) if rel=='in' else ('book',)),
                        'Use in a tray or on a book')
                a=angle-math.radians(parent['angle'])
                ca,sa=abs(math.cos(a)),abs(math.sin(a))
                fw,fd=size[:2] if circular else (scale*(w*ca+d*sa),scale*(d*ca+w*sa))
                margin=(.012 if rel=='in' else .002)*parent['scale']
                require(fw+2*margin<=parent['size'][0] and fd+2*margin<=parent['size'][1],
                        f'{name} overhangs {parent["name"]}. Reduce scale or align rotation.')
                x,y,z=px,py,pz+(.006*parent['scale'] if rel=='in' else ph)
            else:
                dx,dy=DIRECTIONS[rel]
                x=px+dx*((pw+box[0])/2+gap)
                y=py+dy*((pd+box[1])/2+gap)
        require(abs(x)+box[0]/2<.83 and abs(y)+box[1]/2<.55 and z+size[2]<.85,'Exceeds desk or height limit')
        for other in items.values():
            if other is parent and rel=='in':
                continue
            ox,oy,oz=other['base']
            ow,od,oh=other['box']
            require(abs(x-ox)>=(box[0]+ow)/2-1e-7 or abs(y-oy)>=(box[1]+od)/2-1e-7
                    or max(z,oz)>=min(z+box[2],oz+oh)-1e-7,
                    f'{name} intersects {other["name"]}. Change direction or gap.')
        items[name]=dict(name=name,kind=kind,relation=rel,parent=parent['name'] if parent else None,
                         base=[x,y,z],box=box,size=size,angle=deg,scale=scale,material=mat,gap_m=gap)
    require(focus in items,'Focus must name an item')
    return dict(setting=setting,mood=mood,view=view,focus=focus,seed=int(seed),items=list(items.values()),
                assumptions=['Metres. Front is negative Y. Directional neighbors rest on worktop.',
                             'Aligned centers on supports. All authored parts protected. Only fill light may change.'],
                unresolved=[],interpretation='Controlled vocabulary. No free prose inference.')
