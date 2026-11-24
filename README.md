# Task Tracker API

Наскрізний проєкт з дисципліни «Розробка клієнт-серверних застосунків».
Тема 2: система керування задачами (трекер задач).

Автор: Толстолуцький Михайло, КН-41Ф.

## Стек

- Python 3.12, FastAPI, Uvicorn
- SQLAlchemy 2 (ORM), Alembic (міграції), SQLite
- Pydantic 2 (валідація), pydantic-settings (конфігурація)
- Ruff (статичний аналіз і форматування)

## Запуск з нуля

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

Після запуску:

- http://127.0.0.1:8000/health - перевірка стану
- http://127.0.0.1:8000/docs - Swagger UI

## Змінні оточення

| Змінна | Опис | За замовчуванням |
|---|---|---|
| `DATABASE_URL` | рядок підключення SQLAlchemy | `sqlite:///./tracker.db` |
| `SQL_ECHO` | друкувати SQL-запити в консоль | `false` |

## Перевірка коду

```powershell
ruff check .
ruff format --check .
```

## Структура

```
app/
  main.py           створення застосунку, підключення роутерів
  config.py         налаштування зі змінних оточення
  database.py       engine, сесія, Base
  models.py         моделі SQLAlchemy
  schemas.py        схеми Pydantic
  deps.py           залежності FastAPI (збирання сервісів)
  repositories/     доступ до даних
  services/         бізнес-логіка
  routers/          HTTP-ендпоінти (контролери)
migrations/         міграції Alembic
docs/               ER-діаграма
```

Запит проходить шари так: роутер приймає HTTP-запит і валідує дані, сервіс перевіряє бізнес-правила, репозиторій працює з базою даних.

## Модель даних

![ER-діаграма](docs/er-diagram.png)

- `users` - користувачі з ролями `admin`, `project_manager`, `member`
- `projects` - проєкти, власник `owner_id -> users`
- `tasks` - задачі проєкту: статус `todo / in_progress / done`, пріоритет, виконавець `assignee_id -> users`, термін
- `comments` - коментарі до задач, автор `author_id -> users`

## Етапи

### Етап 1. Ініціалізація проєкту та модель даних

- структура проєкту, Ruff, README
- `GET /health` перевіряє, що застосунок і база працюють
- 4 сутності, ER-діаграма
- перша міграція Alembic створює всі таблиці
- шари репозиторіїв і сервісів, `GET /users` і `POST /users` як приклад проходження запиту через усі шари
