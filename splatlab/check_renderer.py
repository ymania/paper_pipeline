import numpy as np
from .support import collect
from .renderer import forward

def check():
    # Two coincident splats, farther one listed first. Weights 0.125 and 0.75.
    y,i=forward(np.array([[1.,1.],[1.,1.]]),np.array([4.,2.]),np.array([np.eye(2)]*2),
                np.array([[.5,1,0,0],[.75,0,1,0]]),17,17)
    assert i[1,1]==1 and i[-1,-1]==-1
    np.testing.assert_allclose(y[1,1],[.125,.75,0,.875,16/7,np.sqrt(24)/7,6/7],atol=1e-5)
    d=dict(owner=i,depth=y[:,:,4],depth_std=y[:,:,5],alpha=y[:,:,3],dominance=y[:,:,6])
    assert not collect(d,2,np.zeros_like(i)).any()
    assert collect(d,2)[1]<.25
    d['depth_std']=np.zeros_like(i)
    np.testing.assert_allclose(collect(d,2),[0,.75])
    print("PASS: compositing, owner, depth moments, empty mask, ambiguity and vote cap")
if __name__=='__main__':check()
