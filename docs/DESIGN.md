# System design

Personal commitments often live in separate notes, calendar entries and lists. Daymark keeps a single task record behind each view so a deadline change appears on the calendar and completion updates the dashboard.

The functional objectives are private accounts, fast capture, planning by deadline and priority, repeat scheduling, progress review and personal data export. Non-functional goals include transactional edits, account isolation, accessible controls, mobile layouts, reproducible schema updates and local assets without third-party requests.

## Request flow

```mermaid
flowchart LR
 Browser -->|forms + session| Flask
 Browser -->|JSON + CSRF| Flask
 Flask --> Auth
 Flask --> Web
 Web --> Jinja
 Flask --> API
 API --> Services
 Services --> ORM
 Auth --> ORM
 ORM -->|PyMySQL| MySQL
 Alembic --> MySQL
```

The factory initializes shared extensions before registering Blueprints. Read and mutation services derive the account from Flask-Login. A commit includes the activity entry, task edits and any new recurrence. Failed requests roll back. The browser uses the same API for task forms, board and calendar.

## ER diagram

```mermaid
erDiagram
 USER ||--|| PREFERENCE : configures
 USER ||--o{ CATEGORY : owns
 USER ||--o{ TAG : owns
 USER ||--o{ TASK : owns
 CATEGORY o|--o{ TASK : groups
 TASK ||--o{ TASK_TAG : has
 TAG ||--o{ TASK_TAG : labels
 TASK ||--o{ SUBTASK : contains
 TASK ||--o| RECURRENCE : repeats
 TASK ||--o{ NOTIFICATION : triggers
 USER ||--o{ NOTIFICATION : receives
 USER ||--o{ ACTIVITY : records
```

## Schema reference

Each entity has an integer primary key except task_tag, whose two foreign keys form its primary key. Child rows cascade on parent deletion. Removing a category sets task.category_id to NULL. Activity messages remain after task deletion.

| Table | Fields and constraints |
|---|---|
| user | Unique normalized email and opaque session_id, name, bio, password_hash |
| preference | Unique user_id, IANA zone, priority, view, notify |
| category, tag | user_id and name unique together. Category also has color |
| task | user_id, optional category_id, title, description, status, priority, start, due, archived, created, updated, completed, generated |
| task_tag | task_id, tag_id |
| subtask | task_id, title, done |
| recurrence | Unique task_id, unit, positive every |
| notification | user_id, task_id, due, kind, seen, created. Unique per task, date and kind |
| activity | user_id, message, indexed created |

Task indexes support user/archive/deadline and user/status/completion queries. Dates use calendar days. Timestamps use UTC and are converted for display. SQL enforces chronological dates. Category and tag ownership is validated by the service before assignment.

Completion locks an existing task with SELECT FOR UPDATE. The generated flag records whether the occurrence already produced a successor. A successor keeps labels, resets checklist items and shifts dates by the specified interval. Monthly shifts clamp to the target month's last valid day and use that result for subsequent shifts. There is no retroactive catch-up loop.
