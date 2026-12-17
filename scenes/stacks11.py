from pathlib import Path
import numpy as np,json,sys

def stacks(rows):
    used=set()
    for q in rows:
        if q['id'] in used:continue
        x,y,w,h=q['bbox_px']
        col=[]
        for a in rows:
            i,j,u,v=a['bbox_px']
            if a['host']==q['host'] and abs(i+u/2-x-w/2)<.35*w and .7<u/w<1.4 and .7<v/h<1.4:
                col.append((j+v/2,a['id']))
        if len(col)<4:continue
        col.sort();delta=np.diff([k for k,_ in col]);pitch=np.median(delta)
        if 75<pitch<150 and np.max(abs(delta-pitch))<.15*pitch:
            ids=[i for _,i in col]
            if set(ids)&used:continue
            used.update(ids)
            yield dict(host=q['host'],regions=ids,pitch_approx_m=float(pitch/32),gaps_px=delta.tolist())

if __name__=='__main__':
    root=Path(sys.argv[1])
    groups=list(stacks(json.loads((root/'regions.json').read_text())))
    (root/'stacks.json').write_text(json.dumps(groups,indent=2))
    print(len(groups),[q for q in groups if q['host']=='F03'])
