from uuid import uuid4

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_session
from app.models import RefreshToken, User
from app.schemas import RefreshIn, RoleIn, Token, UserIn, UserOut
from app.security import (AdminUser, create_access_token, create_refresh_token, current_user,
                          password_hash, read_token)

router = APIRouter()


@router.post("/users", response_model=UserOut, status_code=201)
def register(payload: UserIn, session: Session = Depends(get_session)):
    user = User(name=payload.name, password_hash=password_hash.hash(payload.password),
                display_name=payload.display_name or payload.name)
    session.add(user)
    session.commit()
    return user


@router.post("/auth/token", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), session: Session = Depends(get_session)):
    user = session.scalar(select(User).where(User.name == form.username))
    if user is None or not password_hash.verify(form.password, user.password_hash):
        raise HTTPException(401, "Wrong name or password")
    return new_pair(session, user)


def new_pair(session: Session, user: User) -> Token:
    """A new access token and a new refresh token. The refresh token gets its own row."""
    jti = uuid4().hex
    session.add(RefreshToken(jti=jti, user_id=user.id))
    session.commit()
    return Token(
        access_token=create_access_token(user.name),
        refresh_token=create_refresh_token(user.name, jti),
        token_type="bearer",
    )


def find_refresh_token(session: Session, token: str) -> RefreshToken:
    try:
        payload = read_token(token, "refresh")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid refresh token")
    stored = session.get(RefreshToken, payload.get("jti", ""))
    if stored is None:
        raise HTTPException(401, "Invalid refresh token")
    return stored


@router.post("/auth/refresh", response_model=Token)
def refresh(payload: RefreshIn, session: Session = Depends(get_session)):
    stored = find_refresh_token(session, payload.refresh_token)
    if stored.used:
        # A used token came back: someone has a copy. Close every refresh token of this user.
        for token in session.scalars(select(RefreshToken).where(RefreshToken.user_id == stored.user_id)):
            token.used = True
        session.commit()
        raise HTTPException(401, "Refresh token reused, log in again")
    stored.used = True
    return new_pair(session, session.get(User, stored.user_id))       # commits both rows


@router.post("/auth/logout", status_code=204)
def logout(payload: RefreshIn, session: Session = Depends(get_session)) -> None:
    stored = find_refresh_token(session, payload.refresh_token)
    stored.used = True
    session.commit()


@router.get("/users/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.get("/users", response_model=list[UserOut])
def list_users(admin: AdminUser, session: Session = Depends(get_session)):
    return session.scalars(select(User).order_by(User.id)).all()


@router.patch("/users/{user_id}/role", response_model=UserOut)
def set_role(user_id: int, payload: RoleIn, admin: AdminUser, session: Session = Depends(get_session)):
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(404, f"User {user_id} not found")
    user.role = payload.role
    session.commit()
    return user
