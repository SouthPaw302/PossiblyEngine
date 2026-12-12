import tempfile,unittest
from pathlib import Path
from possibly.catalogue import write_layer
from possibly.contract import canonical
from possibly.cross_catalogue import associations,ARCSEC
from tests.test_scientific_store import fixture
class CrossCatalogue(unittest.TestCase):
    def test_candidates_preserve_nulls_and_scope(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);g=fixture(p/"g")
            g["frame"]="ICRS barycentric astrometry; reference epoch per row; derived Cartesian parsecs"
            root=p/"bundle";entries=[write_layer(root,g)]
            def add(key,frame,cols,vals,id):
                d={**g,"key":key,"frame":frame,"title":key,"columns":cols,
                   "source":{**g["source"],"license":"NASA-archive-source-terms"},
                   "rows":[dict(id=id,label=id,values=vals,note="Host Test; coordinates refer to host, not planet; composite values.")]}
                entries.append(write_layer(root,d))
            add("roman-wfi-sources","ICRS angular positions; F106 AB magnitude; no radial distances",dict(ra="deg",dec="deg",distance="pc"),dict(ra="0.001",dec="0",distance=None),"product:1")
            add("hyg","J2000 equatorial heliocentric Cartesian",dict(x="pc",y="pc",z="pc",distance="pc"),dict(x="20",y="0",z="0",distance="20"),"hyg:1")
            add("exoplanets","archive equatorial coordinates",dict(x="pc",y="pc",z="pc",distance="pc"),dict(x="15",y="0",z="0",distance="15"),"planet:1")
            (root/"manifest.json").write_bytes(canonical(dict(schema="possibly.catalogue-manifest.v1",layers=entries,holds=[])))
            a=associations(root,g["key"],0);groups={v["family"]:v for v in a["groups"]}
            roman=groups["roman-wfi-sources"]["candidates"][0]
            self.assertAlmostEqual(roman["separation_arcsec"],3.6,places=6)
            self.assertIsNone(roman["target"]["distance_pc"]);self.assertIsNone(roman["distance_difference_pc"])
            self.assertFalse(roman["identity_confirmed"])
            self.assertEqual(groups["hyg"]["candidates"][0]["distance_difference_pc"],20)
            self.assertEqual(groups["exoplanets"]["candidates"][0]["target"]["host"],"Test")
            self.assertEqual(groups["gaia-dr4"]["matching"],0)
            self.assertEqual(associations(root,g["key"],0,1)["groups"][-1]["matching"],0)
            self.assertEqual(associations(root,"worlds",0)["status"],"NO_COMPARABLE_DIRECTION")
