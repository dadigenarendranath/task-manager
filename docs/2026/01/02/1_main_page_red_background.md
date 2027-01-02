# Main page red background

## Request

Set the workspace main page background colour to red while following project conventions.

## Implementation

Authenticated workspace pages render through `app/templates/base.html`, which sets `data-page="{{ page }}"` on `<body>`. Login and registration use `auth.html` without that attribute, so they keep the default light shell.

In `app/static/style.css`, workspace shells override the default `body` background:

```css
body[data-page] {
  background: red;
}
```

All nav routes (`/overview`, `/tasks`, etc.) share this red page background. Auth routes are unchanged.

## Verification

- Inspect any signed-in route: the area behind the sidebar and main column should be solid red.
- Open `/login`: background remains `var(--soft)` (`#f6f7fb`).

## Notes

- `.agent/AI_RULES.md` is not in this repository; planning docs use `docs/yyyy/mm/dd/` per the parent `BASE/.agent/AI_RULES.md`.
- See `docs/DEVELOPMENT_PROGRESS.md` for the regression log entry.