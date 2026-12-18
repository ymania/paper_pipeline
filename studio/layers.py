"""Keep registered design and unregistered observations as separate layers."""
from pathlib import Path
import json,sys
from .bind import bind

def assemble(root,native,observations):
    bind(root,native)
    model=json.loads((root/'bound.scene.json').read_text())
    obs=json.loads((observations/'observed.scene.json').read_text())
    if obs['source']!='vision+gaussian' or not obs['frame']:
        raise ValueError('missing observation provenance')
    for node in obs['nodes'].values():
        ids,votes=node['gaussian_ids'],node['votes']
        if len(ids)!=len(votes) or len(set(ids))!=len(ids) or any(v<2 for v in votes):
            raise ValueError('invalid multiview support')
    bundle=dict(schema='studio.layers/1',design=model,observations=obs,
                observation_to_design=None,registration='unregistered')
    (root/'layers.json').write_text(json.dumps(bundle,indent=2))
    print(len(model['nodes']),len(obs['nodes']))
if __name__=='__main__':assemble(*map(Path,sys.argv[1:]))
