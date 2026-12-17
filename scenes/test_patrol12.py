import unittest
from patrol12 import SITES,geometry,plan,graph,np,rays
from shots12 import shots
from budget12 import evaluate

class Patrol(unittest.TestCase):
    def test_obstruction(self):
        v,_=rays(np.array([0.,0,1]),np.array([[10.,0,1]]),np.array([[-1,0,0]]),np.array([[[4,-1,0],[5,1,3]]]))
        self.assertFalse(v[0])

    def test_routes_and_optics(self):
        for layout in SITES.values():
            boxes,x,_,ids=geometry(layout)
            cells,_=graph(boxes);free=set(map(tuple,cells))
            target=dict(zip(ids,x));result=plan(layout)
            for m in ('fixed','active'):
                r=result[m];path=r['path']
                self.assertEqual(path[0],path[-1])
                self.assertLessEqual(len(path)-1,200)
                self.assertTrue(set(map(tuple,path))<=free)
                self.assertTrue((abs(np.diff(path,axis=0)).sum(1)==1).all())
                schedule=[shots(s,target) for s in r['stations']]
                self.assertEqual(evaluate(schedule,target,999)['dual'],r['dual'])
                self.assertEqual(len(evaluate(schedule,target,35)['station_shot_indices']),35)
                for group in schedule:
                    for shot in group:
                        for u,v in shot['pixels'].values():
                            self.assertTrue(40<=u<=760 and 40<=v<=600)
