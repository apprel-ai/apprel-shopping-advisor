from fastapi import APIRouter
from src.api.endpoints import healthz
from src.api.endpoints import assistant

router = APIRouter()

# Register all individual routers here
router.include_router(healthz.router, prefix="", tags=["healthz"])

# v1 endpoints
router.include_router(assistant.router, prefix="/v1/assistant", tags=["assistant"])
