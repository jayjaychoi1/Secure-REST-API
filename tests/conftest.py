# tests/conftest.py
import os

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from auth import hash_password
from database import Base, get_db
from main import app
from models import Product, User

load_dotenv()

test_engine = create_engine(os.environ["TEST_DATABASE_URL"])
if not test_engine.url.database.endswith("_test"):
    raise RuntimeError("TEST_DATABASE_URL must name a database that ends with _test")
TestSessionLocal = sessionmaker(autoflush=False, autocommit=False, bind=test_engine)


@pytest.fixture
def db_session():
    # Fresh, empty tables for every test, so tests never depend on each other
    Base.metadata.create_all(bind=test_engine)
    session = TestSessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def make_user(db_session, email, role="customer"):
    user = User(email=email, hashed_password=hash_password("secret123"), full_name="Test User", role=role)
    db_session.add(user)
    db_session.commit()
    return user


def login(client, email):
    resp = client.post("/token", data={"username": email, "password": "secret123"})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def product(db_session):
    item = Product(name="Keyboard", category="electronics", price=49.99, stock=10)
    db_session.add(item)
    db_session.commit()
    return item


@pytest.fixture
def user_headers(client, db_session):
    make_user(db_session, "alice@example.com")
    return login(client, "alice@example.com")


@pytest.fixture
def other_user_headers(client, db_session):
    make_user(db_session, "bob@example.com")
    return login(client, "bob@example.com")


@pytest.fixture
def admin_headers(client, db_session):
    make_user(db_session, "admin@example.com", role="admin")
    return login(client, "admin@example.com")
