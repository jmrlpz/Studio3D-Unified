"""Conservative center-of-visible-color proxy; not a physical point or an identity classifier."""
import math
import cv2 as cv
import numpy as np


def mask(hsv,hue,sat,val):
    h=hsv[:,:,0].astype(np.int16);dist=np.abs(h-round(hue))
    return ((np.minimum(dist,180-dist)<11)&(hsv[:,:,1]>=max(52,.45*sat))&(hsv[:,:,2]>=max(32,.32*val))).astype('uint8')


class ChromaCentroid:
    @staticmethod
    def seed(rgb,xy,r):
        hsv=cv.cvtColor(rgb,cv.COLOR_RGB2HSV)
        x,y=np.rint(xy).astype(int);center=hsv[y-2:y+3,x-2:x+3].reshape(-1,3)
        s,v=np.median(center[:,1:],axis=0)
        if s<65 or v<35:return None
        # Circular hue average avoids splitting near red at hue index zero.
        theta=center[:,0].astype(float)*math.pi/90
        mean=np.exp(1j*theta).mean();hue=(np.angle(mean)*90/math.pi)%180
        if abs(mean)<.92:return None
        _,labels,stats,centers=cv.connectedComponentsWithStats(mask(hsv,hue,s,v))
        k=labels[y,x]
        if not k:return None
        area=stats[k,4];p=centers[k];radius=math.sqrt(area/math.pi)
        if not (.22*r*r<area<48*r*r and area<rgb.shape[0]*rgb.shape[1]*.025 and np.linalg.norm(p-xy)<=.45*radius):return None
        b=ChromaCentroid()
        b.hsv=(hue,s,v);b.area=int(area);b.offset=np.array(xy)-p;b.radius=radius
        b.fill=area/(stats[k,2]*stats[k,3]);return b

    def nearby(self,rgb,pred,dt,r):
        # No global search by color. Only continuation of a recent local observation.
        if dt<=0 or dt>.85:return None
        crop_r=int(max(3*r,4*self.radius+220*dt))
        h,w=rgb.shape[:2];x,y=np.rint(pred).astype(int)
        xa,ya=max(0,x-crop_r),max(0,y-crop_r);xb,yb=min(w,x+crop_r+1),min(h,y+crop_r+1)
        if min(xb-xa,yb-ya)<3:return None
        hsv=cv.cvtColor(rgb[ya:yb,xa:xb],cv.COLOR_RGB2HSV)
        _,_,stats,centers=cv.connectedComponentsWithStats(mask(hsv,*self.hsv))
        choices=[]
        for k in range(1,len(stats)):
            cx,cy,bw,bh,area=stats[k];ratio=area/self.area
            if not .32<=ratio<=1.95 or cx==0 or cy==0 or cx+bw>=xb-xa or cy+bh>=yb-ya:continue
            fill=area/(bw*bh)
            if abs(fill-self.fill)>.4:continue
            xy=centers[k]+[xa,ya]+self.offset*math.sqrt(ratio)
            drift=float(np.linalg.norm(xy-pred))
            if drift>max(1.9*self.radius,140*dt):continue
            choices.append((xy,ratio,drift))
        if len(choices)!=1:return None
        xy,ratio,drift=choices[0]
        return xy,dict(color_area_ratio=round(float(ratio),3),innovation_px=round(drift,2),
                        proxy_uncertainty_px=round(self.radius*(.24+.75*abs(1-ratio)),2))
