import sys,json,cv2,numpy as np
from pathlib import Path
root=Path(sys.argv[1])
summary=json.loads((root/'results.json').read_text())
data={}
for key,r in summary.items():
    d=root/key
    a=json.loads((d/'sequence.json').read_text())
    assert len(a['frames'])==35 and np.all(np.diff([f['time_s'] for f in a['frames']])>0)
    stats=np.zeros(3,dtype=int)
    for f in a['frames']:
        file=d/f['stem']
        assert cv2.imread(str(file.with_suffix('.png'))).shape==(320,400,3)
        with np.load(file.with_suffix('.npz')) as z:
            depth,ids,n,p,sem=[z[t] for t in ('depth','instance','normal','pred','semantic')]
        assert np.isfinite(depth).all() and np.array_equal(depth>0,ids>0)
        assert np.array_equal((n**2).sum(2),ids>0)
        assert np.allclose(np.linalg.det(f['R']),1)
        gt=sem==a['classes'].index('window')
        stats+=[(gt&p).sum(),(~gt&p).sum(),(gt&~p).sum()]
        for s,(count,hits,iou) in f['evidence'].items():
            mask=ids==a['slots'][s]
            assert mask.sum()==count and (mask&p).sum()==hits and 0<=iou<=1
    assert stats.tolist()==a['counts'] and np.isclose(stats[0]/stats.sum(),r['iou'])
    data[key]=dict(frames=a['frames'],metrics=r)
html="""<!doctype html><meta charset=utf-8><title>AutoBIM 13</title>
<style>body{max-width:980px;margin:3% auto;font:16px/1.6 sans-serif;color:black}main{display:flex;gap:3%}article{width:47%}img{width:100%}input{width:65%}table{border-collapse:collapse;width:100%}td{border-bottom:1px solid #ccc}button,select{padding:6px}</style>
<h1>机器人巡检 / 双路线回放</h1>
<p>模拟 RGB-D · 同一序号不代表同一机位或同一时刻。表中为目标窗位、可见像素、预测命中像素、局部 IoU。</p>
<select id="site"><option value="dev">开发小区</option><option value="holdout">第二小区</option></select>
<button id="play">播放 / 暂停</button><input id="idx" type="range" min="0" max="34" value="0"><output id="num"></output>
<main></main><script>
const data=DATA, site=document.querySelector('#site'),idx=document.querySelector('#idx');
function draw(){
document.querySelector('#num').value=(+idx.value+1)+'/35';
document.querySelector('main').innerHTML=['fixed','active'].map(m=>{
let k=site.value+'_'+m,a=data[k],f=a.frames[idx.value],r=a.metrics;
return '<article><h2>'+(m=='fixed'?'固定周界':'主动选站')+'</h2>计划双视角 '+r.planned+' → 局部达标 '+r.local+' ｜整图 IoU '+r.iou.toFixed(3)+'<img src="'+k+'/'+f.stem+'.png">站 '+(f.station+1)+' · '+f.time_s+' s · <a href="'+k+'/'+f.stem+'.npz">标注包</a><table>'+Object.entries(f.evidence).map(([s,v])=>'<tr><td>'+s+'<td>'+v[0]+'<td>'+v[1]+'<td>'+v[2].toFixed(3)).join('')+'</table></article>'}).join('')}
let timer;site.onchange=idx.oninput=draw;document.querySelector('#play').onclick=()=>{if(timer){clearInterval(timer);timer=null}else timer=setInterval(()=>{idx.value=(+idx.value+1)%35;draw()},900)};draw()
</script>"""
(root/'index.html').write_text(html.replace('DATA',json.dumps(data)),encoding='utf8')
print('verified 140 frames')
