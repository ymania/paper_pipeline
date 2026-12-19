import numpy as np
from .instances import visible,infer
from .raster import render

def check():
    uv=np.array([[4.23,5.06],[5.25,5.13]])
    cov=np.array([[[1.65,.32],[.32,1.35]],[[1.,.1],[.1,1.]]])
    attr=np.array([[.72,.5,.8,.2],[.4,.3,.7,.9]])
    def objective():
        pic,g=render(uv,np.array([2.,4.]),cov,attr,np.ones((10,10,3))*.4)
        return .5*np.sum((pic[:,:,:3].astype(float)-.4)**2),g
    _,g=objective()
    for k,(a,ix) in enumerate([(uv,(0,0)),(uv,(0,1)),(cov,(0,0,0)),(cov,(0,0,1)),(cov,(0,1,1)),(attr,(0,0)),(attr,(0,1)),(attr,(0,2)),(attr,(0,3))]):
        def move(dx):
            a[ix]+=dx
            if k==3:a[0,1,0]+=dx
        move(.0002);hi,_=objective()
        move(-.0004);lo,_=objective()
        move(.0002)
        np.testing.assert_allclose((hi-lo)/.0004,g[0,k],atol=.002,rtol=.02)
    assert visible(np.ones((2,2)),np.array([1.,2.]),np.ones((2,2)),.1).tolist()==[1,0]
    x=np.indices((7,5,1)).reshape(3,-1).T.astype(float)
    _,parts=infer(x,np.ones((2,len(x)),int),{'1':'window'})
    np.testing.assert_allclose(parts[0]['extent_scene_units'],[6,4,0])
    assert not infer(x,np.stack([np.ones(len(x)),np.zeros(len(x))]),{})[1]
    print('PASS: 9 raster derivatives; occlusion; box; abstention')
if __name__=='__main__':check()
