import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from src.presentation.api.routers import router
from src.shared.config import settings
from src.infrastructure.websocket import websocket_manager

logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting WebSocket Redis listener...")
    await websocket_manager.start_redis_listener()
    yield
    logger.info("Shutting down...")


app = FastAPI(
    title="SFTP API",
    description="Complete SFTP operations API with Clean Architecture",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1/sftp", tags=["sftp"])


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    return JSONResponse(
        status_code=422,
        content={"detail": exc.errors(), "body": str(exc)}
    )


@app.get("/")
async def root():
    return {
        "service": "SFTP API",
        "version": "1.0.0",
        "status": "running"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.websocket_host,
        port=settings.websocket_port,
        reload=True
    )
