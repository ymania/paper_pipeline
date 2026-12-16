import unittest
from inverse06 import plan,normalize,np,evaluate

class Inverse(unittest.TestCase):
    def test_budget(self):
        with self.assertRaises(ValueError):plan([],1)

    def test_double_coverage(self):
        views=[('a',{'x','y'}),('b',{'z'}),('c',{'x','y'})]
        self.assertEqual([t[0] for t in plan(views,2)],['a','c'])

    def test_flat(self):
        a=np.zeros((50,50,3),'u1')
        with self.assertRaises(ValueError):normalize(a,a)

    def test_abstain(self):
        r=evaluate({'estimates_mm':{}},{'x':2050},{'x':1950})
        self.assertIsNone(r['mae_mm'])
        self.assertEqual(r['missed'],['x'])
