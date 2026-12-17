"""Offline evidence index. Distinct project namespaces; no implied cross-project matches."""
from pathlib import Path
import csv,json,sqlite3,sys,hashlib
import numpy as np

SCHEMA="""
PRAGMA foreign_keys=ON;
PRAGMA user_version=10;
CREATE TABLE sources(path TEXT PRIMARY KEY,sha256 TEXT NOT NULL);
CREATE TABLE cameras(id INTEGER PRIMARY KEY,name TEXT UNIQUE,photo TEXT,calibration TEXT);
CREATE TABLE points(id INTEGER PRIMARY KEY,x REAL,y REAL,z REAL,tracks INTEGER);
CREATE TABLE observations(point INTEGER REFERENCES points,image INTEGER REFERENCES cameras,u REAL,v REAL);
CREATE INDEX by_point ON observations(point);
CREATE TABLE objects(project TEXT,id TEXT,kind TEXT,origin TEXT,unit TEXT,params TEXT,PRIMARY KEY(project,id));
CREATE TABLE edges(project TEXT,child TEXT,relation TEXT,parent TEXT,
 FOREIGN KEY(project,child) REFERENCES objects(project,id),
 FOREIGN KEY(project,parent) REFERENCES objects(project,id));
CREATE TABLE support(project TEXT CHECK(project='s01'),object TEXT,point INTEGER REFERENCES points,
 FOREIGN KEY(project,object) REFERENCES objects(project,id),PRIMARY KEY(project,object,point));
CREATE VIEW trace AS SELECT s.project,s.object,s.point,c.name,o.u,o.v FROM support s
 JOIN observations o ON o.point=s.point JOIN cameras c ON c.id=o.image;
"""
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def check(ok,msg):
    if not ok:raise ValueError(msg)

def plane(x):
    center=x.mean(axis=0)
    _,s,v=np.linalg.svd(x-center,full_matrices=False)
    check(s[1]>1e-6,'degenerate support')
    n=v[-1]
    return dict(center=center.tolist(),normal=n.tolist(),abs_residual_p50_p95=np.percentile(abs((x-center)@n),[50,95]).tolist())

def build(runs,v5,out):
    out.mkdir(parents=True,exist_ok=False)
    db=sqlite3.connect(out/'index.sqlite')
    db.executescript(SCHEMA)
    def source(folder,name):
        f=folder/name
        db.execute('INSERT INTO sources VALUES(?,?)',(folder.name+'/'+name,sha(f)))
        return f
    def obj(project,key,kind,origin,unit,params):
        db.execute('INSERT INTO objects VALUES(?,?,?,?,?,?)',(project,str(key),kind,origin,unit,json.dumps(params,allow_nan=False)))
    bundle=runs/'s01_bundle'
    m=load(source(bundle,'manifest.json'))
    for name in ['points.npz','observations.npy','cameras.json']:
        check(sha(source(bundle,name))==m['exports'][name],name)
    photos={p['name']:p for p in m['photos']}
    cams=load(bundle/'cameras.json')
    for c in cams:
        photo=photos[c['name']]
        check(photo['working_size']==[c['width'],c['height']],'size')
        db.execute('INSERT INTO cameras VALUES(?,?,?,?)',(c['image_id'],c['name'],json.dumps(photo),json.dumps(c)))
    a=np.load(source(runs/'audit','scene.npz'))
    b=np.load(bundle/'points.npz')
    check(np.array_equal(a['id'],b['id']) and np.array_equal(a['track'],b['track']),'point IDs')
    scale=load(source(runs/'audit','scale.json'))['scale']
    X=b['xyz']-np.median(b['xyz'],axis=0)
    R=np.linalg.lstsq(X*scale,a['xyz'],rcond=None)[0]
    check(np.allclose(R.T@R,np.eye(3)) and np.linalg.det(R)>0 and np.allclose(scale*X@R,a['xyz']),'frame mismatch')
    frame=dict(origin=np.median(b['xyz'],axis=0).tolist(),scale=scale,rotation_row=R.tolist())
    db.execute('CREATE TABLE frames(project TEXT PRIMARY KEY,transform TEXT)')
    db.execute('INSERT INTO frames VALUES(?,?)',('s01',json.dumps(frame)))
    db.executemany('INSERT INTO points VALUES(?,?,?,?,?)',((int(i),*x,int(t)) for i,x,t in zip(a['id'],a['xyz'],a['track'])))
    o=np.load(bundle/'observations.npy')
    db.executemany('INSERT INTO observations VALUES(?,?,?,?)',zip(o['point_id'].tolist(),o['image_id'].tolist(),o['x'].tolist(),o['y'].tolist()))
    check(not db.execute('SELECT id FROM points WHERE tracks!=(SELECT count(*) FROM observations WHERE point=id) LIMIT 1').fetchone(),'tracks')
    patch=np.genfromtxt(source(runs/'audit','patch.csv'),delimiter=',',names=True,dtype=None,encoding='utf8')
    ix=np.searchsorted(a['id'],patch['point_id'])
    xyz=a['xyz'][ix]
    check(np.array_equal(a['id'][ix],patch['point_id']) and np.allclose(xyz,np.column_stack([patch[k] for k in 'ENU'])),'patch frame')
    fit=plane(xyz)
    obj('s01','patch01','plane_candidate','existing_patch_refit','approx_m',fit)
    db.executemany("INSERT INTO support VALUES('s01','patch01',?)",[(int(i),) for i in patch['point_id']])
    for part in ['dev','holdout']:
        scene=load(source(runs/'district08'/part,'scene.json'))
        for q in scene['objects']:obj(part,q['id'],q['kind'],'synthetic',scene['unit'],q)
        db.executemany('INSERT INTO edges VALUES(?,?,?,?)',[(part,str(i),k,str(j)) for i,k,j in scene['edges']])
    def rows(name):return source(v5,name).read_text(encoding='utf-8-sig').splitlines()
    for row in csv.reader(rows('walls.tsv'),delimiter='\t'):
        obj('v5',row[0],'wall','design_input','m',row)
    for r in csv.DictReader(rows('readback.tsv'),delimiter='\t'):
        obj('v5',r['mark'],'window','revit_readback','mm',r)
        db.execute("INSERT INTO edges VALUES('v5',?,'host',?)",(r['mark'],r['host']))
    check(not db.execute('PRAGMA foreign_key_check').fetchall(),'invalid links')
    report=dict(counts={t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ['cameras','points','observations','objects','edges','support','trace']},
                views=db.execute('SELECT count(distinct name) FROM trace').fetchone()[0],fit=fit,
                groups=db.execute('SELECT project,origin,count(*) FROM objects GROUP BY project,origin').fetchall())
    with (out/'trace.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['project','object','point','image','u','v'])
        w.writerows(db.execute('SELECT * FROM trace ORDER BY name,point'))
    db.commit();db.close()
    (out/'report.json').write_text(json.dumps(report,indent=2))
    print(report)

if __name__=='__main__':build(*map(Path,sys.argv[1:]))
