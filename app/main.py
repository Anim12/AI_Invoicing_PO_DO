from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.business import router
from app.config.document_config import DOCUMENT_DEFAULTS
from app.core.settings import settings

app = FastAPI(title=settings.app_name, version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "healthy", "environment": settings.environment}


@app.get("/api/v1/document-config")
def document_config():
    return DOCUMENT_DEFAULTS
