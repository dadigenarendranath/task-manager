# Main page red background

## Request

Set the background colour to red on the main (Overview) workspace page.

## Implementation

- Scoped to the authenticated Overview route via `body[data-page="overview"]` in `app/static/style.css`, so other workspace pages keep the default `--soft` body background.
- Auth entry pages (`auth.html`) are unchanged.

## Verification

- `ruff format`, `ruff check`, `pytest -q`, and `flask --app run db check` after the CSS change.
- Visual check: sign in and open `/overview` (or `/` redirect); page chrome area behind cards should show a red background.