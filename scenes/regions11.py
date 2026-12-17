"""Proposal only: dark connected rectangles consistent across rectifications."""
from pathlib import Path
import numpy as np
import cv2,json,sys

def detect(im):
    g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    valid=cv2.erode((cv2.blur(g,(15,15))>3).astype('u1'),np.ones((7,7),'u1'))
    g=cv2.GaussianBlur(g,(5,5),1)
    for t in (55,75,95,115):
        mask=cv2.morphologyEx(((g<t)&(valid>0)).astype('u1'),cv2.MORPH_CLOSE,np.ones((5,5),'u1'))
        for x,y,w,h,a in cv2.connectedComponentsWithStats(mask)[2][1:]:
            if not (15<=w<=105 and 24<=h<=85 and .38<w/h<2.2 and a>.57*w*h):continue
            if x<4 or y<4 or x+w+4>=g.shape[1] or y+h+4>=len(g):continue
            if valid[y-3:y+h+3,x-3:x+w+3].mean()<.99:continue
            inside=g[y:y+h,x:x+w].mean()
            edges=[g[y:y+h,x-4:x],g[y:y+h,x+w:x+w+4],g[y-4:y,x:x+w],g[y+h:y+h+4,x:x+w]]
            if sum(e.mean()>inside+15 for e in edges)>=3:yield np.array([x,y,w,h],float)

def overlap(a,b):
    area=np.maximum(0,np.minimum(a[:2]+a[2:],b[:2]+b[2:])-np.maximum(a[:2],b[:2])).prod()
    return area/(a[2:].prod()+b[2:].prod()-area)

def run(root):
    planes=json.loads((root/'planes.json').read_text())
    rows=[];html='<meta charset=utf-8><title>Shangsha 11</title><style>body{font:16px sans-serif;color:black}svg{width:48%}rect{stroke:#00ffe8;stroke-width:2;fill:none}</style><h1>Shangsha / 8 surface candidates</h1>Multi-view dark rectangles, not verified windows. Black borders: no image coverage.'
    obj=[]
    for p in planes:
        groups=[]
        for v in p['views']:
            for b in detect(cv2.imread(str(root/v['file']))):
                group=next((q for q in groups if overlap(np.median(list(q.values()),0),b)>.48),None)
                if group is None:group={};groups.append(group)
                group.setdefault(v['photo'],b)
        groups=sorted(groups,key=len,reverse=True)
        boxes=[]
        def face(x,y,w,h,tag):
            obj.append('g '+tag)
            for i,j in [(x,y),(x+w,y),(x+w,y+h),(x,y+h)]:
                point=np.array(p['origin'])+np.array(p['right'])*i/32-np.array(p['up'])*j/32
                obj.append('v '+' '.join(map(str,point)))
            obj.append('l -4 -3 -2 -1 -4' if '-R' in tag else 'f -4 -1 -2 -3')
        W,H=p['size'];face(0,0,W,H,p['id'])
        for q in groups:
            if len(q)<2:continue
            b=np.median(list(q.values()),0)
            if any(overlap(b,k)>.35 for k in boxes):continue
            boxes.append(b);tag=p['id']+'-R'+str(len(boxes))
            face(*b,tag)
            rows.append(dict(id=tag,host=p['id'],bbox_px=b.tolist(),approx_wh_m=(b[2:]/32).tolist(),sources=list(q)))
        print(p['id'],len(boxes),sum(len(q)>=3 for q in groups))
        html+=f"<h2>{p['id']} / {len(boxes)} candidates</h2>"
        for v in p['views']:
            html+=f"""<svg viewBox="0 0 {W} {H}"><image href="{v['file']}" width="{W}" height="{H}"/>"""
            for row in rows:
                if row['host']==p['id'] and v['photo'] in row['sources']:
                    x,y,w,h=row['bbox_px']
                    html+=f'<rect x="{x}" y="{y}" width="{w}" height="{h}"><title>{row["id"]}</title></rect>'
            html+='</svg>'
    (root/'regions.json').write_text(json.dumps(rows,indent=2))
    (root/'index.html').write_text(html,encoding='utf8')
    (root/'surfaces.obj').write_text('\n'.join(obj)+'\n')
    print('total',len(rows),'3+',sum(len(r['sources'])>=3 for r in rows))
if __name__=='__main__':run(Path(sys.argv[1]))
