import unittest
from studio import topology as support
from studio import blocks

class Graph(unittest.TestCase):
    def test_contacts(self):
        rows=['AB23 A DEF Foot 1 1 2 1 0','AB23 A PUT Foot 0 0 0 FFFFFF',
              'AB23 A DEF Head 1 1 1 1 0','AB23 A PUT Head 0 0 2 FFFFFF',
              'AB23 A PUT Head 2 0 2 FFFFFF']
        links=support.emit([r.replace(' ','\t') for r in rows])
        self.assertIn('A-Head-2',links)
        self.assertNotIn('A-Head-3',links)

    def test_assembly(self):
        c=dict(scene="Demo",method="eaves",bands=[1,2,3])
        rows=blocks.compile_scene(c,[17.5,18,20.58,2.52,3.06])
        links=support.emit(rows).splitlines()
        self.assertEqual(sum(line.split()[1]=="Z" for line in links),48)
        self.assertIn("Base Core2 Core1 Core0"," ".join(links[-1].split()))

    def test_conflicting_paths(self):
        c=dict(scene="Demo",method="eaves",bands=[1,2,3],fit_support=False)
        with self.assertRaises(ValueError):
            support.emit(blocks.compile_scene(c,[17.5,18,20.58,2.52,3.06]))
