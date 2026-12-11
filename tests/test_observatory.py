import os,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from main import app
from possibly.game_labs import atlas_geometry

class ObservatoryTest(unittest.TestCase):
    def setUp(self):self.c=TestClient(app)
    def test_image_reconstruction(self):
        for stage,n in enumerate((36,3,1,0)):
            q=self.c.post("/api/game/image-experiment",json={"trial":0,"stage":stage})
            self.assertEqual(q.status_code,200,q.text[:500])
            j=q.json()
            self.assertEqual(j["admitted"],n)
            self.assertTrue(j["receipt_id"].startswith("sha256:"))
            self.assertAlmostEqual(sum(x["weight"] for x in j["candidates"]),1 if n else 0)
    def test_orbits(self):
        for e in ("0","0.25","0.5","0.75"):
            q=self.c.post("/api/game/orbit",json={"eccentricity":e})
            self.assertEqual(q.status_code,200,q.text[:300])
            j=q.json()
            self.assertLess(j["closure_error"],1e-6)
            self.assertLess(j["energy_drift"],1e-7)
            self.assertEqual(len(j["positions"]),181)
    def test_atlas(self):
        layer={"title":"Fixture","columns":{"lon":"deg","lat":"deg","height":"m"},"origin":"synthetic","source":{},"limitations":"test only","rows":[{"id":"a","label":"a","values":{"lon":"1","lat":"2","height":"3"}},{"id":"b","label":"b","values":{"lon":"2","lat":"3","height":"4"}}]}
        r=atlas_geometry(layer,1)
        self.assertEqual(r["kind"],"geographic")
        self.assertEqual(r["displayed"],2)
        self.assertTrue(r["points"][-1]["selected"])
    def test_research_and_mesh(self):
        with patch.dict(os.environ,{"POSSIBLY_GUIDE_GITHUB_TOKEN":"","POSSIBLY_MESH_TOKEN":"","POSSIBLY_MESH_URL":""}):
            q=self.c.get("/api/game/research").json()
            self.assertEqual(len(q["jobs"]),6)
            self.assertFalse(q["runner_configured"])
            self.assertEqual(self.c.post("/api/game/research/run",json={"job":"cinematic"}).status_code,503)
            self.assertEqual(self.c.post("/api/game/guide",json={"mission":"lost-star","question":"What is this?","provider":"mesh"}).status_code,503)
        with patch.dict(os.environ,{"POSSIBLY_MESH_URL":"https://example.invalid/api/mesh","POSSIBLY_MESH_TOKEN":"test"}),patch("possibly.mesh_bridge.call",return_value={"id":"c5ab3551-3165-492c-a401-ff759f889be2"}):
            q=self.c.post("/api/game/guide",json={"mission":"lost-star","question":"What is this?","provider":"mesh"}).json()
            self.assertEqual(q["mode"],"mesh")
