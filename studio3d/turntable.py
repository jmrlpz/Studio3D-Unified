"""Recover an elliptical profile from a known, fixed-camera turntable clip."""
import argparse
from pathlib import Path
from fractions import Fraction
import numpy as np
from .base import digest, invoke, parse, require, root_dir, serial, write, encode, Missing, Exhausted
from .trace import load, observe, run, sections


def check(views):
    """Train on front/right. Six other angles may veto but never tune the rings."""
    require(len(views)==8,'Eight equidistant observations required')
    rings = sections([views[0],views[2]])
    witnesses = []
    for i,v in enumerate(views):
        if i in (0,2):
            continue
        theta = i*np.pi/4
        projected = 2*np.hypot(np.cos(theta)*rings[:,1],np.sin(theta)*rings[:,2])
        seen = v['width_px']
        width = np.interp(rings[:,0],np.linspace(0,1,len(seen)),seen[::-1])/len(seen)
        residual = abs(projected-width)
        witnesses.append(dict(angle=i*45,mean_fraction_h=float(residual.mean()),
                              p95_fraction_h=float(np.percentile(residual,95))))
    return dict(witnesses=witnesses,
                passed=all(w['mean_fraction_h']<=.02 and w['p95_fraction_h']<=.04 for w in witnesses))


def extract(clip,out):
    common = ['-v','error','-protocol_whitelist','file','-f','mov']
    doc = parse(invoke(['ffprobe',*common,'-read_intervals','%+#242','-select_streams','v:0','-show_entries',
                        'stream=width,height,nb_frames,time_base:frame=best_effort_timestamp',
                        '-of','json',clip],30))
    stream = doc['streams'][0]
    frames = doc['frames']
    n = len(frames)
    require(8<=n<=240 and n%8==0 and int(stream['nb_frames'])==n,
            'Use 8..240 frames in multiples of eight, exactly one revolution without the duplicated end')
    require(stream['width']*stream['height']<=3840*2160,'Use at most UHD')
    ticks = [int(f['best_effort_timestamp']) for f in frames]
    delta = ticks[1]-ticks[0]
    require(delta>0 and all(t==ticks[0]+i*delta for i,t in enumerate(ticks)),
            'Irregular presentation time. Recapture with constant cadence.')
    invoke(['ffmpeg','-nostdin',*common,'-i',clip,'-map','0:v:0','-an','-vf',
            f'select=not(mod(n\\,{n//8}))','-fps_mode','passthrough','-frames:v','8',
            '-start_number','0','-n',out/'sample-%d.png'],45)
    return dict(count=n,rate=str(1/(Fraction(stream['time_base'])*delta)),
                indices=list(range(0,n,n//8)))


def reconstruct(clip,height,out,diameter=None,recover=False):
    clip,out = root_dir(clip),root_dir(out)
    require(clip.suffix.lower() in ('.mov','.mp4') and clip.is_file() and clip.stat().st_size<128*1024**2,
            'Use a trusted local MP4 or MOV under 128 MiB')
    out.mkdir(parents=True,exist_ok=False)
    record = dict(clip_sha256=digest(clip),status='hold',visual_acceptance='unverified')
    files = [out/f'sample-{i}.png' for i in range(8)]
    try:
        record['clock'] = extract(clip,out)
        require(digest(clip)==record['clip_sha256'],'Clip changed')
        record['sample_sha256'] = [digest(f) for f in files]
        views = []
        for i,f in enumerate(files):
            record['angle'] = i*45
            rgb = load(f)
            try:
                views.append(observe(rgb))
            except ValueError as exc:
                if not recover:
                    raise
                from .outline import retry
                entry = dict(frame=i,original=str(exc))
                record.setdefault('attempts',[]).append(entry)
                view,stats,_ = retry(rgb)
                entry.update(stats)
                views.append(view)
        del record['angle']
        audit = check(views)
        record.update(witnesses=audit['witnesses'],width_check=audit['passed'])
        require(audit['passed'],'Independent widths disagree. Check rotation, orientation, occlusion and cross-section.')
        require(record['sample_sha256']==[digest(f) for f in files],'Sample changed')
        result = run(files[0],files[2],height,out/'model',diameter=diameter,recover=recover)
        record['model'] = result[1] if isinstance(result,tuple) else result
        record['status'] = record['model']['status']
    except ValueError as e:
        record['next'] = str(e)
    except Exception as exc:
        record.update(status='failed',error=str(exc))
        raise
    finally:
        write(out/'turntable.json',record)
    return record


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--retry',action='store_true')
    p.add_argument('--clip',type=Path,required=True)
    p.add_argument('--height-m',type=float,required=True)
    p.add_argument('--check-diameter-m',type=float)
    p.add_argument('--out',type=Path,required=True)
    a = p.parse_args()
    try:
        with serial():
            result = reconstruct(a.clip,a.height_m,a.out,a.check_diameter_m,a.retry)
        print(encode(dict(status=result['status'],report=str(a.out/'turntable.json'),
                          next=result.get('next',result.get('model',{}).get('next')))))
        return 0 if result['status']=='review' else 1
    except (Missing,Exhausted) as exc:
        p.exit(3 if isinstance(exc,Missing) else 4,str(exc)+'\n')
    except (OSError,KeyError,ValueError,IndexError,RuntimeError,ZeroDivisionError) as exc:
        p.exit(2,str(exc)+'\n')


if __name__=='__main__':
    raise SystemExit(main())
