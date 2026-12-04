"""Finite integer constraint search; compare exact Z3 model enumeration with brute force."""
import time,json,itertools
from z3 import Int,Solver,Or,sat,unsat,get_version_string
x,y,z=Int("x"),Int("y"),Int("z");variables=[x,y,z]
def solve(extra):
 s=Solver();s.add(*[q>=-5 for q in variables],*[q<=5 for q in variables],x==2,y==-1,z*z==9,*extra)
 states=[]
 while s.check()==sat:
  m=s.model();p=tuple(m.eval(q).as_long() for q in variables);states.append(p)
  s.add(Or(*[q!=v for q,v in zip(variables,p)]))
 assert s.check()==unsat
 return sorted(states)
t=time.perf_counter();brute=[p for p in itertools.product(range(-5,6),repeat=3) if p[0]==2 and p[1]==-1 and p[2]**2==9];bt=(time.perf_counter()-t)*1000
t=time.perf_counter();exact=solve([]);st=(time.perf_counter()-t)*1000
assert exact==brute==[(2,-1,-3),(2,-1,3)]
assert solve([z>0])==[(2,-1,3)]
assert solve([z>0,z<0])==[]
print(json.dumps({"z3":get_version_string(),"brute_ms":bt,"solver_ms":st,"ambiguous":exact,"unique":solve([z>0]),"inconsistent":solve([z>0,z<0]),"passed":True}))
