from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_session
from app.models import User
from app.schemas import RoleIn, Token, UserIn, UserOut
from app.security import AdminUser, create_access_token, current_user, password_hash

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
    return Token(access_token=create_access_token(user.name))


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
