"""Local demonstrations for Studio. No automatic conversion to engineering units."""
import cv2 as cv
import numpy as np
import json, os, subprocess, sys, zipfile
from pathlib import Path
from PIL import Image, ImageTk
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

def image(p):
    return cv.imdecode(np.fromfile(p,np.uint8),1)

def learn(src,d):
    im=image(src/'F04_3.jpg')
    mask=np.zeros(im.shape[:2],np.uint8)
    for k,v in json.loads((src/'instances.json').read_text()).items():
        if v['host']!='F04':continue
        x,y=v['offset']
        a=image(src/(k+'.png'))[:,:,0]
        mask[y:y+len(a),x:x+a.shape[1]] |= a
    def features(im):
        return np.dstack([im,cv.blur(im,(9,9)),cv.blur(im,(31,31))]).reshape(-1,9).astype('f')/127.5-1
    cv.setRNGSeed(50)
    rng=np.random.default_rng(50)
    y=mask.ravel()>0
    idx=rng.permutation(np.concatenate([rng.choice(np.flatnonzero(y==v),4000) for v in [0,1]]))
    net=cv.ml.ANN_MLP_create()
    net.setLayerSizes(np.array([9,16,8,1],np.int32))
    net.setActivationFunction(cv.ml.ANN_MLP_SIGMOID_SYM)
    net.setTrainMethod(cv.ml.ANN_MLP_RPROP)
    net.setTermCriteria((3,45,.0001))
    if not net.train(features(im)[idx],cv.ml.ROW_SAMPLE,(y[idx]*2.-1).astype('f')[:,None]):
        raise ValueError('ANN training failed')
    net.save(str(d/'network.xml'))
    view=image(src/'F04_9.jpg')
    pred=net.predict(features(view))[1].reshape(mask.shape)>0
    np.save(d/'prediction.npy',pred)
    view[pred]=.5*view[pred]+[100,100,0]
    cv.imencode('.png',view)[1].tofile(d/'mask.png')
    return d/'mask.png'

def reconstruct(paths,d):
    sift=cv.SIFT_create(nfeatures=6500)
    imgs=[]
    for p in paths:
        im=image(p)
        if im is None:raise ValueError(str(p))
        s=min(1,1440/max(im.shape[:2]))
        im=cv.resize(im,None,fx=s,fy=s,interpolation=cv.INTER_AREA)
        imgs.append(im)
    a,b=imgs
    if a.shape!=b.shape:raise ValueError('请选择相同分辨率的重叠视图')
    h,w=a.shape[:2]
    (ka,da),(kb,db)=[sift.detectAndCompute(im,None) for im in imgs]
    if min(len(ka),len(kb))<20:raise ValueError('纹理不足')
    good=[m for m,n in cv.BFMatcher().knnMatch(da,db,k=2) if m.distance<.72*n.distance]
    if len(good)<25:raise ValueError('匹配不足，请更换视角')
    x,y=[np.float64([p.pt for p in pts]) for pts in [[ka[m.queryIdx] for m in good],[kb[m.trainIdx] for m in good]]]
    K=np.array([[.85*w,0,w/2],[0,.85*w,h/2],[0,0,1.]])
    E,inliers=cv.findEssentialMat(x,y,K,method=cv.RANSAC,threshold=1.2,prob=.999)
    if E is None:raise ValueError('位姿求解失败')
    _,R,t,m=cv.recoverPose(E,x,y,K,mask=inliers)
    ok=m.ravel()>0
    if sum(ok)<20:raise ValueError('视差不足，无法三角化')
    P=K@np.eye(3,4)
    Q=K@np.c_[R,t]
    X=cv.triangulatePoints(P,Q,x[ok].T,y[ok].T)
    X=X[:3].T/X[3,:,None]
    keep=np.isfinite(X).all(1)
    for proj,uv in [(P,x[ok]),(Q,y[ok])]:
        a1=np.c_[X,np.ones(len(X))]@proj.T
        keep &= (a1[:,2]>0)&(np.linalg.norm(a1[:,:2]/a1[:,2,None]-uv,axis=1)<2)
    X=X[keep]
    if len(X)<20:raise ValueError('重投影合格点不足')
    u,v=x[ok][keep].astype(int).T
    colors=a[v,u,::-1]
    np.savez(d/'pair.npz',xyz=X,rgb=colors,K=K,R=R,t=t)
    with (d/'relative.ply').open('w') as f:
        f.write('ply\nformat ascii 1.0\ncomment relative units estimated intrinsics\nelement vertex %d\nproperty float x\nproperty float y\nproperty float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n'%len(X))
        np.savetxt(f,np.c_[X,colors],fmt='%.6f %.6f %.6f %d %d %d')
    return X,colors

def gpu(base,d):
    archive=Path.home()/'Pictures/bimdata/FUNES/fullerton-hotel.zip'
    py=base/'paper-reproduction/.venv/Scripts/python.exe'
    if not (py.exists() and archive.exists()):raise ValueError('未找到本机训练环境或酒店原始 ZIP')
    sparse=base/'StudioRelease/cache50/fullerton-hotel/sparse/0'
    sparse.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for k in ['cameras','images','points3D']:
            if not (sparse/(k+'.bin')).exists():
                z.extract('fullerton-hotel/sparse/0/'+k+'.bin',base/'StudioRelease/cache50')
    env=dict(os.environ,PYTHONPATH=str(base/'Journal/Study31/gpu'))
    if hasattr(sys,'_MEIPASS'):
        import ctypes
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    try:
        with (d/'gpu.log').open('wb') as log:
            subprocess.run([str(py),'-m','splatlab.train',str(sparse),str(archive),'DJI_20240805163216_0121_D.JPG',str(d/'trained'),'--steps','64','--width','384','--neighbors','2'],env=env,cwd=base/'research',stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
    finally:
        if hasattr(sys,'_MEIPASS'):ctypes.windll.kernel32.SetDllDirectoryW(sys._MEIPASS)
    return d/'trained'

class Lab:
    def __init__(self,app,B,samples):
        self.app=app
        self.src=samples
        self.data=B/'output/hotel50' if not hasattr(sys,'_MEIPASS') else B/'hotel50'
        self.base=next((p for p in Path(sys.executable if hasattr(sys,'_MEIPASS') else __file__).parents if (p/'research/splatlab/train.py').exists()),None)
        self.tab=ttk.Frame(app.book)
        app.book.add(self.tab,text='  3D 实验室  ')
        for row in [[('酒店照片重建',self.pair),('自选双图',self.pick),('建筑三维',self.building)],[('训练窗分割',self.train),('高斯前后对比',self.compare),('高斯点视图',self.cloud),('本机 GPU 训练',self.fit)]]:
            bar=ttk.Frame(self.tab)
            bar.pack(fill='x')
            for name,fn in row:
                b=ttk.Button(bar,text=name,command=lambda f=fn:app.guard(f))
                b.pack(side='left',padx=3,pady=3)
                app.btn.append(b)
        c=self.c=tk.Canvas(self.tab,bg='#142536',highlightthickness=0)
        c.pack(fill='both',expand=True)
        c.bind('<Button-1>',lambda e:setattr(self,'drag',(e.x,e.y)))
        c.bind('<B1-Motion>',self.move)
        c.bind('<MouseWheel>',self.zoom)
        self.xyz=None
        self.result=self.data
        self.compare()

    def pair(self,paths=None):
        paths=paths or sorted(self.data.glob('*.JPG'))[::2]
        self.app.task(lambda d:reconstruct(paths,d),lambda pair:self.show(*pair,'双图稀疏重建 · 相对尺度'))
    def pick(self):
        paths=filedialog.askopenfilenames(filetypes=[('Photos','*.jpg *.jpeg *.png')])
        if not paths:return
        if len(paths)!=2:raise ValueError('选择两张照片')
        self.pair(paths)
    def train(self):
        self.app.task(lambda d:learn(self.src,d),lambda p:self.picture(Image.open(p),'F04 / 3 号图训练 → 9 号图预测 · 青色为窗候选，同立面伪标签演示'))
    def fit(self):
        if not self.base:raise ValueError('请从本机工作区启动 GPU 训练')
        self.app.task(lambda d:gpu(self.base,d),self.compare)
    def picture(self,im,title):
        self.xyz=None
        self.c.delete('all')
        im.thumbnail((720,400))
        self.img=ImageTk.PhotoImage(im)
        self.c.create_text(20,28,anchor='w',fill='white',text=title)
        self.c.create_image(16,60,image=self.img,anchor='nw')
    def compare(self,path=None):
        if path:self.result=path
        s=json.loads((self.result/'stats.json').read_text())
        pic=Image.new('RGB',(776,216),'#142536')
        for i,k in enumerate(['before','after']):pic.paste(Image.open(self.result/(k+'.png')),(392*i,0))
        self.picture(pic,'富丽敦酒店  /  留出视图     训练前 %.2f dB                 64 步后 %.2f dB'%(s['before']['full_psnr'],s['after']['full_psnr']))
    def cloud(self):
        with np.load(self.result/'scene.npz') as z:self.show(z['xyz'],np.uint8(z['attrs'][:,1:4].clip(0,1)*255),'高斯中心 · 非完整光栅化')
    def building(self):
        from studio.dsl import compile_graph
        n=compile_graph(json.loads(self.app.editor.get('1.0','end'))['design'])['nodes']
        pts=[];colors=[]
        for v in n.values():
            if v['kind'] not in ('Wall','Window','Door'):continue
            wall=v['kind']=='Wall'
            w=v if wall else n[v['host']]
            a,b=np.array(w['start']),np.array(w['end'])
            z=n[w['level']]['z']+v.get('sill',0)
            if not wall:
                delta=(b-a)*v['width']/w['length']/2
                a,b=v['xy']-delta,v['xy']+delta
            corners=np.array([[*a,z],[*b,z],[*b,z+v['height']],[*a,z+v['height']]])
            for i in range(4):
                pts.extend(np.linspace(corners[i],corners[(i+1)%4],60))
                colors.extend([[165,197,215] if wall else [36,222,188]]*60)
        self.show(np.array(pts),np.array(colors),'当前设计 · 墙与洞口轮廓')
    def show(self,X,rgb,label):
        self.app.book.select(self.tab)
        self.c.update_idletasks()
        self.label=label
        x=X-np.median(X,axis=0)
        self.xyz=x/max(1e-6,np.percentile(np.linalg.norm(x,axis=1),95))
        self.rgb=rgb
        self.angle,self.pitch,self.scale=.42,.28,1
        self.render()
    def move(self,e):
        if self.xyz is None or not hasattr(self,'drag'):return
        a,b=self.drag
        self.angle+=(e.x-a)/130
        self.pitch+=(e.y-b)/130
        self.drag=e.x,e.y
        self.render()
    def zoom(self,e):
        self.scale=np.clip(self.scale*1.14**(e.delta/120),.15,15)
        self.render()
    def render(self):
        if self.xyz is None:return
        w,h=max(620,self.c.winfo_width()),max(400,self.c.winfo_height())
        x,y,z=self.xyz.T
        a,b=self.angle,self.pitch
        u=x*np.cos(a)-y*np.sin(a)
        v=x*np.sin(a)+y*np.cos(a)
        depth=v*np.cos(b)-z*np.sin(b)
        xy=np.c_[u,-(v*np.sin(b)+z*np.cos(b))]*min(w,h)*.43*self.scale+[w/2,h/2]
        ix=np.argsort(depth)[::-1]
        i,j=np.rint(xy[ix]).astype(int).T
        valid=(i>=1)&(i<w-1)&(j>=1)&(j<h-1)
        frame=np.full((h,w,3),[20,37,54],np.uint8)
        for dx,dy in [(0,0),(0,1),(1,0),(1,1)]:frame[j[valid]+dy,i[valid]+dx]=self.rgb[ix[valid]]
        self.img=ImageTk.PhotoImage(Image.fromarray(frame))
        self.c.delete('all')
        self.c.create_image(0,0,image=self.img,anchor='nw')
        self.c.create_text(15,20,text=self.label+'   /   %d 点     拖动旋转 · 滚轮缩放'%len(x),fill='white',anchor='w')
