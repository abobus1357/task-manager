from datetime import date, timedelta

from .database import Base, SessionLocal, engine
from .models import Task, User
from .security import hash_password


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        if db.query(User).count():
            print("База уже заполнена")
            return

        admin = User(
            username="admin",
            full_name="Администратор",
            role="admin",
            password_hash=hash_password("admin123"),
        )
        checker = User(
            username="checker",
            full_name="Ольга Смирнова",
            role="checker",
            password_hash=hash_password("checker123"),
        )
        other_checker = User(
            username="checker2",
            full_name="Пётр Козлов",
            role="checker",
            password_hash=hash_password("checker123"),
        )
        worker = User(
            username="worker",
            full_name="Иван Петров",
            role="worker",
            checker=checker,
            password_hash=hash_password("worker123"),
        )
        worker2 = User(
            username="worker2",
            full_name="Анна Иванова",
            role="worker",
            checker=checker,
            password_hash=hash_password("worker123"),
        )
        worker3 = User(
            username="worker3",
            full_name="Сергей Орлов",
            role="worker",
            checker=other_checker,
            password_hash=hash_password("worker123"),
        )

        db.add_all([admin, checker, other_checker, worker, worker2, worker3])
        db.commit()

        tasks = [
            Task(
                title="Проверить отчёт за квартал",
                description="Сверить суммы, сроки и подписи.",
                priority="high",
                due_date=date.today() + timedelta(days=3),
                author_id=admin.id,
                assignee_id=worker.id,
            ),
            Task(
                title="Обновить карточки товаров",
                description="Добавить новые фотографии и характеристики.",
                priority="normal",
                due_date=date.today() + timedelta(days=7),
                author_id=admin.id,
                assignee_id=worker2.id,
            ),
            Task(
                title="Подготовить письмо клиенту",
                description="Согласовать смету и сроки.",
                priority="low",
                status="done",
                due_date=date.today() + timedelta(days=1),
                author_id=checker.id,
                assignee_id=worker.id,
            ),
            Task(
                title="Проверить склад",
                description="Сверить остатки по таблице.",
                priority="normal",
                status="done",
                author_id=other_checker.id,
                assignee_id=worker3.id,
            ),
        ]

        db.add_all(tasks)
        db.commit()
        print("База заполнена")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
