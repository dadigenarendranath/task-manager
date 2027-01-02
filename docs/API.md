# Internal REST API

Base path `/api/v1`. Sign in via the browser first. Requests use its same-origin session. Send JSON with Content-Type application/json and the current page's CSRF token in X-CSRFToken for every POST, PATCH and DELETE. Refresh the page if a token expires.

Example from an authenticated workspace page

```js
const response = await fetch('/api/v1/tasks', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRFToken': document.querySelector('meta[name=csrf]').content
  },
  body: JSON.stringify({
    title: 'Plan sprint', priority: 'High', due: '2027-01-04',
    steps: [{title: 'Review backlog', done: false}],
    repeat: {unit: 'week', every: 2}
  })
})
const task = await response.json()
```

Example 201 response excerpt

```json
{"id":42,"title":"Plan sprint","priority":"High","status":"Pending","due":"2027-01-04","progress":0,"archived":false}
```

| Method and path | Input and result |
|---|---|
| GET /tasks | page starts at 1, limit 1–100. Returns items, total, page, pages |
| POST /tasks | Required title up to 180 characters. Returns created task |
| GET /tasks/42 | Full task including id, UTC timestamps, progress and overdue |
| PATCH /tasks/42 | Partial changes, returns updated task |
| PATCH /tasks/42/status | `{"status":"In Progress"}` |
| DELETE /tasks/42 | Permanent delete, 204 |
| POST /tasks/42/duplicate | New pending copy, 201 |
| POST /bulk | `{"ids":[42,43],"action":"archive"}`. Also restore, delete, complete, reopen. Up to 100 IDs |
| GET /categories or /tags | items with id and name. Categories include color and count |
| POST /categories or /tags | `{"name":"Work"}`. Categories accept a hex color such as #5359d8. Returns id |
| PATCH or DELETE /categories/7 or /tags/7 | Rename, recolor a category, or remove a label |
| GET /dashboard | total, status counts, overdue and rate |
| GET /analytics | day, week, month, trend, categories, priorities, history and activity |
| GET /calendar?start=2027-01-01&end=2027-02-01 | Exclusive end, maximum 62 days. Returns event items |
| GET /notifications?page=1 | Active items, page, pages and unread. 25 per page |
| POST /notifications | Generate eligible reminders and return the same paginated result |
| PATCH /notifications | `{"id":8}` or `{"all":true}` marks read |
| GET /export | CSV attachment for this account |

Task fields include title, description (12,000 characters), priority (High, Medium, Low), status (Pending, In Progress, Completed), start, due, category_id, archived, tags (array of IDs), steps (array of title and done), repeat (unit day/week/month and every 1–365). Use ISO dates and null to clear optional dates, category or recurrence. Arrays replace their previous values.

List filters are q, status, priority, category_id, tag, from, to, overdue=1, view (today, upcoming, completed, archive) and sort (newest, oldest, priority, deadline). Example `GET /api/v1/tasks?priority=High&sort=deadline&page=1` can return `{"items":[],"total":0,"page":1,"pages":0}`.

Successful reads and edits return 200. Creates return 201. Deletes return 204 except bulk. Errors use an error property, for example `{"error":"Invalid date."}`. Expect 400 for validation or CSRF, 401 for missing authentication, 404 for inaccessible IDs, 409 for duplicate labels, 415 for non-JSON input and 500 for unexpected failures.

Whitespace-only q values act like an empty search. Leading and trailing spaces are ignored. For view=today with sort=deadline, open tasks come before completed tasks, with earlier deadlines first in each group.

## Workspace appearance

The authenticated page shell uses a red (`#ff0000`) canvas background. This is a presentation-only change and does not affect API responses.
