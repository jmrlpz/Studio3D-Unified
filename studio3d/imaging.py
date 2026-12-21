"""Display-space comparisons and repeatable image evidence. Never an aesthetic pass."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from .base import require, write, digest


def rgb(p):
    with Image.open(p) as im:
        require(8<=min(im.size) and im.width*im.height<=20_000_000, 'Image size outside analysis budget')
        return np.asarray(im.convert('RGB'), dtype=np.float32)/255


def region(file, shape):
    if file is None:
        return np.ones(shape[:2], bool)
    with Image.open(file) as im:
        require(im.size==tuple(shape[1::-1]), 'Registration size mismatch')
        mask = np.asarray(im.getchannel('A') if 'A' in im.getbands() else im.convert('L')) >= 128
    require(mask.sum()>=16, 'Empty or tiny mask')
    return mask


def measurements(x, target, mask):
    require(x.shape==target.shape and x.shape[:2]==mask.shape, 'Use a registered reference of equal size')
    delta = x-target
    roi = x[mask]
    return dict(mae=float(np.abs(delta[mask]).mean()), full=float(np.abs(delta).mean()),
                clip=float((roi>=254/255).any(axis=1).mean()),
                black=float((roi<=1/255).all(axis=1).mean()),
                bias=[float(v) for v in delta[mask].mean(axis=0)])


def signature(x, m):
    y = x @ np.array([.2126,.7152,.0722],dtype=np.float32)
    h,w=y.shape
    ys,xs = np.where(m)
    l,r,b,t = int(xs.min()),int(xs.max()+1),int(ys.min()),int(ys.max()+1)
    dy,dx=np.gradient(y)
    inside=m.copy()
    for axis in (0,1):
        inside &= np.roll(m,1,axis)&np.roll(m,-1,axis)
    inside[[0,-1],:]=False
    inside[:,[0,-1]]=False
    gy,gx=dy[inside],dx[inside]
    contrast=float(np.sqrt(np.mean(gx**2+gy**2))) if len(gx) else None
    # A strong line in a high-passed, windowed spectrum indicates periodic structure.
    tile=y[b:t,l:r]
    step=max(1,int(np.ceil(max(tile.shape)/768)))
    tile=tile[::step,::step]
    window=np.outer(np.hanning(tile.shape[0]),np.hanning(tile.shape[1]))
    z=(tile-tile.mean())*window*m[b:t:step,l:r:step]
    freq=np.abs(np.fft.rfft2(z))**2
    iy,ix=np.meshgrid(np.fft.fftfreq(z.shape[0]),np.fft.rfftfreq(z.shape[1]),indexing='ij')
    radius=np.hypot(ix,iy)
    freq[radius<max(.035,4/min(tile.shape))]=0
    freq[radius>.48]=0
    peak=np.unravel_index(np.argmax(freq),freq.shape)
    energy=float(freq.sum())
    period=float(step/radius[peak]) if energy>1e-6 else None
    return dict(luma=[float(v) for v in np.quantile(y[m],[.02,.5,.98])],
                chroma=float(np.ptp(x[m],axis=1).mean()), texture_rms=contrast,
                clipped_channel=float((x[m]>=254/255).any(axis=1).mean()),
                zero_channel=float((x[m]<=1/255).any(axis=1).mean()),
                period_px=period, peak_share=float(freq[peak]/max(energy,1e-6)),
                bounds=[l,b,r,t], margin=min(l/w,b/h,1-r/w,1-t/h), coverage=float(m.mean()))


def critique(image, mask=None, reference=None, reference_mask=None, frames=()):
    x=rgb(image)
    m=region(mask,x.shape)
    features=signature(x,m)
    issues=[]
    def add(code,action):
        issues.append(dict(code=code, test=action))
    if features['clipped_channel']>.025:
        add('highlight', 'Compare a lower key setting against the same rim and check channel clipping.')
    if features['zero_channel']>.12:
        add('crushed', 'Inspect the pre-grade render. Check channel loss before raising saturation.')
    if features['peak_share']>.055:
        add('repetition', 'Inspect the reported pitch at two distances. Rule out designed ribs before changing texture scale.')
    if mask and features['margin']<.02:
        add('framing', 'Confirm intentional crop and check the protected edge in the alternate camera.')
    result=dict(features=features, source=digest(image), hypotheses=issues, visual_review='pending')
    if reference:
        target=rgb(reference)
        comparison=measurements(x,target,m)
        rm=region(reference_mask,target.shape) if reference_mask else m
        ref=signature(target,rm)
        result.update(reference=digest(reference), target=ref, comparison=comparison)
        if reference_mask and mask:
            result['iou']=float((rm&m).sum()/(rm|m).sum())
            bands=np.array_split(np.arange(len(m)),min(12,len(m)))
            result['section_width_error_px']=[round(float((m[b].sum()-float(rm[b].sum()))/len(b)),2) for b in bands]
            if result['iou']<.97:
                add('profile', 'Verify pose and projection, then compare the widest section error and landmarks before altering anatomy.')
        a,b=features['texture_rms'],ref['texture_rms']
        if a is not None and b and a < .6*b:
            add('surface', 'Check focal plane, then compare roughness and bump under grazing light. Low variation can also mean defocus.')
        if features['chroma']>ref['chroma']*1.4+.035:
            add('pigment', 'Test the unlit colour map before changing light colour or coat.')
        if abs(features['luma'][1]-ref['luma'][1])>.055:
            add('illumination', 'Check view transform and camera registration, then calibrate a light at a time.')
    if frames:
        require(2<=len(frames)<=239, 'Supply 2 to 239 following frames')
        diffs=[]
        prev=x
        for f in frames:
            cur=rgb(f)
            diffs.append(measurements(cur,prev,m)['mae'])
            prev=cur
        result['frame_steps']=diffs
        median=float(np.median(diffs))
        if max(diffs)>max(.045,median*4) or min(diffs)==0 and max(diffs)>.01:
            add('temporal', 'Step through the outlier. Check visibility, intentional cuts, duplicate holds and world transforms.')
    result['route']='diagnose' if issues else 'retain native and review'
    return result


def board(files, labels, out, columns=2, size=(480,320)):
    w,h=size
    rows=(len(files)+columns-1)//columns
    im=Image.new('RGB',(columns*w,rows*(h+26)),(18,20,23))
    draw=ImageDraw.Draw(im)
    for i,(f,label) in enumerate(zip(files,labels,strict=True)):
        x,y=i%columns*w,i//columns*(h+26)
        with Image.open(f) as frame:
            frame.thumbnail((w-4,h-4),Image.Resampling.LANCZOS)
            im.paste(frame,(x+(w-frame.width)//2,y+(h-frame.height)//2))
        draw.text((x+12,y+h+3),label,fill='white',font_size=15)
    im.save(out)
    return im
