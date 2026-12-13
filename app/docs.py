from app.schemas import Problem

DESCRIPTION = """
REST API трекера задач: користувачі, проєкти, задачі, коментарі та файли-вкладення.

Помилки повертаються у форматі RFC 7807 (`application/problem+json`).
Усі ендпоінти, крім `/health`, `/auth/register|login|refresh` і `/auth/github/*`,
вимагають заголовок `Authorization: Bearer <access_token>` (кнопка Authorize у Swagger UI).
Списки підтримують пагінацію `page`, `size` і сортування `sort` (мінус означає спадання).
"""

TAGS = [
    {"name": "health", "description": "Перевірка стану застосунку і бази даних"},
    {"name": "auth", "description": "Реєстрація, вхід (також через GitHub), токени, вихід"},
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
    401: "Немає токена, токен недійсний або сеанс завершено",
    403: "Недостатньо прав для цієї дії",
    404: "Ресурс не знайдено",
    409: "Конфлікт із поточним станом даних",
    413: "Файл або тіло запиту перевищує дозволений розмір",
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
