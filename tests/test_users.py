from conftest import login

from app.models import User


def test_admin_sees_users(client):
    login(client, "admin")
    response = client.get("/users")

    assert response.status_code == 200
    assert "Иван Петров" in response.text
    assert "Ольга Смирнова" in response.text


def test_worker_cannot_open_users(client):
    login(client, "worker")
    response = client.get("/users")

    assert response.status_code == 403


def test_admin_creates_worker(client, db):
    checker = db.query(User).filter(User.username == "checker").one()
    login(client, "admin")

    response = client.post(
        "/users/new",
        data={
            "username": "new_worker",
            "full_name": "Новый Работник",
            "role": "worker",
            "password": "secret123",
            "checker_id": checker.id,
        },
    )

    assert response.status_code == 200
    user = db.query(User).filter(User.username == "new_worker").one()
    assert user.role == "worker"
    assert user.checker_id == checker.id


def test_duplicate_username(client):
    login(client, "admin")

    response = client.post(
        "/users/new",
        data={
            "username": "worker",
            "full_name": "Дубль",
            "role": "worker",
            "password": "secret123",
            "checker_id": 0,
        },
    )

    assert "Такой логин уже занят" in response.text


def test_short_password(client):
    login(client, "admin")

    response = client.post(
        "/users/new",
        data={
            "username": "short_password",
            "full_name": "Короткий Пароль",
            "role": "worker",
            "password": "123",
            "checker_id": 0,
        },
    )

    assert "Пароль должен быть не короче 6 символов" in response.text


def test_invalid_username(client):
    login(client, "admin")

    response = client.post(
        "/users/new",
        data={
            "username": "плохой логин",
            "full_name": "Плохой Логин",
            "role": "worker",
            "password": "secret123",
            "checker_id": 0,
        },
    )

    assert "Логин: 3-50 символов" in response.text
