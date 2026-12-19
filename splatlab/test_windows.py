import unittest
import numpy as np
from .windows import lift,camera,project,groups

class WindowTests(unittest.TestCase):
    def test_plane(self):
        v=dict(model='PINHOLE',params=[100,100,30.5,20.5],width=60,height=40,R=np.eye(3),t=[0,0,0])
        P=camera(v,60,40)
        poly=np.array([[20,15],[40,15],[40,25],[20,25]],float)
        d=dict(alpha=np.ones((40,60)),depth=np.full((40,60),10.),depth_std=np.zeros((40,60)))
        Q=lift(P,poly,d)
        np.testing.assert_allclose(Q[0],[-1,-.5,10],atol=1e-6)
        np.testing.assert_allclose([project(P,x)[0] for x in Q],poly,atol=1e-6)
        d['depth_std'][:]=2
        self.assertIsNone(lift(P,poly,d))

    def test_glazing(self):
        image=np.full((120,180,3),205,np.uint8)
        self.assertEqual(list(groups(image)),[])
        for x in [20,28,36,100,108]:image[45:60,x:x+5]=55
        self.assertEqual(sorted(n for _,n in groups(image)),[2,3])
