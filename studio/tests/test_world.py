import json,unittest
from pathlib import Path
from studio.world import World,State,step
from studio.dsl import compile_graph

class WorldTest(unittest.TestCase):
    def setUp(self):
        spec=json.loads(Path('revit/dsl/office36.json').read_text())
        self.g=compile_graph(spec)
        self.w=World(self.g,'MainDoor',.1)

    def test_change(self):
        s=State()
        self.assertFalse(self.w.plan(self.w.clearance(s),.18))
        opened=step(s,'open')
        self.assertFalse(s.opened)
        self.assertTrue(self.w.plan(self.w.clearance(opened),.30))
        f=self.w.clearance(step(opened,'partial'))
        self.assertFalse(self.w.plan(f,.30))
        route=self.w.plan(f,.18)
        self.assertTrue(route)
        self.assertGreater(min(f[p] for p in route),.18)

    def test_counterfactual(self):
        s=State(True,'full')
        self.assertFalse(self.w.plan(self.w.clearance(s),.18))
        self.assertEqual(step(s,'clear'),State(True))
        self.assertEqual(step(s,'close').barrier,'full')
        with self.assertRaises(ValueError):step(s,'teleport')

    def test_no_magic_passage(self):
        self.g['nodes']['MainDoor']['width']=.45
        f=self.w.clearance(State(True))
        self.assertFalse(self.w.plan(f,.30))
        with self.assertRaises(ValueError):self.w.plan(f,.3,start=(-100,0))
