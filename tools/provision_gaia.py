"""Explicit local-only bounded Gaia provisioning into the real catalogue manifest."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from possibly.catalogue import load_layer
from possibly.contract import canonical
from tools.import_gaia import import_gaia

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=Path("out/catalogues"))
    p.add_argument("--acknowledge-noncommercial-research", action="store_true", required=True)
    p.add_argument("--release", choices=("DR3", "DR4"), action="append", help="Select one or both releases; default: both")
    a = p.parse_args()
    out = a.output.resolve()
    if not a.acknowledge_noncommercial_research:
        p.error("Gaia research-only acknowledgement required")
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {
        "schema": "possibly.catalogue-manifest.v1", "layers": [], "holds": []}
    # Stage both releases before altering the live manifest; no synthetic fallback.
    with tempfile.TemporaryDirectory(dir=out.parent, prefix="gaia-stage-") as tmp:
        stage = Path(tmp)
        selected = a.release or ["DR3", "DR4"]
        if len(set(selected)) != len(selected):
            p.error("Each release may be requested once")
        for release, archive in (("DR3", "esa"), ("DR4", "ari")):
            if release not in selected:
                continue
            key = "gaia-" + release.lower()
            if any(e["key"] == key for e in manifest["layers"]) or (out / (key + ".json")).exists():
                raise SystemExit("Existing Gaia layer: use a fresh output directory; no overwrite")
            subprocess.run([sys.executable, "-m", "research.experiments.gaia_intake",
                            "--release", release, "--archive", archive], check=True)
            import_gaia(Path("out/gaia") / release / archive, stage, release, archive)
            load_layer(stage, key)
        staged = json.loads((stage / "manifest.json").read_text())
        for entry in staged["layers"]:
            shutil.copyfile(stage / (entry["key"] + ".json"), out / (entry["key"] + ".json"))
        manifest["layers"].extend(staged["layers"])
        manifest["holds"] = sorted((set(manifest.get("holds", []) + staged.get("holds", [])) - {"Gaia deferred"}) | {"Gaia local bounded samples only; unprovisioned releases remain unavailable"})
        pending = out / ".manifest-gaia.tmp"
        pending.write_bytes(canonical(manifest))
        pending.replace(manifest_path)
    print("Local Gaia layers:", [(e["key"], e["rows"]) for e in staged["layers"]])
    print("Set POSSIBLY_CATALOGUE_DIR to", out, "and launch on loopback only.")

if __name__ == "__main__":
    main()
