"""Logins: password hashing, sessions and the role check used by the routes.
Demo only – good enough for a school demonstrator, not for real aircraft data."""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Header, HTTPException, Query

from .. import database as db
from ..config import SESSION_HOURS


def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 100_000)
    return salt.hex() + ":" + h.hex()


def check_password(pw: str, stored: str) -> bool:
    try:
        salt, h = stored.split(":")
    except (ValueError, AttributeError):
        return False
    test = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 100_000)
    return hmac.compare_digest(test.hex(), h)


def public_user(row) -> dict:
    return {"id": row["id"], "username": row["username"], "name": row["name"], "role": row["role"],
            "active": bool(row["active"])}


def login(username: str, password: str) -> tuple[str, dict]:
    with db.connect() as c:
        row = c.execute("SELECT * FROM users WHERE username = ? AND active = 1", (username.strip().lower(),)).fetchone()
        if not row or not check_password(password, row["pw_hash"]):
            raise HTTPException(401, "Wrong username or password")
        token = secrets.token_urlsafe(24)
        expires = datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)
        c.execute("INSERT INTO sessions VALUES (?,?,?)", (token, row["id"], expires.isoformat()))
        return token, public_user(row)


def role_of(username: str, password: str) -> str:
    """Role of a user if the password is right (raises 401 otherwise). Used by the tablet login check."""
    with db.connect() as c:
        row = c.execute("SELECT * FROM users WHERE username = ? AND active = 1", (username.strip().lower(),)).fetchone()
    if not row or not check_password(password, row["pw_hash"]):
        raise HTTPException(401, "Wrong username or password")
    return row["role"]


def logout(token: str) -> None:
    with db.connect() as c:
        c.execute("DELETE FROM sessions WHERE token = ?", (token,))


def user_for_token(token: str | None) -> dict | None:
    if not token:
        return None
    with db.connect() as c:
        row = c.execute("SELECT u.*, s.expires FROM sessions s JOIN users u ON u.id = s.user_id "
                        "WHERE s.token = ? AND u.active = 1", (token,)).fetchone()
        if not row or db.parse(row["expires"]) < datetime.now(timezone.utc):
            return None
        return public_user(row)


def _token(authorization: str | None) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:]
    return None


def current_user(authorization: str | None = Header(None), token: str | None = Query(None)) -> dict:
    """FastAPI dependency: the logged-in user, or 401. Accepts 'Authorization: Bearer <token>' or ?token= (downloads)."""
    user = user_for_token(_token(authorization) or token)
    if not user:
        raise HTTPException(401, "Please log in")
    return user


def require(*roles: str):
    """FastAPI dependency factory: only these roles (admin is always allowed)."""
    def dep(user: dict = Depends(current_user)) -> dict:
        if user["role"] != "admin" and user["role"] not in roles:
            raise HTTPException(403, "Your role can't do this")
        return user
    return dep
