from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from flask import abort, request
from flask_login import current_user as user
from sqlalchemy import func, or_

from ..extensions import db
from ..models import PRIORITY, STATUS, Activity, Category, Tag, Task, now


def owned(model):
    return model.query.filter_by(user_id=user.id)


def one(model, key):
    return owned(model).filter_by(id=number(key)).first_or_404()


def today():
    return datetime.now(ZoneInfo(user.prefs.zone)).date()


def midnight(day):
    return (
        datetime.combine(day, datetime.min.time(), ZoneInfo(user.prefs.zone))
        .astimezone(UTC)
        .replace(tzinfo=None)
    )


def number(value, maximum=2147483647):
    if (
        not str(value).isascii()
        or not str(value).isdigit()
        or len(str(value)) > 10
        or not 1 <= int(value) <= maximum
    ):
        abort(400, "Invalid number.")
    return int(value)


def day(value):
    if value is None or value == "":
        return None
    try:
        parsed = date.fromisoformat(value)
        if parsed.year < 1000:
            abort(400)
        return parsed
    except (ValueError, TypeError):
        abort(400, "Invalid date.")


def string(value, size, required=True):
    if (
        not isinstance(value, str)
        or len(value) > size
        or (required and not value.strip())
    ):
        abort(400, f"Enter valid text up to {size} characters.")
    return value.strip()


def choice(value, options):
    if value not in options:
        abort(400, "Invalid selection.")
    return value


def body():
    data = request.get_json()
    if not isinstance(data, dict) or not data:
        abort(400)
    return data


def iso(value):
    return (
        value.isoformat() + ("Z" if isinstance(value, datetime) else "")
        if value
        else None
    )


def serialize(t):
    from .advanced import extra

    return dict(
        id=t.id,
        title=t.title,
        description=t.description,
        category_id=t.category_id,
        priority=t.priority,
        status=t.status,
        start=iso(t.start),
        due=iso(t.due),
        created=iso(t.created),
        updated=iso(t.updated),
        completed=iso(t.completed),
        archived=t.archived,
        overdue=bool(t.due and t.due < today() and not t.completed),
        **extra(t),
    )


def log(t, action):
    db.session.add(Activity(user_id=user.id, message=f"{action} · {t.title}"))


def update(t, data):
    from .advanced import apply_extra

    if set(data) - {
        "repeat",
        "steps",
        "tags",
        "title",
        "description",
        "priority",
        "status",
        "category_id",
        "start",
        "due",
        "archived",
    }:
        abort(400, "Unknown field.")
    old = t.status
    t.title = string(data.get("title", t.title), 180)
    if "description" in data:
        t.description = string(data["description"], 12000, False)
    t.priority = choice(
        data.get("priority", t.priority or user.prefs.priority), PRIORITY
    )
    t.status = choice(data.get("status", old or STATUS[0]), STATUS)
    if "category_id" in data:
        t.category_id = (
            one(Category, data["category_id"]).id
            if data["category_id"] not in ("", None)
            else None
        )
    if "archived" in data:
        if type(data["archived"]) is not bool:
            abort(400)
        t.archived = data["archived"]
    if "start" in data:
        t.start = day(data["start"])
    if "due" in data:
        t.due = day(data["due"])
    if t.start and t.due and t.start > t.due:
        abort(400, "Deadline cannot precede start.")
    if t.status != old:
        t.completed = now() if t.status == "Completed" else None
    with db.session.no_autoflush:
        apply_extra(t, data, old)
    t.updated = now()
    log(t, "Created" if not old else t.status if old != t.status else "Updated")
    db.session.add(t)
    return t


def query(a):
    d = today()
    q = owned(Task).filter_by(archived=a.get("view") == "archive")
    if a.get("view") == "today":
        q = q.filter(
            or_(
                (Task.due <= d) & Task.completed.is_(None),
                Task.due == d,
                (Task.completed >= midnight(d))
                & (Task.completed < midnight(d + timedelta(days=1))),
            )
        )
    if a.get("view") == "upcoming":
        q = q.filter(Task.due > d, Task.completed.is_(None))
    if a.get("view") == "completed":
        q = q.filter(Task.status == "Completed")
    if a.get("q", "").strip():
        term = string(a["q"].strip(), 180)
        q = q.filter(
            or_(
                Task.title.contains(term, autoescape=True),
                Task.description.contains(term, autoescape=True),
            )
        )
    if a.get("tag"):
        q = q.filter(
            Task.tags.any(db.and_(Tag.id == number(a["tag"]), Tag.user_id == user.id))
        )
    if a.get("status"):
        q = q.filter_by(status=choice(a["status"], STATUS))
    if a.get("priority"):
        q = q.filter_by(priority=choice(a["priority"], PRIORITY))
    if a.get("category_id"):
        q = q.filter_by(category_id=number(a["category_id"]))
    if a.get("overdue") == "1":
        q = q.filter(Task.due < d, Task.completed.is_(None))
    if a.get("from"):
        q = q.filter(Task.due >= day(a["from"]))
    if a.get("to"):
        q = q.filter(Task.due <= day(a["to"]))
    if a.get("view") == "today" and a.get("sort") == "deadline":
        q = q.order_by(Task.completed.isnot(None))
    orders = {
        "newest": [Task.id.desc()],
        "oldest": [Task.id],
        "priority": [Task.priority],
        "deadline": [Task.due.is_(None), Task.due],
    }
    return q.order_by(
        *orders[choice(a.get("sort", "newest"), tuple(orders))], Task.id.desc()
    )


def stats():
    q = owned(Task).filter_by(archived=False)
    counts = dict(
        q.with_entities(Task.status, func.count()).group_by(Task.status).all()
    )
    total = sum(counts.values())
    return {
        "total": total,
        "status": {k: counts.get(k, 0) for k in STATUS},
        "overdue": q.filter(Task.due < today(), Task.completed.is_(None)).count(),
        "rate": round(100 * counts.get("Completed", 0) / total) if total else 0,
    }
