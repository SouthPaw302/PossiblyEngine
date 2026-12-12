"""Local immutable catalogue revisions, indexed identities and reproducible snapshots.

Private research storage only. SQLite is the durable source; exported bundles are
derived read-only inputs for the existing catalogue, guide, cinema and Godot paths.
"""
from __future__ import annotations
from contextlib import contextmanager
import math,os,re,sqlite3,tempfile
from pathlib import Path
from .catalogue import KEY,load_layer,validate_layer
from .contract import canonical,parse,hash_bytes,check,exact_keys,sha

SCHEMA="""
CREATE TABLE IF NOT EXISTS revisions(
 digest TEXT PRIMARY KEY, layer_key TEXT NOT NULL, title TEXT NOT NULL,
 row_count INTEGER NOT NULL, data BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS active(
 layer_key TEXT PRIMARY KEY, digest TEXT NOT NULL REFERENCES revisions(digest));
CREATE TABLE IF NOT EXISTS records(
 rid INTEGER PRIMARY KEY, digest TEXT NOT NULL REFERENCES revisions(digest),
 ordinal INTEGER NOT NULL, namespace TEXT NOT NULL, record_id TEXT NOT NULL,
 value_digest TEXT NOT NULL, UNIQUE(digest,ordinal), UNIQUE(digest,record_id));
CREATE INDEX IF NOT EXISTS record_identity ON records(namespace,record_id);
CREATE VIRTUAL TABLE IF NOT EXISTS spatial USING rtree(rid,minx,maxx,miny,maxy,minz,maxz);
CREATE TABLE IF NOT EXISTS holds(hold TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS evidence(digest TEXT PRIMARY KEY, data BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS evidence_links(
 revision TEXT NOT NULL REFERENCES revisions(digest), name TEXT NOT NULL,
 digest TEXT NOT NULL REFERENCES evidence(digest), PRIMARY KEY(revision,name));
"""
VERSION=1
GAIA=re.compile(r"gaia-dr([34])(?:-tile-(?:0[0-9]|1[01])(?:-shell-01)?)?$")
# Raw evidence is intentionally limited to designated, digest-matched astronomy files.
RAW_CAP=80_000_000

def private_dir(path):
    p=Path(path)
    if not p.exists():p.mkdir(mode=0o700,parents=True)
    check(p.is_dir() and not p.is_symlink(),"private directory required")
    return p

def namespace(key):
    m=GAIA.fullmatch(key)
    return "gaia-dr"+m.group(1) if m else "roman-wfi-sources" if re.fullmatch(r"roman-wfi-sources(?:-p[0-9a-f]{12})?",key) else key

def value_digest(layer,row):
    return hash_bytes(canonical({"frame":layer["frame"],"columns":layer["columns"],"values":row["values"]}))

def coordinates(layer,row):
    if not GAIA.fullmatch(layer["key"]):return None
    v=row["values"]
    if not all(layer["columns"].get(k)=="pc" and v.get(k) is not None for k in ("x","y","z")):return None
    xyz=tuple(float(v[k]) for k in ("x","y","z"))
    check(all(math.isfinite(x) for x in xyz),"nonfinite stellar position")
    return xyz

def manifest(directory):
    p=Path(directory)/"manifest.json"
    check(p.is_file() and p.stat().st_size<=2_000_000,"manifest missing or too large")
    m=parse(p.read_bytes());exact_keys(m,{"schema","layers","holds"})
    check(m["schema"]=="possibly.catalogue-manifest.v1" and type(m["layers"]) is list and 0<len(m["layers"])<=4096,"invalid manifest")
    check(type(m["holds"]) is list and all(isinstance(x,str) and len(x)<=4096 for x in m["holds"]),"invalid holds")
    keys=set()
    for e in m["layers"]:
        exact_keys(e,{"key","title","sha256","rows"})
        check(type(e["key"]) is str and KEY.fullmatch(e["key"]) and e["key"] not in keys,"duplicate or invalid layer key")
        sha(e["sha256"]);check(type(e["rows"]) is int and 1<=e["rows"]<=4096,"manifest row cap")
        keys.add(e["key"])
    return m

class ScientificStore:
    def __init__(self,path,*,create=True):
        self.path=Path(path).resolve()
        if not create:check(self.path.is_file(),"scientific database missing")
        private_dir(self.path.parent)
        # Explicitly restrict permissions on the main file before SQLite opens it.
        fd=os.open(self.path,os.O_CREAT|os.O_RDWR,0o600);os.close(fd)
        if os.name=="posix":os.chmod(self.path,0o600)
        self.db=sqlite3.connect(self.path,timeout=30)
        self.db.execute("PRAGMA foreign_keys=ON")
        v=self.db.execute("PRAGMA user_version").fetchone()[0]
        check(v in (0,VERSION),"unknown database version")
        if v==0:
            check(create and not self.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall(),"not an empty scientific database")
            self.db.executescript(SCHEMA)
            self.db.execute("PRAGMA user_version=1")
        self.db.execute("CREATE INDEX IF NOT EXISTS gaia_nested_id ON records(namespace,CAST(record_id AS INTEGER),digest)")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
    def __enter__(self):return self
    def __exit__(self,*args):self.db.close()
    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:yield
        except BaseException:self.db.rollback();raise
        else:self.db.commit()

    def ingest(self,directory,*,activate_new_revision=False):
        directory=Path(directory);m=manifest(directory);added=0;unchanged=0;replaced=0
        with self.transaction():
            for entry in m["layers"]:
                key=entry["key"];d=load_layer(directory,key)
                raw=canonical(d);digest=hash_bytes(raw)
                check(digest==entry["sha256"] and d["title"]==entry["title"],"noncanonical or inconsistent layer")
                old=self.db.execute("SELECT digest FROM active WHERE layer_key=?",(key,)).fetchone()
                if old and old[0]!=digest:
                    check(activate_new_revision,"existing layer changed; explicit revision activation required")
                    replaced+=1
                if self.db.execute("SELECT 1 FROM revisions WHERE digest=?",(digest,)).fetchone():
                    unchanged+=1
                else:
                    self.db.execute("INSERT INTO revisions VALUES(?,?,?,?,?)",(digest,key,d["title"],len(d["rows"]),raw))
                    for ordinal,row in enumerate(d["rows"]):
                        cur=self.db.execute("INSERT INTO records(digest,ordinal,namespace,record_id,value_digest) VALUES(?,?,?,?,?)",
                                            (digest,ordinal,namespace(key),row["id"],value_digest(d,row)))
                        xyz=coordinates(d,row)
                        if xyz is not None:
                            x,y,z=xyz
                            self.db.execute("INSERT INTO spatial VALUES(?,?,?,?,?,?,?)",(cur.lastrowid,x,x,y,y,z,z))
                    added+=1
                self.db.execute("INSERT INTO active VALUES(?,?) ON CONFLICT(layer_key) DO UPDATE SET digest=excluded.digest",(key,digest))
            self.db.executemany("INSERT OR IGNORE INTO holds VALUES(?)",[(h,) for h in m["holds"]])
        return {**self.summary(),"added_revisions":added,"unchanged_revisions":unchanged,"activated_revisions":replaced}

    def attach_astronomy(self,key,directory):
        """Attach exact original bytes and receipt; no arbitrary files are accepted."""
        directory=Path(directory)
        item=self.db.execute("SELECT r.digest,r.data FROM active a JOIN revisions r ON r.digest=a.digest WHERE a.layer_key=?",(key,)).fetchone()
        check(item is not None,"unknown active layer")
        revision,raw_layer=item;d=validate_layer(parse(raw_layer));src=d["source"]
        names=("catalogue.csv","intake.json") if GAIA.fullmatch(key) else (
            ("observations.ecsv","intake.json") if key=="roman-wfi-commissioning" else
            ("sources.parquet","sources-intake.json") if re.fullmatch(r"roman-wfi-sources(?:-p[0-9a-f]{12})?",key) else ())
        check(len(names)==2,"unsupported evidence attachment")
        payloads=[]
        for name,expected in zip(names,(src["content_sha256"],src["artifact_sha256"])):
            p=directory/name
            check(p.is_file() and not p.is_symlink() and p.stat().st_size<=RAW_CAP,"evidence missing or exceeds bound")
            data=p.read_bytes();check(hash_bytes(data)==expected,"evidence digest mismatch")
            payloads.append((name,expected,data))
        receipt=parse(payloads[1][2])
        # Subdivided Gaia parent CSV is derived; retain original child evidence too.
        for child in receipt.get("children",[]):
            n=child["child"];check(type(n) is int and 0<=n<4,"invalid child")
            for name,expected in (("catalogue.csv",child["raw_sha256"]),("intake.json",child["receipt_sha256"])):
                relative=f"child-{n}/{name}";p=directory/relative
                check(p.is_file() and not p.is_symlink() and p.stat().st_size<=RAW_CAP,"child evidence missing")
                data=p.read_bytes();check(hash_bytes(data)==expected,"child evidence digest mismatch")
                payloads.append((relative,expected,data))
        with self.transaction():
            for name,digest,data in payloads:
                self.db.execute("INSERT OR IGNORE INTO evidence VALUES(?,?)",(digest,data))
                self.db.execute("INSERT OR IGNORE INTO evidence_links VALUES(?,?,?)",(revision,name,digest))
                check(self.db.execute("SELECT digest FROM evidence_links WHERE revision=? AND name=?",(revision,name)).fetchone()[0]==digest,"evidence link conflict")
        return {"key":key,"files":len(payloads),"revision":revision}

    def current_manifest(self):
        layers=[dict(key=k,title=t,sha256=d,rows=n) for k,t,d,n in self.db.execute(
            "SELECT r.layer_key,r.title,r.digest,r.row_count FROM active a JOIN revisions r ON r.digest=a.digest ORDER BY r.layer_key")]
        return dict(schema="possibly.catalogue-manifest.v1",layers=layers,holds=[x[0] for x in self.db.execute("SELECT hold FROM holds ORDER BY hold")])

    def summary(self):
        m=self.current_manifest()
        unique,variants=self.db.execute("""SELECT COUNT(*),COALESCE(SUM(variants>1),0) FROM (
            SELECT namespace,record_id,COUNT(DISTINCT value_digest) AS variants FROM records r JOIN active a ON a.digest=r.digest GROUP BY namespace,record_id)""").fetchone()
        total=sum(e["rows"] for e in m["layers"])
        return dict(layers=len(m["layers"]),rows=total,unique_namespaced_ids=unique,
                    repeated_ids=total-unique,conflicting_value_ids=variants,
                    revisions=self.db.execute("SELECT COUNT(*) FROM revisions").fetchone()[0],
                    evidence_objects=self.db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0],
                    manifest_sha256=hash_bytes(canonical(m)))

    def audit(self):
        check(self.db.execute("PRAGMA integrity_check").fetchone()[0]=="ok","SQLite integrity failure")
        check(not self.db.execute("PRAGMA foreign_key_check").fetchall(),"foreign key mismatch")
        count=0
        for digest,key,title,n,raw in self.db.execute("SELECT digest,layer_key,title,row_count,data FROM revisions"):
            check(hash_bytes(raw)==digest,"revision digest mismatch")
            d=validate_layer(parse(raw))
            check(d["key"]==key and d["title"]==title and len(d["rows"])==n,"revision metadata mismatch")
            rows=self.db.execute("SELECT rid,ordinal,namespace,record_id,value_digest FROM records WHERE digest=? ORDER BY ordinal",(digest,)).fetchall()
            check(len(rows)==n,"record index count")
            for i,(rid,ordinal,ns,record_id,vd) in enumerate(rows):
                row=d["rows"][i]
                check((ordinal,ns,record_id,vd)==(i,namespace(key),row["id"],value_digest(d,row)),"record index mismatch")
                xyz=coordinates(d,row)
                box=self.db.execute("SELECT minx,maxx,miny,maxy,minz,maxz FROM spatial WHERE rid=?",(rid,)).fetchone()
                if xyz is None:check(box is None,"unexpected spatial row")
                else:
                    check(box is not None and all(box[j*2]<=v<=box[j*2+1] and abs(box[j*2]-v)<=max(1e-5,abs(v)*1e-6) and abs(box[j*2+1]-v)<=max(1e-5,abs(v)*1e-6) for j,v in enumerate(xyz)),"spatial index mismatch")
                count+=1
        check(not self.db.execute("SELECT s.rid FROM spatial s LEFT JOIN records r ON r.rid=s.rid WHERE r.rid IS NULL").fetchone(),"orphan spatial index")
        for digest,raw in self.db.execute("SELECT digest,data FROM evidence"):check(hash_bytes(raw)==digest,"raw evidence digest mismatch")
        return {**self.summary(),"audited_revision_rows":count,"status":"PASS_SCIENTIFIC_STORE"}

    def snapshot(self,root):
        root=private_dir(root)
        self.db.execute("BEGIN")
        try:
            m=self.current_manifest();check(m["layers"],"empty scientific store")
            raw=canonical(m);target=root/hash_bytes(raw)
            if not target.exists():
                with tempfile.TemporaryDirectory(dir=root,prefix=".snapshot-") as tmp:
                    stage=Path(tmp)/"bundle";stage.mkdir(mode=0o700)
                    for e in m["layers"]:
                        data=self.db.execute("SELECT data FROM revisions WHERE digest=?",(e["sha256"],)).fetchone()[0]
                        check(hash_bytes(data)==e["sha256"],"snapshot revision digest mismatch")
                        (stage/(e["key"]+".json")).write_bytes(data)
                    (stage/"manifest.json").write_bytes(raw)
                    stage.rename(target)
            check((target/"manifest.json").read_bytes()==raw,"snapshot manifest mismatch")
            for e in m["layers"]:load_layer(target,e["key"])
            return target
        finally:self.db.rollback()

    def backup(self,destination):
        destination=Path(destination).resolve()
        check(not destination.exists(),"backup destination exists")
        private_dir(destination.parent)
        fd,temp=tempfile.mkstemp(dir=destination.parent,prefix=".science-backup-");os.close(fd)
        try:
            with sqlite3.connect(temp) as other:
                self.db.backup(other)
            with ScientificStore(temp,create=False) as restored:restored.audit()
            # No overwrite even if another process created the destination.
            os.link(temp,destination)
        finally:
            for suffix in ("","-wal","-shm"):
                Path(temp+suffix).unlink(missing_ok=True)
        return destination
