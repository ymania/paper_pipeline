"""Forward-only GPU renderer. Optical depths are in scene units, not metres."""
import argparse,json
from pathlib import Path
import numpy as np
import cv2 as cv
import pycolmap as pc
import warp as wp
from .raster import bin_tiles

@wp.kernel
def composite(g:wp.array2d(dtype=float),ids:wp.array(dtype=int),offsets:wp.array(dtype=int),
              z:wp.array(dtype=float),w:int,out:wp.array2d(dtype=float),owner:wp.array(dtype=int)):
    p=wp.tid()
    x=p%w
    y=p//w
    tile=(y//16)*((w+15)//16)+x//16
    T=float(1.)
    mass=float(0.)
    best=float(0.)
    mean=float(0.)
    scatter=float(0.)
    owner[p]=-1
    for n in range(offsets[tile],offsets[tile+1]):
        i=ids[n]
        dx=float(x)-g[i,0]
        dy=float(y)-g[i,1]
        u=g[i,2]*dx+g[i,3]*dy
        v=g[i,3]*dx+g[i,4]*dy
        q=dx*u+dy*v
        if q>12.0:
            continue
        a=g[i,5]*wp.exp(-0.5*q)
        weight=T*a
        if weight<=0.0:
            continue
        if weight>best:
            best=weight
            owner[p]=i
        mass=mass+weight
        delta=z[i]-mean
        mean=mean+weight*delta/mass
        scatter=scatter+weight*delta*(z[i]-mean)
        for c in range(3):
            out[p,c]=out[p,c]+weight*g[i,6+c]
        T=T*(1.0-a)
        if T<0.0001:
            break
    out[p,3]=1.0-T
    if mass>0.0:
        out[p,4]=mean
        out[p,5]=wp.sqrt(wp.max(0.0,scatter/mass))
        out[p,6]=best/mass

def forward(uv,z,cov,attrs,h,w):
    g,ids,offsets=bin_tiles(uv,z,cov,attrs,h,w)
    def upload(a,dtype=wp.float32):
        return wp.array(np.ascontiguousarray(a),dtype=dtype,device='cuda:0')
    o=wp.zeros((h*w,7),dtype=float,device='cuda:0')
    i=wp.empty(h*w,dtype=int,device='cuda:0')
    wp.launch(composite,h*w,inputs=[upload(g),upload(ids,wp.int32),upload(offsets,wp.int32),
              upload(z),w,o,i],device='cuda:0')
    return o.numpy().reshape(h,w,7),i.numpy().reshape(h,w)

def cameras(folder,names):
    r=pc.Reconstruction(str(folder))
    byname={v.name:v for v in r.images.values()}
    for name in names:
        v=byname[name]; cam=v.camera; t=v.cam_from_world()
        yield dict(name=name,model=cam.model.name,width=cam.width,height=cam.height,
                   params=cam.params.tolist(),R=t.rotation.matrix().tolist(),t=t.translation.tolist())

class Renderer:
    def __init__(self,path):
        with np.load(path) as data:
            self.x,self.b,self.a=[data[k] for k in ('xyz','factor','attrs')]
    def view(self,v,width,step):
        cam=pc.Camera(model=v['model'],width=v['width'],height=v['height'],params=v['params'])
        h=round(cam.height*width/cam.width)
        R=np.asarray(v['R'])
        q=self.x@R.T+v['t']
        scale=np.array([width/cam.width,h/cam.height])
        def project(x):return np.nan_to_num(cam.img_from_cam(x)*scale-.5,nan=-1e5)
        uv=project(q)
        J=np.stack([(project(q+step*d)-uv)/step for d in R.T],axis=2)
        U=J@self.b
        cov=U@U.transpose(0,2,1)+.25*np.eye(2)
        q[cov.trace(axis1=1,axis2=2)>800*(width/640)**2,2]=-1
        return forward(uv,q[:,2],cov,self.a,h,width)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('scene',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--width',type=int,default=640)
    p.add_argument('--sparse',type=Path);p.add_argument('--views',type=Path)
    a=p.parse_args()
    if a.views:spec=json.loads(a.views.read_text())
    else:
        if not a.sparse:p.error('supply --views or --sparse')
        s=json.loads(a.scene.with_name('stats.json').read_text())
        spec=dict(step=s['unit']*.001,views=list(cameras(a.sparse,[s['target']]+s['train'])))
    engine=Renderer(a.scene)
    a.out.mkdir(parents=True,exist_ok=False)
    (a.out/'views.json').write_text(json.dumps(spec,indent=2))
    for j,v in enumerate(spec['views']):
        y,i=engine.view(v,a.width,spec['step'])
        prefix=str(a.out/f'{j:03d}')
        valid=i>=0
        np.savez_compressed(prefix+'.npz',owner=i,alpha=y[:,:,3],depth=np.where(valid,y[:,:,4],np.nan),
                            depth_std=y[:,:,5],dominance=y[:,:,6])
        if not cv.imwrite(prefix+'.png',np.uint8(np.clip(y[:,:,:3][:,:,::-1]*255,0,255))):raise IOError(prefix)
        print(j,v['name'],round(float((y[:,:,3]>.5).mean()),5))
if __name__=='__main__':main()
