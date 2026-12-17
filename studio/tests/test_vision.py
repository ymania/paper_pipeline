import unittest
from studio.vision import *

class Cases(unittest.TestCase):
    def test_outlier(self):
        v,keep=consensus([[10.5],[11],[11],[100]])
        self.assertEqual(keep.tolist(),[True,True,True,False])
        self.assertEqual(float(v[0]),11)

    def test_two(self):
        with self.assertRaises(ValueError): consensus([[10],[10]])

    def test_split(self):
        with self.assertRaises(ValueError): consensus([[1],[1],[2],[2]])

    def test_nan(self):
        with self.assertRaises(ValueError): consensus([[1],[float('nan')],[1]])

    def test_no_texture(self):
        with self.assertRaises(ValueError):register(np.zeros((80,80),np.uint8),np.zeros((80,80),np.uint8),(0,0,80,80))

    def test_radius(self):
        g=np.zeros((200,200),np.uint8)
        cv.circle(g,(100,100),52,255,-1)
        r,_=dome(g,dict(center=[100,100],radius=[39,68]))
        self.assertLessEqual(abs(r[0]-52),4)

    def test_eaves(self):
        g=np.full((800,1300),220,np.uint8)
        for y,w in zip([160,350,540],[420,500,580]):
            g[y:y+45,650-w//2:650+w//2]=20
        v,_=eaves(g,dict(center=650,bands=[160,350,540],widen_downward=True))
        np.testing.assert_allclose(v,[420,500,580,190,190],atol=10)
