"""Exploration missions: real solver results, not simulated success counters."""
from pathlib import Path
import tempfile
from possibly.store import Store
from possibly.navigator import snapshot, observe
from possibly.contract import ContractError

MISSIONS = {
    "lost-valley": {"domain":"terrain","title":"The Lost Valley","brief":"A survey drone lost its map. Recover its world using three surviving altitude readings.","target":37,"fields":["h0","h1","h2"],"tool":"Survey probe"},
    "lost-star": {"domain":"stellar","title":"The Missing Star","brief":"Seven synthetic stars match an incomplete navigation chart. Use the recovered readings to identify the destination.","target":3,"fields":["magnitude","x","y"],"tool":"Star scanner"},
}

def mission(key, count=0, candidate=0):
    m=MISSIONS[key]
    with tempfile.TemporaryDirectory(prefix="possibly-mission-") as td:
        with Store(Path(td)/"mission.sqlite") as store:
            root=snapshot(store,m["domain"])
            target=root["solver"]["candidates"][m["target"]]
            packet=root
            clues=[]
            for i,field in enumerate(m["fields"][:count]):
                value=target[field]
                label=next(f["label"] for f in root["fields"] if f["name"]==field)
                stamp=f"2026-12-09T00:00:0{i+1}Z"
                packet=observe(store,m["domain"],packet["state_id"],field,value,"exact",timestamp=stamp)
                clues.append({"variable":field,"label":label,"value":value,"kind":"exact","sigma":None,"timestamp":stamp})
            n=packet["solver"]["admitted_count"]
            packet=snapshot(store,m["domain"],packet["state_id"],min(candidate,max(0,n-1)))
            return {"mission":key,"title":m["title"],"brief":m["brief"],"tool":m["tool"],"domain":m["domain"],"clues":clues,"max_clues":len(m["fields"]),"count":n,"initial_count":root["solver"]["admitted_count"],"solved":n==1 and packet["solver"]["complete"],"state_id":packet["state_id"],"receipt_id":packet["receipt_id"],"selected":packet["selected"],"status":packet["solver"]["status"],"candidates":packet["solver"]["candidates"]}

def mission_list():
    return [{"id":k,**{a:v for a,v in m.items() if a not in ("target","fields")}} for k,m in MISSIONS.items()]
