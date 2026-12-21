import os
import tempfile

# Point the app at a throwaway DB before importing it.
os.environ.setdefault(
    "DATABASE_URL",
    "sqlite:///" + os.path.join(tempfile.mkdtemp(), "msd_test_app.db"))
os.environ.setdefault("JWT_SECRET", "test-secret-at-least-32-bytes-long!!")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.core.db import Base, get_db, make_engine
from app.core.security import login_rate_limiter
from app.main import app
from app.seed import DEMO_PASSWORD, seed_demo
from app import models  # noqa: F401


@pytest.fixture()
def client(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path}/test.db")
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(bind=engine, autoflush=False,
                                   expire_on_commit=False)
    db = testing_session()
    seed_demo(db)
    db.close()

    def override_get_db():
        session = testing_session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    login_rate_limiter.reset_all()
    test_client = TestClient(app)
    test_client.session_factory = testing_session  # for DB manipulation in tests
    yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


def login(client, identifier, password=DEMO_PASSWORD):
    response = client.post("/v1/auth/login",
                           json={"identifier": identifier, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


def headers(client, identifier, password=DEMO_PASSWORD):
    return {"Authorization": f"Bearer {login(client, identifier, password)['access_token']}"}


@pytest.fixture()
def admin(client):
    return headers(client, "admin@demo.msd")


@pytest.fixture()
def principal(client):
    return headers(client, "principal@demo.msd")


@pytest.fixture()
def accounts(client):
    return headers(client, "accounts@demo.msd")


@pytest.fixture()
def teacher(client):
    return headers(client, "teacher@demo.msd")


@pytest.fixture()
def guardian(client):
    return headers(client, "guardian@demo.msd")


@pytest.fixture()
def guardian2(client):
    return headers(client, "guardian2@demo.msd")


@pytest.fixture()
def student(client):
    return headers(client, "student@demo.msd")


def section_id(client, admin_headers, grade, name):
    items = client.get("/v1/admin/sections", headers=admin_headers).json()["items"]
    return next(s["id"] for s in items if s["grade"] == grade and s["name"] == name)
