"""Procedural apartment envelope: metric boxes, host graph, OBJ and orbit ground truth."""
import json, argparse, math
from pathlib import Path
import numpy as np
import cv2

COLORS={'wall':'e7ddca','band':'a3a9a9','glass':'346781','door':'98603e',
        'slab':'c8c5b9','roof':'586a74','rail':'34434b','frame':'faf7eb',
        'balcony':'c69164','ground':'85a790','path':'d3c6aa'}
DEFAULT=dict(floors=6,cols=5,side=3,bay=3.6,rise=3.2,width=1.95,height=1.65,sill=.85)

def build(p):
    N,A,B=(p[k] for k in ('floors','cols','side'))
    b,h,w,t,z=(p[k] for k in ('bay','rise','width','height','sill'))
    if not (all(type(n)==int and n>=1 for n in (N,A,B)) and A>=3 and
            b>2 and h>2.7 and .6<w<b-.45 and z>.25 and t>.5 and z+t<h-.25):
        raise ValueError('Invalid bay, storey or window clearance')
    W,D=A*b,B*b
    items=[]
    overrides=dict(p.get("window_widths",{}))
    def item(kind,host=0,**attrs):
        q=dict(id=len(items)+1,kind=kind,host=host,boxes=[],**attrs)
        items.append(q)
        return q
    def box(q,mat,x,y,u,r,s,v):
        if not (r>x and s>y and v>u):raise ValueError((q['id'],mat))
        q['boxes'].append([mat,[x,y,u],[r,s,v]])
    box(item('site'),'ground',-6,-6,-.35,W+6,D+6,-.18)
    box(item('walk'),'path',A//2*b,-6,-.18,(A//2+1)*b,0,0)
    for i in range(N):
        base=i*h
        slab=item('floor',level=i)
        box(slab,'slab',0,0,base-.18,W,D,base)
        for side,count in enumerate([A,B,A,B]):
            wall=item('wall',slab['id'],level=i,side=side)
            def part(q,m,x,y,u,r,s,v):
                # local y is inward. Trim return walls at corners.
                if side==0:xy=x,y,r,s
                elif side==1:xy=W-s,x,W-y,r
                elif side==2:xy=W-r,D-s,W-x,D-y
                else:xy=y,D-r,s,D-x
                X,Y,R,S=xy
                box(q,m,X,Y,base+u,R,S,base+v)
            left=.2 if side%2 else 0.
            right=count*b-left
            part(wall,'band',left,0,h-.18,right,.2,h)
            # Floor slabs carry the perimeter band; keep their volumes separate.
            for j in range(count):
                entry=i==0 and side==0 and j==A//2
                balcony=i>0 and side==0 and j in (0,count-1)
                door=entry or balcony
                slot=f"L{i}-S{side}-B{j}"
                width=1.5 if door else overrides.pop(slot,w)
                if not .6<width<b-.45:raise ValueError('Invalid width at '+slot)
                l=(j+.5)*b-width/2;r=l+width
                low=0 if door else z;high=2.35 if door else z+t
                part(wall,'wall',left,0,0,l,.2,h-.18)
                if low:part(wall,'wall',l,0,0,r,.2,low)
                part(wall,'wall',l,0,high,r,.2,h-.18)
                left=r
                opening=item('door' if door else 'window',wall['id'],slot=slot,bay=j,width=width,height=high-low,sill=low)
                part(opening,'door' if entry else 'glass',l,.08,low,r,.12,high)
                for a in (l,(r+l)/2-.035,r-.07):
                    part(opening,'frame',a,.03,low,a+.07,.08,high)
                for a in (low,high-.07):
                    part(opening,'frame',l,.01,a,r,.03,a+.07)
                if balcony:
                    deck=item('balcony',slab['id'],access=opening['id'])
                    x=j*b+.15;y=x+b-.30
                    part(deck,'balcony',x,-1.4,-.18,y,0,0)
                    part(deck,'rail',x,-1.4,.98,y,-1.34,1.05)
                    for a in np.linspace(x,y-.05,10):
                        part(deck,'rail',float(a),-1.4,0,float(a)+.05,-1.34,.98)
                    for a in (x,y-.05):
                        part(deck,'rail',a,-1.34,0,a+.05,0,1.05)
            part(wall,'wall',left,0,0,right,.2,h-.18)
        # slab at floor zero has full footprint; other slabs meet bands on the inside.
        if i:slab['boxes'][0]=['slab',[.2,.2,base-.18],[W-.2,D-.2,base]]
    roof=item('roof',level=N)
    H=N*h
    box(roof,'roof',-.35,-.35,H,W+.35,D+.35,H+.27)
    box(roof,'band',W*.34,D*.3,H+.27,W*.66,D*.7,H+2.1)
    box(roof,'roof',W*.33,D*.29,H+2.1,W*.67,D*.71,H+2.28)
    if overrides:raise ValueError("Unknown or non-window slots: "+str(list(overrides)))
    return items

def faces(items):
    for q in items:
        for m,lo,hi in q['boxes']:
            for k in range(3):
                for s in (0,1):
                    pts=[]
                    for a,b in [(0,0),(1,0),(1,1),(0,1)]:
                        v=lo.copy()
                        for j,f in enumerate([s,a,b]):v[(k+j)%3]=(lo,hi)[f][(k+j)%3]
                        pts.append(v)
                    yield q,m,np.array(pts if s else pts[::-1],float),np.eye(3)[k]*(2*s-1)

def render(geometry,c,R,f,W=800,H=640):
    depth=np.full((H,W),np.inf)
    ids=np.zeros((H,W),np.int32)
    normal=np.zeros((H,W,3),np.int8)
    rgb=np.full((H,W,3),236,'u1')
    for obj,mat,pts,n in geometry:
        if (c-pts[0])@n<=0:continue
        v=(pts-c)@R.T
        assert v[:,2].min()>0
        xy=f*v[:,:2]/v[:,2:]+[W/2,H/2]
        l,t=np.maximum(0,np.floor(xy.min(0)).astype(int))
        r,b=np.minimum([W,H],np.ceil(xy.max(0)).astype(int))
        if r<=l or b<=t:continue
        k=int(np.argmax(abs(n)))
        y,x=np.ogrid[t:b,l:r]
        def ray(j):return R[2,j]+((x+.5-W/2)*R[0,j]+(y+.5-H/2)*R[1,j])/f
        denom=ray(k)
        z=(pts[0,k]-c[k])/np.where(abs(denom)<1e-10,1e-10,denom)
        area=np.s_[t:b,l:r]
        ok=(z>0)&(z<depth[area])
        for j in range(3):
            if j==k:continue
            a=c[j]+z*ray(j)
            ok&=(a>=pts[:,j].min()-1e-8)&(a<=pts[:,j].max()+1e-8)
        depth[area][ok]=z[ok];ids[area][ok]=obj['id'];normal[area][ok]=n
        rgb[area][ok]=np.array(list(bytes.fromhex(COLORS[mat])))*(.72+.28*max(0,n@[-.55,-.75,.9]))
    depth[ids==0]=0
    return rgb,ids,depth.astype('f4'),normal

def generate(out,p,views):
    if views<1:raise ValueError('No cameras')
    items=build(p);geometry=list(faces(items));out.mkdir(parents=True,exist_ok=False)
    with open(out/'model.obj','w') as fp:
        fp.write('mtllib model.mtl\n')
        for j,(o,m,pts,n) in enumerate(geometry):
            fp.write(f"g {o['kind']}_{o['id']}\nusemtl {m}\n")
            for v in pts:print('v',*v,file=fp)
            print('f',*range(4*j+1,4*j+5),file=fp)
    with open(out/'model.mtl','w') as fp:
        for m,col in COLORS.items():print('newmtl',m,'\nKd',*(np.array(list(bytes.fromhex(col)))/255),file=fp)
    classes=['background']+sorted(set(o['kind'] for o in items))
    lookup=np.array([0]+[classes.index(o['kind']) for o in items],'u1')
    size=np.array([p['cols']*p['bay'],p['side']*p['bay'],p['floors']*p['rise']+2.28])
    center=size/2;radius=np.linalg.norm(size)*1.5;poses=[]
    for i in range(views):
        a=2*math.pi*i/views+.42
        c=center+radius*np.array([math.sin(a),-math.cos(a),.42+.22*math.sin(2*a)])
        z=center-c;z/=np.linalg.norm(z);x=np.cross(z,[0,0,1]);x/=np.linalg.norm(x)
        R=np.stack([x,np.cross(z,x),z])
        rgb,ids,d,n=render(geometry,c,R,800)
        stem=f'view{i:02}'
        assert cv2.imwrite(str(out/(stem+'.png')),rgb[:,:,::-1])
        np.savez_compressed(out/(stem+'.npz'),instance=ids,semantic=lookup[ids],depth=d,normal=n)
        poses.append(dict(key=stem,C=c.tolist(),R=R.tolist(),visible=np.unique(ids[ids>0]).tolist()))
    (out/'scene.json').write_text(json.dumps(dict(unit='m',parameters=p,classes=classes,objects=items,views=poses,K=[[800,0,400],[0,800,320],[0,0,1]]),indent=1))
    print(len(items),'objects',len(geometry),'faces',views,'views')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('out',type=Path);a.add_argument('--config',type=Path);a.add_argument('--views',type=int,default=8)
    args=a.parse_args();generate(args.out,{**DEFAULT,**(json.loads(args.config.read_text(encoding='utf-8-sig')) if args.config else {})},args.views)
