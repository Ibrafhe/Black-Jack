"""Measure search and pages on a big database. You do not need to change this file.

Run from the repo root:  python bench.py
The first run fills bench.db (100 000 items, a few seconds). Later runs reuse it.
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

USERS, ITEMS, DEEP = 500, 100_000, 99_000
COLOURS = ["red", "blue", "green", "black", "white", "grey", "pink", "brown"]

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
TEXT = next(key for key, value in service.NEW_ITEM.items() if isinstance(value, str))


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
    rnd = random.Random(25)
    owner = fk_column(items_t, "users")
    print(f"filling bench.db: {USERS} users, {ITEMS} {service.ITEMS} ...")
    with engine.begin() as conn:
        rows = []
        for i in range(USERS):
            row = {"name": f"bench{i}", "password_hash": "x"}
            row.update({k: f"bench{i}" for k in filler(users_t, row)})
            rows.append(row)
        conn.execute(insert(users_t), rows)
        base = dict(service.NEW_ITEM)
        base.update(filler(items_t, base))
        word = str(service.NEW_ITEM[TEXT])
        conn.execute(insert(items_t), [
            {**base, TEXT: f"{rnd.choice(COLOURS)} {word} {n}", owner: rnd.randint(1, USERS)}
            for n in range(1, ITEMS + 1)])


with engine.connect() as conn:
    if conn.execute(select(func.count()).select_from(users_t)).scalar() == 0:
        seed()
    if conn.execute(select(func.count()).select_from(items_t)).scalar() < ITEMS:
        raise SystemExit(f"bench.db has fewer than {ITEMS} {service.ITEMS}: it is from an old lab. Delete bench.db and run again")

queries = []
event.listen(engine, "before_cursor_execute", lambda *args: queries.append(1))


def measure(client, url, runs=7):
    times = []
    for _ in range(runs):
        queries.clear()
        start = time.perf_counter()
        r = client.get(url)
        times.append((time.perf_counter() - start) * 1000)
        if r.status_code != 200:
            raise SystemExit(f"GET {url} gave {r.status_code}: {r.text[:200]}")
    return r.json(), len(queries), statistics.median(times)


I = f"/{service.ITEMS}"
CHECKS = [
    (f"{I}?limit=20", None),
    (f"{I}?limit=20&offset={DEEP}", None),
    (f"{I}?limit=20&after={DEEP}", lambda rows: rows and rows[0]["id"] == DEEP + 1 or "after is ignored"),
    (f"{I}?q=green&limit=20", lambda rows: all("green" in r[TEXT] for r in rows) or "q is ignored"),
    (f"{I}?q=GREEN&limit=20", lambda rows: rows and all("green" in r[TEXT] for r in rows) or "q is ignored"),
    (f"{I}?q=nothing&limit=20", lambda rows: not rows or "q is ignored"),
]

print()
print(f"{'request':40} {'rows':>5} {'first id':>9} {'SQL':>4} {'ms':>7}")
with TestClient(app) as client:
    for url, check in CHECKS:
        rows, n, ms = measure(client, url)
        note = check(rows) if check else True
        first = rows[0]["id"] if rows else "-"
        print(f"GET {url:36} {len(rows):>5} {first:>9} {n:>4} {ms:>7.1f}  {'' if note is True else '<- ' + note}")

table = items_t.name
plans = [
    (f"offset={DEEP}", f"SELECT * FROM {table} ORDER BY id LIMIT 20 OFFSET {DEEP}"),
    (f"after={DEEP}", f"SELECT * FROM {table} WHERE id > {DEEP} ORDER BY id LIMIT 20"),
    ("q=green", f"SELECT * FROM {table} WHERE lower({TEXT}) LIKE '%green%' LIMIT 20"),
    ("q=nothing", f"SELECT * FROM {table} WHERE lower({TEXT}) LIKE '%nothing%' LIMIT 20"),
]
print()
print(f"{'SQL only (no HTTP)':18} {'ms':>7}  SQLite plan")
with engine.connect() as conn:
    for name, sql in plans:
        plan = " ".join(str(row[-1]) for row in conn.execute(text(f"EXPLAIN QUERY PLAN {sql}")))
        times = []
        for _ in range(21):
            start = time.perf_counter()
            conn.execute(text(sql)).all()
            times.append((time.perf_counter() - start) * 1000)
        print(f"{name:18} {statistics.median(times):>7.2f}  {plan}")
print("SCAN = reads the rows one by one from the start.  SEARCH = jumps straight to the right rows.")
