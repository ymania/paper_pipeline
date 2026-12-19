"""Verify native span probes against the original AB23 X coordinates."""
from collections import defaultdict
from pathlib import Path
from math import dist
import sys

def audit(folder):
    root=Path(folder)
    def rows(name):
        return [s.split('\t') for s in (root/name).read_text().splitlines()]
    ids=defaultdict(dict)
    for _,scene,op,key,*args in rows('program.tsv'):
        if op=='PUT':
            ids[scene][f'{scene}-{key}-{len(ids[scene])+1}']=(key,float(args[0]))
    expected={}
    for scene,key in {(r[0],r[1]) for r in rows('grid.tsv')}:
        xs=[x for k,x in ids[scene].values() if k==key]
        for tag,(k,x) in ids[scene].items():
            expected[scene,key,tag]=-100*x/(max(xs)-min(xs)) if k==key else 0.
    moved=still=0
    if expected:
        for scene,key,tag,*xyz in rows('span.tsv'):
            want=expected.pop((scene,key,tag))
            if not dist(tuple(map(float,xyz)),(want,0,0))<.01:
                raise ValueError(tag)
            if abs(want)>.001:moved+=1
            else:still+=1
    if expected or (root/'result.txt').read_text().strip()!='PASS':
        raise ValueError('incomplete span verification')
    return moved,still

if __name__=='__main__':print(audit(sys.argv[1]))
