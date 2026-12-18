import unittest,json
from pathlib import Path
from studio.dsl import compile_graph,emit,block

class Program(unittest.TestCase):
    def setUp(self):
        self.s=json.loads(Path('revit/dsl/apartment.json').read_text())

    def test_edit(self):
        self.s['blocks'][0]['count_levels']=2
        self.s['blocks'][2]['columns']=6
        g=compile_graph(self.s)
        self.assertEqual(len(list(emit(g))),54)
        self.assertEqual(g['nodes']['Glass0_1_0']['host'],'W0_1')

    def test_conflict(self):
        for k,v in [('columns',100),('host','Missing'),('sill',3)]:
            with self.assertRaises(ValueError):
                self.s['blocks'][2][k]=v
                compile_graph(self.s)
            self.setUp()

    def test_registration(self):
        with self.assertRaises(ValueError):block('Wall')(lambda:None)
