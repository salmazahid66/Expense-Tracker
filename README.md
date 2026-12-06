# Expense Tracker

A full-stack expense tracking web app: **FastAPI** REST API, **SQLAlchemy** database layer, **JWT authentication**, and a responsive vanilla JavaScript front end with monthly summaries, category breakdown and a 6-month trend. Covered by an automated **pytest** suite, containerized with **Docker**, and checked by **GitHub Actions**.

![Expense Tracker dashboard with monthly total, category breakdown and 6-month trend](docs/demo-light.png)

## Features

- Register and sign in; passwords are hashed with salted PBKDF2-SHA256 and sessions use signed JWTs
- Create, edit, delete and filter expenses by month and category
- Summary view: monthly total, spending per category, and last 6 months trend
- Per-user data isolation: one user cannot read, edit or delete another user's expenses
- Strict server-side validation (amount, category, dates, username and password rules)
- Responsive UI with light and dark mode; user text is rendered safely (no HTML injection)
- Interactive API docs at `/docs`

## Tech stack

Python, FastAPI, SQLAlchemy 2, SQLite (swap via `DATABASE_URL`), PyJWT, Pydantic, pytest, Docker, GitHub Actions, vanilla HTML/CSS/JS

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn src.app.main:app --reload
```

Open http://localhost:8000. API docs are at http://localhost:8000/docs.

## Run with Docker

```bash
docker build -t expense-tracker .
docker run -p 8000:8000 -e SECRET_KEY=change-me -v expense-data:/data expense-tracker
```

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | `dev-only-change-me` | Signs JWTs. **Set a long random value in production.** |
| `DATABASE_URL` | `sqlite:///./app.db` | Any SQLAlchemy URL, e.g. PostgreSQL |

## API overview

| Method | Path | Description |
|---|---|---|
| POST | `/api/auth/register` | Create an account |
| POST | `/api/auth/login` | Get a bearer token |
| GET | `/api/expenses?month=YYYY-MM&category=Food` | List your expenses |
| POST | `/api/expenses` | Add an expense |
| PUT | `/api/expenses/{id}` | Update an expense |
| DELETE | `/api/expenses/{id}` | Delete an expense |
| GET | `/api/summary?month=YYYY-MM` | Totals, category breakdown, 6-month trend |

## Project structure

```
src/app/main.py        routes, schemas, dependencies
src/app/database.py    engine, session and models
src/app/security.py    password hashing and JWT helpers
src/app/static/        front end (single page)
tests/                 API tests (auth, CRUD, validation, isolation, summary)
Dockerfile             container image
.github/workflows/     CI: runs the tests on every push
```

## Testing

```bash
pytest -q
```

## Limitations and future work

- Summaries are aggregated in Python for portability; move them to SQL for large datasets
- Token is kept in `localStorage`; use httpOnly cookies for a stricter production setup
- Add rate limiting on login, database migrations (Alembic), CSV export, budgets and recurring expenses
- Deploy to Render or Railway with PostgreSQL

## License

MIT
