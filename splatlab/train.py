import argparse,json,zipfile
from pathlib import Path
import cv2 as cv
import numpy as np
import pycolmap as pc
from scipy.spatial.transform import Rotation
from .raster import render

def export(path,X,B,A):
    val,rot=np.linalg.eigh(B@B.transpose(0,2,1))
    rot[:,:,0]*=np.sign(np.linalg.det(rot))[:,None]
    quat=Rotation.from_matrix(rot).as_quat()[:,[3,0,1,2]]
    fields='x y z nx ny nz f_dc_0 f_dc_1 f_dc_2 opacity scale_0 scale_1 scale_2 rot_0 rot_1 rot_2 rot_3'.split()
    v=np.c_[X,np.zeros_like(X),(A[:,1:]-.5)/.28209479177387814,
            np.log(A[:,0]/(1-A[:,0])),.5*np.log(np.maximum(val,1e-16)),quat]
    if not np.isfinite(v).all():raise ValueError('divergence')
    with path.open('wb') as f:
        f.write(('ply\nformat binary_little_endian 1.0\nelement vertex %s\n'%len(X)+''.join('property float '+s+'\n' for s in fields)+'end_header\n').encode())
        v.astype('<f4').tofile(f)

def main():
    p=argparse.ArgumentParser()
    for k in ('sparse','archive','anchor','out'):p.add_argument(k)
    p.add_argument('--steps',type=int,default=160)
    p.add_argument('--width',type=int,default=640)
    p.add_argument('--neighbors',type=int,default=4)
    p.add_argument('--fixed-count',action='store_true')
    a=p.parse_args()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=False)
    r=pc.Reconstruction(a.sparse)
    z=zipfile.ZipFile(a.archive)
    names={Path(n).name:n for n in z.namelist() if '/images/' in n}
    vs=sorted(r.images.values(),key=lambda v:v.name)
    i=next(i for i,v in enumerate(vs) if Path(v.name).name==a.anchor)
    train=vs[max(0,i-a.neighbors):i]+vs[i+1:i+1+a.neighbors]
    ids=sorted({q.point3D_id for v in train for q in v.points2D if q.has_point3D()})
    X=np.array([r.points3D[j].xyz for j in ids])
    C=np.array([r.points3D[j].color for j in ids])/255
    ref=vs[i]
    def data(v):
        cam=v.camera;t=v.cam_from_world()
        img=cv.imdecode(np.frombuffer(z.read(names[Path(v.name).name]),np.uint8),1)
        w=a.width;h=round(cam.height*w/cam.width)
        img=cv.resize(img,(w,h),interpolation=cv.INTER_AREA)[:,:,::-1]/255
        return cam,t.rotation.matrix(),t.translation,img
    frames=[data(v) for v in train];test=data(ref)
    cam,R,t,_=frames[0]
    unit=np.median((X@R.T+t)[:,2])*cam.width/(cam.params[0]*a.width)
    if unit<=0:raise ValueError('bad depth')
    center=X.mean(0)
    theta=np.c_[(X-center)/unit,np.tile(3*np.eye(3).ravel(),(len(X),1)),np.full(len(X),.82),C]
    def unpack():
        return center+theta[:,:3]*unit,theta[:,3:12].reshape(-1,3,3),theta[:,12:]
    def run(frame):
        cam,R,t,img=frame
        X,B,A=unpack()
        q=X@R.T+t
        scale=np.array([a.width/cam.width,len(img)/cam.height])
        def project(q):return np.nan_to_num(cam.img_from_cam(q)*scale-.5,nan=-1e5)
        uv=project(q)
        J=np.stack([(project(q+unit*.001*d)-uv)*1000 for d in R.T],axis=2)
        U=J@B
        cov=U@U.transpose(0,2,1)+.25*np.eye(2)
        q[cov.trace(axis1=1,axis2=2)>800,2]=-1
        pic,g=render(uv,q[:,2],cov,A,img)
        G=g[:,[2,3,3,4]].reshape(-1,2,2)
        G[:,0,0]*=2;G[:,1,1]*=2
        dB=J.transpose(0,2,1)@G@U
        return pic,np.c_[np.einsum('ni,nij->nj',g[:,:2],J),dB.reshape(-1,9),g[:,5:]],np.linalg.norm(g[:,:2],axis=1)
    stats=dict(steps=a.steps,fixed_count=a.fixed_count,train=[v.name for v in train],target=ref.name,updates=[],unit=unit)
    def evaluate(tag):
        pic=run(test)[0];img=test[-1]
        cv.imwrite(str(out/(tag+'.png')),np.uint8(np.clip(pic[:,:,:3][:,:,::-1]*255,0,255)))
        stats[tag]=dict(count=len(theta),coverage=float((pic[:,:,3]>.5).mean()),full_psnr=float(-10*np.log10(np.mean((pic[:,:,:3]-img)**2))))
        print(tag,stats[tag],flush=True)
    evaluate('before')
    rng=np.random.default_rng(31)
    m=np.zeros_like(theta);v=m.copy();score=np.zeros(len(theta))
    rate=np.r_[np.full(3,.055),np.full(9,.038),.016,.018,.018,.018]
    for step in range(1,a.steps+1):
        if (step-1)%len(train)==0:order=rng.permutation(len(train))
        _,grad,importance=run(frames[order[(step-1)%len(train)]])
        score+=importance
        m=.9*m+.1*grad;v=.999*v+.001*grad**2
        theta-=rate*(1-.75*step/a.steps)*(m/(1-.9**step))/(np.sqrt(v/(1-.999**step))+1e-8)
        theta[:,12]=theta[:,12].clip(.01,.985);theta[:,13:]=theta[:,13:].clip(0,1)
        if not a.fixed_count and step%32==0 and step<a.steps:
            keep=theta[:,12]>.045
            candidates=np.flatnonzero(keep&(score>np.percentile(score,85)))
            ix=candidates[np.argsort(-score[candidates])[:max(0,60000-keep.sum())]]
            B=unpack()[1][ix]
            axis=B[np.arange(len(ix)),:,np.linalg.norm(B,axis=1).argmax(1)]
            theta[ix,3:12]*=.8
            theta[ix,12]=1-np.sqrt(1-theta[ix,12])
            child=theta[ix].copy()
            theta[ix,:3]-=.42*axis;child[:,:3]+=.42*axis
            theta=np.vstack([theta[keep],child])
            m=np.vstack([m[keep],np.zeros_like(child)]);v=np.vstack([v[keep],np.zeros_like(child)])
            score=np.zeros(len(theta))
            stats['updates'].append([step,len(ix),int((~keep).sum())])
    evaluate('after')
    X,B,A=unpack()
    export(out/'scene.ply',X,B*unit,A)
    np.savez_compressed(out/'scene.npz',xyz=X,factor=B*unit,attrs=A)
    (out/'stats.json').write_text(json.dumps(stats,indent=2))
if __name__=='__main__':main()
