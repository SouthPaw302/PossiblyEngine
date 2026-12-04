"""Collect installed distribution metadata, not a legal determination."""
import json,importlib.metadata as im
rows=[]
for d in im.distributions():
 m=d.metadata
 rows.append({"name":m.get("Name"),"version":d.version,"license":m.get("License"),"license_expression":m.get("License-Expression"),"license_classifiers":[x for x in (m.get_all("Classifier") or []) if x.startswith("License")],"requires_dist":m.get_all("Requires-Dist") or []})
print(json.dumps(sorted(rows,key=lambda x:(x["name"] or "").lower()),indent=2))
