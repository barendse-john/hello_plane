"""/ws – the WebSocket every screen connects to for live updates."""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..config import DEMO_PIN
from ..live import hub

router = APIRouter()


@router.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    if DEMO_PIN and ws.query_params.get("pin") != DEMO_PIN:
        await ws.close(code=4401)
        return
    await ws.accept()
    hub.clients.add(ws)
    try:
        while True:
            await ws.receive_text()  # keep-alive pings from the screen
    except WebSocketDisconnect:
        hub.clients.discard(ws)
