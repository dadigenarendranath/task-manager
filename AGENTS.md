# Daymark project conventions

Keep Python 3.12, Flask factory and MySQL. Use the shared extensions, Blueprints for HTTP handling, services for task rules, ORM models and reviewed Alembic revisions. Use the existing Jinja shell, local assets, accessible controls and CSS variables. Preserve the light theme.

- Activate with `source venv/bin/activate`. Run `python run.py` or follow README for MySQL startup.
- Run `ruff format`, `ruff check`, `pytest -q` and `flask --app run db check` after changes. Follow docs/OPERATIONS.md for browser verification.
- Use task_manager_test_db only for automated data mutations. Never truncate tables or drop databases. Do not seed production.
- Scope every owned read and write to the signed-in user, including nested IDs. Keep CSRF on mutations, escape HTML, validate inputs and avoid logging secrets. Never read out .env or .mysql credentials.
- Keep updates, activity and recurrence in one transaction. Preserve row locking and recurrence idempotence. Store timestamps in UTC.
- Update docs/DEVELOPMENT_PROGRESS.md and API documentation with behavior, checks and limitations. Obtain approval before destructive database actions, external deployment or publishing.
