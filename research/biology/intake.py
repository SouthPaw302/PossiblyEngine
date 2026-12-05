"""Step 21: bounded fossil and modern occurrence ingestion, no private or raw location export."""
import argparse,collections,datetime,hashlib,json,math,resource,time,urllib.request,urllib.parse,urllib.error
from pathlib import Path
HERE=Path(__file__).parent
CFG=json.loads((HERE/"sources.json").read_text())
def require(c,m):
    if not c:raise ValueError(m)
def dump(p,d):Path(p).write_text(json.dumps(d,indent=2,sort_keys=True,allow_nan=False)+"\n")
def fetch(url):
    t=time.perf_counter()
    for attempt in range(3):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"PossiblyEngine/1.0 bounded research (https://github.com/SouthPaw302/PossiblyEngine)","Accept":"application/json"})
            with urllib.request.urlopen(req,timeout=60) as r:
                raw=r.read(8_000_001);require(0<len(raw)<=8_000_000,"response cap")
                receipt={"url":url,"final_url":r.geturl(),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"retrieved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"content_type":r.headers.get("Content-Type"),"download_ms":(time.perf_counter()-t)*1000}
            d=json.loads(raw);time.sleep(.35);return d,receipt
        except urllib.error.HTTPError as e:
            if e.code not in (429,500,502,503,504) or attempt==2:raise
        except (TimeoutError,urllib.error.URLError):
            if attempt==2:raise
        time.sleep(2**(attempt+1))
def pick(d,*ks):
    return next((d[k] for k in ks if k in d and d[k] not in (None,"")),None)
def number(x):
    if x in (None,""):return None
    try:v=float(x)
    except (ValueError,TypeError):return None
    return v if math.isfinite(v) else None
def license_class(v):
    s=str(v or "").lower().strip().rstrip("/")
    aliases={"cc0_1_0":"CC0-1.0","cc0":"CC0-1.0","creative commons cc0":"CC0-1.0","cc_by_4_0":"CC-BY-4.0","cc-by-4.0":"CC-BY-4.0","cc by 4.0":"CC-BY-4.0","cc_by_nc_4_0":"CC-BY-NC-4.0","cc-by-nc-4.0":"CC-BY-NC-4.0","cc by-nc 4.0":"CC-BY-NC-4.0"}
    if s in aliases:return aliases[s]
    u=urllib.parse.urlparse(s)
    if u.scheme not in ("http","https") or u.netloc!="creativecommons.org" or u.query or u.fragment:return "UNKNOWN"
    path=u.path.removesuffix("/legalcode").removesuffix("/deed.en").rstrip("/")
    return {"/publicdomain/zero/1.0":"CC0-1.0","/licenses/by/4.0":"CC-BY-4.0","/licenses/by-nc/4.0":"CC-BY-NC-4.0"}.get(path,"UNKNOWN")
def verbatim_license(v):
    # Only the core occurrence, never multimedia extension licenses.
    core=v.get("core") or {}
    if not isinstance(core,dict):return None
    terms=("http://purl.org/dc/terms/license","https://purl.org/dc/terms/license","dcterms:license","dc:license","license")
    values=[core[k] for k in terms if k in core and core[k]]
    if not values or len({license_class(x) for x in values})!=1:return None
    return values[0]
def license_decision(record,dataset,raw=None):
    if record not in ("CC0-1.0","CC-BY-4.0") or dataset not in ("CC0-1.0","CC-BY-4.0","CC-BY-NC-4.0"):return None
    if record==dataset:return "matching_dataset"
    # GBIF explicitly supports mixed-license datasets. Require an independently
    # retrieved original occurrence license for mismatches, no inferred override.
    if license_class(raw)==record and (record,dataset) in {("CC0-1.0","CC-BY-4.0"),("CC0-1.0","CC-BY-NC-4.0"),("CC-BY-4.0","CC-BY-NC-4.0")}:return "verified_verbatim_record"
    return None
def license_guards():
    fixtures=[("CC0-1.0","CC-BY-NC-4.0","https://creativecommons.org/publicdomain/zero/1.0/","verified_verbatim_record"),("CC-BY-4.0","CC-BY-NC-4.0","https://creativecommons.org/licenses/by/4.0/","verified_verbatim_record"),("CC-BY-4.0","CC-BY-NC-4.0",None,None),("CC0-1.0","CC-BY-NC-4.0","https://creativecommons.org/licenses/by-nc/4.0/",None),("CC-BY-NC-4.0","CC-BY-NC-4.0",None,None),("CC-BY-4.0","UNKNOWN",None,None),("CC-BY-4.0","CC-BY-4.0",None,"matching_dataset"),("CC0-1.0","CC-BY-4.0","https://evil.example/creativecommons.org/publicdomain/zero/1.0",None)]
    for a,b,c,d in fixtures:require(license_decision(a,b,c)==d,"license guard failure")
    require(verbatim_license({"core":{},"extensions":{"license":"CC0"}}) is None,"media license leaked")
    return len(fixtures)+1
def cells(lon,lat):
    x,y=number(lon),number(lat)
    if x is None or y is None:return None
    require(-180<=x<=180 and -90<=y<=90,"invalid coordinate")
    # Coarse present-day 1-degree index; no precise coordinates exported.
    return [min(179,math.floor(x)),min(89,math.floor(y))]
def overlaps(a,b,lo,hi):return a<=hi and b>=lo
def contained(a,b,lo,hi):return a>=lo and b<=hi
def age_probe(a,b):
    mid=(a+b)/2
    # Closed intervals: boundary contact is possible, not necessarily exact date.
    require(overlaps(a,b,mid,mid) and contained(a,b,a,b) and not overlaps(a,b,b+1,b+2),"interval predicate failure")
    return 3
def pbdb(group,out):
    conf=CFG["pbdb"]
    q=urllib.parse.urlencode({"base_name":group,"show":"coords,ref","vocab":"pbdb","datainfo":"","rowcount":"","limit":conf["limit"]})
    d,receipt=fetch(conf["endpoint"]+"?"+q)
    records=d.get("records",[])
    require(0<len(records)<=conf["limit"],"empty or oversized fossil result")
    # Live response declarations override historical references; preserve exact declaration.
    lic=pick(d,"data_license","license");url=pick(d,"license_url","data_license_url")
    klass=license_class(url) if url else license_class(lic)
    allowed=klass in ("CC0-1.0","CC-BY-4.0")
    require(allowed,"unrecognized live PBDB license: "+str((lic,url,list(d))))
    rows=[];seen=set();skipped=0
    for r in records:
        oid=str(pick(r,"occurrence_no","oid","occurrence_id") or "")
        require(oid and oid not in seen,"missing or duplicate occurrence ID");seen.add(oid)
        lo=number(pick(r,"min_ma","lag"));hi=number(pick(r,"max_ma","eag"))
        if lo is None or hi is None or not 0<=lo<=hi<=4600:skipped+=1;continue
        name=pick(r,"accepted_name","identified_name","tna","nam")
        require(bool(name),"missing taxon")
        ref=pick(r,"reference_no","reference_id","rid")
        cell=cells(pick(r,"lng","lon"),pick(r,"lat"))
        rows.append({"source":"PBDB","id":oid,"group":group,"accepted_name":name,"identified_name":pick(r,"identified_name","tna"),"accepted_rank":pick(r,"accepted_rank","rnk"),"accepted_taxon_id":pick(r,"accepted_no","tid"),"collection_id":pick(r,"collection_no","cid"),"reference_id":ref,"reference_text":pick(r,"primary_reference","reference","ref"),"min_ma":lo,"max_ma":hi,"early_interval":pick(r,"early_interval","oei"),"late_interval":pick(r,"late_interval","oli"),"present_day_cell_1deg":cell,"license":klass,"evidence_class":"published_fossil_occurrence_age_interval","age_checks":age_probe(lo,hi)})
    require(len(rows)>=max(1,int(.8*len(records))),"too few valid fossil records")
    # Count interval intersections, never sum these as disjoint diversity or infer absence.
    windows=[(0,2.58),(2.58,23.03),(23.03,66),(66,252),(252,541)]
    stats=[{"min_ma":lo,"max_ma":hi,"possible_overlap":sum(overlaps(r["min_ma"],r["max_ma"],lo,hi) for r in rows),"fully_contained":sum(contained(r["min_ma"],r["max_ma"],lo,hi) for r in rows)} for lo,hi in windows]
    dump(out/"records.json",rows)
    return {"source":"pbdb-"+group.lower(),"status":"PASS_EXECUTION","receipt":receipt,"live_license":{"declaration":lic,"url":url,"classification":klass},"query_group":group,"returned":len(records),"admitted":len(rows),"excluded_invalid_age":skipped,"references_present":sum(r["reference_id"] is not None for r in rows),"geographic_cells_present":sum(r["present_day_cell_1deg"] is not None for r in rows),"distinct_accepted_names":len({r["accepted_name"] for r in rows}),"age_checks":sum(r["age_checks"] for r in rows),"youngest_bound_ma":min(r["min_ma"] for r in rows),"oldest_bound_ma":max(r["max_ma"] for r in rows),"interval_windows":stats,"scope":"bounded returned records, not species duration, diversity estimate or complete fossil history"}
def normalize_status(value):
    # GBIF OccurrenceStatus.normalize(): deprecated PRESENT/ABSENT are aliases.
    # The occurrence must be detected; missing or unknown is never inferred.
    status=str(value or "").strip().upper()
    return {"PRESENT":"DETECTED","DETECTED":"DETECTED","ABSENT":"NOT_DETECTED","NOT_DETECTED":"NOT_DETECTED"}.get(status)
def scope_record(r):
    # GBIF JSON and Darwin Core exports can encode country names/codes and
    # numbers differently. Normalize only documented, unambiguous equivalents.
    reasons=[]
    year=r.get("year")
    if isinstance(year,str) and len(year)==4 and year.isascii() and year.isdigit():year=int(year)
    if type(year)!=int or not 2020<=year<=2022:reasons.append("year")
    countries={"us","united states","united states of america","united_states","united_states_of_america"}
    fields=[str(r[k]).strip().lower() for k in ("countryCode","country") if r.get(k) not in (None,"")]
    if not fields or any(x not in countries for x in fields):reasons.append("country")
    status=normalize_status(r.get("occurrenceStatus"))
    if status!="DETECTED":reasons.append("status")
    try:cell=cells(r.get("decimalLongitude"),r.get("decimalLatitude"))
    except ValueError:cell=None
    if cell is None:reasons.append("coordinate")
    if r.get("hasGeospatialIssues") is True or r.get("hasGeospatialIssue") is True:reasons.append("geospatial_issue")
    return year,cell,reasons
def scope_guards():
    clean={"year":2021,"countryCode":"US","country":"United States of America","occurrenceStatus":"PRESENT","decimalLongitude":-80.2,"decimalLatitude":35.1}
    assert scope_record(clean)[2]==[]
    assert scope_record({**clean,"year":"2021","countryCode":None,"occurrenceStatus":"present"})[2]==[]
    assert scope_record({**clean,"year":2023})[2]==["year"]
    assert scope_record({**clean,"country":"Canada"})[2]==["country"]
    assert scope_record({**clean,"occurrenceStatus":"ABSENT"})[2]==["status"]
    assert scope_record({**clean,"occurrenceStatus":None})[2]==["status"]
    assert scope_record({**clean,"decimalLatitude":None})[2]==["coordinate"]
    assert scope_record({**clean,"hasGeospatialIssues":True})[2]==["geospatial_issue"]
    assert scope_record({**clean,"occurrenceStatus":"DETECTED"})[2]==[]
    assert scope_record({**clean,"occurrenceStatus":"NOT_DETECTED"})[2]==["status"]
    assert scope_record({**clean,"occurrenceStatus":"unknown"})[2]==["status"]
    assert normalize_status("ABSENT")==normalize_status("NOT_DETECTED")=="NOT_DETECTED"
    return 12
def gbif(out):
    conf=CFG["gbif"];rows=[];seen=set();datasets={};queries=[];excluded=collections.Counter();liccounts=collections.Counter();modes=collections.Counter();guards=license_guards();sg=scope_guards();scope_failures=collections.Counter();scope_examples={};detail_checks=[]
    for species in conf["species"]:
        # Resolve accepted species identity before search, no fuzzy taxon substitution.
        match,mr=fetch("https://api.gbif.org/v1/species/match?"+urllib.parse.urlencode({"name":species,"strict":"true"}))
        key=match.get("usageKey");require(key and match.get("matchType")=="EXACT" and match.get("rank")=="SPECIES","taxon identity unresolved")
        # Prefer the verified public CC0 museum pool, then individual-license fallback.
        # No change to taxon, year, country or occurrence requirements.
        for profile,dataset_keys in [("museum_cc0",conf["fallback_dataset_keys"]),("individual_licensed",conf["primary_dataset_keys"])]:
            if any(r["species"]==species for r in rows):break
            params={"taxonKey":key,"country":conf["country"],"year":conf["year"],"hasCoordinate":"true","hasGeospatialIssue":"false","occurrenceStatus":"DETECTED","limit":conf["limit"]}
            params["license"]=conf["accepted_license_filters"]
            if dataset_keys:params["datasetKey"]=dataset_keys
            d,receipt=fetch(conf["endpoint"]+"?"+urllib.parse.urlencode(params,doseq=True))
            found=d.get("results",[]);require(len(found)<=conf["limit"],"oversized GBIF result")
            queries.append({"species":species,"taxon_key":key,"query_profile":profile,"requested_dataset_keys":dataset_keys,"match_receipt":mr,"receipt":receipt,"returned":len(found),"provider_match_count":d.get("count"),"end_of_records":d.get("endOfRecords")})
            for r in found:
                oid=str(r.get("key") or r.get("gbifID") or "")
                require(oid,"missing GBIF ID")
                if oid in seen:excluded["duplicate_id"]+=1;continue
                seen.add(oid)
                lc=license_class(r.get("license"));liccounts[lc]+=1
                if lc not in ("CC0-1.0","CC-BY-4.0"):excluded["license_"+lc]+=1;continue
                dk=r.get("datasetKey")
                if not dk:excluded["missing_dataset"]+=1;continue
                if dk not in dataset_keys:excluded["dataset_outside_query"]+=1;continue
                if dk not in datasets:
                    meta,dr=fetch("https://api.gbif.org/v1/dataset/"+urllib.parse.quote(dk,safe=""))
                    require(meta.get("key")==dk,"dataset identity mismatch")
                    datasets[dk]={"key":dk,"title":meta.get("title"),"doi":meta.get("doi"),"citation":(meta.get("citation") or {}).get("text") if isinstance(meta.get("citation"),dict) else meta.get("citation"),"publishing_organization_key":meta.get("publishingOrganizationKey"),"license_raw":meta.get("license"),"license":license_class(meta.get("license")),"receipt":dr}
                m=datasets[dk]
                year,cell,reasons=scope_record(r)
                # If search projection omits an essential field, use interpreted
                # detail once per profile/species for diagnosis, not query inference.
                if reasons:
                    for why in reasons:
                        scope_failures[why]+=1
                        if why not in scope_examples:
                            scope_examples[why]={"id":oid,"year":r.get("year"),"year_type":type(r.get("year")).__name__,"countryCode":r.get("countryCode"),"country":r.get("country"),"status":r.get("occurrenceStatus"),"has_coordinates":cell is not None,"hasGeospatialIssues":r.get("hasGeospatialIssues")}
                    if not any(x["species"]==species and x["profile"]==profile for x in detail_checks):
                        detail,dr=fetch("https://api.gbif.org/v1/occurrence/"+oid)
                        dy,dc,derr=scope_record(detail)
                        detail_checks.append({"species":species,"profile":profile,"id":oid,"receipt":dr,"scope_reasons":derr,"year":detail.get("year"),"countryCode":detail.get("countryCode"),"country":detail.get("country"),"status":detail.get("occurrenceStatus")})
                        # Only promote if detail independently establishes all scope
                        # and agrees with the search record identity and license.
                        if not derr and str(detail.get("key") or detail.get("gbifID"))==oid and detail.get("datasetKey")==dk and license_class(detail.get("license"))==lc:
                            r=detail;year,cell,reasons=dy,dc,derr
                    if reasons:excluded["invalid_scope"]+=1;continue
                if str(r.get("speciesKey"))!=str(key) and str(r.get("taxonKey"))!=str(key):excluded["taxon_mismatch"]+=1;continue
                unc=number(r.get("coordinateUncertaintyInMeters"))
                if unc is not None and unc<0:excluded["negative_uncertainty"]+=1;continue
                raw=None;vr=None
                mode=license_decision(lc,m["license"])
                if mode is None and m["license"] in ("CC0-1.0","CC-BY-4.0","CC-BY-NC-4.0"):
                    try:
                        v,vr=fetch("https://api.gbif.org/v1/occurrence/"+oid+"/verbatim")
                        if v.get("key") is not None:require(str(v["key"])==oid,"verbatim occurrence identity mismatch")
                        if v.get("datasetKey") is not None:require(v["datasetKey"]==dk,"verbatim dataset mismatch")
                        raw=verbatim_license(v)
                    except urllib.error.HTTPError as e:
                        if e.code not in (404,410):raise
                    mode=license_decision(lc,m["license"],raw)
                if mode is None:excluded["unverified_license_disagreement"]+=1;continue
                modes[mode]+=1
                rows.append({"source":"GBIF","id":oid,"species":species,"taxon_key":key,"dataset_key":dk,"license":lc,"occurrence_license_raw":r.get("license"),"dataset_license":m["license"],"license_decision":mode,"verbatim_license_raw":raw,"verbatim_receipt":vr,"publisher_key":m["publishing_organization_key"],"year":year,"country_code":"US","occurrence_status":"DETECTED","occurrence_status_raw":r.get("occurrenceStatus"),"scope_profile":profile,"basis_of_record":r.get("basisOfRecord"),"taxonomic_status":r.get("taxonomicStatus"),"coordinate_uncertainty_m":unc,"coordinate_precision_deg":number(r.get("coordinatePrecision")),"present_day_cell_1deg":cell,"issues":r.get("issues",[]),"evidence_class":"reported_modern_occurrence","citation_url":"https://www.gbif.org/occurrence/"+oid})
    diagnostic={"queries":queries,"returned":sum(q["returned"] for q in queries),"admitted_species_counts":dict(collections.Counter(r["species"] for r in rows)),"excluded":dict(excluded),"record_license_counts":dict(liccounts),"admitted_license_decisions":dict(modes),"license_guard_checks":guards,"scope_guard_checks":sg,"scope_field_failures":dict(scope_failures),"scope_examples":scope_examples,"detail_checks":detail_checks,"dataset_licenses":{k:{"raw":v["license_raw"],"classified":v["license"]} for k,v in datasets.items()}}
    dump(out/"diagnostic.json",diagnostic)
    print("GBIF_DIAGNOSTIC "+json.dumps(diagnostic,sort_keys=True),flush=True)
    require(rows and {r["species"] for r in rows}==set(conf["species"]),"no licensed admitted data for one or more species; see diagnostic")
    require(len(rows)+sum(excluded.values())==sum(q["returned"] for q in queries),"record accounting mismatch")
    dump(out/"records.json",rows);dump(out/"datasets.json",datasets)
    return {"source":"gbif","status":"PASS_EXECUTION","queries":queries,"returned":sum(q["returned"] for q in queries),"admitted":len(rows),"excluded":dict(excluded),"record_license_counts":dict(liccounts),"admitted_license_decisions":dict(modes),"license_guard_checks":guards,"scope_guard_checks":sg,"scope_field_failures":dict(scope_failures),"detail_checks":detail_checks,"dataset_count":len(datasets),"datasets":list(datasets.values()),"admitted_species_counts":dict(collections.Counter(r["species"] for r in rows)),"uncertainty_known":sum(r["coordinate_uncertainty_m"] is not None for r in rows),"uncertainty_unknown":sum(r["coordinate_uncertainty_m"] is None for r in rows),"coarse_cells":len({tuple(r["present_day_cell_1deg"]) for r in rows}),"scope":"API sample only, not population abundance, range completeness, survey absence, or precise geographic location"}
def main():
    p=argparse.ArgumentParser();p.add_argument("--source",choices=["trilobita","cetacea","gbif"],required=True);p.add_argument("--output",required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    r=gbif(out) if a.source=="gbif" else pbdb(a.source.capitalize(),out)
    r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    dump(out/"result.json",r);print("BIO_RESULT "+json.dumps(r,sort_keys=True),flush=True)
if __name__=="__main__":main()
