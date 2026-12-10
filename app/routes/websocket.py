"""/ws – the WebSocket every screen connects to for live updates (needs a login token)."""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..live import hub
from ..services import auth

router = APIRouter()


@router.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    if not auth.user_for_token(ws.query_params.get("token")):
        await ws.close(code=4401)
        return
    await ws.accept()
    hub.clients.add(ws)
    try:
        while True:
            await ws.receive_text()  # keep-alive pings from the screen
    except WebSocketDisconnect:
        hub.clients.discard(ws)
