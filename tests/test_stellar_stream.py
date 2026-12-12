import json,tempfile,unittest
from pathlib import Path
from tools.provision_gaia_tiles import tile_query,verify_partition,WIDTH
from tools.astronomy_intake import gaia_rows,GAIA_COLS,layer
from possibly.catalogue import write_layer
from possibly.stellar_stream import neighborhood
from possibly.game_labs import atlas_geometry
HEADER=b"source_id,ref_epoch,ra,dec,parallax,parallax_error,pmra,pmdec,phot_g_mean_mag\n"
class TestStellarStream(unittest.TestCase):
    def test_partitions(self):
        self.assertIn(str(WIDTH),tile_query("DR4",1,2048))
        with self.assertRaises(ValueError):tile_query("DR3",12,2048)
        with self.assertRaises(ValueError):verify_partition({"rows":[{"id":str(WIDTH)}]},0,4096)
    def test_stream(self):
        src=dict(locator="test:fixture",revision="test",content_sha256="a"*64,artifact_sha256="b"*64,retrieved_utc="2026-12-11T00:00:00.000000Z",license="CC-BY-NC-3.0-IGO",terms="noncommercial fixture",attribution="test")
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp);entries=[]
            for i,ra in [(0,0),(1,90)]:
                rows=gaia_rows(HEADER+f"{i*WIDTH+123},2016,{ra},0,10,0.5,,,8\n".encode(),1,"DR3",5)
                d=layer(f"gaia-dr3-tile-{i:02}","Fixture","ICRS",GAIA_COLS,src,"Fixture only",rows)
                entries.append(write_layer(path,d))
                a=atlas_geometry(d,0)
                self.assertAlmostEqual(a["points"][0]["xyz"][i],7)
            (path/"manifest.json").write_text(json.dumps(dict(schema="possibly.catalogue-manifest.v1",layers=entries,holds=[])))
            a=neighborhood(path,"DR3",[100,0,0],20)
            b=neighborhood(path,"DR3",[0,100,0],20)
            self.assertEqual(a["loaded_rows"],2);self.assertEqual(a["displayed"],1)
            self.assertNotEqual(a["nearest"]["id"],b["nearest"]["id"])
            self.assertAlmostEqual(a["nearest"]["xyz"][0],7)
            self.assertEqual(neighborhood(path,"DR3",[0,0,0],1)["displayed"],0)

    def test_child_bounds_and_quota(self):
        from tools.provision_gaia_tiles import bounds,child_plan
        for tile in range(12):
            parts=[bounds(tile,c) for c in range(4)]
            self.assertEqual(parts[0][0],tile*WIDTH)
            self.assertEqual(parts[-1][1],(tile+1)*WIDTH)
            self.assertTrue(all(a[1]==b[0] for a,b in zip(parts,parts[1:])))
            self.assertNotIn("ORDER BY",tile_query("DR4",tile,512,0))
        self.assertEqual(child_plan(2048),[(i,512) for i in range(4)])
        self.assertEqual(sum(q for _,q in child_plan(7)),7)
    def test_child_merge_replay(self):
        from tools.provision_gaia_tiles import bounds,combine_children,acquire_children,replay_parent
        from tools.astronomy_intake import digest
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for child in range(4):
                d=p/f"child-{child}";d.mkdir()
                lo,_=bounds(3,child)
                # Reverse order simulates an unsorted archive response.
                raw=HEADER+f"{lo+2},2016,0,0,10,0.5,,,8\n{lo+1},2016,0,0,10,0.5,,,8\n".encode()
                (d/"catalogue.csv").write_bytes(raw)
                r=dict(query=tile_query("DR3",3,2,child),release="DR3",raw_sha256=digest(raw),rows=2,
                       endpoint="https://gea.esac.esa.int/tap-server/tap/sync",transport="async",retrieved_utc="2026-12-11T00:00:00.000000Z")
                (d/"intake.json").write_text(json.dumps(r))
            with patch("tools.provision_gaia_tiles.get_gaia",side_effect=AssertionError("verified child must not refetch")):
                acquire_children(p,"DR3",3,8)
            d=replay_parent(p,"DR3",3,8)
            ids=[int(x["id"]) for x in d["rows"]]
            self.assertEqual(ids,sorted(set(ids)))
            self.assertEqual(len(ids),8)
            (p/"child-2"/"catalogue.csv").write_bytes(b"tampered")
            with self.assertRaises(ValueError):replay_parent(p,"DR3",3,8)
