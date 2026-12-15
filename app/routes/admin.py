"""Admin portal and overview endpoints:
GET   /api/kpis              figures for the overview screen
GET   /api/users             all accounts
POST  /api/users             add an account
PATCH /api/users/{id}        change role / name / password, or switch an account off
GET   /api/autopilot        is the auto warehouse (demo mode) on?
POST  /api/autopilot        switch it on/off (admin, picker, warehouse)
POST  /api/reset             wipe orders, stock, robots, AMOS and reload the mock data (accounts are kept)"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import database as db
from ..config import ROLES
from ..live import hub
from ..services import auth, autopilot
from ..services import orders as svc

router = APIRouter(prefix="/api", tags=["admin"])


class NewUser(BaseModel):
    username: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=1, max_length=50)
    role: str
    password: str = Field(min_length=4, max_length=100)


class EditUser(BaseModel):
    name: str | None = None
    role: str | None = None
    password: str | None = Field(None, min_length=4, max_length=100)
    active: bool | None = None


@router.get("/kpis")
def kpis(user: dict = Depends(auth.current_user)):
    return svc.kpis()


@router.get("/users")
def users(user: dict = Depends(auth.require())):
    with db.connect() as c:
        return [auth.public_user(r) for r in c.execute("SELECT * FROM users ORDER BY role, name")]


@router.post("/users")
def add_user(u: NewUser, user: dict = Depends(auth.require())):
    if u.role not in ROLES:
        raise HTTPException(400, f"role must be one of {', '.join(ROLES)}")
    with db.connect() as c:
        if c.execute("SELECT 1 FROM users WHERE username = ?", (u.username.strip().lower(),)).fetchone():
            raise HTTPException(409, "That username is taken")
        c.execute("INSERT INTO users (username, name, role, pw_hash) VALUES (?,?,?,?)",
                  (u.username.strip().lower(), u.name.strip(), u.role, auth.hash_password(u.password)))
    return {"ok": True}


@router.patch("/users/{user_id}")
def edit_user(user_id: int, e: EditUser, user: dict = Depends(auth.require())):
    if e.role and e.role not in ROLES:
        raise HTTPException(400, f"role must be one of {', '.join(ROLES)}")
    if user_id == user["id"] and (e.active is False or (e.role and e.role != "admin")):
        raise HTTPException(400, "You can't lock yourself out")
    with db.connect() as c:
        if e.name:
            c.execute("UPDATE users SET name = ? WHERE id = ?", (e.name.strip(), user_id))
        if e.role:
            c.execute("UPDATE users SET role = ? WHERE id = ?", (e.role, user_id))
        if e.password:
            c.execute("UPDATE users SET pw_hash = ? WHERE id = ?", (auth.hash_password(e.password), user_id))
        if e.active is not None:
            c.execute("UPDATE users SET active = ? WHERE id = ?", (1 if e.active else 0, user_id))
            if not e.active:
                c.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    return {"ok": True}


@router.post("/reset")
async def reset(user: dict = Depends(auth.require())):
    db.init(reset=True)
    await hub.broadcast({"type": "reset"})
    return {"ok": True}


class AutoSwitch(BaseModel):
    on: bool


@router.get("/autopilot")
def get_autopilot(user: dict = Depends(auth.current_user)):
    return {"on": autopilot.enabled()}


@router.post("/autopilot")
async def set_autopilot(body: AutoSwitch, user: dict = Depends(auth.require("picker", "warehouse"))):
    autopilot.set_enabled(body.on)
    await hub.broadcast({"type": "autopilot", "on": body.on})
    return {"on": body.on}
