"""Infer candidate vertical supports from nominal AB23 footprints (meters)."""
from collections import defaultdict
from math import hypot

def graph(rows):
    shapes={}
    items=[]
    for row in rows:
        _,scene,op,k,*a=row.split('\t')
        if op=='DEF':
            w,l,h,t,b=map(float,a)
            shapes[k]=(w/2,(l or w)/2,h,t,bool(b))
        else:
            x,y,z=map(float,a[:3])
            items.append((k,x,y,z))
    def touch(i,j):
        k,x,y,z=items[i]
        q,u,v,r=items[j]
        a,b,h,t,c=shapes[k]
        d,e,_,_,f=shapes[q]
        if abs(z+h-r)>1e-5 or not t:return False
        dx,dy=abs(x-u),abs(y-v)
        if c and f:return hypot(dx,dy)<a+d
        if c:return hypot(max(dx-d,0),max(dy-e,0))<a
        if f:return hypot(max(dx-a*t,0),max(dy-b*t,0))<d
        return dx<a*t+d and dy<b*t+e
    indices=range(len(items))
    parents={j:[i for i in indices if touch(i,j)] for j in indices}
    leader={k:k for k in shapes}
    def root(k):
        while leader[k]!=k:k=leader[k]
        return k
    active=set()
    for group in parents.values():
        keys=[items[i][0] for i in group if shapes[items[i][0]][3]==1]
        for k in keys:
            active.add(k)
            if abs(shapes[k][2]-shapes[keys[0]][2])>1e-6:raise ValueError('unequal supports')
            leader[root(k)]=root(keys[0])
    out=[]
    deps={}
    for j in sorted(indices,key=lambda i:items[i][3]):
        paths=set()
        for i in parents[j]:
            k=items[i][0]
            paths.add(deps[i]+((root(k),) if k in active else ()))
        if len(paths)>1:raise ValueError((items[j],paths,parents[j]))
        deps[j]=next(iter(paths),())
        k,x,y,z=items[j]
        tag=scene+'-'+k+'-'+str(j+1)
        if deps[j]:
            base=z-sum(shapes[q][2] for q in deps[j])
            out.append([scene,'Z',tag,round(base,8),*deps[j]])
    return [[scene,'H',k,shapes[k][2],root(k)] for k in sorted(active)]+out

def emit(lines):
    scenes=defaultdict(list)
    for line in lines:scenes[line.split('\t')[1]].append(line)
    return '\n'.join('\t'.join(map(str,r)) for rows in scenes.values() for r in graph(rows))
