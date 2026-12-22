"""Lab 22, part C: rules in the database and one 409 answer for every conflict.

Run: pytest tests/test_6_conflicts.py
"""
import inspect
import re
import uuid

import pytest
from fastapi.routing import APIRoute
from sqlalchemy import CheckConstraint
from sqlalchemy import inspect as db_inspect
from sqlalchemy.exc import IntegrityError

import service

PASSWORD = "kilc-lab22-2026"


def action_table():
    from app.database import Base

    tables = Base.metadata.tables
    if service.ACTIONS in tables:
        return tables[service.ACTIONS]
    for table in tables.values():
        targets = {fk.column.table.name for fk in table.foreign_keys}
        if targets - {"users"}:
            return table
    pytest.fail("no table for actions found in app/models.py")


def test_handler_is_registered(client):
    from app.main import app

    assert IntegrityError in app.exception_handlers, "app/main.py needs @app.exception_handler(IntegrityError)"


def test_same_name_is_409_with_detail(client):
    body = {"name": "u" + uuid.uuid4().hex[:8], "password": PASSWORD}
    assert client.post("/users", json=body).status_code == 201
    r = client.post("/users", json=body)
    assert r.status_code == 409, f"second POST /users with the same name gave {r.status_code}"
    assert "detail" in r.json(), f"a 409 answer needs a detail: {r.text}"


def api_routes(routes, prefix=""):
    """All APIRoutes with their full path. FastAPI 0.165+ keeps included routers nested."""
    for r in routes:
        if isinstance(r, APIRoute):
            yield prefix + r.path, r
        sub = getattr(r, "original_router", None)
        if sub is not None:
            ctx = getattr(r, "include_context", None)
            yield from api_routes(sub.routes, prefix + getattr(ctx, "prefix", ""))


def test_register_has_no_own_try(client):
    from app.main import app

    routes = [r for path, r in api_routes(app.routes) if path == "/users" and "POST" in r.methods]
    assert routes, "no POST /users route"
    source = inspect.getsource(routes[0].endpoint)
    code = re.sub(r"#.*", "", source)
    assert not re.search(r"\btry\s*:", code) and not re.search(r"\bexcept\b.*IntegrityError", code), (
        "POST /users still catches IntegrityError itself: the handler in app/main.py does it now"
    )


def test_check_constraint_in_model():
    table = action_table()
    checks = [c for c in table.constraints if isinstance(c, CheckConstraint)]
    assert checks, f"table {table.name}: add a CheckConstraint in __table_args__"
    assert all(c.name for c in checks), f"table {table.name}: give the CheckConstraint a name=..."


def test_check_constraint_in_database(client):
    from app.database import engine

    table = action_table()
    found = db_inspect(engine).get_check_constraints(table.name)
    assert found, f"table {table.name} in the database has no CHECK rule"
