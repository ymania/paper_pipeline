"""Visibility-aware pixel to Gaussian evidence. No semantic labels are invented."""
from pathlib import Path
import numpy as np

def collect(data,n,mask=None):
    i=data['owner'];z=data['depth']
    good=(i>=0)&(data['alpha']>.5)&(z>0)&np.isfinite(z)
    score=np.zeros(z.shape)
    score[good]=(data['alpha'][good]*data['dominance'][good]/
                 (1+(data['depth_std'][good]/(.02*z[good]))**2))
    if mask is not None:
        if mask.shape!=z.shape:raise ValueError('mask must match render')
        good &= mask.astype(bool)
    # At most one vote per view per Gaussian, irrespective of footprint size.
    result=np.zeros(n,np.float32)
    np.maximum.at(result,i[good],score[good])
    return result

def main():
    import sys
    scene,folder=sys.argv[1:]
    n=len(np.load(scene)['xyz'])
    scores=np.stack([collect(np.load(f),n) for f in sorted(Path(folder).glob('[0-9][0-9][0-9].npz'))])
    hits=(scores>=.25).sum(0)
    np.savez_compressed(Path(folder)/'support.npz',scores=scores,hits=hits)
    print('views',len(scores),'at least 1/2/3 views:',*[int((hits>=k).sum()) for k in (1,2,3)])
if __name__=='__main__':main()
