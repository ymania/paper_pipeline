from pathlib import Path
import json,sys,shutil
import numpy as np
from robot07 import pose

def assemble(src,out):
    params=json.loads((src/'parameters.json').read_text())
    rows=[]
    for path in sorted((src/'baseline').glob('*/frame.json')):
        a=json.loads(path.read_text())
        k=a['key']
        if not k.isalnum() or k!=path.parent.name:raise ValueError('station key')
        b=json.loads((src/'repeat'/k/'frame.json').read_text())
        x,y=pose(a),pose(b)
        if b['key']!=k or b['image_ns']<=a['image_ns']:raise ValueError('pair')
        delta=np.linalg.norm(np.subtract(x['C'],y['C']))
        angle=np.degrees(np.arccos(np.clip((np.trace(np.array(x['R'])@np.array(y['R']).T)-1)/2,-1,1)))
        if delta>.02 or angle>.1:raise ValueError('recapture '+k)
        rows.append(a)
    if len(rows)<4:raise ValueError('need at least four pairs')
    out.mkdir(parents=True,exist_ok=False)
    for epoch in ('baseline','repeat'):
        (out/epoch).mkdir()
        for a in rows:
            k=a['key']
            shutil.copyfile(src/epoch/k/'frame.png',out/epoch/(k+'.png'))
            shutil.copyfile(src/epoch/k/'frame.json',out/epoch/(k+'.json'))
    (out/'frames.json').write_text(json.dumps(rows,indent=2))
    (out/'parameters.json').write_text(json.dumps(params))

if __name__=='__main__':assemble(Path(sys.argv[1]),Path(sys.argv[2]))
