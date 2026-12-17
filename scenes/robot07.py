"""Ground camera replay. T_A_B maps coordinates from B into A."""
import json,sys
from pathlib import Path
import numpy as np
import cv2
from building import build,faces,render,DEFAULT
from inverse06 import bank,infer,evaluate,plan,windows

K=[[800,0,400],[0,800,320],[0,0,1]]

def transform(R,t):
    T=np.eye(4);T[:3,:3]=R;T[:3,3]=t
    return T.tolist()

def pose(row):
    if abs(row['image_ns']-row['pose_ns'])>20000000:raise ValueError('timestamp mismatch')
    if row['K']!=K or row['size']!=[800,640]:raise ValueError('rectify to virtual rig first')
    M=np.eye(4)
    for name in ('building_map','map_base','base_optical'):
        t=np.asarray(row[name],float)
        if (t.shape!=(4,4) or not np.isfinite(t).all() or
            not np.allclose(t[3],[0,0,0,1]) or not np.allclose(t[:3,:3].T@t[:3,:3],np.eye(3),atol=1e-6)
            or np.linalg.det(t)<0):raise ValueError(name)
        M=M@t
    return dict(key=row['key'],C=M[:3,3].tolist(),R=M[:3,:3].T.tolist())

def rig(p):
    w,d=p['cols']*p['bay'],p['side']*p['bay']
    pitch=np.arctan2(p['floors']*p['rise']/2-1.2,26)
    c,s=np.cos(pitch),np.sin(pitch)
    extr=transform([[0,s,c],[-1,0,0],[0,-c,s]],[0,0,1.2])
    for i in range(8):
        a=(i//2)*np.pi/2
        forward=np.array([-np.sin(a),np.cos(a),0])
        up=np.array([0,0,1]);left=np.cross(up,forward)
        pos=np.array([w/2,d/2,0])-forward*(26+(w if i//2%2 else d)/2)+left*(4 if i%2==0 else -4)
        yield dict(key=f'view{i:02}',image_ns=i*1000000000,pose_ns=i*1000000000,
            K=K,size=[800,640],building_map=np.eye(4).tolist(),
            map_base=transform(np.column_stack([forward,left,up]),pos),base_optical=extr)

def replay(folder,params):
    rows=json.loads((folder/'frames.json').read_text())
    views=[pose(r) for r in rows]
    if not views or len(set(v['key'] for v in views))!=len(views):raise ValueError('frame keys')
    for v in views:
        if not v['key'].isalnum():raise ValueError('key')
        for epoch in ('baseline','repeat'):
            im=cv2.imread(str(folder/epoch/(v['key']+'.png')))
            if im is None or im.shape!=(640,800,3):raise ValueError('image')
    scene=dict(parameters=params,objects=build(params),views=views,K=K)
    cache=list(bank(scene))
    out={}
    for name,subset in [('all',cache),('first4',cache[:4]),('planned4',plan(cache,4))]:
        r=infer(scene,folder/'baseline',folder/'repeat',subset)
        r['views']=[v[0] for v in subset]
        out[name]=r
    return out

def simulate(folder,p):
    folder.mkdir(parents=True,exist_ok=False)
    rows=list(rig(p))
    (folder/'frames.json').write_text(json.dumps(rows,indent=2))
    (folder/'parameters.json').write_text(json.dumps(p))
    revised=dict(p,window_widths={'L1-S0-B1':2.035,'L2-S1-B1':1.865,
        'L0-S2-B1':2.075,'L3-S3-B1':1.835})
    for epoch,q in [('baseline',p),('repeat',revised)]:
        (folder/epoch).mkdir()
        geom=list(faces(build(q)))
        for row in rows:
            v=pose(row)
            im=render(geom,np.array(v['C']),np.array(v['R']),800)[0]
            if not cv2.imwrite(str(folder/epoch/(v['key']+'.png')),im[:,:,::-1]):raise IOError(epoch)
    results=replay(folder,p)
    metrics={}
    for name,r in results.items():
        metrics[name]=evaluate(r,windows(revised),windows(p))
        (folder/(name+'.json')).write_text(json.dumps(r,indent=2))
    print(metrics,flush=True)
    (folder/'metrics.json').write_text(json.dumps(metrics,indent=2))

if __name__=='__main__':
    root=Path(sys.argv[1])
    if sys.argv[2:] == ['--replay']:
        print(json.dumps(replay(root,json.loads((root/'parameters.json').read_text()))))
    elif not sys.argv[2:]:
        simulate(root/'six',DEFAULT)
        simulate(root/'four',dict(DEFAULT,floors=4,cols=4,side=4,bay=3.3))
    else:raise ValueError('unexpected arguments')
