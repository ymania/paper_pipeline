import unittest
from studio.grid import post_grid
from studio.blocks import compile_scene

class Grid(unittest.TestCase):
    def test_both_faces(self):
        for faces in [((10,6),(8,7)),((8,7),(10,6))]:
            xy=post_grid(5,12,5,*faces,4)
            self.assertEqual(len(xy),10)
            for x,y in xy:
                self.assertLessEqual(abs(x)+.18,4.000001)
                self.assertLessEqual(abs(y)+.18,3.000001)
                self.assertIn((-x,-y),xy)

    def test_clearance(self):
        xy=post_grid(4,.2,.1,(10,6),(8,7),4)
        self.assertAlmostEqual(abs(xy[0][1]),2.18)
        self.assertAlmostEqual(xy[2][0]-xy[0][0],.35)

    def test_reject(self):
        for count,depth in [(40,6),(4,4.5)]:
            with self.assertRaisesRegex(ValueError,'no feasible'):
                post_grid(count,7,2,(8,depth),(9,9),4)

    def test_recompile(self):
        cfg=dict(scene='Grid',method='eaves',bands=[0,1])
        def span(w):
            rows=compile_scene(cfg,[10,w,3])
            return max(float(s.split()[4]) for s in rows if s.split()[2:4]==['PUT','Post0'])
        self.assertAlmostEqual(span(11)-span(10),.36)
