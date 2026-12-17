"""RGB-only semantic and photometric losses for paired facade strips."""
import json,sys
from pathlib import Path
import cv2
import numpy as np
from inverse06 import bank,GRID,normalize,sample,windows
from rgb_audit import register
from refine08 import refine
from building import generate

def semantic(net,rgb):
    x=np.ascontiguousarray(rgb[...,::-1].reshape(-1,3)/127.5-1,dtype='f4')
    return (net.predict(x)[1].reshape(rgb.shape[:-1])>0).astype('f4')

def robust(t,obs,disagreement):
    residual=abs(t-obs).mean(axis=3)
    keep=residual.min(axis=0)<30
    if min(part.mean() for part in np.hsplit(keep,2))<.35:return None
    cost=.75*np.minimum(abs(t-obs),60).mean(axis=3)+15*disagreement
    return cost[:,keep].mean(axis=1)

def solve(loss,p):
    est={}
    for slot,views in loss.items():
        if len(views)<2:continue
        y=np.mean(list(views.values()),axis=0)
        i,j=np.argsort(y)[:2]
        if y[i]<12 and y[j]-y[i]>.25:est[slot]=GRID[i]
    unresolved=sorted(set(windows(p))-set(est))
    return refine(dict(grid_mm=GRID,loss=loss,estimates_mm=est,unresolved=unresolved),p)

def run(src,weights,out):
    out.mkdir(parents=True,exist_ok=False)
    net=cv2.ml.ANN_MLP_load(str(weights))
    if net.getVarCount()!=3:raise ValueError('RGB model required')
    scene=json.loads((src/'baseline/scene.json').read_text())
    p=scene['parameters']
    modes=['rgb','mask','fusion','robust']
    loss={tag:{m:{s:{} for s in windows(p)} for m in modes} for tag in ['dim','blocked']}
    rejected={tag:[] for tag in loss}
    for key,rois,templates in bank(scene):
        a,b=[cv2.imread(str(src/d/(key+'.png'))) for d in ['baseline','dim']]
        blocked=b.copy()
        blocked[170:490,335:395]=[50,95,60]
        for tag,frame in [('dim',b),('blocked',blocked)]:
            try:
                aligned,_=register(a,frame)
                rgb=normalize(a,aligned)[:,:,::-1]
            except ValueError:
                rejected[tag].append(key);continue
            for s,u in rois.items():
                obs=sample(rgb,u)
                t=np.stack([q[s] for q in templates])
                color=np.minimum(abs(t-obs),60).mean(axis=(1,2,3))
                disagreement=abs(semantic(net,t)-semantic(net,obs))
                mask=60*disagreement.mean(axis=(1,2))
                for m,v in zip(modes,[color,mask,.75*color+.25*mask,robust(t,obs,disagreement)]):
                    if v is None:continue
                    loss[tag][m][s][key]=np.round(v.astype(float),4).tolist()
    results={tag:{m:solve(v,p) for m,v in methods.items()} for tag,methods in loss.items()}
    for name,data in [('loss',loss),('predictions',results),('rejected',rejected)]:
        (out/(name+'.json')).write_text(json.dumps(data,indent=1))
    generate(out/'draft',results['dim']['fusion']['draft'],8)
    truth=windows(json.loads((src/'changed/scene.json').read_text())['parameters'])
    metrics={tag:{m:score(v,windows(p),truth) for m,v in methods.items()} for tag,methods in results.items()}
    (out/'metrics.json').write_text(json.dumps(metrics,indent=2))
    print(metrics)

def score(r,base,truth):
    changed={k for k in base if base[k]!=truth[k]}
    detected=set(r['draft']['window_widths'])
    errors=[abs(r['rows'][k]['mm']-truth[k]) for k in sorted(changed) if k in r['rows']]
    return dict(resolved=len(r['rows']),hits=len(changed&detected),false=len(detected-changed),
                missed=sorted(changed-detected),n=len(errors),mae=round(float(np.mean(errors)),3) if errors else None)

if __name__=='__main__':run(*map(Path,sys.argv[1:]))
