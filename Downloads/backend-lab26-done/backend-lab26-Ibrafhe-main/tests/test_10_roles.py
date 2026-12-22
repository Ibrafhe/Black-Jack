"""Lab 26: roles. "user" or "admin", and who may do what.

Run: pytest tests/test_10_roles.py
"""
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text

from tests.conftest import ITEMS, PASSWORD, sign_up
import service

ROOT = Path(__file__).resolve().parent.parent


def set_role(name: str, role: str) -> None:
    """What make_admin.py does: change the role straight in test.db, not through the API."""
    from app.database import engine

    with engine.begin() as conn:
        done = conn.execute(text("UPDATE users SET role = :role WHERE name = :name"), {"role": role, "name": name})
    assert done.rowcount == 1, f"no user {name} in test.db"


@pytest.fixture
def user(client):
    person = sign_up(client)
    assert person.headers, "POST /users or POST /auth/token does not work yet"
    return person


@pytest.fixture
def other(client):
    person = sign_up(client)
    assert person.headers, "POST /users or POST /auth/token does not work yet"
    return person


@pytest.fixture
def admin(client):
    person = sign_up(client)
    assert person.headers, "POST /users or POST /auth/token does not work yet"
    try:
        set_role(person.name, "admin")
    except Exception as error:
        pytest.fail(f"users has no role column yet: add it to User and make a migration ({type(error).__name__})")
    return person


def me(client, person) -> dict:
    r = client.get("/users/me", headers=person.headers)
    assert r.status_code == 200, r.text
    return r.json()


# ---- Part A: the role column -------------------------------------------------

def test_new_user_is_user(client):
    name = "u" + uuid.uuid4().hex[:8]
    r = client.post("/users", json={"name": name, "password": PASSWORD})
    assert r.status_code == 201, r.text
    assert r.json().get("role") == "user", f"POST /users must answer with role \"user\": add role to UserOut. Got {r.json()}"


def test_me_shows_role(client, user):
    assert me(client, user).get("role") == "user", "GET /users/me must show the role"


def test_cannot_sign_up_as_admin(client):
    name = "u" + uuid.uuid4().hex[:8]
    r = client.post("/users", json={"name": name, "password": PASSWORD, "role": "admin"})
    if r.status_code == 201:
        assert r.json().get("role") != "admin", "anyone can become admin through POST /users!"
    assert r.status_code == 422, f'a body with "role" must give 422: model_config = ConfigDict(extra="forbid") in UserIn. Got {r.status_code}'


# ---- Part B: admin only routes -----------------------------------------------

def test_list_users_without_token_is_401(client):
    assert client.get("/users").status_code == 401


def test_list_users_as_user_is_403(client, user):
    r = client.get("/users", headers=user.headers)
    assert r.status_code == 403, f"GET /users as a plain user must give 403 (use AdminUser). Got {r.status_code}"


def test_list_users_as_admin(client, admin, other):
    r = client.get("/users", headers=admin.headers)
    assert r.status_code == 200, r.text
    names = [row["name"] for row in r.json()]
    assert admin.name in names and other.name in names, "GET /users must list every user"
    assert "password" not in r.text and "hash" not in r.text, "the password hash never leaves the server"


def test_admin_can_set_role(client, admin, other):
    user_id = me(client, other)["id"]
    r = client.patch(f"/users/{user_id}/role", json={"role": "admin"}, headers=admin.headers)
    assert r.status_code == 200, r.text
    assert r.json()["role"] == "admin"
    assert me(client, other)["role"] == "admin"


def test_user_cannot_set_role(client, user):
    user_id = me(client, user)["id"]
    r = client.patch(f"/users/{user_id}/role", json={"role": "admin"}, headers=user.headers)
    assert r.status_code == 403, f"a plain user must not change roles, not even their own. Got {r.status_code}"
    assert me(client, user)["role"] == "user"


def test_unknown_role_is_422(client, admin, other):
    user_id = me(client, other)["id"]
    r = client.patch(f"/users/{user_id}/role", json={"role": "boss"}, headers=admin.headers)
    assert r.status_code == 422, 'only "user" and "admin": role: Literal["user", "admin"] in RoleIn'


def test_unknown_user_is_404(client, admin):
    r = client.patch("/users/999999/role", json={"role": "admin"}, headers=admin.headers)
    assert r.status_code == 404, r.text


def test_role_comes_from_the_database(client, admin, other):
    """The same token, before and after the role changes: the answer follows the database."""
    assert client.get("/users", headers=other.headers).status_code == 403
    user_id = me(client, other)["id"]
    client.patch(f"/users/{user_id}/role", json={"role": "admin"}, headers=admin.headers)
    assert client.get("/users", headers=other.headers).status_code == 200, (
        "after PATCH role=admin the same token must pass: read user.role from the database, not from the token"
    )
    client.patch(f"/users/{user_id}/role", json={"role": "user"}, headers=admin.headers)
    assert client.get("/users", headers=other.headers).status_code == 403, "back to user: the same token must get 403 again"


# ---- Part C: owner or admin --------------------------------------------------

def test_admin_deletes_any_item(client, make_item, admin):
    item = make_item()
    r = client.delete(f"{ITEMS}/{item['id']}", headers=admin.headers)
    assert r.status_code == 204, f"an admin may delete any item: owner OR admin. Got {r.status_code}"
    assert client.get(f"{ITEMS}/{item['id']}").status_code == 404


def test_admin_cannot_change_someone_elses_item(client, make_item, admin):
    item = make_item()
    r = client.patch(f"{ITEMS}/{item['id']}", json=service.CHANGE_ITEM, headers=admin.headers)
    assert r.status_code == 403, f"PATCH stays owner only: an admin removes items, never rewrites them. Got {r.status_code}"


def test_plain_user_still_cannot_delete(client, make_item, other):
    item = make_item()
    assert client.delete(f"{ITEMS}/{item['id']}", headers=other.headers).status_code == 403


# ---- the migration -----------------------------------------------------------

def test_old_users_become_user(tmp_path, monkeypatch):
    """Go to the migration before role, add a user, upgrade: the user gets role "user"."""
    from alembic import command
    from alembic.config import Config
    from app.config import settings

    url = f"sqlite:///{tmp_path / 'roles.db'}"
    monkeypatch.setattr(settings, "database_url", url)
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    engine = create_engine(url)

    def has_role():
        return "users" in inspect(engine).get_table_names() and "role" in {c["name"] for c in inspect(engine).get_columns("users")}

    command.upgrade(config, "head")
    command.downgrade(config, "base")
    for _ in (ROOT / "migrations" / "versions").glob("*.py"):
        command.upgrade(config, "+1")
        if has_role():
            break
    else:
        pytest.fail("no migration adds users.role: alembic revision --autogenerate -m \"add role\"")
    column = {c["name"]: c for c in inspect(engine).get_columns("users")}["role"]
    assert not column["nullable"], "role must be NOT NULL"
    command.downgrade(config, "-1")
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO users (name, display_name, password_hash) VALUES ('old_user', 'old_user', 'x')"))
    command.upgrade(config, "+1")
    with engine.connect() as conn:
        role = conn.execute(text("SELECT role FROM users WHERE name = 'old_user'")).scalar()
    engine.dispose()
    assert role == "user", f'an old user got role {role!r}: use server_default="user" in mapped_column'
