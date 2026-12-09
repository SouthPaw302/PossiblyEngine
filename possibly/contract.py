"""Versioned, strict JSON records for the PossiblyEngine reference core.

Validation is structural and lineage-aware, not scientific truth certification.
No external code or network calls. Decimal quantities are strings, not floats.
"""
from __future__ import annotations
import hashlib
import json
import re
from datetime import datetime
from decimal import Decimal
from typing import Callable, Any

SCHEMA = "possibly.record.v1"
MAX_SAFE_INTEGER = 9007199254740991
MAX_RECORD_BYTES = 2_000_000
MAX_DEPTH = 32
ID = re.compile(r"sha256:[0-9a-f]{64}\Z")
HEX = re.compile(r"[0-9a-f]{64}\Z")
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,127}\Z")
DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?\Z")
UNITS = {
    "1": "dimensionless", "arbitrary": "synthetic", "voxel": "grid",
    "pixel": "raster", "m": "length", "km": "length", "pc": "length",
    "AU": "length", "angstrom": "length", "deg": "angle", "rad": "angle", "mas": "angle", "mas/yr": "angular_velocity",
    "s": "time", "day": "time", "yr": "time", "Ma": "time",
    "K": "temperature", "kg": "mass", "u": "mass", "m/s": "velocity",
    "km/s": "velocity", "mag": "magnitude", "count": "count",
}
KINDS = {"source", "frame", "space", "evidence", "state", "render"}
CLASSES = {"observation", "derived", "estimate", "proposal", "unknown"}
ORIGINS = {"empirical", "synthetic", "authored", "computed", "mixed", "unknown"}

class ContractError(ValueError):
    pass

def check(ok, message):
    if not ok:
        raise ContractError(message)

def exact_keys(d, keys):
    check(type(d) is dict and set(d) == set(keys), f"expected keys {sorted(keys)}")

def string(x, name, maximum=4096):
    check(type(x) is str and 0 < len(x) <= maximum and bool(x.strip()), f"invalid {name}")
    return x

def named(x):
    check(type(x) is str and NAME.fullmatch(x) is not None, "invalid identifier")
    return x

def sha(x):
    check(type(x) is str and HEX.fullmatch(x) is not None, "invalid sha256")
    return x

def ref(x):
    check(type(x) is str and ID.fullmatch(x) is not None, "invalid record reference")
    return x

def utc(x):
    check(type(x) is str and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", x), "UTC timestamp required")
    try:
        datetime.fromisoformat(x[:-1] + "+00:00")
    except ValueError as exc:
        raise ContractError("invalid timestamp") from exc
    return x

def decimal(x):
    check(type(x) is str and len(x) <= 128 and DECIMAL.fullmatch(x) is not None and x != "-0", "noncanonical decimal")
    return Decimal(x)

def unit(x):
    check(type(x) is str and x in UNITS, "unknown unit")
    return x

def refs(x, *, minimum=0):
    check(type(x) is list and len(x) >= minimum and len(x) <= 4096, "invalid reference list")
    for i in x:
        ref(i)
    check(x == sorted(set(x)), "references must be sorted and unique")
    return x

def _json(x, depth=0):
    check(depth <= MAX_DEPTH, "record nesting limit")
    if x is None or type(x) is bool:
        return
    if type(x) is int:
        check(abs(x) <= MAX_SAFE_INTEGER, "unsafe JSON integer")
    elif type(x) is str:
        check(len(x) <= MAX_RECORD_BYTES, "string too large")
        check(not any(0xD800 <= ord(c) <= 0xDFFF for c in x), "surrogate forbidden")
    elif type(x) is list:
        check(len(x) <= 100_000, "array too large")
        for v in x:
            _json(v, depth+1)
    elif type(x) is dict:
        check(len(x) <= 100_000, "object too large")
        for k, v in x.items():
            check(type(k) is str, "non-string JSON key")
            _json(k, depth+1)
            _json(v, depth+1)
    else:
        raise ContractError("unsupported JSON value (floats forbidden)")

def canonical(x):
    """Canonical v1: sorted Unicode code-point keys, ASCII JSON, no floats.

    Arrays retain order. No Unicode normalization. Python reference encoding
    is not RFC 8785; cross-language consumers verify the published bytes.
    """
    _json(x)
    b = json.dumps(x, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")
    check(len(b) <= MAX_RECORD_BYTES, "record byte limit")
    return b

def _pairs(pairs):
    d = {}
    for k, v in pairs:
        check(k not in d, "duplicate JSON key")
        d[k] = v
    return d

def _reject_number(v):
    raise ContractError("float or nonfinite JSON number forbidden")

def parse(raw):
    check(type(raw) in (bytes, str) and len(raw) <= MAX_RECORD_BYTES, "invalid record bytes")
    try:
        x = json.loads(raw, object_pairs_hook=_pairs, parse_float=_reject_number, parse_constant=_reject_number)
        canonical(x)
        return x
    except (UnicodeError, RecursionError, ValueError) as exc:
        raise ContractError(str(exc)) from exc

def hash_bytes(b):
    return hashlib.sha256(b).hexdigest()

def identity(record):
    return "sha256:" + hash_bytes(canonical(record))

def envelope(kind, body):
    check(type(kind) is str and kind in KINDS, "unknown record kind")
    return {"schema": SCHEMA, "kind": kind, "body": body}

def origin_of(values):
    values = set(values)
    if not values or values == {"unknown"}:
        return "unknown"
    return next(iter(values)) if len(values) == 1 else "mixed"

def _lookup(get, record_id, kind):
    ref(record_id)
    record = get(record_id)
    check(record is not None, "missing reference " + record_id)
    check(identity(record) == record_id, "reference hash mismatch")
    check(record.get("schema") == SCHEMA and record.get("kind") == kind, "wrong reference kind: " + kind)
    return record["body"]

def _uncertainty(u, value):
    check(type(u) is dict and "kind" in u, "uncertainty required")
    k = u["kind"]
    if k in ("unknown", "exact"):
        exact_keys(u, {"kind"})
        if k == "exact":
            check(value is not None, "unknown value cannot be exact")
    elif k == "stddev":
        exact_keys(u, {"kind", "sigma"})
        check(value is not None and decimal(u["sigma"]) >= 0, "invalid sigma")
    elif k == "interval":
        exact_keys(u, {"kind", "lower", "upper"})
        check(value is not None and decimal(u["lower"]) <= decimal(value) <= decimal(u["upper"]), "invalid interval")
    else:
        raise ContractError("unknown uncertainty kind")

def _domain(d):
    check(type(d) is dict and "kind" in d, "domain required")
    if d["kind"] == "finite":
        exact_keys(d, {"kind", "values"})
        a = d["values"]
        check(type(a) is list and 0 < len(a) <= 4096, "finite domain size")
        vals = [decimal(x) for x in a]
        check(vals == sorted(set(vals)), "domain values must be sorted and unique")
    elif d["kind"] == "interval":
        exact_keys(d, {"kind", "lower", "upper"})
        check(decimal(d["lower"]) <= decimal(d["upper"]), "inverted domain")
    elif d["kind"] == "unbounded":
        exact_keys(d, {"kind"})
    else:
        raise ContractError("invalid domain kind")

def _in_domain(d, v):
    if d["kind"] == "finite":
        return v in d["values"]
    if d["kind"] == "interval":
        return decimal(d["lower"]) <= decimal(v) <= decimal(d["upper"])
    return True

def _method(m):
    exact_keys(m, {"name", "version", "config_sha256"})
    named(m["name"])
    string(m["version"], "version", 128)
    sha(m["config_sha256"])

def _source(b):
    exact_keys(b, {"origin", "locator", "revision", "content_sha256", "retrieved_utc", "rights"})
    check(b["origin"] in {"empirical", "synthetic", "authored", "computed"}, "invalid source origin")
    string(b["locator"], "source locator")
    string(b["revision"], "source revision", 256)
    sha(b["content_sha256"])
    utc(b["retrieved_utc"])
    r = b["rights"]
    exact_keys(r, {"license", "terms", "attribution", "disposition"})
    string(r["license"], "license", 256)
    string(r["terms"], "terms")
    string(r["attribution"], "attribution")
    check(r["disposition"] in {"research_allowed", "hold"}, "invalid rights disposition")
    if r["disposition"] == "research_allowed":
        check(r["license"].strip().lower() not in {"unknown", "unverified", "none", "noassertion"}, "unresolved license")

def _frame(b):
    exact_keys(b, {"name", "definition", "axes", "handedness", "epoch", "time_scale"})
    named(b["name"])
    string(b["definition"], "frame definition")
    check(b["handedness"] in {"right", "left", "not_applicable"}, "invalid handedness")
    a = b["axes"]
    check(type(a) is list and 1 <= len(a) <= 16, "invalid axes")
    for x in a:
        exact_keys(x, {"name", "unit"})
        named(x["name"]); unit(x["unit"])
    check(len({x["name"] for x in a}) == len(a), "duplicate axis")
    if b["epoch"] is None:
        check(b["time_scale"] is None, "time scale without epoch")
    else:
        string(b["epoch"], "epoch", 128)
        check(b["time_scale"] in {"UTC", "TAI", "TT", "TDB", "synthetic"}, "unsupported time scale")
        if b["time_scale"] == "UTC":
            utc(b["epoch"])

def _space(b, get):
    exact_keys(b, {"name", "frame_id", "variables", "generator", "predicates", "prior", "likelihood", "budget"})
    named(b["name"])
    _lookup(get, b["frame_id"], "frame")
    variables = b["variables"]
    check(type(variables) is dict and 0 < len(variables) <= 1024, "variables required")
    for name, v in variables.items():
        named(name)
        exact_keys(v, {"unit", "domain"})
        unit(v["unit"]); _domain(v["domain"])
    _method(b["generator"])
    check(type(b["predicates"]) is list and len(b["predicates"]) <= 1024, "invalid predicate descriptors")
    ids = []
    for p in b["predicates"]:
        exact_keys(p, {"id", "operator", "variables", "parameters"})
        ids.append(named(p["id"])); named(p["operator"])
        check(type(p["variables"]) is list and p["variables"] and all(type(x) is str and x in variables for x in p["variables"]), "predicate variables")
        check(type(p["parameters"]) is dict, "predicate parameters")
    check(len(ids) == len(set(ids)), "duplicate predicate")
    for k in ("prior", "likelihood"):
        if b[k] is not None:
            _method(b[k])
    q = b["budget"]
    exact_keys(q, {"max_candidates", "timeout_ms"})
    check(all(type(x) is int and 0 < x <= MAX_SAFE_INTEGER for x in q.values()), "invalid search budget")

def _evidence(b, get):
    exact_keys(b, {"space_id", "frame_id", "variable", "unit", "class", "origin", "value", "uncertainty", "sources", "parents", "method", "model", "note"})
    s = _lookup(get, b["space_id"], "space")
    check(b["frame_id"] == s["frame_id"], "evidence frame mismatch")
    named(b["variable"])
    check(b["variable"] in s["variables"], "undeclared variable")
    check(unit(b["unit"]) == s["variables"][b["variable"]]["unit"], "evidence unit mismatch")
    c = b["class"]
    check(c in CLASSES and b["origin"] in ORIGINS, "invalid evidence class/origin")
    if b["value"] is not None:
        decimal(b["value"])
    _uncertainty(b["uncertainty"], b["value"])
    if b["note"] is not None:
        string(b["note"], "note")
    sources = [_lookup(get, i, "source") for i in refs(b["sources"])]
    parents = [_lookup(get, i, "evidence") for i in refs(b["parents"])]
    check(all(x["rights"]["disposition"] == "research_allowed" for x in sources), "held source")
    check(all(x["space_id"] == b["space_id"] for x in parents), "cross-space derivation requires explicit adapter")
    if c == "unknown":
        check(b["value"] is None and b["uncertainty"]["kind"] == "unknown" and b["origin"] == "unknown", "unknown must remain null")
        check(not sources and not parents and b["method"] is None and b["model"] is None, "unknown has no inferred lineage")
        return
    check(b["value"] is not None, "nonunknown value is null")
    if c == "observation":
        check(sources and not parents and b["method"] is None and b["model"] is None, "observation must cite direct source only")
        check(all(x["origin"] in {"empirical", "synthetic"} for x in sources), "authored/computed data is not observation")
        check(len({x["origin"] for x in sources}) == 1, "observation mixes origin classes")
    else:
        check(sources or parents, "inference requires lineage")
        _method(b["method"])
        if c == "estimate":
            exact_keys(b["model"], {"prior", "likelihood", "coverage"})
            _method(b["model"]["prior"]); _method(b["model"]["likelihood"])
            check(b["model"]["prior"] == s["prior"] and b["model"]["likelihood"] == s["likelihood"], "estimate model differs from space")
            if b["model"]["coverage"] is not None:
                check(0 <= decimal(b["model"]["coverage"]) <= 1, "invalid coverage")
        else:
            check(b["model"] is None, "unexpected estimate model")
        # Proposals stay proposals through derivation until an explicit future
        # verification operation exists. A structurally valid record is not proof.
        if any(x["class"] in {"proposal", "unknown"} for x in parents):
            check(c == "proposal", "unverified parent cannot become derived/estimate")
        if any(x["class"] == "estimate" for x in parents):
            check(c != "derived", "estimate lineage cannot become exact derivation")
    check(b["origin"] == origin_of([x["origin"] for x in sources + parents]), "evidence origin mismatch")

def _state(b, get):
    exact_keys(b, {"space_id", "parent_id", "evidence_ids", "assignments", "created_utc", "note"})
    s = _lookup(get, b["space_id"], "space")
    utc(b["created_utc"])
    if b["note"] is not None:
        string(b["note"], "note")
    ids = refs(b["evidence_ids"])
    records = {i: _lookup(get, i, "evidence") for i in ids}
    check(all(e["space_id"] == b["space_id"] for e in records.values()), "state evidence from another space")
    if b["parent_id"] is not None:
        old = _lookup(get, b["parent_id"], "state")
        check(old["space_id"] == b["space_id"], "state parent space mismatch")
        check(set(old["evidence_ids"]) <= set(ids), "history must retain evidence")
    a = b["assignments"]
    check(type(a) is dict and set(a) <= set(s["variables"]), "invalid assignments")
    for name, rid in a.items():
        ref(rid)
        check(rid in records and records[rid]["variable"] == name, "assignment reference mismatch")
        e = records[rid]
        check(e["class"] != "unknown" and _in_domain(s["variables"][name]["domain"], e["value"]), "assignment outside declared domain")
    # No unique/UNSAT/admitted flags: solver truth certification belongs to 26.

def _render(b, get):
    exact_keys(b, {"state_id", "renderer", "config_sha256", "artifact_sha256", "media_type", "created_utc", "purpose"})
    _lookup(get, b["state_id"], "state")
    _method(b["renderer"])
    sha(b["config_sha256"]); sha(b["artifact_sha256"])
    string(b["media_type"], "media type", 128)
    utc(b["created_utc"])
    check(b["purpose"] in {"candidate_visualization", "evidence_visualization"}, "invalid render purpose")

def validate(record, get: Callable[[str], Any]):
    canonical(record)
    exact_keys(record, {"schema", "kind", "body"})
    check(record["schema"] == SCHEMA and record["kind"] in KINDS, "unsupported schema or kind")
    b = record["body"]
    kind = record["kind"]
    if kind == "source":
        _source(b)
    elif kind == "frame":
        _frame(b)
    else:
        {"space": _space, "evidence": _evidence, "state": _state, "render": _render}[kind](b, get)
    return identity(record)
