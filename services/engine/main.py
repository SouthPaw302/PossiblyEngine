"""Read-only deployment smoke endpoint. No scientific execution or user data."""
from fastapi import FastAPI

app = FastAPI(title="PossiblyEngine deployment readiness", docs_url=None, redoc_url=None, openapi_url=None)

@app.get("/api/health")
def health():
    return {"service": "engine", "status": "scaffold", "solver_enabled": False, "artifact_upload_enabled": False}
