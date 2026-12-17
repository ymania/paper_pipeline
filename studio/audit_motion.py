from pathlib import Path
import sys
from collections import Counter
p=Path(sys.argv[1])
read=lambda f:[r.split('\t') for r in (p/f).read_text().splitlines()]
links=read('links.tsv')
counts=Counter()
exp={}
for _,scene,op,k,*_rest in read('program.tsv'):
    if op!='PUT':continue
    counts[scene]+=1
    tag=f'{scene}-{k}-{counts[scene]}'
    terms=next((r[4:] for r in links if r[2]==tag and r[1]=='Z'),[])
    for driver in {r[4] for r in links if r[:2]==[scene,'H']}:
        exp[driver,tag]=terms.count(driver)*100
result=Counter()
for key,tag,want,actual in read('motion.tsv'):
    target=exp.pop((key,tag))
    if not abs(float(actual)-target)<.01:raise ValueError(tag)
    result['moved' if target else 'stationary']+=1
if exp or (p/'result.txt').read_text().strip()!='PASS':raise ValueError('partial')
print(result)
