import unittest
from possibly.inverse import reconstruct,compare
from possibly.contract import ContractError
def ref(q):return dict(observations=q["observation_log"],candidate=q["selected_index"],state_id=q["state_id"],candidate_id=q["selected_id"])
class AlternativeNavigation(unittest.TestCase):
    def test_same_state_distinct_candidates(self):
        a=reconstruct("artifact");b=reconstruct("artifact",candidate=1)
        self.assertEqual(a["state_id"],b["state_id"])
        self.assertNotEqual(a["selected_id"],b["selected_id"])
        c=compare("artifact",ref(a),ref(b))
        self.assertTrue(c["same_evidence"]);self.assertFalse(c["same_candidate"])
        self.assertTrue(c["reference_still_admitted"])
        self.assertTrue(c["changes"])
    def test_candidate_identity_survives_filter(self):
        a=reconstruct("artifact",candidate=12)
        b=reconstruct("artifact",[dict(variable="front_width",value="2",kind="exact",sigma=None)])
        self.assertEqual(a["selected_id"],b["selected_id"])
        self.assertNotEqual(a["state_id"],b["state_id"])
        self.assertTrue(compare("artifact",ref(a),ref(b))["same_candidate"])
        c=compare("artifact",ref(reconstruct("artifact")),ref(b))
        self.assertFalse(c["same_evidence"]);self.assertFalse(c["reference_still_admitted"])
    def test_reject_stale_reference(self):
        a=reconstruct("math");r=ref(a);r["candidate"]=1
        with self.assertRaises(ContractError):compare("math",r,ref(a))
    def test_all_models(self):
        from possibly.inverse import MODELS
        for k in MODELS:
            a=reconstruct(k);b=reconstruct(k,candidate=1)
            c=compare(k,ref(a),ref(b))
            self.assertTrue(c["same_evidence"]);self.assertFalse(c["same_candidate"])
            self.assertEqual(len(a["candidate_ids"]),len(set(a["candidate_ids"])))
