# Домашнє завдання #13 — Contacts REST API

REST API для зберігання та управління контактами на базі **FastAPI**, **SQLAlchemy** та **PostgreSQL**.

## Можливості

- **Аутентифікація**: реєстрація та вхід користувача
- **Верифікація email** після реєстрації
- **Авторизація**: JWT-токени (`access_token` + `refresh_token`)
- **Скидання паролю** через email-токен
- **Кешування поточного користувача** в Redis
- **Оновлення аватара** через Cloudinary
- **Rate limit** для маршрутів (окремо для створення контактів)
- **CORS** для REST API
- **Ізоляція даних**: кожен користувач працює лише зі своїми контактами
- **CRUD**: створення, читання, оновлення та видалення контактів
- **Поля контакту**: ім'я, прізвище, email, телефон, день народження, додаткові дані (необов'язково)
- **Пошук**: параметр `q` — пошук за ім'ям, прізвищем або email
- **Дні народження**: список контактів з ДН на найближчі 7 днів
- **Документація API**: Swagger UI (`/docs`) та ReDoc (`/redoc`)

## Швидкий старт

### 1. Повний запуск через Docker Compose

Скопіюйте `.env.example` у `.env` (для `JWT_SECRET`, Cloudinary тощо), потім:

```bash
docker compose up -d --build
```

Сервіси:

| Сервіс   | URL |
|----------|-----|
| FastAPI  | http://127.0.0.1:8000 |
| Django   | http://127.0.0.1:8001 |
| MailHog  | http://127.0.0.1:8025 |
| PostgreSQL | localhost:5432 |
| Redis    | localhost:6379 |

Посилання з листів (верифікація email, скидання пароля) відкриваються через **GET** у браузері; для API-клієнтів залишено **POST**.

### 2. Локальна розробка (без контейнера API)

```bash
docker compose up -d db redis mailhog
```

### 3. Віртуальне середовище та залежності

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Налаштування

Скопіюйте `.env.example` у `.env` і за потреби змініть змінні:

```bash
copy .env.example .env
```

Обов'язково змініть `JWT_SECRET` на власний секретний ключ.

### 5. Запуск API

```bash
uvicorn app.main:app --reload
```

API: http://127.0.0.1:8000  
Документація: http://127.0.0.1:8000/docs
MailHog UI: http://127.0.0.1:8025

## Ендпоінти

### Аутентифікація

| Метод | Шлях             | Опис                                      | Статуси              |
|-------|------------------|-------------------------------------------|----------------------|
| POST  | `/auth/register`   | Реєстрація користувача                    | 201, 409             |
| GET   | `/auth/verify-email?token=` | Підтвердження email (посилання з листа) | 200, 400 |
| POST  | `/auth/verify-email` | Підтвердження email (JSON, API)        | 200, 400             |
| POST  | `/auth/resend-verification` | Повторна відправка листа верифікації | 200, 404 |
| POST  | `/auth/login`      | Вхід (email + пароль)                     | 200, 401             |
| POST  | `/auth/refresh`    | Оновлення пари токенів                    | 200, 401             |
| GET   | `/auth/me`         | Поточний користувач                       | 200, 401             |
| POST  | `/auth/password-reset/request` | Запит на скидання паролю      | 200                  |
| GET   | `/auth/password-reset/confirm?token=` | Форма нового пароля (посилання з листа) | 200 |
| POST  | `/auth/password-reset/confirm` | Підтвердження (JSON або form) | 200, 400             |
| PATCH | `/auth/avatar`     | Оновити аватар користувача                | 200, 400             |

### Контакти (потрібен `Authorization: Bearer <access_token>`)

| Метод  | Шлях                           | Опис                                |
|--------|--------------------------------|-------------------------------------|
| POST   | `/contacts/`                   | Створити контакт (201 Created)      |
| GET    | `/contacts/`                   | Список контактів (`?q=` для пошуку) |
| GET    | `/contacts/birthdays/upcoming` | ДН на найближчі 7 днів              |
| GET    | `/contacts/{id}`               | Один контакт                        |
| PUT    | `/contacts/{id}`               | Оновити контакт                     |
| DELETE | `/contacts/{id}`               | Видалити контакт                    |

## Приклади використання

### Реєстрація

```bash
curl -X POST "http://127.0.0.1:8000/auth/register" ^
  -H "Content-Type: application/json" ^
  -d "{\"email\":\"user@example.com\",\"password\":\"secret123\"}"
```

### Вхід (отримання токенів)

```bash
curl -X POST "http://127.0.0.1:8000/auth/login" ^
  -H "Content-Type: application/json" ^
  -d "{\"email\":\"user@example.com\",\"password\":\"secret123\"}"
```

Відповідь:

```json
{
  "access_token": "...",
  "refresh_token": "...",
  "token_type": "bearer"
}
```

### Створення контакту

```bash
curl -X POST "http://127.0.0.1:8000/contacts/" ^
  -H "Content-Type: application/json" ^
  -H "Authorization: Bearer <access_token>" ^
  -d "{\"first_name\":\"Іван\",\"last_name\":\"Петренко\",\"email\":\"ivan@example.com\",\"phone\":\"+380501234567\",\"birthday\":\"1990-05-22\",\"additional_data\":\"Колега\"}"
```

### Оновлення токенів

```bash
curl -X POST "http://127.0.0.1:8000/auth/refresh" ^
  -H "Content-Type: application/json" ^
  -d "{\"refresh_token\":\"<refresh_token>\"}"
```

## Структура проєкту

```
app/
  config.py       # налаштування (DATABASE_URL, JWT)
  database.py     # підключення SQLAlchemy
  models.py       # моделі User та Contact
  schemas.py      # Pydantic-схеми
  crud.py         # операції з БД
  security.py     # хешування паролів та JWT
  limiter.py      # rate limiting (SlowAPI)
  services/       # email, redis cache, cloudinary
  main.py         # точка входу FastAPI
  routers/
    auth.py       # маршрути аутентифікації
    contacts.py   # маршрути контактів
```

## Технології

- FastAPI
- SQLAlchemy 2.x
- PostgreSQL
- Pydantic v2 (валідація, EmailStr)
- python-jose (JWT)
- bcrypt (хешування паролів)
