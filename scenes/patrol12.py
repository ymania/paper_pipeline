"""Offline inspection planner. Synthetic map coordinates only; no robot commands."""
import sys,json
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from district08 import district,props,SITES

def geometry(layout):
    objects,_=district(layout);props(objects)
    boxes=[];targets=[];names=[];normals=[]
    for x,y,f,a,b in layout:boxes.append([[x,y,-.2],[x+3.6*a,y+3.6*b,3.2*f+.3]])
    for obj in objects:
        if obj['kind'] in ('car','tree','balcony'):
            boxes.extend([[l,h] for _,l,h in obj['boxes']])
        if obj['kind']!='window':continue
        n=np.array([[0,-1,0],[1,0,0],[0,1,0],[-1,0,0]])[int(obj['slot'].split('-S')[1][0])]
        targets.append(np.mean(obj['boxes'][0][1:],axis=0)+.12*n)
        names.append(obj['slot']);normals.append(n)
    return np.array(boxes),np.array(targets),np.array(normals),names

def graph(boxes):
    cells=np.array([(x,y) for x in range(-5,58) for y in range(-5,46)])
    free=np.ones(len(cells),bool)
    for lo,hi in boxes:
        if lo[2]<1.8:free &= ~np.all((cells>=lo[:2]-1)&(cells<=hi[:2]+1),axis=1)
    cells=cells[free];lookup={tuple(p):i for i,p in enumerate(cells)}
    edges=[(i,lookup[q]) for i,(x,y) in enumerate(cells) for q in ((x+1,y),(x,y+1)) if q in lookup]
    matrix=coo_matrix((np.ones(len(edges)),np.array(edges).T),shape=(len(cells),)*2).tocsr()
    return cells,matrix

def rays(eye,targets,normals,boxes):
    delta=targets-eye
    dist=np.linalg.norm(delta,axis=1)
    direction=delta/dist[:,None]
    visible=(dist>=4)&(dist<=32)&(direction[:,2]<.86)&((direction*normals).sum(1)<-.35)
    ids=np.flatnonzero(visible)
    # Segment / axis-aligned box slab intersection, including parallel rays.
    t=(boxes[None]-eye)/np.where(abs(delta[ids,None,None,:])<1e-10,1e-10,delta[ids,None,None,:])
    entry=np.maximum(0,t.min(2).max(2));exit=np.minimum(1,t.max(2).min(2))
    visible[ids]=~(entry<=exit).any(1)
    return visible,direction

def plan(layout,budget=200,stations=10):
    boxes,targets,normals,names=geometry(layout)
    cells,G=graph(boxes)
    ids=np.flatnonzero(((cells+5)%4==0).all(1))
    sites=cells[ids]
    D,prev=dijkstra(G,directed=False,indices=ids,return_predecessors=True)
    costs=D[:,ids]
    views=[rays(np.r_[p,1.2],targets,normals,boxes) for p in sites]
    vis=np.array([v[0] for v in views]);directions=np.array([v[1] for v in views])
    def simulate(active):
        route=[0];used=0;seen=np.zeros(len(names),bool);twice=seen.copy()
        pairs=np.zeros_like(vis)
        for i in range(stations):
            step=costs[route[-1]]
            ok=used+step+costs[:,0]<=budget
            ok[route]=False
            if not ok.any():break
            if active:
                gain=(vis&~seen).sum(1)+2*(pairs&~twice).sum(1)
                score=gain/(10+step)
            else:
                # Clockwise fixed perimeter targets, snapped to feasible stations.
                p=[(-5,11),(-5,31),(3,43),(23,43),(43,43),(55,31),(55,11),(47,-5),(27,-5),(11,-5)][i]
                score=-np.linalg.norm(sites-p,axis=1)
            j=int(np.argmax(np.where(ok,score,-np.inf)))
            twice|=pairs[j];seen|=vis[j]
            angle=(directions*directions[j]).sum(2)<np.cos(np.deg2rad(12))
            pairs|=vis&vis[j]&angle
            used+=step[j];route.append(j)
        route.append(0)
        path=[int(ids[0])]
        for a,b in zip(route,route[1:]):
            rev=[int(ids[b])]
            while rev[-1]!=ids[a]:rev.append(int(prev[a,rev[-1]]))
            path.extend(rev[-2::-1])
        if len(path)-1>budget:raise ValueError('budget')
        return dict(meters=len(path)-1,once=int(seen.sum()),dual=int(twice.sum()),
            pending=[k for k,v in zip(names,twice) if not v],path=cells[path].tolist(),
            stations=[dict(xy=sites[j].tolist(),visible=[names[k] for k in np.flatnonzero(vis[j])]) for j in route[1:-1]])
    return dict(total=len(names),budget=budget,fixed=simulate(False),active=simulate(True),boxes=boxes.tolist())

def panel(result,method):
    r=result[method]
    html=f"""<section><h3>{method} · {r['meters']} m · {r['dual']}/{result['total']}</h3>
    <svg viewBox="-7 -48 68 56" width="100%"><g transform="scale(1 -1)">"""
    for a,b in result['boxes']:
        if a[2]<1.8:
            html+=f'<rect x="{a[0]}" y="{a[1]}" width="{b[0]-a[0]}" height="{b[1]-a[1]}" fill="#bcc8d0"/>'
    points=' '.join(f'{x},{y}' for x,y in r['path'])
    html+=f'<polyline points="{points}" stroke="#006579" stroke-width=".35" fill="none"/></g>'
    for i,s in enumerate(r['stations'],1):
        x,y=s['xy']
        html+=f'<circle cx="{x}" cy="{-y}" r="1.2" fill="#ffc663"><title>{len(s["visible"])} targets</title></circle><text x="{x}" y="{-y+.5}" font-size="1.5" text-anchor="middle">{i}</text>'
    return html+'</svg></section>'

if __name__=='__main__':
    out=Path(sys.argv[1]);out.mkdir(exist_ok=False,parents=True)
    html="""<!doctype html><meta charset=utf-8><style>body{font:16px sans-serif;margin:3%;color:black}section{width:49%;display:inline-block}svg{background:#f3f6f8}</style>
    <h1>AutoBIM / 12 · 离线巡检</h1>左：固定周界　右：主动选站。数字是站序，标题为行程和双视角窗位数。起终点 (-5,-5)。模拟全景拍摄，非真机导航。"""
    for name,layout in SITES.items():
        result=plan(layout)
        (out/(name+'.json')).write_text(json.dumps(result,indent=1))
        html+='<h2>'+name+'</h2>'
        for method in ['fixed','active']:
            r=result[method];print(name,method,len(r['stations']),r['meters'],r['once'],r['dual'])
            html+=panel(result,method)
    (out/'index.html').write_text(html,encoding='utf8')
