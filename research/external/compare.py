"""Step 5: bounded external CPU library comparisons, synthetic fixtures only."""
import argparse, hashlib, importlib.metadata as md, json, math, os, pathlib, platform, resource, statistics, time
P=pathlib.Path("step5-output")
P.mkdir(exist_ok=True)
def timed(f):
    t=time.perf_counter()
    value=f()
    return value,(time.perf_counter()-t)*1000
def digest(x):return hashlib.sha256(x).hexdigest()
def versions(*names):return {n:md.version(n) for n in names}
def constraints():
    from ortools.sat.python import cp_model
    from z3 import Int, Solver, Distinct, Or, sat
    import itertools
    N=8
    def reference():
        return sorted(p for p in itertools.permutations(range(N)) if len({v+i for i,v in enumerate(p)})==N and len({v-i for i,v in enumerate(p)})==N)
    def cp():
        m=cp_model.CpModel()
        q=[m.new_int_var(0,N-1,f"q{i}") for i in range(N)]
        m.add_all_different(q);m.add_all_different([v+i for i,v in enumerate(q)]);m.add_all_different([v-i for i,v in enumerate(q)])
        class Collector(cp_model.CpSolverSolutionCallback):
            def __init__(self):super().__init__();self.rows=[]
            def on_solution_callback(self):self.rows.append(tuple(self.value(v) for v in q))
        s=cp_model.CpSolver();s.parameters.num_search_workers=1;s.parameters.enumerate_all_solutions=True
        c=Collector();assert s.solve(m,c)==cp_model.OPTIMAL
        return sorted(c.rows)
    def smt():
        q=[Int(f"q{i}") for i in range(N)];s=Solver()
        s.add(*[v>=0 for v in q],*[v<N for v in q],Distinct(q),Distinct([v+i for i,v in enumerate(q)]),Distinct([v-i for i,v in enumerate(q)]))
        a=[]
        while s.check()==sat:
            model=s.model();row=tuple(model.eval(v).as_long() for v in q);a.append(row);s.add(Or(*[v!=a for v,a in zip(q,row)]))
        from z3 import unsat
        assert s.check()==unsat
        return sorted(a)
    r,rt=timed(reference);c,ct=timed(cp);z,zt=timed(smt)
    assert r==c==z and len(r)==92
    m=cp_model.CpModel();x=m.new_int_var(0,1,"x");m.add(x==0);m.add(x==1)
    assert cp_model.CpSolver().solve(m)==cp_model.INFEASIBLE
    return dict(versions=versions("ortools","z3-solver"),solutions=len(r),sha256=digest(json.dumps(r).encode()),reference_ms=rt,cp_sat_ms=ct,z3_ms=zt,infeasible_detected=True)
def catalogue():
    import numpy as np, duckdb, pyarrow as pa, pyarrow.parquet as pq
    n=1_000_000
    ids=np.arange(n,dtype=np.int64); x=ids%101-50; y=ids//101%101-50; z=ids//10201%101-50
    file=P/"catalogue.parquet"
    _,write=timed(lambda:pq.write_table(pa.table(dict(id=ids,x=x,y=y,z=z)),file,row_group_size=50000,compression="zstd"))
    expected,nt=timed(lambda:ids[(x*x+y*y+z*z<=100)&(x>=0)])
    con=duckdb.connect();con.execute("SET threads=1")
    def query():return con.execute("SELECT id FROM read_parquet(?) WHERE x BETWEEN 0 AND 10 AND y BETWEEN -10 AND 10 AND z BETWEEN -10 AND 10 AND x*x+y*y+z*z<=100 ORDER BY id",[str(file)]).fetchnumpy()["id"]
    got,cold=timed(query);warm=[timed(query)[1] for _ in range(5)]
    assert np.array_equal(expected,got) and len(got)>0
    con.close()
    return dict(versions=versions("numpy","duckdb","pyarrow"),rows=n,selected=len(got),sha256=digest(got.astype("<i8").tobytes()),parquet_bytes=file.stat().st_size,write_ms=write,numpy_in_memory_ms=nt,duckdb_first_query_ms=cold,duckdb_warm_median_ms=statistics.median(warm))
def physics():
    import rebound, numpy as np
    from scipy.integrate import solve_ivp
    from astropy import units as u
    from astropy.coordinates import SkyCoord
    c=SkyCoord(ra=90*u.deg,dec=0*u.deg,distance=10*u.pc,frame="icrs")
    assert np.allclose(c.cartesian.xyz.to_value(u.pc),[0,10,0],atol=1e-12)
    assert math.isclose((1*u.pc).to_value(u.au),206264.806247,rel_tol=1e-8)
    end=2*math.pi*100
    def rb(name):
        s=rebound.Simulation();s.G=1;s.add(m=1);s.add(m=0,a=1,e=0);s.integrator=name;s.dt=2*math.pi/100
        s.integrate(end);p=s.particles[1];pos=np.array([p.x,p.y,p.z]);energy=.5*(p.vx*p.vx+p.vy*p.vy+p.vz*p.vz)-1/np.linalg.norm(pos)
        return dict(position_error=float(np.linalg.norm(pos-[1,0,0])),energy_error=abs(energy+.5))
    results={}
    for name in ["ias15","whfast"]:
        val,ms=timed(lambda:rb(name));assert val["position_error"]<1e-6 and val["energy_error"]<1e-8;results[name]={**val,"ms":ms}
    def f(t,y):
        r=y[:3];return np.r_[y[3:],-r/np.linalg.norm(r)**3]
    sol,ms=timed(lambda:solve_ivp(f,(0,end),[1,0,0,0,1,0],method="DOP853",rtol=1e-11,atol=1e-13))
    assert sol.success
    r=sol.y[:3,-1];v=sol.y[3:,-1];err=float(np.linalg.norm(r-[1,0,0]));ee=abs(.5*float(v@v)-1/np.linalg.norm(r)+.5)
    assert err<1e-5 and ee<1e-8
    results["scipy_dop853"]=dict(position_error=err,energy_error=ee,ms=ms)
    return dict(versions=versions("rebound","scipy","astropy","numpy"),periods=100,coordinate_check=True,integrators=results)
def geometry():
    from pxr import Usd,UsdGeom,Gf
    import trimesh,numpy as np
    root=P/"branch.usda";s=Usd.Stage.CreateNew(str(root));UsdGeom.SetStageMetersPerUnit(s,1.0);UsdGeom.SetStageUpAxis(s,UsdGeom.Tokens.z)
    world=UsdGeom.Xform.Define(s,"/World");p=world.GetPrim();v=p.GetVariantSets().AddVariantSet("candidate")
    for name,tx in [("a",2.),("b",-2.)]:
        v.AddVariant(name);v.SetVariantSelection(name)
        with v.GetVariantEditContext():
            cube=UsdGeom.Cube.Define(s,"/World/Cube");cube.CreateSizeAttr(2.);cube.AddTranslateOp().Set(Gf.Vec3d(tx,0,0))
    v.SetVariantSelection("a");s.GetRootLayer().Save()
    def replay():
        st=Usd.Stage.Open(str(root));vs=st.GetPrimAtPath("/World").GetVariantSets().GetVariantSet("candidate");vals={}
        for name in ["a","b"]:
            vs.SetVariantSelection(name)
            t=UsdGeom.Xformable(st.GetPrimAtPath("/World/Cube")).ComputeLocalToWorldTransform(Usd.TimeCode.Default()).ExtractTranslation();vals[name]=list(t)
        return vals
    vals,ms=timed(replay);assert vals=={"a":[2.,0.,0.],"b":[-2.,0.,0.]}
    # glTF convention Y-up; explicit conversion from Z-up source.
    box=trimesh.creation.box(extents=[2.,3.,4.]);box.apply_translation([2.,0.,1.]);box.apply_transform(trimesh.transformations.rotation_matrix(-math.pi/2,[1,0,0]));assert np.allclose(box.bounds,[[1.,-1.,-1.5],[3.,3.,1.5]],atol=1e-8)
    glb=P/"candidate.glb";_,export_ms=timed(lambda:box.export(glb))
    loaded,import_ms=timed(lambda:trimesh.load(str(glb),force="mesh"))
    assert np.allclose(loaded.bounds,box.bounds,atol=1e-6) and len(loaded.faces)==12
    assert math.isclose(loaded.volume,24.,rel_tol=1e-6)
    return dict(versions=versions("usd-core","trimesh","numpy"),variants=vals,usd_replay_ms=ms,usd_sha256=digest(root.read_bytes()),glb_sha256=digest(glb.read_bytes()),glb_faces=len(loaded.faces),volume=float(loaded.volume),export_ms=export_ms,import_ms=import_ms)
def rendering():
    import mitsuba as mi,numpy as np
    mi.set_variant("scalar_rgb")
    def render(x):
        scene=mi.load_dict({"type":"scene","integrator":{"type":"path","max_depth":2},"sensor":{"type":"perspective","to_world":mi.ScalarTransform4f().look_at(origin=mi.ScalarPoint3f(0,0,5),target=mi.ScalarPoint3f(0,0,0),up=mi.ScalarPoint3f(0,1,0)),"fov":45,"sampler":{"type":"independent","sample_count":8},"film":{"type":"hdrfilm","width":64,"height":64,"rfilter":{"type":"box"}}},"light":{"type":"constant","radiance":{"type":"rgb","value":[0.5,0.5,0.5]}},"sphere":{"type":"sphere","center":[x,0,0],"radius":0.8,"bsdf":{"type":"diffuse","reflectance":{"type":"rgb","value":[0.15,0.45,0.75]}}}})
        return np.array(mi.render(scene,seed=17,spp=8),dtype=np.float32)
    target,t=timed(lambda:render(.5))
    scores=[];times=[]
    for x in [-.5,0.,.5,1.]:
        a,ms=timed(lambda:render(x));assert a.shape==(64,64,3) and np.isfinite(a).all();scores.append(float(np.mean((a-target)**2)));times.append(ms)
    assert np.std(target)>1e-4 and int(np.argmin(scores))==2 and scores[2]<1e-10 and min(scores[:2]+scores[3:])>1e-6
    from PIL import Image
    Image.fromarray(np.uint8(np.clip(target,0,1)**(1/2.2)*255)).save(P/"target.png")
    return dict(versions=versions("mitsuba","drjit","numpy","Pillow"),backend=mi.variant(),dimensions=[64,64],spp=8,target_ms=t,candidate_positions=[-.5,0.,.5,1.],mse=scores,render_ms=times,selected_position=.5)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("case",choices=["constraints","catalogue","physics","geometry","rendering"]);args=a.parse_args()
    result=globals()[args.case]()
    out=dict(case=args.case,passed=True,python=platform.python_version(),cpu_count=os.cpu_count(),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,**result)
    (P/"result.json").write_text(json.dumps(out,indent=2)+"\n");print("STEP5_RESULT="+json.dumps(out,sort_keys=True),flush=True)
