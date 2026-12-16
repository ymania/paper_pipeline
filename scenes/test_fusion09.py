import unittest
from active09 import choose
from fusion09 import score,robust,np

class Fusion(unittest.TestCase):
    def test_coverage(self):
        pool=[(1,{'x'}),(2,{'a','b'}),(3,{'a','b'})]
        self.assertEqual([a for a,b in choose(pool,{'a','b'},2)],[2,3])

    def test_one_side(self):
        t=np.zeros((7,48,36,3));o=t[0].copy()
        o[:,:18]=100
        self.assertIsNone(robust(t,o,t[:,:,:,0]))

    def test_abstain(self):
        s=score(dict(rows={},draft=dict(window_widths={})),{'a':1},{'a':2})
        self.assertIsNone(s['mae'])
        self.assertEqual(s['missed'],['a'])
