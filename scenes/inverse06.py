"""Analysis by synthesis for the calibrated building.py camera rig."""
from pathlib import Path
import json,sys,itertools
import cv2
import numpy as np
from building import build,faces,render,generate,DEFAULT
from rgb_audit import strips,register
from lifecycle import windows,digest

GRID=list(range(1800,2101,50))

def bank(scene):
    for pose in scene['views']:
        rois={q['slot']:uv for q in scene['objects'] if q['kind']=='window'
              and (uv:=strips(q,pose,scene['K'])) is not None and uv.min()>=0
              and (uv<[799,639]).all()}
        templates=[]
        for width in GRID:
            items=build(dict(scene['parameters'],width=width/1000))
            rgb=render(list(faces(items)),np.array(pose['C']),np.array(pose['R']),800)[0]
            templates.append({s:sample(rgb,u) for s,u in rois.items()})
        yield pose['key'],rois,templates

def sample(im,u):
    return cv2.remap(im,u,None,cv2.INTER_LINEAR).astype('f4')

def normalize(a,b):
    # Fit baseline = gain * observation + offset, then trim changed pixels.
    x,y=[im[::5,::5].astype(float).reshape(-1) for im in [b,a]]
    X=np.column_stack([x,np.ones_like(x)])
    keep=np.ones(len(x),bool)
    for _ in range(3):
        if keep.sum()<len(x)/2 or np.std(x[keep])<5:raise ValueError('weak exposure fit')
        g,c=np.linalg.lstsq(X[keep],y[keep],rcond=None)[0]
        keep=np.abs(x*g+c-y)<10
    if not .5<g<2:raise ValueError('gain outside range')
    return np.clip(b.astype('f4')*g+c,0,255).round().astype('u1')

def infer(scene,base,after,cache,correct=True,limit=None):
    if scene['parameters'].get('window_widths'):raise ValueError('uniform baseline required')
    widths=windows(scene['parameters'])
    evidence={s:{} for s in widths}
    rejected=[]
    for key,rois,templates in cache[:limit]:
        a,b=[cv2.imread(str(d/(key+'.png'))) for d in (base,after)]
        if a is None or b is None or a.shape!=b.shape:raise ValueError(key)
        try:
            b,_=register(a,b)
            if correct:b=normalize(a,b)
        except ValueError:
            rejected.append(key);continue
        for s,u in rois.items():
            obs=sample(b[:,:,::-1],u)
            evidence[s][key]=[round(float(np.minimum(abs(obs-t[s]),60).mean()),4) for t in templates]
    proposals={}
    for s,v in evidence.items():
        if len(v)<2:continue
        loss=np.mean(list(v.values()),axis=0)
        j,k=np.argsort(loss)[:2]
        if loss[k]-loss[j]>.25 and loss[j]<12:
            proposals[s]=GRID[j]
    changes={s:w/1000 for s,w in proposals.items() if w!=widths[s]}
    draft=dict(scene['parameters'],window_widths=changes)
    build(draft)
    return dict(grid_mm=GRID,baseline=digest(scene),rejected=rejected,loss=evidence,
                estimates_mm=proposals,draft=draft,unresolved=sorted(set(widths)-set(proposals)))

def evaluate(result,actual,base):
    est=result['estimates_mm']
    changed={s for s in actual if actual[s]!=base[s]}
    found={s for s in est if est[s]!=base[s]}
    errors={s:est[s]-actual[s] for s in sorted(changed) if s in est}
    return dict(resolved=len(est),hits=len(found&changed),false=len(found-changed),
                missed=sorted(changed-found),errors_mm=errors,
                mae_mm=float(np.mean(np.abs(list(errors.values())))) if errors else None)

def plan(cache,n):
    if not 1<=n<=len(cache):raise ValueError('budget')
    slots=set().union(*(set(t[1]) for t in cache))
    def score(group):
        counts=[sum(s in t[1] for t in group) for s in slots]
        return sum(x>=2 for x in counts),sum(x>=1 for x in counts)
    return list(max(itertools.combinations(cache,n),key=score))

def experiment(out):
    out.mkdir(exist_ok=False,parents=True)
    base=out/'baseline';after=out/'changed';dim=out/'dim';dim.mkdir()
    edits={'L1-S0-B1':2.035,'L3-S0-B2':1.865,'L2-S1-B1':2.075,
           'L4-S2-B3':1.835,'L3-S3-B1':2.015,'L1-S2-B0':1.885}
    p=dict(DEFAULT,window_widths=edits)
    generate(base,DEFAULT,8);generate(after,p,8)
    scene=json.loads((base/'scene.json').read_text())
    rng=np.random.default_rng(606)
    for f in sorted(after.glob('view*.png')):
        im=cv2.imread(str(f))
        image=np.clip(im*.68+12+rng.normal(0,2,im.shape),0,255).astype('u1')
        if not cv2.imwrite(str(dim/f.name),image):raise IOError(f.name)
    cache=list(bank(scene))
    results={}
    for name,folder,correct,n in [('control',base,True,None),('clean',after,True,None),
          ('raw',dim,False,None),('corrected',dim,True,None),('sparse',dim,True,4),('planned',dim,True,4)]:
        selected=plan(cache,n) if name=='planned' else cache[:n]
        r=infer(scene,base,folder,selected,correct)
        r['views']=[t[0] for t in selected]
        if name=='corrected':
            generate(out/'draft',r['draft'],8)
        (out/(name+'.json')).write_text(json.dumps(r,indent=2))
        results[name]=evaluate(r,windows(DEFAULT if folder==base else p),windows(DEFAULT))
        print(name,results[name],flush=True)
    (out/'metrics.json').write_text(json.dumps(results,indent=2))

if __name__=='__main__':experiment(Path(sys.argv[1]))
