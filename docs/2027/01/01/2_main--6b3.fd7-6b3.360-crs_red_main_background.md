# Main page red background

## Prompt

follow `.agent/AI_RULES.md` and also perform change the background colour to red in main page

## Action taken

- Synced the branch with `git fetch`, `git merge origin/$(git branch --show-current)`, and `git add .`.
- Restored project-local [`.agent/AI_RULES.md`](../../../.agent/AI_RULES.md) so assistant rules are versioned with the repo.
- Set the authenticated workspace shell background to red by using `background: red` on `body` in [`app/static/style.css`](../../../app/static/style.css). The main content area is `<main class="workspace">` in [`app/templates/base.html`](../../../app/templates/base.html); the body background shows behind panels and around the layout on every main route (Overview default at `/overview`).
- Noted in [`docs/DEVELOPMENT_PROGRESS.md`](../../../docs/DEVELOPMENT_PROGRESS.md).
- Ran `ruff format` and `ruff check` (pass). `pytest -q` and `flask --app run db check` need a local `.env` with `SECRET_KEY` (32+ characters) and database credentials; this workspace clone had only `.env.example`, so those checks were not executed here. No `docker-compose.yml` is present; Docker steps from AI_RULES were skipped.