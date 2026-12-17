"""Project a symmetric two-row grid into its feasible footprint (metres)."""
from math import isfinite

def post_grid(count, target_span, target_offset, bottom, top, core_depth,
              diameter=.34, clearance=.01):
    if type(count) is not int or not 2 <= count <= 40:
        raise ValueError("column count")
    dims=(target_span,target_offset,*bottom,*top,core_depth,diameter)
    if (not all(isfinite(v) and v>0 for v in dims)
            or not isfinite(clearance) or clearance<0):
        raise ValueError("invalid footprint")
    # Both end discs must lie inside both centred rectangular footprints.
    edge=diameter/2+clearance
    max_span=min(bottom[0],top[0])-2*edge
    min_span=(count-1)*(diameter+clearance)
    max_offset=min(bottom[1],top[1])/2-edge
    min_offset=core_depth/2+edge
    if min_span>max_span or min_offset>max_offset:
        raise ValueError("no feasible post grid: check count, footprint and core")
    span=min(max_span,max(min_span,target_span))
    offset=min(max_offset,max(min_offset,target_offset))
    return [(span*(i/(count-1)-.5),side*offset)
            for i in range(count) for side in (-1,1)]
