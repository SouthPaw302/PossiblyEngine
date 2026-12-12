"""Explicit owner-authorized Drive checkpoint transport, no credential or raw data logs.

Requires a dedicated OAuth authorized-user configuration with access to the private
destination folder. No public Actions artifact and no network-mounted SQLite.
"""
import argparse,hashlib,json,os,re,tempfile
from pathlib import Path
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
from possibly.scientific_store import ScientificStore
from possibly.contract import check

API="https://www.googleapis.com/drive/v3"
UPLOAD="https://www.googleapis.com/upload/drive/v3/files"
TOKEN="https://oauth2.googleapis.com/token"
CHUNK=8*1024*1024
CAP=2*1024**3
FIELDS="id,name,mimeType,parents,size,sha256Checksum,ownedByMe,shared,trashed,driveId,permissions(type,role),capabilities(canAddChildren)"
ID=re.compile(r"[A-Za-z0-9_-]{10,200}\Z")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def sha_file(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(CHUNK),b""):h.update(b)
    return h.hexdigest()

def private(meta):
    p=meta.get("permissions",[])
    return (meta.get("ownedByMe") is True and meta.get("shared") is False
            and meta.get("trashed") is False and not meta.get("driveId")
            and len(p)==1 and p[0].get("type")=="user" and p[0].get("role")=="owner")

def file_identity(meta,folder,name,digest,size):
    check(private(meta),"Drive backup is not owner-only")
    check(meta.get("parents")==[folder] and meta.get("name")==name
          and meta.get("mimeType")=="application/octet-stream"
          and meta.get("sha256Checksum")==digest and int(meta.get("size",-1))==size,"Drive backup identity mismatch")

class Drive:
    def __init__(self,folder,oauth):
        check(ID.fullmatch(folder),"invalid destination folder ID")
        self.folder=folder;self.opener=build_opener(NoRedirect())
        check(all(isinstance(oauth.get(k),str) and oauth[k] for k in ("client_id","client_secret","refresh_token")),"missing authorized OAuth configuration")
        body=urlencode({**{k:oauth[k] for k in ("client_id","client_secret","refresh_token")},"grant_type":"refresh_token"}).encode()
        with self.opener.open(Request(TOKEN,data=body),timeout=30) as response:
            self.token=json.loads(response.read(65536))["access_token"]
        check(isinstance(self.token,str) and self.token,"token unavailable")
        meta=self.metadata(folder)
        check(private(meta) and meta.get("mimeType")=="application/vnd.google-apps.folder" and meta.get("capabilities",{}).get("canAddChildren") is True,"destination must be an owner-only writable My Drive folder")
    def request(self,url,method="GET",data=None,headers=None):
        p=urlsplit(url)
        check(p.scheme=="https" and p.netloc=="www.googleapis.com","unexpected Drive transport host")
        return self.opener.open(Request(url,data=data,method=method,headers={"Authorization":"Bearer "+self.token,**(headers or {})}),timeout=90)
    def metadata(self,id):
        check(ID.fullmatch(id),"invalid Drive file ID")
        with self.request(API+"/files/"+id+"?"+urlencode({"fields":FIELDS})) as r:
            return json.loads(r.read(65536))
    def find(self,name):
        q=f"'{self.folder}' in parents and name = '{name}' and trashed = false"
        with self.request(API+"/files?"+urlencode({"q":q,"fields":"nextPageToken,incompleteSearch,files(id)","pageSize":10})) as r:
            d=json.loads(r.read(65536))
        check(not d.get("nextPageToken") and not d.get("incompleteSearch") and len(d["files"])<=1,"ambiguous Drive checkpoint")
        return d["files"][0]["id"] if d["files"] else None
    def upload(self,path):
        path=Path(path);size=path.stat().st_size
        check(0<size<=CAP,"backup size outside bound")
        with ScientificStore(path,create=False) as s:proof=s.audit()
        digest=sha_file(path);name="science-"+digest+".sqlite"
        found=self.find(name)
        if not found:
            data=json.dumps(dict(name=name,parents=[self.folder],mimeType="application/octet-stream")).encode()
            with self.request(UPLOAD+"?"+urlencode({"uploadType":"resumable","fields":"id"}),"POST",data,
                              {"Content-Type":"application/json; charset=UTF-8","X-Upload-Content-Type":"application/octet-stream","X-Upload-Content-Length":str(size)}) as r:
                session=r.headers["Location"]
            # Session URL is a sensitive capability. Never log it.
            with path.open("rb") as f:
                start=0
                while start<size:
                    chunk=f.read(min(CHUNK,size-start));end=start+len(chunk)-1
                    check(chunk,"truncated local checkpoint")
                    try:
                        with self.request(session,"PUT",chunk,{"Content-Type":"application/octet-stream","Content-Range":f"bytes {start}-{end}/{size}"}) as r:
                            check(end==size-1,"premature upload completion")
                            found=json.loads(r.read(65536))["id"]
                    except HTTPError as exc:
                        if exc.code!=308:raise
                        check(end<size-1 and exc.headers.get("Range")==f"bytes=0-{end}","Drive upload offset mismatch")
                    start=end+1
            check(found is not None,"Drive did not complete upload")
        check(sha_file(path)==digest,"local checkpoint changed during upload")
        file_identity(self.metadata(found),self.folder,name,digest,size)
        return {"status":"PASS_DRIVE_CHECKPOINT","file_id":found,"sha256":digest,"bytes":size,"manifest_sha256":proof["manifest_sha256"],"layers":proof["layers"],"rows":proof["rows"]}
    def restore(self,id,destination):
        destination=Path(destination).resolve()
        check(not destination.exists(),"restore destination exists")
        meta=self.metadata(id);digest=meta.get("sha256Checksum","");size=int(meta.get("size",-1))
        check(re.fullmatch(r"[0-9a-f]{64}",digest) and 0<size<=CAP,"invalid backup metadata")
        file_identity(meta,self.folder,"science-"+digest+".sqlite",digest,size)
        destination.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(dir=destination.parent,prefix=".drive-restore-")
        try:
            h=hashlib.sha256();count=0
            with os.fdopen(fd,"wb") as f,self.request(API+"/files/"+id+"?alt=media") as r:
                while (b:=r.read(CHUNK)):
                    count+=len(b);check(count<=size,"oversized checkpoint")
                    f.write(b);h.update(b)
                f.flush();os.fsync(f.fileno())
            check(count==size and h.hexdigest()==digest,"restored bytes mismatch")
            with ScientificStore(tmp,create=False) as s:proof=s.audit()
            # Opening SQLite for audit may modify journal mode, not science identity.
            os.link(tmp,destination)
            return {"status":"PASS_DRIVE_RESTORE","sha256":digest,"manifest_sha256":proof["manifest_sha256"],"layers":proof["layers"],"rows":proof["rows"]}
        finally:
            for suffix in ("","-wal","-shm"):Path(tmp+suffix).unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--acknowledge-private-research",action="store_true",required=True)
    sub=p.add_subparsers(dest="command",required=True)
    u=sub.add_parser("upload");u.add_argument("backup",type=Path);u.add_argument("--verify-restore",type=Path)
    r=sub.add_parser("restore");r.add_argument("file_id");r.add_argument("destination",type=Path)
    a=p.parse_args()
    try:
        drive=Drive(os.environ["POSSIBLY_DRIVE_FOLDER_ID"],json.loads(os.environ["POSSIBLY_DRIVE_OAUTH"]))
        if a.command=="upload":
            result=drive.upload(a.backup)
            if a.verify_restore:
                restored=drive.restore(result["file_id"],a.verify_restore)
                check(all(restored[k]==result[k] for k in ("manifest_sha256","layers","rows","sha256")),"restored science mismatch")
                result["restore_verified"]=True
        else:result=drive.restore(a.file_id,a.destination)
        print(json.dumps(result,sort_keys=True))
    except (OSError,ValueError,KeyError,TypeError) as exc:
        # No tokens, URLs, secret folder IDs, HTTP response bodies, or raw data in logs.
        raise SystemExit("Private Drive checkpoint failed: "+type(exc).__name__) from None

if __name__=="__main__":main()
