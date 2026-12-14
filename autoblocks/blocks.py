"""Editable procedural blocks. Units: metres. Every call returns vertices and triangles."""
from math import sin,cos,pi
class Mesh:
 def __init__(self): self.v=[];self.f=[]
 def loft(self,rings):
  n=len(rings[0]);i=len(self.v)
  for j,ring in enumerate(rings):
   self.v.extend(ring)
   if j:
    for k in range(n):
     a=i+(j-1)*n+k;b=i+(j-1)*n+(k+1)%n
     self.f.extend([(a,b,b+n),(a,b+n,a+n)])
  h=i+(len(rings)-1)*n
  for k in range(1,n-1):self.f.extend([(i,i+k+1,i+k),(h,h+k,h+k+1)])
 def box(self,x,y,z,w,d,h):
  self.loft([[(x+u*w/2,y+v*d/2,t) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]] for t in [z,z+h]])
 def oval(self,rows):
  self.loft([[(x+w*cos(i*pi/16)/2,y+d*sin(i*pi/16)/2,z) for i in range(32)] for z,w,d,x,y in rows])

def Building(A,B,C,floors,floor_height,width,depth,roof_rise,bays):
 m=Mesh();w=width*(1+.16*A);h=floor_height*(1+.22*B);z=floors*h
 m.box(0,0,0,w,depth,z)
 for j in range(floors):
  m.box(0,0,h*j,w+.12,depth+.12,.08)
  for i in range(bays):
   for side in [-1,1]:m.box(w*((i+.5)/bays-.5),side*depth/2,h*(j+.24),w/bays*.61,.14,h*.56)
 m.loft([[(x*u,y*v,t) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]] for u,v,t in [(w/2+.2,depth/2+.2,z),(w/2+.2,.04,z+roof_rise*(1+.45*C))]])
 return m

def figure(h,p,head,shoulder,hem,bust):
 m=Mesh();m.box(0,0,0,1.72,1.36,.16);m.box(0,0,.16,1.4,1.1,p-.16)
 t=h-p;neck=.49 if bust else .78
 shape=[(0,hem,.82),(.26*neck,.86*hem,.76),(.74*neck,shoulder,.89),(.87*neck,shoulder*.90,.78),(neck,.52*head,.57*head)]
 m.oval([(p+t*r,w,d,0,0) for r,w,d in shape])
 m.oval([(p+t*(neck+(1-neck)*r),head*w,head*w*.93,0,-.04) for r,w in [(0,.51),(.22,.87),(.6,1),(.83,.91),(.96,.56),(1,.2)]])
 m.oval([(p+t*(neck+(1-neck)*r),head*w,head*w,0,-head*.45) for r,w in [(.29,.13),(.36,.22),(.60,.06)]])
 return m

def Statue(A,B,C,height,shoulders,hem,plinth):
 return figure(height*(1+.12*C),plinth,.79,shoulders*(1+.25*A),hem*(1+.3*B),False)
def Bust(A,B,C,height,head_width,shoulders,plinth):
 return figure(height+plinth*.23*C,plinth*(1+.23*C),head_width*(1+.2*A),shoulders*(1+.23*B),1.18,True)
def Sculpture(A,B,C,height,bend,radius,gap):
 m=Mesh();m.box(0,0,0,3.5,2,.32);m.box(0,0,.32,3.1,1.65,.22)
 for side in [-1,1]:
  rows=[]
  for j in range(41):
   t=j/40;x=side*gap/2*cos(t*pi)+bend*(1+.5*A)*sin(t*pi);y=side*.56*sin(t*pi)
   w=2*radius*(1+.35*B)*(1+.25*cos(2*pi*t))
   rows.append((.54+(height-.54)*(1+.16*C)*t,w,w,x,y))
  m.oval(rows)
 return m
blocks={'building':Building,'statue':Statue,'road2':Bust,'sculpture2':Sculpture}
