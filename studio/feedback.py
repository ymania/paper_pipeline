"""Closed-loop design experiment: compile, simulate, search and recompile."""
from pathlib import Path
import json, numpy as np
from .dsl import compile_graph,emit
from .world import World,State,step

def design(width):
    spec=json.loads(Path('revit/dsl/office36.json').read_text())
    next(b for b in spec['blocks'] if b['op']=='Entry')['width']=width
    for i,(a,b) in enumerate([([0,4],[12,4]),([18,9],[7,9])]):
        spec['blocks'].append(dict(op='Wall',id='Partition'+str(i),start=a,end=b,thickness=.16,levels='L'))
    return spec

def simulate(width,cell,action):
    graph=compile_graph(design(width))
    w=World(graph,'MainDoor',cell)
    state=step(State(),'open')
    if action!='open':state=step(state,action)
    field=w.clearance(state)
    records=[]
    for radius in [.18,.30]:
        route=w.plan(field,radius,goal=[9,14])
        records.append(dict(diameter=radius*2,points=[(w.origin+w.cell*np.array(p)).round(4).tolist() for p in route],
                            length=round(cell*(len(route)-1),3) if route else None,
                            margin=round(min(field[p] for p in route)-radius,4) if route else None))
    return dict(action=action,width=width,cell=cell,agents=records)

def experiment(folder):
    out=Path(folder);out.mkdir(parents=True,exist_ok=False)
    trials=[simulate(w/100,h,'partial') for w in range(120,151,5) for h in [.05,.025]]
    winner=next(w for w in sorted(set(t['width'] for t in trials))
                if all(a['points'] for t in trials if t['width']==w for a in t['agents']))
    events=[simulate(w,.05,s) for w,s in [(1.2,'open'),(1.2,'partial'),(winner,'partial'),(winner,'full'),(winner,'clear')]]
    for name,width in [('initial',1.2),('selected',winner)]:
        spec=design(width);graph=compile_graph(spec)
        (out/(name+'.json')).write_text(json.dumps(spec,indent=2))
        (out/(name+'.scene.json')).write_text(json.dumps(graph,indent=2))
        (out/(name+'.tsv')).write_text('\n'.join(emit(graph)))
    (out/'trace.json').write_text(json.dumps(dict(events=events,trials=trials,winner=winner)))
    print(winner,[(t['width'],t['cell'],t['agents'][1]['length']) for t in trials])
    print([[a['length'] for a in t['agents']] for t in events])

if __name__=='__main__':
    import sys
    experiment(sys.argv[1])
