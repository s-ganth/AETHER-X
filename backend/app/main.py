
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.logging_config import setup_logging
from app.config import APP_NAME, APP_VERSION
from app.api.resources import router as resource_router
from app.api.auth import router as auth_router
from app.api.costs import router as cost_router
from app.api.cost_regions import router as cost_regions_router
from app.api.cost_investigation import router as cost_investigation_router
from app.api.cost_explain import router as cost_explain_router
from app.database import Base, engine
from app import models


def create_app(initialize_database: bool = True):

    setup_logging()

    logger = logging.getLogger(__name__)

    logger.info("AETHER-X application initialized")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if initialize_database:
            Base.metadata.create_all(bind=engine)
            logger.info("Database initialized successfully")
        yield

    app = FastAPI(
        title=APP_NAME,
        description="Autonomous Enterprise Intelligence Platform",
        version=APP_VERSION,
        lifespan=lifespan
    )

    # Frontend CORS configuration
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    # Global exception handler
    @app.exception_handler(Exception)
    async def global_exception_handler(
        request: Request,
        exc: Exception
    ):
        logger.exception(
            "Unhandled error on %s %s",
            request.method,
            request.url.path
        )

        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal Server Error",
                "message": "An unexpected error occurred."
            }
        )

    # API request logging middleware
    @app.middleware("http")
    async def log_requests(request: Request, call_next):

        start_time = time.perf_counter()

        response = await call_next(request)

        duration = time.perf_counter() - start_time

        request_logger = logging.getLogger("aether_x.requests")

        request_logger.info(
            "%s %s - Status: %s - Duration: %.4fs",
            request.method,
            request.url.path,
            response.status_code,
            duration
        )

        return response

    @app.get("/")
    def home():
        return {
            "product": "AETHER-X",
            "status": "running",
            "version": APP_VERSION
        }

    @app.get("/health")
    def health():
        return {
            "status": "healthy",
            "service": "aether-x-backend"
        }

    app.include_router(resource_router)
    app.include_router(auth_router)
    app.include_router(cost_router)
    app.include_router(cost_regions_router)
    app.include_router(cost_investigation_router)
    app.include_router(cost_explain_router)

    return app


app = create_app()
