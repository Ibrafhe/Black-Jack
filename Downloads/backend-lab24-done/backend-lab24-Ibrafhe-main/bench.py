"""Measure your API on a big database. You do not need to change this file.

Run from the repo root:  python bench.py
The first run fills bench.db (about 200 000 rows, a few seconds). Later runs reuse it.
Your own .db and test.db are never touched. Delete bench.db to start over.
"""
import os
import random
import statistics
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "bench.db"
os.environ["DATABASE_URL"] = f"sqlite:///{DB}"          # environment beats .env
os.environ["SECRET_KEY"] = "bench-only-secret-key-0123456789abcdef"

USERS, ITEMS, ACTIONS, BUSY = 500, 2_000, 200_000, 1_000

from alembic import command                              # noqa: E402
from alembic.config import Config                        # noqa: E402
from fastapi.testclient import TestClient                # noqa: E402
from sqlalchemy import event, func, insert, select, text  # noqa: E402

import service                                           # noqa: E402

command.upgrade(Config(str(ROOT / "alembic.ini")), "head")

from app.database import Base, engine                    # noqa: E402
from app.main import app                                 # noqa: E402

tables = Base.metadata.tables
users_t = tables["users"]
items_t = tables[service.ITEMS]
actions_t = tables[service.ACTIONS]


def fk_column(table, target):
    for fk in table.foreign_keys:
        if fk.column.table.name == target:
            return fk.parent.name
    raise SystemExit(f"table {table.name} has no foreign key to {target}")


def filler(table, given):
    """Values for every NOT NULL column with no default that `given` does not cover."""
    out = {}
    for col in table.columns:
        if col.primary_key or col.nullable or col.default is not None or col.server_default is not None:
            continue
        if col.name in given or col.foreign_keys:
            continue
        try:
            kind = col.type.python_type
        except NotImplementedError:
            kind = str
        out[col.name] = {int: 1, float: 1.0, bool: False}.get(kind, "seed")
    return out


def seed():
    rnd = random.Random(23)
    item_owner = fk_column(items_t, "users")
    action_item, action_user = fk_column(actions_t, service.ITEMS), fk_column(actions_t, "users")
    print(f"filling bench.db: {USERS} users, {ITEMS} {service.ITEMS}, {ACTIONS} {service.ACTIONS} ...")
    with engine.begin() as conn:
        rows = []
        for i in range(USERS):
            row = {"name": f"bench{i}", "password_hash": "x"}
            row.update({k: f"bench{i}" for k in filler(users_t, row)})
            rows.append(row)
        conn.execute(insert(users_t), rows)
        base = dict(service.NEW_ITEM)
        base.update(filler(items_t, base))
        conn.execute(insert(items_t), [{**base, item_owner: rnd.randint(1, USERS)} for _ in range(ITEMS)])
        base = dict(service.NEW_ACTION)
        base.update(filler(actions_t, base))
        rows = [{**base, action_item: 1, action_user: rnd.randint(1, USERS)} for _ in range(BUSY)]
        rows += [{**base, action_item: rnd.randint(2, ITEMS), action_user: rnd.randint(1, USERS)}
                 for _ in range(ACTIONS - BUSY)]
        conn.execute(insert(actions_t), rows)


with engine.connect() as conn:
    if conn.execute(select(func.count()).select_from(users_t)).scalar() == 0:
        seed()

queries = []
event.listen(engine, "before_cursor_execute", lambda *args: queries.append(1))


def measure(client, url, runs=5):
    times = []
    for _ in range(runs):
        queries.clear()
        start = time.perf_counter()
        r = client.get(url)
        times.append((time.perf_counter() - start) * 1000)
        if r.status_code != 200:
            raise SystemExit(f"GET {url} gave {r.status_code}: {r.text[:200]}")
    return len(queries), statistics.median(times), len(r.json())


print()
print(f"{'request':38} {'rows':>6} {'SQL queries':>12} {'time, ms':>10}")
with TestClient(app) as client:
    for url in (f"/{service.ITEMS}?limit=50",
                f"/{service.ITEMS}/1/{service.ACTIONS}?limit={BUSY}",
                f"/{service.ITEMS}/2/{service.ACTIONS}"):
        n, ms, rows = measure(client, url)
        print(f"GET {url:34} {rows:>6} {n:>12} {ms:>10.1f}")

column = fk_column(actions_t, service.ITEMS)
with engine.connect() as conn:
    plan = " ".join(str(row[-1]) for row in conn.execute(
        text(f"EXPLAIN QUERY PLAN SELECT * FROM {actions_t.name} WHERE {column} = 1")))
print()
print(f"SQLite plan for WHERE {actions_t.name}.{column} = 1:  {plan}")
print("SCAN = reads every row.  SEARCH ... USING INDEX = jumps straight to the rows.")
