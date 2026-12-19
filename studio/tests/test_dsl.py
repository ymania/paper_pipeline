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

    def test_decks(self):
        s=json.loads(Path('revit/dsl/apartment36.json').read_text())
        s['blocks'][0]['count_levels']=3
        nodes=compile_graph(s)['nodes']
        self.assertAlmostEqual(nodes['Deck_Roof']['z'],9.6)
        self.assertEqual(nodes['Deck_2']['area'],300)
        self.assertEqual(nodes['MainDoor']['host'],'W0_0')
        self.assertNotIn('Glass0_0_4',nodes)
        s['blocks'][1]['end'][0]=27
        with self.assertRaisesRegex(ValueError,'open perimeter'):compile_graph(s)

    def test_entry(self):
        s=json.loads(Path('revit/dsl/office36.json').read_text())
        s['blocks'][-1]['width']=2.5
        with self.assertRaisesRegex(ValueError,'entry clearance'):compile_graph(s)
