import tempfile,unittest
from pathlib import Path
from possibly.catalogue import write_layer
from possibly.contract import canonical
from possibly.scientific_store import ScientificStore
from possibly.stellar_hierarchy import page
from possibly.stellar_stream import neighborhood
from tests.test_scientific_store import fixture,HEADER
from tools.expand_astronomy import validate_rows,shell_query
class Expansion(unittest.TestCase):
    def test_disjoint_shell_and_paging(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);near=fixture(p/"near");far=fixture(p/"far")
            raw=HEADER+b"124,2016,0,0,4,0.1,,,8\n"
            rows=validate_rows(raw,"DR3",0,1)
            self.assertAlmostEqual(float(rows[0]["values"]["distance"]),250)
            for value in (2.5,5.1,25):
                with self.assertRaises(ValueError):validate_rows(HEADER+f"124,2016,0,0,{value},0.1,,,8\n".encode(),"DR3",0,1)
            self.assertIn("parallax <= 5",shell_query("DR3",0,1))
            far["key"]="gaia-dr3-tile-00-shell-01";far["rows"]=rows;far["frame"]=near["frame"]
            e=write_layer(p/"far",far)
            (p/"far"/"manifest.json").write_bytes(canonical(dict(schema="possibly.catalogue-manifest.v1",layers=[e],holds=[])))
            with ScientificStore(p/"science.sqlite") as s:
                s.ingest(p/"near");s.ingest(p/"far");self.assertEqual(s.audit()["rows"],2)
                a=page(s,"DR3",0,0,1);b=page(s,"DR3",0,0,1,a["next_cursor"])
                self.assertEqual(a["sample_rows"],2);self.assertEqual(b["points"][0]["key"],far["key"])
                self.assertIsNone(b["next_cursor"])
                n=neighborhood(s.snapshot(p/"views"),"DR3",[0,0,0],400)
                self.assertEqual((n["tiles"],n["shards"],n["loaded_rows"]),(1,2,2))
                self.assertEqual(n["points"][1]["id"],"124")
