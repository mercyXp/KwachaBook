from __future__ import annotations

import uuid

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.security import decode_token
from app.models import User

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Sign in required.")
    try:
        payload = decode_token(credentials.credentials)
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise HTTPException(status_code=401, detail="Sign in required.") from exc
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Sign in required.")
    return user


def require_roles(*roles: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="You do not have access to this.")
        return user

    return checker


def authorize_channel(request: Request, db: Session, phone: str) -> None:
    token = request.headers.get("x-gateway-token") or ""
    if token and token == settings.ussd_gateway_token:
        return
    header = request.headers.get("authorization") or ""
    if not header.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Sign in, or send the demo gateway token.")
    try:
        payload = decode_token(header.split(" ", 1)[1])
        user = db.get(User, uuid.UUID(payload["sub"]))
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise HTTPException(status_code=401, detail="Sign in required.") from exc
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in required.")
    if user.role == "admin" or (user.role == "trader" and user.phone == phone):
        return
    raise HTTPException(status_code=403, detail="You can only use the simulator for your own number.")
