"""Rebuild SfM using source photos only, then export the checked geometry bundle."""
import argparse,subprocess,sys,time
from pathlib import Path
from PIL import Image
import pycolmap as pc
p=argparse.ArgumentParser()
p.add_argument('--photos',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
p.add_argument('--range',type=int,nargs=2)
p.add_argument('--edge',type=int,default=1800)
p.add_argument('--masks',type=Path)
p.add_argument('--threads',type=int,default=6)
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
for f in images:
 with Image.open(f) as im:
  im.thumbnail((a.edge,a.edge));im.convert('RGB').save(out/f.name,quality=96)
def progress(msg):print('STAGE',msg,round(time.monotonic()-start,2),flush=True)
progress('thumbnail')
db=work/'features.db'
opts=pc.FeatureExtractionOptions();opts.num_threads=a.threads;opts.sift.max_num_features=9000
pc.extract_features(db,out,camera_mode=pc.CameraMode.SINGLE,extraction_options=opts,device=pc.Device.cpu)
progress('features')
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
