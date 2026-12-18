from pathlib import Path
import cv2 as cv,numpy as np,json

def detect(img,offset):
    gray=cv.cvtColor(img,cv.COLOR_BGR2GRAY)
    dark=cv.adaptiveThreshold(gray,255,cv.ADAPTIVE_THRESH_GAUSSIAN_C,cv.THRESH_BINARY_INV,11,offset)
    boxes=[]
    for c in cv.findContours(dark,cv.RETR_LIST,cv.CHAIN_APPROX_SIMPLE)[0]:
        x,y,w,h=cv.boundingRect(c)
        if not (2<=w<=16 and 7<=h<=40 and 1.35<h/w<7):continue
        if cv.contourArea(c)<.37*w*h:continue
        if gray[y:y+h,x:x+w].mean()>162:continue
        boxes.append(np.array([x+w/2,y+h/2,w,h]))
    return boxes
def groups(img):
    panes=[]
    for offset in [12,7,4,18]:
        for b in detect(img,offset):
            if not any(abs(b[0]-a[0])<.55*max(a[2],b[2]) and abs(b[1]-a[1])<.4*max(a[3],b[3]) for a in panes):
                panes.append(b)
    for a in sorted(panes,key=lambda b:b[0]):
        if not any(a is x for x in panes):continue
        row=[a]
        while True:
            x,y,w,h=row[-1]
            options=[]
            for b in panes:
                dx,dy=b[:2]-[x,y]
                if .6*w<dx<1.95*max(w,b[2])+1 and abs(dy)<.42*h and .61<b[3]/h<1.65 and .46<b[2]/w<2.2:
                    options.append(b)
            if not options:break
            row.append(min(options,key=lambda b:b[0]))
        if len(row)<2:continue
        panes=[a for a in panes if not any(a is b for b in row)]
        x,y,w,h=np.array(row).T
        slope=np.polyfit(x,y,1)[0]
        if abs(slope)>.68:continue
        left,right=min(x-w/2),max(x+w/2)
        u=np.array([left,right,right,left])
        v=y.mean()+slope*(u-x.mean())+np.median(h)*np.array([-.5,-.5,.5,.5])
        yield np.stack([u,v],axis=1),len(row)

def camera(v,w,h):
    if v['model']!='PINHOLE':raise ValueError('requires rectified pinhole views')
    fx,fy,cx,cy=v['params']
    sx,sy=w/v['width'],h/v['height']
    K=np.array([[fx*sx,0,cx*sx-.5],[0,fy*sy,cy*sy-.5],[0,0,1]])
    return K@np.column_stack([v['R'],v['t']])

def project(P,X):
    a=P[:,:3]@X+P[:,3]
    return a[:2]/a[2],a[2]

def lift(P,poly,d):
    x,y=np.rint(poly.mean(0)).astype(int)
    mask=np.zeros_like(d['alpha'],np.uint8)
    cv.fillConvexPoly(mask,np.rint(poly).astype(np.int32),1)
    good=(mask>0)&(d['alpha']>.65)&(d['depth_std']<.055*d['depth'])
    if good.sum()<10:return
    z=np.median(d['depth'][good])
    if not z>0:return
    Y,X=np.where(good & (np.abs(d['depth']-z)<.04*z))
    if len(X)<10:return
    D=np.c_[X,Y,np.ones(len(X))]
    inv=np.linalg.inv(P[:,:3])
    points=(D*d['depth'][Y,X,None]-P[:,3])@inv.T
    c=points.mean(0)
    normal=np.linalg.svd(points-c,full_matrices=False)[2][-1]
    origin=-inv@P[:,3]
    rays=np.c_[poly,np.ones(4)]@inv.T
    ranges=(c-origin)@normal/(rays@normal+1e-12)
    if not np.all(abs(ranges-z)<.1*z):return
    return origin+rays*ranges[:,None]

def run(root,out):
    views=json.loads((root/'views.json').read_text())['views']
    images=[];cams=[];obs=[]
    for j,v in enumerate(views):
        im=cv.imdecode(np.fromfile(root/f'{j:03}.png',np.uint8),1)
        images.append(im)
        P=camera(v,im.shape[1],im.shape[0]);cams.append(P)
        with np.load(root/f'{j:03}.npz') as f:d=dict(f)
        for poly,n in groups(im):
            Q=lift(P,poly,d)
            if Q is None:continue
            obs.append((j,poly,Q,n))
    def distance(a,b):
        j,p,Q,n=a;k,r,S,m=b
        uv,z=project(cams[k],Q.mean(0))
        depth=project(cams[k],S.mean(0))[1]
        if z<=0 or abs(z-depth)>.05*depth:return np.inf
        return np.linalg.norm(uv-r.mean(0))
    original=[im.copy() for im in images]
    tracks=[]
    for a in sorted(obs,key=lambda o:-o[3]):
        choices=[]
        for idx,t in enumerate(tracks):
            if any(a[0]==b[0] for b in t):continue
            err=max(max(distance(a,b),distance(b,a)) for b in t)
            if err<6:choices.append((err,idx))
        if choices:tracks[min(choices)[1]].append(a)
        else:tracks.append([a])
    records=[];review=[]
    for t in sorted(tracks,key=len,reverse=True):
        if len(t)<3:continue
        Q=np.median([a[2] for a in t],0)
        lengths=np.linalg.norm(Q-np.roll(Q,1,axis=0),axis=1)
        idx=len(records)+1
        errs=[np.linalg.norm(project(cams[j],Q.mean(0))[0]-p.mean(0)) for j,p,_,_ in t]
        if max(errs)>6:continue
        widths=[];warm=[]
        for j,poly,corners,_ in t:
            widths.append(np.linalg.norm(corners[1]-corners[0]))
            mask=np.zeros(images[j].shape[:2],np.uint8)
            cv.fillConvexPoly(mask,poly.astype(np.int32),1)
            b,g,r=original[j][mask>0].astype(float).T
            warm.append(float(np.mean((r-b>35)&(r>g))))
        spread=float(np.median(abs(np.array(widths)-np.median(widths)))/np.median(widths))
        reasons=[]
        if len(t)<5:reasons.append('few views')
        if np.median(warm)>.15:reasons.append('warm foreground')
        if spread>.2:reasons.append('unstable width')
        rec=dict(width_mad_ratio=spread,flags=reasons,id=idx,views=[a[0] for a in t],corners=Q.tolist(),center=Q.mean(0).tolist(),
             width=float(lengths[1::2].mean()),height=float(lengths[::2].mean()),max_error_px=float(max(errs)))
        if reasons:
            rec['id']='R'+str(len(review)+1)
            review.append(rec)
            continue
        records.append(rec)
        for j,p,_,_ in t:
            cv.polylines(images[j],[p.astype(np.int32)],True,(0,255,255),1,cv.LINE_AA)
            cv.putText(images[j],str(idx),tuple(p[0].astype(int)),cv.FONT_HERSHEY_SIMPLEX,.4,(0,255,255),1)
    out.mkdir(parents=True,exist_ok=False)
    for j,im in enumerate(images):cv.imencode('.png',im)[1].tofile(out/f'{j:03}.png')
    result=dict(units='COLMAP scene units',observations=len(obs),tracks=len(tracks),candidates=records,review=review)
    (out/'windows.json').write_text(json.dumps(result,indent=2))
    print(len(review),len(obs),len(tracks),len(records),[len(r['views']) for r in records])
if __name__=='__main__':
    import sys
    run(Path(sys.argv[1]),Path(sys.argv[2]))
