"""Login endpoints: POST /api/login, POST /api/logout, GET /api/me"""
from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel

from ..services import auth

router = APIRouter(prefix="/api", tags=["auth"])


class Login(BaseModel):
    username: str
    password: str


@router.post("/login")
def login(body: Login):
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
