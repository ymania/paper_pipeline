import hashlib,json,tempfile,unittest
from pathlib import Path
from studio.feedback import DEFAULT,experiment,validate

class Feedback(unittest.TestCase):
    def test_invalid(self):
        j=json.loads(DEFAULT.read_text())
        for change in [dict(cells=[]),dict(diameters=[]),dict(door="unknown"),dict(obstacle={"ratio":2})]:
            with self.assertRaises(ValueError):
                validate(dict(j,**change))

    def test_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            job=Path(tmp)/"task.json"
            for metres,expected in [(0,1.4),(1.5,None)]:
                j=dict(json.loads(DEFAULT.read_text()),cells=[.05],widths=[1.5,1.4],obstacle=dict(metres=metres))
                job.write_text(json.dumps(j))
                out=Path(tmp)/str(metres)
                self.assertEqual(experiment(out,job),expected)
                self.assertEqual(bool(list(out.glob("selected.*"))),expected is not None)
                m=json.loads((out/"manifest.json").read_text())
                self.assertEqual(m["status"],"feasible" if expected else "no_solution")
                for name,digest in m["sha256"].items():
                    self.assertEqual(hashlib.sha256((out/name).read_bytes()).hexdigest(),digest)
