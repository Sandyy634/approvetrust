"""Pytest fixtures: isolated app + DB per test."""

from __future__ import annotations

import os
import sys
import tempfile
import uuid
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))


@pytest.fixture()
def app(monkeypatch):
    # Each test gets a fresh sandbox so file locks on Windows don't bite.
    tmp = Path(tempfile.mkdtemp(prefix=f"approvetrust-{uuid.uuid4().hex[:8]}-"))
    db_file = tmp / "test.db"
    ca_dir = tmp / "ca"
    ca_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("APPROVETRUST_SECRET", "test-secret")
    monkeypatch.setenv("APPROVETRUST_CA_PASSWORD", "test-ca-pw")

    from config import Config

    class TestConfig(Config):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{db_file}"
        CA_DIR = str(ca_dir)
        CA_KEY_PATH = str(ca_dir / "ca_key.pem")
        CA_CERT_PATH = str(ca_dir / "ca_cert.pem")
        CA_KEY_PASSWORD = b"test-ca-pw"
        SECRET_KEY = "test-secret"
        TESTING = True

    from app import create_app
    from app.extensions import db

    app = create_app(TestConfig)
    yield app

    # Tear down: dispose connections so Windows can release the DB file.
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()
