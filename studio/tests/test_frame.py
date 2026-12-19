import json,unittest,tempfile
from pathlib import Path
from collections import Counter
from studio.dsl import compile_graph
from studio.world import World,State
from studio.bind import bind

class FrameTests(unittest.TestCase):
    def setUp(self):
        self.spec=json.loads((Path(__file__).resolve().parents[2]/"jobs/frame.json").read_text())["design"]
        self.graph=compile_graph(self.spec)

    def test_structure(self):
        nodes=self.graph["nodes"]
        kinds=Counter(n["kind"] for n in nodes.values())
        self.assertEqual([kinds[k] for k in ("Grid","Column","Beam")],[6,36,48])
        for n in nodes.values():
            if n["kind"]=="Beam":
                self.assertEqual([nodes[k]["xy"] for k in n["supports"]],[n["start"],n["end"]])

    def test_collision(self):
        for expected in (False,True):
            w=World(compile_graph(self.spec),"MainDoor")
            self.assertEqual(bool(w.plan(w.clearance(State(True)),.18,start=[2,2],goal=[3,2])),expected)
            self.spec["blocks"].pop()

    def test_spacing(self):
        self.spec["blocks"][-1]["x"]=[2,2]
        with self.assertRaises(ValueError):compile_graph(self.spec)

    def test_mismatched_input(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            (p/"manifest.json").write_text('{"status":"feasible","sha256":{}}')
            (p/"result.txt").write_text("PASS")
            (p/"selected.tsv").write_text("A")
            (p/"scene.tsv").write_text("B")
            with self.assertRaisesRegex(ValueError,"wrong model"):bind(p,p)
