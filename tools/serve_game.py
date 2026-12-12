"""Serve the built browser game and original Python API from one local origin."""
from pathlib import Path
import argparse
from fastapi.staticfiles import StaticFiles
import uvicorn
from services.engine.main import app
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--port",type=int,default=4173)
    p.add_argument("--host",default="127.0.0.1")
    args=p.parse_args()
    import os
    if (os.environ.get("POSSIBLY_LOCAL_CINEMA")=="1" or os.environ.get("POSSIBLY_GAIA_STREAM")=="1") and args.host not in ("127.0.0.1","::1","localhost"):
        raise SystemExit("Local cinema and stellar streaming require loopback binding")
    dist=ROOT/"services/web/dist"
    if not (dist/"godot/index.wasm").is_file():raise SystemExit("Build Godot and frontend first: cd services/web && npm run build:full")
    app.mount("/",StaticFiles(directory=dist,html=True),name="game")
    uvicorn.run(app,host=args.host,port=args.port)
if __name__=="__main__":main()
