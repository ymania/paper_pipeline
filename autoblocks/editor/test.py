import json,struct
from engine import generate
from pathlib import Path
ok=["Building(floors=4,bays=5,width=3*4,depth=8,floor_height=3.6,roof_rise=1.5,x=0,y=0,z=0)","Statue(height=5,shoulders=1.62,hem=1.44,plinth=0.65,x=12)","Bust(height=3.9,head_width=1.05,shoulders=2.1,plinth=1.9,x=16)","Sculpture(height=5.4,bend=0.85,radius=0.28,gap=1.6,x=21)"]
bad=['Building(floors=0)','Building(width=1,width=2)','Bust(plinth=8)','Unknown()','Statue(A=2)','Building(width=open("x"))','Sculpture(height=.1)','Building(w=3)']
for s in ok:
 b=generate(s);n,m=struct.unpack('<ii',b[:8]);assert len(b)==8+n*24+m*12
 assert max(struct.unpack('<%di'%(m*3),b[8+n*24:]))<n
 assert generate(s[:-1]+',A=1)')!=b and generate(s)==b
 Path(s.split('(')[0]+'.block').write_text(s);print(s.split('(')[0],n,m)
for s in bad:
 try:generate(s)
 except ValueError:continue
 raise AssertionError(s)
print('PASS 4 templates; 4 A changes + repeat; 8 rejected')
