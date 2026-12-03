from datetime import datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..constants import PRIORITIES, STATUSES
from ..database import get_db
from ..deps import require_admin, require_user
from ..models import Task, User
from ..templates import render

router = APIRouter()


def parse_due_date(text):
    text = (text or "").strip()
    if not text:
        return None

    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    raise ValueError("Дата должна быть в формате ДД.ММ.ГГГГ")


def visible_query(db, user):
    query = db.query(Task)

    if user.role == "admin":
        return query

    if user.role == "checker":
        return query.join(User, Task.assignee_id == User.id).filter(
            User.checker_id == user.id
        )

    return query.filter(Task.assignee_id == user.id)


def assignee_options(db, user):
    if user.role == "admin":
        return (
            db.query(User)
            .filter(User.role == "worker")
            .order_by(User.full_name)
            .all()
        )

    if user.role == "checker":
        return (
            db.query(User)
            .filter(User.role == "worker", User.checker_id == user.id)
            .order_by(User.full_name)
            .all()
        )

    return [user]


def can_view(user, task):
    if user.role == "admin":
        return True

    if user.role == "checker":
        return task.assignee.checker_id == user.id

    return task.assignee_id == user.id


def can_change_status(user, task, new_status):
    if user.role == "admin":
        return True

    if user.role == "worker":
        if task.assignee_id != user.id:
            return False
        return (task.status, new_status) in {
            ("new", "in_progress"),
            ("in_progress", "done"),
            ("rejected", "in_progress"),
        }

    if user.role == "checker":
        if task.assignee.checker_id != user.id:
            return False
        return task.status == "done" and new_status in ("approved", "rejected")

    return False


@router.get("/tasks")
def task_list(
    request: Request,
    status: str = "",
    assignee: int = 0,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    query = visible_query(db, user)

    if status in STATUSES:
        query = query.filter(Task.status == status)

    if assignee and user.role in ("admin", "checker"):
        query = query.filter(Task.assignee_id == assignee)

    tasks = query.order_by(Task.id.desc()).all()
    assignees = (
        assignee_options(db, user) if user.role in ("admin", "checker") else []
    )

    return render(
        request,
        "tasks.html",
        current_user=user,
        tasks=tasks,
        assignees=assignees,
        selected_status=status,
        selected_assignee=assignee,
    )


@router.get("/tasks/new")
def new_task_form(
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    return render(
        request,
        "task_form.html",
        current_user=user,
        assignees=assignee_options(db, user),
        priorities=PRIORITIES,
        form={},
        error=None,
    )


@router.post("/tasks/new")
def create_task(
    request: Request,
    title: str = Form(...),
    description: str = Form(""),
    priority: str = Form("normal"),
    due_date: str = Form(""),
    assignee_id: int = Form(...),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    options = assignee_options(db, user)
    error = None
    parsed_date = None

    if not title.strip():
        error = "Название задачи обязательно"
    elif len(title.strip()) > 150:
        error = "Название не должно быть длиннее 150 символов"
    elif priority not in PRIORITIES:
        error = "Неизвестный приоритет"
    elif assignee_id not in {worker.id for worker in options}:
        error = "Нельзя назначить задачу этому пользователю"

    if not error:
        try:
            parsed_date = parse_due_date(due_date)
        except ValueError as exc:
            error = str(exc)

    if error:
        return render(
            request,
            "task_form.html",
            current_user=user,
            assignees=options,
            priorities=PRIORITIES,
            form={
                "title": title,
                "description": description,
                "priority": priority,
                "due_date": due_date,
                "assignee_id": assignee_id,
            },
            error=error,
        )

    task = Task(
        title=title.strip(),
        description=description.strip(),
        priority=priority,
        due_date=parsed_date,
        author_id=user.id,
        assignee_id=assignee_id,
    )
    db.add(task)
    db.commit()

    return RedirectResponse(
        f"/tasks?message={quote('Задача создана')}",
        status_code=303,
    )


@router.get("/tasks/{task_id}")
def task_detail(
    task_id: int,
    request: Request,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    task = db.get(Task, task_id)

    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    if not can_view(user, task):
        raise HTTPException(status_code=403, detail="Недостаточно прав")

    return render(
        request,
        "task_detail.html",
        current_user=user,
        task=task,
    )


@router.post("/tasks/{task_id}/status")
def change_status(
    task_id: int,
    status: str = Form(...),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    task = db.get(Task, task_id)

    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    if not can_view(user, task):
        raise HTTPException(status_code=403, detail="Недостаточно прав")

    if status not in STATUSES:
        return RedirectResponse(
            f"/tasks/{task_id}?error={quote('Неизвестный статус')}",
            status_code=303,
        )

    if not can_change_status(user, task, status):
        return RedirectResponse(
            f"/tasks/{task_id}?error={quote('Нельзя перевести задачу в этот статус')}",
            status_code=303,
        )

    task.status = status
    db.commit()

    return RedirectResponse(
        f"/tasks/{task_id}?message={quote('Статус обновлён')}",
        status_code=303,
    )


@router.post("/tasks/{task_id}/delete")
def delete_task(
    task_id: int,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    task = db.get(Task, task_id)

    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    db.delete(task)
    db.commit()

    return RedirectResponse(
        f"/tasks?message={quote('Задача удалена')}",
        status_code=303,
    )
