from app.config import APP_NAME, APP_VERSION
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.resources import router as resource_router
from app.database import Base, engine
from app import models


def create_app(initialize_database: bool = True):

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if initialize_database:
            Base.metadata.create_all(bind=engine)
        yield

    app = FastAPI(
        title=APP_NAME,
        description="Autonomous Enterprise Intelligence Platform",
        version=APP_VERSION,
        lifespan=lifespan
    )

    @app.get("/")
    def home():
        return {
            "product": "AETHER-X",
            "status": "running",
            "version": "0.4.0"
        }

    @app.get("/health")
    def health():
        return {
            "status": "healthy",
            "service": "aether-x-backend"
        }

    app.include_router(resource_router)

    return app


app = create_app()
