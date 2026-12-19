"""Compile once per candidate, plan from that graph, export only a feasible selection."""
import argparse,copy,hashlib,json,math
from pathlib import Path
import numpy as np
from .dsl import compile_graph,emit
from .world import World,State

DEFAULT=Path(__file__).resolve().parents[1]/'jobs/office.json'

def validate(j):
    if j['schema']!='studio.job/1':raise ValueError('job schema')
    for key in ('cells','diameters','widths'):
        a=j[key]
        if not a or not all(type(x) in (int,float) and math.isfinite(x) and x>0 for x in a):
            raise ValueError(key)
    for key in ('goal','start'):
        if key in j and (len(j[key])!=2 or not all(math.isfinite(v) for v in j[key])):
            raise ValueError(key)
    b=j['obstacle']
    if set(b) not in ({'ratio'},{'metres'}):raise ValueError('obstacle')
    v=next(iter(b.values()))
    if not math.isfinite(v) or v<0 or b.get('ratio',0)>1:raise ValueError('obstacle')
    if not any(x['op']=='Entry' and x['id']==j['door'] for x in j['design']['blocks']):
        raise ValueError('unknown entry')

def design(j,width):
    spec=copy.deepcopy(j['design'])
    next(b for b in spec['blocks'] if b['id']==j['door'])['width']=width
    return spec,compile_graph(spec)

def simulate(j,graph,cell,action):
    world=World(graph,j['door'],cell)
    width=world.d['width']
    b=j['obstacle']
    blocked=min(width,b['metres'] if 'metres' in b else width*b['ratio'])
    state=State(True,action if action in ('partial','full') else 'none')
    field=world.clearance(state,blocked)
    records=[]
    for diameter in j['diameters']:
        radius=diameter/2
        route=world.plan(field,radius,start=j.get('start'),goal=j['goal'])
        records.append(dict(diameter=diameter,points=[(world.origin+world.cell*np.array(p)).round(4).tolist() for p in route],
                            length=round(cell*(len(route)-1),3) if route else None,
                            margin=round(min(field[p] for p in route)-radius,4) if route else None))
    return dict(action=action,width=width,cell=cell,agents=records)

def experiment(folder,job=DEFAULT):
    j=json.loads(Path(job).read_text(encoding='utf-8-sig'))
    validate(j)
    initial=j['design'],compile_graph(j['design'])
    trials=[];winner=None;rejected={}
    for width in sorted(set(j['widths'])):
        try:spec,g=design(j,width)
        except ValueError as e:
            rejected[str(width)]=str(e)
            continue
        tests=[simulate(j,g,h,'partial') for h in j['cells']]
        trials.extend(tests)
        if all(a['points'] for t in tests for a in t['agents']):
            if winner is None:winner=width;selected=spec,g
        else:rejected[str(width)]='unreachable'
    out=Path(folder);out.mkdir(parents=True,exist_ok=False)
    def save(name,x):
        (out/name).write_text(json.dumps(x,indent=2,allow_nan=False),encoding='utf8')
    save('job.json',j)
    results={'initial':initial}
    events=[simulate(j,initial[1],j['cells'][0],s) for s in ('open','partial')]
    if winner is not None:
        results['selected']=selected
        events.extend(simulate(j,selected[1],j['cells'][0],s) for s in ('partial','full','clear'))
    for name,(spec,g) in results.items():
        save(name+'.json',spec)
        save(name+'.scene.json',g)
        (out/(name+'.tsv')).write_text('\n'.join(emit(g)))
    save('trace.json',dict(events=events,trials=trials,winner=winner,rejected=rejected))
    save('manifest.json',dict(schema='studio.run/1',units='m',frame='local XY, Z up',source='design',
        status='feasible' if winner is not None else 'no_solution',winner=winner,
        sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(out.iterdir())}))
    print(Path(job).stem,winner,len(trials))
    return winner

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--job',type=Path,default=DEFAULT)
    a=p.parse_args()
    experiment(a.folder,a.job)
