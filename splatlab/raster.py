"""Tile-binned Gaussian compositing + analytic gradients. Order and binning frozen per step."""
import warp as wp
import numpy as np

@wp.kernel
def raster(g:wp.array2d(dtype=float), ids:wp.array(dtype=int), offsets:wp.array(dtype=int),
           w:int, target:wp.array2d(dtype=float), out:wp.array2d(dtype=float), grad:wp.array2d(dtype=float)):
    p=wp.tid()
    x=p%w
    y=p//w
    tile=(y//16)*((w+15)//16)+x//16
    for phase in range(2):
        T=float(1.)
        rgb=wp.vec3(0.,0.,0.)
        for n in range(offsets[tile],offsets[tile+1]):
            i=ids[n]
            dx=float(x)-g[i,0]
            dy=float(y)-g[i,1]
            u=g[i,2]*dx+g[i,3]*dy
            v=g[i,3]*dx+g[i,4]*dy
            q=dx*u+dy*v
            if q>12.0:
                continue
            s=wp.exp(-0.5*q)
            a=g[i,5]*s
            col=wp.vec3(g[i,6],g[i,7],g[i,8])
            rgb=rgb+T*a*col
            if phase==1:
                final=wp.vec3(out[p,0],out[p,1],out[p,2])
                err=final-wp.vec3(target[p,0],target[p,1],target[p,2])
                da=wp.dot(err,T*col-(final-rgb)/(1.0-a))
                b=da*a
                wp.atomic_add(grad,i,0,b*u)
                wp.atomic_add(grad,i,1,b*v)
                wp.atomic_add(grad,i,2,0.5*b*u*u)
                wp.atomic_add(grad,i,3,b*u*v)
                wp.atomic_add(grad,i,4,0.5*b*v*v)
                wp.atomic_add(grad,i,5,da*s)
                for c in range(3):
                    wp.atomic_add(grad,i,6+c,T*a*err[c])
            T=T*(1.0-a)
            if T<0.0001:
                break
        if phase==0:
            for c in range(3):
                out[p,c]=rgb[c]
            out[p,3]=1.0-T

def render(uv,depth,cov,attrs,image):
    h,w=image.shape[:2]
    g,ids,offsets=bin_tiles(uv,depth,cov,attrs,h,w)
    def arr(a,dtype):
        return wp.array(np.ascontiguousarray(a),dtype=dtype,device='cuda:0')
    out=wp.zeros((h*w,4),dtype=float,device='cuda:0')
    grad=wp.zeros(g.shape,dtype=float,device='cuda:0')
    wp.launch(raster,h*w,inputs=[arr(g,wp.float32),arr(ids,wp.int32),arr(offsets,wp.int32),w,
              arr(image.reshape(-1,3),wp.float32),out,grad],device='cuda:0')
    return out.numpy().reshape(h,w,4),grad.numpy().astype(float)


def bin_tiles(uv,depth,cov,attrs,h,w):
    r=np.sqrt(12*cov.diagonal(axis1=1,axis2=2))
    size=np.array([(w+15)//16,(h+15)//16])
    lo=np.clip(np.floor((uv-r)/16),0,size).astype(int)
    hi=np.clip(np.floor((uv+r)/16)+1,0,size).astype(int)
    span=hi-lo
    count=span.prod(axis=1)
    count[depth<=0]=0
    order=np.argsort(depth)
    ids=np.repeat(order,count[order])
    j=np.arange(len(ids))-np.repeat(np.cumsum(count[order])-count[order],count[order])
    t=lo[ids,0]+j%span[ids,0]+(lo[ids,1]+j//span[ids,0])*size[0]
    offsets=np.r_[0,np.cumsum(np.bincount(t,minlength=size.prod()))]
    ids=ids[np.argsort(t,kind='stable')]
    inv=np.linalg.inv(cov)
    g=np.c_[uv,inv[:,0,:],inv[:,1,1],attrs]
    return g,ids,offsets
