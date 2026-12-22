"""Make a user an admin, or back to a user. You do not need to change this file.

Run from the repo root:
    python make_admin.py aida            aida becomes "admin"
    python make_admin.py aida user       aida is a "user" again

There is no API route that makes the first admin, on purpose: only the person
who owns the server and its database can do it.
"""
import sys

from sqlalchemy import update

from app.database import engine
from app.models import User

if len(sys.argv) not in (2, 3) or (len(sys.argv) == 3 and sys.argv[2] not in ("user", "admin")):
    raise SystemExit("usage: python make_admin.py <name> [admin|user]")

name = sys.argv[1]
role = sys.argv[2] if len(sys.argv) == 3 else "admin"
with engine.begin() as conn:
    result = conn.execute(update(User).where(User.name == name).values(role=role))
if result.rowcount == 0:
    raise SystemExit(f"no user called {name!r} in {engine.url.database}. Sign up first in /docs")
print(f"{name} is now {role!r} in {engine.url.database}")
