import numpy as np, json,csv,hashlib,collections
from pathlib import Path
from PIL import Image
from collections import Counter

def audit(p,out):
    out.mkdir()

    def js(f):return json.loads((p/(f+'.json')).read_text(encoding='utf-8-sig'))
    def tab(f):return {r['mark']:r for r in csv.DictReader((p/(f+'.tsv')).open(encoding='utf-8-sig'),delimiter='\t')}
    def write(name,rows):
     with (out/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
      w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    r=js('regions');s=js('instances');g=js('graph');d=js('depth-report')['objects'];m=np.load(p/'mvs.npz')['offset']
    a,b,c=map(tab,['readback','edited','changes'])
    earlier={x.split(':')[0] for x in (p/'earlier.tsv').read_text().splitlines()[4].split()[6:]}
    print('prior vs stable',earlier^{k for k in s if s[k]['stable']})
    assert set(a)==set(b)==set(g)==earlier-set(js('assumptions')['excluded'])
    assert js('crosscheck')['source_sha256']==hashlib.sha256((p/'readback.tsv').read_bytes()).hexdigest()
    def label(row,t):
     if row['coverage']<t or not row['stable'] or row['mono_n']<2:return 'LOW'
     return 'CHECK' if abs(row['median'])>.3 or row['flags']>=2 else 'SUPPORT'
    rows=[]
    for reg in r:
     if reg['host']!='F04':continue
     k=reg['id'];v=s[k];x,y=v['offset'];mask=np.array(Image.open(p/(k+'.png')))>0
     T=m[y:y+mask.shape[0],x:x+mask.shape[1]][mask];ok=T[np.isfinite(T)]
     assert reg['bbox_px']==v['bbox_px']
     mono=d.get(k,[])
     row=dict(id=k,views=len(set(reg['sources'])),stable=v['stable'],prior=k in earlier,native=k in a,edit=k in c,mask_px=len(T),valid_px=len(ok),coverage=len(ok)/len(T),median=float(np.median(ok)) if len(ok) else None,mono_n=len(mono),flags=sum(abs(z['axis_depth_approx_m']-z['plane_axis_m'])>2*z['calibration_median_abs_error_m'] for z in mono),iou=v['iou'])
     row['evidence']=label(row,.35)
     row.update(zip(['left','top','w','h'],reg['bbox_px']))
     if k in a:
      assert abs(row['coverage']-g[k]['coverage'])<1e-8 and row['evidence']==g[k]['state']
      assert g[k]['uid']==a[k]['uid']==b[k]['uid'] and g[k]['host']==a[k]['host_uid']==b[k]['host_uid']
      assert all(a[k][f]==b[k][f] for f in ['type','host','level'])
      for f in ['width_mm','height_mm','sill_mm','x_mm','y_mm']:
       delta=float(b[k][f])-float(a[k][f])
       assert abs(delta-10*(k in c and f=='width_mm'))<.01
       row[f]=float(a[k][f])
      row['level']=int(a[k]['level'][-2:]);row['delta_mm']=float(b[k]['width_mm'])-row['width_mm']
      if k in c:
       assert c[k]['uid']==a[k]['uid'] and c[k]['host_uid']==a[k]['host_uid']
       row['loss_l']=1000*float(c[k]['volume_delta_m3'])
     rows.append(row)
    fields=list(dict.fromkeys(k for x in rows for k in x))
    write('objects',[{k:t.get(k,'') for k in fields} for t in rows])
    return rows
