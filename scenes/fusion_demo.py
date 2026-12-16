from pathlib import Path
import numpy as np,cv2,json,csv,sys
from synth import recover
def fuse(boxes):
    groups=[]
    for j,b in boxes:
        # associate by centre in known world coordinates, never by instance ID
        for g in groups:
            if j not in g and np.linalg.norm(np.median(list(g.values()),0)[:2]-b[:2])<.65:
                g[j]=b;break
        else:groups.append({j:b})
    return np.array([np.median(list(g.values()),0) for g in groups if len(g)>=2])
def detect(rgb,d,c):
    a=rgb.astype(float)
    mask=((a[:,:,2]-a[:,:,0])/(a.sum(2)+1)>.22)&(d>0)
    N,L,stats,_=cv2.connectedComponentsWithStats(mask.astype('u1'))
    results=[]
    for i in range(1,N):
        if stats[i,4]<100:continue
        v,u=np.where(L==i)
        r=np.c_[(u+.5-c['cx'])/c['f'],(v+.5-c['cy'])/c['f'],np.ones(len(v))]
        pos=((r*d[v,u,None])@np.array(c['R'])+c['C'])[:,:2]
        results.append(np.r_[(pos.min(0)+pos.max(0))/2,np.ptp(pos,axis=0)])
    return results
out=Path(sys.argv[1]);frames=json.loads((out/'frames.json').read_text())
records=[];programs=[]
for mode in ['clear','shadow','screen']:
 for seed in range(6):
    group=[t for t in frames if t['id'].startswith(str(seed)+'-') and t['variant']==mode]
    boxes=[];counts=[]
    for t in group:
        d=np.load(out/(t['id']+'.npz'))['depth']
        rgb=cv2.imread(str(out/(t['id']+'.png')))[:,:,::-1]
        a=detect(rgb,d,t['camera']);counts.append(len(a));boxes.extend((t['id'],b) for b in a)
    B=fuse(boxes)
    if not len(B):raise ValueError('no repeated detections')
    size=np.median(B[:,2:],0)
    programs.append(dict(scene=seed,mode=mode,unit='m',width=size[0],height=size[1],centers_xy=B[:,:2].tolist(),views=[t['id'] for t in group]))
    p=group[0]['program'];count=p['rows']*p['cols']
    records.append([mode,seed,count,sum(n==count for n in counts),len(B),abs(size[0]-p['width']),abs(size[1]-p['height'])])
 a=np.array([r[2:] for r in records if r[0]==mode])
 print(mode,'frames',a[:,1].sum(),'scenes',(a[:,0]==a[:,2]).sum(),'MAE',a[:,-2:].mean(0))
(out/'recovered.json').write_text(json.dumps(programs,indent=2))
with open(out/'fusion.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow('mode seed actual exact_frames fused abs_w abs_h'.split());w.writerows(records)
