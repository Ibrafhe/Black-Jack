"""Lab 24: N+1 queries and an index.

Run: pytest tests/test_8_speed.py
"""
from contextlib import contextmanager

import pytest
from sqlalchemy import event, inspect, text

import service
from tests.conftest import sign_up

ITEMS = f"/{service.ITEMS}"
PEOPLE = 8


@contextmanager
def count_queries():
    from app.database import engine

    seen = []

    def on_query(conn, cursor, statement, parameters, context, executemany):
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", on_query)
    try:
        yield seen
    finally:
        event.remove(engine, "before_cursor_execute", on_query)


@pytest.fixture
def people(client):
    """8 users, each with one item; the items are deleted after the test."""
    made = []
    for _ in range(PEOPLE):
        person = sign_up(client)
        r = client.post(ITEMS, json=service.NEW_ITEM, headers=person.headers)
        assert r.status_code == 201, f"POST {ITEMS} gave {r.status_code}: {r.text}"
        made.append((person, r.json()["id"]))
    yield made
    for person, item_id in made:
        client.delete(f"{ITEMS}/{item_id}", headers=person.headers)


def actions_column():
    """(actions table, its column that points to the items table)."""
    from app.database import Base

    tables = Base.metadata.tables
    table = tables.get(service.ACTIONS)
    if table is None:
        pytest.fail(f"no table {service.ACTIONS} in app/models.py")
    for fk in table.foreign_keys:
        if fk.column.table.name == service.ITEMS:
            return table, fk.parent.name
    pytest.fail(f"table {service.ACTIONS} has no foreign key to {service.ITEMS}")


def test_item_list_has_no_n_plus_1(client, people):
    with count_queries() as queries:
        r = client.get(f"{ITEMS}?limit=1000")
    assert r.status_code == 200, r.text
    assert len(queries) <= 3, (
        f"GET {ITEMS} ran {len(queries)} SQL queries for {len(r.json())} items by {PEOPLE}+ owners: "
        "one extra query per owner (N+1). Add .options(selectinload(...)) for the owner"
    )


def test_action_list_has_no_n_plus_1(client, people):
    owner, item_id = people[0]
    for person, _ in people:
        r = client.post(f"{ITEMS}/{item_id}/{service.ACTIONS}", json=service.NEW_ACTION, headers=person.headers)
        assert r.status_code == 201, f"POST {service.ACTIONS} gave {r.status_code}: {r.text}"
    with count_queries() as queries:
        r = client.get(f"{ITEMS}/{item_id}/{service.ACTIONS}")
    assert r.status_code == 200, r.text
    assert len(r.json()) == PEOPLE, r.json()
    assert len(queries) <= 4, (
        f"GET {ITEMS}/{{id}}/{service.ACTIONS} ran {len(queries)} SQL queries for {PEOPLE} {service.ACTIONS} "
        "by different users: one extra query per author (N+1). Add .options(selectinload(...)) for the author"
    )


def test_index_on_item_column(client):
    from app.database import engine

    table, column = actions_column()
    indexes = inspect(engine).get_indexes(table.name)
    assert any(ix["column_names"][:1] == [column] for ix in indexes), (
        f"no index on {table.name}.{column} in the database: add index=True in app/models.py, "
        "then alembic revision --autogenerate and alembic upgrade head"
    )
    with engine.connect() as conn:
        plan = " ".join(str(row[-1]) for row in conn.execute(
            text(f"EXPLAIN QUERY PLAN SELECT * FROM {table.name} WHERE {column} = 1")))
    assert "USING INDEX" in plan or "USING COVERING INDEX" in plan, f"SQLite does not use the index: {plan}"
