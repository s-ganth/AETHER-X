
from fastapi import FastAPI

from app.api.resources import router as resource_router
from app.database import Base, engine
from app import models

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AETHER-X API",
    description="Autonomous Enterprise Intelligence Platform",
    version="0.4.0"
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
