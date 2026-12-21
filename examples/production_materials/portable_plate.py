"""Analytic eight-lamp reference. Test moving occluders and invariant dark pigment offline."""
import json,sys
from pathlib import Path
import numpy as np
from PIL import Image

def main(folder, solved=None):
    y,x=np.indices((72,88))
    pigment=np.where(((x-y)%22<6)[:,:,None],.22,1.)*[.33,.27,.16]
    if solved:
        a=np.asarray(Image.open(solved/'diffuse.png'))/255
        rgb=np.where(a<.04045,a/12.92,((a+.055)/1.055)**2.4)
        support=np.asarray(Image.open(solved/'supported.png'))>0
        shadow=np.asarray(Image.open(solved/'shadow-frequency.png'))
        assert support.all() and abs(rgb-pigment).max()<.012
        assert (shadow==1).all()
        return
    folder.mkdir()
    job=dict(registration=dict(kind='fixed-calibrated-rig',evidence='analytic grid, static matte plane and chart'),
             roi=[8,8,96,80],reference_box=[0,0,6,6],size_metres=[.088,.072],
             neutral_reflectance_linear=[.18]*3,encoding='sRGB',response='linear-exposure-no-tone-map',frames=[])
    for i in range(8):
        a=i*np.pi/4
        direction=[.6*np.cos(a),.6*np.sin(a),.8]
        im=np.full((96,104,3),.18*.8)
        im[8:80,8:96]=pigment*.8*np.where((x//11==i)[:,:,None],.13,1.)
        encoded=np.where(im<.0031308,12.92*im,1.055*im**(1/2.4)-.055)
        name=f'light-{i}.png'
        Image.fromarray(np.rint(encoded*255).astype('uint8')).save(folder/name)
        job['frames'].append(dict(image=name,to_light=direction,camera_token='fixed'))
    (folder/'capture.json').write_text(json.dumps(job))

if __name__=='__main__':main(*map(Path,sys.argv[1:]))
