from io import BytesIO

from openpyxl import Workbook, load_workbook

from conftest import login

from app.models import Task

HEADERS = ["title", "description", "assignee", "priority", "due_date"]


def make_xlsx(rows):
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(HEADERS)

    for row in rows:
        sheet.append(row)

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer


def upload(client, rows):
    buffer = make_xlsx(rows)
    return client.post(
        "/import",
        files={
            "file": (
                "tasks.xlsx",
                buffer,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )


def test_admin_imports_tasks(client, db):
    login(client, "admin")

    response = upload(
        client,
        [
            ["Импорт 1", "Описание", "worker", "high", "31.12.2026"],
            ["Импорт 2", "", "worker2", "normal", ""],
        ],
    )

    assert response.status_code == 200
    assert "Создано задач: <b>2</b>" in response.text

    db.expire_all()
    assert db.query(Task).filter(Task.title == "Импорт 1").first() is not None
    assert db.query(Task).filter(Task.title == "Импорт 2").first() is not None


def test_import_reports_errors(client):
    login(client, "admin")

    response = upload(
        client,
        [
            ["", "", "worker", "normal", ""],
            ["Плохой исполнитель", "", "nobody", "normal", ""],
            ["Плохая дата", "", "worker", "normal", "2026-99-99"],
            ["Плохой приоритет", "", "worker", "urgent", ""],
        ],
    )

    assert "Строка 2: пустое название" in response.text
    assert "работник «nobody» не найден" in response.text
    assert "Дата должна быть в формате" in response.text
    assert "неизвестный приоритет" in response.text


def test_checker_imports_only_own_workers(client):
    login(client, "checker")

    response = upload(
        client,
        [
            ["Задача своего работника", "", "worker", "normal", ""],
            ["Задача чужого работника", "", "worker3", "normal", ""],
        ],
    )

    assert "работник «worker3» закреплён за другим проверяющим" in response.text


def test_import_wrong_file_type(client):
    login(client, "admin")

    response = client.post(
        "/import",
        files={"file": ("tasks.txt", b"hello", "text/plain")},
    )

    assert "Нужен файл формата .xlsx" in response.text


def test_checker_exports_only_own_tasks(client):
    login(client, "checker")
    response = client.get("/export")

    assert response.status_code == 200
    assert "spreadsheetml" in response.headers["content-type"]

    workbook = load_workbook(BytesIO(response.content))
    sheet = workbook.active
    rows = list(sheet.iter_rows(values_only=True))

    titles = [row[1] for row in rows[1:]]
    assert "Задача Ивана" in titles
    assert "Задача Анны" in titles
    assert "Задача Сергея" not in titles


def test_download_sample(client):
    login(client, "admin")
    response = client.get("/import/sample")

    assert response.status_code == 200
    assert "spreadsheetml" in response.headers["content-type"]

    workbook = load_workbook(BytesIO(response.content))
    sheet = workbook.active
    rows = list(sheet.iter_rows(values_only=True))

    assert rows[0] == tuple(HEADERS)
    assert len(rows) == 3
