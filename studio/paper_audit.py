"""Audit extracted Paper45 materials offline. No Revit or third-party packages."""
import csv, hashlib, json, re, sys
from pathlib import Path
from collections import Counter

def check(test, msg):
    if not test:
        raise ValueError(msg)

def load(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def audit(root):
    case=root/'Court44'
    layers=load(case/'layers.json')
    design=layers['design']
    check(hashlib.sha256((case/'Court44.rvt').read_bytes()).hexdigest()==design['rvt_sha256'],'RVT digest')
    rows=list(csv.reader((case/'readback.tsv').read_text(encoding='utf-8-sig').splitlines(),delimiter='\t'))
    nodes=design['nodes']
    check(len(rows)==len(nodes)==len(set(r[2] for r in rows))==236,'identity')
    check({k:(v['kind'],v['revit_uid']) for k,v in nodes.items()}=={k:(t,u) for k,t,u in rows},'readback')
    log=(case/'audit.txt').read_text(encoding='utf8')
    check((case/'result.txt').read_text().strip()=='PASS','prior native test')
    for key in ['warnings 0','chains 32','segments 168']:
        check(key in log.splitlines(),key)
    check(log.splitlines().count('width checks 100')==10,'width rounds')
    moves=re.findall(r'Steel_([XY][012]) moved columns (\d+) beam ends (\d+)',log)
    check(sorted(moves)==[(a+i,'12','40' if i=='1' else '28') for a in 'XY' for i in '012'],'axis checks')
    print('Native archive:',Counter(v['kind'] for v in nodes.values()))
    check(load(root/'replay/observed/observed.scene.json')==layers['observations'],'observations')
    check(layers['registration']=='unregistered' and layers['observation_to_design'] is None,'frames')
    print('Observation tracks:',len(layers['observations']['nodes']))
    for k in ['office','apartment','side','blocked','court']:
        p=root/'replay'/k
        trace=load(p/'trace.json')
        check(trace==load(root/'prior'/k/'trace.json'),k+' trace')
        check(len(trace['trials'])==14 and all(len(t['agents'])==2 for t in trace['trials']),k)
        feasible=[w for w in sorted({t['width'] for t in trace['trials']})
                  if all(a['points'] for t in trace['trials'] if t['width']==w for a in t['agents'])]
        winner=min(feasible,default=None)
        check(winner==trace['winner'],k+' selection')
        if winner is None:
            check(not list(p.glob('selected.*')),k+' infeasible output')
        else:
            check((p/'selected.tsv').read_bytes()==(root/'prior'/k/'selected.tsv').read_bytes(),k+' TSV')
        print(k,'minimum feasible width:',winner)
    print('PASS: archived evidence consistency only; no native application launched.')

if __name__=='__main__':
    audit(Path(sys.argv[1]))
