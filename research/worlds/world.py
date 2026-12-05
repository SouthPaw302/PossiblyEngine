"""Versioned integer procedural world. No external assets, random API or implicit units."""
import hashlib,json
import numpy as np
VERSION="possibly.procedural-grid.v1"
def require(ok,msg):
    if not ok:raise ValueError(msg)
def digest(x):return hashlib.sha256(np.asarray(x,dtype="<i4",order="C").tobytes()).hexdigest()
def dump(path,d):path.write_text(json.dumps(d,sort_keys=True,indent=2,allow_nan=False)+"\n")
def lattice(seed,x,y):
    # Fixed uint32 arithmetic; vector/scalar code uses identical specified hash.
    a=(int(seed)*0x9e3779b1+int(x)*0x85ebca77+int(y)*0xc2b2ae3d)&0xffffffff
    a=((a^(a>>16))*0x7feb352d)&0xffffffff
    a=((a^(a>>15))*0x846ca68b)&0xffffffff
    return ((a^(a>>16))&0xffffffff)%101
def point(seed,x,y):
    total=0
    for step,weight in ((16,4),(8,2),(4,1)):
        i,j=x//step,y//step;u,v=x%step,y%step
        val=(lattice(seed,i,j)*(step-u)*(step-v)+lattice(seed,i+1,j)*u*(step-v)+lattice(seed,i,j+1)*(step-u)*v+lattice(seed,i+1,j+1)*u*v)//(step*step)
        total+=weight*val
    return total//7
def field_scalar(seed,n,x0=0,y0=0):
    return np.array([[point(seed,x0+x,y0+y) for x in range(n)] for y in range(n)],dtype=np.int32)
def field(seed,n,x0=0,y0=0):
    require(n>0 and n<=1024,"bounded grid")
    y,x=np.indices((n,n),dtype=np.int64);x+=x0;y+=y0
    total=np.zeros((n,n),dtype=np.int64)
    def h(i,j):
        a=(seed*0x9e3779b1+i*0x85ebca77+j*0xc2b2ae3d)&0xffffffff
        # unsigned avoids overflow ambiguity in multiplication.
        a=a.astype(np.uint64);a=((a^(a>>16))*np.uint64(0x7feb352d))&np.uint64(0xffffffff)
        a=((a^(a>>15))*np.uint64(0x846ca68b))&np.uint64(0xffffffff)
        return (((a^(a>>16))&np.uint64(0xffffffff))%101).astype(np.int64)
    for step,weight in ((16,4),(8,2),(4,1)):
        i,j=x//step,y//step;u,v=x%step,y%step
        total+=weight*((h(i,j)*(step-u)*(step-v)+h(i+1,j)*u*(step-v)+h(i,j+1)*(step-u)*v+h(i+1,j+1)*u*v)//(step*step))
    return (total//7).astype(np.int32)
def mesh(h):
    # Height field in synthetic right-handed Z-up units, x=column, y=row.
    n,m=h.shape;y,x=np.indices((n,m));v=np.stack([x,y,h],axis=-1).reshape(-1,3).astype(np.int32)
    a=(y[:-1,:-1]*m+x[:-1,:-1]).ravel()
    f=np.stack([np.stack([a,a+1,a+m],axis=1),np.stack([a+1,a+m+1,a+m],axis=1)],axis=1).reshape(-1,3).astype(np.int32)
    return v,f
def verify_mesh(h,v,f):
    n,m=h.shape
    require(v.shape==(n*m,3) and f.shape==(2*(n-1)*(m-1),3),"mesh dimensions")
    require(np.array_equal(v[:,2],h.ravel()) and np.all(f>=0) and np.all(f<len(v)),"mesh links")
    p=v[f].astype(np.int64);normal=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
    require(np.all(normal[:,2]==1),"winding or degenerate projected face")
    edges=np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1)
    _,counts=np.unique(edges,axis=0,return_counts=True)
    require(np.all((counts==1)|(counts==2)) and int((counts==1).sum())==2*(n-1)+2*(m-1),"boundary topology")
    require(len(v)-len(counts)+len(f)==1,"Euler characteristic of disk")
    return {"vertices":len(v),"triangles":len(f),"edges":len(counts),"boundary_edges":int((counts==1).sum()),"euler_characteristic":1,"vertex_sha256":digest(v),"triangle_sha256":digest(f)}
