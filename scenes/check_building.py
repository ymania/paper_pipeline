import sys,json,numpy as np
from pathlib import Path
from building import build
from collections import Counter
def check(folder):
    data=json.loads((folder/'scene.json').read_text())
    items=data['objects'];p=data['parameters']
    lookup=np.array([0]+[data['classes'].index(q['kind']) for q in items])
    seen=set()
    for i,q in enumerate(items,1):
        assert q['id']==i and 0<=q['host']<i
        if q['kind'] in ('window','door'):assert items[q['host']-1]['kind']=='wall'
    for pose in data['views']:
        a=np.load(folder/(pose['key']+'.npz'))
        ids=a['instance'];d=a['depth']
        assert np.array_equal(lookup[ids],a['semantic'])
        assert np.array_equal(ids>0,d>0) and np.isfinite(d).all()
        assert np.array_equal((a['normal']**2).sum(2),ids>0)
        R=np.array(pose['R']);assert np.allclose(R@R.T,np.eye(3))
        v,u=np.nonzero(ids);seen.update(np.unique(ids[v,u]).tolist())
        v,u=v[::97],u[::97]
        xyz=(np.c_[(u+.5-400)/800,(v+.5-320)/800,np.ones(len(u))]*d[v,u,None])@R+pose['C']
        for k in np.unique(ids[v,u]):
            pts=xyz[ids[v,u]==k];ok=np.zeros(len(pts),bool)
            for mat,lo,hi in items[k-1]['boxes']:
                edge=np.minimum(pts-lo,hi-pts).min(1)
                ok|=abs(edge)<1e-4
            assert ok.all(),k
    b=build({**p,'width':p['width']+.1})
    assert len(b)==len(items)
    for x,y in zip(items,b):
        if x['kind']=='window':assert abs(y['width']-x['width']-.1)<1e-6
        elif x['kind']!='wall':assert x==y
    print('PASS',Counter(q['kind'] for q in items),'visible',len(seen))
if __name__=='__main__':check(Path(sys.argv[1]))
