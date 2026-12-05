"""Fixed seeded, non-training synthetic cases; truth independently recomputed by solver."""
from fractions import Fraction as F
from itertools import product
import json, random, hashlib
from pathlib import Path

def cases():
    rng=random.Random(30216)
    rows=[]
    def add(group,prompt,params,truth):
        rows.append({"id":f"{group}-{len(rows):02d}","group":group,"prompt":prompt,"params":params,"truth":str(truth)})
    for i in range(4):
        a,b,c,d=[rng.randint(2,19) for _ in range(4)]
        add("rational",f"Compute {a}/{b} + {c}/{d} exactly as a reduced fraction.",[a,b,c,d],F(a,b)+F(c,d))
        a,b,x=rng.randint(2,9),rng.randint(-12,12),rng.randint(-9,9)
        add("linear",f"Solve {a}*x + ({b}) = {a*x+b} for x.",[a,b,a*x+b],x)
        # Ask for uniqueness, not merely one satisfying example.
        n=rng.randint(2,5); kind=i%3
        extra=["no further restriction","x > 0","x > 0 and x < 0"][kind]
        valid=[v for v in range(-6,7) if v*v==n*n and (kind==0 or (kind==1 and v>0))]
        truth="NONE" if not valid else "MULTIPLE" if len(valid)>1 else str(valid[0])
        add("constraint",f"Integer x lies in [-6,6], x*x={n*n}, with {extra}. If no solution answer NONE, if more than one answer MULTIPLE, otherwise give the unique x.",[n,kind],truth)
        r,b=rng.randint(2,9),rng.randint(2,9)
        add("probability",f"A bag has {r} red and {b} blue balls. Draw two without replacement. What is the exact probability both are red?",[r,b],F(r*(r-1),(r+b)*(r+b-1)))
        p=[rng.randint(-7,7) for _ in range(3)];q=[rng.randint(-7,7) for _ in range(3)]
        add("geometry",f"In Cartesian 3D, find the squared Euclidean distance between {p} and {q}.",[p,q],sum((a-b)**2 for a,b in zip(p,q)))
        vals=[rng.randint(-12,12) for _ in range(5)]
        add("least_squares",f"Find the real number x minimizing the sum of squared deviations from the five values {vals}. Give an exact fraction.",vals,F(sum(vals),len(vals)))
    return rows

def fixture_hash(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def write_fixture(path):
    rows=cases();Path(path).write_text(json.dumps(rows,indent=2)+"\n");return rows
