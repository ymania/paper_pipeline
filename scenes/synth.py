"""Procedural facade benchmark. Camera coordinates right, down, forward; world Y down, Z inward."""
import numpy as np,json,cv2,csv,sys
from pathlib import Path
W,H,F=640,420,530.
def scene(seed):
    rng=np.random.default_rng(seed)
    return dict(seed=seed,rows=int(rng.integers(2,5)),cols=int(rng.integers(4,7)),bay=3.4,rise=3.15,
                width=float(rng.uniform(1.45,2.3)),height=float(rng.uniform(1.25,1.95)))
def generate(p,view,mode):
    w,h=p['bay']*p['cols'],p['rise']*p['rows']
    C=np.array([view*.48*w,view*.11*h,-1.13*w])
    z=-C/np.linalg.norm(C);x=np.cross([0,1,0],z);x/=np.linalg.norm(x)
    R=np.stack([x,np.cross(z,x),z])
    v,u=np.mgrid[:H,:W]
    ray=np.stack([(u+.5-W/2)/F,(v+.5-H/2)/F,np.ones_like(u)],-1)@R
    depth=np.zeros((H,W),np.float32);inst=np.zeros((H,W),np.uint16)
    def intersect(d):
        t=(d-C[2])/ray[:,:,2]
        return t,C[0]+t*ray[:,:,0],C[1]+t*ray[:,:,1]
    t,X,Y=intersect(0);wall=(abs(X)<w/2)&(abs(Y)<h/2)
    depth[wall]=t[wall];inst[wall]=1
    # A recessed pane behind a cut-out, with four reveal surfaces.
    col=np.floor((X+w/2)/p['bay']);row=np.floor((Y+h/2)/p['rise'])
    dx=X+w/2-(col+.5)*p['bay'];dy=Y+h/2-(row+.5)*p['rise']
    opening=wall&(abs(dx)<p['width']/2)&(abs(dy)<p['height']/2)
    t2,X2,Y2=intersect(.16)
    def hit(q,d,r):
        return (np.where(r>=0,d/2,-d/2)-q)/np.where(abs(r)<1e-10,1e-10,r)
    sx=hit(dx,p['width'],ray[:,:,0]);sy=hit(dy,p['height'],ray[:,:,1])
    stop=np.minimum(sx,sy);glass=opening&(stop>=t2-t)
    depth[opening]=(t+stop)[opening];depth[glass]=t2[glass]
    inst[glass]=(10+row*p['cols']+col)[glass].astype('u2')
    normal=np.zeros((H,W,3),np.int8);normal[wall,2]=-1
    for axis,mask in enumerate([sx<sy,sx>=sy]):
        m=opening&~glass&mask;normal[m]=0;normal[m,axis]=-np.sign(ray[m,axis])
    if mode=='screen':
        t3,X3,Y3=intersect(-2)
        m=(abs(X3)<w*.095)&(abs(Y3)<h*.58);depth[m]=t3[m];inst[m]=2;normal[m]=[0,0,-1]
    sem=np.where(inst>=10,3,inst).astype('u1')
    rgb=np.array([[230,229,221],[211,186,143],[88,122,72],[42,113,174]])[sem]
    light=(.40+.22*(X>0)) if mode=='shadow' else 1.
    rgb=(rgb*np.broadcast_to(light,(H,W))[:,:,None]).astype('u1')
    return rgb,depth,sem,inst,normal,dict(C=C.tolist(),R=R.tolist(),f=F,cx=W/2,cy=H/2)
def recover(rgb,depth,cam):
    # No instance masks, wall coordinates or dimensions from the generator.
    red,green,blue=rgb.astype(float).transpose(2,0,1)
    m=(blue-red>60)&(blue>green)&(depth>0)
    n,lab,stats,_=cv2.connectedComponentsWithStats(m.astype('u1'))
    sizes=[]
    for k in range(1,n):
        if stats[k,4]<100:continue
        v,u=np.where(lab==k);r=np.c_[(u+.5-cam['cx'])/cam['f'],(v+.5-cam['cy'])/cam['f'],np.ones(len(v))]
        P=(depth[v,u,None]*r)@np.array(cam['R'])+cam['C']
        sizes.append(np.ptp(P,axis=0)[:2])
    return sizes
def run(out):
    out.mkdir(exist_ok=False,parents=True);summary=[];frames=[]
    for seed in range(6):
        p=scene(seed);count=p['rows']*p['cols']
        for j,view in enumerate([-.8,-.4,0,.4,.8]):
            for mode in ['clear','shadow','screen']:
                rgb,d,s,i,n,c=generate(p,view,mode)
                assert np.array_equal(d>0,s>0) and np.all((n*n).sum(2)==(s>0))
                assert (i>=10).sum()==(s==3).sum()
                stem=f'{seed}-{j}-{mode}'
                assert cv2.imwrite(str(out/(stem+'.png')),rgb[:,:,::-1])
                np.savez_compressed(out/(stem+'.npz'),depth=d,semantic=s,instance=i,normal=n)
                frames.append(dict(id=stem,program=p,camera=c,variant=mode))
                sizes=recover(rgb,d,c)
                est=np.median(sizes,0) if sizes else [np.nan]*2
                summary.append([seed,j,mode,count,len(sizes),*est,abs(est[0]-p['width']),abs(est[1]-p['height'])])
    (out/'frames.json').write_text(json.dumps(frames,indent=1))
    with open(out/'scores.csv','w',newline='') as f:
        q=csv.writer(f);q.writerow('seed view mode actual components width height abs_w abs_h'.split());q.writerows(summary)
    for name in ['clear','shadow','screen']:
        a=np.array([r[3:] for r in summary if r[2]==name])
        print(name,len(a),'count exact',sum(a[:,0]==a[:,1]),'finite',sum(np.isfinite(a[:,2])),'MAE',np.nanmean(a[:,-2:],0))
if __name__=='__main__':run(Path(sys.argv[1]))
