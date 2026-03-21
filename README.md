# Blog API

REST API для блога с кэшированием популярных постов на Redis.

## Стек

- **FastAPI** — веб-фреймворк
- **PostgreSQL** — основная база данных
- **Redis** — кэш для постов
- **SQLAlchemy 2.0** — async ORM
- **Alembic** — миграции БД

## Архитектура кэширования

```
Client
  │
  ▼
FastAPI Router
  │
  ├── GET /posts/{id}
  │     │
  │     ├─► Redis ──── HIT ──► increment_views (PostgreSQL) ──► вернуть ответ (X-Cache: HIT)
  │     │      │
  │     │     MISS
  │     │      │
  │     │      ▼
  │     └─► PostgreSQL ──► increment_views ──► положить в Redis ──► вернуть ответ (X-Cache: MISS)
  │
  ├── PUT/PATCH /posts/{id}  ──► PostgreSQL (обновить) ──► Redis (удалить ключ)
  │
  └── DELETE /posts/{id} ──► PostgreSQL (удалить) ──► Redis (удалить ключ)
```

### Почему такой подход

**Cache-Aside (Lazy Loading)** — выбрал этот паттерн потому что:

- Кэш заполняется только по реальному спросу. Посты, которые никто не читает, — не занимают память в Redis
- Простая инвалидация: при изменении данных удаляем ключ, следующий запрос сам обновит кэш из БД
- Устойчивость к сбоям: если Redis недоступен — запросы идут напрямую в PostgreSQL без падения сервиса

**Почему не Cache-Through или Write-Through:** эти паттерны усложняют запись и требуют синхронизации при каждом изменении. Для блога где чтений значительно больше чем записей — Cache-Aside оптимален.

**TTL = 1 час** по умолчанию — страховка от бесконечного хранения устаревших данных даже если инвалидация по какой-то причине не сработала.

**`X-Cache: HIT/MISS`** заголовок — стандартная практика (используется в Nginx, Cloudflare, Varnish) позволяет наблюдать за эффективностью кэша без доступа к логам.

## Запуск через Docker

```bash
docker compose up --build
```

API будет доступен на http://localhost:8000
Swagger документация: http://localhost:8000/docs

## Локальный запуск

**Требования:** PostgreSQL и Redis запущены локально.

```bash
# Установить зависимости
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Настроить окружение
cp .env.example .env

# Применить миграции
alembic upgrade head

# Запустить сервер
uvicorn server.main:app --reload
```

## Переменные окружения

| Переменная     | По умолчанию                                            | Описание                   |
|----------------|---------------------------------------------------------|----------------------------|
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5432/postgres` | Строка подключения к БД    |
| `REDIS_URL`    | `redis://localhost:6379/0`                              | Строка подключения к Redis |
| `LOG_LEVEL`    | `INFO`                                                  | Уровень логирования        |
| `CACHE_TTL`    | `3600`                                                  | TTL кэша в секундах        |

## Тесты

Тесты интеграционные — работают с реальной PostgreSQL и Redis.

```bash
# Создать тестовую БД (один раз)
psql -U postgres -c "CREATE DATABASE blog_test;"

# Запустить тесты
pytest tests/ -v
```

## API

| Метод     | Путь          | Описание                      |
|-----------|---------------|-------------------------------|
| `POST`    | `/posts/`     | Создать пост                  |
| `GET`     | `/posts/`     | Список постов                 |
| `GET`     | `/posts/{id}` | Получить пост (кэш)           |
| `PUT`     | `/posts/{id}` | Полная замена поста            |
| `PATCH`   | `/posts/{id}` | Частичное обновление поста    |
| `DELETE`  | `/posts/{id}` | Удалить пост                  |
