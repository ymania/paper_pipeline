from .grid import post_grid
import re, math

def validate(scenes):
    ids=set()
    if not scenes: raise ValueError('no scenes')
    for c in scenes:
        key=c['scene'].upper()
        if (not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,39}',c['scene'])
            or re.fullmatch('CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]',key)
            or key in ids or c['method'] not in RULES):
            raise ValueError(c['scene'])
        ids.add(key)

def tiers(p,c):
    n=len(c['bands'])
    if not n or len(p)!=2*n-1: raise ValueError('tier schema')
    k=c.get('posts_per_side',7)
    if type(k)!=int or not 2<=k<=40: raise ValueError('posts')
    w=p[0]
    yield 'Base',p[n-1]*1.1,p[n-1]*.7,.8,1,0,'AFA69A',[(0,0,0)]
    z=.8
    for i in reversed(range(n)):
        h=2.3 if i==n-1 else p[n+i]-1.1
        yield f'Core{i}',w*.68,w*.36,h,1,0,'BF8B61',[(0,0,z)]
        if c.get("fit_support",True):
            bottom=(p[i+1]*.72,p[i+1]*.63*.72) if i<n-1 else (p[i]*1.1,p[i]*.7)
            xy=post_grid(k,w*.852,w*.218,bottom,(p[i],p[i]*.63),w*.36)
        else:
            xy=[(w*.852*(q/(k-1)-.5),s*w*.218) for q in range(k) for s in (-1,1)]
        yield f'Post{i}',.34,0,h,1,1,'A93E2B',[(x,y,z) for x,y in xy]
        z+=h
        yield f'Roof{i}',p[i],p[i]*.63,1.1 if i else 2.2,.72 if i else .32,0,'546577',[(0,0,z)]
        z+=1.1

def radial(p,c):
    r,=p
    corners=[(a*r,b*r) for a in (1,-1) for b in (1,-1)]
    towers=[(x*2.05/math.sqrt(2),y*2.05/math.sqrt(2)) for x,y in corners]
    yield 'Hall',2.6*r,2.6*r,1.25*r,1,0,'E5D0A7',[(0,0,0)]
    yield 'Drum',2.08*r,0,.46*r,1,1,'C4AD86',[(0,0,1.25*r)]
    yield 'Dome',2*r,0,r,0,1,'7393AB',[(0,0,1.71*r)]
    yield 'Tower',.22*r,0,3.25*r,1,1,'E5CFAD',[(x,y,0) for x,y in towers]
    yield 'Spire',.24*r,.24*r,.58*r,.05,0,'55748E',[(x,y,3.25*r) for x,y in towers]
    yield 'Band',.32*r,0,.08*r,1,1,'BE9757',[(x,y,(2.05+.41*j)*r) for x,y in towers for j in range(3)]
    yield 'Satellite',.53*r,0,.265*r,0,1,'7393AB',[(x,y,1.25*r) for x,y in corners]

RULES={'eaves':tiers,'dome':radial}

def compile_scene(c,p):
    validate([c])
    if not all(0<x<200 for x in p): raise ValueError('dimensions')
    rows=[]
    keys=set()
    for key,w,l,h,t,b,color,points in RULES[c['method']](p,c):
        if key in keys or min(w,h)<=0 or (not b and l<=0) or not points:
            raise ValueError(key)
        keys.add(key)
        rows.append(('DEF',key,w,l,h,t,b))
        rows.extend(('PUT',key,*xyz,color) for xyz in points)
    return ['\t'.join(map(str,('AB23',c['scene'],*row))) for row in rows]
