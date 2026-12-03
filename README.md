# FastAPI Blog

A full-stack blog platform with user accounts, post management, profile
pictures and email-based password resets. It has an async REST API, a
server-rendered frontend and an automated test suite.

**Live site:** [blog.kamidummy.com](https://blog.kamidummy.com) ·
**API docs:** [blog.kamidummy.com/docs](https://blog.kamidummy.com/docs)

![FastAPI Blog home page](docs/screenshot.png)

## Features

- Registration and login with JWT access tokens and Argon2 password hashing
- Create, edit and delete posts, with ownership checks on every change
- Paginated post lists with a "load more" control
- Profile picture upload, processing and storage in Amazon S3
- Password change, and password reset by email with hashed, expiring tokens
- Light, dark and automatic color themes
- Health check that verifies database connectivity

## Tech stack

| Area | Tools |
| --- | --- |
| Backend | Python 3.14, FastAPI, Pydantic |
| Database | PostgreSQL, SQLAlchemy (async), Alembic |
| Frontend | Jinja2, Bootstrap 5, JavaScript |
| Storage and email | Amazon S3 (boto3), Pillow, aiosmtplib |
| Testing | pytest, HTTPX2, Moto |
| Deployment | Ubuntu VPS, systemd, nginx with HTTPS |

## Architecture

```text
Browser ── HTTPS ──> nginx ──> Uvicorn / FastAPI ──> PostgreSQL
                       │              ├────────────> Amazon S3
                       │              └────────────> SMTP server
                       └──> static files
```

| Path | Purpose |
| --- | --- |
| `main.py` | Application setup, page routes and error handlers |
| `routers/` | Post and user API endpoints |
| `models.py`, `schemas.py` | Database models and API schemas |
| `auth.py` | Password hashing, tokens and the current-user dependency |
| `image_utils.py`, `email_utils.py` | Image processing, S3 and email |
| `alembic/` | Database migrations |
| `templates/`, `static/` | Frontend |
| `tests/` | API tests |

## API overview

| Method | Endpoint | Description | Login required |
| --- | --- | --- | --- |
| `GET` | `/api/posts` | List posts | No |
| `POST` | `/api/posts` | Create a post | Yes |
| `GET` | `/api/posts/{post_id}` | Get a post | No |
| `PUT`, `PATCH`, `DELETE` | `/api/posts/{post_id}` | Change or delete a post | Owner |
| `POST` | `/api/users` | Register | No |
| `POST` | `/api/users/token` | Log in | No |
| `GET` | `/api/users/me` | Get the current user | Yes |
| `PATCH` | `/api/users/me/password` | Change password | Yes |
| `POST` | `/api/users/forgot-password` | Request a reset email | No |
| `POST` | `/api/users/reset-password` | Reset password with a token | No |
| `GET` | `/api/users/{user_id}` | Get a public profile | No |
| `GET` | `/api/users/{user_id}/posts` | List a user's posts | No |
| `PATCH`, `DELETE` | `/api/users/{user_id}` | Change or delete an account | Owner |
| `PATCH`, `DELETE` | `/api/users/{user_id}/picture` | Change or remove a picture | Owner |
| `GET` | `/health` | Check service health | No |

## Run locally

You need Python 3.14, [uv](https://docs.astral.sh/uv/), PostgreSQL and an S3
bucket.

```bash
git clone https://github.com/KamiDummy/blog_app.git
cd blog_app
uv sync
cp .env.example .env
```

Create a PostgreSQL database, fill in `.env`, then apply the migrations and
start the development server:

```bash
uv run alembic upgrade head
uv run fastapi dev
```

Open <http://localhost:8000>.

To load demo users and posts, run `uv run populate_db.py`. **This deletes all
existing users and posts**, so use it only on a development database.

## Run the tests

The tests use a local PostgreSQL database and a mocked S3 bucket. Create the
database once:

```sql
CREATE USER bloguser WITH PASSWORD 'blogpass';
CREATE DATABASE test_blog OWNER bloguser;
```

Then run:

```bash
uv run pytest
```

## Author

**Artur Kamus** · [GitHub](https://github.com/KamiDummy)
