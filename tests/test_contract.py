import copy
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from possibly import ContractError, Store, RenderReader, canonical, parse, identity, envelope, migrate_v0, hash_bytes

T="2026-12-09T00:00:00Z"
H="a"*64
def method(name="fixture"):
    return {"name":name,"version":"1","config_sha256":H}
def source(origin="synthetic", disposition="research_allowed"):
    return envelope("source",{"origin":origin,"locator":"fixture:local","revision":"1","content_sha256":H,"retrieved_utc":T,"rights":{"license":"owner-authored-research","terms":"internal test","attribution":"fixture author","disposition":disposition}})
def frame(unit="m"):
    return envelope("frame",{"name":"fixture-frame","definition":"Test Cartesian coordinates","axes":[{"name":"x","unit":unit}],"handedness":"right","epoch":None,"time_scale":None})
def space(fid):
    return envelope("space",{"name":"test-space","frame_id":fid,"variables":{"x":{"unit":"m","domain":{"kind":"finite","values":["-1","0","1"]}},"distance":{"unit":"m","domain":{"kind":"interval","lower":"0","upper":"100"}}},"generator":method(),"predicates":[],"prior":method("uniform"),"likelihood":method("gaussian"),"budget":{"max_candidates":100,"timeout_ms":500}})
def legacy():
    return b'{"schema":"possibly.state.v0","frame":"synthetic-cartesian","units":"arbitrary","evidence":{"class":"synthetic_observation","centers":[[0,0,0],[4,0,0],[0,4,0],[0,0,4]],"ranges":[3.74,3.62,5.90,2.44],"sigma":0.15},"inference":{"class":"derived_estimate","map":[2.088341,-1.008474,2.984559],"posterior_mean":[2.083143811,-0.995889386,2.982143164],"posterior_std":[0.168028286,0.229980849,0.151560191]},"uncertainty":"conditional on Gaussian errors and uniform grid prior"}'
class Core(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"fixture.sqlite"
        self.store=Store(self.path)
        self.src=self.store.append(source())
        self.frame=self.store.append(frame())
        self.space=self.store.append(space(self.frame))
    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()
    def ev(self, value="0", **kwargs):
        b={"space_id":self.space,"frame_id":self.frame,"variable":"x","unit":"m","class":"observation","origin":"synthetic","value":value,"uncertainty":{"kind":"exact"},"sources":[self.src],"parents":[],"method":None,"model":None,"note":None}
        b.update(kwargs)
        return envelope("evidence",b)
    def state(self, ids=(), assignments=None, parent=None, note=None):
        return envelope("state",{"space_id":self.space,"parent_id":parent,"evidence_ids":sorted(ids),"assignments":assignments or {},"created_utc":T,"note":note})
    def receipt(self, state):
        return envelope("render",{"state_id":state,"renderer":method("godot"),"config_sha256":H,"artifact_sha256":"b"*64,"media_type":"image/png","created_utc":T,"purpose":"candidate_visualization"})
    def rejects(self, rec):
        with self.assertRaises(ContractError):
            self.store.append(rec)
    def test_01_canonical_order(self):
        self.assertEqual(canonical({"b":2,"a":"é"}),b'{"a":"\\u00e9","b":2}')
        self.assertEqual(identity({"a":1,"b":2}),identity({"b":2,"a":1}))
    def test_02_canonical_unicode(self):
        self.assertNotEqual(identity("é"),identity("e\u0301"))
        self.assertEqual(parse(canonical({"x":["𝄞",True,None]})),{"x":["𝄞",True,None]})
    def test_03_reject_float_nonfinite_duplicate(self):
        for raw in ('{"x":1.0}','{"x":NaN}','{"x":Infinity}','{"x":1,"x":2}'):
            with self.subTest(raw=raw), self.assertRaises(ContractError):
                parse(raw)
    def test_04_integer_boundary_and_surrogate(self):
        for x in (9007199254740992,float("inf"),"\ud800",{"x":{1,2}}):
            with self.subTest(x=repr(x)), self.assertRaises(ContractError):
                canonical(x)
    def test_05_unknown_schema(self):
        r=self.ev(); r["schema"]="possibly.record.v999"; self.rejects(r)
    def test_06_unknown_keys(self):
        r=self.ev(); r["body"]["extra"]=True; self.rejects(r)
    def test_07_source_digest(self):
        r=source(); r["body"]["content_sha256"]="no"; self.rejects(r)
    def test_08_source_timestamp(self):
        r=source(); r["body"]["retrieved_utc"]="2026-02-30T00:00:00Z"; self.rejects(r)
    def test_09_unknown_license(self):
        r=source(); r["body"]["rights"]["license"]="UNKNOWN"; self.rejects(r)
    def test_10_held_source(self):
        rid=self.store.append(source(disposition="hold"))
        self.rejects(self.ev(sources=[rid]))
    def test_11_unknown_unit(self):
        self.rejects(frame("parsec-ish"))
    def test_12_frame_mismatch(self):
        fid=self.store.append(frame("km"))
        self.rejects(self.ev(frame_id=fid))
    def test_13_unit_mismatch(self):
        self.rejects(self.ev(unit="km"))
    def test_14_bad_epoch(self):
        r=frame(); r["body"]["time_scale"]="UTC"; self.rejects(r)
    def test_15_invalid_domains(self):
        for d in ({"kind":"finite","values":["0","0"]},{"kind":"finite","values":["1","0"]},{"kind":"interval","lower":"5","upper":"1"}):
            r=space(self.frame); r["body"]["variables"]["x"]["domain"]=d; self.rejects(r)
    def test_16_bad_budget(self):
        r=space(self.frame); r["body"]["budget"]["max_candidates"]=False; self.rejects(r)
    def test_17_wrong_ref_kind(self):
        self.rejects(self.ev(sources=[self.frame]))
    def test_18_missing_ref(self):
        self.rejects(self.ev(sources=["sha256:"+"0"*64]))
    def test_19_noncanonical_decimals(self):
        for x in ("1.0","01","-0","1e-3","NaN","1/3","+1","1.",1):
            with self.subTest(x=x):
                self.rejects(self.ev(x))
    def test_20_unknown_not_zero(self):
        r=self.ev(None,**{"class":"unknown","origin":"unknown","sources":[],"uncertainty":{"kind":"unknown"}})
        rid=self.store.append(r)
        self.assertIsNone(self.store.get(rid)["body"]["value"])
        self.rejects(self.state([rid],{"x":rid}))
        self.rejects(self.ev("0",**{"class":"unknown","origin":"unknown","sources":[],"uncertainty":{"kind":"unknown"}}))
    def test_21_zero_is_valid(self):
        rid=self.store.append(self.ev("0"))
        sid=self.store.append(self.state([rid],{"x":rid}))
        self.assertEqual(self.store.get(sid)["body"]["assignments"]["x"],rid)
    def test_22_invalid_uncertainty(self):
        for u in ({"kind":"stddev","sigma":"-1"},{"kind":"interval","lower":"2","upper":"3"},{"kind":"unknown","sigma":"0"}):
            self.rejects(self.ev(uncertainty=u))
    def test_23_synthetic_not_empirical(self):
        self.rejects(self.ev(origin="empirical"))
    def test_24_computed_not_observation(self):
        rid=self.store.append(source("computed"))
        self.rejects(self.ev(sources=[rid],origin="computed"))
    def test_25_derived_lineage_required(self):
        self.rejects(self.ev(**{"class":"derived","sources":[],"method":method()}))
    def test_26_proposal_not_promoted(self):
        a=self.store.append(self.ev())
        b=self.store.append(self.ev(**{"class":"proposal","sources":[],"parents":[a],"method":method()}))
        self.rejects(self.ev(**{"class":"derived","sources":[],"parents":[b],"method":method()}))
    def test_27_mixed_lineage(self):
        a=self.store.append(self.ev())
        emp=self.store.append(source("empirical"))
        b=self.store.append(self.ev("1",origin="empirical",sources=[emp]))
        r=self.ev(**{"class":"derived","sources":[],"parents":sorted([a,b]),"method":method(),"origin":"mixed"})
        self.store.append(r)
        r["body"]["origin"]="empirical"; self.rejects(r)
    def test_28_estimate_model(self):
        a=self.store.append(self.ev())
        r=self.ev(**{"class":"estimate","sources":[],"parents":[a],"method":method(),"model":{"prior":method("uniform"),"likelihood":method("gaussian"),"coverage":None}})
        self.store.append(r)
        r["body"]["model"]["coverage"]="1.1"; self.rejects(r)
        r["body"]["model"]["coverage"]="0.5"; r["body"]["model"]["prior"]=method("wrong"); self.rejects(r)
    def test_29_conflicting_evidence_and_history(self):
        a=self.store.append(self.ev("0"))
        first=self.store.append(self.state([a],{"x":a}))
        b=self.store.append(self.ev("1"))
        second=self.store.append(self.state([a,b],{"x":b},first))
        self.assertEqual([i for i,_ in self.store.history(second)],[second,first])
        self.assertEqual(len(self.store.get(second)["body"]["evidence_ids"]),2)
        self.rejects(self.state([b],{"x":b},first))
        self.assertEqual(self.store.get(first)["body"]["assignments"]["x"],a)
    def test_30_outside_domain_observation_retained(self):
        a=self.store.append(self.ev("20"))
        self.store.append(self.state([a]))
        self.rejects(self.state([a],{"x":a}))
    def test_31_no_solver_certificate_in_state(self):
        r=self.state(); r["body"]["status"]="unique"; self.rejects(r)
    def test_32_idempotence(self):
        a=self.ev()
        rid=self.store.append(a); before=self.store.ids()
        self.assertEqual(self.store.append(a),rid)
        self.assertEqual(self.store.ids(),before)
        a["body"]["value"]="1"; self.assertEqual(self.store.get(rid)["body"]["value"],"0")
    def test_33_batch_rollback(self):
        before=self.store.ids(); good=self.ev()
        with self.assertRaises(ContractError):
            self.store.append_many([good,self.ev(unit="kg")])
        self.assertEqual(self.store.ids(),before)
    def test_34_branching_and_reopen(self):
        root=self.store.append(self.state())
        a=self.store.append(self.state(parent=root,note="A"))
        b=self.store.append(self.state(parent=root,note="B"))
        with Store(self.path,readonly=True) as ro:
            self.assertEqual([i for i,_ in ro.history(a)],[a,root])
            self.assertEqual([i for i,_ in ro.history(b)],[b,root])
            with self.assertRaises(ContractError):
                ro.append(self.ev())
            self.assertEqual(ro.audit(),self.store.audit())
    def test_35_sql_update_delete_replace_blocked(self):
        for stmt,args in (
            ("UPDATE records SET kind='frame' WHERE id=?",(self.src,)),
            ("DELETE FROM records WHERE id=?",(self.src,)),
            ("INSERT OR REPLACE INTO records(id,kind,payload) VALUES(?,?,?)",(self.src,"source",canonical(source())))):
            with self.subTest(stmt=stmt), self.assertRaises(sqlite3.IntegrityError):
                self.store.db.execute(stmt,args)
    def test_36_render_isolated_channel(self):
        sid=self.store.append(self.state()); ids=self.store.ids("evidence")
        with self.assertRaises(ContractError):
            self.store.append(self.receipt(sid))
        with self.assertRaises(ContractError):
            self.store.append_render(self.ev())
        before=canonical(self.store.get(sid))
        reader=RenderReader(self.path)
        try:
            snap=reader.snapshot(sid)
            snap["state"]["body"]["note"]="local only"
            with self.assertRaises(sqlite3.OperationalError):
                reader._store.db.execute("INSERT INTO records(id,kind,payload) VALUES('x','state',x'00')")
        finally:
            reader.close()
        rid=self.store.append_render(self.receipt(sid))
        self.assertEqual(self.store.get(rid)["kind"],"render")
        self.assertEqual(canonical(self.store.get(sid)),before)
        self.assertEqual(self.store.ids("evidence"),ids)
    def test_37_render_cannot_be_observation_source(self):
        sid=self.store.append(self.state())
        rid=self.store.append_render(self.receipt(sid))
        self.rejects(self.ev(sources=[rid]))
    def test_38_tamper_detection(self):
        self.store.db.execute("DROP TRIGGER records_no_update")
        self.store.db.execute("UPDATE records SET payload=? WHERE id=?",(canonical(source("empirical")),self.src))
        with self.assertRaises(ContractError):
            self.store.get(self.src)
        with self.assertRaises(ContractError):
            self.store.audit()
    def test_39_unknown_store_version(self):
        path=Path(self.tmp.name)/"future.sqlite"
        db=sqlite3.connect(path); db.execute("PRAGMA user_version=99"); db.close()
        with self.assertRaises(ContractError):
            Store(path)
    def test_40_unrecognized_v0_store(self):
        path=Path(self.tmp.name)/"old.sqlite"
        db=sqlite3.connect(path); db.execute("CREATE TABLE legacy(x)"); db.close()
        with self.assertRaises(ContractError):
            Store(path)
    def test_41_legacy_migration_lossless_numbers(self):
        rows,sid=migrate_v0(legacy(),retrieved_utc=T)
        self.store.append_many(rows)
        self.assertEqual(rows[0]["body"]["content_sha256"],hash_bytes(legacy()))
        state=self.store.get(sid)["body"]
        obs=[self.store.get(x)["body"] for x in state["evidence_ids"]]
        self.assertEqual(sum(r["class"]=="observation" for r in obs),16)
        self.assertEqual(sum(r["class"]=="proposal" for r in obs),6)
        self.assertEqual(self.store.get(state["assignments"]["x"])["body"]["value"],"2.088341")
        self.assertEqual(self.store.audit()["records"],29)
        self.assertEqual(migrate_v0(legacy(),retrieved_utc=T),(rows,sid))
    def test_42_legacy_reject_bad_semantics(self):
        raw=legacy().replace(b"synthetic_observation",b"observed")
        with self.assertRaises(ContractError):
            migrate_v0(raw,retrieved_utc=T)
    def test_43_cross_space_parent(self):
        a=self.store.append(self.ev())
        r=space(self.frame);r["body"]["name"]="other"
        sid=self.store.append(r)
        self.rejects(self.ev(**{"class":"derived","space_id":sid,"sources":[],"parents":[a],"method":method()}))
    def test_44_oversize(self):
        with self.assertRaises(ContractError):
            canonical("x"*2000001)
    def test_45_layout_change_rejected(self):
        self.store.db.execute("DROP TRIGGER records_no_delete")
        with self.assertRaises(ContractError):
            Store(self.path)
    def test_46_reference_sorted_unique(self):
        self.rejects(self.ev(sources=[self.src,self.src]))
    def test_47_parent_estimate_not_derived(self):
        a=self.store.append(self.ev())
        b=self.store.append(self.ev(**{"class":"estimate","sources":[],"parents":[a],"method":method(),"model":{"prior":method("uniform"),"likelihood":method("gaussian"),"coverage":None}}))
        self.rejects(self.ev(**{"class":"derived","sources":[],"parents":[b],"method":method()}))
    def test_48_explicit_empty_state(self):
        s=self.store.append(self.state())
        self.assertEqual(self.store.get(s)["body"]["assignments"],{})
        self.assertEqual(self.store.get(s)["body"]["evidence_ids"],[])
if __name__=="__main__":
    unittest.main()
