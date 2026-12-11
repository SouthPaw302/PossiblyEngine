"""Vercel FastAPI entrypoint; scientific routes stay in the shared engine."""
from fastapi import FastAPI
from services.engine.main import app as engine_app

app = FastAPI(title="PossiblyEngine", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/", engine_app)
