from app.schemas import Problem

DESCRIPTION = """
REST API трекера задач: користувачі, проєкти, задачі, коментарі та файли-вкладення.

Помилки повертаються у форматі RFC 7807 (`application/problem+json`).
Списки підтримують пагінацію `page`, `size` і сортування `sort` (мінус означає спадання).
"""

TAGS = [
    {"name": "health", "description": "Перевірка стану застосунку і бази даних"},
    {"name": "users", "description": "Користувачі та їхні ролі"},
    {"name": "projects", "description": "Проєкти і задачі всередині проєкту"},
    {"name": "tasks", "description": "Робота з окремою задачею"},
    {"name": "comments", "description": "Коментарі до задач"},
    {"name": "attachments", "description": "Файли, долучені до задач"},
    {"name": "reports", "description": "Фонове формування звітів"},
    {"name": "calendar", "description": "Календар свят із зовнішнього сервісу"},
]

REASONS = {
    400: "Неприпустимий параметр запиту",
    404: "Ресурс не знайдено",
    409: "Конфлікт із поточним станом даних",
    413: "Файл перевищує дозволений розмір",
    415: "Тип файлу не дозволено",
    422: "Невалідні дані запиту",
    503: "Зовнішній сервіс недоступний",
}


def problems(*codes: int) -> dict:
    return {
        code: {
            "model": Problem,
            "description": REASONS[code],
            "content": {"application/problem+json": {}},
        }
        for code in codes
    }
