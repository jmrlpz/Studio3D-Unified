"""Check known registered witness patches before attempting image-based relighting."""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from .base import digest, encode, require


def _gray(image):
    a = np.asarray(image)
    require(a.ndim == 2 and min(a.shape) >= 32 and a.size <= 8_294_400
            and a.dtype == np.uint8, 'Use 32px-or-larger 8-bit grayscale registration witnesses')
    return a


def _correlate(search, tmpl, backend):
    if backend == 'opencv':
        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError('OpenCV is unavailable in this interpreter; use --backend numpy') from exc
        scores = cv2.matchTemplate(search, tmpl, cv2.TM_CCOEFF_NORMED).astype(float)
        windows = np.lib.stride_tricks.sliding_window_view(search, tmpl.shape)
        # OpenCV may return a misleading finite coefficient for constant patches.
        valid = np.ptp(windows, axis=(-2,-1)) >= 8
        return np.where(valid, scores, -1.)
    windows = np.lib.stride_tricks.sliding_window_view(search, tmpl.shape).astype(np.float64)
    base = tmpl.astype(np.float64)-tmpl.mean()
    valid = np.ptp(windows, axis=(-2,-1)) >= 8
    centered = windows-windows.mean(axis=(-2,-1),keepdims=True)
    scale = np.sqrt((base*base).sum()*(centered*centered).sum(axis=(-2,-1)))
    return np.divide((centered*base).sum(axis=(-2,-1)),scale,
                     out=np.full(scale.shape,-1.),where=valid & (scale>0))


def assess(reference, candidate, anchors, *, backend='numpy', radius=8,
           max_offset_px=0, min_correlation=.86, min_peak_gap=.035):
    """Independent expected landmarks; report integer offsets but never warp plates.

    Arrays are equally sized grayscale captures, and anchor rectangles are
    (x, y, width, height) in top-left image coordinates. This does not verify
    triples of camera matrices, arbitrary projective registration, or matching depths.
    """
    ref, cur = _gray(reference), _gray(candidate)
    require(ref.shape == cur.shape, 'Registration dimensions differ; reacquire before fitting')
    require(backend in ('opencv','numpy') and type(radius) is int and 2 <= radius <= 16
            and type(max_offset_px) is int and 0 <= max_offset_px < radius,
            'Invalid registration backend, search radius or integer tolerance')
    require(all(type(v) in (int,float) for v in (min_correlation,min_peak_gap))
            and .65 <= min_correlation <= 1. and .01 <= min_peak_gap <= .5,
            'Invalid correlation or ambiguity limit')
    require(isinstance(anchors,(list,tuple)) and 3 <= len(anchors) <= 8,
            'Supply 3..8 preregistered distinct witness rectangles')
    known = []
    for box in anchors:
        require(isinstance(box,(tuple,list)) and len(box)==4 and all(type(v) is int for v in box),
                'Expected integer x,y,width,height witness')
        x,y,w,h = box
        require(8 <= min(w,h) and max(w,h) <= 32 and x >= radius and y >= radius
                and x+w+radius <= ref.shape[1] and y+h+radius <= ref.shape[0],
                'Witness rectangle or search padding goes beyond bounds')
        require(all(x+w<=u or u+v<=x or y+h<=p or p+q<=y for u,p,v,q in known),
                'Witness rectangles overlap')
        known.append(tuple(box))
    centers = np.array([(x+w/2,y+h/2) for x,y,w,h in known])
    spread = np.linalg.svd(centers-centers.mean(axis=0),compute_uv=False)
    require(spread[-1] >= 4., 'Witnesses should span both image axes, not a single edge')

    rows = []
    for x,y,w,h in known:
        tmpl = ref[y:y+h,x:x+w]
        row = dict(anchor=[x,y,w,h], offset_px=None, correlation=None, peak_gap=None)
        if tmpl.std() < 9.:
            rows.append(dict(row,reason='low contrast reference witness'))
            continue
        search = cur[y-radius:y+h+radius,x-radius:x+w+radius]
        scores = _correlate(search,tmpl,backend)
        yy,xx = np.unravel_index(int(scores.argmax()),scores.shape)
        strength = float(np.clip(scores[yy,xx],-1.,1.))
        other = scores.copy()
        other[max(0,yy-1):yy+2,max(0,xx-1):xx+2] = -1.
        gap = strength-float(other.max())
        row.update(correlation=strength,peak_gap=gap)
        if strength < min_correlation or gap < min_peak_gap:
            rows.append(dict(row,reason='weak or ambiguous match'))
            continue
        if yy in (0,2*radius) or xx in (0,2*radius):
            rows.append(dict(row,reason='best match is on the search boundary'))
            continue
        rows.append(dict(row,offset_px=[int(xx-radius),int(yy-radius)]))
    offsets = [r['offset_px'] for r in rows]
    info = dict(backend=backend, dimensions=[ref.shape[1],ref.shape[0]], anchors=rows,
                status='inconclusive', offset_px=None, visual_review='not_assessed')
    if None in offsets:
        return dict(info,reason='At least one planned witness is not reliably observed')
    if len(set(map(tuple,offsets))) != 1:
        return dict(info,reason='Inconsistent offsets; inspect pose, crop, zoom and landmarks')
    xy = offsets[0]
    if max(map(abs,xy)) > max_offset_px:
        return dict(info,status='misregistered',offset_px=xy,
                    reason='Locked capture is shifted; reacquire instead of fitting or auto-warping')
    return dict(info,status='registered',offset_px=xy,reason='Witnesses agree within integer tolerance')


def _load(path):
    with Image.open(path) as im:
        require(im.format=='PNG' and im.width*im.height<=8_294_400,
                'Use an original PNG witness capture inside the image budget')
        return np.asarray(im.convert('L'))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference',type=Path)
    p.add_argument('candidate',type=Path)
    p.add_argument('--anchor',action='append',required=True,metavar='X,Y,W,H')
    p.add_argument('--backend',choices=('numpy','opencv'),default='numpy')
    p.add_argument('--radius',type=int,default=8)
    p.add_argument('--max-offset-px',type=int,default=0)
    a = p.parse_args(argv)
    try:
        anchors = [tuple(map(int,s.split(','))) for s in a.anchor]
        result = assess(_load(a.reference),_load(a.candidate),anchors,backend=a.backend,
                        radius=a.radius,max_offset_px=a.max_offset_px)
        print(encode(dict(result,sha256=dict(reference=digest(a.reference),candidate=digest(a.candidate)))))
    except (OSError, ValueError, RuntimeError) as error:
        print(encode(dict(status='invalid_or_unavailable',error=str(error))),file=sys.stderr)
        return 2
    return 0 if result['status']=='registered' else 1


if __name__ == '__main__':
    raise SystemExit(main())
