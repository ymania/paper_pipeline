from pathlib import Path
rows=[
('采集与来源','INPUT','校园原片:29 帧注册|深圳航片:184 个视角|室内序列:待授权与筛选|合成场景:已有人工作例|外部参考:只作盲测对照'),
('数据契约','CONTRACT','文件身份:哈希与来源|相机模型:内参与畸变|尺度基准:控制点与单位|场景划分:隔离同源视角|数据目录:许可与版本'),
('视觉观测','OBSERVE','特征关联:SIFT · 图像对|语义提取:SAM · DINO|单目深度:相对尺度|实例关联:跨视图一致性|图像质检:模糊与遮挡'),
('三维恢复','REBUILD','稀疏重建:位姿与轨迹|稠密重建:MVS · 深度图|神经表示:3DGS · NeRF|三维语义:点级类别分布|可见性:遮挡与盲区'),
('几何抽象','GEOMETRY','墙面候选:法线与平面|轮廓反演:环与洞口|自由曲面:NURBS · B-Rep|窗格恢复:有限距离传播|观测回溯:点 → 原片'),
('构件推断','INFERENCE','楼层与轴网:标高及重复性|墙板与梁柱:交线和边界|门窗实例:尺寸及位置|房间与空间:围合与连通|证据分级:实测或推断'),
('约束与拓扑','CONSTRAINT','共面与垂直:几何残差|窗墙宿主:包含关系|共享类型:阵列与尺寸|关系图:相邻与依赖|未知量:冲突与拒绝'),
('程序合成','PROGRAM','中间表示:ID · 单位 · 来源|操作序列:依赖排序|参数优化:几何与语义|静态检查:越界与碰撞|代码块:AutoBlocks'),
('原生执行','EXECUTE','Revit API:事务与回滚|原生对象:墙 · 窗 · 板|交换模型:IFC · STEP|可视化:选取与追溯|变更预览:受影响构件'),
('验证与应用','VERIFY','几何精度:误差与覆盖|语义拓扑:误检与错接|编辑验证:联动及重开|工程应用:改造与算量|失败账本:异常与未测项')]
side=['参数化构件库:墙窗板与类型','空间规则采样:合法布局与拓扑','场景变体:光照与遮挡','虚拟传感器:轨迹与内外参','同步渲染:颜色深度及法线','像素级标注:实例和构件 ID','程序级真值:参数与关系图','训练与消融:控制变量','真实域验证:未见场地','生成器修订:只回流训练集']
base=['#d2e9e6','#d8e7f8','#e8e3fa','#fbe7cd','#f9ddda']
s=['<svg xmlns="http://www.w3.org/2000/svg" width="2320" height="2200" viewBox="0 0 2320 2200"><defs><marker id="a" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto"><path d="M0 0L6 3L0 6Z" fill="#405867"/></marker></defs><style>text{font-family:Microsoft YaHei,SimHei,sans-serif;fill:black}.card{cursor:pointer}.card:hover rect{stroke-width:4}</style>']
def rect(x,y,w,h,c,b='none'):s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{c}" stroke="{b}"/>')
def txt(x,y,t,n=21,b=400):s.append(f'<text x="{x}" y="{y}" font-size="{n}" font-weight="{b}">{t}</text>')
def line(d,c='#506c79',dot=False):s.append(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="2" stroke-dasharray="{("7 5" if dot else "none")}" marker-end="url(#a)"/>')
rect(0,0,2320,2200,'#f6f6f1')
txt(55,65,'AutoBIM–Scenes   /   视觉观测到可编辑建筑',44,700)
txt(56,110,'研究架构    01 — 10     ·     实景推理  ↓      合成监督  ↓      跨模块依赖  ⇢      迭代回路  ↑',23)
txt(1720,64,'SYSTEM ATLAS    /    01',29,700);txt(1720,108,'方案图 · 非全部已实现',22)
for i,t in enumerate(['几何主链','视觉与宿主','表征与参数','场景关系','质量与证据','合成数据闭环']):txt(320+320*i,177,t,23,700)
for j,(title,en,body) in enumerate(rows):
 y=207+j*179
 rect(36,y,2245,138,'#fff' if j%2==0 else '#edf0ed')
 txt(52,y+46,f'{j+1:02}   {title}',25,700);txt(52,y+88,en,18)
 for i,item in enumerate(body.split('|')+[side[j]]):
  x=304+i*320
  a,b=item.split(':')
  state='模块已有' if (j,i) in [(0,0),(0,1),(0,3),(0,4),(1,0),(1,1),(2,0),(3,0),(4,1),(4,3),(4,4),(6,2),(8,0),(8,1),(9,0),(9,2)] else '方案'
  if i==5:state='合成计划'
  s.append(f'<g class="card" data-note="{title} / {a}：{b} · {state}"><title>{title} / {a} · {state}</title>')
  rect(x,y+11,277,116,base[j//2] if i!=5 else '#f2e8bc','#95a4a7')
  txt(x+14,y+46,a,24,700);txt(x+14,y+79,b,19);txt(x+14,y+111,f'{j+1:02}.{i+1}   /   {state}',15)
  s.append('</g>')
  if j<9 and not (i==4 and j==0):line(f'M{x+138} {y+127}v63')
  if i<4 and (i+j)%2==0 and j!=0:line(f'M{x+277} {y+67}h43')
  if i<4 and 0<j<9 and (j+i)%2:line(f'M{x+212} {y+127} C{x+212} {y+166} {x+370} {y+146} {x+370} {y+190}','#417a89',True)
for j,i in [(1,3),(3,4),(5,2),(6,3),(7,1),(8,4)]:
 y=207+j*179;end=304+i*320+100
 line(f'M1970 {y+127}v30H{end}v33','#ae7823',True)
line('M1860 334h35v1565h-12','#ad6255',True)
line('M2180 1945v61h110V193h-120v25','#986f1b',True)
line('M304 1880h-31V633h31','#ad6255',True)
txt(55,2057,'验收条件     01  原片身份与许可     /     02  注册与重投影     /     03  独立尺度     /     04  可追溯参数     /     05  宿主、编辑与重开',25,700)
txt(55,2110,'实线：候选数据传递或阶段检查     ·     虚线：条件依赖及反馈，非自动拼接     ·     模块已有：至少一个原型或案例，不代表本场景端到端通过。',22)
txt(55,2160,'隔离规则：外部模型不参与影像求解；合成真值不输入测试端；不可见构件不冒充实测；未标定场景不输出米制结论。',22)
s.append('</svg>');svg=''.join(s)
Path('architecture.svg').write_text(svg,encoding='utf8')
Path('architecture.html').write_text('''<!doctype html><meta charset=utf-8><title>AutoBIM-Scenes · 架构图</title><style>body{margin:0;color:black;background:#f6f6f1;font:16px system-ui}header{position:sticky;left:0;top:0;background:white;padding:12px;z-index:1}button{color:black;padding:8px}svg{display:block;width:100%;height:auto}</style><header><button onclick="zoom(1.25)">放大</button> <button onclick="zoom(.8)">缩小</button> <button onclick="z=100;zoom(1)">全图</button>　<span>点击模块高亮该行与该列；双击恢复</span></header>'''+svg+'''<script>let z=100;function zoom(k){z=Math.min(400,Math.max(50,z*k));document.querySelector('svg').style.width=z+'%'}let a=Array.from(document.querySelectorAll('.card'));a.forEach((n,i)=>n.onclick=()=>{document.querySelector('span').textContent=n.dataset.note;a.forEach((m,j)=>m.style.opacity=i%6==j%6||Math.floor(i/6)==Math.floor(j/6)?1:.25)});ondblclick=()=>a.forEach(m=>m.style.opacity=1)</script>''',encoding='utf8')
