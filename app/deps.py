from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .database import get_db
from .models import User


def get_current_user(request: Request, db: Session = Depends(get_db)):
    user_id = request.session.get("user_id")
    if not user_id:
        return None

    return db.get(User, user_id)


def require_user(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)

    if not user:
        raise HTTPException(status_code=303, headers={"Location": "/login"})

    return user


def require_admin(user: User = Depends(require_user)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Недостаточно прав")

    return user


def require_staff(user: User = Depends(require_user)):
    if user.role not in ("admin", "checker"):
        raise HTTPException(status_code=403, detail="Недостаточно прав")

    return user
