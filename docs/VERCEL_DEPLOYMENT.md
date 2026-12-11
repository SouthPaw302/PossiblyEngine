# PossiblyEngine browser integration

## Architecture
One Vercel Services project: Vite web client rooted at services/web, and FastAPI engine rooted at repository root so the original possibly/ and research/worlds/ packages are bundled directly. The API keeps the /api prefix. Existing native Godot interface and scientific research code remain intact. The native SQLite store and receipt generator execute in a unique temporary directory per request; no server-side durable database is implied. The browser holds a bounded synthetic observation log in sessionStorage and can export packets. Replaying timestamps reproduces identical state IDs; candidate selection and camera never change evidence.

## Run locally
Python 3.12, Node 22:
```sh
python -m venv .venv
# activate the environment for your platform
python -m pip install -r requirements.txt
python -m uvicorn services.engine.main:app --port 8000
# separate terminal, from repository root
cd services/web
npm install
npm run dev
```
Open the URL printed by Vite; its dev proxy forwards /api to localhost:8000. Alternatively use the current Vercel CLI with Services support from repo root: vercel dev -L.

## Browser services
- GET /api/health: capabilities and operator-configured catalogues.
- POST /api/navigate: terrain or stellar, up to 12 synthetic observations, candidate selection, limited/full search; exact timestamp replay and native solver receipt. No durable user account or physical epoch.
- POST /api/math: typed exact rational calculations.
- POST /api/solve: caller-supplied v1 records and matching generator config, all four original solver modes, native validation, bounded input and cooperative solver deadline. No arbitrary code. Caller-supplied provenance is not verified. This is a research interface, not an unrestricted scientific compute service.
- POST /api/catalogue: validated local catalogue bundle; typed filter, selected record and native receipt. Source licences still apply. Set POSSIBLY_CATALOGUE_DIR to a local bundle, or place it at out/catalogues. No additional activation switch. No remote intake, no Gaia/other catalogue redistribution.
- GET /api/artifact/sample: actual Python analysis of a synthetic periodic image.
- POST /api/artifact/analyze: enabled by default; optionally set POSSIBLY_ARTIFACT_UPLOAD=0 to disable. Raw authorized image bytes up to 2 MB and 1 MP; no application persistence, display thumbnails up to 384 px; source-pixel metrics preserved. Selecting Analyze sends the chosen image for temporary server processing. Native workflow supports larger local images. No material/authorship claim.

## Deployment
Root vercel.json uses current Services syntax, with explicit entrypoint services.engine.main:app and /api/(.*) before the frontend catch-all. Keep Vercel project root at repository root and framework Services. Check actual Vercel build and paths before production; root and nested service packaging must be confirmed on the provider. No separate commercial inference API. Heavy or long-running research jobs stay in existing GitHub workflows, not synchronous public HTTP. No worker dispatch endpoints, authentication, distributed durable state, remote render or arbitrary data access are implemented here.

## Validation
Browser system workflow runs native navigator and artifact regression, HTTP API tests, Vite build and live Uvicorn smoke. It is not a real Vercel build or browser automation test. Existing local release holds (licensing, data clearance, auth, rate limits, dependency audit, backups, hard compute isolation) remain. Access controls are managed by the owner, not imposed by the application; review deployment exposure and resource consumption before public release. Synthetic demonstrations do not establish scientific validity.
