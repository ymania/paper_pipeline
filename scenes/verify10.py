"""Independent reprojection from indexed local points, without loading photographs."""
from evidence10 import Path,json,sys,np,sqlite3,check

def verify(folder):
    db=sqlite3.connect((folder/'index.sqlite').resolve().as_uri()+'?mode=ro',uri=True)
    check(db.execute('pragma integrity_check').fetchone()==('ok',),'sqlite')
    check(not db.execute('pragma foreign_key_check').fetchall(),'foreign keys')
    m=json.loads(db.execute("select transform from frames where project='s01'").fetchone()[0])
    rows=db.execute('select image,point,x,y,z,u,v from observations join points on points.id=observations.point order by image').fetchall()
    data=np.array(rows);errors=[];views=[]
    support=[i for i, in db.execute('select point from support')]
    for i,name,cal in db.execute('select id,name,calibration from cameras'):
        c=json.loads(cal);check(c['model']=='SIMPLE_RADIAL','camera model')
        lo,hi=np.searchsorted(data[:,0],[i,i+1]);q=data[lo:hi]
        X=q[:,2:5]@np.array(m['rotation_row']).T/m['scale']+m['origin']
        xyz=X@np.array(c['R']).T+c['t']
        check((xyz[:,2]>0).all(),'behind camera')
        uv=xyz[:,:2]/xyz[:,2:]
        f,cx,cy,k=c['params']
        pred=uv*(1+k*(uv**2).sum(1,keepdims=True))*f+[cx,cy]
        e=np.linalg.norm(pred-q[:,5:7],axis=1)
        errors.extend(e.tolist())
        mask=np.isin(q[:,1],support)
        if mask.any():
            pts=np.column_stack([q[:,1],q[:,5:7],pred,e])[mask]
            views.append(dict(name=name,w=c['width'],h=c['height'],pts=pts.round(4).tolist()))
    db.close()
    views.sort(key=lambda v:-len(v['pts']))
    stats=dict(n=len(errors),mean=float(np.mean(errors)),p95=float(np.percentile(errors,95)),patch_views=len(views),
               patch_n=sum(len(v['pts']) for v in views))
    check(np.isfinite(errors).all() and len(errors)==len(data),'incomplete')
    print(stats)
    (folder/'verify.json').write_text(json.dumps(stats,indent=2))
    html="""<!doctype html><meta charset=utf-8><title>AutoBIM 10</title>
<style>body{max-width:1000px;margin:3% auto;font:17px/1.6 sans-serif;color:black}canvas{width:100%;border:1px solid #888}select{font-size:16px}</style>
<h1>深圳上沙 · 立面候选 01</h1>
<p>仅展示工作影像坐标，不含原图。蓝点为观测，橙线为重投影偏差（放大 30 倍）。<br>选择视角，移动鼠标查看最近点。坐标原点在左上角，单位为像素。</p>
<select id="choice"></select><p id="detail"></p><canvas id="plot"></canvas>
<script>const views=DATA;
const c=document.querySelector('#plot'),ctx=c.getContext('2d'),sel=document.querySelector('#choice');
views.forEach((v,i)=>sel.add(new Option(v.name+' / '+v.pts.length,i)));
function draw(){
let v=views[sel.value];c.width=v.w;c.height=v.h;
ctx.fillStyle='#eff4f7';ctx.fillRect(0,0,v.w,v.h);
ctx.strokeStyle='#dc6700';ctx.lineWidth=2;ctx.fillStyle='#185f96';
for(let [id,x,y,u,b] of v.pts){ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+30*(u-x),y+30*(b-y));ctx.stroke();ctx.fillRect(x-3,y-3,6,6)}
detail.textContent='影像尺寸 '+v.w+' × '+v.h}
sel.onchange=draw;draw();
c.onmousemove=e=>{let dist=p=>Math.hypot(p[1]-e.offsetX*c.width/c.clientWidth,p[2]-e.offsetY*c.height/c.clientHeight);
let p=views[sel.value].pts.reduce((a,b)=>dist(a)<dist(b)?a:b);
detail.textContent='点 '+p[0]+' | 观测 '+p[1]+', '+p[2]+' | 投影 '+p[3]+', '+p[4]+' | 误差 '+p[5]+' px'}
</script>"""
    (folder/'index.html').write_text(html.replace('DATA',json.dumps(views).replace('<',r'\u003c')),encoding='utf8')

if __name__=='__main__':verify(Path(sys.argv[1]))
