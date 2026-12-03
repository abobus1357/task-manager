from conftest import login


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_login_success(client):
    response = login(client, "worker")

    assert response.status_code == 200
    assert "Задачи" in response.text
    assert "Иван Петров" in response.text


def test_login_wrong_password(client):
    response = client.post(
        "/login",
        data={"username": "worker", "password": "wrong"},
    )

    assert response.status_code == 400
    assert "Неверный логин или пароль" in response.text


def test_tasks_require_login(client):
    response = client.get("/tasks")

    assert response.status_code == 200
    assert "Вход" in response.text


def test_logout(client):
    login(client, "worker")
    response = client.get("/logout")

    assert response.status_code == 200
    assert "Вход" in response.text
