import unittest
from possibly.scientific_geometry import angular_geometry,numeric_geometry
class TestScientificGeometry(unittest.TestCase):
    def test_angular_wrap(self):
        layer={"rows":[{"id":"a","label":"a","values":{"ra":"359","dec":"0","distance":None},"note":"s_region=POLYGON ICRS 358 -1 0 -1 0 1 358 1"},{"id":"b","label":"b","values":{"ra":"1","dec":"0","distance":None},"note":"s_region=POLYGON ICRS 0 -1 2 -1 2 1 0 1"}]}
        a,l,axes=angular_geometry(layer,[0,1],1)
        self.assertEqual(len(l),2);self.assertEqual(l[0]["vertices"][0],l[0]["vertices"][-1])
        self.assertTrue(a[1]["selected"]);self.assertTrue(all(p["xyz"][2]==0 for p in a))
        b,_,_=angular_geometry(layer,[0,1],0);self.assertEqual(a[1]["xyz"],b[1]["xyz"])
    def test_interval(self):
        layer={"columns":{"min_age":"Ma","max_age":"Ma"},"rows":[{"id":"a","label":"a","values":{"min_age":"10","max_age":"20"}},{"id":"b","label":"b","values":{"min_age":"15","max_age":"25"}}]}
        p,l,axes=numeric_geometry(layer,[0,1],0)
        self.assertAlmostEqual(l[0]["vertices"][0][0],-14)
        self.assertAlmostEqual(l[1]["vertices"][1][0],14)
        self.assertTrue(p[0]["selected"])
    def test_missing(self):
        layer={"columns":{"x":"1","y":"1"},"rows":[{"id":"a","label":"a","values":{"x":"1","y":None}},{"id":"b","label":"b","values":{"x":"2","y":"3"}}]}
        p,_,_=numeric_geometry(layer,[0,1],0);self.assertEqual([v["id"] for v in p],["b"])
