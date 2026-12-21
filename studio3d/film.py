"""Offline fixed-clock Three film and decoded A/V checks."""
from .base import *
import numpy as np
from PIL import Image,ImageDraw
import wave
from .render import pixels

def motion(poses):
    p=np.array([x['camera']+x['prop'] for x in poses])
    speed=np.diff(p,axis=0)
    return dict(endpoint=float(np.linalg.norm(p[0]-p[-1])),
        seam=float(np.linalg.norm(speed[0]-speed[-1])),
        duplicate=bool(np.linalg.norm(speed[-1])<1e-7),
        acceleration=float(np.max(np.linalg.norm(np.diff(speed,axis=0),axis=1))),
        framed=all(max(abs(x) for x in t['uv'][:2])<.95 and -1<t['uv'][2]<1 and t['crown']<.97 for t in poses))

def passes(m):
    return m['framed'] and not m['duplicate'] and m['endpoint']<1e-5 and m['acceleration']<.01 and m['seam']<.01

def score_audio(track,event):
    ix=np.where(abs(track)>.025)[0]
    return dict(onset=float(ix[0]/48000) if len(ix) else None,peak=float(np.max(abs(track))),
        offset_frames=float((ix[0]/48000-event)*30) if len(ix) else None,
        seam=float(abs(track[0]-track[-1])))

def audio_ok(a):
    return a['onset'] is not None and abs(a['offset_frames'])<=1 and .05<a['peak']<.95 and a['seam']<.005

def encode_film(p):
    poses=read(p/'poses.json')['poses']
    require(len(poses)==181 and len(list((p/'frames').glob('*.png')))==180,'Need exactly 180 frames plus virtual sample')
    n=48000*6
    event=max(poses,key=lambda x:x['pulse'])['frame']/30
    t=np.arange(n)/48000-3
    t0=t.clip(0)
    track=(np.sin(2*np.pi*528*t)+.43*np.sin(2*np.pi*799*t)+.14*np.sin(2*np.pi*1569*t))
    track*=.42*np.exp(-t0*3.4)*np.minimum(1,t0*420)
    with wave.open(str(p/'event.wav'),'wb') as w:
        w.setparams((1,2,48000,0,'NONE',''))
        w.writeframes((track*32767).astype('<i2').tobytes())
    clip=p/'Meridian.mp4'
    invoke(['ffmpeg','-v','error','-nostdin','-y','-framerate','30','-i',p/'frames/%03d.png','-i',p/'event.wav',
        '-c:v','libx264','-pix_fmt','yuv420p','-crf','16','-c:a','aac','-b:a','160k','-movflags','+faststart',clip])
    stream=parse(invoke(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',clip]))['streams']
    invoke(['ffmpeg','-v','error','-y','-i',clip,'-vn','-ar','48000','-ac','1','-f','f32le',p/'decoded.pcm'])
    samples=np.fromfile(p/'decoded.pcm',dtype='<f4')
    sound=score_audio(samples,event)
    dup=poses.copy();dup[-2]=poses[0]
    kink=poses.copy();kink[-2]=poses[1]
    diag={k:motion(v) for k,v in [('actual',poses),('duplicate',dup),('reverse',kink)]}
    frame=lambda i:p/'frames'/('%03d.png'%(i%180))
    residuals=[pixels(frame(i),frame(i+1))['mae'] for i in range(177,182)]
    virtual=pixels(frame(0),p/'virtual.png')
    write(p/'streams.json',stream)
    invoke(['ffmpeg','-v','error','-nostdin','-y','-stream_loop','1','-i',clip,'-c','copy',p/'two-cycles.mp4'])
    invoke(['ffmpeg','-v','error','-nostdin','-y','-i',p/'two-cycles.mp4','-vf',
        'select=between(n\\,176\\,183),scale=384:216,tile=4x2','-frames:v','1',p/'seam.png'])
    invoke(['ffmpeg','-v','error','-nostdin','-y','-i',clip,'-vf',
        'select=not(mod(n\\,15)),scale=320:180,tile=4x3','-frames:v','1',p/'story.png'])
    two=int(invoke(['ffprobe','-v','error','-select_streams','v','-count_frames','-show_entries','stream=nb_read_frames',
        '-of','csv=p=0',p/'two-cycles.mp4']).strip())
    tests=dict(motion=passes(diag['actual']),duplicate=not passes(diag['duplicate']),kink=not passes(diag['reverse']),
        frame_count=stream[0]['nb_read_frames']=='180' and two==360 and stream[0]['r_frame_rate']=='30/1',
        sound=bool(audio_ok(sound)),late=not audio_ok(score_audio(np.roll(samples,4800),event)),
        missing=not audio_ok(score_audio(samples*0,event)),virtual=virtual['mae']<.03,
        seam=.5*min(residuals[:2])<residuals[2]<1.5*max(residuals[3:]),
        codecs=[s['codec_name'] for s in stream]==['h264','aac'])
    report=dict(tests=tests,sound=sound,event_s=event,poses=diag,virtual=virtual,seam_mae=residuals,
        samples=180,decoded_two_cycles=two,sha256=digest(clip),resolution=[stream[0]['width'],stream[0]['height']])
    write(p/'film.json',report)
    if not all(tests.values()):raise Quality(str(tests))
    return report

def produce(p,src):
    p.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(src,p/'gate.glb')
    invoke(['node','web/runner.ts',p,'film'],240)
    return encode_film(p)
