import unittest,tempfile
from robot07 import rig,DEFAULT,pose
from pair07 import Path,json,assemble

class Robot(unittest.TestCase):
    def test_height(self):
        self.assertEqual(pose(next(rig(DEFAULT)))['C'],[5.,-26.,1.2])
    def test_invalid(self):
        a=next(rig(DEFAULT))
        for data in [dict(image_ns=21000000),dict(size=[1,2]),dict(K=[])]:
            with self.assertRaises(ValueError):pose(dict(a,**data))
        a['building_map'][0][0]=-1
        with self.assertRaises(ValueError):pose(a)
    def test_pair(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'parameters.json').write_text(json.dumps(DEFAULT))
            for i,e in enumerate(['baseline','repeat']):
                for a in rig(DEFAULT):
                    p=root/e/a['key'];p.mkdir(parents=True)
                    a['image_ns']=a['pose_ns']=a['image_ns']+i*10000000000
                    (p/'frame.json').write_text(json.dumps(a))
                    (p/'frame.png').write_bytes(b'test')
            assemble(root,root/'ready')
            self.assertEqual(len(json.loads((root/'ready/frames.json').read_text())),8)
            a['map_base'][0][3]+=.1
            (p/'frame.json').write_text(json.dumps(a))
            with self.assertRaises(ValueError):assemble(root,root/'invalid')
