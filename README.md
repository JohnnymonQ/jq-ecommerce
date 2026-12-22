# jq-ecommerce

Ecommerce backend app built with FastAPI, SQLAlchemy (async), PostgreSQL and Alembic, organized as a modular monolith.

## Requirements

- Python 3.15
- Docker (or a local PostgreSQL server)

## Setup

1. Create the virtual environment and install the dependencies:

   ```bash
   python3.15 -m venv .venv
   source .venv/bin/activate
   pip install "fastapi[standard]" "sqlalchemy[asyncio]" asyncpg alembic pydantic-settings pyjwt "pwdlib[argon2]" httpx pytest pytest-asyncio
   ```

2. Start PostgreSQL:

   ```bash
   docker run -d --name ecommerce-postgres -e POSTGRES_PASSWORD=<password> -e POSTGRES_DB=ecommerce -p 5432:5432 postgres
   ```

3. Copy the environment file and fill it in:

   ```bash
   cp .env.example .env
   ```

   | Variable       | Description                                                              |
   | -------------- | ------------------------------------------------------------------------ |
   | `DATABASE_URL` | `postgresql+asyncpg://postgres:<password>@localhost:5432/ecommerce`      |
   | `SECRET_KEY`   | At least 32 characters. Generate one with `openssl rand -hex 32`         |

4. Apply the migrations and create the first admin:

   ```bash
   alembic upgrade head
   python -m app.modules.users.create_admin
   ```

## Run

```bash
fastapi dev app/main.py
```

The API is served at http://127.0.0.1:8000 and the interactive docs at http://127.0.0.1:8000/docs.

## API

| Method   | Path               | Access         | Description          |
| -------- | ------------------ | -------------- | -------------------- |
| `POST`   | `/auth/login`      | Public         | Get an access token  |
| `POST`   | `/users`           | Public         | Register a user      |
| `GET`    | `/users`           | Admin          | List users           |
| `GET`    | `/users/me`        | Authenticated  | Get your own profile |
| `GET`    | `/users/{user_id}` | Owner or admin | Get a user           |
| `PATCH`  | `/users/{user_id}` | Owner or admin | Update a user        |
| `DELETE` | `/users/{user_id}` | Owner or admin | Soft delete a user   |

`/auth/login` expects form data, with the email in the `username` field. The account is locked for 15 minutes after 5 failed attempts.

## Tests

```bash
pytest
```

Tests need PostgreSQL running. They use the `ecommerce_test` database, which is created automatically.

## Migrations

```bash
alembic revision --autogenerate -m "message"
alembic upgrade head
```

Import new model modules in `migrations/env.py` before generating a migration.

## Project structure

```
app/
├── core/        shared infrastructure (config, database, security, events)
├── modules/     one folder per domain (users)
├── shared/      common types and the base database model
└── main.py      application entry point
migrations/      Alembic migrations
tests/           one folder per module
```

A module imports another module only through its `api.py` and `events.py`. Inside a module, calls go from `router` to `service` to `repository`.
