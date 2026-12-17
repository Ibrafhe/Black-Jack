"""Lab 22, extra tasks for early finishers. Optional.

Run: pytest tests/test_6_extra.py
A test is skipped until you start its task, so these never break your hand-in.
"""
import pytest
from sqlalchemy import CheckConstraint
from sqlalchemy import inspect as db_inspect

import service

ITEMS = f"/{service.ITEMS}"


def items_table():
    from app.database import Base

    tables = Base.metadata.tables
    if service.ITEMS in tables:
        return tables[service.ITEMS]
    for table in tables.values():
        targets = {fk.column.table.name for fk in table.foreign_keys}
        if targets == {"users"}:
            return table
    pytest.fail("no table for items found in app/models.py")


def test_extra_1_page_size_cap(client, make_item, monkeypatch):
    from app.config import Settings, settings

    if "max_page_size" not in Settings.model_fields:
        pytest.skip("extra 1 not started: Settings has no max_page_size")
    for _ in range(3):
        make_item()
    monkeypatch.setattr(settings, "max_page_size", 2)
    r = client.get(f"{ITEMS}?limit=100")
    assert r.status_code == 200, f"a big limit must not be an error: {r.status_code} {r.text}"
    assert len(r.json()) == 2, (
        f"MAX_PAGE_SIZE=2 but GET {ITEMS}?limit=100 gave {len(r.json())} rows: "
        "use min(limit, settings.max_page_size) inside the function"
    )


def test_extra_2_items_check_rule(client):
    from app.database import engine

    table = items_table()
    checks = [c for c in table.constraints if isinstance(c, CheckConstraint)]
    if not checks:
        pytest.skip(f"extra 2 not started: table {table.name} has no CheckConstraint")
    assert all(c.name for c in checks), f"table {table.name}: give the CheckConstraint a name=..."
    found = db_inspect(engine).get_check_constraints(table.name)
    assert found, f"table {table.name} in the database has no CHECK rule"
