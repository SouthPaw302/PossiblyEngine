import math
import unittest
from tools.astronomy_intake import gaia_rows,gaia_query,footprint_center
HEAD=b"source_id,ref_epoch,ra,dec,parallax,parallax_error,pmra,pmdec,phot_g_mean_mag\n"
class TestIntake(unittest.TestCase):
    def test_gaia(self):
        r=gaia_rows(HEAD+b"123,2016,90,0,25,1,,,8\n",1,"DR3")[0]
        self.assertAlmostEqual(float(r["values"]["y"]),40)
        self.assertIsNone(r["values"]["pmra"])
    def test_gaia_reject(self):
        for line in [b"123,2016,90,0,25,5,,,8\n",b"123,2016,90,0,NaN,1,,,8\n"]:
            with self.assertRaises(ValueError): gaia_rows(HEAD+line,1,"DR4")
    def test_duplicates_and_cap(self):
        line=b"123,2016,90,0,25,1,,,8\n"
        with self.assertRaises(ValueError): gaia_rows(HEAD+line+line,2,"DR4")
        with self.assertRaises(ValueError): gaia_rows(HEAD+line+line.replace(b"123",b"124"),1,"DR4")
    def test_query(self):
        self.assertIn("gaiadr4.gaia_source",gaia_query("DR4",1024))
        with self.assertRaises(ValueError): gaia_query("DR3",4097)
    def test_footprint(self):
        a,d=footprint_center("POLYGON ICRS 359 -1 1 -1 1 1 359 1")
        self.assertLess(min(a,360-a),1e-6);self.assertAlmostEqual(d,0)
        with self.assertRaises(ValueError): footprint_center("POLYGON ICRS 0 91 1 0 2 0")
if __name__=="__main__": unittest.main()
