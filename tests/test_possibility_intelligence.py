import unittest
from possibly.inverse import reconstruct
from possibly.possibility_intelligence import notebook,verify_entry,advise,validate_proposal,context,recommend
from possibly.contract import ContractError
def ref(q):return dict(observations=q["observation_log"],candidate=q["selected_index"],state_id=q["state_id"],candidate_id=q["selected_id"])
class IntelligenceTests(unittest.TestCase):
    def test_notebook_roundtrip(self):
        q=reconstruct("artifact");entry=notebook("artifact",ref(q),"Test")
        self.assertEqual(entry,verify_entry(entry))
        entry["count"]=0
        with self.assertRaises(ContractError):verify_entry(entry)
    def test_grounded_advice(self):
        q=reconstruct("artifact")
        a=advise("artifact",ref(q),"what now?")
        self.assertEqual(a["context"]["count"],36)
        self.assertEqual(a["recommendation"]["action"],"measure")
        c=context(q);p={k:c[k] for k in ("state_id","candidate_id","count")};p.update(action=c["allowed_action"],field=c["allowed_field"])
        self.assertEqual(validate_proposal(q,p),p)
        p["count"]=37
        with self.assertRaises(ContractError):validate_proposal(q,p)
    def test_no_invented_measurement(self):
        q=reconstruct("molecule",[dict(variable=n,value="3",kind="exact",sigma=None) for n in ("range_a2","range_b2","range_c2")])
        self.assertEqual(recommend(q)["action"],"extend-model")
