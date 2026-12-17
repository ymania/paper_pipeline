"""Fit shared dimensions and nuisance view scales; not metric calibration."""
import numpy as np
from scipy.optimize import least_squares

def fit(values,ordered=0):
    a=np.asarray(values,float)
    if a.ndim!=2 or len(a)<3 or not np.isfinite(a).all() or np.any(a<=0):
        raise ValueError('invalid observations')
    n,d=a.shape
    if not 0<=ordered<=d or d==0: raise ValueError('schema')
    seed=np.median(a,axis=0)
    sigma=np.maximum(1.,seed*.01)
    def unpack(x):
        p=x[:d].copy()
        p[:ordered]=np.cumsum(p[:ordered])
        # Geometric mean scale = 1: no unobservable global scale drift.
        s=x[d:]
        return p,np.exp(s-s.mean())
    def residual(x):
        p,s=unpack(x)
        return np.r_[((a-s[:,None]*p)/sigma).ravel(),x[d:]/.02]
    initial=seed.copy()
    if ordered:
        initial[1:ordered]=np.diff(np.maximum.accumulate(seed[:ordered]))
    sol=least_squares(residual,np.r_[initial,np.zeros(n)],
        bounds=(np.r_[np.zeros(d),np.full(n,-.04)],np.r_[np.full(d,np.inf),np.full(n,.04)]),
        loss='soft_l1',x_scale='jac',max_nfev=300)
    p,s=unpack(sol.x)
    if not sol.success or np.any(p<=0) or not np.isfinite(p).all():
        raise ValueError('fit failed')
    return p,dict(relative_scale=s.tolist(),residual_px=(a-s[:,None]*p).tolist(),
                  median_px=seed.tolist(),mad_px=np.median(abs(a-seed),axis=0).tolist())
