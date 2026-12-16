import unittest,tempfile,sys,json
from rgb_audit import Path,cv2,np,audit,evaluate,register

class Audit(unittest.TestCase):
    def test_unreliable(self):
        a=np.zeros((128,128,3),'u1')
        with self.assertRaises(ValueError):register(a,a)

    def test_vote(self):
        rows=[dict(slot='a',state='single',views={'a':1})]
        self.assertEqual(evaluate(rows,{'a'})['misses'],['a'])

def benchmark(root):
    base=root/'baseline'
    revised=root/'revised'
    truth={e['slot'] for e in json.loads((root/'decision.json').read_text())['events']}
    def check(folder,expected,align=True):
        return evaluate(audit(base,folder,align)['rows'],expected)
    results={'unchanged':check(base,set()),'paired':check(revised,truth)}
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)
        for file in revised.glob('view*.png'):
            im=cv2.imread(str(file))
            shifted=cv2.warpAffine(im,np.float32([[1,0,3],[0,1,-2]]),im.shape[1::-1])
            assert cv2.imwrite(str(path/file.name),shifted)
        for align in [False,True]:
            results['shift_align_'+str(align)]=check(path,truth,align)
    (root/'ablation.json').write_text(json.dumps(results,indent=2))
    for k,v in results.items():
        print(k,len(v['hits']),len(v['misses']),len(v['false_alarms']))
        if k!='shift_align_False':
            assert not v['misses'] and not v['false_alarms']

if __name__=='__main__':benchmark(Path(sys.argv[1]))
