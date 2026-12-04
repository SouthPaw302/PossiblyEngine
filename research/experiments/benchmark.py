import numpy as np, time, json, os, platform, concurrent.futures as cf, hashlib
from scipy.optimize import least_squares
# Synthetic benchmark: 3D position candidates, four spherical observations.
rng=np.random.default_rng(20261204)
n=1000000
p=rng.uniform(-20,20,(n,3)); target=np.array([2.,-1.,3.]); centers=np.array([[0.,0.,0.],[4.,0.,0.],[0.,4.,0.],[0.,0.,4.]])
ranges=np.linalg.norm(target-centers,axis=1)
def residual(x):return np.linalg.norm(x-centers,axis=1)-ranges
def mask(a):
 keep=np.ones(len(a),bool)
 for c,r in zip(centers,ranges):
  keep &= np.abs(np.linalg.norm(a-c,axis=1)-r)<=.25
 return np.flatnonzero(keep)
def shard(t):
 offset,a=t; return mask(a)+offset
def measure(f):
 ts=[];v=None
 for _ in range(3):
  t=time.perf_counter();v=f();ts.append(time.perf_counter()-t)
 return v,round(float(np.median(ts))*1000,3)
idx,t=measure(lambda:mask(p));out={'environment':{'python':platform.python_version(),'numpy':np.__version__,'cpu_count':os.cpu_count(),'cpu_quota':open('/sys/fs/cgroup/cpu.max').read().strip() if os.path.exists('/sys/fs/cgroup/cpu.max') else None},'n':n,'serial_ms':t,'matches':len(idx),'parallel':[]}
assert len(idx)==8
for w in [2,4,8,20]:
 parts=np.array_split(p,w); offsets=np.cumsum([0]+[len(a) for a in parts[:-1]])
 with cf.ThreadPoolExecutor(max_workers=w) as pool:
  result,dt=measure(lambda:np.concatenate(list(pool.map(shard,zip(offsets,parts)))))
 assert np.array_equal(result,idx)
 out['parallel'].append({'workers':w,'ms':dt,'same':bool(np.array_equal(result,idx)),'speedup':round(t/dt,2) if dt else None})
A=2*(centers[1:]-centers[0]);b=ranges[0]**2-ranges[1:]**2+np.sum(centers[1:]**2,axis=1)-np.sum(centers[0]**2)
x,dt=measure(lambda:np.linalg.solve(A,b)); y,dt2=measure(lambda:least_squares(residual,np.zeros(3)).x)
assert np.linalg.norm(x-target)<1e-8 and np.linalg.norm(y-target)<1e-8
out['inverse']={'algebra':{'ms':dt,'position':x.tolist(),'error':float(np.linalg.norm(x-target))},'least_squares':{'ms':dt2,'position':y.tolist(),'error':float(np.linalg.norm(y-target))}}
state={'schema':'possibly.state.v0','frame':'synthetic-cartesian','units':'arbitrary','position':x.tolist(),'observations':ranges.tolist(),'truth_class':'derived'}; payload=json.dumps(state,sort_keys=True); q=json.loads(payload); assert np.allclose(residual(np.array(q['position'])),0); assert q['truth_class']=='derived'; out['state_roundtrip']={'passed':True,'sha256':hashlib.sha256(payload.encode()).hexdigest()};print(json.dumps(out,indent=2))
