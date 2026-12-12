"""Bounded IVOA TAP/UWS async client for configured Gaia archives."""
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from urllib.error import HTTPError

CAP=4_000_000
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None

def same_job(url,base):
    a,b=urllib.parse.urlsplit(url),urllib.parse.urlsplit(base)
    if a.scheme!="https" or a.netloc!=b.netloc or not a.path.startswith(b.path.rstrip("/")+"/") or a.username or a.password:
        raise ValueError("unexpected UWS job URL")
    return url.rstrip("/")

def async_csv(sync,query,*,deadline_seconds=180,opener=None,clock=time.monotonic,sleep=time.sleep):
    opener=opener or urllib.request.build_opener(NoRedirect())
    base=sync.removesuffix("/sync")+"/async"
    deadline=clock()+deadline_seconds
    job=None
    def request(url,form=None,cap=CAP):
        if clock()>=deadline:raise TimeoutError("UWS deadline")
        data=urllib.parse.urlencode(form).encode() if form is not None else None
        req=urllib.request.Request(url,data=data,headers={"User-Agent":"PossiblyEngine bounded TAP research"})
        with opener.open(req,timeout=max(1,min(30,deadline-clock()))) as res:
            raw=res.read(cap+1)
            if len(raw)>cap:raise ValueError("UWS response cap")
            return raw
    def post_redirect(url,form):
        try:request(url,form,cap=65536)
        except HTTPError as e:
            if e.code not in (302,303):raise
            loc=e.headers.get("Location")
            if not loc:raise ValueError("UWS missing redirect")
            return urllib.parse.urljoin(url,loc)
        return None
    try:
        loc=post_redirect(base,dict(REQUEST="doQuery",LANG="ADQL",FORMAT="csv",QUERY=query))
        if not loc:raise ValueError("UWS missing job redirect")
        job=same_job(loc,base)
        post_redirect(job+"/phase",{"PHASE":"RUN"})
        while clock()<deadline:
            phase=request(job+"/phase",cap=1024).decode().strip().upper()
            if phase=="COMPLETED":
                root=ET.fromstring(request(job+"/results",cap=65536))
                urls=[el.attrib.get("{http://www.w3.org/1999/xlink}href") for el in root.iter() if el.tag.split("}")[-1]=="result"]
                urls=[u for u in urls if u]
                url=urllib.parse.urljoin(job+"/",urls[0]) if len(urls)==1 else job+"/results/result"
                return request(same_job(url,job))
            if phase in ("ERROR","ABORTED","UNKNOWN","HELD","SUSPENDED"):
                raise ValueError("UWS terminal phase "+phase)
            if phase not in ("PENDING","QUEUED","EXECUTING"):raise ValueError("unknown UWS phase "+phase)
            sleep(min(5,max(0,deadline-clock())))
        raise TimeoutError("UWS deadline")
    finally:
        if job:
            try:
                req=urllib.request.Request(job,data=b"ACTION=DELETE",headers={"User-Agent":"PossiblyEngine bounded TAP research"})
                with opener.open(req,timeout=5):pass
            except (OSError,ValueError):pass
