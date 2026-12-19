import os,sys,json,shutil,subprocess,hashlib,threading,traceback,queue,uuid,datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from PIL import Image,ImageTk
from collections import Counter
from studio.feedback import experiment,validate,compile_graph
from studio.observe import fuse
from studio.window_audit import audit
from studio.bind import bind

B=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
frozen=hasattr(sys,'_MEIPASS')
samples=B/'f04' if frozen else B.parent/'Journal/V9/input'
views=B/'gaussian' if frozen else B/'output/preview33'
home=Path.home()/'Documents/AutoBIM Studio/Runs'
names=dict(court='庭院',office='办公',frame='框架',apartment='公寓',side='侧入口',blocked='阻断测试')
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def run(j,d):
    p=d/'input.json'
    p.write_text(json.dumps(j,indent=2))
    return experiment(d/'design',p)

def stage(d):
    root=d/'design'
    src=root/'selected.tsv'
    m=read(root/'manifest.json')
    if m['status']!='feasible' or hashlib.sha256(src.read_bytes()).hexdigest()!=m['sha256'][src.name]:
        raise ValueError('方案校验失败')
    dest=d/('Revit-'+uuid.uuid4().hex[:8])
    dest.mkdir()
    shutil.copyfile(src,dest/'scene.tsv')
    for name in ['Launch.ps1','Native.addin','Native.cs']:
        shutil.copyfile(B/('revit/dsl' if not frozen and name=='Native.cs' else 'revit')/name,dest/name)
    return dest

def native(d):
    dest=stage(d)
    cmd=['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(dest/'Launch.ps1')]
    base=Path.home()/'Downloads/YINGYONG/cad/Revit 2024'
    for flag,p in [('-Revit',base/'Revit.exe'),('-Template',base/'Templates/Chinese/DefaultCHSCHS.rte')]:
        if p.is_file():cmd.extend([flag,str(p)])
    with (dest/'launch.log').open('wb') as log:
        subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
    check=next(dest.glob('Check-*'))
    bind(d/'design',check)
    return check/'Scene.rvt'

class Studio:
    def __init__(self,r):
        self.r=r
        self.busy=False
        self.d=None
        self.q=queue.Queue()
        r.title('AutoBIM Studio   /   建筑生成与验证     0.50')
        r.geometry('1120x740')
        r.minsize(960,640)
        r.option_add('*Font','{Microsoft YaHei UI} 10')
        bar=tk.Frame(r,bg='#122639',width=225)
        bar.pack(side='left',fill='y')
        tk.Label(bar,text='AutoBIM   /   Studio',font=('Segoe UI',16,'bold'),fg='white',bg='#122639').pack(padx=22,pady=22)
        self.status=tk.StringVar()
        tk.Label(r,textvariable=self.status,bg='#d7eee9',fg='#133847',anchor='w',padx=16,pady=12).pack(side='bottom',fill='x')
        self.book=ttk.Notebook(r)
        self.book.pack(fill='both',expand=True,padx=12,pady=12)
        self.canvas=tk.Canvas(self.book,bg='white',highlightthickness=0)
        self.editor=tk.Text(self.book,font=('Consolas',11),undo=True)
        self.files=tk.Listbox(self.book,relief='flat')
        for w,label in [(self.canvas,'  工作视图  '),(self.editor,'  参数代码 · JSON  '),(self.files,'  RVT 模型库 · 双击打开  ')]:
            self.book.add(w,text=label)
        self.files.bind('<Double-Button-1>',self.openfile)
        self.editor.bind('<<Modified>>',self.changed)
        self.combo=ttk.Combobox(bar,state='readonly',values=list(names.values()),width=18)
        self.combo.pack(pady=6)
        self.combo.current(0)
        self.combo.bind('<<ComboboxSelected>>',lambda e:self.load(B/'jobs'/(list(names)[self.combo.current()]+'.json')))
        self.btn=[]
        for title,fn in [('导入任务 JSON',self.load),('预览参数修改',self.preview),('生成并分析通行',self.solve),('写入 Revit 2024',self.export),('F04 逐窗审计',self.audit),('高斯多视图融合',self.observe),('选择 RVT 目录',self.library),('打开输出目录',self.folder)]:
            w=tk.Button(bar,text=title,command=lambda f=fn:self.guard(f),bg='#007d75' if fn==self.solve else '#213d53',fg='white',relief='flat',pady=7)
            w.pack(fill='x',padx=16,pady=4)
            self.btn.append(w)
        from studio.lab50 import Lab
        self.lab=Lab(self,B,samples)
        self.base=None
        for p in Path(sys.executable if frozen else __file__).parents:
            loc=p/'Journal/V8/RVT'
            if loc.is_dir():
                self.library(loc)
                break
        self.load(B/'jobs/court.json')
        r.protocol('WM_DELETE_WINDOW',lambda: self.status.set('任务执行中，请等待完成') if self.busy else r.destroy())

    def guard(self,f):
        try:f()
        except Exception as e:messagebox.showerror('操作失败',str(e))

    def library(self,p=None):
        p=p or filedialog.askdirectory()
        if not p:return
        self.base=Path(p)
        self.files.delete(0,'end')
        for f in sorted(self.base.glob('*.rvt')):self.files.insert('end',f.name)
        self.book.select(self.files)
        self.status.set(f'模型库   /   {self.files.size()} 个 RVT   ·   {p}')

    def openfile(self,e):
        if self.files.curselection():self.guard(lambda:os.startfile(self.base/self.files.get(self.files.curselection()[0])))

    def folder(self):
        home.mkdir(parents=True,exist_ok=True)
        os.startfile(self.d or home)

    def changed(self,e):
        if self.editor.edit_modified():
            self.selected=None
            self.editor.edit_modified(False)
            self.status.set('参数已修改，请重新预览或生成')

    def load(self,p=None):
        p=p or filedialog.askopenfilename(filetypes=[('Studio job','*.json')])
        if not p:return
        j=read(Path(p))
        validate(j)
        self.editor.delete('1.0','end')
        self.editor.insert('1.0',json.dumps(j,indent=2,ensure_ascii=False))
        self.editor.edit_modified(False)
        self.selected=None
        self.preview()

    def preview(self):
        j=json.loads(self.editor.get('1.0','end'))
        validate(j)
        self.draw(compile_graph(j['design'])['nodes'],[])
        return j

    def draw(self,n,route):
        c=self.canvas
        self.book.select(c)
        c.delete('all')
        c.update_idletasks()
        z=min(v['z'] for v in n.values() if v['kind']=='Level')
        walls={k:v for k,v in n.items() if v['kind']=='Wall' and n[v['level']]['z']==z}
        x,y=zip(*([w[t] for w in walls.values() for t in ('start','end')]+route))
        scale=min((max(660,c.winfo_width())-145)/max(1,max(x)-min(x)),(max(510,c.winfo_height())-165)/max(1,max(y)-min(y)))
        def pt(a):return (72+(a[0]-min(x))*scale,95+(max(y)-a[1])*scale)
        c.create_text(30,35,text='首层平面    /    XY · m        墙体  深蓝     窗  青色     门  橙色',anchor='w',fill='#19394d')
        for i in range(int(min(x)),int(max(x))+1,2):
            c.create_line(*pt((i,min(y))),*pt((i,max(y))),fill='#e5edef')
            a,b=pt((i,min(y)))
            c.create_text(a,b+24,text=i)
        for i in range(int(min(y)),int(max(y))+1,2):
            c.create_line(*pt((min(x),i)),*pt((max(x),i)),fill='#e5edef')
            a,b=pt((min(x),i))
            c.create_text(a-24,b,text=i)
        for w in walls.values():c.create_line(*pt(w['start']),*pt(w['end']),width=7,fill='#19394d')
        for v in n.values():
            if v['kind'] in ['Window','Door'] and v['host'] in walls:
                w=walls[v['host']]
                a,b=pt(v['xy'])
                dx,dy=[(t-s)*scale*v['width']/2/w['length'] for s,t in zip(w['start'],w['end'])]
                c.create_line(a-dx,b+dy,a+dx,b-dy,width=7,fill='#13b5b0' if v['kind']=='Window' else '#ea8532')
        if len(route)>1:c.create_line(*[v for p in route for v in pt(p)],fill='#c44567',width=3,arrow='last')
        self.status.set(f'全楼场景节点 {len(n)}   /   可在参数代码中修改，预览不代表通行验证通过')

    def task(self,fn,done,d=None):
        self.d=d or home/(datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])
        self.d.mkdir(parents=True,exist_ok=True)
        self.busy=True
        self.combo.configure(state='disabled')
        self.editor.configure(state='disabled')
        for b in self.btn:b.configure(state='disabled')
        self.status.set('执行中，请稍候…')
        def worker():
            try:self.q.put((True,fn(self.d)))
            except Exception:self.q.put((False,traceback.format_exc()))
        def poll():
            if self.q.empty():return self.r.after(100,poll)
            ok,value=self.q.get()
            self.busy=False
            self.combo.configure(state='readonly')
            self.editor.configure(state='normal')
            for b in self.btn:b.configure(state='normal')
            if ok:self.guard(lambda:done(value))
            else:
                (self.d/'error.txt').write_text(value,encoding='utf8')
                self.status.set('执行失败，详见输出目录 error.txt')
                messagebox.showerror('任务失败',value[-450:])
        threading.Thread(target=worker).start()
        self.r.after(100,poll)

    def solve(self):
        j=self.preview()
        self.selected=None
        def done(w):
            if w is None:return self.status.set('无可行入口宽度   /   已禁止本方案导出')
            p=self.d/'design'
            self.draw(read(p/'selected.scene.json')['nodes'],read(p/'trace.json')['events'][2]['agents'][-1]['points'])
            self.selected=self.d
            self.status.set(f'可行入口宽度 {w:.2f} m   /   红线：局部阻挡下最大测试直径路径   ·   可写入 Revit')
        self.task(lambda d:run(j,d),done)

    def export(self):
        if not self.selected:raise ValueError('先生成可行方案')
        if messagebox.askokcancel('Revit 2024','将导出当前 JSON 对应的可行方案，不是观测或库模型。请先关闭 Revit。将临时注册插件，按提示加载一次。'):
            self.task(native,lambda p:self.status.set('回读通过  /  '+str(p)),self.selected)

    def audit(self):
        def done(rows):
            self.book.select(self.canvas)
            c=self.canvas
            c.delete('all')
            counts=Counter()
            for row in rows:
                if not row['native']:continue
                k=row['evidence']
                counts[k]+=1
                x=50+row['left']*.54
                y=65+row['top']*.54
                c.create_rectangle(x,y,x+row['w']*.54,y+row['h']*.54,fill=dict(LOW='#a5b5c4',CHECK='#f19339',SUPPORT='#0a9684')[k],outline='')
            c.create_text(24,25,text='F04   /   影像像素位置    灰：证据不足    橙：复核    青：支持',anchor='w')
            self.status.set(f'{len(rows)} 个候选   /   原生窗 {sum(counts.values())}   ·   {dict(counts)}   /   详见 objects.csv')
        self.task(lambda d:audit(samples,d/'audit'),done)

    def observe(self):
        p=messagebox.askyesnocancel('多视图融合','使用内置预计算高斯样例？选择“否”指定兼容 views.json 的目录。')
        if p is None:return
        src=views if p else filedialog.askdirectory()
        if not src:return
        def done(_):
            d=self.d/'fusion'
            im=Image.open(d/'006.png')
            im.thumbnail((780,520))
            self.im=ImageTk.PhotoImage(im)
            self.book.select(self.canvas)
            self.canvas.delete('all')
            self.canvas.create_image(12,20,image=self.im,anchor='nw')
            self.status.set('窗候选 '+str(len(read(d/'observed.scene.json')['nodes']))+'   /   预计算高斯观测融合，不是 RVT')
        self.task(lambda d:fuse(Path(src),d/'fusion'),done)

def smoke(out):
    out.mkdir(parents=True)
    info={}
    try:
        r=tk.Tk()
        r.withdraw()
        ui=Studio(r)
        r.update()
        info['library']=ui.files.size()
        info['templates']={}
        for k in names:
            ui.load(B/'jobs'/(k+'.json'))
            info['templates'][k]=len(compile_graph(ui.preview()['design'])['nodes'])
        for k in ['court','blocked']:
            d=out/k
            d.mkdir()
            w=run(read(B/'jobs'/(k+'.json')),d)
            info[k]=w
            if k=='court':
                assert w==1.4
                info['tsv']=hashlib.sha256((stage(d)/'scene.tsv').read_bytes()).hexdigest()
                ui.draw(read(d/'design/selected.scene.json')['nodes'],read(d/'design/trace.json')['events'][2]['agents'][-1]['points'])
            else:assert w is None and not (d/'design/selected.tsv').exists()
        rows=audit(samples,out/'audit')
        info['native']=dict(Counter(t['evidence'] for t in rows if t['native']))
        assert len(rows)==73 and sum(info['native'].values())==58
        fuse(views,out/'fusion')
        info['tracks']=len(read(out/'fusion/observed.scene.json')['nodes'])
        assert info['tracks']==10
        from studio.lab50 import reconstruct,learn,gpu
        lab=ui.lab
        lab.building()
        lab.cloud()
        pair=reconstruct(sorted(lab.data.glob('*.JPG'))[::2],out)
        lab.show(*pair,'test')
        info['sparse']=len(pair[0])
        lab.picture(Image.open(learn(samples,out)),'test')
        info['mask_pixels']=int(__import__('numpy').load(out/'prediction.npy').sum())
        if '--gpu' in sys.argv:
            result=gpu(lab.base,out)
            lab.compare(result)
            info['gpu']=read(result/'stats.json')
        r.destroy()
        info['passed']=True
    except Exception:
        info['error']=traceback.format_exc()
    (out/'test.json').write_text(json.dumps(info,indent=2))
    return 0 if info.get('passed') else 1

if __name__=='__main__':
    if sys.argv[1:2]==['--smoke-test']:sys.exit(smoke(Path(sys.argv[2])))
    root=tk.Tk()
    app=Studio(root)
    root.mainloop()
