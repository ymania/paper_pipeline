import unittest
from lifecycle import demo,run,replay

class Offline(unittest.TestCase):
    def setUp(self):
        self.c=demo()

    def test_changes(self):
        r=run(self.c)
        self.assertEqual([v['state'] for v in r['signals']],['candidate']*3+['transient','conflict'])
        self.assertEqual(r['demand'],{1950:82,2050:3})
        self.assertEqual(len(r['diff']),6)
        self.assertAlmostEqual(r['changed_wall_m3'],-.099)
        self.assertEqual([r[k]['total'] for k in ('exact','options','late_allowed')],[80040,79545,62695])

    def test_missing(self):
        self.c['readings'].pop(0)
        self.assertEqual(run(self.c)['signals'][0]['state'],'missing')

    def test_no_approval(self):
        self.c['approved']={}
        self.assertFalse(run(self.c)['diff'])

    def test_changed_evidence(self):
        self.c['readings'][2]['mm']+=1
        self.assertEqual(len(run(self.c)['events']),2)

    def test_deadline(self):
        self.c['deadline']=5
        self.assertIsNone(run(self.c)['options'])

    def test_capacity(self):
        for q in self.c['quotes']:q['capacity']=0
        self.assertIsNone(run(self.c)['options'])

    def test_chain(self):
        e=run(self.c)['events']
        p=self.c['parameters']
        with self.assertRaises(ValueError):replay(dict(p,rise=3.3),e)
        e[0]['after']=2100
        with self.assertRaises(ValueError):replay(p,e)
