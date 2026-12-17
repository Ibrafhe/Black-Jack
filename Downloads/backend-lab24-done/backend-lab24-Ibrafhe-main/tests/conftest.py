"""Helpers for the tests. You do not need to change this file."""
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import service

ROOT = Path(__file__).resolve().parent.parent
PASSWORD = "kilc-lab20-2026"
ITEMS = f"/{service.ITEMS}"


@dataclass
class Person:
    name: str
    headers: dict = field(default_factory=dict)

    @property
    def token(self) -> str:
        return self.headers.get("Authorization", "").removeprefix("Bearer ")


def service_is_filled() -> bool:
    words = (service.ITEMS, service.ACTIONS, service.ACTION)
    bodies = (service.NEW_ITEM, service.CHANGE_ITEM, service.NEW_ACTION, service.BAD_ACTION)
    return "TODO" not in words and all(bodies)


@pytest.fixture(scope="session")
def client():
    if not service_is_filled():
        pytest.fail("Fill in service.py first: the README has a table with the values")
    try:
        from app.main import app
    except Exception as error:
        pytest.fail(f"app/main.py does not start: {type(error).__name__}: {error}")
    with TestClient(app) as test_client:      # one event loop for every WebSocket in the tests
        yield test_client


def sign_up(client) -> Person:
    """A new user with a token. Before lesson 3 there are no users: then no token, no header."""
    person = Person("u" + uuid.uuid4().hex[:8])
    r = client.post("/users", json={"name": person.name, "password": PASSWORD})
    if r.status_code != 201:
        return person
    r = client.post("/auth/token", data={"username": person.name, "password": PASSWORD})
    if r.status_code == 200:
        person.headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    return person


@pytest.fixture
def user(client) -> Person:
    return sign_up(client)


@pytest.fixture
def make_item(client, user):
    """make_item() creates one item as `user` and deletes it after the test."""
    made = []

    def make(body=None) -> dict:
        r = client.post(ITEMS, json=body or service.NEW_ITEM, headers=user.headers)
        assert r.status_code == 201, f"POST {ITEMS} gave {r.status_code}: {r.text}"
        assert "id" in r.json(), f"POST {ITEMS} must answer with the new id: {r.text}"
        made.append(r.json()["id"])
        return r.json()

    yield make
    for item_id in made:
        client.delete(f"{ITEMS}/{item_id}", headers=user.headers)


def has_fields(answer: dict, body: dict) -> bool:
    return all(answer.get(key) == value for key, value in body.items())
