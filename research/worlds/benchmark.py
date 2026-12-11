"""Independent CPU workers. All worlds are synthetic, not observations."""
import argparse,collections,heapq,itertools,math,platform,resource,time
from pathlib import Path
import numpy as np
from PIL import Image
if __package__:
    from .world import VERSION,field,field_scalar,point,digest,dump,mesh,verify_mesh,require
else:
    from world import VERSION,field,field_scalar,point,digest,dump,mesh,verify_mesh,require
SEEDS=[17,41,302,2026]
def timed(fn,repeats=3):
    values=[];result=None
    for _ in range(repeats):
        t=time.perf_counter();result=fn();values.append((time.perf_counter()-t)*1000)
    return result,float(np.median(values))
def terrain(out):
    rows=[]
    for seed in SEEDS:
        for n in (64,128,256):
            h,ms=timed(lambda:field(seed,n))
            require(np.array_equal(h,field(seed,n)),"repeat generation mismatch")
            require(h.min()>=0 and h.max()<=100,"height out of range")
            # Scalar oracle on a bounded patch and random-free deterministic probes.
            patch=field_scalar(seed,16,13,19)
            require(np.array_equal(patch,h[19:35,13:29]),"scalar/vector mismatch")
            k=n//2
            stitched=np.block([[field(seed,k,0,0),field(seed,k,k,0)],[field(seed,k,0,k),field(seed,k,k,k)]])
            require(np.array_equal(h,stitched),"chunk seams")
            v,f=mesh(h);m=verify_mesh(h,v,f)
            np.save(out/f"height-{seed}-{n}.npy",h,allow_pickle=False)
            rows.append({"seed":seed,"size":n,"height_sha256":digest(h),"min":int(h.min()),"max":int(h.max()),"generation_median_ms":ms,"scalar_checks":256,"chunk_count":4,"mesh":m})
    # Repeatable overview, not a physical rendering or observation.
    h=field(302,256);palette=np.array([[22,47,77],[42,91,116],[78,130,87],[160,146,100],[218,212,198]],dtype=np.uint8)
    img=palette[np.digitize(h,[25,40,60,75])]
    Image.fromarray(img).save(out/"procedural-terrain.png")
    return {"worlds":len(rows),"cells":sum(r["size"]**2 for r in rows),"rows":rows,"policy":"synthetic Z-up height field, integer arbitrary units; not terrain observations"}
def neighbors(p,h):
    y,x=p;n,m=h.shape
    for dy,dx in ((0,1),(1,0),(0,-1),(-1,0)):
        a,b=y+dy,x+dx
        if 0<=a<n and 0<=b<m:
            # All cells traversable, nonnegative symmetric edge costs.
            yield (a,b),1+abs(int(h[a,b])-int(h[y,x]))
def search(h,start,goal,astar):
    def heuristic(p):return abs(p[0]-goal[0])+abs(p[1]-goal[1]) if astar else 0
    heap=[(heuristic(start),0,start)];dist={start:0};prev={};expanded=0
    while heap:
        _,g,p=heapq.heappop(heap)
        if g!=dist[p]:continue
        expanded+=1
        if p==goal:
            route=[p]
            while p!=start:p=prev[p];route.append(p)
            return g,route[::-1],expanded
        for q,w in neighbors(p,h):
            if g+w<dist.get(q,10**20):
                dist[q]=g+w;prev[q]=p;heapq.heappush(heap,(g+w+heuristic(q),g+w,q))
    raise ValueError("unreachable")
def path_cost(h,p):
    require(all(abs(a[0]-b[0])+abs(a[1]-b[1])==1 for a,b in zip(p,p[1:])),"invalid path edge")
    return sum(1+abs(int(h[a])-int(h[b])) for a,b in zip(p,p[1:]))
def paths(out):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import dijkstra
    rows=[]
    for seed in SEEDS:
        h=field(seed,64);n=64
        ii=[];jj=[];ww=[]
        for y,x in itertools.product(range(n),repeat=2):
            for (a,b),w in neighbors((y,x),h):ii.append(y*n+x);jj.append(a*n+b);ww.append(w)
        graph=coo_matrix((ww,(ii,jj)),shape=(n*n,n*n)).tocsr()
        for start,goal in [((0,0),(63,63)),((10,52),(50,7)),((31,31),(7,61))]:
            (a,pa,ea),ta=timed(lambda:search(h,start,goal,True))
            (b,pb,eb),tb=timed(lambda:search(h,start,goal,False))
            ref,tc=timed(lambda:dijkstra(graph,directed=True,indices=start[0]*n+start[1])[goal[0]*n+goal[1]])
            require(a==b==int(ref)==path_cost(h,pa)==path_cost(h,pb),"optimal path mismatch")
            require(pa[0]==pb[0]==start and pa[-1]==pb[-1]==goal,"endpoints")
            rows.append({"seed":seed,"start":list(start),"goal":list(goal),"cost":a,"astar_path":[list(x) for x in pa],"dijkstra_path":[list(x) for x in pb],"astar_expanded":ea,"dijkstra_expanded":eb,"astar_median_ms":ta,"dijkstra_median_ms":tb,"scipy_dijkstra_median_ms":tc})
    return {"cases":len(rows),"rows":rows,"policy":"optimal in specified finite four-neighbor graph only; cost not real-world travel time"}
def navigation(out):
    # Precompute all 4096 possible worlds under a declared bounded seed grammar.
    seeds=list(range(4096));coords=[(3,7),(19,11),(29,27),(10,26),(23,5),(6,17)]
    t=time.perf_counter();table=np.array([[point(seed,x,y) for x,y in coords] for seed in seeds],dtype=np.int32);index_ms=(time.perf_counter()-t)*1000
    rows=[]
    for target in (17,41,302,2026,3141,4095):
        truth=table[target].tolist();previous=set(seeds)
        for k in (1,2,4,6,7):
            obs=truth[:k] if k<=6 else truth[:]
            if k==7:obs[0]=101 # outside generator support
            count=min(k,6)
            def exact():return np.flatnonzero(np.all(table[:,:count]==np.asarray(obs),axis=1)).tolist()
            got,dt=timed(exact)
            # Independent Python scalar replay against original generator.
            oracle=[s for s in seeds if all(point(s,*coords[j])==v for j,v in enumerate(obs))]
            require(got==oracle and set(got)<=previous,"nonmonotonic or incomplete search")
            require((target in got)==(k!=7),"target validity")
            previous=set(got)
            rows.append({"target_seed":target,"constraints":k,"values":obs,"candidate_seeds":got,"count":len(got),"status":"inconsistent" if not got else "unique" if len(got)==1 else "ambiguous","query_median_ms":dt})
    # Exact finite uniform prior; no claim beyond grammar.
    for target in (17,41,302,2026,3141,4095):
        r=[q for q in rows if q["target_seed"]==target]
        require(r[0]["count"]>1 and r[-2]["count"]==1 and r[-1]["count"]==0,"fixture insufficiently discriminating")
    return {"states":len(seeds),"index_build_ms":index_ms,"coordinate_probes":[list(p) for p in coords],"table_sha256":digest(table),"rows":rows,"cases":len(rows),"policy":"complete only within integer seed range 0..4095; synthetic exact observations, no noisy-data calibration"}
def wave_sequence(n=32, sample_every=4):
    # Same manufactured eigenmode and explicit finite-difference scheme as the Step 23 benchmark.
    c=1.0;T=.25
    require(n in (32,64,128),"unsupported resolution")
    require(sample_every>=1,"invalid sampling")
    x=np.arange(n,dtype=float)/n;y=x[:,None]
    u0=np.sin(2*np.pi*x)[None,:]*np.cos(4*np.pi*y)
    dx=1/n;dt=.2*dx;steps=round(T/dt);dt=T/steps
    require(c*dt/dx<=1/math.sqrt(2),"CFL instability")
    def lap(u):return (np.roll(u,1,0)+np.roll(u,-1,0)+np.roll(u,1,1)+np.roll(u,-1,1)-4*u)/dx**2
    prev=u0.copy();u=u0+.5*(c*dt)**2*lap(u0)
    frames=[u0.copy()];times=[0.]
    for step in range(1,steps+1):
        if step%sample_every==0 or step==steps:
            frames.append(u.copy());times.append(step*dt)
        if step<steps:prev,u=u,2*u-prev+(c*dt)**2*lap(u)
    omega=2*np.pi*math.sqrt(5)*c;analytic=u0*np.cos(omega*T)
    err=float(np.sqrt(np.mean((u-analytic)**2)))
    w2=(4*c*c/dx**2)*(math.sin(math.pi/n)**2+math.sin(2*math.pi/n)**2)
    theta=2*math.asin(dt*math.sqrt(w2)/2)
    replay=float(np.max(np.abs(u0*np.cos(theta*steps)-u)))
    require(np.isfinite(u).all() and replay<1e-10,"discrete eigenmode replay")
    return {"n":n,"steps":steps,"dt":dt,"cfl":c*dt/dx,"l2_error":err,"max_discrete_replay_error":replay,"times":times,"frames":frames}
def wave(out):
    rows=[]
    for n in (32,64,128):
        result,ms=timed(lambda:wave_sequence(n,n*2))
        np.save(out/f"wave-{n}.npy",result["frames"][-1],allow_pickle=False)
        rows.append({**{k:v for k,v in result.items() if k not in ("times","frames")},"median_ms":ms})
    rates=[math.log(rows[i-1]["l2_error"]/rows[i]["l2_error"],2) for i in (1,2)]
    require(all(1.8<r<2.2 for r in rates),"second order convergence not established")
    return {"rows":rows,"convergence_orders":rates,"policy":"linear periodic constant-speed scalar wave, analytic manufactured solution only; no fluid/elastic/gravity coupling"}
def main():
    import json
    p=argparse.ArgumentParser();p.add_argument("--mode",choices=["terrain","paths","navigation","wave"],required=True);p.add_argument("--output",required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    r={"status":"PASS_EXECUTION","mode":a.mode,"generator":VERSION,**globals()[a.mode](out),"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"python":platform.python_version(),"numpy":np.__version__}
    dump(out/"result.json",r);print("WORLD_RESULT "+json.dumps(r,sort_keys=True),flush=True)
if __name__=="__main__":main()
