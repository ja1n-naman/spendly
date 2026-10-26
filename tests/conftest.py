import pytest

import database.db as db
from app import app as flask_app


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.seed_db()
    flask_app.config.update(TESTING=True)
    yield flask_app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def seed_user_id(app):
    return db.get_user_by_email("demo@spendly.com")["id"]


@pytest.fixture
def empty_user_id(app):
    return db.create_user("Empty User", "empty@spendly.com", "password123")


@pytest.fixture
def logged_in_client(client, seed_user_id):
    with client.session_transaction() as sess:
        sess["user_id"] = seed_user_id
    return client
