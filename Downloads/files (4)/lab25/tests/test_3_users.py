"""Lesson 3. Run: pytest tests/test_3_users.py"""
import uuid

import pytest

from tests.conftest import ITEMS, PASSWORD, sign_up
import service

ACTIONS = service.ACTIONS


def new_name() -> str:
    return "u" + uuid.uuid4().hex[:8]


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


def test_register(client):
    name = new_name()
    r = client.post("/users", json={"name": name, "password": PASSWORD})
    assert r.status_code == 201, r.text
    assert r.json()["name"] == name
    assert "password" not in r.text and "hash" not in r.text, "the password never leaves the server"


def test_register_same_name_is_409(client):
    name = new_name()
    client.post("/users", json={"name": name, "password": PASSWORD})
    assert client.post("/users", json={"name": name, "password": PASSWORD}).status_code == 409


def test_short_password_is_422(client):
    assert client.post("/users", json={"name": new_name(), "password": "123"}).status_code == 422


def test_login_gives_a_token(client):
    name = new_name()
    client.post("/users", json={"name": name, "password": PASSWORD})
    r = client.post("/auth/token", data={"username": name, "password": PASSWORD})
    assert r.status_code == 200, r.text
    assert r.json()["token_type"] == "bearer" and r.json()["access_token"]


def test_wrong_password_is_401(client, user):
    r = client.post("/auth/token", data={"username": user.name, "password": "wrong-password"})
    assert r.status_code == 401


def test_me(client, user):
    r = client.get("/users/me", headers=user.headers)
    assert r.status_code == 200, r.text
    assert r.json()["name"] == user.name


def test_me_without_token_is_401(client):
    assert client.get("/users/me").status_code == 401


def test_create_item_without_token_is_401(client):
    assert client.post(ITEMS, json=service.NEW_ITEM).status_code == 401


def test_owner_comes_from_the_token(make_item, user):
    assert make_item()["owner"] == user.name


def test_patch_someone_elses_item_is_403(client, make_item, other):
    item = make_item()
    r = client.patch(f"{ITEMS}/{item['id']}", json=service.CHANGE_ITEM, headers=other.headers)
    assert r.status_code == 403, r.text


def test_delete_someone_elses_item_is_403(client, make_item, other):
    item = make_item()
    assert client.delete(f"{ITEMS}/{item['id']}", headers=other.headers).status_code == 403
    assert client.get(f"{ITEMS}/{item['id']}").status_code == 200


def test_action_without_token_is_401(client, make_item):
    item = make_item()
    assert client.post(f"{ITEMS}/{item['id']}/{ACTIONS}", json=service.NEW_ACTION).status_code == 401


def test_author_comes_from_the_token(client, make_item, other):
    item = make_item()
    r = client.post(f"{ITEMS}/{item['id']}/{ACTIONS}", json=service.NEW_ACTION, headers=other.headers)
    assert r.status_code == 201, r.text
    assert r.json()["author"] == other.name
