import tempfile
import subprocess
import sys
import json
import unittest
from pathlib import Path
from possibly import Store, ContractError
from possibly.navigator import snapshot, observe
from possibly.solver import load_receipt

class NavigatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"navigator.sqlite"
        self.store=Store(self.path)
    def tearDown(self):
        self.store.close();self.tmp.cleanup()
    def test_terrain_and_selection(self):
        a=snapshot(self.store,"terrain")
        self.assertEqual(a["solver"]["status"],"unconstrained")
        self.assertEqual(len(a["solver"]["candidates"]),64)
        before=self.store.ids()
        b=snapshot(self.store,"terrain",a["state_id"],1)
        self.assertEqual(a["state_id"],b["state_id"])
        self.assertNotEqual(a["geometry"]["terrain"]["seed"],b["geometry"]["terrain"]["seed"])
        self.assertEqual(self.store.ids(),before)
        self.assertEqual(load_receipt(self.path.parent/"solver-receipts",b["receipt_id"]),b["solver"])
    def test_contradiction_and_undo(self):
        root=snapshot(self.store,"terrain")
        v=root["solver"]["candidates"][0]["h0"]
        a=observe(self.store,"terrain",root["state_id"],"h0",v,"exact")
        b=observe(self.store,"terrain",a["state_id"],"h0","101","exact")
        self.assertEqual(b["solver"]["status"],"inconsistent")
        self.assertEqual(len(b["evidence"]),2)
        self.assertIsNone(b["geometry"]["terrain"])
        self.assertEqual(b["history"][1]["id"],a["state_id"])
        self.assertEqual(snapshot(self.store,"terrain",a["state_id"])["solver"],a["solver"])
    def test_stellar_and_partial(self):
        a=snapshot(self.store,"stellar")
        self.assertEqual(len(a["geometry"]["stars"]),7)
        self.assertEqual(snapshot(self.store,"stellar",a["state_id"],limit=1)["solver"]["status"],"partial")
        b=observe(self.store,"stellar",a["state_id"],"x","-4","exact")
        self.assertEqual(b["solver"]["status"],"unique")
        self.assertEqual(sum(s["admitted"] for s in b["geometry"]["stars"]),1)
        self.assertEqual(sum(s["selected"] for s in b["geometry"]["stars"]),1)
    def test_uncertainty_and_bad_input(self):
        a=snapshot(self.store,"stellar")
        b=observe(self.store,"stellar",a["state_id"],"magnitude","2","stddev","1")
        self.assertEqual(b["solver"]["admitted_count"],7)
        self.assertEqual(b["solver"]["posterior"]["coverage"],"1")
        before=self.store.ids()
        for args in (("x","NaN","exact",None),("x","1","stddev","0"),("index","0","exact",None)):
            with self.assertRaises(ContractError):observe(self.store,"stellar",a["state_id"],*args)
        self.assertEqual(self.store.ids(),before)
    def test_domain_mismatch(self):
        a=snapshot(self.store,"terrain")
        with self.assertRaises(ContractError):snapshot(self.store,"stellar",a["state_id"])
        self.assertEqual(self.store.audit()["kinds"]["state"],2)
    def test_absolute_bridge_from_unrelated_directory(self):
        bridge=Path(__file__).resolve().parents[1]/"tools"/"navigator_bridge.py"
        result=subprocess.run([sys.executable,str(bridge),"--db",str(Path(self.tmp.name)/"external.sqlite"),"--domain","terrain"],cwd=self.tmp.name,capture_output=True,text=True,timeout=30,check=True)
        self.assertEqual(result.stderr,"")
        packet=json.loads(result.stdout)
        self.assertEqual(packet["schema"],"possibly.navigator.v1")
        self.assertEqual(packet["solver"]["admitted_count"],64)
if __name__=="__main__":unittest.main()
