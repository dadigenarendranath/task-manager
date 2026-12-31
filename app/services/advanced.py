import itertools
from calendar import monthrange
from datetime import timedelta

from flask import abort
from flask_login import current_user as user
from sqlalchemy.dialects.mysql import insert

from ..extensions import db
from ..models import (
    Activity,
    Category,
    Notification,
    Recurrence,
    Subtask,
    Tag,
    Task,
)
from .tasks import choice, iso, log, midnight, number, one, owned, string, today


def extra(t):
    steps = [{"title": s.title, "done": s.done} for s in t.steps]
    progress = round(sum(s.done for s in t.steps) * 100 / len(steps)) if steps else 0
    return {
        "tags": [tag.id for tag in t.tags],
        "steps": steps,
        "progress": 100 if t.completed else progress,
        "repeat": {"unit": t.rule.unit, "every": t.rule.every} if t.rule else None,
    }


def advance(day, rule):
    if not day:
        return None
    try:
        if rule.unit == "month":
            year, index = divmod(day.year * 12 + day.month - 1 + rule.every, 12)
            return day.replace(
                year=year,
                month=index + 1,
                day=min(day.day, monthrange(year, index + 1)[1]),
            )
        return day + timedelta(days=rule.every * (7 if rule.unit == "week" else 1))
    except (OverflowError, ValueError):
        abort(400, "Recurrence exceeds date range.")


def copy_task(t, repeat=False):
    def shift(d):
        return advance(d, t.rule) if repeat else d

    new = Task(
        user_id=user.id,
        title=t.title,
        description=t.description,
        priority=t.priority,
        category_id=t.category_id,
        start=shift(t.start),
        due=shift(t.due),
        tags=list(t.tags),
        steps=[Subtask(title=s.title) for s in t.steps],
    )
    if t.rule:
        new.rule = Recurrence(unit=t.rule.unit, every=t.rule.every)
    db.session.add(new)
    log(new, "Scheduled" if repeat else "Duplicated")
    return new


def apply_extra(t, data, old):
    if "tags" in data:
        ids = data["tags"]
        if not isinstance(ids, list) or len(ids) > 50:
            abort(400)
        t.tags = [one(Tag, i) for i in sorted(set(map(number, ids)))]
    if "steps" in data:
        if not isinstance(data["steps"], list) or len(data["steps"]) > 100:
            abort(400)
        steps = []
        for item in data["steps"]:
            if not isinstance(item, dict) or type(item.get("done", False)) is not bool:
                abort(400)
            steps.append(
                Subtask(
                    title=string(item.get("title"), 180), done=item.get("done", False)
                )
            )
        t.steps = steps
    if "repeat" in data:
        r = data["repeat"]
        if r is None:
            t.rule = None
        else:
            if not isinstance(r, dict):
                abort(400)
            if not t.rule:
                t.rule = Recurrence()
            t.rule.unit = choice(r.get("unit"), ("day", "week", "month"))
            t.rule.every = number(r.get("every", 1), 365)
    if t.rule and not t.due:
        abort(400, "Recurring tasks need a due date.")
    # Existing rows are locked by the caller. Reopening never schedules a second copy.
    if t.completed and old != "Completed" and t.rule and not t.generated:
        t.generated = True
        copy_task(t, True)


def reminders(refresh=False):
    d = today()
    if refresh and user.prefs.notify:
        records = []
        for key, due in (
            owned(Task)
            .filter(
                Task.due <= d + timedelta(days=1),
                Task.completed.is_(None),
                Task.archived.is_(False),
            )
            .with_entities(Task.id, Task.due)
            .all()
        ):
            records.append(
                {
                    "user_id": user.id,
                    "task_id": key,
                    "due": due,
                    "kind": "Overdue" if due < d else "Due soon",
                }
            )
        if records:
            stmt = insert(Notification).values(records)
            db.session.execute(stmt.on_duplicate_key_update(id=Notification.id))
            db.session.commit()
    q = (
        owned(Notification)
        .join(Task)
        .filter(
            Task.user_id == user.id,
            Task.completed.is_(None),
            Task.archived.is_(False),
            Task.due == Notification.due,
            db.or_(Notification.kind == "Overdue", Task.due >= d),
        )
    )
    return q


def report():
    d = today()
    week = d - timedelta(days=d.weekday())
    month = d.replace(day=1)
    q = owned(Task).filter_by(archived=False)
    done = q.filter(Task.completed.isnot(None))
    start = d - timedelta(days=30)
    history = [
        {"title": t.title, "completed": iso(t.completed)}
        for t in done.order_by(Task.completed.desc()).limit(15)
    ]
    times = [
        v[0]
        for v in done.filter(Task.completed >= midnight(start)).with_entities(
            Task.completed
        )
    ]
    boundaries = [midnight(start + timedelta(days=i)) for i in range(32)]
    trend = [sum(a <= v < b for v in times) for a, b in itertools.pairwise(boundaries)]

    def breakdown(column):
        return (
            q.with_entities(column, db.func.count(), db.func.count(Task.completed))
            .group_by(column)
            .all()
        )

    names = {c.id: c.name for c in owned(Category)}
    return {
        "trend": trend,
        "day": trend[-1],
        "week": sum(trend[-(d - week).days - 1 :]),
        "month": sum(trend[-(d - month).days - 1 :]),
        "history": history,
        "priorities": [list(r) for r in breakdown(Task.priority)],
        "categories": [
            [names.get(k, "Uncategorized"), n, c]
            for k, n, c in breakdown(Task.category_id)
        ],
        "activity": [
            {"message": a.message, "created": iso(a.created)}
            for a in owned(Activity).order_by(Activity.id.desc()).limit(12)
        ],
    }
