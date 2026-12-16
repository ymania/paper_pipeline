"""Export COLMAP input provenance, geometry and optional segmentation votes."""
import argparse, io, hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image
import pycolmap as pc

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def require(ok,msg):
    if not ok: raise ValueError(msg)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('photos','work','model','out','masks'):
        parser.add_argument('--'+k,type=Path,required=k!='masks')
    parser.add_argument('--prefix',default='',help='Prefix of selected original filenames')
    parser.add_argument('--range',nargs=2,type=int,help='Inclusive PTSC indices')
    parser.add_argument('--thumbnail',type=int,help='PIL thumbnail long edge; omit if working images identical')
    parser.add_argument('--quality',type=int,default=96)
    parser.add_argument('--allow-unregistered',action='store_true')
    a=parser.parse_args()
    def names(d):
        return {f.name for f in d.iterdir() if f.is_file() and f.suffix.lower() in {'.jpg','.jpeg','.png','.tif','.tiff'}}
    raw={n for n in names(a.photos) if n.startswith(a.prefix)}
    if a.range: raw={n for n in raw if n.startswith('PTSC_') and a.range[0]<=int(n.split('_')[1])<=a.range[1]}
    copies=[x for x in a.work.rglob('*') if x.is_file() and x.suffix.lower() in {'.jpg','.jpeg','.png','.tif','.tiff'}]
    paths={x.name:x for x in copies}
    require(len(paths)==len(copies),'Ambiguous working filenames')
    working=set(paths)
    require(raw and raw==working,f'Original/working names differ: {raw^working}')
    rec=pc.Reconstruction(a.model)
    images={Path(im.name).name:im for im in rec.images.values() if im.has_pose}
    require(len(images)==rec.num_reg_images() and images.keys()<=raw,'Duplicate or unrecognised image names in COLMAP')
    missed=sorted(raw-images.keys())
    require(not missed or a.allow_unregistered,f'No poses: {missed}')
    if a.masks:
        expected={Path(n).stem+'.png' for n in raw}
        require(len(expected)==len(raw) and names(a.masks)==expected,'Mask names differ')
    cams=[];photos=[];observations=[]
    for name in sorted(raw):
        src=a.photos/name;wrk=paths[name]
        with Image.open(src) as im:
            osize=im.size
            if a.thumbnail:
                im.thumbnail((a.thumbnail,a.thumbnail))
                buf=io.BytesIO();im.save(buf,format='JPEG',quality=a.quality)
                expect=hashlib.sha256(buf.getvalue()).hexdigest()
            else:expect=digest(src)
        with Image.open(wrk) as img:size=img.size
        row=dict(name=name,original_size=osize,working_size=size,original_sha256=digest(src),working_sha256=digest(wrk),registered=name in images)
        require(row['working_sha256']==expect,'Working copy cannot be reproduced: '+name)
        mask=None
        if a.masks:
            mp=a.masks/(Path(name).stem+'.png')
            mask=np.array(Image.open(mp))
            require(mask.ndim==2,'Expected indexed mask: '+name)
            row.update(mask_sha256=digest(mp),mask_size=mask.shape[::-1])
        photos.append(row)
        if name not in images: continue
        im=images[name]; cam=im.camera
        require(size==(cam.width,cam.height),'Camera dimensions differ: '+name)
        pose=im.cam_from_world()
        R=np.asarray(pose.rotation.matrix());t=np.asarray(pose.translation)
        cams.append(dict(name=name,calibration_folder=wrk.parent.name,image_id=im.image_id,camera_id=im.camera_id,width=cam.width,height=cam.height,
          model=cam.model.name,params=cam.params.tolist(),R=R.tolist(),t=t.tolist(),center=(-R.T@t).tolist()))
        for pt in im.points2D:
            if not pt.has_point3D():continue
            x,y=pt.xy
            vote=-1
            if mask is not None and 0<=x<size[0] and 0<=y<size[1]:
                vote=int(mask[int(y*mask.shape[0]/size[1]),int(x*mask.shape[1]/size[0])])
            observations.append((pt.point3D_id,im.image_id,x,y,vote))
    ids=np.array(sorted(rec.points3D.keys()),dtype=np.int64)
    pts=[rec.points3D[int(k)] for k in ids]
    track=np.array([p.track.length() for p in pts])
    obs=np.array(observations,dtype=[('point_id','i8'),('image_id','i8'),('x','f8'),('y','f8'),('mask','i4')])
    k,c=np.unique(obs['point_id'],return_counts=True)
    require(np.array_equal(k,ids) and np.array_equal(c,track),'Inconsistent observation tracks')
    out=a.out;out.mkdir(exist_ok=True,parents=True)
    np.savez_compressed(out/'points.npz',xyz=np.array([p.xyz for p in pts]),rgb=np.array([p.color for p in pts],dtype='u1'),error=np.array([p.error for p in pts]),track=track,id=ids)
    np.save(out/'observations.npy',obs)
    (out/'cameras.json').write_text(json.dumps(cams,indent=2))
    report=dict(registered=len(cams),unregistered=missed,points=len(ids),observations=len(obs),mean_error_px=rec.compute_mean_reprojection_error(),mean_track=float(track.mean()),masks=bool(a.masks),coordinates='COLMAP arbitrary units; Xcam=R@X+t',thumbnail=a.thumbnail,quality=a.quality,model_sha256={p.name:digest(p) for p in sorted(a.model.glob('*.bin'))},exports={n:digest(out/n) for n in ('cameras.json','points.npz','observations.npy')})
    print(report)
    report['photos']=photos
    (out/'manifest.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
