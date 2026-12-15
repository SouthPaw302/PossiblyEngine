import tempfile,unittest,math
from pathlib import Path
from unittest.mock import patch
from tests.test_scientific_store import fixture
from possibly.stellar_reconstruction import reconstruct_many,reconstruct
from possibly.exploration import stations,interpretation,discovery,verify_discovery
from possibly.contract import hash_bytes,canonical
class Exploration(unittest.TestCase):
    def test_one_digest(self):
        with tempfile.TemporaryDirectory() as t:
            d=fixture(Path(t)/"g");d["rows"]*=100
            with patch("possibly.stellar_reconstruction.hash_bytes",wraps=hash_bytes) as digest:
                rows=list(reconstruct_many(d))
                self.assertEqual(digest.call_count,1)
            self.assertEqual(len(rows),100)
            self.assertEqual(rows[0],reconstruct(d,0))
    def test_discovery_and_groups(self):
        with tempfile.TemporaryDirectory() as t:
            d=fixture(Path(t)/"g");r=discovery(d,0)
            self.assertTrue(verify_discovery(d,0,r["id"],r["answer"])["correct"])
            self.assertFalse(verify_discovery(d,0,r["id"],"NaN")["correct"])
            self.assertEqual(stations([dict(key=d["key"],rows=1)])[0]["rows"],1)
    def test_planet_scenario_is_not_observation(self):
        d=dict(key="exoplanets",frame="archive equatorial coordinates",origin="empirical",source={"content_sha256":"0"*64},limitations="host coordinates",columns={"orbit_au":"AU","period":"day"},rows=[dict(id="b",label="b",note="Host Test; coordinates refer to host, not planet",values={"orbit_au":"2","period":"365"})])
        x=interpretation(d,0)["detail"]
        self.assertIsNone(x["planet_position"])
        self.assertEqual(x["host"],"Test")
        self.assertTrue(all(abs(math.hypot(p[0],p[1])-2)<1e-12 for p in x["orbit_scenario"]["points"]))
        d["rows"][0]["values"]["orbit_au"]=None
        self.assertNotIn("orbit_scenario",interpretation(d,0)["detail"])
