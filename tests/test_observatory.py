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

    def test_catalogue_guide_and_stable_camera(self):
        from pathlib import Path
        import tempfile,json
        from possibly.catalogue import write_layer
        layer={"schema":"possibly.catalogue.v1","key":"guide-fixture","title":"Test catalogue","frame":"synthetic Cartesian","columns":{"x":"pc","y":"pc","z":"pc","distance":"pc"},"origin":"synthetic","evidence_class":"derived","source":{"locator":"test:fixture","revision":"1","content_sha256":"a"*64,"artifact_sha256":"b"*64,"retrieved_utc":"2026-12-01T00:00:00.000000Z","license":"owner-authored-research","terms":"test only","attribution":"test fixture"},"limitations":"Synthetic test only","rows":[{"id":"r"+str(i),"label":"Object "+str(i),"values":{"x":str(i),"y":"0","z":"0","distance":str(i)},"note":"fixture"} for i in range(600)]}
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            entry=write_layer(path,layer)
            (path/"manifest.json").write_text(json.dumps({"schema":"possibly.catalogue-manifest.v1","layers":[entry],"holds":[]}))
            with patch.dict(os.environ,{"POSSIBLY_CATALOGUE_DIR":tmp,"POSSIBLY_GUIDE_URL":"https://example.invalid","POSSIBLY_GUIDE_GITHUB_TOKEN":"test","POSSIBLY_CATALOGUE_LOCAL_MODEL":"1"}):
                with patch("possibly.guide.urlopen",side_effect=AssertionError("external access prohibited")):
                    q=self.c.post("/api/game/atlas/guide",json={"key":"guide-fixture","candidate":599,"question":"How far is it?"})
                self.assertEqual(q.status_code,200,q.text[:500])
                r=q.json()
                self.assertEqual(r["mode"],"catalogue-field-guide")
                self.assertEqual(r["record_id"],"r599")
                self.assertEqual(r["facts"]["distance"],"599")
                self.assertIn("Synthetic test only",r["answer"])
                self.assertEqual(self.c.post("/api/game/atlas/guide",json={"key":"guide-fixture","candidate":600,"question":"distance"}).status_code,422)
            a=atlas_geometry(layer,0); b=atlas_geometry(layer,599)
            self.assertEqual(a["points"][0]["xyz"],b["points"][0]["xyz"])
            self.assertTrue(any(x["id"]=="r599" and x["selected"] for x in b["points"]))

    def test_artistic_soundscapes(self):
        import hashlib,io,wave
        digests=set()
        for profile in ("stellar","terrestrial","molecular","laboratory"):
            r=self.c.get("/api/game/ambience/"+profile)
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.headers["X-Audio-Origin"],"artistic-synthesis-not-observation")
            self.assertEqual(len(r.content),384044)
            with wave.open(io.BytesIO(r.content)) as w:
                self.assertEqual((w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes()),(1,2,24000,192000))
            digests.add(hashlib.sha256(r.content).hexdigest())
        self.assertEqual(len(digests),4)
        self.assertEqual(self.c.get("/api/game/ambience/unknown").status_code,404)

    def test_dem_surface_and_restricted_mesh(self):
        from possibly.terrain_surface import terrain_surface
        from possibly.mesh_bridge import catalogue_allowed
        rows=[{"id":str(y*41+x),"note":f"Raster row {y} col {x}; EGM96","values":{"lon":str(x),"lat":str(y),"height":str(x+y)}} for y in range(41) for x in range(41)]
        layer={"key":"srtm","rows":rows,"frame":"EPSG:4326 / EGM96","source":{"content_sha256":"a"*64,"license":"SRTM-product-terms"},"origin":"empirical"}
        s=terrain_surface(layer,42)
        self.assertEqual(len(s["vertices"]),1681)
        self.assertEqual(s["selected_vertex"],42)
        self.assertEqual(s["height_max_m"],80)
        for actual,expected in zip(s["vertices"][42],[-15.2,-15.2,-3.8]):self.assertAlmostEqual(actual,expected)
        with patch.dict(os.environ,{"POSSIBLY_MESH_URL":"https://example.invalid","POSSIBLY_MESH_TOKEN":"test","POSSIBLY_MESH_CATALOGUE_CC0":"1"}):
            self.assertFalse(catalogue_allowed(layer))
            layer["source"]["license"]="CC0-1.0"
            self.assertTrue(catalogue_allowed(layer))

    def test_dem_repeated_source_pixel(self):
        from possibly.terrain_surface import terrain_surface
        rows=[{"note":f"Raster row {y} col {x//2}; EGM96","values":{"lon":str(x),"lat":str(y),"height":str(y+x//2)}} for y in range(41) for x in range(41)]
        layer={"key":"srtm","rows":rows,"frame":"EGM96","source":{"content_sha256":"a"*64}}
        s=terrain_surface(layer,42)
        self.assertEqual(s["source_pixels"],41*21)
        self.assertEqual(len(s["triangles"]),9600)
        self.assertEqual(s["vertices"][42][2],s["vertices"][41][2])
        rows[0]["values"]["height"]=None
        rows[1]["values"]["height"]=None
        s=terrain_surface(layer,42)
        self.assertEqual(s["missing_samples"],2)
        self.assertNotIn(0,s["triangles"])
