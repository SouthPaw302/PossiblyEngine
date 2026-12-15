"""Step 26: typed, bounded solvers over immutable v1 snapshots.

Exact statuses describe the declared generator only. Estimates and partial
results never constitute a proof. No network, dynamic code, or model authority.
"""
from __future__ import annotations
from fractions import Fraction as F
from decimal import Decimal
from itertools import product
import math
import time
from pathlib import Path
import os
import tempfile
from .contract import (ContractError, canonical, parse, identity, hash_bytes, check,
                       exact_keys, decimal, named, _in_domain, validate, ref, unit)

VERSION = "possibly.solver.v1"
MAX_ROWS = 4096
MAX_VARS = 32
MAX_OUTPUT_BYTES = 1_200_000
CAPABILITIES = {
    "finite": {"generators": ["cartesian-v1","finite-rows-v1"], "exact": True},
    "posterior": {"generators": ["cartesian-v1","finite-rows-v1"], "exact": False},
    "linear": {"generators": ["rational-linear-v1"], "exact": True},
    "range-fit": {"generators": ["range-fit-v1"], "exact": False},
}
PREDICATES = {"eq","ne","lt","le","gt","ge","square_eq","linear_eq","distance2_eq","in_set"}

def config_digest(config):
    return hash_bytes(canonical(config))

def method(name, config, version="1"):
    return {"name":name,"version":version,"config_sha256":config_digest(config)}

def _fraction(s):
    return F(decimal(s))

def _ratio(x):
    x=F(x)
    return {"numerator":str(x.numerator),"denominator":str(x.denominator)}

def _num(x):
    """Finite binary64 result as canonical decimal, never exact arithmetic."""
    check(math.isfinite(float(x)), "nonfinite numerical result")
    s=format(Decimal(repr(float(x))),"f")
    if "." in s:
        s=s.rstrip("0").rstrip(".")
    s="0" if s=="-0" else s
    decimal(s)
    return s

def _weight_num(x):
    """Bounded decimal representation for probabilities below the v1 digit limit."""
    if 0 < x < 1e-110:
        return "0"
    return _num(x)


def _int(x, label, lo, hi):
    check(type(x) is int and lo<=x<=hi,"invalid "+label)
    return x

def _same_units(s, names):
    check(len({s["variables"][n]["unit"] for n in names})==1,"predicate unit mismatch")

def _compile(s):
    """Typed whitelist; parameters are never evaluated as code."""
    result=[]
    for p in s["predicates"]:
        op=p["operator"]; names=p["variables"]; params=p["parameters"]
        check(op in PREDICATES,"unsupported predicate "+op)
        check(len(names)==len(set(names)),"duplicate predicate variable")
        _same_units(s,names)
        if op in {"eq","ne","lt","le","gt","ge","square_eq"}:
            exact_keys(params,{"value"});check(len(names)==1,"unary predicate")
            v=_fraction(params["value"]);n=names[0]
            if op=="square_eq":
                fn=lambda r,n=n,v=v:r[n]*r[n]==v
            else:
                cmp={"eq":lambda a,b:a==b,"ne":lambda a,b:a!=b,"lt":lambda a,b:a<b,"le":lambda a,b:a<=b,"gt":lambda a,b:a>b,"ge":lambda a,b:a>=b}[op]
                fn=lambda r,n=n,v=v,cmp=cmp:cmp(r[n],v)
        elif op=="in_set":
            exact_keys(params,{"values"});check(len(names)==1,"unary set")
            check(type(params["values"]) is list and len(params["values"])<=MAX_ROWS,"set bound")
            vals=frozenset(_fraction(v) for v in params["values"]);n=names[0]
            fn=lambda r,n=n,vals=vals:r[n] in vals
        elif op=="linear_eq":
            exact_keys(params,{"coefficients","rhs"})
            check(type(params["coefficients"]) is list and len(params["coefficients"])==len(names),"coefficient shape")
            coefficients=tuple(_fraction(x) for x in params["coefficients"]);rhs=_fraction(params["rhs"])
            fn=lambda r,names=tuple(names),co=coefficients,rhs=rhs:sum((r[n]*c for n,c in zip(names,co)),F(0))==rhs
        else:
            exact_keys(params,{"center","value"});check(type(params["center"]) is list and len(params["center"])==len(names),"distance center shape")
            center=tuple(_fraction(x) for x in params["center"]);v=_fraction(params["value"]);check(v>=0,"negative squared distance")
            fn=lambda r,names=tuple(names),center=center,v=v:sum((r[n]-c)**2 for n,c in zip(names,center))==v
        result.append(fn)
    return result

def _inputs(store,state_id,cap,config):
    check(cap in CAPABILITIES,"unknown solver capability")
    state=store.get(state_id)
    check(state is not None and state["kind"]=="state","solver requires snapshot")
    validate(state,store.get)
    b=state["body"];space=store.get(b["space_id"]);s=space["body"]
    validate(space,store.get)
    check(s["generator"]["name"] in CAPABILITIES[cap]["generators"],"incompatible generator")
    check(s["generator"]["version"]=="1" and s["generator"]["config_sha256"]==config_digest(config),"generator config/version mismatch")
    check(len(s["variables"])<=MAX_VARS,"solver variable cap")
    obs=[];ignored=[]
    for i in b["evidence_ids"]:
        e=store.get(i);validate(e,store.get);e=e["body"]
        if e["class"]=="observation":
            obs.append((i,e))
        else:
            ignored.append(i)
    return b,s,obs,ignored

def _budget(s,limit,timeout_ms):
    limit=s["budget"]["max_candidates"] if limit is None else _int(limit,"limit",1,s["budget"]["max_candidates"])
    timeout_ms=s["budget"]["timeout_ms"] if timeout_ms is None else _int(timeout_ms,"timeout",1,s["budget"]["timeout_ms"])
    return min(limit,1_000_000),min(timeout_ms,120_000)

def _rows(s,config):
    names=sorted(s["variables"])
    if s["generator"]["name"]=="cartesian-v1":
        exact_keys(config,set())
        domains=[]
        for n in names:
            d=s["variables"][n]["domain"];check(d["kind"]=="finite","finite Cartesian domain required")
            domains.append(d["values"])
        total=math.prod(len(d) for d in domains)
        check(total<=9007199254740991,"domain too large for receipt")
        return total,(dict(zip(names,v)) for v in product(*domains))
    exact_keys(config,{"rows"})
    rows=config["rows"];check(type(rows) is list and 0<len(rows)<=MAX_ROWS,"row table bound")
    keys=set()
    for row in rows:
        exact_keys(row,set(names))
        for n,v in row.items():
            decimal(v);check(_in_domain(s["variables"][n]["domain"],v),"generator row outside domain")
        key=canonical(row);check(key not in keys,"duplicate generator row");keys.add(key)
    return len(rows),iter(rows)

def _observation_constraints(obs,posterior,ignored):
    hard=[];soft=[];used=[]
    for rid,e in obs:
        k=e["uncertainty"]["kind"];n=e["variable"];v=_fraction(e["value"])
        if k=="exact":
            hard.append(lambda row,n=n,v=v:row[n]==v);used.append(rid)
        elif k=="stddev" and posterior:
            sigma=_fraction(e["uncertainty"]["sigma"])
            check(sigma>0,"Gaussian sigma must be positive")
            soft.append((n,v,sigma));used.append(rid)
        else:
            # Intervals describe uncertainty, not automatic hard constraints.
            ignored.append(rid)
    return hard,soft,sorted(used)

def _model(s):
    check(s["prior"]==method("uniform-finite",{}) and s["likelihood"]==method("independent-gaussian",{}),
          "posterior requires declared uniform prior and independent Gaussian likelihood")

def _base(state_id,s,cap,config,limit,timeout_ms):
    return {"schema":VERSION,"state_id":state_id,"capability":cap,"generator":s["generator"],
            "config_sha256":config_digest(config),"budget":{"max_candidates":limit,"timeout_ms":timeout_ms}}

def _finite(store,state_id,cap,config,limit,timeout_ms,clock):
    b,s,obs,ignored=_inputs(store,state_id,cap,config)
    limit,timeout_ms=_budget(s,limit,timeout_ms);deadline=clock()+timeout_ms/1000
    total,rows=_rows(s,config);hard=_compile(s)
    h,soft,used=_observation_constraints(obs,cap=="posterior",ignored);hard+=h
    if cap=="posterior":_model(s)
    candidates=[];scores=[];visited=0;out_bytes=0;reason=None
    for row in rows:
        if clock()>=deadline:
            reason="deadline";break
        if visited>=limit:
            reason="candidate_budget";break
        q={n:_fraction(v) for n,v in row.items()}
        if all(fn(q) for fn in hard):
            size=len(canonical(row))
            if len(candidates)>=MAX_ROWS or out_bytes+size>MAX_OUTPUT_BYTES:
                reason="result_cap";break
            candidates.append(row.copy());out_bytes+=size
            if cap=="posterior":
                # Exact rational chi-square before binary64 log scoring.
                chi=sum(((q[n]-v)/sigma)**2 for n,v,sigma in soft)
                try:
                    score=-0.5*float(chi)
                except OverflowError as exc:
                    raise ContractError("Gaussian score outside numerical range") from exc
                check(math.isfinite(score),"nonfinite Gaussian score")
                scores.append(score)
        visited+=1
    complete=visited==total and reason is None
    if complete:
        status="unconstrained" if not hard and not soft else "inconsistent" if not candidates else "unique" if len(candidates)==1 else "ambiguous"
    else:
        status="timeout" if reason=="deadline" else "partial"
    posterior=None
    if cap=="posterior":
        # No normalized weights for incomplete search; no false coverage.
        if complete and candidates:
            peak=max(scores);weights=[math.exp(x-peak) for x in scores];den=math.fsum(weights)
            posterior={"prior":s["prior"],"likelihood":s["likelihood"],"coverage":"1",
                       "weights":[_weight_num(x/den) for x in weights],
                       "map_index":max(range(len(scores)),key=lambda i:scores[i]),
                       "normalization":"binary64 conditional on full declared finite domain and hard constraints; weights below 1e-110 serialized as zero"}
        else:
            posterior={"prior":s["prior"],"likelihood":s["likelihood"],"coverage":None,"weights":None,"map_index":None,"normalization":None}
    return {**_base(state_id,s,cap,config,limit,timeout_ms),"status":status,"complete":complete,
            "reason":reason,"domain_count":total,"visited":visited,"admitted_count":len(candidates),
            "candidates":candidates,"used_observations":used,"ignored_evidence":sorted(ignored),
            "posterior":posterior,"proof":"exhaustive_declared_domain" if complete else None}

def rational_linear(matrix,rhs,variables):
    """Exact RREF on rational linear equations, over Q only."""
    n=len(variables);check(1<=n<=MAX_VARS and len(set(variables))==n,"linear variables")
    check(len(matrix)==len(rhs) and len(matrix)<=1024,"linear matrix shape")
    a=[]
    for row,y in zip(matrix,rhs):
        check(len(row)==n,"linear row shape");a.append([F(x) for x in row]+[F(y)])
    pivots=[];r=0
    for col in range(n):
        pivot=next((j for j in range(r,len(a)) if a[j][col]),None)
        if pivot is None:continue
        a[r],a[pivot]=a[pivot],a[r];d=a[r][col];a[r]=[x/d for x in a[r]]
        for j in range(len(a)):
            if j!=r and a[j][col]:
                d=a[j][col];a[j]=[x-d*y for x,y in zip(a[j],a[r])]
        pivots.append(col);r+=1
    if any(not any(row[:-1]) and row[-1] for row in a):
        return {"status":"inconsistent","rank":r,"solution":None,"free_variables":None}
    free=[variables[i] for i in range(n) if i not in pivots]
    sol={name:F(0) for name in variables}
    for j,col in enumerate(pivots):sol[variables[col]]=a[j][-1]
    check(all(sum((F(x)*sol[k] for k,x in zip(variables,row)),F(0))==F(y) for row,y in zip(matrix,rhs)),"linear witness residual")
    return {"status":"unconstrained" if not matrix else "ambiguous" if free else "unique","rank":r,
            "solution":{k:_ratio(v) for k,v in sol.items()},"free_variables":free}

def _linear(store,state_id,config,limit,timeout_ms,clock):
    _,s,obs,ignored=_inputs(store,state_id,"linear",config)
    exact_keys(config,set());limit,timeout_ms=_budget(s,limit,timeout_ms)
    names=sorted(s["variables"])
    check(all(v["domain"]["kind"]=="unbounded" for v in s["variables"].values()),"linear solver requires unbounded rational variables")
    _same_units(s,names)
    matrix=[];rhs=[];used=[]
    for p in s["predicates"]:
        check(p["operator"]=="linear_eq","linear solver accepts linear_eq only")
        _compile({**s,"predicates":[p]})
        coeff=dict(zip(p["variables"],map(_fraction,p["parameters"]["coefficients"])))
        matrix.append([coeff.get(n,F(0)) for n in names]);rhs.append(_fraction(p["parameters"]["rhs"]))
    for rid,e in obs:
        if e["uncertainty"]["kind"]=="exact":
            matrix.append([F(n==e["variable"]) for n in names]);rhs.append(_fraction(e["value"]));used.append(rid)
        else:ignored.append(rid)
    start=clock()
    if len(matrix)*len(names)>limit:
        answer={"status":"partial","rank":None,"solution":None,"free_variables":None};reason="candidate_budget"
    else:
        answer=rational_linear(matrix,rhs,names);reason=None
        if (clock()-start)*1000>=timeout_ms:
            answer={"status":"timeout","rank":None,"solution":None,"free_variables":None};reason="deadline"
    return {**_base(state_id,s,"linear",config,limit,timeout_ms),**answer,
            "complete":reason is None,"reason":reason,"used_observations":sorted(used),"ignored_evidence":sorted(ignored),
            "proof":"exact_rref_over_rationals" if reason is None else None}

class _Deadline(Exception):
    pass

def _range_fit(store,state_id,config,limit,timeout_ms,clock):
    _,s,obs,ignored=_inputs(store,state_id,"range-fit",config)
    exact_keys(config,{"coordinates","sensors","initial","tolerance"})
    limit,timeout_ms=_budget(s,limit,timeout_ms)
    check(not s["predicates"],"range fit cannot certify arbitrary hard predicates")
    names=config["coordinates"];sensors=config["sensors"];initial=config["initial"]
    check(type(names) is list and 1<=len(names)<=3 and len(set(names))==len(names),"coordinate dimension")
    check(all(n in s["variables"] and s["variables"][n]["domain"]["kind"]=="unbounded" for n in names),"unbounded coordinates required")
    check(type(sensors) is list and len(names)<=len(sensors)<=128,"sensor count")
    check(type(initial) is list and len(initial)==len(names),"initial shape")
    tol=float(decimal(config["tolerance"]));check(1e-14<=tol<=1e-3,"tolerance bound")
    by_var={}
    for rid,e in obs:
        check(e["uncertainty"]["kind"]=="stddev" and e["variable"] not in by_var,"range fit requires one Gaussian observation per sensor")
        by_var[e["variable"]]=(rid,e)
    centers=[];ranges=[];sigmas=[];used=[];seen=set()
    for sensor in sensors:
        exact_keys(sensor,{"center","range_variable"});n=sensor["range_variable"]
        check(n not in seen and n not in names and n in by_var,"sensor reference")
        seen.add(n);rid,e=by_var[n]
        _same_units(s,names+[n])
        check(type(sensor["center"]) is list and len(sensor["center"])==len(names),"sensor center shape")
        centers.append([float(decimal(v)) for v in sensor["center"]])
        r=float(decimal(e["value"]));sigma=float(decimal(e["uncertainty"]["sigma"]))
        check(r>=0 and sigma>0,"invalid range or sigma")
        ranges.append(r);sigmas.append(sigma);used.append(rid)
    check(seen==set(by_var),"unconsumed observation")
    try:
        import numpy as np
        from scipy.optimize import least_squares
    except ImportError as exc:
        raise ContractError("numerical profile unavailable") from exc
    centers=np.asarray(centers);ranges=np.asarray(ranges);sigmas=np.asarray(sigmas)
    x0=np.asarray([float(decimal(v)) for v in initial])
    deadline=clock()+timeout_ms/1000;calls=0
    class _Budget(Exception):pass
    def residual(x):
        nonlocal calls
        if clock()>=deadline:raise _Deadline()
        if calls>=limit:raise _Budget()
        calls+=1
        return (np.linalg.norm(x-centers,axis=1)-ranges)/sigmas
    base=_base(state_id,s,"range-fit",config,limit,timeout_ms)
    common={"complete":False,"proof":None,"used_observations":sorted(used),"ignored_evidence":sorted(ignored)}
    try:
        fit=least_squares(residual,x0,ftol=tol,xtol=tol,gtol=tol,max_nfev=limit)
    except (_Deadline,_Budget) as exc:
        return {**base,**common,"status":"timeout" if isinstance(exc,_Deadline) else "partial","reason":"deadline" if isinstance(exc,_Deadline) else "candidate_budget","evaluations":calls,"estimate":None}
    if clock()>=deadline:
        return {**base,**common,"status":"timeout","reason":"deadline","evaluations":calls,"estimate":None}
    singular=np.linalg.svd(fit.jac,compute_uv=False)
    rank=int(np.linalg.matrix_rank(fit.jac))
    condition=float(singular[0]/singular[-1]) if rank==len(names) and singular[-1]>0 else None
    if not fit.success:
        return {**base,**common,"status":"partial","reason":"numerical_nonconvergence","evaluations":calls,"estimate":None}
    if rank<len(names):
        return {**base,**common,"status":"partial","reason":"rank_deficient","evaluations":calls,"estimate":None}
    residuals=(np.linalg.norm(fit.x-centers,axis=1)-ranges)/sigmas
    return {**base,**common,"status":"estimate","reason":None,"evaluations":calls,
            "estimate":{"values":{n:_num(v) for n,v in zip(names,fit.x)},"weighted_residuals":[_num(v) for v in residuals],
                        "residual_norm":_num(np.linalg.norm(residuals)),"jacobian_rank":rank,
                        "condition":_num(condition) if condition is not None else None,
                        "tolerance":config["tolerance"],"coverage":None,
                        "interpretation":"local weighted least squares; not exact solution, global optimum, or calibrated posterior"}}

def solve(store,state_id,capability,config,*,limit=None,timeout_ms=None,_clock=time.monotonic):
    """Return a detached receipt, never mutate state or evidence.

    Invalid/unsupported inputs raise ContractError; numerical execution errors
    are distinct error receipts. Cooperative deadlines cannot preempt native
    code; a separate worker process is needed for hard wall-clock limits.
    """
    ref(state_id);canonical(config)
    try:
        if capability in ("finite","posterior"):
            result=_finite(store,state_id,capability,config,limit,timeout_ms,_clock)
        elif capability=="linear":
            result=_linear(store,state_id,config,limit,timeout_ms,_clock)
        elif capability=="range-fit":
            result=_range_fit(store,state_id,config,limit,timeout_ms,_clock)
        else:raise ContractError("unknown capability")
    except ContractError:
        raise
    except (ArithmeticError,RuntimeError,ValueError) as exc:
        # Error is never a contradiction. Do not serialize sensitive exception messages.
        result={"schema":VERSION,"state_id":state_id,"capability":capability,
                "config_sha256":config_digest(config),"status":"error","complete":False,"proof":None,"error_type":type(exc).__name__}
    canonical(result)
    return result

def exact_math(group,p):
    """Typed arithmetic fixture adapter; exact fractions, no language model."""
    if group=="geometry" and type(p) is list and len(p)==2 and all(type(v) is list and len(v)==3 for v in p):
        p=p[0]+p[1]
    check(type(p) is list and all(type(x) is int for x in p),"integer fixture parameters")
    if group=="rational":
        a,b,c,d=p;return str(F(a,b)+F(c,d))
    if group=="linear":
        a,b,c=p;check(a!=0,"nonunique scalar equation");return str(F(c-b,a))
    if group=="constraint":
        n,k=p;check(k in (0,1,2),"constraint mode")
        values=[x for x in range(-6,7) if x*x==n*n and (k==0 or (k==1 and x>0))]
        return "NONE" if not values else "MULTIPLE" if len(values)>1 else str(values[0])
    if group=="probability":
        r,b=p;check(r>=0 and b>=0 and r+b>=2,"bag size");return str(F(r*(r-1),(r+b)*(r+b-1)))
    if group=="geometry":
        check(len(p)==6,"3D geometry parameters");return str(sum((a-b)**2 for a,b in zip(p[:3],p[3:])))
    if group=="least_squares":
        check(bool(p),"empty observations");return str(F(sum(p),len(p)))
    raise ContractError("unknown arithmetic operation")

def save_receipt(directory,receipt):
    """Detached immutable-by-API content-addressed file, atomic publish.

    Hash integrity is not scientific certification or a local OS sandbox.
    """
    check(receipt.get("schema")==VERSION,"unsupported receipt schema")
    raw=canonical(receipt);rid=identity(receipt);directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    path=directory/(rid[7:]+".json")
    fd,tmp=tempfile.mkstemp(prefix=".receipt-",dir=directory)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        try:os.link(tmp,path)
        except FileExistsError:check(path.read_bytes()==raw,"receipt identity collision")
    finally:
        os.unlink(tmp)
    return rid

def load_receipt(directory,rid):
    ref(rid);raw=(Path(directory)/(rid[7:]+".json")).read_bytes();r=parse(raw)
    check(r.get("schema")==VERSION and canonical(r)==raw and identity(r)==rid,"receipt integrity")
    return r
