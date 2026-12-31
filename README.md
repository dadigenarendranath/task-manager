# Daymark

A personal task manager built with Python 3.12, Flask and MySQL. Plan a day, move work through a Kanban board, schedule recurring tasks and review completion trends. Each account has its own workspace.

![Daymark sign-in](docs/login.png)

## Start this prepared workspace

The local environment already has a virtual environment, generated secrets and migrated databases. If MySQL is stopped, run `sh scripts/mysql.sh` in a separate terminal and leave it running. The script is specific to this workspace. It recreates the private socket directory link after a reboot.

```sh
source venv/bin/activate
python run.py
```

Open [Daymark](http://127.0.0.1:5050) and create an account. New accounts start empty. To create a separate sample account, optionally run `python -m scripts.seed` in development.

## Fresh installation

Use Python 3.12 with a running MySQL server. In a MySQL administrator session, provision a dedicated application account with a locally generated password and create two new schemas. Adjust the grant host to match the account. Use a separate MySQL instance for production.

```sql
CREATE DATABASE task_manager_db CHARACTER SET utf8mb4;
CREATE DATABASE task_manager_test_db CHARACTER SET utf8mb4;
GRANT ALL PRIVILEGES ON task_manager_db.* TO 'task_app'@'localhost';
GRANT ALL PRIVILEGES ON task_manager_test_db.* TO 'task_app'@'localhost';
```

From the project root on a fresh clone only, run

```sh
python3.12 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
chmod 600 .env
```

Edit `.env` locally. Set **SECRET_KEY** to at least 32 random characters from a password manager and **DB_PASSWORD** to the local application password. Set **DB_USER**, **DB_HOST** and optionally **DB_SOCKET** for Unix socket access. Keep **APP_ENV** at development. Never share or commit this file. All browser dependencies are bundled locally.

```sh
flask --app run db upgrade
APP_ENV=testing flask --app run db upgrade
flask --app run db check
pytest -q
ruff check
python run.py
```

## Features and architecture

- Flask-Login sessions, Flask-WTF CSRF, Werkzeug password hashing and Flask-Limiter throttling.
- SQLAlchemy models with PyMySQL and Flask-Migrate/Alembic. SQL filters, pagination, date ranges, multi-tag assignments and bulk edits.
- Jinja, Bootstrap 5, CSS, JavaScript, Lucide, SortableJS, FullCalendar and Chart.js. The workspace uses JSON requests with the browser session.
- Local-time scheduling, subtask progress, archive, activity, CSV export and in-app deadline reminders.

| Path | Purpose |
|---|---|
| app/__init__.py, extensions.py | Application factory and shared extensions |
| app/auth.py, web.py, api.py | Account, page and REST Blueprints |
| app/models.py, app/services/ | Schema, ownership checks, task rules, analytics |
| app/templates/, app/static/ | Jinja layouts, UI scripts, illustration and vendor files |
| migrations/, scripts/ | Versioned schema, optional demo and local server helper |
| tests/, docs/ | MySQL integration tests, browser checks and guides |
| config.py, run.py, wsgi.py | Environment configuration and entry points |

## Operations

For production use a separate host with HTTPS, production secrets and a migrated MySQL schema. Start behind a trusted reverse proxy with `gunicorn --workers 1 --bind 127.0.0.1:8000 wsgi:app`. Read the [deployment and security guide](docs/OPERATIONS.md) before exposing the service.

The current application refreshes reminders during visits. It has no email, push or background worker. Board rendering and CSV export load the account's records into memory. Rate limiting is per process. Future improvements include streamed exports, a shared limiter store, background reminders and broader browser coverage.

[User guide](docs/GUIDE.md) · [Architecture and ER diagram](docs/DESIGN.md) · [REST API](docs/API.md) · [Testing and deployment](docs/OPERATIONS.md) · [Development log](docs/DEVELOPMENT_PROGRESS.md) · [Portfolio text](docs/PORTFOLIO.md)
