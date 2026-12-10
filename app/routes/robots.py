"""Robot endpoints:
GET  /api/robots                  all robots with position, state, battery, error
POST /api/robots/{id}/help        a picker says "I'm going to fix it"
POST /api/robots/{id}/resolve     error fixed, robot carries on
POST /api/robots/{id}/error       admin: simulate an error (for the demo)"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from .. import database as db
from ..live import hub
from ..services import auth
from ..services import robots as rb

router = APIRouter(prefix="/api/robots", tags=["robots"])


class Fault(BaseModel):
    message: str | None = None


@router.get("")
def list_robots(user: dict = Depends(auth.current_user)):
    return rb.list_robots()


@router.post("/{robot_id}/help")
async def help_robot(robot_id: int, user: dict = Depends(auth.require("picker", "warehouse"))):
    with db.connect() as c:
        rb.help_robot(c, robot_id, user["name"])
    await hub.push_robots()
    return {"ok": True}


@router.post("/{robot_id}/resolve")
async def resolve(robot_id: int, user: dict = Depends(auth.require("picker", "warehouse"))):
    with db.connect() as c:
        rb.resolve(c, robot_id)
    await hub.push_robots()
    return {"ok": True}


@router.post("/{robot_id}/error")
async def simulate_error(robot_id: int, f: Fault, user: dict = Depends(auth.require())):
    with db.connect() as c:
        rb.set_error(c, robot_id, f.message)
        name = c.execute("SELECT name FROM robots WHERE id = ?", (robot_id,)).fetchone()["name"]
    await hub.broadcast({"type": "robot_error", "robot": name})
    await hub.push_robots()
    return {"ok": True}
