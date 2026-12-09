"""Offline unit tests and real replay of earlier synthetic research fixtures."""
import copy
import math
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from possibly import Store, envelope, ContractError, identity
from possibly.solver import solve, method, exact_math, rational_linear, save_receipt, load_receipt, _num
from tests.test_contract import source, frame, T
from research.math.fixture import cases as math_cases

def pred(op,names,params,pid="p"):
    return {"id":pid,"operator":op,"variables":names,"parameters":params}

class SolverTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.tmp.name)/"state.sqlite")
        self.src=self.store.append(source());self.frame=self.store.append(frame())
    def tearDown(self):
        self.store.close();self.tmp.cleanup()
    def setup_space(self,variables,config=None,predicates=(),gen="cartesian-v1",budget=100000,model=False):
        config={} if config is None else config
        vs={k:{"unit":"m","domain":v if type(v) is dict else {"kind":"finite","values":[str(x) for x in v]}} for k,v in variables.items()}
        space=self.store.append(envelope("space",{"name":"solver-fixture","frame_id":self.frame,"variables":vs,"generator":method(gen,config),"predicates":list(predicates),"prior":method("uniform-finite",{}) if model else None,"likelihood":method("independent-gaussian",{}) if model else None,"budget":{"max_candidates":budget,"timeout_ms":60000}}))
        return space
    def observation(self,sp,n,v,u=None,klass="observation"):
        b={"space_id":sp,"frame_id":self.frame,"variable":n,"unit":"m","class":klass,"origin":"synthetic","value":str(v),"uncertainty":u or {"kind":"exact"},"sources":[self.src],"parents":[],"method":None,"model":None,"note":None}
        if klass=="unknown":b.update(value=None,origin="unknown",sources=[],uncertainty={"kind":"unknown"})
        if klass=="proposal":b.update(method=method("proposal",{}))
        return self.store.append(envelope("evidence",b))
    def snapshot(self,sp,ids=(),parent=None):
        return self.store.append(envelope("state",{"space_id":sp,"parent_id":parent,"evidence_ids":sorted(ids),"assignments":{},"created_utc":T,"note":None}))
    def run_finite(self,values,ps=(),obs=(),**kwargs):
        sp=self.setup_space({"x":values},predicates=ps)
        sid=self.snapshot(sp,[self.observation(sp,"x",v,u) for v,u in obs])
        return solve(self.store,sid,"finite",{},**kwargs)
    def test_01_unique(self):
        r=self.run_finite(range(-3,4),[pred("eq",["x"],{"value":"2"})])
        self.assertEqual((r["status"],r["candidates"],r["visited"]),("unique",[{"x":"2"}],7))
    def test_02_ambiguous(self):
        r=self.run_finite(range(-3,4),[pred("square_eq",["x"],{"value":"4"})])
        self.assertEqual(r["status"],"ambiguous");self.assertEqual(r["candidates"],[{"x":"-2"},{"x":"2"}])
    def test_03_contradiction(self):
        r=self.run_finite(range(-3,4),[pred("eq",["x"],{"value":"8"})])
        self.assertEqual((r["status"],r["complete"],r["proof"]),("inconsistent",True,"exhaustive_declared_domain"))
    def test_04_partial_not_unsat(self):
        r=self.run_finite(range(10),[pred("eq",["x"],{"value":"9"})],limit=4)
        self.assertEqual((r["status"],r["visited"],r["proof"],r["candidates"]),("partial",4,None,[]))
    def test_05_partial_not_unique(self):
        r=self.run_finite(range(10),[pred("lt",["x"],{"value":"9"})],limit=1)
        self.assertEqual((r["status"],r["admitted_count"],r["proof"]),("partial",1,None))
    def test_06_deadline(self):
        ticks=iter([0,1])
        r=self.run_finite(range(10),[pred("eq",["x"],{"value":"9"})],timeout_ms=1,_clock=lambda:next(ticks))
        self.assertEqual((r["status"],r["visited"],r["proof"]),("timeout",0,None))
    def test_07_unconstrained(self):
        r=self.run_finite(range(3))
        self.assertEqual((r["status"],r["admitted_count"]),("unconstrained",3))
    def test_08_conflicting_observations(self):
        r=self.run_finite(range(3),obs=[("0",None),("1",None)])
        self.assertEqual(r["status"],"inconsistent");self.assertEqual(len(r["used_observations"]),2)
    def test_09_unknown_and_proposal_ignored(self):
        sp=self.setup_space({"x":range(3)})
        ids=[self.observation(sp,"x","1",klass="unknown"),self.observation(sp,"x","1",klass="proposal")]
        r=solve(self.store,self.snapshot(sp,ids),"finite",{})
        self.assertEqual(r["status"],"unconstrained");self.assertEqual(r["ignored_evidence"],sorted(ids))
    def test_10_uncertain_not_hard(self):
        r=self.run_finite(range(3),obs=[("9",{"kind":"interval","lower":"8","upper":"10"})])
        self.assertEqual(r["status"],"unconstrained");self.assertEqual(len(r["ignored_evidence"]),1)
    def test_11_predicate_whitelist(self):
        with self.assertRaises(ContractError):self.run_finite(range(3),[pred("eval",["x"],{})])
    def test_12_generator_hash(self):
        sp=self.setup_space({"x":range(3)})
        with self.assertRaises(ContractError):solve(self.store,self.snapshot(sp),"finite",{"wrong":1})
    def test_13_budget_cannot_expand(self):
        sp=self.setup_space({"x":range(3)},budget=2)
        with self.assertRaises(ContractError):solve(self.store,self.snapshot(sp),"finite",{},limit=3)
    def test_14_fraction_precision(self):
        r=self.run_finite(["0.1","0.2","0.3"],[pred("linear_eq",["x"],{"coefficients":["3"],"rhs":"0.9"})])
        self.assertEqual(r["candidates"],[{"x":"0.3"}])
    def test_15_rows_duplicate(self):
        config={"rows":[{"x":"0"},{"x":"0"}]}
        sp=self.setup_space({"x":range(3)},config,gen="finite-rows-v1")
        with self.assertRaises(ContractError):solve(self.store,self.snapshot(sp),"finite",config)
    def test_16_rows_outside_domain(self):
        config={"rows":[{"x":"8"}]}
        sp=self.setup_space({"x":range(3)},config,gen="finite-rows-v1")
        with self.assertRaises(ContractError):solve(self.store,self.snapshot(sp),"finite",config)
    def test_17_posterior_normalization(self):
        sp=self.setup_space({"x":range(3)},model=True)
        sid=self.snapshot(sp,[self.observation(sp,"x","1",{"kind":"stddev","sigma":"1"})])
        r=solve(self.store,sid,"posterior",{})
        w=list(map(float,r["posterior"]["weights"]))
        self.assertAlmostEqual(sum(w),1);self.assertAlmostEqual(w[0],w[2])
        self.assertEqual(r["posterior"]["map_index"],1);self.assertEqual(r["posterior"]["coverage"],"1")
    def test_18_posterior_partial_coverage(self):
        sp=self.setup_space({"x":range(3)},model=True)
        sid=self.snapshot(sp,[self.observation(sp,"x","1",{"kind":"stddev","sigma":"1"})])
        r=solve(self.store,sid,"posterior",{},limit=2)
        self.assertEqual(r["status"],"partial");self.assertIsNone(r["posterior"]["weights"]);self.assertIsNone(r["posterior"]["coverage"])
    def test_19_posterior_contradiction(self):
        sp=self.setup_space({"x":range(3)},model=True)
        r=solve(self.store,self.snapshot(sp,[self.observation(sp,"x","9")]),"posterior",{})
        self.assertEqual(r["status"],"inconsistent");self.assertIsNone(r["posterior"]["weights"])
    def test_20_posterior_requires_model(self):
        sp=self.setup_space({"x":range(3)})
        with self.assertRaises(ContractError):solve(self.store,self.snapshot(sp),"posterior",{})
    def test_21_zero_sigma_rejected(self):
        sp=self.setup_space({"x":range(3)},model=True)
        sid=self.snapshot(sp,[self.observation(sp,"x","1",{"kind":"stddev","sigma":"0"})])
        with self.assertRaises(ContractError):solve(self.store,sid,"posterior",{})
    def test_22_exact_linear_unique(self):
        r=rational_linear([[2,1],[1,-1]],[1,0],["x","y"])
        self.assertEqual(r["status"],"unique");self.assertEqual(r["solution"]["x"],{"numerator":"1","denominator":"3"})
    def test_23_exact_linear_ambiguous(self):
        r=rational_linear([[1,1]],[2],["x","y"])
        self.assertEqual(r["status"],"ambiguous");self.assertEqual(r["free_variables"],["y"])
    def test_24_exact_linear_inconsistent(self):
        self.assertEqual(rational_linear([[1],[1]],[0,1],["x"])["status"],"inconsistent")
    def test_25_linear_api(self):
        sp=self.setup_space({"x":{"kind":"unbounded"},"y":{"kind":"unbounded"}},gen="rational-linear-v1",predicates=[pred("linear_eq",["x","y"],{"coefficients":["2","1"],"rhs":"1"})])
        sid=self.snapshot(sp,[self.observation(sp,"y","0")]);r=solve(self.store,sid,"linear",{})
        self.assertEqual(r["status"],"unique");self.assertEqual(r["solution"]["x"],{"numerator":"1","denominator":"2"})
        self.assertEqual(solve(self.store,sid,"linear",{},limit=1)["status"],"partial")
    def test_26_receipt_integrity_and_no_mutation(self):
        sp=self.setup_space({"x":range(3)})
        sid=self.snapshot(sp);before=self.store.ids();r=solve(self.store,sid,"finite",{})
        d=Path(self.tmp.name)/"receipts";rid=save_receipt(d,r)
        self.assertEqual(save_receipt(d,r),rid);self.assertEqual(load_receipt(d,rid),r);self.assertEqual(self.store.ids(),before)
        (d/(rid[7:]+".json")).write_text("{}")
        with self.assertRaises(ContractError):load_receipt(d,rid)
    def test_27_step16_math(self):
        rows=math_cases()
        self.assertEqual(len(rows),24)
        for r in rows:
            with self.subTest(id=r["id"]):self.assertEqual(exact_math(r["group"],r["params"]),r["truth"])
    def test_28_step8_geometry(self):
        centers=[[0,0,0],[4,0,0],[0,4,0],[0,0,4]]
        truth=[2,-1,3];names=["x","y","z"]
        ps=[pred("distance2_eq",names,{"center":list(map(str,c)),"value":str(sum((a-b)**2 for a,b in zip(c,truth)))},f"r{i}") for i,c in enumerate(centers)]
        sp=self.setup_space({n:range(-5,6) for n in names},predicates=ps[:3])
        r=solve(self.store,self.snapshot(sp),"finite",{})
        self.assertEqual(r["status"],"ambiguous");self.assertEqual({q["z"] for q in r["candidates"]},{"-3","3"})
        sp=self.setup_space({n:range(-5,6) for n in names},predicates=ps)
        r=solve(self.store,self.snapshot(sp),"finite",{})
        self.assertEqual(r["candidates"],[{"x":"2","y":"-1","z":"3"}])
        ps[-1]["parameters"]["value"]="999"
        sp=self.setup_space({n:range(-5,6) for n in names},predicates=ps)
        self.assertEqual(solve(self.store,self.snapshot(sp),"finite",{})["status"],"inconsistent")
    def test_29_numerical_range_fit(self):
        import numpy as np
        centers=np.array([[0.,0.,0.],[4.,0.,0.],[0.,4.,0.],[0.,0.,4.]])
        truth=np.array([2.,-1.,3.]);ranges=np.linalg.norm(truth-centers,axis=1)+np.array([.04,-.12,.08,.02])
        config={"coordinates":["x","y","z"],"sensors":[{"center":[_num(x) for x in c],"range_variable":f"r{i}"} for i,c in enumerate(centers)],"initial":["0","0","0"],"tolerance":"0.000000001"}
        sp=self.setup_space({k:{"kind":"unbounded"} for k in ["x","y","z","r0","r1","r2","r3"]},config,gen="range-fit-v1",model=True)
        ids=[self.observation(sp,f"r{i}",_num(v),{"kind":"stddev","sigma":"0.15"}) for i,v in enumerate(ranges)]
        sid=self.snapshot(sp,ids)
        r=solve(self.store,sid,"range-fit",config,limit=1000)
        self.assertEqual(r["status"],"estimate");self.assertFalse(r["complete"]);self.assertIsNone(r["proof"])
        x=np.array([float(r["estimate"]["values"][n]) for n in config["coordinates"]])
        self.assertLess(np.linalg.norm(x-truth),.2)
        self.assertLess(abs(float(r["estimate"]["residual_norm"])-np.linalg.norm((np.linalg.norm(x-centers,axis=1)-ranges)/.15)),1e-10)
        self.assertEqual(r["estimate"]["jacobian_rank"],3)
        self.assertEqual(solve(self.store,sid,"range-fit",config,limit=1)["status"],"partial")
    def test_30_solver_rejects_nonstate(self):
        with self.assertRaises(ContractError):solve(self.store,self.src,"finite",{})
    def test_31_exact_state_budget(self):
        r=self.run_finite(range(3),limit=3)
        self.assertTrue(r["complete"]);self.assertEqual(r["visited"],3)
    def test_32_predicate_unit_mismatch(self):
        sp=self.setup_space({"x":range(3),"y":range(3)},predicates=[pred("linear_eq",["x","y"],{"coefficients":["1","1"],"rhs":"1"})])
        old=self.store.get(sp);old["body"]["variables"]["y"]["unit"]="kg";sp=self.store.append(old)
        with self.assertRaises(ContractError):solve(self.store,self.snapshot(sp),"finite",{})

if __name__=="__main__":unittest.main()
