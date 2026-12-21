"""Authored habitat art-direction fields. This is not an ecology simulator."""
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class Patch:
    x: float
    y: float
    major_m: float
    minor_m: float
    angle_rad: float = 0.
    strength: float = 1.

    def __post_init__(self):
        if not all(type(v) in (int,float) and math.isfinite(v) for v in vars(self).values()):
            raise ValueError('Non-finite habitat patch')
        if not 0<self.major_m<=1000 or not 0<self.minor_m<=1000 or not 0<=self.strength<=1:
            raise ValueError('Habitat axes and strength out of scope')

    def value(self,x,y):
        dx=x-self.x;dy=y-self.y
        a,b=math.cos(self.angle_rad),math.sin(self.angle_rad)
        u=(a*dx+b*dy)/self.major_m
        v=(a*dy-b*dx)/self.minor_m
        return self.strength*math.exp(-.5*(u*u+v*v))

def habitat_weight(x,y,patches,*,background=.12,breakup=1.):
    """Bounded union with art-directed positions, axis, falloff and sparse background.

    Breakup is a caller-supplied coherent value, not independent white noise.
    """
    if (not all(type(v) in (float,int) and math.isfinite(v) for v in (x,y,background,breakup))
            or not 0<=background<=1 or not 0<=breakup<=1 or len(patches)>32):
        raise ValueError('Invalid habitat parameters')
    miss=1.
    for p in patches:
        miss*=1.-p.value(x,y)
    return background+(1.-background)*(1.-miss)*breakup
