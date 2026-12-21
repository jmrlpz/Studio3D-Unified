"""Temporal triage for short edits. Flash candidates are observations, never automatic cuts."""
import time
import numpy as np
from PIL import Image,ImageDraw

from .base import digest,invoke,parse,require,root_dir,write


def impulse(left,center,right):
    # Subtract the change supported by the two surrounding frames.
    excess=np.maximum(0,np.minimum(abs(center-left),abs(center-right))-abs(right-left)).mean(axis=2)
    h,w=excess.shape
    means=excess.reshape(8,h//8,8,w//8).mean(axis=(1,3))
    y,x=np.unravel_index(means.argmax(),means.shape)
    return float(means[y,x]),[int(x),int(y)]


def align(left,center,cv):
    if cv is None:
        return left
    def grey(a):
        return cv.cvtColor((a*255).astype('uint8'),cv.COLOR_RGB2GRAY)
    flow=cv.calcOpticalFlowFarneback(grey(center),grey(left),None,.5,3,13,3,5,1.2,0)
    grid=np.indices(left.shape[:2],dtype=np.float32)[::-1].transpose(1,2,0)
    return cv.remap(left,grid+flow,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)


def run(a):
    start=time.perf_counter()
    src,out=root_dir(a.clip),root_dir(a.out)
    require(not out.exists() and src.suffix.lower() in {'.mov','.mp4'} and src.is_file() and
            src.stat().st_size<128*1024**2,'Use a trusted local MP4/MOV under 128 MiB and a new directory')
    cv=None
    if not a.basic:
        try:
            import cv2 as cv
        except (ImportError,OSError):
            pass
    identity=digest(src)
    common=['-v','error','-protocol_whitelist','file','-f','mov']
    info=parse(invoke(['ffprobe',*common,'-select_streams','v:0','-read_intervals','%+#242','-show_entries',
                       'stream=width,height,nb_frames:frame=best_effort_timestamp_time','-of','json',src],30))
    require(info.get('streams') and info.get('frames'),'Missing timed video stream')
    stream=info['streams'][0]
    times=[float(f['best_effort_timestamp_time']) for f in info['frames']]
    require(3<=len(times)<=240 and int(stream.get('nb_frames',0))==len(times) and
            all(np.diff(times)>0) and stream['width']*stream['height']<=3840*2160,
            'Supply 3..240 timestamped frames up to UHD with declared frame count')
    if a.dry_run:
        return dict(writes=0,frames=len(times),flow=cv is not None)
    out.mkdir(parents=True)
    invoke(['ffmpeg','-nostdin',*common,'-noautorotate','-i',src,'-map','0:v:0','-an','-vf',
            'scale=320:192:flags=area','-fps_mode','passthrough','-frames:v',len(times),'-start_number',0,
            '-n',out/'sample-%03d.png'],90)
    require(digest(src)==identity,'Clip changed')
    def frame(i):
        with Image.open(out/f'sample-{i:03d}.png') as im:
            return np.asarray(im.convert('RGB'),dtype=np.float32)/255.
    prev=None
    cur=frame(0)
    rows=[]
    for i,t in enumerate(times):
        nxt=frame(i+1) if i+1<len(times) else None
        row=dict(index=i,pts=t,clip_fraction=float((cur.max(2)>.99).mean()))
        if prev is not None:
            row['change']=float(abs(cur-prev).mean())
        if prev is not None and nxt is not None:
            row['raw'],row['raw_cell']=impulse(prev,cur,nxt)
            row['impulse'],row['cell']=impulse(align(prev,cur,cv),cur,align(nxt,cur,cv))
        rows.append(row)
        prev,cur=cur,nxt
    peak=max(rows[1:-1],key=lambda r:r['impulse'])
    jump=max(rows[1:],key=lambda r:r['change'])
    indices=sorted({0,len(times)//2,len(times)-1,jump['index'],*(peak['index']+j for j in (-1,0,1))})
    board=Image.new('RGB',(960,216*((len(indices)+2)//3)),'#101c26')
    pen=ImageDraw.Draw(board)
    for j,i in enumerate(indices):
        x,y=j%3*320,j//3*216
        board.paste(Image.fromarray(np.rint(frame(i)*255).astype('uint8')),(x,y))
        pen.text((x+8,y+196),f'{i:03}   {times[i]:.4f} s',fill='white')
    board.save(out/'events.png')
    write(out/'timeline.json',rows)
    report=dict(status='diagnostic',source=identity,frames=len(times),flow=getattr(cv,'__version__',None),
                peak=peak,largest_transition=jump,board_indices=indices,seconds=time.perf_counter()-start,
                next='Inspect the peak cell and adjacent frames. Motion, reflections, cuts and occlusion can mimic a flash.',
                coordinates='Zero-based frame, stream PTS seconds. 8x8 raster cells from top left, x right y down. Unrotated 320x192 proxies.')
    write(out/'report.json',report)
    return report
