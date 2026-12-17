"""Equal global exposure budget for both routes."""
from shots12 import geometry,SITES,Path,np,json,sys

def evaluate(groups,targets,budget):
    pool=[]
    for i,group in enumerate(groups):
        for j,g in enumerate(group):
            center=np.array(g['camera']['map_base'])[:3,3]+[0,0,1.2]
            delta={k:targets[k]-center for k in g['pixels']}
            pool.append((i,j,{k:d/np.linalg.norm(d) for k,d in delta.items()}))
    seen={};dual=set();order=[]
    def added(row):
        return {k for k,d in row[2].items() if k not in dual and any(d@e<np.cos(np.deg2rad(12)) for e in seen.get(k,[]))}
    for _ in range(min(len(pool),budget)):
        row=max(pool,key=lambda r:len(r[2].keys()-seen.keys())+2*len(added(r)))
        dual.update(added(row))
        for k,d in row[2].items():seen.setdefault(k,[]).append(d)
        order.append(row[:2]);pool.remove(row)
    return dict(station_shot_indices=sorted(order),once=len(seen),dual=len(dual),pending=sorted(targets.keys()-dual))

if __name__=='__main__':
    out=Path(sys.argv[1])
    for name,layout in SITES.items():
        _,x,_,ids=geometry(layout)
        data=json.loads((out/(name+'_shots.json')).read_text())
        results={m:evaluate(data[m],dict(zip(ids,x)),35) for m in data}
        for m,r in results.items():print(name,m,len(r['station_shot_indices']),r['once'],r['dual'])
        (out/(name+'_budget.json')).write_text(json.dumps(results,indent=1))
