"""Fuse visual tracks with visible Gaussian owners; keep unrelated frames separate."""
import json,sys,hashlib
from pathlib import Path
import cv2 as cv
import numpy as np
from splatlab.windows import camera,project,run
from splatlab.support import collect

def fuse(root,out):
    run(root,out)
    tracks=json.loads((out/'windows.json').read_text())
    views=json.loads((root/'views.json').read_text())['views']
    nodes={}
    with np.load(root/'support.npz') as z:n=len(z['hits'])
    for t in tracks['candidates']:
        votes=[]
        for j in t['views']:
            with np.load(root/f'{j:03}.npz') as z:
                h,w=z['owner'].shape
                P=camera(views[j],w,h)
                xy=[project(P,np.array(v)) for v in t['corners']]
                if min(p[1] for p in xy)<=0:raise ValueError('behind camera')
                mask=np.zeros((h,w),np.uint8)
                cv.fillConvexPoly(mask,np.rint([p[0] for p in xy]).astype(np.int32),1)
                votes.append(collect(z,n,mask)>=.25)
        counts=np.sum(votes,axis=0)
        ids=np.flatnonzero(counts>=2)
        nodes['track_'+str(t['id'])]=dict(kind='WindowCandidate',track=t,
            gaussian_ids=ids.tolist(),votes=counts[ids].tolist(),status='supported' if len(ids) else 'review')
    scene=dict(schema='studio.scene/1',source='vision+gaussian',units=tracks['units'],
        frame=hashlib.sha256((root/'views.json').read_bytes()).hexdigest(),nodes=nodes)
    (out/'observed.scene.json').write_text(json.dumps(scene,indent=2))
    print([len(v['gaussian_ids']) for v in nodes.values()])
if __name__=='__main__':fuse(*map(Path,sys.argv[1:]))
