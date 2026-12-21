"""Track the projected center of a compact colored silhouette within a single shot."""
import math

import cv2 as cv
import numpy as np

from .base import require


def components(hsv, color, radius, shadow=False):
    """Bridge thin foreground occluders but measure support on original pixels."""
    hue, sat, chroma = color
    h, s, v = cv.split(hsv.astype(np.float32))
    delta = np.abs(h - hue)
    # Reduced irradiance can preserve hue and saturation while suppressing
    # absolute chroma. Never use the low-light floor for initial acquisition.
    floor = max(14, chroma * .16) if shadow else max(34, chroma * .41)
    strong = ((np.minimum(delta, 180 - delta) < 7) & (s >= max(65, sat * .8))
              & (s * v / 255 >= floor)).astype(np.uint8)
    cleaned = cv.morphologyEx(strong, cv.MORPH_OPEN, np.ones((3, 3), np.uint8))
    extent = 2 * max(1, round(radius * .23)) + 1
    kernel = cv.getStructuringElement(cv.MORPH_ELLIPSE, (extent, extent))
    closed = cv.morphologyEx(cleaned, cv.MORPH_CLOSE, kernel)
    contours, _ = cv.findContours(closed, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        if cv.contourArea(contour) < max(25, radius**2 * .65):
            continue
        hull = cv.convexHull(contour)
        x, y, w, height = cv.boundingRect(hull)
        if x == 0 or y == 0 or x + w >= h.shape[1] or y + height >= h.shape[0]:
            continue
        moments = cv.moments(hull)
        area = moments['m00']
        center = np.array([moments['m10'], moments['m01']]) / area
        axes = cv.minAreaRect(hull)[1]
        aspect = min(axes) / max(axes)
        if aspect < .38 or area < .60 * math.prod(axes):
            continue
        region = np.zeros((height, w), np.uint8)
        cv.fillConvexPoly(region, hull - np.int32([x, y]), 1)
        pixels = region & cleaned[y:y+height, x:x+w]
        support = float(pixels.sum() / region.sum())
        if support >= .68:
            yield center, area, aspect, support, hull


class ShapeBank:
    """Short gaps need two observations. Straight long returns need three. Cuts stop tracking."""

    def __init__(self, rgb, xy):
        hsv = cv.cvtColor(rgb, cv.COLOR_RGB2HSV)
        h, w = hsv.shape[:2]
        x, y = np.rint(xy).astype(int)
        require(2 <= x < w-2 and 2 <= y < h-2, 'Choose a center inside the image.')
        pixels = hsv[y-2:y+3, x-2:x+3].astype(float).reshape(-1, 3)
        phase = np.exp(1j * pixels[:, 0] * math.pi / 90).mean()
        sat = np.median(pixels[:, 1])
        chroma = np.median(pixels[:, 1] * pixels[:, 2] / 255)
        require(abs(phase) >= .93 and sat >= 80 and chroma >= 40,
                'Use a saturated center or retry --track without --shape-center.')
        # The clicked pixel can lie on dark texture. Estimate typical contrast
        # from a small center neighborhood before separating a dim background.
        radius = max(3, round(.025 * min(h, w)))
        sample = hsv[max(0,y-radius):y+radius+1, max(0,x-radius):x+radius+1].astype(float)
        hue = (np.angle(phase) * 90 / math.pi) % 180
        delta = np.abs(sample[:,:,0] - hue)
        similar = (np.minimum(delta,180-delta) < 8) & (sample[:,:,1] >= sat*.68)
        if similar.mean() >= .7:
            contrasts = (sample[:,:,1] * sample[:,:,2] / 255)[similar]
            chroma = max(chroma, np.percentile(contrasts, 80))
        self.color = (hue, sat, chroma)
        for center, area, aspect, support, hull in components(hsv, self.color, 3):
            radius = math.sqrt(area / math.pi)
            if (area < .04*w*h and radius >= 5 and support >= .8
                    and np.linalg.norm(center-xy) <= .22*radius
                    and cv.pointPolygonTest(hull, (int(x), int(y)), False) >= 0):
                self.area, self.aspect, self.r = area, aspect, radius
                self.last = center
                break
        else:
            raise ValueError('Use an isolated compact silhouette and mark its center, or retry plain --track.')
        self.velocity = np.zeros(2)
        self.last_t = 0.
        self.lost = 0
        self.pending = None
        self.stopped = False
        self.low_light = False
        self.history = [(0., self.last)]
        self.returning = []
        self.disputed = False

    def forecast(self, t):
        """Only continue well observed straight screen motion over a comparable gap."""
        if self.disputed or len(self.history) < 8:
            return None
        times = np.array([q[0] for q in self.history])
        span = times[-1] - times[0]
        if span < .35 or t-self.last_t > min(1.5, span):
            return None
        points = np.array([q[1] for q in self.history])
        i, j = np.triu_indices(len(times), k=1)
        keep = times[j]-times[i] >= span/3
        i, j = i[keep], j[keep]
        speed = np.median((points[j]-points[i])/(times[j]-times[i])[:,None], axis=0)
        start = np.median(points - (times-times[0])[:,None]*speed, axis=0)
        residual = np.linalg.norm(points-start-(times-times[0])[:,None]*speed, axis=1)
        if (np.percentile(residual, 80) > max(1.5, .12*self.r)
                or np.linalg.norm(speed)*span < 2*self.r):
            return None
        return start + (t-times[0])*speed, speed

    def step(self, rgb, gray, t, cut):
        dt = t - self.last_t
        forecast = self.forecast(t) if dt > .55 else None
        if cut or self.stopped or dt <= 0 or (dt > .55 and forecast is None):
            self.stopped = True
            return dict(state='reseed', reason='cut or stale position')
        if forecast is None:
            pred = self.last + self.velocity * min(.22, dt)
            limit = max(1.5*self.r, min(85., 210*dt))
        else:
            pred, speed = forecast
            limit = 1.5*self.r
        pad = math.ceil(limit + 3*self.r)
        x, y = np.rint(pred).astype(int)
        left, top = max(0, x-pad), max(0, y-pad)
        crop = rgb[top:max(0, y+pad+1), left:max(0, x+pad+1)]
        matches = []
        shadow = False
        if crop.size:
            hsv = cv.cvtColor(crop, cv.COLOR_RGB2HSV)
            # Search darker silhouettes only on a well constrained motion path.
            # Never use a second search to resolve competing observations.
            for shadow in ([False, True] if forecast is not None or (self.low_light and not self.lost) else [False]):
                for center, area, aspect, support, _ in components(hsv, self.color, self.r, shadow):
                    point = center + [left, top]
                    drift = np.linalg.norm(point-pred)
                    ratio = area/self.area
                    if (.72 <= ratio <= 1.38 and abs(aspect-self.aspect) < .22 and drift <= limit):
                        matches.append((point, ratio, support, drift))
                if matches:
                    break
        if len(matches) != 1:
            self.returning.clear()
            self.disputed |= len(matches) > 1
            self.pending = None
            self.lost += 1
            return dict(state='ambiguous' if matches else 'unobserved', plausible=len(matches))
        xy, ratio, support, drift = matches[0]
        diag = dict(area_ratio=round(ratio, 3), support=round(support, 3),
                    innovation_px=round(float(drift), 2))
        if shadow:
            diag['low_light_trial'] = True
        if forecast is not None:
            # A prediction is never emitted as a measurement. Require a new
            # sequence with observed position, silhouette and velocity support.
            if drift > .5*self.r or not .82 <= ratio <= 1.22 or support < .8:
                self.returning.clear()
                self.lost += 1
                return dict(state='unobserved', reason='weak return', **diag)
            self.returning.append((t, xy))
            self.returning = self.returning[-3:]
            self.lost += 1
            elapsed = t - self.returning[0][0]
            if len(self.returning)<3 or elapsed <= 0:
                return dict(state='tentative', reason='check return velocity', **diag)
            observed = xy - self.returning[0][1]
            expected = elapsed * speed
            error = np.linalg.norm(observed - expected)
            if observed @ expected <= 0 or error > max(2., .4*np.linalg.norm(expected)):
                return dict(state='tentative', reason='return motion mismatch', **diag)
            self.history = self.returning.copy()
            self.returning.clear()
            self.low_light = shadow
            self.velocity = speed
            self.last, self.last_t, self.lost, self.pending = xy, t, 0, None
            return dict(state='shape-return', xy=xy.tolist(), gap_seconds=dt,
                        velocity_residual_px=round(float(error), 2), **diag)
        if self.lost and (self.pending is None or
                np.linalg.norm(xy-self.pending[0]) > max(.75*self.r, 300*(t-self.pending[1]))):
            self.pending = (xy, t)
            return dict(state='tentative', **diag)
        self.low_light = shadow
        self.velocity = .5*self.velocity + .5*(xy-self.last)/dt
        state = 'shape-reacquired' if self.lost else 'shape-center'
        if self.lost:
            self.history.clear()
        self.disputed = False
        self.history = (self.history + [(t, xy)])[-60:]
        self.last, self.last_t, self.lost, self.pending = xy, t, 0, None
        return dict(state=state, xy=xy.tolist(), **diag)
