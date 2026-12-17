"""Reference-plane measurements; NOT metric SfM."""
import argparse, hashlib, json, zipfile
from pathlib import Path
import cv2 as cv
import numpy as np

SIZE=(1960,1104)
HERE=Path(__file__).resolve().parent

def require(ok,msg):
    if not ok: raise ValueError(msg)

def register(ref,img,roi):
    x,y,r,b=roi
    mask=np.zeros_like(ref)
    mask[y:b,x:r]=255
    sift=cv.SIFT_create(nfeatures=4500)
    a,d=sift.detectAndCompute(img,None)
    c,e=sift.detectAndCompute(ref,mask)
    require(d is not None and e is not None and len(e)>1,'no features')
    pairs=[m for m,n in cv.BFMatcher().knnMatch(d,e,k=2) if m.distance<.73*n.distance]
    require(len(pairs)>=24,'few matches')
    p=np.float32([a[m.queryIdx].pt for m in pairs])
    q=np.float32([c[m.trainIdx].pt for m in pairs])
    H,valid=cv.findHomography(p,q,cv.RANSAC,3.)
    require(H is not None,'no homography')
    ok=valid.ravel()>0
    coverage=cv.contourArea(cv.convexHull(q[ok]))/((r-x)*(b-y))
    require(ok.sum()>=20 and ok.mean()>.25 and coverage>.12,'weak registration')
    warp=cv.warpPerspective(img,H,SIZE,borderValue=127)
    support=cv.warpPerspective(np.ones_like(img),H,SIZE)
    require(support[y:b,x:r].mean()>.96,'partial view')
    return warp,dict(inliers=int(ok.sum()),coverage=coverage,homography=H.tolist())

def eaves(g,cfg):
    edge=-cv.Sobel(g,cv.CV_32F,0,1)
    x=cfg['center']
    bands=[]
    for hint in cfg['bands']:
        scores=edge[hint-17:hint+18,x-155:x+155].mean(1)
        require(scores.max()>45,'weak eave')
        y=int(hint-17+scores.argmax())
        # Follow bent eaves by taking the strongest local darkening near the ridge.
        strip=g[y-21:y+15].astype('f4')
        mean=cv.boxFilter(strip,-1,(23,9))
        contrast=(mean[:-13]-mean[13:]).max(0)
        span=min(x,len(contrast)-x-1)
        paired=np.minimum(contrast[x:x+span],contrast[x:x-span:-1])
        active=cv.morphologyEx((paired>60).astype('uint8')[None],cv.MORPH_CLOSE,np.ones((1,23),np.uint8))
        _,labels,stats,_=cv.connectedComponentsWithStats(active)
        i=labels[0,0]
        half=int(stats[i,2])
        w=half*2
        l=x-half
        require(i and 320<w<850,'unreliable eave span '+str((l,w)))
        bands.append([l,y,w])
    if cfg.get("widen_downward"):
        require(all(a[2]<=b[2] for a,b in zip(bands,bands[1:])),"violates case width prior")
    return [b[2] for b in bands]+np.diff([b[1] for b in bands]).tolist(),bands

def dome(g,cfg):
    a=np.arange(360)*np.pi/180
    r=np.arange(*cfg['radius'])[:,None]
    dx=(r*np.cos(a)).astype('f4');dy=(r*np.sin(a)).astype('f4')
    x,y=cfg['center']
    candidates=[]
    for u in range(x-24,x+25,4):
        for v in range(y-24,y+25,4):
            ring=cv.remap(g,u+dx,v+dy,cv.INTER_LINEAR).astype('f4')
            s=np.median(abs(ring[6:]-ring[:-6]),axis=1)
            candidates.append((float(s.max()),u,v,int(s.argmax()+r[0,0]+3)))
    best=max(candidates)
    require(best[0]>12,'weak circle')
    return [best[-1]],best

def consensus(values):
    a=np.array(values,float)
    require(len(a)>=3 and np.isfinite(a).all() and (a>0).all(),'need 3 valid views')
    mid=np.median(a,0)
    ok=(np.abs(a/mid-1)<=.08).all(1)
    require(ok.sum()>=3 and ok.sum()>len(a)/2,'inconsistent views')
    return np.median(a[ok],0),ok

def process(cfg,root):
    archive=cfg['archive']
    rows=[]
    with zipfile.ZipFile(root/(archive+'.zip')) as z:
        names=sorted(n for n in z.namelist() if n.startswith(archive+'/images/') and n.lower().endswith(('.jpg','.jpeg')))
        anchor=names.index(archive+'/images/'+cfg['anchor'])
        for step in [0,-1,1,-2,2,-3,3]:
            if not 0<=anchor+step<len(names):continue
            name=names[anchor+step];raw=z.read(name)
            row=dict(file=name,sha256=hashlib.sha256(raw).hexdigest());rows.append(row)
            img=cv.imdecode(np.frombuffer(raw,np.uint8),0)
            require(img is not None,'decode')
            img=cv.resize(img,SIZE,interpolation=cv.INTER_AREA)
            if not step:ref=img
            try:
                if step:img,row['registration']=register(ref,img,cfg['roi'])
                row['px'],row['measurement']={'eaves':eaves,'dome':dome}[cfg['method']](img,cfg)
            except ValueError as err:row['reject']=str(err)
            print(name.split('/')[-1],row.get('px',row.get('reject')),flush=True)
    return rows

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--root',type=Path,default=Path.home()/'Pictures/bimdata/FUNES')
    from . import blocks as engine
    parser.add_argument("--config",type=Path,default=HERE/"scenes.json")
    parser.add_argument("--solver",choices=["median","joint"],default="joint")
    args=parser.parse_args()
    args.output.mkdir(exist_ok=False)
    scenes=json.loads(args.config.read_text(encoding="utf-8-sig"))
    engine.validate(scenes)
    results=[]
    for c in scenes:
        cv.setRNGSeed(21)
        results.append(dict(config=c,views=process(c,args.root)))
    lines=[]
    try:
        for item in results:
            good=[v for v in item['views'] if 'px' in v]
            mid,keep=consensus([v['px'] for v in good])
            for v,k in zip(good,keep):v['accepted']=bool(k)
            scale=item['config']['assumed_m_per_px']
            require(np.isfinite(scale) and scale>0,'scale')
            item['solver']=args.solver
            if args.solver=='joint':
                from .solver import fit
                accepted=[v for v in good if v['accepted']]
                c=item['config']
                order=len(c['bands']) if c.get('widen_downward') and c['method']=='eaves' else 0
                mid,report=fit([v['px'] for v in accepted],order)
                report['sources']=[v['sha256'] for v in accepted]
                item['joint']=report
            item['trial_m']=(mid*scale).tolist()
            lines.extend(engine.compile_scene(item['config'],item['trial_m']))
    finally:
        (args.output/'evidence.json').write_text(json.dumps(results,indent=2,allow_nan=False))
    from .grid import spans
    (args.output/'grid.tsv').write_text('\n'.join(spans(lines)))
    from . import topology as support
    (args.output/'links.tsv').write_text(support.emit(lines))
    (args.output/'program.tsv').write_text('\n'.join(lines))

if __name__=='__main__':main()
