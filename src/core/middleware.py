import gc
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware


class GarbageCollectorMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        """Run garbage collection after heavy operations"""
        response = await call_next(request)

        # Run garbage collection after heavy operations
        gc.collect()

        return response