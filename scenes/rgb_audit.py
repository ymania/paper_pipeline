"""Paired, calibrated RGB audit. Only the baseline supplies geometry and cameras."""
from pathlib import Path
import json,sys,hashlib
import cv2
import numpy as np
from lifecycle import digest

def strips(obj,pose,K):
    _,lo,hi=obj['boxes'][0]
    center=np.mean([lo,hi],axis=0)
    axis=int(np.argmax(np.subtract(hi,lo)[:2]))
    side=int(obj['slot'].split('-')[1][1:])
    n=np.array([[0,-1,0],[1,0,0],[0,1,0],[-1,0,0]])[side]
    delta=np.array(pose['C'])-center
    if delta@n < .33*np.linalg.norm(delta):return
    center+=n*.07
    x,y=np.meshgrid(np.r_[np.linspace(-.18,.18,18)-obj['width']/2,
                            np.linspace(-.18,.18,18)+obj['width']/2],
                    np.linspace(-.35,.35,48)*obj['height'])
    xyz=np.broadcast_to(center,x.shape+(3,)).copy()
    xyz[:,:,axis]+=x
    xyz[:,:,2]+=y
    uv=(xyz-pose['C'])@np.array(pose['R']).T@np.array(K).T
    if uv[:,:,2].min()<=0:return
    return (uv[:,:,:2]/uv[:,:,2:3]-.5).astype('f4')

def register(a,b):
    x,y=[cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype('f4') for im in (a,b)]
    (dx,dy),quality=cv2.phaseCorrelate(x,y)
    if not np.isfinite([dx,dy,quality]).all() or quality<.55 or max(abs(dx),abs(dy))>8:
        raise ValueError('unreliable registration')
    dx,dy=round(dx),round(dy)
    return cv2.warpAffine(b,np.float32([[1,0,-dx],[0,1,-dy]]),x.shape[::-1]),[dx,dy,quality]

def audit(base,after,align=True):
    scene=json.loads((base/'scene.json').read_text())
    wins={q['slot']:q for q in scene['objects'] if q['kind']=='window'}
    scores={s:{} for s in wins}
    hashes={};registration={}
    for pose in scene['views']:
        key=pose['key']
        if key in hashes:raise ValueError('duplicate view')
        a,b=[cv2.imread(str(d/(key+'.png'))) for d in (base,after)]
        if a is None or b is None or a.shape!=b.shape:raise ValueError(key)
        hashes[key]=[hashlib.sha256(im.tobytes()).hexdigest() for im in (a,b)]
        if align:b,registration[key]=register(a,b)
        change=cv2.absdiff(a,b).max(axis=2)
        for s,q in wins.items():
            uv=strips(q,pose,scene['K'])
            if uv is None or uv.min()<0 or np.any(uv>=[a.shape[1]-1,a.shape[0]-1]):continue
            patch=cv2.remap(change,uv,None,cv2.INTER_LINEAR)
            scores[s][key]=[round(float((part>35).mean()),4) for part in np.hsplit(patch,2)]
    rows=[]
    for s,v in scores.items():
        votes=sum(min(pair)>=.05 for pair in v.values())
        state='review' if votes>=2 else 'insufficient' if len(v)<2 else 'single' if votes else 'quiet'
        rows.append(dict(slot=s,state=state,votes=votes,views=v))
    return dict(baseline=digest(scene),rgb=hashes,registration=registration,rows=rows)

def evaluate(rows,truth):
    found={r['slot'] for r in rows if r['state']=='review'}
    return dict(hits=sorted(found&truth),misses=sorted(truth-found),false_alarms=sorted(found-truth),
                undercovered=sum(len(r['views'])<2 for r in rows))

if __name__=='__main__':
    root=Path(sys.argv[1])
    result=audit(root/'baseline',root/'revised')
    (root/'rgb_audit.json').write_text(json.dumps(result,indent=2))
    truth={e['slot'] for e in json.loads((root/'decision.json').read_text())['events']}
    stats=evaluate(result['rows'],truth)
    (root/'rgb_metrics.json').write_text(json.dumps(stats,indent=2))
    print(stats)
    print([(r['slot'],r['votes'],len(r['views'])) for r in result['rows'] if r['votes']])
