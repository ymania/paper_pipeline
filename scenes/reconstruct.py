"""Rebuild SfM using source photos only, then export the checked geometry bundle."""
import argparse,subprocess,sys,time
from pathlib import Path
from PIL import Image
import pycolmap as pc
import json,sqlite3
from calibration import group
p=argparse.ArgumentParser()
p.add_argument('--photos',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
p.add_argument('--range',type=int,nargs=2)
p.add_argument('--edge',type=int,default=1800)
p.add_argument('--masks',type=Path)
p.add_argument('--threads',type=int,default=6)
p.add_argument('--camera-groups',type=Path,help='JSON filename to calibration ID, replaces EXIF grouping')
p.add_argument('--features-only',action='store_true')
a=p.parse_args()
src=a.photos
images=sorted(f for f in src.iterdir() if f.is_file() and f.suffix.lower() in {'.jpg','.jpeg'})
args=[]
if a.range:
 images=[f for f in images if f.name.startswith('PTSC_') and a.range[0]<=int(f.name.split('_')[1])<=a.range[1]]
 args=['--range',*map(str,a.range)]
if len(images)<3:raise ValueError('At least three overlapping JPEG images required')
start=time.monotonic()
work=a.out;work.mkdir(parents=True,exist_ok=False)
out=work/'images';out.mkdir()
groups=group(images,a.camera_groups)
(work/'groups.json').write_text(json.dumps(groups,indent=2))
for f in images:
 dest=out/groups[f.name]['group'];dest.mkdir(exist_ok=True)
 with Image.open(f) as im:
  im.thumbnail((a.edge,a.edge));im.convert('RGB').save(dest/f.name,quality=96)
def progress(msg):print('STAGE',msg,round(time.monotonic()-start,2),flush=True)
progress('thumbnail')
db=work/'features.db'
opts=pc.FeatureExtractionOptions();opts.num_threads=a.threads;opts.sift.max_num_features=9000
pc.extract_features(db,out,camera_mode=pc.CameraMode.PER_FOLDER,extraction_options=opts,device=pc.Device.cpu)
progress('features')
with sqlite3.connect(db) as con:
 rows=con.execute('select name,camera_id from images').fetchall()
bygroup={}
for name,cid in rows:
 gid=groups[Path(name).name]['group']
 if bygroup.setdefault(gid,cid)!=cid:raise ValueError('Split within calibration group')
if len(rows)!=len(images) or len(set(bygroup.values()))!=len(set(r['group'] for r in groups.values())):raise ValueError('Camera grouping failed')
print('Verified camera groups:',bygroup,flush=True)
if a.features_only:sys.exit(0)
opts=pc.FeatureMatchingOptions();opts.num_threads=a.threads
pc.match_exhaustive(db,matching_options=opts,device=pc.Device.cpu)
progress('matching')
sparse=work/'sparse';sparse.mkdir()
mapping=pc.IncrementalPipelineOptions();mapping.num_threads=a.threads
models=pc.incremental_mapping(db,out,sparse,options=mapping)
if not models:raise ValueError('No registered model; inspect overlap or intrinsics')
r=max(models.values(),key=lambda m:m.num_reg_images())
print(r.summary(),flush=True)
best=work/'best';best.mkdir();r.write(best)
progress('mapping')
if a.masks:args+=['--masks',a.masks]
subprocess.run([sys.executable,Path(__file__).with_name('export_sfm.py'),'--photos',src,'--work',out,'--model',best,'--thumbnail',str(a.edge),'--out',work/'bundle','--allow-unregistered',*args],check=True)
progress('export')
