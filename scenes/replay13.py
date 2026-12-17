"""Offline RGB-D replay of frozen v12 plans. No replanning with oracle labels."""
import open3d as o
from building import faces,COLORS
from district08 import district,props,SITES
from robot07 import pose
import cv2,numpy as np,json,sys
from pathlib import Path

def engine(items):
    verts=[];ids=[0];colors=[[236]*3]
    for obj,m,v,n in faces(items):
        verts.append(v);ids.append(obj['id']);colors.append(list(bytes.fromhex(COLORS[m])))
    a=np.arange(len(verts))[:,None,None]*4+np.array([[0,1,2],[0,2,3]])
    scene=o.t.geometry.RaycastingScene()
    scene.add_triangles(o.core.Tensor(np.vstack(verts).astype('f4')),o.core.Tensor(a.reshape(-1,3).astype('uint32')))
    return scene,np.array(ids,'i4'),np.array(colors)

def render(e,v):
    scene,lut,palette=e
    y,x=np.mgrid[:320,:400]
    rays=np.stack([(x+.5-200)/400,(y+.5-160)/400,np.ones_like(x)],axis=2)@v['R']
    result=scene.cast_rays(o.core.Tensor(np.concatenate([np.broadcast_to(v['C'],rays.shape),rays],axis=2).astype('f4')))
    d=result['t_hit'].numpy().copy()
    face=np.where(np.isfinite(d),result['primitive_ids'].numpy().astype('i8')//2+1,0)
    d[face==0]=0
    normal=result['primitive_normals'].numpy().copy();normal[face==0]=0
    rgb=(palette[face]*(.72+.28*np.maximum(0,normal@[-.55,-.75,.9]))[:,:,None]).astype('u1')
    rgb[face==0]=236
    return rgb[:,:,::-1].copy(),d,lut[face],normal

def dual(groups):
    return sorted(k for k,vs in groups.items() if len(vs)>1 and np.min(np.array(vs)@np.array(vs).T)<np.cos(np.deg2rad(12)))

def run(src,model,out):
    out.mkdir(parents=True,exist_ok=False)
    net=cv2.ml.ANN_MLP_load(str(model))
    cv2.setNumThreads(1)
    summary={}
    for name,layout in SITES.items():
        items,_=district(layout);props(items)
        e=engine(items)
        classes=['background']+sorted({q['kind'] for q in items})
        sem=np.array([0]+[classes.index(q['kind']) for q in items],'u1')
        windows={q['slot']:q for q in items if q['kind']=='window'}
        shots=json.loads((src/(name+'_shots.json')).read_text())
        budget=json.loads((src/(name+'_budget.json')).read_text())
        routes=json.loads((src/(name+'.json')).read_text())
        for method in ['fixed','active']:
            key=name+'_'+method;folder=out/key;folder.mkdir()
            frames=[];stats=np.zeros(3,dtype='i8')
            groups={t:{} for t in ['planned','pixel','mask','local']}
            path=routes[method]['path']
            stops=[];cursor=0
            for station in routes[method]['stations']:
                cursor=path.index(station['xy'],cursor)
                stops.append(cursor)
            for i,j in budget[method]['station_shot_indices']:
                shot=shots[method][i][j];v=pose(shot['camera'])
                tick=2*stops[i]+3*(len(frames)+1)
                stem=f'frame{len(frames):03}'
                bgr,d,ids,n=render(e,v)
                if not cv2.imwrite(str(folder/(stem+'.png')),bgr):raise IOError(stem)
                pred=net.predict((bgr.reshape(-1,3)/127.5-1).astype('f4'))[1].reshape(d.shape)>0
                gt=sem[ids]==classes.index('window')
                stats+=[(gt&pred).sum(),(~gt&pred).sum(),(gt&~pred).sum()]
                np.savez_compressed(folder/(stem+'.npz'),depth=d,instance=ids,semantic=sem[ids],normal=np.rint(n).astype('i1'),pred=pred)
                counts=np.bincount(ids.ravel(),minlength=len(items)+1)
                hits=np.bincount(ids[pred],minlength=len(items)+1)
                measures={}
                for s in shot['pixels']:
                    q=windows[s];k=q['id']
                    side=int(s.split('-S')[1][0])
                    delta=np.mean(q['boxes'][0][1:],axis=0)+.12*np.array([[0,-1,0],[1,0,0],[0,1,0],[-1,0,0]])[side]-v['C']
                    yy,xx=np.where(ids==k)
                    area=0
                    if len(xx):
                        area=pred[max(0,yy.min()-5):yy.max()+6,max(0,xx.min()-5):xx.max()+6].sum()
                    iou=float(hits[k]/max(1,area+counts[k]-hits[k]))
                    measures[s]=[int(counts[k]),int(hits[k]),iou]
                    for t,ok in [('planned',True),('pixel',counts[k]>=100),('local',counts[k]>=100 and iou>=.5),('mask',counts[k]>=100 and hits[k]>=.5*counts[k])]:
                        if ok:groups[t].setdefault(s,[]).append(delta/np.linalg.norm(delta))
                frames.append(dict(stem=stem,station=i,shot=j,time_s=tick,C=v['C'],R=v['R'],evidence=measures))
            valid={k:dual(g) for k,g in groups.items()}
            if len(valid['planned'])!=budget[method]['dual']:raise ValueError('budget mismatch')
            summary[key]=dict(**{k:len(v) for k,v in valid.items()},iou=float(stats[0]/stats.sum()))
            print(key,summary[key],flush=True)
            data=dict(classes=classes,slots={s:q['id'] for s,q in windows.items()},frames=frames,dual=valid,
                K=[[400,0,200],[0,400,160],[0,0,1]],counts=stats.tolist(),path=path)
            (folder/'sequence.json').write_text(json.dumps(data,indent=1))
    (out/'results.json').write_text(json.dumps(summary,indent=2))

if __name__=='__main__':run(*map(Path,sys.argv[1:]))
