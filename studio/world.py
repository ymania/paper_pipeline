"""First-floor counterfactual simulator over studio.scene/1, metres."""
import json, math, heapq, argparse
from pathlib import Path
from dataclasses import dataclass,replace
import numpy as np
import cv2

@dataclass(frozen=True)
class State:
    opened: bool=False
    barrier: str='none'

def step(state,action):
    if action in ('open','close'):return replace(state,opened=action=='open')
    if action in ('partial','full','clear'):return replace(state,barrier='none' if action=='clear' else action)
    raise ValueError(action)

def path(free,start,goal):
    if not free[start] or not free[goal]:return []
    queue=[(0,0,start)]
    cost={start:0};parent={start:None}
    while queue:
        _,g,v=heapq.heappop(queue)
        if g!=cost[v]:continue
        if v==goal:
            result=[]
            while v is not None:
                result.append(v);v=parent[v]
            return result[::-1]
        for a,b in [(1,0),(-1,0),(0,1),(0,-1)]:
            x,y=v[0]+a,v[1]+b
            if not (0<=x<free.shape[0] and 0<=y<free.shape[1] and free[x,y]):continue
            if cost.get((x,y),math.inf)<=g+1:continue
            cost[x,y]=g+1;parent[x,y]=v
            h=abs(x-goal[0])+abs(y-goal[1])
            heapq.heappush(queue,(g+1+h,g+1,(x,y)))
    return []

class World:
    def __init__(self,graph,door,cell=.05):
        if graph['units']!='m' or graph['schema']!='studio.scene/1':raise ValueError('schema')
        nodes=graph['nodes'];d=nodes[door]
        if d['kind']!='Door' or d['sill']!=0:raise ValueError('floor door required')
        host=nodes[d['host']]
        self.walls={k:w for k,w in nodes.items() if w['kind']=='Wall' and w['level']==host['level']}
        self.columns=[n for n in nodes.values() if n['kind']=='Column' and n['level']==host['level']]
        self.d=d;self.cell=cell
        ends=np.array([[w['start'],w['end']] for w in self.walls.values()]).reshape(-1,2)
        self.origin=ends.min(0)-2
        self.shape=tuple(np.ceil((ends.max(0)+2-self.origin)/cell).astype(int)+1)
        if cell<=0 or math.prod(self.shape)>4000000:raise ValueError('grid size')
        self.x,self.y=np.ogrid[:self.shape[0],:self.shape[1]]
        self.x=self.origin[0]+cell*self.x;self.y=self.origin[1]+cell*self.y
        self.target=ends.mean(0)
        direction=np.subtract(host['end'],host['start'])/host['length']
        normal=np.array([-direction[1],direction[0]])
        self.start=np.array(d['xy'])-normal*np.sign(normal@(self.target-d['xy']))*1.5

    def clearance(self,state,blocked=None):
        if blocked is not None and (not math.isfinite(blocked) or blocked<0):
            raise ValueError("blocked width")
        field=np.full(self.shape,np.inf)
        for k,w in self.walls.items():
            a,b=w['start'];dx,dy=np.subtract(w['end'],w['start'])/w['length']
            u=(self.x-a)*dx+(self.y-b)*dy
            v=abs((self.y-b)*dx-(self.x-a)*dy)
            half=w['thickness']/2
            spans=[(-half,w['length']+half)]
            if k==self.d['host'] and state.opened:
                mid=(self.d['xy'][0]-a)*dx+(self.d['xy'][1]-b)*dy
                lo=mid-self.d['width']/2;hi=mid+self.d['width']/2
                spans=[(-half,lo),(hi,w['length']+half)]
                if state.barrier!='none':
                    end=mid if blocked is None else min(hi,lo+blocked)
                    if end>lo or state.barrier=='full':
                        spans.append((lo,hi if state.barrier=='full' else end))
            for l,r in spans:
                dist=np.hypot(np.maximum(0,np.maximum(l-u,u-r)),np.maximum(0,v-half))
                np.minimum(field,dist,out=field)
        for col in self.columns:
            x,y=col['xy'];h=col['envelope']/2
            np.minimum(field,np.hypot(np.maximum(0,abs(self.x-x)-h),
                                      np.maximum(0,abs(self.y-y)-h)),out=field)
        return field

    def plan(self,field,radius,start=None,goal=None):
        if not math.isfinite(radius) or radius<0:raise ValueError('radius')
        def index(pt):
            i=tuple(int(x) for x in np.rint((pt-self.origin)/self.cell))
            if any(a<0 or a>=b for a,b in zip(i,self.shape)):raise ValueError('bounds')
            return i
        return path(field>radius+self.cell/2,index(self.start if start is None else start),
                    index(self.target if goal is None else goal))

def replay(g,door,out,cell=.05):
    world=World(g,door,cell)
    state=State();events=[];tiles=[]
    for action in ['close','open','partial','full','clear','close']:
        state=step(state,action)
        f=world.clearance(state)
        row=dict(action=action,state=vars(state),agents=[])
        tile=np.full((*f.shape,3),249,np.uint8)
        tile[f<=.325]=(210,220,230);tile[f==0]=(55,55,55)
        for radius,color in [(.30,(20,80,200)),(.18,(160,130,0))]:
            route=world.plan(f,radius)
            coords=[(world.origin+world.cell*np.array(pt)).round(5).tolist() for pt in route]
            row['agents'].append(dict(radius=radius,reachable=bool(route),
                length_m=round((len(route)-1)*cell,4) if route else None,path=coords))
            if route:
                cv2.polylines(tile,[np.array(route,np.int32)[:,::-1].copy()],False,color,4 if radius>.2 else 2)
        events.append(row)
        canvas=cv2.flip(cv2.transpose(tile),0)
        canvas=cv2.copyMakeBorder(canvas,36,4,4,4,cv2.BORDER_CONSTANT,value=(255,255,255))
        label=action+'   '+'   '.join('D%.2f: %s'%(a['radius']*2,'yes' if a['reachable'] else 'no') for a in row['agents'])
        cv2.putText(canvas,label,(8,24),0,.52,(0,0,0),1,cv2.LINE_AA)
        tiles.append(canvas)
    out.mkdir(exist_ok=False,parents=True)
    cv2.imwrite(str(out/'routes.png'),np.vstack([np.hstack(tiles[i:i+2]) for i in range(0,6,2)]))
    (out/'events.json').write_text(json.dumps(dict(door=door,cell=cell,events=events),indent=2))
    return [[a['length_m'] for a in e['agents']] for e in events]

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('scene',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--door',default='MainDoor');p.add_argument('--cell',type=float,default=.05)
    a=p.parse_args()
    print(replay(json.loads(a.scene.read_text()),a.door,a.out,a.cell))
