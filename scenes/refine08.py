"""Local quadratic refinement of v06 losses. Dispersion is not a confidence interval."""
import sys,json
from pathlib import Path
import numpy as np
from building import build
from lifecycle import windows

def minimum(grid,y):
    j=int(np.argmin(y))
    if j==0 or j==len(y)-1 or y[j]==0:return float(grid[j])
    a,b,c=y[j-1:j+2]
    if a+c<=2*b:return float(grid[j])
    return float(grid[j]+(grid[j+1]-grid[j])*(a-c)/(2*(a+c-2*b)))

def refine(result,p):
    grid=result['grid_mm']
    if not np.allclose(np.diff(grid),np.diff(grid)[0]):raise ValueError('grid')
    base=windows(p);rows={}
    for k,w in result['estimates_mm'].items():
        y=np.array(list(result['loss'][k].values()))
        v=minimum(grid,y.mean(axis=0))
        spread=float(np.std([minimum(grid,a) for a in y]))
        rows[k]=dict(mm=round(v,2),view_sd_mm=round(spread,2),edge=w in (grid[0],grid[-1]))
    draft=dict(p,window_widths={k:r['mm']/1000 for k,r in rows.items() if abs(r['mm']-base[k])>20})
    build(draft)
    return dict(rows=rows,draft=draft,unresolved=result['unresolved'])

if __name__=='__main__':
    src,out=map(Path,sys.argv[1:])
    read=lambda f:json.loads((src/f).read_text())
    p=read('baseline/scene.json')['parameters']
    r=read('corrected.json')
    result=refine(r,p)
    truth=windows(read('changed/scene.json')['parameters'])
    changed=[s for s,w in windows(p).items() if truth[s]!=w and s in result['rows']]
    for name,pred in [('grid',r['estimates_mm']),('continuous',{k:v['mm'] for k,v in result['rows'].items()})]:
        result[name+'_mae_mm']=float(np.mean([abs(pred[s]-truth[s]) for s in changed]))
        print(name,result[name+'_mae_mm'])
    (out/'refined.json').write_text(json.dumps(result,indent=2))
