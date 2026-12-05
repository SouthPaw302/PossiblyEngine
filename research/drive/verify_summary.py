import json
from pathlib import Path
p = Path(__file__).with_name("inventory-summary.json")
s = json.loads(p.read_text())
t = s["totals"]
c = s["checks"]
assert s["status"] == "verified_recursive_project_inventory"
assert sum(x["folders"] for x in s["groups"].values()) == t["folders"]
assert sum(x["files"] for x in s["groups"].values()) == t["files"]
assert sum(x["bytes"] for x in s["groups"].values()) == t["reported_bytes"]
assert sum(s["mime_types"].values()) == t["files"]
assert sum(s["access"].values()) == t["files"]
assert not s["access"].get("unresolved", 0)
assert all(c[k] == 0 for k in ("remaining_folder_queue", "folder_errors", "remaining_metadata_queue", "metadata_errors", "missing_size", "missing_modified", "missing_locator"))
assert c["confirmed_duplicate_file_entries"] - c["confirmed_duplicate_hash_groups"] == c["confirmed_redundant_copies"]
assert c["sha256_provider_records"] <= c["direct_metadata_records"] <= t["files"]
print("Verified inventory rollups", t)
