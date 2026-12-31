# Installation, testing and deployment

## Local installation

Follow the [fresh installation steps](../README.md#fresh-installation) with MySQL and Python 3.12. Keep credentials in the environment. The prepared macOS workspace uses a dedicated MySQL server without TCP, with data inside the ignored .mysql/data directory. The socket uses a space-free symlink because this server failed on a path containing spaces. The administrator credential is stored locally in the private .mysql directory. Protect that directory and .env. Never upload the working directory as a raw archive.

For a restart, run `sh scripts/mysql.sh` once, then `source venv/bin/activate` and `python run.py` in another terminal. On a new machine use an independently provisioned server. The helper does not initialize an empty data directory.

## Tests

```sh
source venv/bin/activate
APP_ENV=testing flask --app run db upgrade
pytest -q
ruff check
ruff format --check
python -m pip check
flask --app run db check
gunicorn --check-config wsgi:app
```

Tests explicitly select task_manager_test_db, generate unique accounts and retain fixtures. No database reset is needed. Most integration cases disable CSRF for setup. Dedicated CSRF cases and browser tests use live tokens. Flask-Limiter is disabled in testing.

For browser testing, install Node.js and Google Chrome. In one terminal run `python -m tests.server` in the virtual environment. In another run

```sh
npm install --no-save --package-lock=false playwright
node tests/browser.cjs
```

The browser test targets localhost port 5051. It checks authentication, the task lifecycle, checklist, drag and status selector, reminders, calendar, tags and navigation. It measures horizontal overflow on 14 routes at 390, 768 and 1440 CSS pixels. This does not replace a screen reader audit or testing on real phones. Stop the test server after use.

## Security model

The session and remember cookie reference a random account token. Password change and logout rotate that token. Flask-WTF checks forms and JSON mutations. Login and registration are limited to ten POSTs per minute per IP per process. Production cookies require HTTPS. SQLAlchemy binds input values and resource queries use the current owner. HTML is escaped in Jinja and in dynamic markup. Script loading is same-origin. FullCalendar needs inline styles. Responses restrict framing and caching. Error logs record exception class and endpoint without request contents.

Keep secrets out of source, issue reports and screenshots. Use dedicated production credentials. Restrict access logs because search query strings may contain private information. Review bundled frontend and pinned Python dependencies regularly.

## Deployment checklist

1. Prepare an isolated production MySQL host with backups. Set APP_ENV=production, a distinct SECRET_KEY and DB variables via secret management. Use a private socket or a protected database connection. Never point the development or seed environment at production.
2. Install pinned dependencies. Review migrations and back up before schema updates. Run `flask --app wsgi db upgrade` using a migration account. Give the runtime account only data access for its schema.
3. Run `gunicorn --workers 1 --bind 127.0.0.1:8000 wsgi:app` under a process supervisor. Keep debug disabled. Put TLS termination and HSTS at the trusted reverse proxy. Preserve Host and configure trusted forwarded scheme handling for HTTPS and CSRF. Set trusted client IP handling or enforce per-client limits at the proxy. Never accept arbitrary forwarded headers from the internet.
4. Verify registration, secure cookies, POST requests, static files, authorization and error logging in staging. Monitor errors and database latency. Test backup restoration separately. Move throttling to shared storage before adding workers. The in-memory limiter resets on process restart.
5. For schema development edit app/models.py, run `flask --app run db migrate -m "describe change"`, inspect generated SQL and upgrade the test schema first. Get explicit approval for destructive operations. Prefer a forward fix after a failed release.

Run `node tests/sample.cjs` alongside the existing browser suite against tests.server. It creates a new account, recreates the 20 example tasks using relative deadlines and adds a neutral stand-in for the personal task. It changes and removes only records created in that test account. The suite checks dashboard counts, combined filters, pagination, export, bulk actions, recurring tasks, notifications, labels and account preferences.
