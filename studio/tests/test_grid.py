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

    def test_grid_ids(self):
        from studio.grid import spans
        rows=compile_scene(dict(scene="Grid",method="eaves",bands=[1,2]),[10,12,3])
        grid=[s.split() for s in spans(rows)]
        self.assertEqual(len(grid),28)
        self.assertEqual(grid[0][2],"Grid-Post1-3")
        self.assertEqual([int(s[4]) for s in grid[:14:2]],[-6,-4,-2,0,2,4,6])
        self.assertFalse(list(spans(compile_scene(dict(scene="Other",method="dome"),[15]))))

    def test_span_audit(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from studio.audit_span import audit
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/'program.tsv').write_text('AB23\tA\tPUT\tP\t-1\t0\t0\tFFFFFF\nAB23\tA\tPUT\tP\t1\t0\t0\tFFFFFF')
            (p/'grid.tsv').write_text('A\tP\tA-P-1\t2\t-1\t2\nA\tP\tA-P-2\t2\t1\t2')
            (p/'result.txt').write_text('PASS')
            data='A\tP\tA-P-1\t50\t0\t0\nA\tP\tA-P-2\t-50\t0\t0'
            (p/'span.tsv').write_text(data)
            self.assertEqual(audit(p),(2,0))
            for bad in (data.splitlines()[0],data[:-1]+'1'):
                (p/'span.tsv').write_text(bad)
                with self.assertRaises(ValueError):audit(p)
