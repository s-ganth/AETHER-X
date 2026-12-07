
from fastapi import FastAPI

app = FastAPI(
    title="AETHER-X API",
    description="Autonomous Enterprise Intelligence Platform",
    version="0.1.0"
)

@app.get("/")
def home():
    return {
        "product": "AETHER-X",
        "status": "running",
        "version": "0.1.0"
    }

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "aether-x-backend"
    }
