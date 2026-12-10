"""Live updates: every open screen keeps a WebSocket open, and we push changes to all of them."""
from fastapi import WebSocket


class Hub:
    def __init__(self):
        self.clients: set[WebSocket] = set()
        self.last_sync: str | None = None   # last time AMOS was checked

    async def broadcast(self, msg: dict):
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_json(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)

    async def push_robots(self):
        from .services.robots import list_robots   # here to avoid a circular import
        await self.broadcast({"type": "robots", "robots": list_robots()})


hub = Hub()
