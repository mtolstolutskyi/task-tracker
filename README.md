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
python -m scripts.seed
uvicorn app.main:app --reload
```

`python -m scripts.seed` заповнює базу демо-даними (7 користувачів, 6 проєктів, задачі й коментарі).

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
pytest
python -m scripts.n_plus_one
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
  errors.py         помилки у форматі RFC 7807
  pagination.py     параметри та модель сторінки
  sorting.py        розбір параметра sort
migrations/         міграції Alembic
docs/               ER-діаграма
scripts/            демо-дані і перевірка N+1
tests/              тести API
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

### Етап 2. CRUD, зв'язки та обробка помилок

Ендпоінти:

| Метод | Шлях | Опис |
|---|---|---|
| GET, POST | `/users` | список (пагінація, фільтр `role`, пошук `q`, `sort`), створення |
| GET, PATCH, DELETE | `/users/{id}` | читання, зміна, видалення |
| GET, POST | `/projects` | список з власником і кількістю задач, створення |
| GET, PATCH, DELETE | `/projects/{id}` | проєкт разом із задачами та виконавцями |
| GET, POST | `/projects/{id}/tasks` | задачі проєкту, фільтри `status`, `priority`, `assignee_id`, `due_before`, `q` |
| GET, PATCH, DELETE | `/tasks/{id}` | задача з проєктом, виконавцем і коментарями |
| GET, POST | `/tasks/{id}/comments` | коментарі задачі |
| DELETE | `/comments/{id}` | видалення коментаря |

Пагінація: `page` (від 1) і `size` (1-100), відповідь містить `items`, `total`, `page`, `size`, `pages`.

Сортування: `sort=-priority,due_date`, мінус означає спадання. Пріоритет сортується за змістом (low < medium < high), а не за алфавітом. Невідоме поле дає 400.

Зв'язки один-до-багатьох: користувач - проєкти, проєкт - задачі, задача - коментарі. Вкладені дані (власник, задачі, виконавці, автори коментарів) завантажуються через `joinedload` і `selectinload`.

N+1: `python -m scripts.n_plus_one` виводить список проєктів двома способами. Lazy loading виконує 13 SQL-запитів (1 на проєкти + окремі запити на власника, задачі й виконавців), eager loading виконує 2. Тест `test_project_list_has_no_n_plus_one` перевіряє, що кількість запитів на `GET /projects` не залежить від кількості проєктів.

Помилки повертаються з типом `application/problem+json` (RFC 7807):

```json
{
  "type": "/problems/not-found",
  "title": "Not Found",
  "status": 404,
  "detail": "Task 9999 not found",
  "instance": "/tasks/9999"
}
```

| Код | Коли |
|---|---|
| 200, 201, 204 | успішне читання, створення, видалення |
| 400 | неприпустиме поле сортування |
| 404 | ресурс не знайдено |
| 409 | email уже зайнятий; видалення користувача, який має проєкти або коментарі |
| 422 | невалідні дані (поле `errors` зі списком полів), неіснуючий виконавець, термін у минулому |
