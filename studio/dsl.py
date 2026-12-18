"""Declarative building blocks, SI input. No eval or case-specific dispatch."""
import math,re,json
from pathlib import Path

REGISTRY={}
def block(name):
    def register(fn):
        if name in REGISTRY:raise ValueError(name)
        REGISTRY[name]=fn
        return fn
    return register

def require(ok,msg):
    if not ok:raise ValueError(msg)

def positive(*values):
    require(all(type(v) in (float,int) and math.isfinite(v) and 0<v<500 for v in values),'dimensions')

def count(n):
    require(type(n)==int and 1<=n<=100,'count')
    return range(n)

@block('Levels')
def levels(nodes,id,count_levels,interval):
    positive(interval)
    for i in count(count_levels):
        nodes[f'{id}_{i}']=dict(kind='Level',z=i*interval,height=interval)

@block('Wall')
def wall(nodes,id,start,end,thickness,levels):
    positive(thickness)
    require(all(len(p)==2 and all(type(x) in (float,int) and abs(x)<1000 for x in p) for p in (start,end)),'endpoint')
    length=math.dist(start,end)
    require(length>thickness,'wall length')
    selected=[(k,v) for k,v in nodes.items() if v['kind']=='Level' and k.rsplit('_',1)[0]==levels]
    require(selected,'missing levels')
    for i,(key,level) in enumerate(selected):
        nodes[f'{id}_{i}']=dict(kind='Wall',level=key,start=start,end=end,thickness=thickness,length=length,height=level['height'])

@block('WindowArray')
def windows(nodes,id,host,columns,width,height,sill):
    positive(width,height,sill)
    selected=[(k,v) for k,v in nodes.items() if v['kind']=='Wall' and k.rsplit('_',1)[0]==host]
    require(selected,'missing wall')
    indices=count(columns)
    for i,(key,w) in enumerate(selected):
        pitch=w['length']/columns
        require(width+.1<pitch and sill+height+.1<w['height'],'window clearance')
        require(not any(o.get('host')==key for o in nodes.values()),'duplicate array')
        for j in indices:
            nodes[f'{id}_{i}_{j}']=dict(kind='Window',host=key,type=id,width=width,height=height,sill=sill,
                xy=[a+(b-a)*(j+.5)/columns for a,b in zip(w['start'],w['end'])])

@block('Decks')
def decks(nodes,id,boundary):
    require(len(boundary)>=3 and len(set(boundary))==len(boundary),'boundary')
    walls=[[n for k,n in nodes.items() if n['kind']=='Wall' and k.rsplit('_',1)[0]==name] for name in boundary]
    require(len({len(a) for a in walls})==1 and walls[0],'missing perimeter')
    for i,ring in enumerate(zip(*walls)):
        require(len({w['level'] for w in ring})==1,'levels')
        require(all(a['end']==b['start'] for a,b in zip(ring,ring[1:]+ring[:1])),'open perimeter')
        xy=[w['start'] for w in ring]
        area=abs(sum(a*d-b*c for (a,b),(c,d) in zip(xy,xy[1:]+xy[:1])))/2
        require(area>.1,'area')
        key=ring[0]['level']
        z=nodes[key]['z']
        nodes[f'{id}_{i}']=dict(kind='Floor',level=key,z=z,xy=xy,area=area)
    top=z+nodes[key]['height']
    nodes[id+'_Top']=dict(kind='Level',z=top,height=0)
    nodes[id+'_Roof']=dict(kind='Roof',level=id+'_Top',z=top,xy=xy,area=area)

@block('Entry')
def entry(nodes,id,replace,width,height):
    positive(width,height)
    old=nodes.get(replace,{})
    require(old.get('kind')=='Window','missing opening')
    require(height+.1<nodes[old['host']]['height'] and width<=old['width'],'entry clearance')
    del nodes[replace]
    nodes[id]=dict(kind='Door',host=old['host'],type=id,xy=old['xy'],width=width,height=height,sill=0)

@block('Frame')
def frame(nodes,id,levels,x,y,envelope):
    positive(envelope)
    axes=[]
    for axis,coords,other in [('X',x,y),('Y',y,x)]:
        require(2<=len(coords)<=30 and all(math.isfinite(v) for v in coords)
                and all(b-a>envelope for a,b in zip(coords,coords[1:])), 'grid spacing')
        keys=[]
        for i,v in enumerate(coords):
            key=f'{id}_{axis}{i}'
            keys.append(key)
            nodes[key]=dict(kind='Grid',axis=axis,value=v,lo=min(other)-3,hi=max(other)+3)
        axes.append(keys)
    storeys=[k for k,n in nodes.items() if k.startswith(levels+'_') and n['kind']=='Level' and n['height']>0]
    require(storeys,'frame levels')
    for level in storeys:
        top=nodes[level]['z']+nodes[level]['height']
        upper=next((k for k,n in nodes.items() if n['kind']=='Level' and abs(n['z']-top)<1e-6),None)
        require(upper,'missing top level')
        for i,a in enumerate(x):
            for j,b in enumerate(y):
                key=f'{id}_{level}_{i}_{j}'
                nodes[key]=dict(kind='Column',level=level,upper=upper,xy=[a,b],
                                grids=[axes[0][i],axes[1][j]],envelope=envelope)
                for u,v in [(i-1,j),(i,j-1)]:
                    if min(u,v)<0:continue
                    prev=f'{id}_{level}_{u}_{v}'
                    nodes[key+('_BX' if u<i else '_BY')]=dict(kind='Beam',level=upper,
                        supports=[prev,key],start=nodes[prev]['xy'],end=[a,b])

def compile_graph(spec):
    nodes={};seen=set()
    for op in spec['blocks']:
        key=op['id']
        require(re.fullmatch('[A-Za-z][A-Za-z0-9]{0,23}',key) and key.lower() not in seen,'id')
        seen.add(key.lower())
        fn=REGISTRY.get(op['op'])
        require(fn,'unknown block')
        before=set(nodes)
        fn(nodes,**{k:v for k,v in op.items() if k!='op'})
        for name in nodes.keys()-before:
            nodes[name]['source_block']=key
    require(any(v['kind']=='Wall' for v in nodes.values()),'no walls')
    return dict(schema='studio.scene/1',units='m',source='design',nodes=nodes)

def emit(graph):
    for key,n in graph['nodes'].items():
        k=n['kind']
        if k=='Level':values=[n['z']]
        elif k=='Wall':values=[n['level'],*n['start'],*n['end'],n['thickness'],n['height']]
        elif k in ('Floor','Roof'):values=[n['level'],n['area'],n['z'],*(v for pt in n['xy'] for v in pt)]
        elif k in ('Window','Door'):values=[n['host'],n['type'],*n['xy'],n['width'],n['height'],n['sill']]
        elif k=='Grid':values=[n['axis'],n['value'],n['lo'],n['hi']]
        elif k=='Column':values=[n['level'],n['upper'],*n['xy'],n['envelope']]
        elif k=='Beam':values=[n['level'],*n['start'],*n['end']]
        else:raise ValueError(k)
        yield '\t'.join(map(str,[k,key,*values]))

if __name__=='__main__':
    import sys
    src,out=map(Path,sys.argv[1:])
    g=compile_graph(json.loads(src.read_text(encoding='utf-8-sig')))
    rows=list(emit(g))
    out.mkdir(exist_ok=False,parents=True)
    (out/'scene.json').write_text(json.dumps(g,indent=2))
    (out/'scene.tsv').write_text('\n'.join(rows))
    print(len(rows))
