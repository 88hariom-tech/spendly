import tempfile
from pathlib import Path

import pytest

from database import db

# Importing app creates and seeds a database, so redirect it first.
_import_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
db.DB_PATH = Path(_import_dir.name) / "import.db"

from app import app as flask_app  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    """The app, with a new empty database for each test."""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setitem(flask_app.config, "TESTING", True)
    db.init_db()
    return flask_app
