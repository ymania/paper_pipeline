"""Select off-axis views from unresolved slots, then simulate new RGB measurements."""
import sys,json,itertools
from pathlib import Path
import numpy as np
import cv2
from building import build,render,faces,generate
from inverse06 import bank,sample,normalize,windows
from rgb_audit import strips,register
from fusion09 import semantic,robust,solve,score

def candidates(scene,need):
    p=scene['parameters']
    center=np.array([p['cols']*p['bay'],p['side']*p['bay'],p['floors']*p['rise']])/2
    for i in range(16):
        a=i*np.pi/8+.17
        c=center+np.array([44*np.sin(a),-44*np.cos(a),9])
        z=center-c;z/=np.linalg.norm(z)
        x=np.cross(z,[0,0,1]);x/=np.linalg.norm(x)
        pose=dict(key=f'extra{i:02}',C=c.tolist(),R=np.stack([x,np.cross(z,x),z]).tolist())
        slots=set()
        for q in scene['objects']:
            if q.get('slot') not in need:continue
            uv=strips(q,pose,scene['K'])
            if uv is None or uv.min()<0 or (uv>=[799,639]).any():continue
            if uv[:,:,0].max()<330 or uv[:,:,0].min()>400:slots.add(q['slot'])
        yield pose,slots

def choose(pool,need,n=4):
    def value(group):
        counts=[sum(k in s for _,s in group) for k in need]
        return sum(min(2,x) for x in counts),sum(x>=2 for x in counts)
    return max(itertools.combinations(pool,n),key=value)

def run(src,prior,weights,out):
    out.mkdir(parents=True,exist_ok=False)
    scene=json.loads((src/'baseline/scene.json').read_text())
    p=scene['parameters']
    loss=json.loads((prior/'loss.json').read_text())['blocked']['robust']
    initial=solve(loss,p)
    need=set(initial['unresolved'])
    pool=list(candidates(scene,need))
    selected=choose(pool,need)
    groups={'uniform':pool[::4],'active':selected}
    plan={k:[a for a,b in g] for k,g in groups.items()}
    (out/'plan.json').write_text(json.dumps(plan,indent=2))
    # Only the simulator and final scorer receive changed geometry.
    truth=json.loads((src/'changed/scene.json').read_text())['parameters']
    geom=[list(faces(build(q))) for q in [p,truth]]
    net=cv2.ml.ANN_MLP_load(str(weights))
    results={}
    for name,poses in plan.items():
        evidence={s:{k:v for k,v in d.items() if min(v)<12} for s,d in loss.items()}
        for pose in poses:
            key=pose['key']
            a,b=[render(g,np.array(pose['C']),np.array(pose['R']),800)[0][:,:,::-1].copy() for g in geom]
            noise=np.random.default_rng(int(key[-2:])+109).normal(0,2,b.shape)
            b=np.clip(b*.68+12+noise,0,255).astype('u1')
            b[170:490,335:395]=[50,95,60]
            if not cv2.imwrite(str(out/(key+'.png')),b):raise IOError(key)
            try:rgb=normalize(a,register(a,b)[0])[:,:,::-1]
            except ValueError:continue
            _,rois,templates=next(bank(dict(scene,views=[pose])))
            for s,u in rois.items():
                if s not in need:continue
                obs=sample(rgb,u);t=np.stack([q[s] for q in templates])
                cost=robust(t,obs,abs(semantic(net,t)-semantic(net,obs)))
                if cost is not None and cost.min()<12:evidence[s][key]=cost.tolist()
        for s in set(loss)-need:evidence[s]=loss[s]
        result=solve(evidence,p)
        (out/(name+'.json')).write_text(json.dumps(result,indent=2))
        results[name]=score(result,windows(p),windows(truth))
        print(name,results[name],flush=True)
    generate(out/'draft',result['draft'],8)
    (out/'metrics.json').write_text(json.dumps(results,indent=2))

if __name__=='__main__':run(*map(Path,sys.argv[1:]))
