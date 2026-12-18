"""Render the measured feedback experiment as a silent captioned MP4."""
from pathlib import Path
import sys,json,math,subprocess
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont
from imageio_ffmpeg import get_ffmpeg_exe
root=Path(sys.argv[1])
framed=(root/'job.json').exists() and json.loads((root/'job.json').read_text())==json.loads((Path(__file__).resolve().parents[1]/'jobs/frame.json').read_text())
if framed and not (root/'bound.scene.json').is_file():raise ValueError('missing native evidence')
if not framed and (root/'job.json').exists() and json.loads((root/'job.json').read_text())!=json.loads((Path(__file__).resolve().parents[1]/'jobs/office.json').read_text()):
    raise ValueError('Stage 38 captions require the original office job')
trace=json.loads((root/'trace.json').read_text())
events=trace['events']
nodes=json.loads((root/'initial.scene.json').read_text())['nodes']
walls=[v for v in nodes.values() if v['kind']=='Wall' and v['level']=='L_0']
revit=Image.open(root/'revit.jpg').convert('RGB')
revit.thumbnail((670,495))
fps=24; duration=44
navy='#10273C';teal='#007D76';orange='#C54825';muted='#4F6477';light='#E3EAF0'
@lru_cache(None)
def font(size,bold):
    return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',size)
def text(x,y,s,size=22,color=navy,b=False,align='lm'):
    d.text((x,y),s,fill=color,font=font(size,b),anchor=align)
def box(x,y,w,h,color='white',r=14):
    d.rounded_rectangle((x,y,x+w,y+h),r,fill=color)
def dot(p,r,c):
    x,y=p;d.ellipse((x-r,y-r,x+r,y+r),c)
def clamp(x):return min(1,max(0,x))
def ease(x):
    a=clamp(x);return a*a*(3-2*a)
def axon(t):
    angle=.52+.055*t
    c,s=math.cos(angle),math.sin(angle)
    def pt(x,y,z):
        x-=9;y-=8
        return (360+21*(c*x-s*y),487-8*(s*x+c*y)-16*z)
    for i in range(4):
        f=ease((t-.63*i)/.9)
        if f<=0:continue
        z=3.2*i
        d.polygon([pt(x,y,z) for x,y in nodes['Deck_'+str(i)]['xy']],fill='#DCE6EC',outline=navy)
        for w in sorted(walls,key=lambda a:sum(a['start']+a['end']),reverse=True):
            a,b=w['start'],w['end']
            d.polygon([pt(*a,z),pt(*b,z),pt(*b,z+3.2*f),pt(*a,z+3.2*f)],fill='#80B6BD' if a[0]==b[0] else '#FAFAF7',outline=navy)
            for v in nodes.values():
                if v.get('kind') not in ('Door','Window') or not v['host'].endswith('_'+str(i)):continue
                if nodes[v['host']]['start']!=a or nodes[v['host']]['end']!=b:continue
                x,y=v['xy'];dx=(b[0]-a[0])/w['length']*v['width']/2;dy=(b[1]-a[1])/w['length']*v['width']/2
                h=z+v['sill']*f;k=h+v['height']*f
                d.polygon([pt(x-dx,y-dy,h),pt(x+dx,y+dy,h),pt(x+dx,y+dy,k),pt(x-dx,y-dy,k)],fill=orange if v['kind']=='Door' else navy)
    if t>3.2:d.polygon([pt(x,y,12.8) for x,y in nodes['Deck_Roof']['xy']],fill='#BDD4DA',outline=navy)
def plan(event,t,dur,robot):
    def pt(x,y):return (int(358+(x-9)*24),int(536-y*24))
    d.rectangle((142,152,574,536),'#F0F6F7')
    for x in range(19):d.line((pt(x,0),pt(x,16)),light)
    for y in range(17):d.line((pt(0,y),pt(18,y)),light)
    for w in walls:
        d.line((pt(*w['start']),pt(*w['end'])),navy,round(w['thickness']*24))
    for col in nodes.values():
        if col['kind']=='Column' and col['level']=='L_0':
            x,y=pt(*col['xy']);r=12*col['envelope']
            d.rectangle((x-r,y-r,x+r,y+r),fill='#835330')
    a=9-event['width']/2;b=18-a
    d.line((pt(a,0),pt(b,0)),'white',9)
    if event['action'] in ('partial','full'):
        d.line((pt(a,0),pt(9 if event['action']=='partial' else b,0)),orange,9)
    dot(pt(9,14),9,teal);dot(pt(9,14),4,'white')
    text(378,197,'巡检目标',16,teal,True)
    text(358,601,'室外起点',16,muted,False,'mm')
    for y in [4,9]:text(594,536-y*24,'隔墙',15,muted)
    route=event['agents'][robot]['points']
    if route:
        pts=[pt(*p) for p in route];k=int(ease((t-.25)/(dur-.7))*(len(pts)-1))
        d.line(pts,'#99CCC4',3)
        if k:d.line(pts[:k+1],teal,5)
        pos=pts[k]
    else:pos=pt(9,-1.5)
    dot(pos,12,navy);dot(pos,8,'#FFBA44');dot(pos,3,navy)
    text(62,125,'01 F    /    首层路径仿真',17,muted,True)
def gate(e,r):
    width=e['width'];partial=e['action']=='partial';closed=e['action']=='full'
    x=970;y=387;scale=188
    left=x-scale*width/2;right=2*x-left
    d.rectangle((746,y-12,left,y+12),navy);d.rectangle((right,y-12,1194,y+12),navy)
    if partial or closed:d.rectangle((left,y-12,x if partial else right,y+12),orange)
    mid=(x+right)/2 if partial else x
    dot((mid,y+39),r*scale/2,'#F6C55F')
    text(mid,y+39,f'{r:.2f}',16,navy,True,'mm')
    text(746,333,'门洞局部  /  俯视示意',17,muted)
    value=0 if closed else width/(2 if partial else 1)
    text(1194,333,f'剩余 {value:.2f} m',18,orange if value<=r else teal,True,'rm')
def sweep(t):
    text(745,154,'两种网格都要能通过',28,navy,True)
    text(745,201,'机器人直径 0.60 m    /    门洞半堵',18,muted)
    for j,s in enumerate(['门宽','5 cm 网格','2.5 cm 网格']):text([755,960,1124][j],251,s,17,muted,True,'lm' if not j else 'mm')
    for i in range(7):
        if t<i*.52:continue
        a,b=trace['trials'][2*i:2*i+2];y=292+39*i
        if a['width']==trace['winner']:box(736,y-18,465,36,'#D3F1E8',7)
        text(755,y,"%.2f m"%a['width'],19,navy,True)
        for x,v in [(960,a),(1124,b)]:
            ok=v['agents'][1]['length'] is not None
            text(x,y,'通过' if ok else '不通',18,teal if ok else orange,True,'mm')
    if t>3.7:text(745,589,'两种网格均通过的最小候选：1.40 m',23,teal,True)
stages=[(0,'同一份建筑数据，能否同时驱动设计和巡检？'),(5,'大机器人从室外出发，绕过两面隔墙'),(11,'入口被挡住一半，大机器人无法进入'),(15,'换一台小机器人，路径重新连通'),(20,'保持半堵条件，自动搜索合适的门宽'),(26,'门宽调整到 1.40 米，大机器人重新通过'),(32,'如果门洞被完全堵住，加宽也无效'),(35,'障碍清除后，重新规划巡检路径'),(39,'把选中的参数写回 Revit，再打开核验')]
def draw(time):
    global d
    i=max(j for j,(t,_) in enumerate(stages) if time>=t)
    t=time-stages[i][0];dur=(stages[i+1][0] if i<8 else duration)-stages[i][0]
    im=Image.new('RGB',(1280,720),'#EFF3F6');d=ImageDraw.Draw(im)
    text(42,39,'AutoBIM   /   STUDIO',20,teal,True)
    text(1236,39,f'空间智能实验     {i+1:02d}  /  09',18,muted,True,'rm')
    text(42,82,stages[i][1],30,navy,True)
    box(36,105,653,524);box(708,105,536,524)
    if i==0:
        axon(t);text( 60,135,'DSL   /   参数化生成示意',17,muted,True)
        text(746,172,'四层办公楼',36,navy,True)
        for j,(k,v) in enumerate([('平面尺寸','18 × 16 m'),('层高','3.20 m'),('首层入口','1.20 m'),('室内隔墙','每层 2 面')]):
            if t>.4*j:
                text(748,260+j*60,k,21,muted);text(1200,260+j*60,v,26,navy,True,'rm')
        text(746,550,'设计配置  →  场景图  →  空间仿真',22,teal,True)
    elif i==8:
        im.paste(revit,(362-revit.width//2,366-revit.height//2))
        text(745,158,'Revit 2024   /   原生模型',26,teal,True)
        for j,(k,v) in enumerate([('墙体 / 窗','24 / 71'),('楼板 / 平屋顶','4 / 1'),('入口门宽','1.40 m'),(('结构柱 / 梁','36 / 48') if framed else ('保存前警告','0'))]):
            text(745,244+j*64,k,22,muted);text(1195,244+j*64,v,28,navy,True,'rm')
        box(744,521,450, 60,'#D3F1E8')
        text(969,551,'模型重开与门窗校验通过',22,teal,True,'mm')
    else:
        e=events[[0,0,1,1,1,2,3,4][i]];robot=0 if i==3 else 1
        plan(e,t,dur,robot)
        if i==4:sweep(t)
        else:
            agent=e['agents'][robot];length=agent['length']
            text(746,156,'入口状态    /    '+{'open':'开启','partial':'半堵','full':'全堵','clear':'清障'}[e['action']],21,muted,True)
            text(746,219,'路径可达' if length else '路径中断',40,teal if length else orange,True)
            text(746,274,'门宽 %.2f m     机器人直径 %.2f m'%(e['width'],agent['diameter']),20)
            gate(e,agent['diameter'])
            text(746,535,'规划距离',21,muted)
            text(1190,535,('%.2f m'%length if length else '无可行路径'),29,navy,True,'rm')
            text(746,592,'四邻接 A*   /   网格 5 cm   /   每次从起点重算',17,muted)
    text(40,669,'设计仿真   ·   圆形机器人与静态障碍   ·   非实机测试，不构成通行规范建议',17,muted)
    text(1238,669,'00:%02d   /   00:44'%int(time),18,navy,True,'rm')
    d.rectangle((0,709,1280*time/duration,720),teal)
    return im
if __name__=='__main__':
    enc=subprocess.Popen([get_ffmpeg_exe(),'-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','1280x720','-r',str(fps),'-i','-','-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(root/('Frame43.mp4' if framed else 'AutoBIM38.mp4'))],stdin=subprocess.PIPE)
    for n in range(duration*fps):
        im=draw(n/fps)
        if n in (96,552,576,720,984):im.save(root/f'still{n}.png')
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    if enc.wait():raise RuntimeError('encoding failed')
