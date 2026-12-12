import importlib
import os
import sys
from unittest.mock import MagicMock

# Задаём фиктивные переменные окружения до импорта user_backend,
# чтобы Settings() не требовал реального подключения к PostgreSQL.
os.environ.setdefault("DB_ADDR", "localhost")
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("DB_NAME", "test")

# Если psycopg2 или uvicorn не установлены локально, подменяем их заглушками для тестового окружения.
for _mod_name in ("psycopg2", "uvicorn"):
    if _mod_name not in sys.modules:
        try:
            __import__(_mod_name)
        except ImportError:
            _mock_mod = MagicMock()
            _mock_mod.__version__ = "2.9.9"
            sys.modules[_mod_name] = _mock_mod

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from user_backend.__main__ import app
from user_backend.models.base import Base

user_router_module = importlib.import_module("user_backend.routers.user")


@pytest.fixture()
def client(monkeypatch):
    """Тестовый клиент FastAPI с изолированной in-memory SQLite БД."""
    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    class TestDatabase:
        def __enter__(self):
            self._session = TestingSessionLocal()
            return self._session

        def __exit__(self, exc_type, exc_val, exc_tb):
            if exc_type is not None:
                self._session.rollback()
            else:
                self._session.commit()
            self._session.close()
            self._session = None
            return False

    monkeypatch.setattr(user_router_module, "Database", TestDatabase)
    return TestClient(app)


def test_create_user(client):
    response = client.post(
        "/api/v1/users/",
        json={"name": "Ivan Ivanov", "age": 25, "male": True},
    )
    assert response.status_code == 201
    user_id = response.json()
    assert isinstance(user_id, int)


def test_get_existed_user(client):
    create_resp = client.post(
        "/api/v1/users/",
        json={"name": "Ivan Ivanov", "age": 25, "male": True},
    )
    user_id = create_resp.json()

    response = client.get(f"/api/v1/users/{user_id}")
    assert response.status_code == 200
    assert response.json() == {
        "id": user_id,
        "name": "Ivan Ivanov",
        "age": 25,
        "male": True,
    }


def test_get_nonexistent_user(client):
    response = client.get("/api/v1/users/999")
    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}


def test_get_users(client):
    client.post("/api/v1/users/", json={"name": "Ivan Ivanov", "age": 25, "male": True})
    client.post("/api/v1/users/", json={"name": "Anna Petrova", "age": 22, "male": False})

    response = client.get("/api/v1/users/")
    assert response.status_code == 200
    users = response.json()
    assert len(users) == 2
    assert users[0]["name"] == "Ivan Ivanov"
    assert users[1]["name"] == "Anna Petrova"


def test_update_user(client):
    create_resp = client.post(
        "/api/v1/users/",
        json={"name": "Ivan Ivanov", "age": 25, "male": True},
    )
    user_id = create_resp.json()

    update_resp = client.put(
        f"/api/v1/users/{user_id}",
        json={"name": "Ivan Smirnov", "age": 26},
    )
    assert update_resp.status_code == 204

    get_resp = client.get(f"/api/v1/users/{user_id}")
    assert get_resp.status_code == 200
    assert get_resp.json() == {
        "id": user_id,
        "name": "Ivan Smirnov",
        "age": 26,
        "male": True,
    }


def test_update_nonexistent_user(client):
    response = client.put("/api/v1/users/999", json={"name": "Ghost"})
    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}


def test_delete_user(client):
    create_resp = client.post(
        "/api/v1/users/",
        json={"name": "Ivan Ivanov", "age": 25, "male": True},
    )
    user_id = create_resp.json()

    del_resp = client.delete("/api/v1/users", params={"user_id": user_id})
    assert del_resp.status_code == 204

    get_resp = client.get(f"/api/v1/users/{user_id}")
    assert get_resp.status_code == 404


def test_delete_nonexistent_user(client):
    response = client.delete("/api/v1/users", params={"user_id": 999})
    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}

