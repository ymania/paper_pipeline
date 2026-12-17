"""Independently reconstruct the edit test matrix from AB23."""
from pathlib import Path
import sys,math,collections

def audit(root):
    root=Path(root)
    types={}
    objects=collections.defaultdict(list)
    for line in (root/'program.tsv').read_text().splitlines():
        _,scene,op,key,*args=line.split('\t')
        family=scene+'-'+key
        if op=='DEF' and float(args[3])==1:
            types[family]=(scene,float(args[2]))
        if op=='PUT':
            objects[scene].append(family)
    expected={(fam,name+'-'+str(idx)):(name==fam,1+.1/h if name==fam else 1)
              for fam,(scene,h) in types.items() for idx,name in enumerate(objects[scene],1)}
    linked=controls=0
    for line in (root/'edits.tsv').read_text(encoding='utf-8-sig').splitlines():
        fam,mark,kind,_,actual=line.split('\t')
        match,target=expected.pop((fam,mark))
        if kind!=('linked' if match else 'control') or not math.isclose(float(actual),target,abs_tol=1e-6):
            raise ValueError((fam,mark,actual,target))
        linked+=match
        controls+=not match
    restored={s[9:] for s in (root/'audit.txt').read_text().splitlines() if s.startswith('restored ')}
    if expected or restored!=set(types) or not linked or (root/'result.txt').read_text().strip()!='PASS':
        raise ValueError('incomplete edit audit')
    return len(types),linked,controls

if __name__=='__main__': print(audit(sys.argv[1]))
