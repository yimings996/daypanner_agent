"""Isolated demo entrypoint. Never import the private application or database."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend.demo import router


def create_showcase(dist: Path):
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    app.include_router(router, prefix="/api")

    @app.get("/healthz")
    def health():
        return {"status": "ok"}

    app.mount("/", StaticFiles(directory=dist, html=True))
    return app


def serve():
    return create_showcase(Path(__file__).resolve().parents[1] / "frontend/dist")
