"""Unit-aware closed-form controls. All operands are supplied by a worker."""
import math
from .base import require,encode

def project(x_m,depth_m,focal_px,shift_px,yaw_deg,parent_sign,facing_screen_sign):
    require(parent_sign in (-1,1) and facing_screen_sign in (-1,1),'Expected signed axes')
    require(depth_m>0 and focal_px>0,'Camera domain')
    slope=x_m/depth_m+shift_px/focal_px
    yaw=math.radians(yaw_deg)
    k=math.cos(yaw)-slope*math.sin(yaw)
    require(abs(k)>1e-8,'Projection is singular')
    dx=(slope*depth_m-x_m)/k
    require(depth_m+dx*math.sin(yaw)>.001,'Behind camera')
    return dict(local_delta_m=dx/parent_sign,nose_sign=parent_sign*facing_screen_sign)

def join(top_mm,lip_a_mm,lip_b_mm,local_to_world_scale):
    require(abs(local_to_world_scale)>1e-8,'Singular parent')
    return dict(dz_m=((lip_a_mm+lip_b_mm)/2-top_mm)/1000/local_to_world_scale)

def scale(r,g,b,channel_index,target):
    require(channel_index in (0,1,2) and all(0<=v<=255 for v in (r,g,b)) and 0<=target<=1,'Invalid channel')
    i=int(channel_index)
    value=[r,g,b][i]
    require(value>0,'Black channel')
    return dict(channel='RGB'[i],factor=target*255/value)

def release(centre_m,floor_m,radius_m,g_m_s2,cue_tick,rate):
    require(min(radius_m,g_m_s2,rate)>0 and cue_tick>=0,'Invalid drop')
    return dict(centre_delta_m=floor_m+radius_m+.5*g_m_s2*(cue_tick/rate)**2-centre_m)

def trigger(spawn_m,speed_m_per_tick,switch_m,radius_m,pause_start_tick,paused_ticks):
    require(speed_m_per_tick!=0 and min(paused_ticks,pause_start_tick,radius_m)>=0,'Invalid route')
    t=round((switch_m-spawn_m)/speed_m_per_tick)
    require(t>=0 and abs(spawn_m+t*speed_m_per_tick-switch_m)<=radius_m,'No reachable tick')
    return dict(press_tick=int(t+(paused_ticks if t>=pause_start_tick else 0)))

def cycle(fps,length_s,audio_hz,frame,device_latency_ms):
    n=fps*length_s
    require(min(fps,length_s,audio_hz)>0 and abs(round(n)-n)<1e-7 and 0<=frame<n,'Invalid loop')
    return dict(last_frame=round(n)-1,radians_per_frame=2*math.pi/n,
        schedule_sample=round((frame/fps-device_latency_ms*.001)*audio_hz))

OPS={f.__name__:f for f in (project,join,scale,release,trigger,cycle)}
def catalog():
    import inspect
    return {n:list(inspect.signature(op).parameters) for n,op in OPS.items()}
def calculate(req):
    if isinstance(req,dict) and set(req)=={'operation','measurements','choices'}:
        name=req['operation']
        require(isinstance(name,str) and name in OPS,'Unknown calculation')
        measured=req['measurements']
        choice=req['choices']
        require(isinstance(measured,dict) and isinstance(choice,dict),'Expected named values')
        fields=catalog()[name]
        require(not set(measured)&set(choice) and set(choice)<=set(fields),'Cannot override locked measurements')
        named=measured|choice
        require(set(fields)<=set(named),'Missing operands '+str(sorted(set(fields)-set(named))))
        return calculate(dict(operation=name,args=[named[k] for k in fields]))
    require(isinstance(req,dict) and set(req)=={'operation','args'} and isinstance(req['operation'],str)
        and req['operation'] in OPS,'Unknown calculation')
    op=req['operation'];args=req['args']
    require(isinstance(args,list) and len(args)==len(catalog()[op]) and
        all(type(x) in (int,float) and abs(x)<1e8 for x in args),'Use the documented finite positional arguments')
    ans=OPS[op](*args)
    encode(ans)
    return ans
