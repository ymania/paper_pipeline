"""Lift globally aligned instance masks (0 unknown) and fit robust oriented extents."""
import argparse,json
from pathlib import Path
import cv2 as cv
import numpy as np

def visible(uv,z,mask,tolerance):
    h,w=mask.shape
    x,y=np.rint(np.nan_to_num(uv,nan=-1)).astype(int).T
    i=np.flatnonzero((z>0)&(x>=0)&(x<w)&(y>=0)&(y<h))
    pix=y[i]*w+x[i]
    depth=np.full(h*w,np.inf)
    np.minimum.at(depth,pix,z[i])
    labels=np.zeros(len(z),int)
    ok=z[i]<=depth[pix]+tolerance
    labels[i[ok]]=mask.ravel()[pix[ok]]
    return labels

def infer(x,votes,classes):
    labels=np.zeros(len(x),int);best=labels.copy()
    for key in np.unique(votes):
        if not key:continue
        count=(votes==key).sum(0)
        good=(count>=2)&(2*count>(votes!=0).sum(0))
        labels[good]=key
    parts=[]
    for key in np.unique(labels):
        if not key:continue
        points=x[labels==key]
        if len(points)<12:continue
        center=np.median(points,axis=0)
        _,_,axes=np.linalg.svd(points-center,full_matrices=False)
        lo,hi=np.percentile((points-center)@axes.T,[5,95],axis=0)
        parts.append(dict(id=int(key),category=classes[str(key)],count=len(points),
                     center=(center+(lo+hi)@axes/2).tolist(),axes=axes.tolist(),
                     extent_scene_units=(hi-lo).tolist()))
    return labels,parts

def main():
    import pycolmap as pc
    p=argparse.ArgumentParser()
    for name in ['scene','sparse','masks','out']:p.add_argument(name,type=Path)
    a=p.parse_args()
    r=pc.Reconstruction(str(a.sparse))
    d=np.load(a.scene);x=d['xyz']
    classes=json.loads((a.masks/'classes.json').read_text())
    votes=[]
    for v in r.images.values():
        f=a.masks/(Path(v.name).stem+'.png')
        if not f.exists():continue
        m=cv.imread(str(f),cv.IMREAD_UNCHANGED)
        if m is None or m.ndim!=2:raise ValueError(f)
        t=v.cam_from_world();q=x@t.rotation.matrix().T+t.translation
        uv=v.camera.img_from_cam(q)*[m.shape[1]/v.camera.width,m.shape[0]/v.camera.height]
        votes.append(visible(uv,q[:,2],m,np.linalg.norm(d['factor'],axis=(1,2)).mean()))
    if len(votes)<2:raise ValueError('need two registered instance masks')
    labels,parts=infer(x,np.stack(votes),classes)
    a.out.mkdir(exist_ok=False,parents=True)
    np.save(a.out/'labels.npy',labels)
    (a.out/'parts.json').write_text(json.dumps(parts,indent=2))
if __name__=='__main__':main()
