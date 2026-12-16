"""Vertical surface extraction and real photo rectification. Units approximate."""
import sys,json,sqlite3,hashlib
from pathlib import Path
from collections import Counter
import numpy as np
import cv2
from scipy.spatial import cKDTree
from scipy.sparse.csgraph import connected_components

def planes(x):
    tree=cKDTree(x)
    a=x[tree.query(x,k=14)[1]]
    a-=a.mean(1,keepdims=True)
    w,v=np.linalg.eigh(a.transpose(0,2,1)@a)
    n=v[:,:,0]
    ix=np.flatnonzero((abs(n[:,2])<.15)&(w[:,0]<.06*w[:,1])&(w[:,1]>.08))
    z=x[ix];t=cKDTree(z)
    A=t.sparse_distance_matrix(t,3.2,output_type='coo_matrix')
    i,j=A.row,A.col
    A.data=((abs((n[ix[i]]*n[ix[j]]).sum(1))>.97)&(abs(((z[i]-z[j])*n[ix[i]]).sum(1))<.35)).astype(float)
    A.eliminate_zeros()
    _,labels=connected_components(A,directed=False)
    for k,num in Counter(labels).most_common():
        if num<55:break
        ids=ix[labels==k]
        for _ in range(3):
            q=x[ids];c=q.mean(0)
            normal=np.linalg.svd(q-c,full_matrices=False)[2][-1]
            ids=ids[abs((q-c)@normal)<.32]
            if len(ids)<50:break
        if len(ids)>=50 and abs(normal[2])<.15:yield ids,c,normal

def run(root,src,out):
    out.mkdir(exist_ok=False,parents=True)
    db=sqlite3.connect((root/'evidence10/index.sqlite').resolve().as_uri()+'?mode=ro',uri=True)
    m=json.loads(db.execute('select transform from frames').fetchone()[0])
    a=np.load(root/'audit/scene.npz')
    good=(a['track']>=4)&(a['error']<1)
    X=a['xyz'][good];ids=a['id'][good]
    results=[]
    for ix,c,n in planes(X):
        pts=ids[ix].tolist()
        query='select image,count(*) from observations where point in ('+','.join(map(str,pts))+') group by image order by 2 desc'
        cams=db.execute(query).fetchall()
        if len(cams)<3:continue
        v=np.array([0,0,1.])-n*n[2];v/=np.linalg.norm(v)
        u=np.cross(v,n)
        d=(X[ix]-c)@np.stack([u,v]).T
        lo,hi=np.percentile(d,[1,99],axis=0)
        if min(hi-lo)<3:continue
        key='F%02d'%len(results)
        W,H=np.ceil((hi-lo)*32).astype(int)
        yy,xx=np.indices((H,W))
        views=[]
        for im,count in cams[:4]:
            photo,cal=db.execute('select photo,calibration from cameras where id=?',(im,)).fetchone()
            p,r=map(json.loads,[photo,cal])
            if not views:
                center=(np.array(r['center'])-m['origin'])@m['rotation_row']*m['scale']
                if (center-c)@n<0:n=-n;u=-u;lo[0],hi[0]=-hi[0],-lo[0]
                origin=c+lo[0]*u+hi[1]*v
                xyz=origin+xx[...,None]*u/32-yy[...,None]*v/32
                raw=xyz@np.array(m['rotation_row']).T/m['scale']+m['origin']
            cam=raw@np.array(r['R']).T+r['t']
            uv=cam[:,:,:2]/cam[:,:,2:]
            f,cx,cy,k=r['params']
            uv=(uv*(1+k*(uv**2).sum(2,keepdims=True))*f+[cx,cy])*np.divide(p['original_size'],p['working_size'])-.5
            file=src/r['name']
            if hashlib.sha256(file.read_bytes()).hexdigest()!=p['original_sha256']:raise ValueError(file)
            img=cv2.remap(cv2.imread(str(file)),uv.astype('f4'),None,cv2.INTER_LINEAR)
            img[cam[:,:,2]<=0]=0
            name=f'{key}_{im}.jpg'
            if not cv2.imwrite(str(out/name),img):raise IOError(name)
            views.append(dict(file=name,photo=r['name'],support=count))
        results.append(dict(id=key,origin=origin.tolist(),right=u.tolist(),up=v.tolist(),size=[int(W),int(H)],points=pts,views=views))
        print(key,len(ix),W,H,flush=True)
        if len(results)==8:break
    (out/'planes.json').write_text(json.dumps(results,indent=1))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
