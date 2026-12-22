from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_session
from app.models import User

password_hash = PasswordHash.recommended()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


def create_access_token(name: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_minutes)
    return jwt.encode({"sub": name, "exp": expires}, settings.secret_key, algorithm="HS256")


def user_from_token(session: Session, token: str) -> User | None:
    try:
        name = jwt.decode(token, settings.secret_key, algorithms=["HS256"])["sub"]
    except (jwt.InvalidTokenError, KeyError):
        return None
    return session.scalar(select(User).where(User.name == name))


def current_user(token: str = Depends(oauth2_scheme), session: Session = Depends(get_session)) -> User:
    user = user_from_token(session, token)
    if user is None:
        raise HTTPException(401, "Invalid token", headers={"WWW-Authenticate": "Bearer"})
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Admins only")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
