# Auction API

A small auction: users sign up, create lots and place bids; watchers of a lot get new bids over WebSocket.

## Run

    pip install -r requirements.txt
    cp .env.example .env        # then set your own SECRET_KEY
    alembic upgrade head
    fastapi dev app/main.py

Swagger UI: http://127.0.0.1:8000/docs. Tests: `pytest`.

<!-- lab 26 instructions below -->

---

# Lab 26: Roles

Two lessons, Tue 01.12: 13:00 to 13:50 and 14:00 to 14:50. Every user gets a role, `"user"` or `"admin"`. An admin can see all users, change roles and delete any item.

Before you start, open `roles.html` from this repository in the browser and go through all the steps with the «Дальше» button.

## 0. Bring your lab 25 code here (5 min)

- [ ] Clone this repository.
- [ ] Copy from your lab 25 folder: `app/`, `docs/`, `migrations/`, `alembic.ini`, `service.py`, `ARCHITECTURE.md`, `requirements.txt`, `pytest.ini`, `.env.example`, `.env`.
- [ ] Do not copy `tests/`, `bench.py`, `conftest.py`, `.git`, `.venv` or `.db` files. This repository has its own, and a new file `make_admin.py`.
- [ ] Copy the top part of your lab 25 README over the first 3 lines of this one.
- [ ] `git add .`, `git commit -m "Lab 25 code"`, `git push`. Then `git switch -c roles`.
- [ ] `pytest`: tests 1 to 9 pass, `tests/test_10_roles.py` fails. That is your work for today.

## Lesson 1, part A. The role column (20 min)

- [ ] In `app/models.py`, add one line to `User`:

```python
    role: Mapped[str] = mapped_column(server_default="user")     # "user" or "admin"
```

- [ ] Make a migration and run it:

```bash
alembic revision --autogenerate -m "add role"
alembic upgrade head
```

Open the new file in `migrations/versions/`. You should see `server_default='user', nullable=False`. One step is enough this time: the database writes `"user"` into every old row by itself.

- [ ] In `app/schemas.py`, add `role: str` to `UserOut`, and add this line at the top of `UserIn`:

```python
from pydantic import BaseModel, ConfigDict, Field


class UserIn(BaseModel):
    model_config = ConfigDict(extra="forbid")       # a body with "role" gets 422
    ...
```

- [ ] `pytest tests/test_10_roles.py -k "user_is_user or shows_role or sign_up_as_admin or old_users"`: 4 passed

> **Почему `server_default`, а не `default`.** `default="user"` знает только Python: его подставляет SQLAlchemy, когда вы создаёте `User(...)` в коде. Старым строкам в таблице он ничего не даст, и миграция с `NOT NULL` упадёт. `server_default="user"` пишется в саму таблицу (`DEFAULT 'user'`), поэтому SQLite сам заполняет старые строки. В lab 23 с `display_name` так было нельзя: там значение у каждого своё (имя), а здесь у всех одно.
>
> **Зачем `extra="forbid"`.** Без него Pydantic молча выбрасывает лишние поля. С ним тело `{"name": "x", "password": "...", "role": "admin"}` получает 422. Так никто не сможет даже попробовать записаться админом через API.

## Lesson 1, part B. Make yourself an admin (10 min)

There is no API route that makes the first admin. Only the owner of the server can do it, straight in the database:

- [ ] `fastapi dev app/main.py`, open `/docs`, sign up two users, for example `boss` and `aida`.
- [ ] In a second terminal (same folder, venv on), run `python make_admin.py boss`. The server can keep running.
- [ ] Log in as `boss` (the Authorize button) and call `GET /users/me`: the role is `"admin"`.

> **Почему нет маршрута «сделать меня админом».** Любой маршрут в API может вызвать кто угодно из интернета. Если бы первый админ назначался через API, им стал бы тот, кто первым об этом узнал. Поэтому первого админа ставят руками: скрипт, SQL или миграция с данными. Дальше уже админ назначает других через `PATCH /users/{id}/role`.

## Lesson 2, part C. Admin only routes (25 min)

- [ ] In `app/deps.py`, under `CurrentUser`, add a second gate:

```python
def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Admins only")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
```

- [ ] In `app/schemas.py`, add:

```python
from typing import Annotated, Literal


class RoleIn(BaseModel):
    role: Literal["user", "admin"]
```

- [ ] In `app/routers/users.py`, add two routes. `admin: AdminUser` is the whole check: FastAPI runs both gates before the function starts.

```python
from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.deps import AdminUser, CurrentUser, SessionDep
from app.models import User
from app.schemas import RoleIn, UserIn, UserOut

...

@router.get("", response_model=list[UserOut])
def list_users(session: SessionDep, admin: AdminUser):
    return session.scalars(select(User).order_by(User.id)).all()


@router.patch("/{user_id}/role", response_model=UserOut)
def set_role(user_id: int, payload: RoleIn, session: SessionDep, admin: AdminUser):
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(404, f"User {user_id} not found")
    user.role = payload.role
    session.commit()
    session.refresh(user)
    return user
```

- [ ] In `/docs`: `GET /users` without a token, as `aida`, as `boss`. Write the three answers into `REPORT.md`.
- [ ] `pytest tests/test_10_roles.py -k "list_users or set_role or unknown or from_the_database"`: 8 passed

> **401 или 403.** 401: «кто вы?» Токена нет, он сломан или истёк. Помогает войти заново. 403: «я знаю, кто вы, и вам нельзя». Войти заново не поможет. Первые ворота (`CurrentUser`) отвечают 401, вторые (`AdminUser`) отвечают 403.
>
> **Почему роль не пишут в токен.** `get_current_user` и так читает строку пользователя из базы на каждый запрос, поэтому `user.role` всегда свежий. Если бы роль лежала в токене, снятый админ оставался бы админом, пока токен не истечёт. Тест `test_role_comes_from_the_database` проверяет именно это: тот же токен, роль поменялась, ответ поменялся.

## Lesson 2, part D. Owner or admin (10 min)

An admin removes bad items, for example spam. An admin does not rewrite other people's items.

- [ ] In the route that deletes an item, change the owner check:

```python
    if lot.owner_id != user.id and user.role != "admin":
        raise HTTPException(403, f"Lot {lot_id} belongs to another user")
```

Use your own names (`order`, `queue`, `poll`). Leave the PATCH route as it is: owner only.

- [ ] `pytest tests/test_10_roles.py`: 15 passed

> **Почему эта проверка в маршруте, а не в зависимости.** «Только админ» не зависит от записи, поэтому это зависимость. «Владелец или админ» требует саму запись: сначала найти её по id, потом сравнить `owner_id`. Поэтому проверка стоит в маршруте после поиска.

## Hand in by 14:50 (5 min)

- [ ] `pytest`: everything passes
- [ ] Fill in the table in `REPORT.md`
- [ ] Commit, push, open a PR from `roles`, read your own **Files changed**, merge
- [ ] `REPORT.md` filled in, committed to `main`

Deadline: Thu 03.12, 23:59.
