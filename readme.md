# Task Manager API — Project Handoff

A FastAPI + SQLAlchemy + PostgreSQL backend for a personal task manager. Users sign up, log in, and manage their own tasks (CRUD + filtering/sorting). Every task is scoped to its owner via JWT authentication.

This doc is meant to let you pick up the project cold and understand *what exists*, *why it's built this way*, and *what to do next*.

---

## 1. Tech Stack

| Layer | Choice | Why |
|---|---|---|
| Framework | FastAPI | async-ready, auto-generates OpenAPI docs at `/docs` |
| ORM | SQLAlchemy 2.0 | maps Python classes to DB tables |
| Database | PostgreSQL (hosted on Aiven) | real-world relational DB, requires SSL |
| Migrations | Alembic | version-controlled schema changes |
| Auth | JWT (`python-jose`) + bcrypt (`passlib`) | stateless auth, industry-standard password hashing |
| Validation | Pydantic v2 | request/response schema validation |
 
---
 
## 2. Project Structure

```
taskmanager/
├── app/
│   ├── main.py            # FastAPI app instance, includes routers
│   ├── database.py        # engine, SessionLocal, Base, get_db() dependency
│   ├── models.py           # SQLAlchemy models: User, Task, PriorityEnum, StatusEnum
│   ├── schemas.py          # Pydantic schemas (request/response shapes)
│   ├── crud.py              # all direct DB operations
│   ├── auth.py              # password hashing + JWT create/decode
│   ├── dependencies.py     # get_current_user (auth dependency)
│   └── routers/
│       ├── users.py         # /users/signup, /users/login, /users/me
│       └── tasks.py         # /tasks/ CRUD + filtering
├── alembic/
│   ├── env.py                # configured to load DATABASE_URL from .env and autogenerate from models
│   └── versions/             # migration history
├── .env                      # DATABASE_URL, SECRET_KEY (never commit this)
├── .gitignore
└── requirements.txt
```

**Design principle used throughout:** separate *DB shape* (`models.py`) from *API shape* (`schemas.py`). The API never returns raw SQLAlchemy model objects directly — it always goes through a Pydantic `response_model`, which is what keeps things like `hashed_password` from ever leaking into a response.

---

## 3. Data Model

**User**
| Field | Type | Notes |
|---|---|---|
| id | int, PK | |
| email | str, unique, indexed | login identifier |
| hashed_password | str | bcrypt hash, never plain text |
| created_at | datetime | |

**Task**
| Field | Type | Notes |
|---|---|---|
| id | int, PK | |
| title | str | required |
| description | text | optional |
| due_date | datetime | optional |
| priority | enum: low / medium / high | default medium |
| status | enum: todo / in_progress / done | default todo |
| owner_id | int, FK → users.id | **always set server-side, never from client input** |
| created_at | datetime | |

Relationship: `User.tasks` ↔ `Task.owner` (one-to-many), with `cascade="all, delete-orphan"` — deleting a user deletes their tasks too.

---

## 4. Auth Flow

1. **Signup** (`POST /users/signup`) — client sends `email` + `password`. Server hashes the password with bcrypt (via `passlib`) and stores the hash. Plain password is never stored or logged.
2. **Login** (`POST /users/login`) — server looks up the user by email, verifies the password against the stored hash. On success, issues a **JWT** containing `{"sub": user.email, "exp": <1 hour from now>}`, signed with `SECRET_KEY` (HS256).
3. **Every protected route** requires `Authorization: Bearer <token>`. The `get_current_user` dependency (in `dependencies.py`) decodes the token, looks up the user by the email in `sub`, and injects that `User` object into the route. If the token is missing, invalid, or expired → automatic `401`.

**Security decisions worth knowing:**
- Login failure returns the *same* generic error ("Invalid email or password") whether the email doesn't exist or the password is wrong — this prevents leaking which emails are registered.
- `owner_id` is **never accepted from the client** in `TaskCreate`. It's always taken from `current_user.id` inside the route. Letting a client specify `owner_id` would let anyone create tasks under someone else's account.
- Fetching/updating/deleting a task that exists but belongs to another user returns **404**, not 403. This avoids confirming to an attacker that a given task ID exists at all.

---

## 5. API Reference

All task routes require `Authorization: Bearer <token>`.

| Method | Path | Body | Notes |
|---|---|---|---|
| POST | `/users/signup` | `{email, password}` | returns `{id, email}` |
| POST | `/users/login` | `{email, password}` | returns `{access_token, token_type}` |
| GET | `/users/me` | — | returns current user's own info |
| POST | `/tasks/` | `TaskCreate` | creates a task owned by current user |
| GET | `/tasks/` | — | list current user's tasks; supports query params below |
| GET | `/tasks/{task_id}` | — | 404 if not found or not yours |
| PUT | `/tasks/{task_id}` | `TaskUpdate` (all fields optional) | partial update, only sent fields change |
| DELETE | `/tasks/{task_id}` | — | 204 on success |

**`GET /tasks/` query params:**
- `status` — filter by `todo` / `in_progress` / `done`
- `priority` — filter by `low` / `medium` / `high`
- `sort_by` — column name to sort by (defaults to `created_at`)

Full interactive docs (try-it-out UI) live at `/docs` when the server is running.

---

## 6. Environment Setup

**`.env` file (never commit — already in `.gitignore`):**
```
DATABASE_URL=postgresql://user:password@host:port/dbname?sslmode=require
SECRET_KEY=<random 64-char hex, generate with: python -c "import secrets; print(secrets.token_hex(32))">
```

**Install & run:**
```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
alembic upgrade head          # applies migrations to the DB
uvicorn app.main:app --reload
```

Visit `http://127.0.0.1:8000/docs` to explore/test the API.

**Making a schema change:** edit `models.py`, then:
```bash
alembic revision --autogenerate -m "describe the change"
# open the generated file in alembic/versions/ and review it before applying
alembic upgrade head
```

---

## 7. Gotchas We Hit (so you don't lose time on the same ones)

These are worth knowing because they're common FastAPI/SQLAlchemy pitfalls, not one-off mistakes:

1. **`postgres://` vs `postgresql://`** — SQLAlchemy 1.4+ requires `postgresql://`. Aiven (and some other hosts) give you `postgres://` by default — must be edited manually in the URL.
2. **`sessionmaker` without `()`** — `db = SessionLocal` (missing the call) assigns the factory itself, not a session instance, causing `AttributeError: 'sessionmaker' object has no attribute 'close'`. Always `SessionLocal()`.
3. **File not saved / stale content** — several bugs traced back to editing a file in the editor without it actually being saved to disk, or old code lingering that didn't match what was intended. When behavior doesn't match the code you think is there, verify with `cat filename.py` or `python -c "import module; print(dir(module))"` before debugging further.
4. **`load_dotenv()` scope** — it only affects the file that calls it (and what runs after, within that process). Any module reading `os.getenv(...)` needs its own `load_dotenv()` call if it's not guaranteed to be imported after another module that already called it.
5. **Alembic stamped a migration with no real change** — deleting a migration file doesn't undo its effect if it was already applied; the DB's `alembic_version` tracking table still thinks it ran. If you delete a migration file, also fix/clear the corresponding row in `alembic_version` (or, if nothing real was created yet, it's safe to drop that table and reinit).
6. **`bcrypt`/`passlib` version conflict** — newer `bcrypt` (4.1+) removed an attribute `passlib` expects. Pin `bcrypt==4.0.1` if you hit `AttributeError: module 'bcrypt' has no attribute '__about__'`.
7. **ISO datetime format** — no space between the date and `T` (`2026-08-10T14:33:14Z`, not `2026-08-10T 14:33:14Z`). Pydantic's datetime parser is strict about this.
8. **Swagger's "Authorize" button matched to the security scheme** — `OAuth2PasswordBearer` expects a username/password form flow; since login here takes a JSON body and issues a JWT directly, `HTTPBearer` is the correct scheme (just a plain token paste box).

---

## 8. Suggested Next Steps

Roughly in order of value:

1. **Tests** — `pytest` + `httpx.AsyncClient` (or FastAPI's `TestClient`) covering: signup/login success & failure, task CRUD, and — importantly — that User A can never read/edit/delete User B's tasks.
2. **Error handling polish** — centralize exception handling (e.g. a custom exception handler for `IntegrityError` instead of catching it per-route), consistent error response shape.
3. **Pagination** — `GET /tasks/` currently returns everything; add `limit`/`offset` query params once task lists could get large.
4. **Refresh tokens** — current JWT expires in 1 hour with no renewal path; consider a refresh-token flow if the frontend needs longer sessions.
5. **Deployment** — containerize with Docker, deploy (Railway/Render/Fly.io are simple options for a project this size), keep `.env` values as environment variables in the host, not committed.
6. **CORS** — if a frontend on a different origin will call this API, add `CORSMiddleware` in `main.py`.

---

## 9. Quick Sanity Checklist (verify the handoff is working)

```bash
# 1. Server starts clean
uvicorn app.main:app --reload

# 2. Tables exist
python -c "from app.database import engine; from sqlalchemy import inspect; print(inspect(engine).get_table_names())"
# expect: ['alembic_version', 'users', 'tasks']

# 3. Models register correctly
python -c "from app.database import Base; from app import models; print(Base.metadata.tables.keys())"
# expect: dict_keys(['users', 'tasks'])
```

Then in `/docs`: signup → login → copy `access_token` → Authorize → create a task → list tasks → confirm it's there.