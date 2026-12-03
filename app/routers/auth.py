from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..security import verify_password
from ..templates import render

router = APIRouter()


@router.get("/")
def index(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse("/tasks", status_code=303)

    return RedirectResponse("/login", status_code=303)


@router.get("/login")
def login_form(request: Request):
    return render(request, "login.html")


@router.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.username == username.strip()).first()

    if not user or not verify_password(password, user.password_hash):
        return render(
            request,
            "login.html",
            status_code=400,
            error="Неверный логин или пароль",
            username=username,
        )

    request.session["user_id"] = user.id
    return RedirectResponse("/tasks", status_code=303)


@router.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)
