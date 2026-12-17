"""Synthetic neighbourhood benchmark. Coverage planning uses simulator visibility."""
from pathlib import Path
import json,sys,math
import numpy as np
import cv2
from building import build,DEFAULT,COLORS,faces,render

SITES={'dev':[(0,0,4,5,3),(30,4,7,3,3),(9,26,3,6,2)],
       'holdout':[(0,0,9,4,3),(28,0,5,6,3),(4,28,2,7,2)]}

def district(layout):
    items=[];params={}
    def add(kind,boxes):
        items.append(dict(kind=kind,id=len(items)+1,host=0,boxes=boxes))
    add('site',[['ground',[-6,-6,-.35],[58,46,-.18]]])
    for i,(x,y,f,a,b) in enumerate(layout):
        name=f'B{i}'
        p=dict(DEFAULT,floors=f,cols=a,side=b)
        params[name]=dict(origin=[x,y,0],parameters=p)
        objects=[q for q in build(p) if q['kind']!='site']
        ids={q['id']:len(items)+j+1 for j,q in enumerate(objects)}
        for q in objects:
            q['building']=name
            for k in ('id','host','access'):
                if q.get(k):q[k]=ids[q[k]]
            if 'slot' in q:q['slot']=name+'/'+q['slot']
            q['boxes']=[[m,(np.array(l)+[x,y,0]).tolist(),(np.array(h)+[x,y,0]).tolist()] for m,l,h in q['boxes']]
            items.append(q)
    return items,params

def props(items):
    COLORS.update(leaf='397046',wood='835e42',paint='ad4740')
    for x,y in [(5,-3),(13,-3),(25,7),(32,16),(12,23),(23,23)]:
        items.append(dict(id=len(items)+1,host=0,kind='tree',boxes=[
            ['wood',[x,y,-.18],[x+.35,y+.35,4]],['leaf',[x-1.6,y-1.6,3],[x+1.6,y+1.6,8]]]))
    for x in (2,10,18,33):
        items.append(dict(id=len(items)+1,host=0,kind='car',boxes=[
            ['paint',[x,17,-.18],[x+4,19,1]],['glass',[x+1,17.1,1],[x+3.5,18.9,1.6]]]))

def select(sets,n):
    seen=set();twice=set();order=[]
    for _ in range(n):
        i=max((i for i in range(len(sets)) if i not in order),
              key=lambda i:len(sets[i]-seen)+.7*len((sets[i]&seen)-twice))
        twice|=seen&sets[i];seen|=sets[i];order.append(i)
    return order

def count(sets,order):
    seen=set();two=set()
    for i in order:
        two|=seen&sets[i];seen|=sets[i]
    return [len(seen),len(two)]

def run(out,layout):
    out.mkdir(parents=True,exist_ok=False)
    items,params=district(layout)
    clean=list(faces(items));props(items);full=list(faces(items))
    windows={q['id'] for q in items if q['kind']=='window'}
    classes=['background']+sorted({q['kind'] for q in items})
    lut=np.array([0]+[classes.index(q['kind']) for q in items],'u1')
    views=[];sets=[];clear=[]
    def visible(ids):
        return {int(i) for i in np.flatnonzero(np.bincount(ids.ravel())>=12)}&windows
    for i in range(12):
        a=i*math.pi/6
        c=np.array([24+70*math.sin(a),17-70*math.cos(a),23+12*(i%2)])
        z=[24,17,10]-c;z/=np.linalg.norm(z);x=np.cross(z,[0,0,1]);x/=np.linalg.norm(x)
        R=np.stack([x,np.cross(z,x),z])
        rgb0,id0,_,_=render(clean,c,R,800)
        rgb,ids,d,n=render(full,c,R,800)
        clear.append(visible(id0));sets.append(visible(ids))
        key=f'view{i:02}'
        for tag,im in [('clear',rgb0),('clutter',rgb),('dim',(rgb*.65+10).astype('u1'))]:
            if not cv2.imwrite(str(out/(key+'_'+tag+'.png')),im[:,:,::-1]):raise IOError(key)
        np.savez_compressed(out/(key+'.npz'),instance=ids,semantic=lut[ids],depth=d,normal=n,clear_instance=id0)
        views.append(dict(key=key,C=c.tolist(),R=R.tolist(),visible=sorted(sets[-1])))
    order=select(clear,6)
    stats=dict(windows=len(windows),uniform=count(sets,range(0,12,2)),planned=count(sets,order),
               all_clear=count(clear,range(12)),all_clutter=count(sets,range(12)),order=order)
    edges=[[q['id'],k,q[k]] for q in items for k in ('host','access') if q.get(k)]
    data=dict(unit='m',buildings=params,objects=items,edges=edges,classes=classes,views=views,
              K=[[800,0,400],[0,800,320],[0,0,1]],metrics=stats)
    (out/'scene.json').write_text(json.dumps(data,indent=1))
    print(out,stats,flush=True)

if __name__=='__main__':
    for name,layout in SITES.items():run(Path(sys.argv[1])/name,layout)
