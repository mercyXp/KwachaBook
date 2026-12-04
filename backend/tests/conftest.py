import os
import subprocess
import sys
from pathlib import Path

os.environ["DATABASE_URL"] = "postgresql+psycopg://kwachabook:kwachabook@127.0.0.1:5432/kwachabook_test"
os.environ["JWT_SECRET"] = "test-secret-kwachabook-32bytes-min"
os.environ["DEMO_MODE"] = "true"
os.environ["USSD_GATEWAY_TOKEN"] = "test-gateway"
os.environ["OPENAI_API_KEY"] = ""
os.environ["LLM_PROVIDER"] = "rules"
os.environ["STT_PROVIDER"] = "simulated"

BACKEND = Path(__file__).resolve().parents[1]
subprocess.check_call([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.db import Base, SessionLocal
from app.core.security import hash_password
from app.main import app
from app.models import User
from app.services.scoring import ensure_model
from app.services.tax import ensure_default_rate

ensure_model()


def _wipe():
    db = SessionLocal()
    try:
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(delete(table))
        db.commit()
    finally:
        db.close()


@pytest.fixture(autouse=True)
def clean_db():
    _wipe()
    yield
    _wipe()


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def gateway():
    return {"X-Gateway-Token": "test-gateway"}


def make_user(db, **overrides) -> User:
    payload = {
        "role": "trader",
        "full_name": "Test Trader",
        "phone": "0977111222",
        "email": "test@kwachabook.test",
        "password_hash": hash_password("secret123"),
        "business_name": "Test Stall",
        "business_type": "Vegetables",
        "area": "Soweto Market",
        "district": "Lusaka",
        "language": "en",
    }
    payload.update(overrides)
    user = User(**payload)
    db.add(user)
    db.commit()
    return user


def auth(client, identifier, password):
    response = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
