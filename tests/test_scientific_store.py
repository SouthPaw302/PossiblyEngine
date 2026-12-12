import json,tempfile,unittest
from pathlib import Path
from possibly.catalogue import write_layer,load_layer
from possibly.contract import canonical,hash_bytes,ContractError
from possibly.scientific_store import ScientificStore
from tools.astronomy_intake import GAIA_COLS,gaia_rows,layer
from possibly.stellar_stream import neighborhood
HEADER=b"source_id,ref_epoch,ra,dec,parallax,parallax_error,pmra,pmdec,phot_g_mean_mag\n"
def fixture(root,key="gaia-dr3-tile-00",mag=8):
    root.mkdir(parents=True,exist_ok=True)
    raw=HEADER+f"123,2016,0,0,25,0.5,,,{mag}\n".encode()
    receipt=canonical(dict(raw_sha256=hash_bytes(raw)))
    src=dict(locator="test:fixture",revision="test",content_sha256=hash_bytes(raw),artifact_sha256=hash_bytes(receipt),retrieved_utc="2026-12-11T00:00:00.000000Z",license="CC-BY-NC-3.0-IGO",terms="noncommercial synthetic fixture",attribution="test")
    d=layer(key,"Fixture","ICRS",GAIA_COLS,src,"Synthetic fixture only",gaia_rows(raw,1,"DR3"))
    e=write_layer(root,d)
    (root/"manifest.json").write_bytes(canonical(dict(schema="possibly.catalogue-manifest.v1",layers=[e],holds=["local only"])))
    (root/"catalogue.csv").write_bytes(raw);(root/"intake.json").write_bytes(receipt)
    return d
class TestScientificStore(unittest.TestCase):
    def test_persistent_revisions_backup_and_stream(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a=fixture(p/"a");b=fixture(p/"b","gaia-dr3");c=fixture(p/"c","gaia-dr4");d=fixture(p/"d","gaia-dr3",9)
            db=p/"science.sqlite"
            with ScientificStore(db) as s:
                self.assertEqual(s.ingest(p/"a")["added_revisions"],1)
                self.assertEqual(s.ingest(p/"a")["unchanged_revisions"],1)
                s.attach_astronomy(a["key"],p/"a")
                self.assertEqual(s.ingest(p/"b")["repeated_ids"],1)
                self.assertEqual(s.ingest(p/"c")["unique_namespaced_ids"],2)
                with self.assertRaises(ContractError):s.ingest(p/"d")
                self.assertEqual(s.summary()["revisions"],3)
                self.assertEqual(s.ingest(p/"d",activate_new_revision=True)["conflicting_value_ids"],1)
                self.assertEqual(s.summary()["revisions"],4)
                before=s.audit()
                snap=s.snapshot(p/"views")
                self.assertEqual(load_layer(snap,a["key"]),a)
                self.assertEqual(neighborhood(snap,"DR3",[40,0,0],5)["loaded_rows"],1)
                s.backup(p/"backup.sqlite")
            with ScientificStore(db,create=False) as s:self.assertEqual(s.audit(),before)
            with ScientificStore(p/"backup.sqlite",create=False) as s:
                self.assertEqual(s.audit(),before)
                self.assertEqual(s.snapshot(p/"views2").name,snap.name)
    def test_corruption_fails_closed(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a=fixture(p/"a")
            with ScientificStore(p/"science.sqlite") as s:
                s.ingest(p/"a")
                (p/"a"/"catalogue.csv").write_bytes(b"bad")
                with self.assertRaises(ContractError):s.attach_astronomy(a["key"],p/"a")
                self.assertEqual(s.summary()["evidence_objects"],0)
                s.db.execute("UPDATE records SET value_digest='bad'");s.db.commit()
                with self.assertRaises(ContractError):s.audit()
    def test_atomic_manifest_failure(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);fixture(p/"a")
            m=json.loads((p/"a"/"manifest.json").read_text());e=dict(m["layers"][0]);e["key"]="missing"
            m["layers"].append(e);(p/"a"/"manifest.json").write_bytes(canonical(m))
            with ScientificStore(p/"science.sqlite") as s:
                with self.assertRaises(ContractError):s.ingest(p/"a")
                self.assertEqual(s.summary()["revisions"],0)
