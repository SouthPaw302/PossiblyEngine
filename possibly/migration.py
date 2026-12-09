"""Explicit adapter for the historical Step 8 synthetic v0 integration format.

No automatic promotion of legacy estimates, and no guessing unknown v0 shapes.
The original raw bytes are hashed and never rewritten.
"""
from decimal import Decimal
import json
from .contract import check, exact_keys, hash_bytes, canonical, identity, envelope, decimal, utc, _pairs

def _number(x):
    check(type(x) in (int, Decimal) and Decimal(x).is_finite(), "legacy numeric value required")
    v = format(Decimal(x), "f")
    if "." in v:
        v = v.rstrip("0").rstrip(".")
    v = "0" if v == "-0" else v
    decimal(v)
    return v

def migrate_v0(raw, *, retrieved_utc):
    check(type(raw) is bytes and len(raw) <= 2_000_000, "bounded v0 bytes required")
    utc(retrieved_utc)
    d = json.loads(raw, parse_float=Decimal, object_pairs_hook=_pairs, parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite legacy number")))
    exact_keys(d, {"schema","frame","units","evidence","inference","uncertainty"})
    check(d["schema"] == "possibly.state.v0" and d["frame"] == "synthetic-cartesian" and d["units"] == "arbitrary", "unsupported legacy format")
    e, i = d["evidence"], d["inference"]
    exact_keys(e, {"class","centers","ranges","sigma"})
    exact_keys(i, {"class","map","posterior_mean","posterior_std"})
    check(e["class"] == "synthetic_observation" and i["class"] == "derived_estimate", "unsupported legacy semantics")
    check(d["uncertainty"] == "conditional on Gaussian errors and uniform grid prior", "unsupported legacy model")
    check(type(e["centers"]) is list and len(e["centers"]) == 4 and type(e["ranges"]) is list and len(e["ranges"]) == 4, "legacy sensor shape")
    check(all(type(v) is list and len(v) == 3 for v in e["centers"] + [i["map"],i["posterior_mean"],i["posterior_std"]]), "legacy vector shape")
    sigma = _number(e["sigma"]); check(Decimal(sigma) > 0, "legacy sigma")
    rows = []
    def add(kind, body):
        r = envelope(kind, body); rows.append(r); return identity(r)
    def method(name, config):
        return {"name":name,"version":"legacy-v0","config_sha256":hash_bytes(canonical(config))}
    source = add("source", {"origin":"synthetic","locator":"possiblyengine:research/experiments/integration.py","revision":"legacy-v0","content_sha256":hash_bytes(raw),"retrieved_utc":retrieved_utc,"rights":{"license":"owner-authored-research","terms":"Internal first-party research only; no distribution license inferred.","attribution":"PossiblyEngine research fixture","disposition":"research_allowed"}})
    frame = add("frame", {"name":"synthetic-cartesian","definition":"Legacy arbitrary Cartesian coordinates; no physical scale.","axes":[{"name":x,"unit":"arbitrary"} for x in "xyz"],"handedness":"right","epoch":None,"time_scale":None})
    vals = {}
    for n, center in enumerate(e["centers"]):
        for a, x in zip("xyz",center):
            vals[f"sensor{n}.{a}"] = (_number(x),{"kind":"exact"})
        vals[f"sensor{n}.range"] = (_number(e["ranges"][n]),{"kind":"stddev","sigma":sigma})
    check(all(Decimal(vals[f"sensor{n}.range"][0]) >= 0 for n in range(4)), "negative range")
    names = list(vals) + [f"{a}" for a in "xyz"]
    prior = method("uniform-grid", {"scope":"legacy fixture only"})
    likelihood = method("gaussian-range", {"sigma":sigma})
    space = add("space", {"name":"legacy-range-fixture","frame_id":frame,"variables":{n:{"unit":"arbitrary","domain":{"kind":"unbounded"}} for n in names},"generator":method("legacy-range-generator",{"source_sha256":hash_bytes(raw)}),"predicates":[],"prior":prior,"likelihood":likelihood,"budget":{"max_candidates":1771561,"timeout_ms":60000}})
    def evidence(name,value,u,c,parents=(),m=None,model=None,note=None):
        return add("evidence", {"space_id":space,"frame_id":frame,"variable":name,"unit":"arbitrary","class":c,"origin":"synthetic","value":value,"uncertainty":u,"sources":[source] if c=="observation" else [],"parents":sorted(parents),"method":m,"model":model,"note":note})
    obs = [evidence(n,v,u,"observation") for n,(v,u) in vals.items()]
    estimates=[]; assigned={}
    for a, x, mean, std in zip("xyz",i["map"],i["posterior_mean"],i["posterior_std"]):
        # Imported results are proposals until replayed by a future verifier.
        estimates.append(evidence(a,_number(x),{"kind":"unknown"},"proposal",obs,method("legacy-least-squares",{}),note="Legacy fit labeled map; not independently verified or certified MAP."))
        v = _number(std); check(Decimal(v)>=0,"negative posterior std")
        estimates.append(evidence(a,_number(mean),{"kind":"stddev","sigma":v},"proposal",obs,method("legacy-posterior-summary",{"prior":prior,"likelihood":likelihood}),note="Imported posterior summary, conditional on legacy model; coverage unverified."))
        assigned[a]=estimates[-2]
    state = add("state", {"space_id":space,"parent_id":None,"evidence_ids":sorted(obs+estimates),"assignments":assigned,"created_utc":retrieved_utc,"note":"Migrated v0 synthetic fixture. Estimates remain proposals pending replay."})
    return rows, state
