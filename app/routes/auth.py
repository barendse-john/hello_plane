"""Login endpoints: POST /api/login, POST /api/logout, GET /api/me"""
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from ..services import auth

router = APIRouter(prefix="/api", tags=["auth"])


class Login(BaseModel):
    username: str
    password: str
    client: str | None = None   # "tablet" = the technician tablet app


TABLET_ROLES = {"technician"}


@router.post("/login")
def login(body: Login):
    if body.client == "tablet":
        # Check the role before a session is made, so no admin/picker token is ever handed to the tablet.
        role = auth.role_of(body.username, body.password)
        if role not in TABLET_ROLES:
            raise HTTPException(403, "This tablet is for technicians only. Use the laptop or picker screens.")
    token, user = auth.login(body.username, body.password)
    return {"token": token, "user": user}


@router.post("/logout")
def logout(authorization: str | None = Header(None)):
    if authorization and authorization.lower().startswith("bearer "):
        auth.logout(authorization[7:])
    return {"ok": True}


@router.get("/me")
def me(user: dict = Depends(auth.current_user)):
    return user
