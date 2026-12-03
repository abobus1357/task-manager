from conftest import login

from app.models import Task


def test_worker_sees_only_own_tasks(client):
    login(client, "worker")
    response = client.get("/tasks")

    assert "Задача Ивана" in response.text
    assert "Задача Анны" not in response.text
    assert "Задача Сергея" not in response.text


def test_checker_sees_only_own_workers(client):
    login(client, "checker")
    response = client.get("/tasks")

    assert "Задача Ивана" in response.text
    assert "Задача Анны" in response.text
    assert "Задача Сергея" not in response.text


def test_admin_sees_all_tasks(client):
    login(client, "admin")
    response = client.get("/tasks")

    assert "Задача Ивана" in response.text
    assert "Задача Анны" in response.text
    assert "Задача Сергея" in response.text


def test_worker_creates_task(client, db):
    worker = db.query(Task).filter(Task.title == "Задача Ивана").one().assignee
    login(client, "worker")

    response = client.post(
        "/tasks/new",
        data={
            "title": "Новая задача",
            "description": "Описание",
            "priority": "high",
            "due_date": "31.12.2026",
            "assignee_id": worker.id,
        },
    )

    assert response.status_code == 200
    task = db.query(Task).filter(Task.title == "Новая задача").one()
    assert task.priority == "high"
    assert task.assignee_id == worker.id
    assert task.due_date.strftime("%d.%m.%Y") == "31.12.2026"


def test_worker_cannot_assign_to_another_worker(client, db):
    other = db.query(Task).filter(Task.title == "Задача Анны").one().assignee
    login(client, "worker")

    response = client.post(
        "/tasks/new",
        data={
            "title": "Чужая задача",
            "priority": "normal",
            "due_date": "",
            "assignee_id": other.id,
        },
    )

    assert "Нельзя назначить задачу этому пользователю" in response.text
    assert db.query(Task).filter(Task.title == "Чужая задача").first() is None


def test_invalid_due_date(client, db):
    worker = db.query(Task).filter(Task.title == "Задача Ивана").one().assignee
    login(client, "worker")

    response = client.post(
        "/tasks/new",
        data={
            "title": "Задача с плохой датой",
            "priority": "normal",
            "due_date": "2026-13-40",
            "assignee_id": worker.id,
        },
    )

    assert "Дата должна быть в формате" in response.text


def test_worker_takes_task(client, db):
    task = db.query(Task).filter(Task.title == "Задача Ивана").one()
    login(client, "worker")

    client.post(f"/tasks/{task.id}/status", data={"status": "in_progress"})

    db.expire_all()
    assert db.get(Task, task.id).status == "in_progress"


def test_worker_cannot_approve_task(client, db):
    task = db.query(Task).filter(Task.title == "Задача Ивана").one()
    login(client, "worker")

    response = client.post(f"/tasks/{task.id}/status", data={"status": "approved"})

    assert "Нельзя перевести задачу в этот статус" in response.text

    db.expire_all()
    assert db.get(Task, task.id).status == "new"


def test_checker_approves_task(client, db):
    task = db.query(Task).filter(Task.title == "Задача Анны").one()
    login(client, "checker")

    client.post(f"/tasks/{task.id}/status", data={"status": "approved"})

    db.expire_all()
    assert db.get(Task, task.id).status == "approved"


def test_checker_cannot_approve_foreign_task(client, db):
    task = db.query(Task).filter(Task.title == "Задача Сергея").one()
    login(client, "checker")

    response = client.post(f"/tasks/{task.id}/status", data={"status": "approved"})

    assert response.status_code == 403


def test_admin_changes_any_status(client, db):
    task = db.query(Task).filter(Task.title == "Задача Ивана").one()
    login(client, "admin")

    client.post(f"/tasks/{task.id}/status", data={"status": "rejected"})

    db.expire_all()
    assert db.get(Task, task.id).status == "rejected"


def test_worker_cannot_delete_task(client, db):
    task = db.query(Task).filter(Task.title == "Задача Ивана").one()
    login(client, "worker")

    response = client.post(f"/tasks/{task.id}/delete")

    assert response.status_code == 403


def test_admin_deletes_task(client, db):
    task = db.query(Task).filter(Task.title == "Задача Ивана").one()
    login(client, "admin")

    client.post(f"/tasks/{task.id}/delete")

    assert db.query(Task).filter(Task.id == task.id).first() is None
