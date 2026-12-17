"""Offline change monitoring and constrained sourcing for the synthetic envelope."""
import json,sys,hashlib,itertools,copy
from pathlib import Path
from collections import Counter,defaultdict
from building import DEFAULT,build,generate
from scipy.optimize import milp,Bounds,LinearConstraint
import numpy as np

def digest(v):
    return hashlib.sha256(json.dumps(v,sort_keys=True,allow_nan=False).encode()).hexdigest()

def windows(p):
    return {x['slot']:round(1000*x['width']) for x in build(p) if x['kind']=='window'}

def demo():
    # Synthetic readings in mm. Epoch 1 alone must not change the approved scene.
    obs=[]
    for k,w in zip(['L1-S0-B1','L2-S0-B1','L3-S0-B1','L4-S0-B1','L5-S0-B1'],[2050,2050,2050,1950,1950]):
        for epoch in (0,1,2):
            for instrument in ('laser','stereo'):
                v=(1950 if epoch==0 else w)+(2 if instrument=='laser' else -2)
                if k.startswith('L4') and epoch==1:v+=120
                if k.startswith('L5') and epoch and instrument=='stereo':v+=90
                obs.append(dict(slot=k,epoch=epoch,instrument=instrument,mm=v))
    # Each offer covers a full kit. Narrow kits require a separately priced adapter.
    prices=[]
    for vendor,fee,days,caps,units in [('A',500,8,[65,3],[900,1350]),('B',800,11,[85,3],[970,1250]),('C',300,25,[90,3],[730,920])]:
        for width,cap,cost in zip([1950,2050],caps,units):
            prices.append(dict(vendor=vendor,fee=fee,days=days,capacity=cap,kit=width,cost=cost))
    return dict(synthetic=True,parameters=DEFAULT,readings=obs,
                approved={r['slot']:digest(r) for r in monitor(DEFAULT,obs) if r['slot'] in ('L1-S0-B1','L2-S0-B1','L3-S0-B1')},deadline=14,quotes=prices)

def monitor(p,readings):
    baseline=windows(p);table=defaultdict(dict)
    for r in readings:
        k=r['slot'];pair=(r['epoch'],r['instrument'])
        if k not in baseline or pair in table[k] or not np.isfinite(r['mm']):raise ValueError('Unknown, duplicate or invalid reading')
        table[k][pair]=r['mm']
    for k,read in sorted(table.items()):
        result={'slot':k,'before':baseline[k]}
        if not all((e,s) in read for e in range(3) for s in ('laser','stereo')):
            yield dict(result,state='missing');continue
        pairs=np.array([[read[e,s] for s in ('laser','stereo')] for e in range(3)])
        v=pairs.mean(1);d=v-baseline[k]
        if np.max(np.ptp(pairs,axis=1))>10 or abs(d[0])>10:state='conflict'
        elif max(abs(d[1:]))<=20:state='stable'
        elif abs(v[1]-v[2])>10 or min(abs(d[1:]))<=20:state='transient'
        else:state='candidate'
        yield dict(result,state=state,after=round(v[1:].mean()),evidence=digest(sorted(read.items())))

def source(p,quotes,deadline,adapter=True):
    # x[offer,opening] integer units + y[vendor] binary mobilisation.
    demand=Counter(windows(p).values())
    offers=[q for q in quotes if q['days']<=deadline]
    fees={q['vendor']:q['fee'] for q in offers}
    opts=[(i,w,0 if w==q['kit'] else 115) for i,q in enumerate(offers) for w in demand
          if w==q['kit'] or (adapter and w==2050 and q['kit']==1950)]
    if not opts:return None
    vendors=sorted(fees);n=len(opts)+len(vendors)
    cost=[offers[i]['cost']+a for i,w,a in opts]+[fees[v] for v in vendors]
    constraints=[]
    for w,d in demand.items():
        constraints.append(LinearConstraint([int(u==w) for i,u,a in opts]+[0]*len(vendors),d,d))
    for i,q in enumerate(offers):
        row=[int(j==i) for j,w,a in opts]+[-q['capacity']*int(v==q['vendor']) for v in vendors]
        constraints.append(LinearConstraint(row,-np.inf,0))
    res=milp(cost,integrality=np.ones(n),bounds=Bounds(0,[sum(demand.values())]*len(opts)+[1]*len(vendors)),constraints=constraints)
    if res.status==2:return None
    if not res.success:raise RuntimeError(res.message)
    x=np.rint(res.x).astype(int)
    lines=[dict(vendor=offers[i]['vendor'],opening=w,kit=offers[i]['kit'],adapter=a,qty=int(x[j])) for j,(i,w,a) in enumerate(opts) if x[j]]
    assert all(sum(l['qty'] for l in lines if l['opening']==w)==d for w,d in demand.items())
    return dict(total=int(x@cost),lines=lines,deadline=deadline)

def replay(base,events):
    p=copy.deepcopy(base);prev=digest(base)
    for e in events:
        body={k:v for k,v in e.items() if k!='hash'}
        if body['prev']!=prev or digest(body)!=e['hash']:raise ValueError('Broken chain')
        if windows(p)[e['slot']]!=e['before']:raise ValueError('Stale revision')
        p.setdefault('window_widths',{})[e['slot']]=e['after']/1000
        prev=e['hash']
    build(p)
    return p

def run(cfg):
    base=cfg['parameters'];signals=list(monitor(base,cfg['readings']))
    events=[];prev=digest(base)
    for r in signals:
        if r['state']=='candidate' and cfg['approved'].get(r['slot'])==digest(r):
            body=dict(r,prev=prev,action='approved_width_mm')
            prev=digest(body);events.append(dict(body,hash=prev))
    p=replay(base,events)
    a,b=build(base),build(p)
    diff=[dict(id=y['id'],kind=y['kind'],slot=y.get('slot'),before=digest(x),after=digest(y)) for x,y in zip(a,b) if x!=y]
    def volume(items):
        return sum(np.prod(np.subtract(hi,lo)) for q in items if q['kind']=='wall' for _,lo,hi in q['boxes'])
    q=cfg['quotes'];deadline=cfg['deadline']
    return dict(synthetic=cfg['synthetic'],input_hash=digest(cfg),signals=signals,events=events,parameters=p,diff=diff,
        changed_wall_m3=round(volume(b)-volume(a),6),demand=dict(Counter(windows(p).values())),
        exact=source(p,q,deadline,False),options=source(p,q,deadline),late_allowed=source(p,q,30))
if __name__=='__main__':
    out=Path(sys.argv[1]);out.mkdir(exist_ok=False,parents=True)
    cfg=json.loads(Path(sys.argv[2]).read_text(encoding='utf-8-sig')) if len(sys.argv)>2 else demo()
    result=run(cfg)
    for name,v in [('inputs',cfg),('decision',result)]:
        (out/(name+'.json')).write_text(json.dumps(v,indent=2))
    generate(out/'baseline',cfg['parameters'],8)
    generate(out/'revised',result['parameters'],8)
    from report04 import report
    report(out,result)
    print(result['changed_wall_m3'],result['demand'],result['exact'],result['options'],result['late_allowed'])
