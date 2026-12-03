import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-secret-key"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.database import Base, engine, get_db
from app.main import app
from app.models import Task, User
from app.security import hash_password

TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def prepare_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    admin = User(
        username="admin",
        full_name="Администратор",
        role="admin",
        password_hash=hash_password("password123"),
    )
    checker = User(
        username="checker",
        full_name="Ольга Смирнова",
        role="checker",
        password_hash=hash_password("password123"),
    )
    checker2 = User(
        username="checker2",
        full_name="Пётр Козлов",
        role="checker",
        password_hash=hash_password("password123"),
    )
    worker = User(
        username="worker",
        full_name="Иван Петров",
        role="worker",
        checker=checker,
        password_hash=hash_password("password123"),
    )
    worker2 = User(
        username="worker2",
        full_name="Анна Иванова",
        role="worker",
        checker=checker,
        password_hash=hash_password("password123"),
    )
    worker3 = User(
        username="worker3",
        full_name="Сергей Орлов",
        role="worker",
        checker=checker2,
        password_hash=hash_password("password123"),
    )

    db.add_all([admin, checker, checker2, worker, worker2, worker3])
    db.commit()

    db.add_all(
        [
            Task(
                title="Задача Ивана",
                description="Тестовая задача",
                author_id=admin.id,
                assignee_id=worker.id,
            ),
            Task(
                title="Задача Анны",
                description="Ждёт проверки",
                status="done",
                author_id=admin.id,
                assignee_id=worker2.id,
            ),
            Task(
                title="Задача Сергея",
                description="Чужой проверяющий",
                status="done",
                author_id=admin.id,
                assignee_id=worker3.id,
            ),
        ]
    )
    db.commit()
    db.close()

    yield

    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


def login(client, username, password="password123"):
    return client.post(
        "/login",
        data={"username": username, "password": password},
    )
