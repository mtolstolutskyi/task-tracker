import random
from datetime import date, timedelta

from sqlalchemy import delete

from app.database import SessionLocal
from app.models import (
    Attachment,
    Comment,
    OAuthAccount,
    Project,
    RefreshToken,
    Task,
    TaskPriority,
    TaskStatus,
    User,
    UserRole,
)
from app.security import hash_password

DEMO_PASSWORD = "Demo12345"

USERS = [
    ("admin@example.com", "Олена Адміністратор", UserRole.admin),
    ("pm.ivan@example.com", "Іван Коваленко", UserRole.project_manager),
    ("pm.olha@example.com", "Ольга Шевченко", UserRole.project_manager),
    ("dev.petro@example.com", "Петро Мельник", UserRole.member),
    ("dev.anna@example.com", "Анна Бондар", UserRole.member),
    ("dev.taras@example.com", "Тарас Ткаченко", UserRole.member),
    ("qa.maria@example.com", "Марія Кравченко", UserRole.member),
]

PROJECTS = [
    ("Мобільний застосунок", "Клієнт для iOS та Android"),
    ("Сайт коледжу", "Оновлення головної сторінки і розкладу"),
    ("Внутрішня CRM", "Облік клієнтів і заявок"),
    ("API платежів", "Інтеграція з платіжним провайдером"),
    ("Аналітика продажів", "Звіти та дашборди"),
    ("Чат підтримки", "Онлайн-консультант на сайті"),
]

TASKS = [
    "Налаштувати CI",
    "Сторінка входу",
    "Форма реєстрації",
    "Пагінація списку",
    "Виправити верстку на мобільних",
    "Оновити залежності",
    "Написати документацію API",
    "Логування помилок",
    "Експорт у CSV",
    "Фільтр за датою",
    "Кешування запитів",
    "Код-рев'ю модуля оплат",
]


def run() -> None:
    random.seed(41)
    with SessionLocal() as session:
        for model in (OAuthAccount, RefreshToken, Attachment, Comment, Task, Project, User):
            session.execute(delete(model))
        password_hash = hash_password(DEMO_PASSWORD)
        users = [
            User(email=e, full_name=n, role=r, password_hash=password_hash) for e, n, r in USERS
        ]
        session.add_all(users)
        session.flush()
        managers = [u for u in users if u.role == UserRole.project_manager]
        members = [u for u in users if u.role == UserRole.member]
        today = date.today()
        for name, description in PROJECTS:
            project = Project(name=name, description=description, owner=random.choice(managers))
            session.add(project)
            for title in random.sample(TASKS, random.randint(4, 8)):
                task = Task(
                    project=project,
                    title=title,
                    status=random.choice(list(TaskStatus)),
                    priority=random.choice(list(TaskPriority)),
                    assignee=random.choice(members + [None]),
                    due_date=today + timedelta(days=random.randint(1, 40)),
                )
                session.add(task)
                for _ in range(random.randint(0, 2)):
                    session.add(
                        Comment(
                            task=task,
                            author=random.choice(users),
                            body=random.choice(
                                ["Беру в роботу", "Готово, перевірте", "Є питання по ТЗ"]
                            ),
                        )
                    )
        session.commit()
        print(
            f"users={len(users)} projects={len(PROJECTS)} "
            f"tasks={session.query(Task).count()} comments={session.query(Comment).count()}"
        )


if __name__ == "__main__":
    run()
