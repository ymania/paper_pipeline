import unittest
from studio import blocks as engine
from pathlib import Path
class Tests(unittest.TestCase):
    def test_invalid(self):
        for ids in [[],['CON'],['A','a'],['../A']]:
            with self.assertRaises(ValueError):
                engine.validate([dict(scene=i,method='dome') for i in ids])
    def test_tiers(self):
        c=dict(scene='Any',method='eaves',bands=[1,2],posts_per_side=4)
        self.assertEqual(sum('\tPUT\t' in x for x in engine.compile_scene(c,[10,12,3])),21)
        for p in [[10,12,1],[10],[float('nan'),12,3]]:
            with self.assertRaises(ValueError): engine.compile_scene(c,p)
