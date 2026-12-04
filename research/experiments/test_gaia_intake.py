import math, unittest
from gaia_intake import convert
class TestGaia(unittest.TestCase):
 def test_geometry(self):
  rows=convert(b"source_id,ref_epoch,ra,dec,parallax,parallax_error,pmra,pmdec\n123,2020,90,0,100,1,,\n")
  self.assertAlmostEqual(rows[0]["xyz_pc"][1],10)
  self.assertAlmostEqual(rows[0]["distance_pc_sigma_linear"],.1)
 def test_reject_invalid(self):
  with self.assertRaises(AssertionError):
   convert(b"source_id,ref_epoch,ra,dec,parallax,parallax_error,pmra,pmdec\n123,2020,90,0,100,20,,\n")
if __name__=="__main__":unittest.main()
