import unittest,json
import numpy as np
from pathlib import Path
from studio.solver import fit

class Joint(unittest.TestCase):
    def test_scale(self):
        p=np.array([100,200,300,30,40])
        a=np.outer([.98,1,1/.98],p)
        x,r=fit(a,3)
        np.testing.assert_allclose(x,p,rtol=.001)
        self.assertAlmostEqual(np.prod(r['relative_scale']),1)
    def test_order(self):
        x,_=fit([[12,10,3]]*3,2)
        self.assertLessEqual(x[0],x[1])
    def test_invalid(self):
        for a in [[[3]]*2,[[np.nan]]*3,[[0]]*3]:
            with self.assertRaises(ValueError):fit(a)
