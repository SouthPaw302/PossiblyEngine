import os
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from main import app
from possibly.game import mission
from research.worlds.world import point

class GameTest(unittest.TestCase):
    def setUp(self): self.c=TestClient(app)
    def test_missions(self):
        for key in ("lost-valley","lost-star"):
            results=[mission(key,i) for i in range(4)]
            self.assertEqual(results[0]["count"],64 if key=="lost-valley" else 7)
            self.assertEqual(results[-1]["count"],1)
            self.assertTrue(all(a["count"]>=b["count"] for a,b in zip(results,results[1:])))
            q=results[1]
            log=[{k:v for k,v in c.items() if k!="label"} for c in q["clues"]]
            r=self.c.post("/api/navigate",json={"domain":q["domain"],"observations":log,"render_extent":96})
            self.assertEqual(r.status_code,200,r.text[:300])
            self.assertEqual(r.json()["state_id"],q["state_id"])
            if key=="lost-valley":
                t=r.json()["geometry"]["terrain"]
                self.assertEqual(t["size"],96)
                for x,y in t["probes"]:
                    self.assertEqual(t["heights"][y][x],point(t["seed"],x-32,y-32))
    def test_guide(self):
        with patch.dict(os.environ,{"POSSIBLY_GUIDE_URL":"","POSSIBLY_GUIDE_GITHUB_TOKEN":""}):
            r=self.c.post("/api/game/guide",json={"mission":"lost-star","count":1,"question":"Are the stars real?"})
            self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(r.json()["mode"],"field-guide")
            self.assertIn("docs/DOMAIN_ADAPTERS.md",r.json()["sources"])
    def test_experiments(self):
        route=self.c.post("/api/game/route",json={"seed":37})
        self.assertEqual(route.status_code,200,route.text[:300])
        self.assertGreater(len(route.json()["points"]),1)
        wave=self.c.get("/api/game/wave")
        self.assertEqual(wave.status_code,200,wave.text[:300])
        self.assertLess(wave.json()["max_discrete_replay_error"],1e-10)
        self.assertAlmostEqual(wave.json()["l2_error"],0.0031910255,places=8)
        self.assertEqual(len(wave.json()["frames"][0]),32)
