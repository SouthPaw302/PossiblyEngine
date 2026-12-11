"""HTTP contract tests against the actual Python engine."""
import os
import io
import tempfile
from PIL import Image
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from services.engine.main import app

class BrowserTest(unittest.TestCase):
    def setUp(self):
        self.c=TestClient(app)
    def nav(self,domain="terrain",**kwargs):
        r=self.c.post("/api/navigate",json={"domain":domain,**kwargs})
        self.assertEqual(r.status_code,200,r.text[:1000])
        return r.json()
    def test_native_replay(self):
        a=self.nav()
        self.assertEqual(a["solver"]["admitted_count"],64)
        self.assertEqual(a["state_id"],self.nav(candidate=1)["state_id"])
        self.assertEqual(self.nav(limit=1)["solver"]["status"],"partial")
        b=self.nav("stellar",observations=[{"variable":"x","value":"-4"}])
        self.assertEqual(b["solver"]["status"],"unique")
        log=b["observation_log"]
        self.assertEqual(b["state_id"],self.nav("stellar",observations=log)["state_id"])
        c=self.nav("stellar",observations=log+[{"variable":"x","value":"5"}])
        self.assertEqual(c["solver"]["status"],"inconsistent")
        self.assertEqual(c["history"][1]["id"],b["state_id"])
        self.assertEqual(self.nav("stellar",observations=log)["state_id"],b["state_id"])
    def test_validation(self):
        self.assertEqual(self.c.post("/api/navigate",json={"domain":"terrain","observations":[{"variable":"x","value":"NaN"}]}).status_code,422)
        self.assertEqual(self.c.post("/api/navigate",json={"domain":"other"}).status_code,422)
        self.assertEqual(self.c.get("/api/missing").status_code,404)
    def test_math(self):
        r=self.c.post("/api/math",json={"group":"rational","parameters":[1,2,1,3]})
        self.assertEqual(r.json()["result"],"5/6")
    def test_sample_and_gates(self):
        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ,{"POSSIBLY_ARTIFACT_UPLOAD":"0","POSSIBLY_CATALOGUE_DIR":td}):
            h=self.c.get("/api/health").json()
            self.assertEqual(h["catalogues"],[])
            self.assertFalse(h["artifact_upload_enabled"])
            self.assertEqual(self.c.post("/api/artifact/analyze",content=b"invalid").status_code,403)
            self.assertEqual(self.c.post("/api/catalogue",json={"key":"gaia-dr3"}).status_code,503)
            r=self.c.get("/api/artifact/sample")
            self.assertEqual(r.status_code,200,r.text[:500])
            j=r.json()
            self.assertAlmostEqual(j["receipt"]["dominant_spectral_peak"]["wavelength_source_px"],16,places=5)
            self.assertEqual(len(j["previews"]),5)
    def test_upload_enabled_by_default(self):
        with patch.dict(os.environ):
            os.environ.pop("POSSIBLY_ARTIFACT_UPLOAD",None)
            self.assertTrue(self.c.get("/api/health").json()["artifact_upload_enabled"])
            image=io.BytesIO()
            Image.new("RGB",(16,16),(50,50,50)).save(image,format="PNG")
            r=self.c.post("/api/artifact/analyze",content=image.getvalue())
            self.assertEqual(r.status_code,200,r.text[:500])
            self.assertEqual(r.json()["receipt"]["width"],16)
            self.assertEqual(self.c.post("/api/artifact/analyze",content=b"invalid").status_code,422)
    def test_custom_solver(self):
        a=self.nav()
        req={"records":[a["frame"],a["space"],a["state"]],"state_id":a["state_id"],"capability":"posterior","config":{"rows":a["solver"]["candidates"]},"limit":64}
        r=self.c.post("/api/solve",json=req)
        self.assertEqual(r.status_code,200,r.text[:500])
        self.assertEqual(r.json()["receipt"]["status"],"unconstrained")

if __name__=="__main__":
    unittest.main()
