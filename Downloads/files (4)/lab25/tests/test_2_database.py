"""Lesson 2. Run: pytest tests/test_2_database.py"""
from sqlalchemy import func, select

from tests.conftest import ITEMS, has_fields
import service

ACTIONS = service.ACTIONS


def count_rows() -> int:
    from app.database import Base, engine
    with engine.connect() as conn:
        return sum(conn.execute(select(func.count()).select_from(t)).scalar() for t in Base.metadata.tables.values())


def test_two_tables_at_least(client):
    from app.database import Base
    tables = sorted(Base.metadata.tables)
    assert len(tables) >= 2, f"app/models.py has only these tables: {tables}"


def test_item_is_in_the_database(client, make_item):
    before = count_rows()
    make_item()
    assert count_rows() == before + 1, "POST saved nothing in the database"


def test_create_action(client, make_item, user):
    item = make_item()
    r = client.post(f"{ITEMS}/{item['id']}/{ACTIONS}", json=service.NEW_ACTION, headers=user.headers)
    assert r.status_code == 201, r.text
    assert "id" in r.json() and has_fields(r.json(), service.NEW_ACTION), r.text


def test_list_actions_oldest_first(client, make_item, user):
    item = make_item()
    url = f"{ITEMS}/{item['id']}/{ACTIONS}"
    ids = [client.post(url, json=service.NEW_ACTION, headers=user.headers).json()["id"] for _ in range(3)]
    r = client.get(url)
    assert r.status_code == 200, r.text
    assert [a["id"] for a in r.json()] == ids


def test_actions_of_a_new_item_are_empty(client, make_item):
    item = make_item()
    assert client.get(f"{ITEMS}/{item['id']}/{ACTIONS}").json() == []


def test_action_on_unknown_item_is_404(client, user):
    r = client.post(f"{ITEMS}/999999/{ACTIONS}", json=service.NEW_ACTION, headers=user.headers)
    assert r.status_code == 404
    assert client.get(f"{ITEMS}/999999/{ACTIONS}").status_code == 404


def test_bad_action_is_422(client, make_item, user):
    item = make_item()
    r = client.post(f"{ITEMS}/{item['id']}/{ACTIONS}", json=service.BAD_ACTION, headers=user.headers)
    assert r.status_code == 422, r.text


def test_limit(client, make_item):
    for _ in range(3):
        make_item()
    assert len(client.get(f"{ITEMS}?limit=2").json()) == 2


def test_offset(client, make_item):
    for _ in range(3):
        make_item()
    everything = client.get(f"{ITEMS}?limit=100").json()
    assert client.get(f"{ITEMS}?limit=2&offset=1").json() == everything[1:3]
