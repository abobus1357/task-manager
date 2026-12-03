import re
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..constants import ROLES
from ..database import get_db
from ..deps import require_admin
from ..models import User
from ..security import hash_password
from ..templates import render

router = APIRouter()

USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_.-]{3,50}$")


@router.get("/users")
def user_list(
    request: Request,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(User.id).all()

    return render(
        request,
        "users.html",
        current_user=user,
        users=users,
    )


@router.get("/users/new")
def new_user_form(
    request: Request,
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    checkers = db.query(User).filter(User.role == "checker").all()

    return render(
        request,
        "user_form.html",
        current_user=user,
        checkers=checkers,
        roles=ROLES,
        form={},
        error=None,
    )


@router.post("/users/new")
def create_user(
    request: Request,
    username: str = Form(...),
    full_name: str = Form(...),
    role: str = Form(...),
    password: str = Form(...),
    checker_id: int = Form(0),
    user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    username = username.strip()
    full_name = full_name.strip()
    checkers = db.query(User).filter(User.role == "checker").all()
    error = None

    if not USERNAME_PATTERN.match(username):
        error = "Логин: 3-50 символов, латиница, цифры, точка, дефис или подчёркивание"
    elif db.query(User).filter(User.username == username).first():
        error = "Такой логин уже занят"
    elif not full_name:
        error = "Укажите имя"
    elif len(full_name) > 100:
        error = "Имя не должно быть длиннее 100 символов"
    elif role not in ROLES:
        error = "Неизвестная роль"
    elif len(password) < 6:
        error = "Пароль должен быть не короче 6 символов"
    elif checker_id and not db.get(User, checker_id):
        error = "Проверяющий не найден"

    if error:
        return render(
            request,
            "user_form.html",
            current_user=user,
            checkers=checkers,
            roles=ROLES,
            form={
                "username": username,
                "full_name": full_name,
                "role": role,
                "checker_id": checker_id,
            },
            error=error,
        )

    new_user = User(
        username=username,
        full_name=full_name,
        role=role,
        password_hash=hash_password(password),
        checker_id=checker_id if role == "worker" and checker_id else None,
    )
    db.add(new_user)
    db.commit()

    return RedirectResponse(
        f"/users?message={quote('Пользователь создан')}",
        status_code=303,
    )
