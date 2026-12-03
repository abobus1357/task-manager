from datetime import date, datetime
from io import BytesIO

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from sqlalchemy.orm import Session

from ..constants import PRIORITIES, PRIORITY_LABELS, STATUS_LABELS
from ..database import get_db
from ..deps import require_staff
from ..models import Task, User
from ..templates import render
from .tasks import parse_due_date, visible_query

router = APIRouter()

EXPORT_HEADERS = [
    "ID",
    "Название",
    "Описание",
    "Статус",
    "Приоритет",
    "Срок",
    "Исполнитель",
    "Автор",
]

IMPORT_HEADERS = ["title", "description", "assignee", "priority", "due_date"]


def parse_date(value):
    if value is None or str(value).strip() == "":
        return None

    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    return parse_due_date(str(value))


def cell(row, index):
    return row[index] if index < len(row) else None


def import_from_file(db, user, file):
    workbook = load_workbook(file.file, data_only=True)
    sheet = workbook.active

    headers = [
        str(header.value).strip().lower() if header.value else ""
        for header in sheet[1]
    ]
    if "title" not in headers or "assignee" not in headers:
        raise ValueError("В файле нет обязательных колонок: title и assignee")

    index = {name: position for position, name in enumerate(headers)}
    created = 0
    errors = []

    for row_number, row in enumerate(
        sheet.iter_rows(min_row=2, values_only=True), start=2
    ):
        if all(value is None for value in row):
            continue

        title = str(cell(row, index["title"]) or "").strip()
        description = str(cell(row, index.get("description", -1)) or "").strip()
        assignee_name = str(cell(row, index["assignee"]) or "").strip()
        priority = str(cell(row, index.get("priority", -1)) or "normal").strip().lower()

        try:
            if not title:
                raise ValueError("пустое название")
            if len(title) > 150:
                raise ValueError("название длиннее 150 символов")
            if priority not in PRIORITIES:
                raise ValueError("неизвестный приоритет")

            assignee = (
                db.query(User)
                .filter(User.username == assignee_name, User.role == "worker")
                .first()
            )
            if not assignee:
                raise ValueError(f"работник «{assignee_name}» не найден")
            if user.role == "checker" and assignee.checker_id != user.id:
                raise ValueError(
                    f"работник «{assignee_name}» закреплён за другим проверяющим"
                )

            duplicate = (
                db.query(Task)
                .filter(Task.title == title, Task.assignee_id == assignee.id)
                .first()
            )
            if duplicate:
                raise ValueError("такая задача уже есть")

            due_date = parse_date(cell(row, index.get("due_date", -1)))

        except ValueError as error:
            errors.append(f"Строка {row_number}: {error}")
            continue

        db.add(
            Task(
                title=title,
                description=description,
                priority=priority,
                due_date=due_date,
                author_id=user.id,
                assignee_id=assignee.id,
            )
        )
        created += 1

    db.commit()
    return created, errors


@router.get("/import")
def import_form(
    request: Request,
    user: User = Depends(require_staff),
):
    return render(
        request,
        "import.html",
        current_user=user,
        error=None,
    )


@router.post("/import")
def import_tasks(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(require_staff),
    db: Session = Depends(get_db),
):
    if not file.filename.lower().endswith(".xlsx"):
        return render(
            request,
            "import.html",
            current_user=user,
            error="Нужен файл формата .xlsx",
        )

    try:
        created, errors = import_from_file(db, user, file)
    except Exception as error:
        return render(
            request,
            "import.html",
            current_user=user,
            error=f"Не удалось прочитать файл: {error}",
        )

    return render(
        request,
        "import_result.html",
        current_user=user,
        created=created,
        errors=errors,
    )


@router.get("/import/sample")
def download_sample(user: User = Depends(require_staff)):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Задачи"
    sheet.append(IMPORT_HEADERS)
    sheet.append(["Проверить отчёт", "Отчёт за квартал", "worker", "normal", "31.12.2026"])
    sheet.append(["Позвонить клиенту", "", "worker2", "high", ""])

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="tasks_sample.xlsx"'},
    )


@router.get("/export")
def export_tasks(
    user: User = Depends(require_staff),
    db: Session = Depends(get_db),
):
    tasks = visible_query(db, user).order_by(Task.id).all()

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Задачи"
    sheet.append(EXPORT_HEADERS)

    for task in tasks:
        sheet.append(
            [
                task.id,
                task.title,
                task.description,
                STATUS_LABELS.get(task.status, task.status),
                PRIORITY_LABELS.get(task.priority, task.priority),
                task.due_date.strftime("%d.%m.%Y") if task.due_date else "",
                task.assignee.full_name,
                task.author.full_name,
            ]
        )

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="tasks.xlsx"'},
    )
