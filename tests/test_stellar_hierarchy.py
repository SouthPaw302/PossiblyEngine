import tempfile,unittest
from pathlib import Path
from possibly.contract import canonical,hash_bytes,ContractError
from possibly.catalogue import write_layer
from possibly.scientific_store import ScientificStore
from possibly.stellar_hierarchy import bounds,node_for,page
from tools.astronomy_intake import gaia_rows
from tests.test_scientific_store import fixture,HEADER

class Hierarchy(unittest.TestCase):
    def test_bounds(self):
        for level in (0,1,6,12):
            for pixel in (0,1,12*4**level-1):
                lo,hi=bounds(level,pixel)
                self.assertEqual(node_for(str(lo),level),pixel)
                self.assertEqual(node_for(str(hi-1),level),pixel)
        for bad in [(13,0),(0,12),(1,-1)]:
            with self.assertRaises(ContractError):bounds(*bad)
    def test_keyset_and_children(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);d=fixture(p/"bundle")
            root=p/"bundle";(root/(d["key"]+".json")).unlink()
            ids=[1,2,9,10,100,(1<<57)+8,(2<<57)+1,(3<<57)+1]
            raw=HEADER+b"".join(f"{i},2016,0,0,25,0.5,,,8\n".encode() for i in ids)
            d["rows"]=gaia_rows(raw,len(ids),"DR3");e=write_layer(root,d)
            (root/"manifest.json").write_bytes(canonical(dict(schema="possibly.catalogue-manifest.v1",layers=[e],holds=[])))
            with ScientificStore(p/"science.sqlite") as s:
                s.ingest(root)
                first=page(s,"DR3",0,0,3)
                self.assertEqual([c["sample_rows"] for c in first["children"]],[5,1,1,1])
                self.assertEqual(first["base_regions_sampled"],1)
                seen=[x["id"] for x in first["points"]];cursor=first["next_cursor"]
                while cursor:
                    q=page(s,"DR3",0,0,3,cursor);seen.extend(x["id"] for x in q["points"]);cursor=q["next_cursor"]
                self.assertEqual(seen,[str(i) for i in ids])
                self.assertEqual(page(s,"DR3",1,1)["sample_rows"],1)
                self.assertFalse(page(s,"DR3",0,1)["base_sample_available"])
                with self.assertRaises(ValueError):page(s,"DR3",1,0,3,first["next_cursor"])
                with self.assertRaises(ValueError):page(s,"DR4",0,0,3,first["next_cursor"])
                with self.assertRaises(ContractError):page(s,"DR3",0,0,expected_manifest="0"*64)
                self.assertIsNone(page(s,"DR3",12,0)["children"] or None)
    def test_legacy_database_migrates(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);fixture(p/"bundle")
            with ScientificStore(p/"science.sqlite") as s:
                s.ingest(p/"bundle");s.db.execute("DROP INDEX gaia_nested_id");s.db.commit()
            with ScientificStore(p/"science.sqlite",create=False) as s:
                self.assertEqual(page(s,"DR3",0,0)["sample_rows"],1)
                self.assertIsNotNone(s.db.execute("SELECT name FROM sqlite_master WHERE name='gaia_nested_id'").fetchone())
