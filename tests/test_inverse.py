import unittest
from possibly.inverse import reconstruct,MODELS,forward
class InverseTests(unittest.TestCase):
    def obs(self,n,v):return dict(variable=n,value=str(v),kind="exact",sigma=None)
    def test_models(self):
        for model in MODELS:
            q=reconstruct(model)
            self.assertTrue(q["solver"]["complete"],model)
            self.assertEqual(q["solver"]["admitted_count"],len(list(forward(model))))
            self.assertTrue(q["geometry"]["points"] or q["geometry"]["lines"] or q["geometry"]["surface"])
            self.assertEqual(q["state_id"],reconstruct(model,candidate=1)["state_id"])
    def test_artifact_and_conflict(self):
        obs=[self.obs("front_width",2),self.obs("front_height",3)]
        a=reconstruct("artifact",obs)
        self.assertEqual(a["solver"]["admitted_count"],4)
        self.assertEqual(a["measurement_plan"][0]["field"],"side_width")
        self.assertAlmostEqual(a["measurement_plan"][0]["expected_information_bits"],2)
        b=reconstruct("artifact",obs+[self.obs("side_width",4)])
        self.assertEqual(b["solver"]["status"],"unique")
        c=reconstruct("artifact",obs+[self.obs("side_width",4),self.obs("side_width",2)])
        self.assertEqual(c["solver"]["status"],"inconsistent")
        self.assertIsNone(c["selected"])
    def test_mirror(self):
        q=reconstruct("molecule",[self.obs("range_a2",3),self.obs("range_b2",3),self.obs("range_c2",3)])
        self.assertEqual({r["z"] for r in q["solver"]["candidates"]},{"-1","1"})
        self.assertEqual(q["measurement_plan"][0]["expected_information_bits"],0)
    def test_terrain(self):
        q=reconstruct("earth",[self.obs("center",10),self.obs("east_probe",12),self.obs("north_probe",8)])
        self.assertEqual(q["solver"]["admitted_count"],1)
        self.assertEqual(len(q["geometry"]["surface"]["vertices"]),289)
    def test_soft_partial(self):
        q=reconstruct("stellar",[dict(variable="parallax",value="25",kind="stddev",sigma="1")])
        self.assertEqual(q["solver"]["admitted_count"],10)
        self.assertAlmostEqual(sum(map(float,q["solver"]["posterior"]["weights"])),1)
        q=reconstruct("stellar",limit=1)
        self.assertFalse(q["solver"]["complete"]);self.assertEqual(q["measurement_plan"],[])
