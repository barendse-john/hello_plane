"""Optional demo PIN. Only active when HP_PIN is set."""
from fastapi import Request
from fastapi.responses import JSONResponse

from .config import DEMO_PIN


async def pin_guard(request: Request, call_next):
    if DEMO_PIN and request.url.path.startswith("/api") and request.url.path != "/api/config":
        pin = request.headers.get("x-hp-pin") or request.query_params.get("pin")
        if pin != DEMO_PIN:
            return JSONResponse({"detail": "PIN required"}, status_code=401)
    return await call_next(request)
