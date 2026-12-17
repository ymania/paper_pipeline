"""Project a symmetric two-row grid into its feasible footprint (metres)."""
from math import isfinite

def post_grid(count, target_span, target_offset, bottom, top, core_depth,
              diameter=.34, clearance=.01):
    if type(count) is not int or not 2 <= count <= 40:
        raise ValueError("column count")
    dims=(target_span,target_offset,*bottom,*top,core_depth,diameter)
    if (not all(isfinite(v) and v>0 for v in dims)
            or not isfinite(clearance) or clearance<0):
        raise ValueError("invalid footprint")
    # Both end discs must lie inside both centred rectangular footprints.
    edge=diameter/2+clearance
    max_span=min(bottom[0],top[0])-2*edge
    min_span=(count-1)*(diameter+clearance)
    max_offset=min(bottom[1],top[1])/2-edge
    min_offset=core_depth/2+edge
    if min_span>max_span or min_offset>max_offset:
        raise ValueError("no feasible post grid: check count, footprint and core")
    span=min(max_span,max(min_span,target_span))
    offset=min(max_offset,max(min_offset,target_offset))
    return [(span*(i/(count-1)-.5),side*offset)
            for i in range(count) for side in (-1,1)]

def spans(lines):
    """Emit centred, uniform two-row round post arrays; ignore radial sets."""
    from collections import defaultdict
    groups=defaultdict(list)
    round_posts=set()
    counts=defaultdict(int)
    for line in lines:
        _,scene,op,key,*a=line.split('\t')
        if op=='DEF':
            if float(a[3])==1 and a[4]=='1':
                round_posts.add((scene,key))
        else:
            counts[scene]+=1
            if (scene,key) in round_posts:
                groups[scene,key].append((*map(float,a[:3]),f'{scene}-{key}-{counts[scene]}'))
    for (scene,key),points in groups.items():
        xs=sorted({x for x,y,z,tag in points})
        ys=sorted({y for x,y,z,tag in points})
        if len(xs)<3 or len(ys)!=2 or len({p[2] for p in points})!=1:
            continue
        if len(points)!=2*len(xs) or len({p[:2] for p in points})!=len(points):
            continue
        width=xs[-1]-xs[0]
        if abs(sum(ys))>1e-6 or any(abs(x-width*(j/(len(xs)-1)-.5))>1e-6 for j,x in enumerate(xs)):
            continue
        for x,y,z,tag in points:
            yield '\t'.join(map(str,(scene,key,tag,width,2*xs.index(x)-len(xs)+1,2*(len(xs)-1))))
