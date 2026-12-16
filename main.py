"""
Main application entry point for Apprel Shopping Advisor API
"""
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.cors import CORSMiddleware
from src.api.router import router
from src.core.middleware import GarbageCollectorMiddleware
from src.core.config import settings
from src.core.lifespan import lifespan


def create_application() -> FastAPI:
    application = FastAPI(
        title=settings.API_TITLE,
        description=settings.API_DESCRIPTION,
        version=settings.API_VERSION,
        lifespan=lifespan,
        docs_url="/docs" if settings.DEBUG else None
    )

    application.add_middleware(GZipMiddleware, minimum_size=1000)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(GarbageCollectorMiddleware)
    application.include_router(router, prefix="")

    return application


app = create_application()
if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=settings.API_PORT,
        workers=1,  # Both embedding models and the FAISS snapshot live in this process.
        log_level="info"
    )
