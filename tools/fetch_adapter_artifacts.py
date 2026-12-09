"""Retrieve only previously verified CI artifacts, no new provider requests."""
import hashlib,io,json,os,sys,urllib.request,urllib.error,urllib.parse,zipfile
from pathlib import Path
from possibly.contract import check
ROOT=Path(__file__).resolve().parents[1]
MANIFEST=json.loads((ROOT/"adapters/artifacts.json").read_text())
MAX_ZIP=8_000_000
MAX_EXPANDED=32_000_000
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def fetch(rec,out,token):
    base="https://api.github.com/repos/"+MANIFEST["repository"]+"/actions/artifacts/"+str(rec["id"])
    headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
    opener=urllib.request.build_opener(NoRedirect())
    with opener.open(urllib.request.Request(base,headers=headers),timeout=30) as f:
        meta=json.loads(f.read(200000))
    check(meta["id"]==rec["id"] and meta["workflow_run"]["id"]==rec["run"] and not meta["expired"],"artifact identity/access mismatch")
    check(meta["digest"]=="sha256:"+rec["sha256"] and meta["size_in_bytes"]<=MAX_ZIP,"artifact metadata digest/size mismatch")
    try:
        with opener.open(urllib.request.Request(base+"/zip",headers=headers),timeout=30) as f: raw=f.read(MAX_ZIP+1)
    except urllib.error.HTTPError as e:
        check(e.code in (301,302,303,307,308),"artifact download unavailable")
        url=e.headers["Location"]
        check(urllib.parse.urlsplit(url).scheme=="https","non-HTTPS artifact redirect")
        # Never forward GitHub token to signed artifact host.
        with urllib.request.urlopen(url,timeout=60) as f:raw=f.read(MAX_ZIP+1)
    check(len(raw)<=MAX_ZIP and hashlib.sha256(raw).hexdigest()==rec["sha256"],"artifact ZIP hash mismatch")
    target=out/rec["key"];target.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        check(sum(i.file_size for i in z.infolist())<=MAX_EXPANDED,"expanded size limit")
        names=set()
        for i in z.infolist():
            if i.is_dir():continue
            name=Path(i.filename)
            check(not name.is_absolute() and ".." not in name.parts and "\\" not in i.filename and i.filename not in names,"unsafe ZIP path")
            check((i.external_attr>>16)&0o170000!=0o120000,"ZIP symlink")
            names.add(i.filename)
            dest=target/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(i))
    (out/(rec["key"]+"-receipt.json")).write_text(json.dumps({"created_at":meta["created_at"],"id":rec["id"],"sha256":rec["sha256"]}))
    print("VERIFIED_ARTIFACT",rec["key"],rec["id"],len(raw),rec["sha256"],flush=True)
if __name__=="__main__":
    out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
    token=os.environ["GITHUB_TOKEN"]
    try:
        for rec in MANIFEST["artifacts"]:fetch(rec,out,token)
    except urllib.error.URLError as exc:
        # Signed URLs and authorization headers must not be printed.
        raise SystemExit("Artifact access failed: "+type(exc).__name__) from None
