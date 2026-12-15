import os,unittest
from unittest.mock import patch
from possibly.mesh_bridge import credentials,configured,health,status,distributed_proof
from possibly.inverse import reconstruct
from possibly.possibility_intelligence import advise
class ExistingCabin(unittest.TestCase):
    def test_existing_config_alias(self):
        with patch.dict(os.environ,{"NEURALMESH_ACCESS_TOKEN":"test","POSSIBLY_MESH_TOKEN":"","POSSIBLY_MESH_URL":"","NEURALMESH_URL":""}):
            self.assertEqual(credentials(),("https://neuralmesh-ten.vercel.app/api/mesh","test"))
            self.assertTrue(configured())
    def test_health(self):
        with patch.dict(os.environ,{"POSSIBLY_MESH_TOKEN":"test"}),patch("possibly.mesh_bridge.call",return_value={"status":"configured","mode":"research","workflow":"stage21-chat.yml","secret":"not returned"}):
            self.assertEqual(health()["workflow"],"stage21-chat.yml")
            self.assertNotIn("secret",health())
    def test_auto_mode(self):
        q=reconstruct("artifact")
        ref=dict(observations=q["observation_log"],candidate=q["selected_index"],state_id=q["state_id"],candidate_id=q["selected_id"])
        with patch("possibly.mesh_bridge.configured",return_value=True),patch("possibly.mesh_bridge.call",return_value={"id":"fake-test-id"}) as call:
            r=advise("artifact",ref,"compare alternatives","mesh")
            self.assertEqual(r["mode"],"mesh-pending")
            self.assertEqual(call.call_args.kwargs["payload"]["mode"],"auto")
            self.assertFalse(call.call_args.kwargs["payload"]["recordExperience"])
    def test_failed_run_cannot_be_a_proof(self):
        with patch("possibly.mesh_bridge.call",return_value={"status":"completed","conclusion":"failure","answer":{"output":"preview"}}):
            with self.assertRaises(ValueError):status("c5ab3551-3165-492c-a401-ff759f889be2")
