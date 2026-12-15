import math,tempfile,unittest
from pathlib import Path
from tests.test_scientific_store import fixture
from possibly.stellar_reconstruction import reconstruct,photometry,color_proxy,MAS_RAD
class StellarReconstruction(unittest.TestCase):
    def test_distance_and_tangent(self):
        with tempfile.TemporaryDirectory() as t:
            d=fixture(Path(t)/"g");v=d["rows"][0]["values"];v.update(pmra="1000",pmdec="0")
            r=reconstruct(d,0,100,phot={"bp_rp":1.2})
            self.assertAlmostEqual(r["distance_pc"],40)
            self.assertAlmostEqual(r["absolute_magnitude_uncorrected"],8-5*math.log10(4))
            self.assertAlmostEqual(r["motion"]["projected_xyz_pc"][1],40*100*1000*MAS_RAD)
            self.assertAlmostEqual(r["motion"]["tangential_speed_km_s"],4.740470463533349*40)
            self.assertIsNone(r["motion"]["radial_velocity_km_s"]);self.assertIsNone(r["bolometric_luminosity_solar"])
            lo,hi=r["parallax_one_sigma_distance_interval_pc"];self.assertLess(lo,40);self.assertGreater(hi,40)
            self.assertNotEqual(r["display_color"],color_proxy(None))
            v["pmra"]=None;self.assertIsNone(reconstruct(d,0,10)["motion"])
            with self.assertRaises(ValueError):reconstruct(d,0,101)
    def test_photometry_scope(self):
        raw=b"source_id,phot_bp_mean_mag,phot_rp_mean_mag\n123,12,10\n124,,10\n"
        r=photometry(raw,{"123","124"});self.assertEqual(r["123"]["bp_rp"],2);self.assertIsNone(r["124"]["bp_rp"])
        with self.assertRaises(ValueError):photometry(raw,{"123"})

    def test_empirical_parallax_sensitivity(self):
        from possibly.stellar_reconstruction import parallax_alternatives,enrich_atlas
        from possibly.game_labs import atlas_geometry
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t:
            d=fixture(Path(t)/"g")
            q=reconstruct(d,0)
            v=parallax_alternatives(d,q)
            self.assertEqual(v["record_id"],q["record_id"])
            self.assertEqual(v["source_sha256"],q["source_sha256"])
            self.assertEqual(len(v["alternatives"]),5)
            for x in v["alternatives"]:
                self.assertAlmostEqual(x["parallax_mas"]*x["distance_pc"],1000)
                self.assertAlmostEqual(x["relative_gaussian_likelihood"],math.exp(-.5*x["offset_sigma"]**2))
            with patch("possibly.stellar_reconstruction.photometry_context",return_value={}):
                a=enrich_atlas(Path(t)/"g",d,atlas_geometry(d,0))
            self.assertEqual(a["empirical_inverse"]["display_vertices"][2],a["points"][0]["xyz"])
            self.assertEqual(a["lines"][-1]["kind"],"parallax_one_sigma")
