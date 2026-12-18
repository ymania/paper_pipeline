"""Bind one saved native model to the exact design run, never by row order."""
import hashlib,json,sys
from pathlib import Path

def bind(root,native):
    root,native=Path(root),Path(native)
    manifest=json.loads((root/'manifest.json').read_text())
    if manifest['status']!='feasible' or (native/'result.txt').read_text().strip()!='PASS':
        raise ValueError('unverified run')
    for file,digest in manifest['sha256'].items():
        if hashlib.sha256((root/file).read_bytes()).hexdigest()!=digest:
            raise ValueError(file)
    if (root/'selected.tsv').read_bytes()!=(native/'scene.tsv').read_bytes():
        raise ValueError('wrong model input')
    graph=json.loads((root/'selected.scene.json').read_text())
    seen=set();uids=set()
    for line in (native/'readback.tsv').read_text(encoding='utf-8-sig').splitlines():
        key,kind,uid=line.split('\t')
        node=graph['nodes'][key]
        if not uid or uid in uids or key in seen or node['kind']!=kind:
            raise ValueError(key)
        seen.add(key);uids.add(uid)
        node['revit_uid']=uid
    if seen!=set(graph['nodes']):raise ValueError('incomplete readback')
    graph['rvt_sha256']=hashlib.sha256((native/'Scene.rvt').read_bytes()).hexdigest()
    (root/'bound.scene.json').write_text(json.dumps(graph,indent=2))
    print(len(seen),'bound')
if __name__=='__main__':bind(*map(Path,sys.argv[1:]))
