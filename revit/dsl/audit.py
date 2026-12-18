"""Audit volume deltas against nominal rectangular openings, not against rendered images."""
from pathlib import Path
import json,math,collections,csv,sys,hashlib

def audit(folder):
    p=Path(folder)
    check,=p.glob('Check-*')
    if (check/'result.txt').read_text().strip()!='PASS':raise ValueError('not passed')
    nodes=json.loads((p/'scene.json').read_text())['nodes']
    lines=(check/'audit.txt').read_text(encoding='utf8').splitlines()
    expected=collections.defaultdict(float)
    for n in nodes.values():
        if n['kind']=='Window':
            expected[n['type']]+=n['height']*.05*nodes[n['host']]['thickness']
    got=sorted(float(line.split()[-1]) for line in lines if 'volume delta' in line)
    if len(expected)!=len(got):raise ValueError('type count')
    errors=[abs(a-b) for a,b in zip(sorted(expected.values()),got)]
    if not errors or max(errors)>1e-6:raise ValueError(errors)
    return [p.name,check.name,len(got),sum(expected.values()),sum(got),max(errors),
            hashlib.sha256((p/'Native.cs').read_bytes()).hexdigest(),
            hashlib.sha256((check/'Scene.rvt').read_bytes()).hexdigest()]

if __name__=='__main__':
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow(['case','run','types','predicted_m3','observed_m3','max_abs_sorted_error_m3','source_sha256','rvt_sha256'])
    for folder in sys.argv[1:]:w.writerow(audit(folder))
