"""Lab 22, part A: settings in app/config.py, values from .env.

Run: pytest tests/test_5_config.py
"""
import os
import re
import subprocess
from pathlib import Path

import jwt
import pytest

ROOT = Path(__file__).resolve().parent.parent
MARK = "<!-- lab 22 instructions below -->"
KEYS = ("DATABASE_URL", "SECRET_KEY", "ACCESS_TOKEN_MINUTES")


def load_config():
    try:
        from app import config
    except Exception as error:
        pytest.fail(f"app/config.py does not load: {type(error).__name__}: {error}")
    return config


def test_settings_class():
    from pydantic_settings import BaseSettings

    config = load_config()
    assert issubclass(config.Settings, BaseSettings), "Settings must inherit from BaseSettings"
    assert isinstance(config.settings, config.Settings), "app/config.py needs the line settings = Settings()"


@pytest.mark.parametrize("field", ["database_url", "secret_key", "access_token_minutes"])
def test_settings_has_field(field):
    config = load_config()
    assert field in config.Settings.model_fields, f"Settings has no field {field}"


def test_environment_beats_default(monkeypatch):
    config = load_config()
    monkeypatch.setenv("ACCESS_TOKEN_MINUTES", "7")
    assert config.Settings().access_token_minutes == 7, "Settings must read ACCESS_TOKEN_MINUTES from the environment"


def test_database_uses_settings():
    from app.database import engine

    expected = Path(os.environ["DATABASE_URL"].removeprefix("sqlite:///")).resolve()
    actual = Path(engine.url.database or "").resolve()
    assert actual == expected, f"app/database.py must use settings.database_url, it opens {engine.url}"


def test_security_uses_settings():
    source = (ROOT / "app" / "security.py").read_text(encoding="utf-8")
    assert "getenv" not in source, "app/security.py: take the key from settings, not os.getenv"
    from app.security import create_access_token

    token = create_access_token("tester")
    try:
        jwt.decode(token, os.environ["SECRET_KEY"], algorithms=["HS256"])
    except jwt.InvalidSignatureError:
        pytest.fail("app/security.py still signs tokens with its own key: use settings.secret_key")


def test_env_example():
    path = ROOT / ".env.example"
    assert path.exists(), "no .env.example in the repository root"
    text = path.read_text(encoding="utf-8")
    for key in KEYS:
        assert re.search(rf"^{key}=\S+", text, re.M), f".env.example has no line {key}=<value>"


def test_env_is_not_in_git():
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").split()
    assert ".env" in lines, ".gitignore must have a line .env"
    tracked = subprocess.run(["git", "ls-files", ".env"], cwd=ROOT, capture_output=True, text=True)
    assert tracked.stdout.strip() == "", ".env is committed: run git rm --cached .env and commit"


def test_readme_how_to_run():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    mark = re.search(r"<!-- lab \d+ instructions below -->", text)
    assert mark, f"keep the line {MARK} in README.md"
    top = text[: mark.start()]
    for words in (".env.example", "pip install -r requirements.txt", "fastapi dev", "pytest"):
        assert words in top, f"README.md, your part at the top: no '{words}'"


def test_requirements():
    text = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    assert "pydantic-settings" in text or "pydantic_settings" in text, "add pydantic-settings to requirements.txt"
